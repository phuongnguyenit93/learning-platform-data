# Coordinating Cookie, Session, Cache, and Frontend State Cleanup

Logging out in a web application is more than redirecting users back to the login page. A session can live simultaneously inside **Spring Security**, an **HTTP session** store, browser cookies, **remember-me** mechanisms, HTTP caches, and frontend application state. Clearing only one layer leaves users seeing stale data, lets another tab keep using the session, or triggers silent auto-re-authentication.

This lesson belongs to the **Login and Logout** chapter of **SPRING_SECURITY_HTTP_PROTECTION**. Its focus is coordinating HTTP and browser protection layers in Spring Security across both Servlet and Reactive stacks, observing browser results, testing logout paths, and diagnosing mismatches between server state and frontend state.

## 1. Identifying Exactly What Needs to Be Cleared

Before designing a logout flow, separate the state layers and who holds authority to revoke each one.

| State layer | Example | Who handles it | Post-logout expectation |
|---|---|---|---|
| Security context | Authentication in SecurityContext | Spring Security | Subsequent requests are no longer recognized as the old user |
| HTTP session | HttpSession, WebSession, session in Redis | Server or session store | Old session ID can no longer open an authenticated session |
| Authentication cookies | JSESSIONID, SESSION, remember-me, app cookies | Server emits Set-Cookie; browser stores | Matching cookies expire; linked credentials are invalidated |
| Login tokens | Access token, refresh token, opaque token | Issuing server/token store and client | Revocable tokens are revoked; self-contained tokens rely on expiration or denylists |
| HTTP cache | HTML, profile JSON, private API data | Server/proxy/browser | Sensitive responses are never stored for reuse |
| Frontend state | Stores, JS memory, localStorage, sessionStorage, IndexedDB | Frontend app | Holds no stale user data or old credentials |
| Service Worker-managed caches | Cache Storage, offline response copies | Service Worker/frontend | Private entries are purged from app caches |
| External state | IdP/OIDC sessions, other devices and tabs | IdP, session management, other clients | Handled according to the published logout scope |

**Distinguishing three operations:** *deleting cookies* removes what the browser sends; *invalidating sessions* makes the server reject old sessions; *clearing frontend data* removes displayed or locally persisted data. All three complement each other. A deleted session cookie does not guarantee the Redis session is destroyed, and a destroyed server session does not clear profiles stored in `localStorage`.

### Defining Scope Before Implementation

- **Log out current tab:** ask the backend to destroy the active session and wipe app data in this tab.
- **Log out all tabs on the same origin:** broadcast a signal so sibling tabs clear stores and navigate; browser signals only sync UI, while the server enforces real authentication.
- **Log out all devices:** requires business logic revoking every session/token for the account; invalidating only the current `HttpSession` does not do this.
- **Log out of SSO:** evaluate the Identity Provider (IdP) session separately; local app logout does not mean IdP logout.

## 2. Logout Execution Order for Cookie-Based Sessions

For session- and cookie-based apps, the flow typically runs as:

1. Frontend blocks new mutations and hides sensitive data while the request is in flight.
2. Browser sends **POST /logout** carrying current cookies and a valid CSRF token when CSRF is enabled.
3. Spring Security clears `SecurityContext`, invalidates the active HTTP session, and runs configured `LogoutHandler` instances, including remember-me cleanup if enabled.
4. Server emits expiration headers for app-specific cookies and returns success, such as **204 No Content** for SPAs.
5. Only after receiving success does the frontend confirm logout: wipe stores and related storage, notify same-origin tabs, and navigate via history replacement.
6. When the user returns to a protected page, the backend always enforces fresh authentication; stale data is never served from private caches.

~~~mermaid
sequenceDiagram
    actor U as User
    participant F as Frontend / browser
    participant S as Spring Security
    participant D as Session store
    U->>F: Select sign out
    F->>F: Hide data and lock sensitive actions
    F->>S: POST /logout + cookie + CSRF
    S->>S: Run LogoutHandlers, clear SecurityContext
    S->>D: Invalidate current session
    S-->>F: 204 + expired Set-Cookie (if any)
    F->>F: Clear state and private data
    F->>F: Notify same-origin tabs
    F-->>U: Navigate to sign-in screen
~~~

If the connection drops, the frontend may not know whether the server destroyed the session. In that state, **hide sensitive data, report unconfirmed status, and allow retrying**; never report logout succeeded merely because `localStorage` was cleared. If parallel requests are running, protected APIs still validate sessions at execution time. A request that finished before session invalidation cannot be "undone" by logging out afterward.

