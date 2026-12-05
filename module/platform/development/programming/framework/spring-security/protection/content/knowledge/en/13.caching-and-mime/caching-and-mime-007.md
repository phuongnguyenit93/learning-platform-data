# Post-Logout Data Exposure and Cache Policy Limits

## 1. Why Can Data Still Be Visible After Logging Out?

A user opens `/account`, views personal information, and clicks **Log out**. The application destroys the server-side session, yet the next person using the same browser presses **Back** and still sees the previous user's name, balance, or orders. This can originate from multiple places: the browser's HTTP cache, SPA state remaining in JavaScript memory, the back/forward cache (bfcache), data in `localStorage`/`IndexedDB`, a cache created explicitly by a service worker, or a reverse proxy/CDN that cached a response under the wrong policy.

**A successful server-side logout does not automatically mean every copy of the data has vanished from the device.** Conversely, seeing the UI display an old state snapshot **does not prove** the session is still valid. Two questions must be verified independently:

1. **Access control:** After logout, can the old session/token still call protected endpoints?
2. **Displayed or stored data:** Do the browser or intermediary layers still serve or render old sensitive data?

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. It focuses on protecting post-logout data with Spring Security on **Servlet and Reactive**, explaining the boundaries of `Cache-Control`, coordinating logout with session protection, and designing realistic browser/CDN tests. Other layers such as CSRF, CORS, CSP, HSTS, HTTP firewall, and `X-Content-Type-Options: nosniff` remain important, yet do not replace cache policies and authentication lifecycle management.

After this lesson, you will be able to:

- Distinguish **HTTP cache**, **bfcache**, **SPA state**, **Web Storage**, **service worker**, and **shared cache**, and identify which mechanisms can retain data after logout.
- Explain why `Cache-Control: no-store` prevents HTTP caches from storing sensitive responses without guaranteeing deletion of everything already rendered on screen.
- Configure and verify logout properly in Spring Security Servlet/WebFlux, including sessions, security context, and client-side data.
- Use `Clear-Site-Data` thoughtfully, accounting for scope, browser support, and impact on same-site applications.
- Test Back/Forward, multiple tabs, session expiration, account switching, CDNs, and revoked tokens without mistaking a `304` response for user authentication.
- Diagnose layer by layer when a stale page remains visible after logout.

## 2. State Model to Protect on Logout

Suppose Alice is logged in and the browser is currently displaying her invoices page:

```mermaid
flowchart TD
    A["Alice opens /account/invoices"] --> B["Spring Security authenticates + authorizes"]
    B --> C["Returns HTML/API with Alice's data"]
    C --> D["Browser renders UI"]
    D --> E{"Alice logs out"}
    E --> F["Server invalidates session / revokes credentials appropriately"]
    E --> G["Client clears sensitive data in state/storage"]
    E --> H["Cache policy / Clear-Site-Data if applied"]
    F --> I["All protected GETs after logout must be rejected"]
    G --> J["Back, tab switch, account switch do not leak old state"]
    H --> J
```

**No single action solves the entire problem.** For example, calling `session.invalidate()` alone does not erase a JavaScript object held in an open tab; calling `localStorage.clear()` alone does not revoke a session cookie still accepted by the server; emitting `no-store` alone does not force a custom service worker to purge `CacheStorage`.

### 2.1. Table of Persisting Data Locations

| Where data is held | Example | Handled directly by `Cache-Control: no-store`? | What must happen on logout |
| --- | --- | --- | --- |
| **Browser private HTTP cache** | Body of `GET /api/me` response | **Yes**, for compliant caches when header was present initially | Emit `no-store` on sensitive responses; verify final headers |
| **Shared HTTP cache** | Reverse proxy/CDN caching account HTML | **Yes** per spec, if proxy complies | `no-store` plus cache bypass for authenticated routes; purge wrongly stored entries |
| **Back/forward cache (bfcache)** | Snapshot of entire page, suspended DOM and JS | **Not guaranteed** | Check state on `pageshow`, clear sensitive content, test Back/Forward |
| **Running SPA state** | Redux, Zustand, React Query, Angular services, JavaScript objects | **No** | Clear identity-bound caches/stores; replace layout with login view |
| **Web Storage** | `localStorage`, `sessionStorage`, `IndexedDB` | **No** | Delete keys and databases containing sensitive data per design |
| **Service worker CacheStorage** | Runtime cache of `/api/account` written by PWA | **Not automatically** | Exclude private APIs from runtime caching; delete old entries on logout |
| **Session cookies** | `JSESSIONID`, custom auth cookies | **No** | Invalidate session on server; clear cookies with matching Domain/Path/SameSite |
| **Access/refresh tokens** | Bearer tokens in memory/cookie/storage | **No** | Clear client tokens, revoke tokens/refresh tokens server-side where supported |
| **Downloaded files, screenshots, logs** | PDF downloads, screenshots, proxy logs | **No** | Download governance policies, data lifecycle, and independent access controls |

