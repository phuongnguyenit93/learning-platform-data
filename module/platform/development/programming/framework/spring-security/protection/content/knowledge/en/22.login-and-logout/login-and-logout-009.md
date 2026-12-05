# Attaching `HeaderWriterLogoutHandler` When Appropriate

## 1. The Problem to Solve

In a Spring Security application with login, **logging out** is more than redirecting users back to `/login`. The server must end authentication state; the browser may also hold cookies, local storage data, or cached copies of sensitive content. Both tasks are related yet not equivalent.

For example, an admin app uses server sessions and stores UI preferences in `localStorage`. When the user clicks **Sign out**, `SecurityContextLogoutHandler` can invalidate `HttpSession` and clear `SecurityContext`. However, to instruct the browser to actively wipe additional site-scoped data, the server must emit the appropriate directives in the HTTP response.

`HeaderWriterLogoutHandler` is a **Spring Security Servlet** `LogoutHandler` that invokes a `HeaderWriter` during logout processing. A typical use case combines it with `ClearSiteDataHeaderWriter` to emit:

```http
HTTP/1.1 302 Found
Location: /login?logout
Clear-Site-Data: "cookies"
```

The `Clear-Site-Data` header asks supporting browsers to delete the specified data categories. It **does not revoke server tokens by itself, does not replace session invalidation, and does not guarantee every browser enforces every directive**. This lesson focuses on choosing when to attach the handler, configuring Servlet logout, testing, and identifying impacts on sibling apps sharing a domain.

### Learning Objectives

After reading, learners can:

- Distinguish the responsibilities of `LogoutFilter`, `SecurityContextLogoutHandler`, `HeaderWriterLogoutHandler`, and `ClearSiteDataHeaderWriter`.
- Choose `Clear-Site-Data` directives matching the data that genuinely needs clearing without unintentionally impacting other applications.
- Wire the handler into `SecurityFilterChain` while preserving Spring Security's default logout and CSRF protections.
- Verify the header on HTTPS responses, handle TLS-terminating proxies, and confirm actual browser behavior.

## 2. Where the Handler Fits in the Logout Flow

In a standard Servlet form-login setup, a valid `POST /logout` carrying a CSRF token is handled by `LogoutFilter`. Spring Security invokes `LogoutHandler` implementations to clean up authentication state, then calls `LogoutSuccessHandler` to return a response or redirect.

```mermaid
flowchart TD
    A["Browser sends POST /logout with CSRF token"] --> B{"LogoutFilter matches request?"}
    B -- "No" --> X["Continue filter chain processing"]
    B -- "Yes" --> C["Spring Security LogoutHandlers"]
    C --> D["Invalidate session, clear SecurityContext, handle remember-me and CSRF"]
    D --> E["HeaderWriterLogoutHandler"]
    E --> F["ClearSiteDataHeaderWriter writes Clear-Site-Data if request is secure"]
    F --> G["LogoutSuccessHandler returns redirect or status"]
    G --> H["Browser receives header and clears data per supported capabilities"]
```

| Component | Primary responsibility | What NOT to expect |
| --- | --- | --- |
| `LogoutFilter` | Matches logout requests by configured URL/request matcher and orchestrates handlers. | Does not decide which browser data gets wiped. |
| `SecurityContextLogoutHandler` | Clears `SecurityContext`, repository, and usually invalidates the session. | Does not wipe `localStorage` or browser caches. |
| `HeaderWriterLogoutHandler` | During logout, delegates to one `HeaderWriter` to write headers onto `HttpServletResponse`. | Has no authentication or token-revocation functionality. |
| `ClearSiteDataHeaderWriter` | Emits `Clear-Site-Data` with selected directives when the request is considered secure. | Cannot force every browser to support every directive. |
| `LogoutSuccessHandler` | Decides the post-logout response, such as redirect or HTTP `204`. | Does not replace authentication-state cleanup steps. |

Configuring via `logout.addLogoutHandler(...)` makes the new handler **participate in the logout chain** managed by Spring Security. There is no need to write a custom `@PostMapping("/logout")` controller just to set headers. Hand-rolling logout endpoints easily misses `SecurityContext`, remember-me, or CSRF cleanup.

> **Distinction:** `http.headers(...)` configures security headers applied as a general response policy, such as CSP, HSTS, or `X-Content-Type-Options`. `HeaderWriterLogoutHandler` fits headers that should appear strictly upon **logout**, especially `Clear-Site-Data` given its broad data-clearing impact.