## 3. Spring Security Servlet Configuration

In Servlet apps using form login and `HttpSession`, Spring Security handles logout through **LogoutFilter**. With CSRF enabled (standard default), logout requires POST. HTML forms can embed the framework-generated CSRF field; SPAs send the token in a header matching the active `CsrfTokenRepository`.

The example below uses Spring Security lambda DSL returning HTTP 204 so the frontend controls navigation. The **`UI_HINT`** cookie is an illustrative non-authentication app cookie previously created with `Path=/`.

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .addLogoutHandler((request, response, authentication) -> {
                    ResponseCookie expiredHint = ResponseCookie
                        .from("UI_HINT", "")
                        .path("/")
                        .httpOnly(true)
                        .secure(true)
                        .sameSite("Lax")
                        .maxAge(Duration.ZERO)
                        .build();
                    response.addHeader(
                        HttpHeaders.SET_COOKIE,
                        expiredHint.toString()
                    );
                })
                .logoutSuccessHandler(
                    new HttpStatusReturningLogoutSuccessHandler(
                        HttpStatus.NO_CONTENT
                    )
                )
                .permitAll());

        return http.build();
    }
}
~~~

Key takeaways when applying this:

- **`invalidateHttpSession(true)`** invalidates the current request's `HttpSession`, including its data in a properly configured session store. Spring Security clears `SecurityContext` during logout; **`clearAuthentication(true)`** makes that explicit.
- **`LogoutHandler`** adds cleanup required before responding success, such as expiring app cookies or revoking server-side refresh tokens. Avoid throwing unhandled exceptions inside handlers if that breaks logout responses.
- **`HttpStatusReturningLogoutSuccessHandler`** returns 204, fitting fetch-based logout. For server-driven MVC navigation, choose **`logoutSuccessUrl("/login?logout")`** instead of a 204 success handler.
- **`permitAll()`** opens the logout endpoint per authorization rules. It does not skip CSRF checks: POST logout without a valid token still gets blocked with 403.
- Here only **`UI_HINT`** is expired because its `Path` scope is known. For **`JSESSIONID`**, `deleteCookies("JSESSIONID")` can be considered, though session-cookie deletion depends on `Path`/`Domain` and the servlet container; server-side session invalidation remains the mandatory control.

When **remember-me** is configured, Spring Security registers remember-me cleanup in the logout flow. Verify the active remember-me mechanism deletes its cookie and, for persistent tokens, deletes server token records. If a remember-me cookie stays active, subsequent requests can silently re-authenticate even though the old `HttpSession` was destroyed.

### Expiring Cookies Must Match Exact Scope

To delete a cookie via `Set-Cookie`, the server must send the exact **name**, **Path**, and **Domain** used when creating it, alongside **`Max-Age=0`** or a past `Expires` date. An omitted `Domain` (host-only) differs from a cookie created with an explicit `Domain`. `Secure`, `HttpOnly`, and `SameSite` must align with cookie policy, though they never substitute for matching name/Path/Domain. Partitioned cookies may also require matching partition keys.

HTTP example when the app cookie originally used `Path=/`:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: UI_HINT=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Never try deleting **HttpOnly** cookies from JavaScript: browsers intentionally block JS from reading or modifying HttpOnly cookies. The server must emit expired `Set-Cookie` headers. Conversely, emitting expired `Set-Cookie` does not revoke server sessions or tokens if those remain valid.

## 4. HTTP Caching and Private Page Data

Logout cannot "recall" content users already saw or downloaded. Therefore, for HTML containing personal data, authenticated API JSON, and other sensitive responses, enforce cache policies **when originally serving the data**.

| Header or mechanism | Practical meaning |
|---|---|
| `Cache-Control: no-store` | Instructs compliant caches never to store the response; primary choice for sensitive private content |
| `Cache-Control: no-cache` | Permits storing yet requires revalidation before reuse; **does not mean** do not store |
| `Cache-Control: private` | Allows private browser caches to store; insufficient when avoiding sensitive persistence |
| `Pragma: no-cache, Expires: 0` | Mainly legacy compatibility; never replaces `no-store` |
| `Clear-Site-Data` | Requests browser to clear selected site data after response; support and impact scope vary |

Spring Security Servlet normally adds anti-cache headers on responses through its filter chain. Still, **verify actual headers** whenever controllers set `Cache-Control` manually, behind reverse proxies/CDNs, on file downloads, or on APIs outside the security filter chain. Explicit controller example:

~~~java
@GetMapping("/api/me")
ResponseEntity<UserDto> currentUser(Authentication authentication) {
    UserDto profile = userService.load(authentication.getName());
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(profile);
}
~~~

This controller only shows where to attach the header; `UserDto` and `userService` are app-specific business classes. Behind proxies/CDNs, verify they never mis-cache responses across cookies or `Authorization` headers. Apply cache policies on sensitive responses when fetched, not only when the user clicks logout.

### When to Use Clear-Site-Data?

For apps on a dedicated origin, consider adding **`Clear-Site-Data`** to the logout response via `HeaderWriterLogoutHandler`:

~~~java
// Relevant imports:
// HeaderWriterLogoutHandler
// ClearSiteDataHeaderWriter
// static import ClearSiteDataHeaderWriter.Directive.*;

.addLogoutHandler(new HeaderWriterLogoutHandler(
    new ClearSiteDataHeaderWriter(CACHE, STORAGE, COOKIES)
))
~~~

This is an **optional enhancement**, not a requirement for valid logout. Enable it only after verifying browser support and checking impact on sibling apps sharing the origin or domain. **`COOKIES`** can broadly impact domain cookies; **`STORAGE`** can wipe offline features or sibling apps on the same origin; **`CACHE`** can increase asset reload traffic. Never treat this header as a replacement for session invalidation, token revocation, or frontend private-cache cleanup.

### Back Button, BFCache, and Navigation History

Some browsers restore pages from **back-forward cache (bfcache)** when pressing Back, briefly displaying stale UI even though new API calls fail. Best practices:

- Use **`location.replace(...)`** after successful logout so the prior screen does not remain a normal history step.
- Clear sensitive store data and broadcast to sibling tabs; never rely solely on `no-store` to clear every form of page memory.
- When a page restores (e.g., `pageshow` with `persisted=true`), recheck auth state, wipe state if invalid, and redirect to login.
- Always protect backend APIs: a lingering screen must never call protected APIs using a destroyed session.

## 5. Synchronizing Frontend State During Logout

For SPAs, request ordering and outcomes matter more than firing arbitrary cleanup calls. The example below assumes the server returns **204** and the page template emits the CSRF token and header name in two meta tags. Storage key names are illustrative; replace them with your app's real inventory.

~~~html
<meta name="_csrf" content="TOKEN_RENDERED_BY_SERVER">
<meta name="_csrf_header" content="X-CSRF-TOKEN">
~~~

~~~javascript
let currentUser = null;
let accessTokenInMemory = null;
let logoutInProgress = false;

const authChannel = typeof BroadcastChannel !== "undefined"
    ? new BroadcastChannel("app-auth")
    : null;

function clearClientAuthState() {
    currentUser = null;
    accessTokenInMemory = null;

    localStorage.removeItem("app:user");
    sessionStorage.removeItem("app:private-form");

    // In React/Vue/Angular: reset auth store, query cache, and router state.
    // For private IndexedDB/Cache Storage: delete app-owned entries.
}

authChannel?.addEventListener("message", (event) => {
    if (event.data?.type === "LOGGED_OUT") {
        clearClientAuthState();
        window.location.replace("/login");
    }
});

async function logout() {
    if (logoutInProgress) return;
    logoutInProgress = true;

    // UI layer must hide sensitive data and lock actions right here.
    const csrfToken = document.querySelector(
        'meta[name="_csrf"]'
    )?.content;
    const csrfHeader = document.querySelector(
        'meta[name="_csrf_header"]'
    )?.content;

    try {
        if (!csrfToken || !csrfHeader) {
            throw new Error("Missing CSRF token for logout request");
        }

        const response = await fetch("/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: { [csrfHeader]: csrfToken }
        });

        if (response.status !== 204) {
            throw new Error("Logout HTTP " + response.status);
        }

        clearClientAuthState();
        authChannel?.postMessage({ type: "LOGGED_OUT" });
        window.location.replace("/login?logout");
    } catch (error) {
        clearClientAuthState();
        // Display error and retry action; server logout is unconfirmed.
        throw error;
    } finally {
        logoutInProgress = false;
    }
}
~~~

This sample shows the backend–frontend contract; wire it into your UI to mask data, show errors, and clear framework stores/caches. If the request fails or drops offline, the app can wipe local data to reduce exposure while retaining **"server logout unconfirmed"** status and offering a retry. Never display "signed out successfully" merely because the UI looks empty.