If sensitive data was already cached before the application began emitting `no-store`, **new response headers do not retroactively purge** that stored entry. When remediating an incident, address both pre-existing caches and open tabs.

## 3. What `no-store` Can and Cannot Do

Spring Security emits anti-cache headers by default:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

The **`no-store`** directive instructs RFC 9111-compliant HTTP caches not to store any part of the response for reuse. `no-cache` allows storage but requires revalidation; `max-age=0` gives zero positive freshness; `must-revalidate` constrains using stale entries. `Pragma` and `Expires` mainly provide legacy compatibility.

For private endpoints, an explicit policy is easiest to verify:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"user":"alice","email":"alice@example.com"}
```

### 3.1. Three Essential Limitations

**First limitation: already-rendered data persists.** An SPA can retain an object containing an email in memory or the DOM after logout. The HTTP cache plays no part in what React/Angular/Vue components currently render.

**Second limitation: HTTP cache is not bfcache.** The back/forward cache can temporarily keep an entire running page alive to restore during history navigation. Chrome has expanded bfcache eligibility to some `Cache-Control: no-store` pages when safety conditions permit; cookie changes and certain authentication signals may evict a page under browser-specific heuristics, yet this must not be treated as a universal guarantee across all browsers/versions. Always test and design safe restore handling in the UI.

**Third limitation: non-compliant or non-HTTP caches.** A CDN may have forced-cache rules, and a service worker can explicitly call `cache.put()` even for sensitive responses. `no-store` is necessary for HTTP caching, but it is not a mechanism that clears all storage or compensates for broken edge configs.

### 3.2. Never Substitute `private` or `no-cache` for `no-store` on Confidential Content

```http
Cache-Control: private, no-cache
```

This policy **still permits the browser to store the body**, provided it revalidates on reuse and shared caches do not store it. It may fit low-sensitivity UI settings; it is usually **unsuitable** for balances, invoices, customer lists, or account info that the next user on a shared machine must never see.

```http
Cache-Control: private, max-age=60
```

The browser can reuse the fresh response for up to roughly 60 seconds without contacting the server. Where logout or permission revocation must take immediate effect on displayed content, avoid applying freshness lifetimes to that data.

### 3.3. `Clear-Site-Data` Differs from `no-store`

`no-store` governs **whether a new response may be stored** in HTTP caches. `Clear-Site-Data` is **a signal asking the browser to delete already-stored data** within the specified site/origin and data categories, on supporting browsers. The two headers complement each other; `Clear-Site-Data` does not replace invalidating sessions or tokens on the server.

## 4. Successful Logout Must Terminate Server-Side Access

Before tackling stale screens, prove old credentials can no longer retrieve data.

### 4.1. Logout Using HTTP Sessions in Servlet

With Spring Security Servlet and properly configured default logout, a `POST /logout` request with a CSRF token (when CSRF is enabled) invokes `LogoutHandler` instances. Default tasks include invalidating the HTTP session, clearing `SecurityContext` and its repository, cleaning up remember-me/CSRF state as configured, and redirecting to `/login?logout`.

`GET /logout` is typically a logout confirmation page when CSRF is enabled; **never design a state-changing GET link just for UI convenience**. Use POST with a CSRF token following the configured flow.

After logout, the server must reject new requests carrying the old session:

```http
GET /api/account/me HTTP/1.1
Cookie: JSESSIONID=<old-session>
```

The exact response depends on the auth setup: an API may return `401 Unauthorized`, while a form-login app may redirect `302` to the login page. The goal is **never returning Alice's body again**. A response served from browser cache must never be used to infer whether the server accepted or rejected credentials: verify an actual request reaching the origin.

### 4.2. Reactive Logout and WebSession

In Spring Security WebFlux, default logout clears the security context repository and CSRF token per configuration. **If the application uses `WebSession` and wants to invalidate `WebSession` on logout**, Spring Security documentation instructs composing `WebSessionServerLogoutHandler`. Do not assume WebFlux automatically mirrors Servlet's `HttpSession` invalidation without verifying configuration.

### 4.3. Token-Based Authentication and SSO

With **self-contained** bearer JWTs lacking state lookup, simply deleting the JWT from the browser **does not cryptographically invalidate a copied JWT**. If immediate revocation is required, use an appropriate mechanism: short lifetimes, a denylist/revocation store, session keys or versioning, opaque tokens via introspection, and refresh token revocation. Account for propagation delay across nodes and token-validation caches.

Logging out of the application does not necessarily log out of every session at an Identity Provider (OIDC/SAML/SSO). If single logout is required, coordinate the logout protocol with the IdP and confirm return flows do not silently re-authenticate unintentionally.

| Login mechanism | What must be verified after logout |
| --- | --- |
| Form login + server session | Session invalidated, SecurityContext cleared, session cookie rejected |
| Remember-me cookie | Remember-me cookie/token removed or invalidated appropriately |
| Stateless bearer JWT | Token/refresh token no longer used by client; if immediate revocation is required, backend enforces revocation |
| OAuth2/OIDC SSO | Local logout and IdP logout if required; safe redirect callback handling |
| WebFlux + WebSession | Security context/CSRF cleared; WebSession invalidated as configured |

**Never treat hiding UI or showing a "Logged out successfully" message as security verification.** Re-test protected endpoints using the exact old credentials.

## 5. Clearing Browser Data with `Clear-Site-Data`

`Clear-Site-Data` is a response header allowing a website to ask supporting browsers to wipe certain classes of stored data. Example:

```http
HTTP/1.1 204 No Content
Clear-Site-Data: "cache", "storage"
Cache-Control: no-store
```

Key directives:

| Directive | Requested effect | Considerations |
| --- | --- | --- |
| `"cache"` | Clears local caches in scope, including browser HTTP cache; certain bfcache/prerender behaviors depend on browser | Does not affect CDN/proxy caches |
| `"storage"` | Clears DOM storage such as `localStorage`, `sessionStorage`, `IndexedDB`, service worker registrations, etc., per browser support | Can wipe offline data or unsynced local state |
| `"cookies"` | Requests deleting cookies and certain related HTTP credentials; can affect registered domain and subdomains | **May log out other applications on the same site/domain** |
| `"executionContexts"` | Requests reloading matching browsing contexts | Support and reload timing vary by browser |
| `"*"` | Requests clearing all supported data groups | Broadest scope; use only when product policy accepts the blast radius |

Values must be syntactically valid **double-quoted strings**, e.g., `"cache"` rather than `cache`. The header requires **HTTPS/secure context**, and browser compatibility varies. Browsers may ignore unsupported partial directives; never treat this header as sole proof that deletion occurred.

### 5.1. Choosing an Appropriate Scope

For an account management app running standalone at `https://account.example.com`, consider `"cache", "storage"` to purge client-side stores that should not survive logout. If clearing auth cookies and cross-subdomain impact on the registered domain has been evaluated, `"cookies"` may be added.