## 3. When Should You Attach It?

The decision depends on **which data needs clearing**, how users authenticate, and domain boundaries.

| Scenario | Approach to consider | Reason |
| --- | --- | --- |
| Standalone session app needing browser cookie cleanup on logout | `HeaderWriterLogoutHandler` + `ClearSiteDataHeaderWriter(Directive.COOKIES)` | Sends browser-side cookie deletion alongside server-side session invalidation. |
| SPA holding user data in `localStorage`, `sessionStorage`, IndexedDB | Consider `STORAGE` directive; client app also resets state | Reduces leftover data across account switches, though server sessions/tokens still need revocation if used. |
| Origin holds cached sensitive data needing purge on logout | Consider `CACHE` after assessing performance impact | Clears site cache more broadly than per-response `Cache-Control: no-store`. |
| Multiple apps/SSO sharing a domain or subdomain | Prefer targeted app-cookie deletion where possible; evaluate carefully before using `COOKIES` | `"cookies"` can delete cookies across the entire *registered domain*, including subdomains, logging users out of sibling apps. |
| API receiving client-attached Bearer tokens | Revoke/limit token lifetimes and stop using tokens on the client; add `Clear-Site-Data` only if browser storage truly needs wiping | The header never invalidates already-issued JWTs at resource servers. |
| Only need general HTTP hardening (CSP, HSTS, nosniff) | Use `http.headers(...)` | Do not wait until logout to send baseline security headers. |
| WebFlux/Reactive application | Use `HeaderWriterServerLogoutHandler` and `ClearSiteDataServerHttpHeadersWriter` | `HttpServletRequest`/`HttpServletResponse` do not belong to the Reactive stack. |

### Choosing the Right `Clear-Site-Data` Directives

```http
Clear-Site-Data: "cookies"
Clear-Site-Data: "cookies", "storage"
Clear-Site-Data: "cache", "cookies", "storage"
Clear-Site-Data: "*"
```

| Directive | Effect per spec/supporting browsers | Design considerations |
| --- | --- | --- |
| `"cookies"` (`Directive.COOKIES`) | Clears site cookies, potentially affecting the registered domain and subdomains; may clear HTTP auth credentials. | Major impact when SSO or multiple products share a domain. |
| `"storage"` (`Directive.STORAGE`) | Cleans origin storage such as `localStorage`, `sessionStorage`, IndexedDB, and service worker registrations as supported. | Offline data, carts, or non-auth settings may be lost. |
| `"cache"` (`Directive.CACHE`) | Requests clearing origin-related caches per browser mechanics. | Reduces cache hit rates and can increase reload latency. |
| `"executionContexts"` (`Directive.EXECUTION_CONTEXTS`) | Requests refreshing/reloading browsing contexts on the origin. | Browser support varies; test before relying on it. |
| `"*"` (`Directive.ALL`) | Requests clearing all data categories supported by the header. | Very broad scope; avoid enabling by habit. |

Directive values in the HTTP header **must be double-quoted**, e.g. `"cookies"`. The `ClearSiteDataHeaderWriter` constructor accepts enum values and emits valid syntax automatically; never concatenate header strings manually when using this class.

**Selection rule:** start from the exact data categories you confirmed need clearing, then expand only if threat modeling and testing justify it. For example, a single-domain session portal may start with `COOKIES`; an SPA holding sensitive account data in browser storage may need `COOKIES` and `STORAGE`. Never pick `ALL` merely for a "cleaner logout."

## 4. Configuring Spring Security Servlet

The example below assumes Spring Security 6.x/7.x Java DSL with form login running over HTTPS. Only `COOKIES` is selected to constrain the cleanup scope.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        HeaderWriterLogoutHandler clearBrowserCookies =
            new HeaderWriterLogoutHandler(
                new ClearSiteDataHeaderWriter(Directive.COOKIES));

        http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(logout -> logout
                .addLogoutHandler(clearBrowserCookies)
                .logoutSuccessUrl("/login?logout")
                .permitAll());

        return http.build();
    }
}
```

Key points explained:

1. `new ClearSiteDataHeaderWriter(Directive.COOKIES)` creates a `HeaderWriter` dedicated to emitting `Clear-Site-Data: "cookies"` on secure requests.
2. `new HeaderWriterLogoutHandler(...)` wraps header writing as a step in the `LogoutHandler` chain.
3. `logout.addLogoutHandler(clearBrowserCookies)` keeps Spring Security's default logout pipeline while appending the handler. You do not need to call `SecurityContextLogoutHandler.logout(...)` manually here.
4. `logoutSuccessUrl("/login?logout")` sets the post-logout destination; `permitAll()` permits logout-related URLs per logout configuration.
5. Do not disable CSRF just to make logout easier to call. With CSRF enabled by default, the UI should send `POST /logout` with a valid CSRF token.

For server-rendered pages, a logout form can look like this (using Thymeleaf with Spring Security integration):

```html
<form th:action="@{/logout}" method="post">
    <button type="submit">Sign out</button>
