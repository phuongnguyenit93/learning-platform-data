# Clear-Site-Data and Data Categories Eligible for Clearing

In the **Login and Logout** chapter of **SPRING_SECURITY_HTTP_PROTECTION**, secure logout does not stop at clearing `Authentication` on the server. The browser may still retain cookies, caches, offline data, Service Workers, and information rendered in other tabs. The **`Clear-Site-Data`** HTTP response header allows the server to *instruct the browser* to clear one or more categories of website-related data. This is a supplementary defense layer alongside Spring Security's HTTP, session, and browser protections.

After this lesson, learners can:

1. Explain which data `Clear-Site-Data` affects and why each directive has a different scope.
2. Choose an appropriate directive set for logout, SPA/PWA apps, multi-subdomain setups, and emergency data-wipe scenarios.
3. Attach the header to Spring Security **Servlet** or **Reactive** logout flows while preserving authentication, CSRF, and server-side session revocation.
4. Test the header over HTTPS, verify actual browser behavior, and handle edge cases causing unintended data loss or incomplete logout.

## 1. Why Does Logout Need to Care About Browser Data?

Suppose an admin application at `https://admin.example.com` has the following pieces:

- A `JSESSIONID` cookie linking requests to the server HTTP session.
- `localStorage` holding search filters, the recently logged-in username, or UI preferences.
- `IndexedDB` storing drafts for offline work.
- HTTP caches holding previously fetched resources or responses.
- A Service Worker capable of serving stored content when offline.
- Two open tabs showing the admin portal; the second tab still displays stale data.

When the user clicks **Sign out**, Spring Security can destroy the session and clear the security context, yet those actions **do not automatically delete all browser-side data**. Conversely, deleting browser data **cannot revoke** a still-valid server session, refresh token, or access token. Both sides must be addressed according to your authentication architecture.

Overall flow:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Spring Security
    U->>B: Select Sign out
    B->>S: POST /logout + CSRF token
    S->>S: Invalidate/revoke server auth state
    S-->>B: Response + Clear-Site-Data
    Note over B: Check HTTPS, origin, and supported directives
    B->>B: Clear requested data categories
    B-->>U: Navigate to signed-out page