**Caution:** `"cookies"` can affect other subdomains under the same registered domain. Evaluate this carefully if `app.example.com` and `admin.example.com` have separate logins; wiping all site cookies can disrupt sessions or experiences in sibling apps.

Do not send `Clear-Site-Data: "*"` routinely on every response. It is designed for events like logout or intentional data erasure; emitting it on normal APIs causes browsers to repeatedly wipe storage, breaking stateful functionality.

### 5.2. `Clear-Site-Data` Does Not Solve Everything

Even when processed by the browser, keep in mind:

- It does not revoke leaked JWTs or un-invalidated server sessions.
- It does not purge entries stored in a CDN or reverse proxy.
- It does not delete files the user saved to Downloads, screenshots, or external system logs.
- It does not guarantee identical cleanup across all browsers and versions.
- If logout occurs only in Tab A, Tab B may still display old UI in DOM/memory; design cross-tab coordination and re-check state when tabs resume.
- If frontend and API run on **two different origins**, the header on one origin's response does not automatically clear all data on the other origin.

## 6. Spring Security Servlet: Logout with Browser Cache Cleanup

Example Spring Security app using sessions: `/api/account/me` requires authentication; logout occurs via `POST /logout`; the app emits `Clear-Site-Data` on the logout response.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        var clearBrowserData = new HeaderWriterLogoutHandler(
            new ClearSiteDataHeaderWriter(Directive.CACHE, Directive.STORAGE));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/account/**", "/account/**")
                    .authenticated()
                .anyRequest().permitAll())
            .logout(logout -> logout
                .addLogoutHandler(clearBrowserData)
                .logoutSuccessUrl("/login?logout"));

        // Keep default CSRF and security headers.
        return http.build();
    }
}
```

This example uses `ClearSiteDataHeaderWriter` from Spring Security. When POST logout succeeds, `HeaderWriterLogoutHandler` writes the header so clients can clear cache and storage. Depending on the app, `Directive.COOKIES` or `Directive.ALL` may be chosen after evaluating scope. For apps with critical offline state, avoid blindly wiping `STORAGE`; clear sensitive frontend keys selectively instead.

The security filter chain still handles default logout. **Do not write a custom `@PostMapping("/logout")` controller just to call `session.invalidate()`**, as doing so easily skips cleaning up security context, remember-me, or CSRF state.

### 6.1. Setting `no-store` on Account Responses

Ensure personal responses carry an explicit policy even if the app sets some cache headers elsewhere:

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/account/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

`ResponseEntity.ok().cacheControl(CacheControl.noStore())` sets `Cache-Control: no-store`. In Spring Security, when the application sets its own cache header, the default writer does not necessarily add `Pragma`/`Expires`. Never assume the response is unsafe just because `Pragma` is absent: **`no-store` is the primary directive for modern HTTP caches**.

For server-rendered HTML content, apply an appropriate policy to the private HTML response itself, not only to JSON APIs fetched afterward.

### 6.2. API Returning 204 After Logout for SPAs

If an SPA expects an explicit status code instead of a redirect, use Spring Security's status-returning success handler:

```java
// Inside http.logout(...) configuration:
.logout(logout -> logout
    .addLogoutHandler(clearBrowserData)
    .logoutSuccessHandler(
        new HttpStatusReturningLogoutSuccessHandler(HttpStatus.NO_CONTENT)))
```

Required imports are `org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler` and `org.springframework.http.HttpStatus`. This **replaces** `logoutSuccessUrl(...)` in the previous config. With default CSRF enabled, clients must still send a valid CSRF token on POST logout.

**Ordering note:** Do not place a downstream filter that strips `Clear-Site-Data` or turns `Cache-Control` into public on the logout response. Measure the final response through gateway/CDN, not just source code.

## 7. Spring WebFlux: Logout and WebSession

In WebFlux, use `SecurityWebFilterChain`. Spring Security Reactive documentation notes that to invalidate `WebSession` during logout, compose `SecurityContextServerLogoutHandler` and `WebSessionServerLogoutHandler` via `DelegatingServerLogoutHandler`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        var logoutHandler = new DelegatingServerLogoutHandler(
            new SecurityContextServerLogoutHandler(),
            new WebSessionServerLogoutHandler());

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/account/**", "/account/**")
                    .authenticated()
                .anyExchange().permitAll())
            .logout(logout -> logout
                .logoutHandler(logoutHandler)
                .logoutSuccessHandler((webFilterExchange, authentication) -> {
                    var response = webFilterExchange.getExchange().getResponse();
                    response.getHeaders().add(
                        "Clear-Site-Data", "\"cache\", \"storage\"");
                    response.setStatusCode(HttpStatus.NO_CONTENT);
                    return response.setComplete();
                }))
            .build();
    }
}
```

This is a **standalone Reactive option**, never run alongside the Servlet filter chain and controller from Section 6. The handler above uses a lambda `ServerLogoutSuccessHandler` to return 204 and add the header. `Clear-Site-Data` is set before the response commits. Real apps may use different response mechanisms and must verify browser support for the header.

In WebFlux, the account controller can use `ResponseEntity` just like Servlet:

```java
import java.security.Principal;
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReactiveAccountController {

    @GetMapping("/api/account/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

The API is protected with `.authenticated()`. When data comes from a service, enforce record-level, tenant-level, and current-permission authorization as well; cache headers never substitute for that.

## 8. SPA: Clearing State and Verifying Session When Restored

An SPA can retain rendered data in its store even after the logout endpoint succeeds. On logout, the frontend should purge **user-bound** state:

- Current user/profile, private cart, transaction lists, query client data caches.
- Tokens (if stored client-side by design) and user details in `localStorage`/`sessionStorage`.
- IndexedDB objects/caches or service worker caches holding private data.
- Other open tabs: depending on architecture, use `BroadcastChannel` or `storage` events to broadcast logout across same-origin tabs.

**Do not blindly run `localStorage.clear()`** if the same origin stores data that must persist or belongs to multiple apps. Prefer namespaced keys with explicit lifecycles; if deliberately using `Clear-Site-Data: "storage"`, accept its broader sweep.

### 8.1. Checking When a Page Returns from bfcache

A browser can restore a page from bfcache on Back/Forward navigation, reappearing with old DOM/JS state without immediately fetching the page again. The `pageshow` event's `persisted` property detects restoration from bfcache:

```javascript
window.addEventListener("pageshow", async (event) => {
  if (!event.persisted) return;

  // This endpoint must reflect the current session; do not let HTTP caches store it.
  try {
    const response = await fetch("/api/auth/session", {
      method: "GET",
      credentials: "include",
      cache: "no-store"
    });

    // Example API contract: 204 = session active, 401 = session expired.
    if (response.status === 401) {
      clearSensitiveUserState();
      window.location.replace("/login");
    } else if (response.status === 204) {
      await refreshSensitiveUserState();
    } else {
      clearSensitiveUserState();
      window.location.replace("/login");
    }
  } catch {
    // Do not continue displaying unverified sensitive content.
    clearSensitiveUserState();
    showSessionVerificationError();
  }
});
```

`clearSensitiveUserState()`, `refreshSensitiveUserState()`, and `showSessionVerificationError()` are **application-defined functions you must implement**; this snippet illustrates the architecture, not a standalone runnable script. `/api/auth/session` is likewise an application-defined endpoint: it must return `204` when the session is valid and `401` when invalid, without redirecting to an HTML login page. At the origin, its response must include `Cache-Control: no-store` and be protected by appropriate policies.

**Display timing note:** `pageshow` can fire **after the stale DOM snapshot has already painted**; to prevent even a brief flash of content, secure UI designs mask/hide sensitive sections prior to navigation, clear state as soon as logout starts, and re-verify the session when a tab returns to the foreground. Do not rely solely on an event listener to guarantee zero frames of stale data are drawn.

### 8.2. Logout UI Must Not Depend on a Single Signal

An SPA logout flow can look like:

```mermaid
sequenceDiagram
    participant U as User
    participant F as SPA
    participant S as Spring Security
    participant B as Browser
    U->>F: Clicks logout
    F->>F: Hides and clears personal data in UI
    F->>S: POST /logout + CSRF token/cookie
    S->>S: Invalidates session / clears SecurityContext
    S-->>F: 204 + Clear-Site-Data per policy
    B->>B: Clears supported data types
    F->>F: Clears user-scoped caches, notifies other tabs
    F->>U: Redirects to /login
    U->>B: Presses Back
    B->>F: May restore snapshot/bfcache
    F->>S: Checks session + no-store
    S-->>F: 401 if logged out
    F->>U: Ensures private data is no longer displayed
```

If backend logout fails due to a network error, do not pretend credentials were fully revoked. The UI may temporarily clear sensitive data, show an error state, and retry per product rules; verifying true logout requires checking server state and tokens.

### 8.3. Service Workers and PWAs

If a PWA uses `cache-first` or `stale-while-revalidate` across all GETs, it can accidentally store account API responses in `CacheStorage`. This is **application-written logic**; HTTP cache headers do not force a service worker to obey `no-store`.

The safe practice is **allowlisting only public assets** for runtime caching (public JS/CSS/fonts/images). Never cache `/api/account/**`, `/api/me`, or `/dashboard` URLs containing private data. If a PWA previously cached sensitive data, purge user-scoped caches on logout and check other tabs; with `Clear-Site-Data: "storage"`, some browsers may unregister service workers and wipe broader storage, so test offline workflows accordingly.

## 9. Shared Caches After Logout: CDN and Reverse Proxy Concerns

Spring Security enforces authorization only when requests reach the application. If a reverse proxy/CDN replays a stored personalized response, requests may bypass Spring Security altogether. Therefore, post-logout safety requires **never storing sensitive responses in shared caches in the first place**.

Wrong example:

```text
Cache key = Host + Path
GET /api/me (Alice) -> origin -> 200 Alice -> CDN stores
GET /api/me (Bob)   -> CDN HIT -> 200 Alice
```

Conceptually sound policy example:

```text
/assets/**, public immutable: allow CDN to cache by versioned URL
/public/**, public resources: cache with appropriate TTL/variants
/api/account/**, /api/me, /dashboard, /logout: BYPASS shared cache
DEFAULT: do not automatically cache every GET
```

`Vary: Cookie` or `Vary: Authorization` only assist request variant selection under HTTP rules, and **do not replace `private`/`no-store` or authorization**. Cookies or `Set-Cookie` are likewise not a standard declaration prohibiting all shared caching. Inspect actual edge configs, especially "Cache Everything," "Cache GET by extension," or "Override Origin" rules.

### 9.1. Logout Does Not Purge CDN Caches

`Clear-Site-Data` targets data only in supporting **browsers**. It **does not** send purge commands to CDNs. If a proxy/CDN previously mis-cached Alice's data, changing headers in Spring alone does not prove the old entry vanished; fix the rule, invalidate affected entries, and re-test.

### 9.2. Cache Keys and Unusual Paths

**Web cache deception** arises when the application returns private content for a URL, yet the CDN treats that URL as a static file and force-caches it by extension—for example, a dynamic route ending in `.css`. Never rely solely on file extensions to permit shared caching; use an allowlist of genuinely public asset routes and test unusual route variants only in authorized environments.

## 10. `304 Not Modified` After Logout Can Be Misleading

With `Cache-Control: private, no-cache`, the browser **may store** the downloaded body and send `If-None-Match` to revalidate. The origin returns `304 Not Modified` when the validator matches, letting the browser reuse the stored body.

Example request:

```http
GET /api/preferences HTTP/1.1
If-None-Match: "alice-pref-r7"
Cookie: JSESSIONID=<old-session>
```

After logout, **never return 304 merely because the ETag string matches**. First verify the session/credentials remain valid and the caller is authorized to view the current representation. For an invalidated session, an API may return `401` and form login may redirect, but never use validators to bypass authorization.

Common misconceptions:

| Situation | Truth |
| --- | --- |
| `304` has no body, so it is "completely safe" | False: the cache may reuse the body stored from an earlier `200` |
| `no-cache` means do not store | False: it may still be stored and revalidated |
| `no-store` guarantees every old snapshot vanishes | False: it does not control all of bfcache, JS state, or downloaded files |
| Shared ETag on the same URL between Alice and Bob | Dangerous if representation/user scope and permission checks are not enforced |
| `401` after logout yet UI still shows old data | Backend may already be secure; inspect client state, browser history, and service worker |
| `private` automatically wipes browser cache on logout | False: private caches may retain entries until evicted by their own rules |

For highly sensitive data, **`no-store` is generally easier to secure and verify than keeping bodies cached and relying on revalidation**.

## 11. Post-Logout Testing on Servlet and Reactive

### 11.1. Testing with an HTTP Client

Testing requires a test account and validly issued test session cookies/tokens. For authenticated APIs, fetch data before logout:

```bash
curl -i \
  -H 'Cookie: JSESSIONID=<test-session>' \
  'https://app.example.com/api/account/me'
```

Expectation: `200` with the test account body and `Cache-Control` containing `no-store`.

Send `POST /logout` **with a CSRF token** if CSRF protection is enabled; how tokens/cookies are obtained depends on your app's flow. With a 204-returning success handler, an example response is:

```http
HTTP/1.1 204 No Content
Clear-Site-Data: "cache", "storage"
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
```

Then replay `GET /api/account/me` using **those same old credentials** through the exact origin/edge path. The API must deny access or redirect to login per security config; it must never return the old private body.

`curl` does not manage a browser HTTP cache, create a bfcache, or process `Clear-Site-Data` like a browser, so `curl` tests verify **server responses, access revocation, and wire headers**.

### 11.2. MockMvc: Checking Logout Headers and Private Responses

With Spring Boot Test, MockMvc, and `spring-security-test` wired to the Security filter chain:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletLogoutHeadersTest {

    @Autowired MockMvc mvc;

    @Test
    void personalApiMustNotBeStored() throws Exception {
        mvc.perform(get("/api/account/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    void logoutResponseAsksBrowserToClearSelectedData() throws Exception {
        mvc.perform(post("/logout").with(user("alice")).with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                "Clear-Site-Data", containsString("\"cache\"")));
    }
}
```

This test uses the `logoutSuccessUrl("/login?logout")` configuration from Section 6. If switching to the 204 success handler in Section 6.2, update the status assertion to `isNoContent()`. These tests **verify application-level headers** and do not prove a real session was invalidated across two independent requests when `with(user(...))` mocks the principal per request.

To test server-side logout effectiveness, add **chained integration tests**: authenticate via the real test login flow, capture the server-issued session/cookie, POST logout, then resend that exact session/cookie and confirm no data is returned. Asserting `Clear-Site-Data` alone is insufficient.

### 11.3. WebFlux: Verifying Responses and WebSession Invalidation

In WebFlux, you can use `WebTestClient` with `springSecurity()` and `mockUser` to verify controller policies:

```java
client.mutateWith(mockUser("alice"))
    .get().uri("/api/account/me")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches("Cache-Control", ".*no-store.*")
    .expectBody().jsonPath("$.user").isEqualTo("alice");
```

For the custom logout handler in Section 7, test `POST /logout` with a CSRF token/test support and verify a `204` response containing `Clear-Site-Data`, then use a real `WebSession` from a login flow to confirm `WebSession` invalidation. `mockUser` on a single request does not prove `WebSession` lifecycle across multiple requests.

### 11.4. Browser and CDN Test Matrix

| Scenario | Test steps | Security expectation |
| --- | --- | --- |
| Standard logout | Alice views profile → POST logout → GET profile | API rejects old credentials and never returns Alice's data |
| Back/Forward | Log out then press Back/Forward to private page | Private content stops being exposed after state check; inspect snapshot paint timing too |
| Two tabs | Tab A logs out while Tab B has dashboard open | Tab B clears or masks state and re-verifies session before allowing further display/actions |
| Account switch | Alice logs out, Bob logs in on same browser | Stores/caches never mix Alice's and Bob's data |
| Natural session expiration | Let session expire while tab stays open | Next API call is rejected; UI does not behave as still logged in |
| Refresh token revocation | Log out then try old refresh token | Backend never issues new credentials contrary to design |
| PWA/offline | Go offline, log out or switch accounts | No replay of sensitive screens/APIs from service worker caches |
| CDN | Alice/Bob call same URL through edge | No shared-cached per-user bodies; `no-store` is never overridden |
| ETag | Send old validator after logout | Never returns `304` bypassing authentication/authorization |
| Different browsers | Chrome/Edge/Firefox/Safari, mobile if applicable | Never generalize from one browser to all browsers |
| Downloads | Download personal document then log out | Distinguish downloaded files from HTTP cache; clarify download policy |

When observing the browser, open the Network/Storage panels and check `Cache-Control`, `Clear-Site-Data`, response statuses, `Age`, service workers, and stored data. Test with **Disable cache unchecked** to see real browser cache behavior; leaving it checked in DevTools leads to false conclusions about caching.

## 12. Diagnosing Post-Logout Symptoms

| Symptom | Possible causes | Remediation |
| --- | --- | --- |
| Back shows Alice's name even though API returns `401` | Bfcache, DOM snapshot, SPA state, or old browser HTTP cache | Clear and mask data before logout, use `no-store`, handle `pageshow`, verify state on restore |
| GET profile with old session still returns `200` from origin | Logout failed to invalidate session/security context; token still valid; remember-me auto-logins | Fix logout handler, session/token revocation, trace actual logout steps |
| API returns `401` at origin yet edge still serves `200` | CDN/reverse proxy mis-cached private body | Bypass and `no-store`, purge affected entries, retest with two accounts |
| `Clear-Site-Data` present yet `localStorage` remains | Browser lacks directive support, non-HTTPS origin, malformed header syntax, or different origin | Check header quoting/HTTPS/browser support; implement app-level client cleanup |
| Logging out of one app breaks session in another app | `"cookies"` clears broadly across same registered domain | Redesign header/cookie scope, separate origins/domains, or narrow directives |
| Second tab still holds data after another tab logs out | Missing cross-tab logout sync; state still in JS | Broadcast logout, clear state, recheck session when tab becomes active |
| JWT still calls APIs even after UI logout | Client dropped token while server lacks revocation and JWT has not expired | Design revocation/TTL/introspection per risk requirements |
| Page only has `no-cache`, yet browser keeps response | `no-cache` allows storing and only forces revalidation | Use `no-store` if body storage must be prevented |
| `304` appears after permissions changed | Validator checked before authorization or ETag not scoped to representation | Run authorization before conditional responses; test multiple users |
| Logout deletes service worker and breaks offline mode | `Clear-Site-Data: "storage"` can wipe SW registrations | Align offline policy with security; re-register per flow or clear only needed keys |
| Logout response lacks `Clear-Site-Data` behind CDN | Header not written on that branch or stripped by proxy | Check logout handler/status, trace origin to edge, remove overriding policies |
| Browser shows info from Downloads folder | Data sits outside HTTP cache | Govern file exports/downloads and user guidance on shared devices |

**Isolation method:** First call the API with an old credential directly against the **origin**; next through the **edge**; finally inspect the browser/SPA. If the origin still grants access, the bug is in logout/session/token handling. If the origin denies access yet the edge serves the old body, the bug is in the shared cache. If both deny access yet the screen still shows data, look in browser state/bfcache/storage or downloaded files.

## 13. Scenario Exercise

An HR application uses Spring Security and an SPA. Alice views her payslip at `GET /api/payroll/me`. After clicking logout, the app shows the login screen. Bob logs into the **same browser**, presses Back, and sees a DOM element containing Alice's salary. Checking Network shows the new API request returned `401`. The CDN is currently configured to "cache all GETs for 10 minutes"; the frontend has a service worker using `cache-first` for all `GET` requests.

**Tasks:**

1. Name at least three data sources that could cause the old salary to appear even though `401` shows the old session lost access at the origin.
2. Specify `Cache-Control` policies for private HTML/JSON and for public hashed JS bundles.
3. Fix the service worker and CDN rules so personal APIs are never stored or replayed.
4. Add a secure logout flow on Servlet or Reactive, verify session/credential invalidation, and test `Clear-Site-Data` with an evaluated scope.
5. Design a two-tab, two-account test; explain why testing only that `POST /logout` succeeds **is insufficient**.
6. Explain when `pageshow.persisted` helps and why you cannot rely on it alone to guarantee zero frames of stale data are displayed.
7. If the app uses self-contained JWTs, identify what additional measures are required when policy demands immediate invalidation of old tokens.

**Solution hints:** Old HTTP cache, DOM/SPA state, bfcache, `localStorage`, and PWA `CacheStorage` are all candidates. Payroll data requires `no-store`, shared-cache bypass, and excluding private APIs from the service worker cache. Logout must revoke the appropriate session or token; the frontend clears sensitive state, syncs across tabs, and rechecks the session on restore. `Clear-Site-Data` is a supplementary measure depending on browser support and scope. JWTs require a server-side revocation strategy if immediate blocking is mandated. Testing is complete when old credentials can no longer access the API **and** Alice's data is no longer exposed in any of Bob's UI contexts.

## References

- [Spring Security — Default HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): `no-store` and default cache-protection headers.
- [Spring Security — Servlet Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout flow, session invalidation, and `Clear-Site-Data` via `HeaderWriterLogoutHandler`.
- [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): `SecurityContextServerLogoutHandler`, `WebSessionServerLogoutHandler`, and logout in WebFlux.
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session invalidation and cookie deletion.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `no-store`, `private`, `no-cache`, and shared caches.
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data): directives, HTTPS requirement, scope, and browser compatibility.
- [web.dev — Back/forward cache](https://web.dev/articles/bfcache): page snapshots, `pageshow.persisted`, and handling sensitive data on restoration.
- [Chrome Developers — Enabling bfcache for Cache-Control: no-store](https://developer.chrome.com/docs/web-platform/bfcache-ccns): changes in how Chrome applies bfcache to certain `no-store` pages.
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): HTTP caching, revalidation, and browser caches.