**CSRF token:** the header name must match active config. With `CookieCsrfTokenRepository`, the header is commonly **X-XSRF-TOKEN**; with other repositories it may be **X-CSRF-TOKEN**. Tokens can refresh across login/logout. Fetch fresh tokens per backend contract before the next login or state-changing request. Never disable CSRF just to make logout "work."

**Multiple tabs:** `BroadcastChannel` updates same-origin tabs right after logout. Where unsupported, use `storage` events with a signal key or revalidate sessions on tab focus. Tab sync improves UX without replacing server-side invalidation. Tabs on other origins will not receive `BroadcastChannel`.

**Service Workers and persistent storage:** if the app intentionally caches private APIs, namespace caches by purpose, clear matching entries on logout, and avoid caching sensitive responses at all. Never unconditionally wipe all `localStorage`, `IndexedDB`, or `Cache Storage` on shared origins, as that breaks valid data for sibling features or apps.

## 6. Equivalent Implementation for WebFlux / Reactive

In Spring Security Reactive, apps use **SecurityWebFilterChain**, **WebSession**, and **ServerLogoutHandler** types. Never use Servlet's `SecurityContextHolder` or `HttpSession` to manage WebFlux sessions. Actively verify that both the security context is cleared and `WebSession` is invalidated under your active context/session repositories.

The example below composes a security-context-clearing handler with a `WebSession`-invalidating handler and returns HTTP 204:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.HttpStatusReturningServerLogoutSuccessHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.ServerLogoutHandler;
import org.springframework.web.server.WebSession;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    ServerLogoutHandler clearContext = new SecurityContextServerLogoutHandler();
    ServerLogoutHandler invalidateSession = (exchange, authentication) ->
        exchange.getExchange().getSession().flatMap(WebSession::invalidate);

    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .logout(logout -> logout
            .logoutHandler((exchange, authentication) ->
                clearContext.logout(exchange, authentication)
                    .then(invalidateSession.logout(exchange, authentication)))
            .logoutSuccessHandler(
                new HttpStatusReturningServerLogoutSuccessHandler(
                    HttpStatus.NO_CONTENT
                )
            ))
        .build();
}
~~~

If using a custom **ServerSecurityContextRepository**, the context-clearing handler must target that exact repository. Test follow-up requests with the old session cookie to confirm Authentication cannot be restored. Custom cookie cleanup and SPA state rules match Servlet's contract; Reactive APIs use **ServerWebExchange** and reactive response cookies.

Never write a handler that invalidates only `WebSession` while accidentally replacing the `SecurityContext`-clearing handler. When customizing the logout pipeline, cover both. In WebFlux, verify CSRF and POST-logout rules against your active config.

## 7. Additional Logout Scenarios to Handle

### Sessions in Redis or Multiple Nodes

When using **Spring Session** with Redis or a distributed store, invalidating the active session must update the exact shared store read by all nodes. Test across two nodes: log out on Node A, then call an API on Node B with the old session cookie. If Node B still succeeds, inspect shared session repository config, deletion propagation, and local caches; deleting browser cookies alone is insufficient.

### JWT, Opaque Tokens, and Refresh Tokens

**Stateless apps using Bearer tokens** may not use `HttpSession` at all. `invalidateHttpSession` cannot invalidate already-issued JWTs. Logout must revoke refresh tokens at the token store, revoke opaque tokens if supported, and enforce short lifetimes, denylists, or equivalent revocation for access tokens. Self-contained JWTs remain verifiable until expiration without extra revocation controls. Clearing tokens from frontend memory only stops the current client from sending them.

### SSO/OIDC

Local logout and **Identity Provider** logout are distinct operations. With OIDC, use RP-Initiated Logout (such as **OidcClientInitiatedLogoutSuccessHandler** when configured) or front-channel/back-channel logout if supported by the provider. Decide upfront whether logout ends only the local app session or the global SSO session so users do not unexpectedly lose sessions in sibling apps.

### Frontend and Backend on Different Origins

If the SPA and API sit on separate origins, `fetch` may need **`credentials: "include"`**, and the backend must configure CORS with explicit allowed origins and credentials enabled. Cross-site cookies may require `SameSite=None` and `Secure`. CORS never replaces CSRF: provide compatible CSRF token issuance and validation. Origin-owned cookies must be expired within that origin/domain's permitted scope.

### Signing Out of All Devices

Invalidating the current session does not revoke sessions on a phone, another computer, or issued refresh tokens. If the product offers "sign out of all devices," the backend must enumerate and revoke all account-bound sessions/tokens, account for eventual consistency in distributed stores, and test across multiple independent clients.

## 8. Layer-by-Layer Testing