```

**Boundary to remember:** `Clear-Site-Data` is a *signal from server to user agent*. The server cannot force every browser to wipe data identically; execution depends on the browser, version, secure context, and data category.

## 2. Syntax and When to Use It

This is an **HTTP response header**. Each directive value is enclosed in **double quotes**, separated by commas:

```http
HTTP/1.1 302 Found
Location: /login?logout
Clear-Site-Data: "cookies", "storage", "cache"
Cache-Control: no-store
```

Valid examples:

```http
Clear-Site-Data: "cookies"
Clear-Site-Data: "cache", "storage"
Clear-Site-Data: "*"
```

The following are **syntactically invalid directives** because they lack double quotes:

```http
Clear-Site-Data: cookies
Clear-Site-Data: cache, storage
Clear-Site-Data: *
```

The header should appear strictly on **responses to explicit data-clearing operations**, typically successful logout. Attaching `Clear-Site-Data: "cookies"` to every response or normal login page can repeatedly delete newly issued cookies, preventing users from staying signed in.

Modern browsers process the header only in a **secure context**; deploy over **HTTPS** in practice. On the Spring Security Servlet side, `ClearSiteDataHeaderWriter` also intentionally writes the header only for requests recognized as secure (`request.isSecure()`). Behind a reverse proxy, forwarded-header / HTTPS detection must accurately reflect the external connection.

## 3. Data Categories Eligible for Clearing

| Directive | Data the server asks the browser to handle | Scope and caveats |
|---|---|---|
| `"cache"` | HTTP caches and certain cached content buffers. | Primarily scoped to **the response origin**; clearing secondary caches like BFCache or script caches varies by browser. |
| `"cookies"` | Cookies and, per spec, related HTTP authentication credentials. | **Wider than one origin**: can affect the entire registered domain and subdomains. Exercise caution when multiple apps share `example.com`. |
| `"storage"` | Site-created storage: `localStorage`, `sessionStorage`, `IndexedDB`, Service Worker registrations, and other storage mechanisms. | Scoped to **the response origin** in principle; may erase offline data or unsynced drafts. |
| `"executionContexts"` | Requests invalidating and reloading active contexts sharing the origin. | Conceptually helpful for multi-tab apps, yet **real-world support is uneven**; never rely on it as the sole multi-tab logout sync. |
| `"clientHints"` | Remembered Client Hints preferences for the origin. | Extended directive; browser support varies. Some browsers also clear these on `"cache"`, `"cookies"`, or `"*"`. |
| `"prefetchCache"` | Prefetched data from *speculation rules*. | Scoped relative to the **referrer origin** of speculative navigations; browser support depends on version. |
| `"prerenderCache"` | Prerendered pages from speculative navigation. | Also tied to *speculation rules* and referrer origin; test on target browsers. |
| `"*"` | All data categories recognized and supported by the browser via this header, including future additions. | Broad wipe request; convenient for full resets, yet increases risk of unintended user data loss. |

### 3.1. `"cache"` — Resource Cache

For example, after logout, the app does not want the browser reusing old responses containing personalized data. It can request:

```http
Clear-Site-Data: "cache"
```

However, **`"cache"` does not replace per-response cache policies**. Responses carrying private information still need `Cache-Control: no-store` (or another suitable directive) when originally served. `Clear-Site-Data` only acts when the header-bearing response reaches the browser; it offers no guarantee that copies in CDNs, proxies, or server caches disappeared.

### 3.2. `"cookies"` — Scope Can Cross Subdomains

Suppose a system hosts:

```text
https://admin.example.com   (admin portal)
https://shop.example.com    (storefront)
https://login.example.com   (centralized login)
```

When `admin.example.com` returns `Clear-Site-Data: "cookies"`, browsers may delete cookies tied to **both the registered domain `example.com` and its subdomains**. Users can simultaneously get logged out of `shop.example.com` or lose state cookies for sibling apps. That is intended behavior of the directive, not a Spring Security bug.

Therefore, if logout targets only one application in a multi-service ecosystem on a shared domain, inspect **cookie domains, paths, and owners** first, and prefer expiring specific cookies alongside server-side session invalidation. `"cookies"` does not allow targeting a single cookie name.

### 3.3. `"storage"` — UI State and Offline Data

Common stored artifacts include:

```javascript
localStorage.setItem("lastUser", "alice");
sessionStorage.setItem("currentTab", "report-42");
// The app may also store drafts in IndexedDB
// or register a Service Worker to serve offline data.
```

Receiving a matching response with `Clear-Site-Data: "storage"` in a supporting browser requests wiping those storage areas for that origin. Notably, **non-sensitive yet user-valuable data** (drafts, offline caches, UI filters) can also be deleted. Before enabling it, classify what should persist long-term versus what must be wiped at session end.

### 3.4. `"executionContexts"` — Handling Active Contexts

This directive targets the problem of one tab keeping stale views after another tab logs out:

```http
Clear-Site-Data: "executionContexts"
```

However, browser support remains limited and varies by version. In multi-tab apps, add **`BroadcastChannel`**, `storage` events, or internal notifications to switch UI back to signed-out state, while the server enforces authorization on every new request. These support UX and UI sync rather than replacing backend authorization.

### 3.5. Extended Directives and Wildcards

`"clientHints"`, `"prefetchCache"`, and `"prerenderCache"` address newer web platform capabilities. Especially in SPAs using *speculation rules*, dropping stale prerenders prevents flashing views from the previous session. Support and scoping for prefetch/prerender directives differ from classic directives, so verify against your actual browser matrix.

```http
Clear-Site-Data: "prefetchCache", "prerenderCache"
```

`"*"` is **forward-compatible**: if browsers add new data categories later, the wildcard applies to them too. Avoid enabling it casually in apps holding important offline data.

> **API Note:** Spring Security Servlet's `ClearSiteDataHeaderWriter` currently provides constants `CACHE`, `COOKIES`, `STORAGE`, `EXECUTION_CONTEXTS`, and `ALL`. Extended directives listed on MDN do not map to dedicated enum values in this writer; if genuinely needed, write a custom header writer and verify browser compatibility.

## 4. Distinguishing Origin, Registered Domain, and Application Scope

An **origin** consists of *scheme + host + port*. Therefore:

```text
https://app.example.com        Origin A
https://api.example.com        Origin B (different host)
https://app.example.com:8443   Origin C (different port)
http://app.example.com         Origin D (different scheme)
```

For a response from `https://api.example.com/logout`:

- `"storage"` primarily targets **`https://api.example.com`**, and will not clear `localStorage` on `https://app.example.com`.
- `"cookies"` can impact multiple subdomains sharing the registered domain `example.com`.
- `"cache"` targets cached content tied to the response's origin; exact enforcement varies by browser.
- An API's header cannot wipe another website's origin storage merely because that site called the API. CORS permits or denies reading responses across origins; **it does not merge origins into one shared storage area**.

This is critical when frontend and backend live on separate origins: backend logout handles backend sessions/tokens; the frontend must clean up UI/storage it owns, and may emit a same-origin response on the frontend host if architecture demands clearing frontend storage via headers. Never assume a header from the API domain wipes the SPA's storage.

## 5. Choosing Directives by Logout Goal

| Context | Approach | Points to verify |
|---|---|---|
| Standalone cookie-session app on a dedicated domain | May use `"cookies", "storage"`, adding `"cache"` if private data may enter caches. | Cookies do not affect sibling apps on the registered domain; offline data needs. |
| Multiple products sharing `example.com` | Prefer server session invalidation and expiring **specific cookies**; consider `"storage"` on data-owning origins. | `"cookies"` may log users out of sibling products. |
| SPA storing sensitive data in IndexedDB | Request `"storage"` on the exact origin and clear in-app state. | Whether drafts/offline records are synced prior to logout. |
| PWA with Service Worker and offline assets | Evaluate `"storage"` and `"cache"` for session cleanup. | Impact on offline UX, reload latency, and network cost. |
| Multiple open tabs | Use server-side session revocation + cross-tab alerts; treat `"executionContexts"` as supplemental. | Browser support, and whether old tabs fail new server requests. |
| Incident-response or high-risk account logout | Consider `"*"` alongside token/session revocation and incident procedures. | Local data loss tolerance, linked services impacted, browser support. |

No single directive combination fits all sites. The selection rule is: **identify what must be cleared, where it lives, and what sibling apps could be affected**, then apply the minimal set meeting security goals.

## 6. Implementing with Spring Security Servlet

Spring Security **does not add `Clear-Site-Data` automatically to every response**. In Servlet logout flows, combine `HeaderWriterLogoutHandler` with `ClearSiteDataHeaderWriter` to emit the header specifically on logout.

Example using Spring Security 6/7 Java DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;

