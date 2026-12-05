# Revocation, session deletion, and validity of retained client data

## 1. Why does deleting a cookie not equal ending a session?

In a Spring Security application, users often think clicking **Log out** completely ends access. In reality, authentication state may reside on the **server**, in **browser cookies**, in **server-issued tokens**, and in **client-side memory or storage**. To know whether a session has truly lost validity, you must determine which component the server trusts when handling the next request.

Consider an admin application at `https://admin.example.com`:

1. Alice logs in. The server creates session `S123`, stores `SecurityContext`, and sends cookie `JSESSIONID=S123`.
2. An attacker obtains a copy of `JSESSIONID=S123`. Alice's browser still holds the original cookie.
3. Alice clicks log out. If the server **invalidates S123**, neither the original cookie nor the stolen copy can reopen that authenticated session.
4. If the application **only deletes the cookie in Alice's browser** while leaving `S123` valid on the server, the attacker's cookie copy remains usable until the session expires or is revoked.
5. Even after S123 is invalidated, the UI may still display stale data in the DOM, JavaScript memory, `localStorage`, or cache. Remaining visible data does not prove API calling privileges still exist.

**Core rule:** access-control decisions must rely on valid authentication state **at the request-handling boundary**. Clearing browser data reduces information leakage and prevents UX bugs, but does not replace server-side session or token revocation.

Within Spring Security HTTP protection, this directly connects to logout, session management, CSRF, security headers, caching, and the boundary between Servlet and Reactive.

### Learning objectives

After this lesson, learners can:

- Distinguish **session revocation**, **session invalidation**, **cookie deletion**, and **client data clearing**.
- Design secure logout for Spring Security Servlet and WebFlux, understanding what state remains after logout.
- Revoke a specific other device's session or all sessions for an account when using a centralized session store.
- Analyze differences between cookie-based sessions and stateless-style access tokens.
- Test replay access with old session IDs, browser-stored data, and practical race conditions.

## 2. Map of state types and revocation scopes

| State type | Where does it typically live? | How to invalidate | What if the client retains a copy? |
| --- | --- | --- | --- |
| `HttpSession` / `WebSession` | Application memory or shared session store (e.g., Redis via Spring Session) | `invalidate()` or deleting the session from the repository | The old cookie ID may still be sent, but must not authenticate as the old session. |
| `SecurityContext` | Request context, session-bound repository, or another source | `SecurityContextLogoutHandler` / `SecurityContextServerLogoutHandler` and session invalidation when needed | Clearing the current context does not necessarily cancel other devices' sessions. |
| Session cookie `JSESSIONID` | Browser cookie jar | Send an expired `Set-Cookie` with matching scope or use `Clear-Site-Data` | Deleting the cookie stops the browser from sending the ID; any session still on the server still needs revocation. |
| Remember-me cookie | Browser; possibly paired with a database token | Remember-me logout handler, deleting the cookie, and revoking persistent tokens if using persistent-token | If not revoked properly, the app may re-authenticate automatically. |
| CSRF token | Session, cookie, or client memory depending on `CsrfTokenRepository` | `CsrfLogoutHandler` and token re-issuance policy | An old CSRF token is not proof of an authenticated session; the client must fetch a fresh token on next login. |
| JWT access token | Client or cookie, signed with an expiration | Expiration, revocation list / version check / introspection if supported by architecture | A stolen JWT remains valid until expiry unless the server checks revocation. |
| Refresh token | Client, typically paired with managed state at the Authorization Server | Revoke and invalidate the token family per rotation policy | Deleting the token on the client is insufficient if a copy was stolen. |
| `localStorage`, `sessionStorage`, IndexedDB | Browser, per origin | Application JS or `Clear-Site-Data: "storage"` where supported | Personal data may remain visible after logout even when APIs return 401/403. |
| HTTP cache, DOM, SPA state, service worker | Browser and running memory | `Cache-Control`, lifecycle/logout handling, `Clear-Site-Data` where appropriate | The Back button or an old tab may still render prior content before re-verification. |

**Session ID** and **session** must be distinguished. The `JSESSIONID` cookie typically carries only a reference identifier; actual authentication state lives server-side. Seeing the old cookie in DevTools after logout is **insufficient** to conclude an authentication bug; the decisive test is replaying the old ID and observing whether the server still grants access to protected resources.

### Three questions to answer before designing logout