</form>
```

When using Thymeleaf with Spring Security, the CSRF token is usually injected automatically into POST forms; verify in the real rendered app. When calling `fetch` from JavaScript, the client must fetch and send the token per the active CSRF setup.

Expected exchange when logging out over HTTPS:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

_csrf=<valid-token>

HTTP/1.1 302 Found
Location: /login?logout
Clear-Site-Data: "cookies"
```

> The request and response above are paired for illustration; session and CSRF values are placeholders. The header may appear alongside other HTTP security headers supplied by the filter chain.

### If Storage Also Needs Clearing

Once you confirm sensitive data lives in browser storage, update the writer to:

```java
HeaderWriterLogoutHandler clearClientData =
    new HeaderWriterLogoutHandler(
        new ClearSiteDataHeaderWriter(Directive.COOKIES, Directive.STORAGE));

http.logout(logout -> logout.addLogoutHandler(clearClientData));
```

This snippet illustrates replacing the `COOKIES`-only writer in the earlier config. **Configure it once per chosen policy** to avoid duplicate or overwritten `Clear-Site-Data` headers.

If you only need to delete specific cookies without touching sibling apps' cookies, consider a narrower configuration:

```java
http.logout(logout -> logout
    .deleteCookies("MY_APP_PREFERENCE")
    .logoutSuccessUrl("/login?logout"));
```

`deleteCookies` sends expired cookies for the configured names; verify `Domain` and `Path` in practice to make sure the right cookie clears. Browsers retain cookies whenever expiration scope mismatches. Either way, server-side session invalidation remains foundational.

## 5. Limitations to Understand Clearly

### 5.1. HTTPS and Proxies

`ClearSiteDataHeaderWriter` emits the header only when the request is recognized as **secure**. Over plain HTTP, the handler runs without emitting `Clear-Site-Data`. This is intentional, matching browsers' secure-context requirement for the header.

Behind a TLS-terminating load balancer or reverse proxy, browsers use HTTPS while the Java app receives plain HTTP from the proxy. If forwarded headers are misconfigured, the servlet request looks insecure and the header is omitted. Audit proxy configuration, trusted `Forwarded`/`X-Forwarded-Proto` headers, and app forwarded-header settings. Never trust arbitrary client-supplied forwarded headers.

### 5.2. Browser Headers Do Not Replace Server-Side Logout

Returning `Clear-Site-Data: "cookies"` does not automatically:

- Revoke access tokens or refresh tokens at the server or Identity Provider.
- Terminate sessions on other devices, tabs, or browsers.
- End an Identity Provider SSO session through a local-only logout.
- Block reuse of unexpired JWTs unless the system enforces a revocation or lifetime-limiting mechanism.

With OAuth 2.0/OIDC, design application logout and, where required, Authorization Server/Identity Provider logout per protocol. Browser cleanup headers are strictly supplementary.

### 5.3. Impact on Subdomains and Unrelated Data

Suppose `portal.example.com`, `shop.example.com`, and `sso.example.com` operate under the same registered domain. When `portal` returns `Clear-Site-Data: "cookies"`, supporting browsers can wipe cookies across all of `example.com`, including sibling subdomains. Signing out of `portal` could unexpectedly log the user out of `shop` or `sso`.

Before enabling `COOKIES`, verify domain ownership, cookie scoping, SSO requirements, and cross-product behavior. If only app-specific cookies need clearing, prefer `deleteCookies(...)` or explicitly scoped cookie expirations. When multiple apps share an origin, `STORAGE` can also wipe unrelated data.

### 5.4. Compatibility and When It Applies

`Clear-Site-Data` is a signal browsers act on upon receiving the response. Support varies across browsers, versions, and directives. Testing with `MockMvc` proves **the server emitted the header**, not that **the browser cleared data as expected**.

A logout request blocked by CSRF, missing `LogoutFilter`, or hitting a custom logout endpoint that skips this handler will not emit the header. Likewise, natural session timeouts or closing a tab do not produce a logout response; do not expect this handler to run in those cases.