Seeing the login screen after logout is never sufficient. Test across HTTP, session stores, and browsers:

| Scenario | How to test | Expected outcome |
|---|---|---|
| Valid logout | Log in, send POST `/logout` with valid CSRF and cookie | Returns 204 per example; session destroyed; app cookies expired |
| Missing CSRF | POST `/logout` with CSRF enabled yet no token | Request rejected (usually 403); session stays intact |
| Reusing old session | Save session cookie, log out, resend cookie to protected API | Access denied under old identity; 401/302 per login mechanism |
| Remember-me | Log in with remember-me, log out, send new request | Does not auto-reauthenticate from leftover remember-me token |
| Private content | Open profile before and after logout, inspect Network | Private responses carry `no-store`; API refuses profile with revoked session |
| Two tabs | Open same account in two tabs; log out in Tab A | Tab B clears state/navigates, and server rejects old-session requests |
| Back/bfcache | Log out, then press Back or restore tab | UI avoids keeping private data visible; auth state revalidates |
| Failed request | Cut network right on logout | UI hides data, warns logout unconfirmed, and allows retry |
| Distributed session | Log in on Node A, log out on A, call Node B with old cookie | Node B rejects the invalidated session |
| Bearer/OIDC | Retry old refresh token or restart SSO post-logout | Matches designed token and IdP revocation scope |

With **MockMvc**, start by verifying CSRF and configured endpoint status codes:

~~~java
mockMvc.perform(post("/logout"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/logout").with(csrf()))
    .andExpect(status().isNoContent());
~~~

These two calls only verify endpoint request/response rules; they **do not prove the old session was destroyed**. To test properly, sign into a real session, retain the cookie/session ID, log out, and attempt to reuse that identifier against a protected resource. In WebFlux, do the same with `WebTestClient` and WebFlux security test helpers.

When testing in browser DevTools, inspect **Network → Headers** for logout and private API responses, **Application/Storage → Cookies**, Local Storage, and Cache Storage. Note that DevTools shows final cookie state; to diagnose Path/Domain mismatches, inspect both the original **`Set-Cookie`** header and expiration headers sent on logout.

## 9. Troubleshooting Common Symptoms

| Symptom | Causes to check | Resolution |
|---|---|---|
| Logout returns 403 | Missing CSRF token, wrong header name, stale token | Check `CsrfTokenRepository` and active header/token; send valid POST |
| Page navigated to login yet APIs still work | Frontend-only logout navigation; server session/token still valid | Ensure requests hit `LogoutFilter`/`LogoutWebFilter` and real revocation runs |
| Cookie stays in browser | Wrong Path/Domain on deletion; container-managed cookie; re-issued cookie | Compare creation vs deletion `Set-Cookie`; check requests/responses post-logout |
| Auto-logs back in right after logout | Active remember-me or SSO/IdP session | Revoke persistent tokens / align IdP logout scope per policy |
| Back button displays old profile | Store/bfcache/SPA history retains data | Clear stores, replace history, revalidate on restore; enforce server API auth |
| Sibling tab still displays data | Missing `BroadcastChannel`/`storage` event or listener | Broadcast logout and revalidate session on tab focus |
| Logout works on Node A yet Node B accepts session | Desynchronized session store, TTL/replication, or stale auth cache | Inspect distributed session repository and cross-node invalidation |
| Another app loses data after logout | Overbroad `Clear-Site-Data` or blanket origin storage clear | Delete only app-namespaced keys/caches; narrow header directives |

### Integrated Practice Scenario

Suppose an e-commerce app uses Spring MVC, Redis sessions, a `UI_HINT` cookie, an SPA frontend, and two simultaneously open tabs. Business requirements: signing out from any tab stops all same-origin tabs from showing old orders, the old session ID cannot call APIs, yet non-sensitive offline catalog data remains intact.

A sound implementation uses Spring Security logout to invalidate the Redis session and clear `SecurityContext`, returns 204 while expiring `UI_HINT` with exact `Path`, enforces `no-store` on order APIs, wipes only order-holding stores and caches, broadcasts via `BroadcastChannel` so sibling tabs update, and tests the old session ID against a different node. Avoid `Clear-Site-Data: "storage"` when valid non-sensitive offline data on the same origin must be preserved.

**Completion criteria:** post-logout, new requests from both Tab A and Tab B fail to access protected APIs with the old session; neither tab displays stale profiles/orders; cached views do not return via Back; remember-me and SSO honor the defined scope; and network errors during logout report unconfirmed status clearly instead of faking success.