1. **Who decides a request is authenticated?** Session repository, `SecurityContextRepository`, JWT validation, or an external SSO system?
2. **What is the revocation scope?** Current session, another specific device, all devices, or also the session at the Identity Provider?
3. **Which client data needs clearing?** Cookies, HTML/API caches, UI state, origin storage, or only one specific cookie?

Answering these three questions clearly avoids situations where the UI displays "Logged out" while a copied credential still works.

## 3. Lifecycle of a session on the Servlet stack

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Security Servlet
    participant S as Session repository
    B->>F: POST /login + credentials
    F->>S: Create/update session S123 and SecurityContext
    F-->>B: Set-Cookie: JSESSIONID=S123
    B->>F: GET /account + Cookie S123
    F->>S: Look up S123 and context
    S-->>F: Valid session
    F-->>B: 200, protected content
    B->>F: POST /logout + CSRF token + Cookie S123
    F->>S: Invalidate S123, clear context
    F-->>B: 302 /login?logout, may clear cookies and site data
    B->>F: GET /account + old Cookie S123 (if remaining)
    F->>S: Look up S123
    S-->>F: No valid session remaining
    F-->>B: Deny access as a logged-in session
```

In a standard session-based login configuration, Spring Security Servlet's default logout executes `LogoutHandler` instances to invalidate `HttpSession`, clear `SecurityContextHolder`/repository, and clean up remember-me and CSRF tokens if configured, then invokes `LogoutSuccessHandler`.

Distinguish four events:

| Event | Timing and impact |
| --- | --- |
| **Active logout** | Request matches `LogoutFilter`, logout handlers run. Usually `POST /logout` with a valid CSRF token. |
| **Session timeout** | Session stays idle beyond configured duration and expires. No response necessarily tells the browser to clear data. |
| **Revocation by admin / another device** | Server marks or deletes the target session. That device's browser may only learn about it on its next request. |
| **Closing tab, deleting cookie, or closing browser** | Does not trigger server-side logout by default. The session may survive until timeout or revocation; session cookies usually vanish per browser policy, which must not be mistaken for proof of revocation. |

Note: Idle timeout differs from an **absolute lifetime limit**. If you must force re-login after a fixed duration since authentication regardless of activity, design a separate absolute-lifetime policy; configuring idle timeout alone can allow a session to stay alive indefinitely through continuous activity.

## 4. Configuring logout for Spring Security Servlet

The following example applies to a Spring Security 6.x/7.x app using `HttpSecurity`, form login, server-side sessions, and HTTPS:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("APP_PREFERENCE")
                .logoutSuccessUrl("/login?logout")
                .permitAll());

        return http.build();
    }
}
```

Explanation:

- `invalidateHttpSession(true)` requests invalidating the `HttpSession` tied to logout; Spring Security Servlet defaults this to `true`, written explicitly here to clarify policy.
- `clearAuthentication(true)` requests clearing authentication info from the current security context; this also defaults to `true`.
- `deleteCookies("APP_PREFERENCE")` illustrates an **application-specific cookie** requiring extra deletion. It is optional; only declare cookies that actually exist and belong to the app.
- `logoutSuccessUrl("/login?logout")` specifies the post-logout destination. Redirecting does not prove logout succeeded without the server-side cleanup steps.
- `LogoutFilter` orchestrates default handlers; there is no need to create a `@PostMapping("/logout")` controller merely to call `HttpSession.invalidate()`.

Form example on a server-rendered Thymeleaf page:

```html
<form th:action="@{/logout}" method="post">
    <button type="submit">Log out</button>
</form>
```

When Thymeleaf is properly integrated with Spring MVC/Spring Security, the CSRF token is automatically injected into POST forms. Verify the token is sent in real requests. Do not disable CSRF just because a client wants to call logout via JavaScript; if using `fetch`, send the token according to the configured `CsrfTokenRepository`.

**Why isn't `deleteCookies("JSESSIONID")` strictly required?** Spring Security handles server-side session invalidation; clearing the session cookie also depends on the servlet container and how the cookie was set. Some systems observe the old session cookie lingering after logout, which can trigger an "invalid session" message on next visit. If explicit cookie deletion is needed, ensure an expired cookie is emitted with matching `Path`/`Domain`, or consider `Clear-Site-Data` over HTTPS. Regardless of whether the cookie is cleared, **the mandatory requirement is that the old session ID no longer authenticates**.

### Timeout and cookie configuration

For Spring Boot using Servlet sessions, establish baseline policy:

```properties
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

- `timeout=30m` is the idle time before expiration per deployment configuration; not an absolute lifetime.
- `HttpOnly` prevents JavaScript from reading the cookie, but does not replace CSRF defenses.
- `Secure` instructs browsers to send the cookie only over secure connections; production must run HTTPS.
- `SameSite` helps restrict certain cross-site cookie flows; choose based on SSO/embedded-app needs and still maintain separate CSRF protection.

When using Spring Session instead of container sessions, inspect repository timeout/cookie settings and how reverse proxies handle HTTPS. The properties above are guiding examples for Spring Boot Servlet apps and must be checked against your actual stack and version.

## 5. Revoking one session or all sessions across devices

### 5.1. Regular logout targets only the current session

A user may be signed in on a laptop, a phone, and a work browser. `POST /logout` from the laptop normally terminates only **the laptop's current session**; no default mechanism guarantees every other session is terminated.

A "Log out of all devices" feature requires a way to **enumerate and revoke sessions associated with the account**. Implementation depends on the session storage model:

| Architecture | Suitable approach | Conditions to watch |
| --- | --- | --- |
| Single-node in-memory Servlet sessions | Track sessions via `SessionRegistry` and corresponding session concurrency mechanisms. | Default in-memory registry does not represent the entire cluster; marking `expireNow()` may take effect only on the next request. |
| Spring Session with Redis/JDBC and principal-indexed repository | Look up the user's sessions, verify ownership, and call `deleteById(sessionId)`. | Must use a repository supporting principal indexing and consistent session identity across all nodes. |
| Stateless JWT | Revoke tokens via custom design or short TTLs; revoke refresh tokens at the Authorization Server. | No `HttpSession` record to `invalidate()`; clearing cookies/`localStorage` does not revoke a copied JWT. |
| SSO/OIDC sessions | Combine local logout with the Identity Provider's logout flow if required by goals. | The RP (application) session and IdP session are two distinct entities. |

### 5.2. Spring Session: deleting a chosen device's session

When using **Spring Session with a principal-indexed repository** (such as Redis indexed session repository), `FindByIndexNameSessionRepository` lets you fetch an authenticated user's sessions and delete the target record:

```java
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class SessionRevocationService {
    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public boolean revokeOwnedSession(String currentUsername, String sessionId) {
        Map<String, ? extends Session> owned =
            sessions.findByPrincipalName(currentUsername);

        if (!owned.containsKey(sessionId)) {
            return false;
        }

        sessions.deleteById(sessionId);
        return true;
    }

    public int revokeAllSessions(String currentUsername) {
        Map<String, ? extends Session> owned =
            sessions.findByPrincipalName(currentUsername);

        owned.keySet().forEach(sessions::deleteById);
        return owned.size();
    }
}
```

These methods form an **illustrative service**, not a built-in Spring Security endpoint. `currentUsername` must come from a verified `Authentication` or trusted identity source—**never** accepted arbitrarily from a request to delete someone else's session. If building a REST endpoint targeting sessions by ID, enforce CSRF/authorization matching the credential type and verify the session belongs to the current account.

Calling `deleteById` removes the session from the shared store; the revoked device's browser may not know immediately and may still send its old `JSESSIONID` until its next request. If indexes become stale, the repository configuration lacks principal indexing, or concurrent requests are in flight, verify revocation detection in the real application.

With a standard `SessionRegistry`, calling:

```java
sessionRegistry.getAllSessions(principal, false)
    .forEach(session -> session.expireNow());
```

typically means **marking** sessions expired so session-concurrency components enforce it on the next access; it does not physically delete every `HttpSession` immediately. This relies on the corresponding session-monitoring infrastructure (such as `ConcurrentSessionFilter` and concurrency config); do not treat an in-memory `SessionRegistryImpl` as a cluster-wide revocation mechanism.

### 5.3. Limits of "immediate" revocation

If request A already authenticated and began processing before request B revoked the session, A may still complete. Deleting a session does not retroactively undo actions already authorized. For sensitive operations like funds transfers, password changes, or permission grants, the system may need to re-verify session/account status right before executing the action.

Likewise, revocation triggered from another device may only reach a browser when it polls, reloads, or receives a push notification. A UI still showing "logged in" for a few seconds does not necessarily mean the backend still accepts the session. Both states must be tested independently.

## 6. Reactive WebFlux: invalidating WebSession alongside SecurityContext

Spring Security WebFlux has its own pipeline and handler types. Do not use Servlet's `SecurityContextLogoutHandler` for `WebSession`.

Spring Security documentation illustrates combining `SecurityContextServerLogoutHandler` and `WebSessionServerLogoutHandler` to clear both the security context and `WebSession`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

@Configuration
public class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        var handlers = new DelegatingServerLogoutHandler(
            new SecurityContextServerLogoutHandler(),
            new WebSessionServerLogoutHandler());

        return http
            .authorizeExchange(authorize -> authorize
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout.logoutHandler(handlers))
            .build();
    }
}
```