import static org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive.COOKIES;
import static org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive.STORAGE;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        HeaderWriterLogoutHandler clearSiteData = new HeaderWriterLogoutHandler(
            new ClearSiteDataHeaderWriter(COOKIES, STORAGE)
        );

        http
            .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout.addLogoutHandler(clearSiteData));

        return http.build();
    }
}
```

On a successful logout over HTTPS, the response includes the equivalent of:

```http
Clear-Site-Data: "cookies", "storage"
```

To request clearing all browser-recognized categories, Spring Security also supports:

```java
new HeaderWriterLogoutHandler(
    new ClearSiteDataHeaderWriter(
        ClearSiteDataHeaderWriter.Directive.ALL
    )
);
```

Evaluate scope carefully before using `ALL`, since it maps to wildcard `"*"` and can delete more local data than intended.

**Why use `addLogoutHandler`?** The logout flow managed by `LogoutFilter` continues running default steps such as session invalidation, clearing the security context, remember-me cleanup, and CSRF token cleanup per configuration. Adding the header instructs the browser to clear local data upon receiving the response. Never replace the entire logout flow with a controller that only writes headers while skipping server-side authentication cleanup.

**Note on HTTPS behind proxies:** `ClearSiteDataHeaderWriter` checks whether the request is secure before writing the header. If users connect to `https://app.example.com` while the proxy forwards plain HTTP internally, Spring sees an insecure request when proxy headers are misconfigured. In Spring Boot, configure forwarded-header handling matching your infrastructure (e.g., `server.forward-headers-strategy=framework`) and trust forwarded headers strictly from trusted proxies. Hitting the backend over plain HTTP during tests may omit the header even though logout still runs.

## 7. Implementing with Spring Security Reactive (WebFlux)

In WebFlux, write the header inside a `ServerLogoutSuccessHandler` wired to `ServerHttpSecurity.logout`. The example below returns `204 No Content` upon logout, fitting APIs/SPAs that avoid default redirects:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth.anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout.logoutSuccessHandler((exchange, authentication) -> {
                ServerHttpResponse response = exchange.getExchange().getResponse();
                response.getHeaders().set(
                    "Clear-Site-Data", "\"cookies\", \"storage\""
                );
                response.setStatusCode(HttpStatus.NO_CONTENT);
                return response.setComplete();
            }))
            .build();
    }
}
```

`ServerLogoutSuccessHandler` executes after Spring Security Reactive's configured logout steps. Writing the header directly makes you **responsible for timing and directive selection**; this approach does not automatically enforce Servlet `ClearSiteDataHeaderWriter`'s `request.isSecure()` check. Serve the app over HTTPS and verify the browser actually executes the header. If your system already uses a logout success handler redirecting to an Identity Provider for OIDC/SAML, **compose** header writing with that flow rather than replacing the handler and accidentally dropping federated logout.

In both Servlet and Reactive stacks, **CSRF remains an independent concern**. In cookie-authenticated apps, logout is typically a state-changing request (`POST /logout`) requiring CSRF protection. Never disable CSRF merely for convenience when testing logout.

## 8. Does `Clear-Site-Data` Replace Session Invalidation, OIDC Logout, or Token Revocation?

**No.** Three layers serve three distinct purposes:

| Layer | What does it handle? | Why is it still needed? |
|---|---|---|
| Server / auth system | Destroying sessions, clearing `SecurityContext`, revoking refresh tokens, revoking access, or coordinating Identity Provider logout when needed. | Browsers may ignore the header; copied tokens remain usable elsewhere unless the server revokes/limits them. |
| Browser | Clearing cache, cookie, and storage categories supported by directives. | Prevents local data from lingering unintentionally after logout. |
| Frontend application | Clearing JS in-memory state, aborting active requests, updating tabs, navigating UI. | The header does not guarantee clearing variables in RAM or updating every tab in every browser. |

Specifically:

- **Active JWT access tokens** on the server are not revoked merely because `localStorage` was wiped. Combine short TTLs, refresh-token revocation, or token-rejection mechanisms matching your model.
- **OIDC/SAML SSO** can keep a session alive at an Identity Provider on another origin/domain. An app's header does not sign the user out of the IdP; run the proper logout protocol when system-wide logout is required.
- **HTTP Basic** or browser-cached auth prompts vary in browser behavior. Never base security guarantees solely on the browser clearing them.
- **CDN/reverse proxy caches** and server-side data lie outside the reach of a browser response header.

## 9. Testing: From Spring Responses to Real Browser State

### 9.1. Testing Servlet with MockMvc

With section 6's Servlet config and `spring-security-test`, a test checks that **a simulated HTTPS logout request emits the expected header**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class LogoutClearSiteDataTest {

    @Autowired
    MockMvc mvc;

    @Test
    void secureLogoutWritesClearSiteData() throws Exception {
        mvc.perform(post("/logout")
                .secure(true)          // Required for ClearSiteDataHeaderWriter
                .with(user("alice"))
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                "Clear-Site-Data", "\"cookies\", \"storage\""));
    }

    @Test
    void missingCsrfDoesNotExecuteLogout() throws Exception {
        mvc.perform(post("/logout")
                .secure(true)
                .with(user("alice")))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist("Clear-Site-Data"));
    }
}
```