## 6. Testing with MockMvc and Browsers

On the Servlet stack, add `spring-security-test` and configure `MockMvc` with Spring Security. The two highest-value tests are **valid HTTPS POST logout** and **POST missing a CSRF token**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Inside a test class with MockMvc initialized and integrated with Spring Security:

@Test
void logoutOverHttpsWritesClearSiteDataHeader() throws Exception {
    mvc.perform(post("/logout").secure(true).with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login?logout"))
        .andExpect(header().string("Clear-Site-Data", "\"cookies\""));
}

@Test
void logoutWithoutCsrfTokenIsRejected() throws Exception {
    mvc.perform(post("/logout").secure(true))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist("Clear-Site-Data"));
}

@Test
void insecureRequestDoesNotReceiveClearSiteData() throws Exception {
    mvc.perform(post("/logout").secure(false).with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(header().doesNotExist("Clear-Site-Data"));
}
```

These are **illustrative test methods**, assuming the test class has `@Test` and an initialized `MockMvc mvc` field; imports/test setup depend on your Spring Boot/Spring Framework setup. If your app enforces HTTPS redirects or uses a custom `LogoutSuccessHandler`, adjust status/redirect expectations while still asserting the header on the actual logout-processing response.

In integration environments, also run real-browser checks:

1. Sign in over **HTTPS**, open DevTools → Network, and enable Preserve log across navigations.
2. Send `POST /logout` with a valid CSRF token. Inspect the actual logout response (usually `302` or `204`) to confirm `Clear-Site-Data` and expected directives.
3. Inspect cookies and storage post-logout in DevTools → Application/Storage, log back in, and verify prior user data is not reused.
4. In multi-subdomain setups, keep sibling apps open simultaneously to verify the impact of `"cookies"`.
5. Test across target browsers and real reverse proxy/CDN paths. Distinguish **header presence** from **successful browser deletion**.

## 7. Troubleshooting Common Issues

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Logout succeeds yet `Clear-Site-Data` is missing | Request seen as HTTP; writer runs only in secure context. | Check HTTPS and TLS proxy forwarding; use `secure(true)` in MockMvc. |
| `POST /logout` returns `403` | Missing/wrong CSRF token. | Keep CSRF enabled; submit valid token from form or frontend. |
| `GET /logout` does not clear data | With CSRF enabled, GET normally shows confirmation rather than logging out. | Send a valid `POST /logout`. |
| Header present yet data remains | Browser lacks support for that directive, inspecting wrong origin, or cleanup incomplete. | Test on target browsers, inspect in DevTools, and add client-side cleanup if needed. |
| Sibling app on another subdomain was logged out | `"cookies"` has broad domain scope. | Review domain design; switch to targeted cookie deletion if appropriate. |
| Returning user still accesses APIs | Token remains valid or backend failed to revoke access. | Check sessions, tokens, refresh tokens, revocation, and API caching policies. |
| Header missing on custom logout endpoint | Endpoint bypasses active `logout()` config/handlers. | Prefer `LogoutFilter` and `logout.addLogoutHandler(...)`; if custom, invoke all required handlers. |

## 8. Key Practices for Production Systems

A solid logout policy combines **server-side authentication cleanup**, **CSRF protection on logout requests where applicable**, **targeted browser-data cleanup**, and **clear domain boundaries**. `HeaderWriterLogoutHandler` is the right tool to write headers precisely at logout time, with `ClearSiteDataHeaderWriter` as the primary example.

For domain-isolated Servlet session apps, `Directive.COOKIES` is often a practical starting point. If browsers store sensitive account data, consider adding `Directive.STORAGE`. Before enabling `Directive.ALL` or `Directive.COOKIES` in an SSO ecosystem, audit all apps sharing cookies or domains to avoid unintended logouts outside scope. In WebFlux, use the corresponding Reactive classes instead of copying Servlet's `HeaderWriterLogoutHandler`.

### References

- [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout flow, default handlers, and `Clear-Site-Data` examples.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring `ClearSiteDataHeaderWriter` and security headers.
- [Spring Security API — HeaderWriterLogoutHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/logout/HeaderWriterLogoutHandler.html): constructors and `logout(...)`.
- [Spring Security API — ClearSiteDataHeaderWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/ClearSiteDataHeaderWriter.html): directives and secure-request requirement.
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data): syntax, clearing scope, and browser support.