Logout responses, CSRF, and redirects in WebFlux should be verified against your actual `ServerHttpSecurity` setup. Do not cite the snippet alone as proof that WebFlux always auto-invalidates `WebSession` unless the appropriate handlers are wired. If sessions use a shared store, verify deletion directly in the storage backend.

## 7. What cookies, storage, and cache can remain after logout?

### 7.1. Old cookies still being sent

A browser may keep sending an invalidated `JSESSIONID` cookie because it was not deleted or was expired with a mismatched `Domain`/`Path`. The server must refuse to associate that cookie with the prior authenticated session.

Illustrative example:

```http
# Before logout
GET /account HTTP/1.1
Host: admin.example.com
Cookie: JSESSIONID=S123

# After S123 is invalidated, try resending the same cookie:
GET /account HTTP/1.1
Host: admin.example.com
Cookie: JSESSIONID=S123

# Expected: do not return /account content as an authenticated user;
# may return 302 /login or 401 depending on application policy.
```

If the application sets `invalidSessionUrl(...)`, a leftover cookie can redirect the browser to an "invalid session" page even after a normal logout. Resolve this by deleting the cookie with exact scope or adjusting invalid-session handling—never by removing server-side invalidation.

### 7.2. Clearing browser data with Clear-Site-Data

In Servlet, to instruct supporting browsers to proactively clear cookies or storage on logout, add `HeaderWriterLogoutHandler`:

```java
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive;

HeaderWriterLogoutHandler clearBrowserData =
    new HeaderWriterLogoutHandler(
        new ClearSiteDataHeaderWriter(Directive.COOKIES, Directive.STORAGE));

http.logout(logout -> logout.addLogoutHandler(clearBrowserData));
```

This is an **illustrative additive snippet** on the same `HttpSecurity`, not a call to add a second `SecurityFilterChain`. On HTTPS requests recognized as secure, the logout response is expected to contain:

```http
Clear-Site-Data: "cookies", "storage"
```

`"cookies"` has broad reach: as documented on MDN, clearing cookies can affect both the **registered domain and its subdomains**. For instance, `portal.example.com` and `sso.example.com` could both lose cookies, disrupting SSO. `"storage"` clears origin storage such as `localStorage`, `sessionStorage`, IndexedDB, and service worker registrations where supported. Only enable directives whose impact on related apps has been tested.

This header requires a **secure context/HTTPS** and depends on browser support. If a reverse proxy terminates TLS so the Java app sees HTTP, verify trusted forwarded-header configuration so the writer detects the request as secure. Even when the backend emits the header, test that target browsers actually clear the data.

If you only need to delete a single cookie, `logout.deleteCookies("COOKIE_NAME")` or expiring a cookie with exact `Name`, `Path`, and `Domain` controls scope much more cleanly than wiping all cookies for the site.

### 7.3. Cache and stale pages on Back navigation

Spring Security sends cache-restricting headers by default on many responses:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

This lowers the risk of sensitive content lingering in HTTP caches. However, an application may override cache headers, an SPA may hold state in memory, a service worker may use its own caching strategy, or the browser may restore UI via navigation history. Consequently, clicking **Back** may still display prior content without issuing a new network request.

For pages containing sensitive data, combine caching policy, clearing UI state on logout, and re-checking authorization when returning to a view. Every protected API must still verify the session/token on new requests, regardless of whether the client cleared caches.

### 7.4. Multiple tabs and SPAs

One tab may log out while another tab continues rendering in-memory data. In SPAs, upon successful logout you should:

- Clear client state holding user profiles, account data, and cached API responses.
- Remove sensitive app-stored items from storage; avoid blindly wiping unrelated preferences.
- Synchronize logout events across same-origin tabs (for instance via `BroadcastChannel` or `storage` events) and re-check authentication when a tab regains focus.
- Use history replacement navigation where appropriate, without treating client navigation as a server-side security mechanism.