Here, `secure(true)` directly governs Spring Security Servlet's writer condition. Omitting it makes tests report the header missing even when the writer is configured accurately. `with(csrf())` simulates a CSRF token in MockMvc; omitting it rejects `POST /logout` before reaching the logout handler.

This test verifies Spring's behavior; **MockMvc does not execute Chrome, Firefox, or Safari's data-clearing algorithms**.

### 9.2. Testing in a Real Browser

1. Open the app over **HTTPS**, log in, and open DevTools **Network** and **Application/Storage** tabs.
2. Seed test data on the exact origin, e.g., `localStorage.setItem("logout-check", "exists")`; note cookies, IndexedDB, or Service Workers created in the test environment.
3. Run the **real valid logout flow** (e.g., submit `POST /logout` with a valid CSRF token), inspect the response in Network, and confirm `Clear-Site-Data` lists double-quoted directives.
4. Once logout finishes, re-inspect cookies and storage on the **affected origin**, reload the page, open a new tab, and request a protected resource. New server responses must deny access or require re-authentication.
5. Repeat across supported browsers/versions, especially if relying on `"executionContexts"`, `"clientHints"`, prefetch, or prerender.

When debugging, CLI tools can inspect real response headers, yet **`curl` does not simulate browser cache, cookie, or storage deletion**. Do not treat `curl -I /logout` as a complete test: `-I` sends HEAD, whereas logout requires POST and a CSRF token. Observe real UI-triggered requests or build API tests with proper auth context.

### 9.3. Scenarios to Include in the Test Plan

| Scenario | Expectation to verify |
|---|---|
| Logout in one tab while another stays open | Server blocks sensitive operations with the logged-out session; old tab UI updates via supported sync. |
| `admin.example.com` and `shop.example.com` share registered domain | Check whether sibling product cookies vanish when `"cookies"` is enabled. |
| SPA at `app.example.com`, API at `api.example.com` | Frontend storage clears in the right origin; never assume backend headers wipe frontend storage. |
| Offline PWA with IndexedDB drafts | Verify whether users lose unsynced data after `"storage"`. |
| Reverse proxy terminates TLS | App recognizes HTTPS so `ClearSiteDataHeaderWriter` writes the header. |
| Older browser or one ignoring a directive | Server session still invalidates and UI retains a safe logout flow. |
| SSO-authenticated user | Check whether app logout needs IdP logout or triggers silent re-login. |

## 10. Troubleshooting Common Issues

### `Clear-Site-Data` Missing from Logout Response

- **Wrong endpoint or HTTP method:** verify requests actually hit `LogoutFilter`/logout matcher; `GET /logout` may only render a confirmation page.
- **CSRF rejected:** a `403` response is not a successful logout; supply a valid token.
- **Request not recognized as HTTPS:** Servlet `ClearSiteDataHeaderWriter` writes only on secure requests; check `request.isSecure()` and trusted forwarded-header settings.
- **Header written elsewhere:** if added via a global filter, the header might fire at the wrong time or be overwritten; attach it strictly to logout.
- **Overlapping logout handlers:** verify custom handlers run before the response commits.

### Header Present, Yet Data Remains