If logout is invoked via JavaScript and fails or returns `403` CSRF, the client should indicate **uncertainty over whether revocation succeeded**, while still hiding currently displayed sensitive data immediately. Avoid claiming "logged out from all devices" when only local client state was cleared.

## 8. Stateless tokens, remember-me, and SSO: cases needing special handling

### JWT and refresh tokens

If an API authenticates using JWT bearer tokens without checking a session, `HttpSession.invalidate()` does not invalidate the JWT. If an access token was copied prior to logout, whoever holds it can keep calling endpoints while its signature and claims remain valid.

Choose mechanisms matching security requirements:

| Mechanism | Affects stolen tokens? | Trade-offs |
| --- | --- | --- |
| Short-lived access tokens | Limits the time window an old token remains usable. | Not immediate revocation; increases refresh traffic. |
| Revocation list by `jti` / token hash | Yes, if every request checks the revocation source. | Adds storage, sync, and lookup overhead; revocation record TTL must cover token lifetime. |
| Auth version tied to user/session | Yes, if every request checks the latest version. | Requires centralized state lookups, especially when caches exist. |
| Opaque tokens + introspection | Can reject revoked tokens at the Authorization Server. | Depends on introspection latency/caching and system setup. |
| Refresh token rotation + token-family revocation | Prevents minting new access tokens from a revoked refresh chain. | Already-issued access tokens stay valid until expiry without extra checks. |

Specifically, **deleting a JWT from `localStorage` only removes the copy on the current client**. It cannot imply tokens issued on the server or held by other clients are unusable. Avoid storing bearer tokens in `localStorage` unless XSS risks and storage strategies have been thoroughly evaluated.

### Remember-me

With form login supporting remember-me, a remember-me cookie can re-authenticate the user after the session expires. Spring Security-managed logout usually triggers the remember-me handler when configured. With persistent remember-me tokens, confirm the corresponding token is deleted from the database and the cookie is expired, especially for "revoke all devices" actions.

### OAuth 2.0 / OpenID Connect

An application can destroy its own local session while the browser still holds an active login session at the Identity Provider. Re-entering the OAuth/OIDC flow can log the user right back in smoothly. These are **two separate session lifecycles**; full ecosystem sign-out may require RP-initiated logout or other IdP-supported logout protocols. The application's `Clear-Site-Data` header does not automatically wipe sessions on another domain owned by the IdP.

## 9. Testing actual effectiveness, not just logout banners

### 9.1. Testing Servlet session invalidation

In a test integrating `MockMvc` and `spring-security-test`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;

// Inside a test class with MockMvc mvc integrated with Spring Security:
@Test
void logoutInvalidatesCurrentHttpSession() throws Exception {
    MockHttpSession session = new MockHttpSession();

    mvc.perform(post("/logout")
            .session(session)
            .with(user("alice"))
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login?logout"));

    assertTrue(session.isInvalid());
}
```

This test proves the session is invalidated inside the `MockMvc` model. It **does not yet prove** the browser cookie was cleared or a distributed session backend was updated. For end-to-end security verification, replay the pre-logout cookie ID on a new HTTP client session and verify protected endpoints deny the previous user's privileges.

### 9.2. Essential test matrix

| Scenario | Action | Expected security result |
| --- | --- | --- |
| Valid logout | `POST /logout` with valid session and CSRF token | Old session revoked; response matches success handler; follow-up requests no longer authenticate with it. |
| Logout missing CSRF | `POST /logout` without token when CSRF enabled | Typically returns 403; no logout side effect occurs. |
| Old cookie replay | Save `JSESSIONID` before logout and resend after logout | Cannot read protected APIs/pages under the old identity. |
| Cookie deleted without logout | Manually delete cookie in browser, then replay captured copy in test client | Demonstrates why client cookie removal is not server session revocation. |
| Revoke another device | Delete device B's session from device A | B loses privilege on its next request; B may show stale UI until reload. |
| Timeout | Leave session idle past timeout | Requests with old session are rejected; browser storage may still remain. |
| Two tabs | Log out in tab A while tab B stays open on old page | New API calls from tab B fail; UI clears state on logout sync/reload. |
| Multi-node/Redis | Log in via node A, revoke on node B, request again via A | Session is revoked consistently across nodes, subject to repository and cache config. |
| Stateless JWT | Delete token on client, then replay captured token | Outcome depends on TTL and actual revocation policy; never assume invalidation by default. |
| Browser data | Receive `Clear-Site-Data` over HTTPS | Verify each cleared data type across target browsers and impact on SSO/subdomains. |

When testing behind reverse proxies/CDNs, inspect actual requests, `Set-Cookie`, `Clear-Site-Data`, and cache headers. Never assert only `302` to the login page: a stub redirect endpoint can return `302` without revoking anything.

### 9.3. Race conditions and edge flows

- **Two concurrent requests:** a sensitive request can pass authentication just before logout revokes the session. Evaluate re-checking status at critical action boundaries.
- **Follow-up request creating a fresh session:** after logout, the browser may receive a new session for anonymous browsing or the login page. Having a new cookie does not mean the old session survived; compare session IDs and verify identity.
- **Session cookie expired while remember-me survives:** the user is re-authenticated automatically; test remember-me handlers and persistent-token policies.
- **Frontend holding offline data:** deleting the server session does not wipe offline copies or downloaded exports; data retention and deletion policies must be designed separately.
- **Offline device:** the server can still revoke the session centrally; the offline client does not learn immediately and may display stale cache. Upon reconnect, verify auth before API calls.

## 10. Diagnosing common issues

| Symptom | Possible cause | How to verify and fix |
| --- | --- | --- |
| Old cookie still accesses API after logout | Logout handler did not run, custom endpoint bypassed `SecurityContextLogoutHandler`, or session store never revoked it. | Inspect `LogoutFilter`, CSRF, repository, then replay old cookie on a fresh request. |
| `JSESSIONID` cookie still visible in DevTools | Cookie not cleared with matching scope; container lets client retain old ID. | Inspect `Set-Cookie`/`Domain`/`Path`; if APIs already reject the old ID, server revocation may already be sound. |
| Account page still appears on Back | DOM, cache, SPA state, or service worker holds old data. | Check `Cache-Control` and client state; fire a fresh API call to distinguish cached view from active access. |
| User logs right back in after logout | Remember-me still active or IdP SSO session never logged out. | Inspect remember-me cookie, persistent tokens, OIDC session, and coordinated logout flow. |
| "Revoke all devices" leaves one node accepting session | Unshared session/registry, stale cache, or calling `expireNow()` only on another node. | Inspect centralized session repository, registry, routing, and state check timing. |
| `Clear-Site-Data` header missing | Backend does not perceive request as secure, or writer not attached to logout. | Verify HTTPS, proxy forwarding headers, and actual response from `POST /logout`. |
| Reactivated with old JWT | JWT not expired and system performs no revocation check. | Add token TTL policy, revoke/denylist/introspection, or switch model as needed. |
| `POST /logout` returns 403 | Missing or invalid CSRF token. | Verify client submits token; keep CSRF enabled when session cookies are sent automatically. |

## 11. Implementation checklist for production systems

Before shipping logout or "log out of all devices," verify:

1. **Authentication sources:** inventory server-side sessions, JWTs, remember-me, and IdPs; each requires its own revocation path.
2. **Logout flow:** use proper Spring Security handlers; protect logout requests with CSRF where needed; do not merely redirect.
3. **Revocation scope:** current session, single device session, all sessions, or also refresh tokens/SSO.
4. **Session storage:** single-node or shared multi-node repository; are revocations observed consistently across all nodes?
5. **Cookies:** check `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and cookie behavior once the session becomes invalid.
6. **Client data:** clear sensitive state and appropriate caches; evaluate `Clear-Site-Data` impact on origin, subdomains, and SSO.
7. **Testing:** replay old session IDs/tokens, multi-tab, multi-device, timeout, CSRF, reverse proxies, and concurrent requests.

Key takeaway to remember: **server-side access revocation** can take effect immediately for subsequent requests, yet cannot magically erase already-loaded content from every memory buffer, tab, screenshot, or offline device. Manage both sides to protect information and give users an accurate view of their sign-out state.

### References

- [Spring Security — Handling Logouts (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): default logout handlers, cookie cleanup, and `Clear-Site-Data`.
- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session invalidation, concurrency, timeout, and `SessionRegistry`.
- [Spring Security — Logout (Reactive)](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): `SecurityContextServerLogoutHandler` and `WebSessionServerLogoutHandler`.
- [Spring Session — Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html): indexed repositories, finding sessions by principal, and deleting sessions.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default `Cache-Control` and security headers.
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data): cookie/storage scopes and browser support.