- Check **double-quoted syntax**, exact response URL, and matching origin.
- Separate frontend origin data from API origin data. `"storage"` from an API never wipes `localStorage` on a cross-origin frontend.
- Separate browser storage from server data, JS in-memory state, CDN caches, and externally synced data.
- Check directive support in the browser being tested; never assume `"executionContexts"` always reloads tabs.
- Ensure testing runs over HTTPS without a Service Worker or navigation redirect hiding the expected response.

### Too Much Data Cleared or Users Logged Out of Sibling Products

- Check `"cookies"` impact across subdomains sharing a registered domain.
- Check whether `"*"` or `"storage"` wiped drafts, offline caches, or essential shared state.
- Narrow the directive set; to clear one specific cookie, expire it by `Name`/`Path`/`Domain` instead of wiping all site cookies.
- Re-evaluate product requirements for local, single-app, or ecosystem-wide logout.

## 11. Secure Implementation Principles

1. **Revoke server-side auth state first:** invalidate sessions, clear security context, revoke refresh tokens, and perform SSO logout per design. Never rely on `Clear-Site-Data` to revoke access.
2. **Emit the header intentionally:** attach it to successful logouts, never broadly across all responses.
3. **Protect the logout action:** enforce CSRF and proper HTTP methods per app model; never switch POST to unsafe GET just for easy testing.
4. **Pick the minimal scope:** understand origin vs registered domain before enabling `"cookies"` or `"*"`.
5. **Protect offline data:** sync or warn users about unsynced drafts before wiping storage when business rules require it.
6. **Test over HTTPS in real browsers:** verify header presence, local cleanup, and backend rejection of post-logout requests.
7. **Keep complementary defenses active:** `Cache-Control`, `Secure`/`HttpOnly`/`SameSite` cookie flags, CORS, CSP, CSRF, and session management solve distinct problems; cleanup headers never replace them.

## 12. Practice Exercise

**Scenario:** A system has an SPA at `https://portal.example.com`, a Spring Security API at `https://api.example.com`, and a storefront at `https://shop.example.com`. The SPA stores the user's name in `localStorage`; the API authenticates via session cookies; the storefront maintains a separate login session. When a user clicks sign out in the SPA, requirements are: invalidate the API session, remove the username from the SPA, and avoid logging out of the storefront.

Answer:

1. Should the API return `Clear-Site-Data: "cookies", "storage"` as the sole solution? Why or why not?
2. Which parts must the Spring Security backend handle, and which parts must the SPA handle?
3. Which origins and behaviors will you test to verify the storefront stays unaffected?

**Suggested solution:**

- The API must invalidate its own session/auth state. Because `"cookies"` can impact cookies across sibling subdomains of `example.com`, avoid enabling that directive blindly when the storefront login must stay intact; check actual cookie scopes and use API-specific cookie expiration instead.
- `"storage"` in a response from `api.example.com` will not clear `localStorage` on `portal.example.com`. The SPA must clear its owned client storage after confirming logout succeeded (or use a purposefully designed same-origin response mechanism).
- Test that the old API session can no longer call protected endpoints, `localStorage` on the portal is cleared, and cookies/sessions on `shop.example.com` keep working; test over HTTPS, across multiple tabs, and in real target browsers.

## References

- [MDN — `Clear-Site-Data` HTTP response header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data): syntax, data categories, scope, and compatibility notes.
- [W3C — Clear Site Data](https://www.w3.org/TR/clear-site-data/): specification foundation and per-origin logout examples.
- [Spring Security — Handling Logouts (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): `HeaderWriterLogoutHandler`, logout, and `ClearSiteDataHeaderWriter`.
- [Spring Security — HTTP Response Headers (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HTTP header layers and Clear-Site-Data usage.
- [Spring Security — `ClearSiteDataHeaderWriter` API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/header/writers/ClearSiteDataHeaderWriter.html): supported Spring directives and secure-request condition.
- [Spring Security — `ServerHttpSecurity` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html): logout DSL for Reactive/WebFlux.
