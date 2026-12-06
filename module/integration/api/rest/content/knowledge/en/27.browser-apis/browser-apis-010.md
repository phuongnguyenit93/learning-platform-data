# XSS, Token Storage, and Trade-offs Between Memory, Cookies, and localStorage

## Learning Objectives

After this lesson, you will be able to:

- Explain why **XSS (Cross-Site Scripting)** directly impacts access tokens, refresh tokens, and login sessions in browser-based REST API applications.
- Compare storing tokens in **JavaScript memory**, **`localStorage`**, and **cookies** across persistence, accessibility, XSS/CSRF risks, and user experience.
- Design a login flow for an SPA/REST API using **`HttpOnly` cookies**, or **in-memory access tokens** when Bearer tokens are genuinely required.
- Distinguish CORS, `SameSite`, CSRF, `HttpOnly`, and backend Java/Spring authentication/authorization.
- Practice diagnosing and testing common security flaws without assuming any single token-storage method is "100% secure."

## 1. Context: An SPA Calling a REST API

Assume:

- Frontend: `https://app.example.com`, running React/Vue/JavaScript.
- REST API: `https://api.example.com`, running Java/Spring.
- The user is logged in and authorized to create orders via `POST /api/orders`.

These two hosts are **cross-origin**, so `fetch` requests follow CORS rules. However, they are typically **same-site** (sharing scheme and registrable domain `example.com`). This distinction matters because **CORS operates on origin**, whereas the `SameSite` cookie attribute operates on site. Neither replaces the other.

After logging in, the browser must prove identity on subsequent requests. Two common patterns exist:

1. The frontend reads an **access token** and explicitly attaches `Authorization: Bearer ...` to requests.
2. The backend creates a **session** or stores a refresh token in a cookie; the browser attaches the cookie automatically to eligible requests without JavaScript needing to read the secret.

**The design question** is: who can read the credential, how long does it persist, and what happens if malicious script executes inside the frontend's origin?

## 2. Threat Model: What Can XSS Do?

XSS occurs when untrusted data is interpreted as executable JavaScript or HTML in a page. Three categories are commonly cited:

| Category | Typical Scenario |
| --- | --- |
| Reflected XSS | Data from URL/query is rendered directly into HTML without context-aware handling |
| Stored XSS | Comments, profiles, or product descriptions containing malicious code are persisted and later rendered to others |
| DOM-based XSS | Client-side JavaScript passes untrusted data into a dangerous DOM sink such as `innerHTML` |

Example DOM-based XSS:

```javascript
// UNSAFE: URL input is parsed as HTML.
const title = new URLSearchParams(location.search).get("title") ?? "";
document.querySelector("#product-title").innerHTML = title;

// Safer for content that only needs to display as plain text:
document.querySelector("#product-title").textContent = title;
```

When rendering user-supplied rich text is required, use a **maintained, vetted allowlist HTML sanitizer** rather than rolling manual character replacements. Modern frameworks usually escape bound text by default, yet direct HTML injection APIs (such as `dangerouslySetInnerHTML`) remain points requiring strict control.

Once an attacker's script executes **inside the application's trusted origin**, it can:

- Read the origin's `localStorage` and `sessionStorage`.
- Read variables, DOM nodes, API responses, or tokens reachable by same-origin code; hook `fetch` calls to capture secrets used later.
- Issue requests with the user's privileges and read any response the legitimate app can read.
- Read cookies **without** `HttpOnly`, though it cannot read **`HttpOnly`** cookies directly via `document.cookie`.

That last point is vital: **`HttpOnly` reduces cookie-value theft**, yet **does not stop XSS from acting on the user's behalf** during the active session. If an attacker can execute JavaScript on the page, moving where tokens live does not fix the underlying XSS vulnerability.

## 3. Comparing Credential Storage Options

| Storage Location | Survives Reload? | Readable by JavaScript? | Impact Under XSS | CSRF Risk Under This Auth Mechanism |
| --- | --- | --- | --- | --- |
| **JS Memory** (variable/module/closure) | Usually no; lost on reload/tab close | Yes, directly or indirectly while malicious script runs | Can use token, intercept requests, or steal it while alive; shortens secret lifetime once tab closes | Explicit header-attached Bearer tokens usually **do not auto-attach** on cross-site forms/requests, though XSS can still use them |
| **`localStorage`** | Yes; persists across reloads and browser restarts until cleared | Yes to any same-origin script | Token is easily exfiltrated; credential outlives page session | Not auto-attached to requests, yet XSS can still read and use it |
| **`sessionStorage`** | Survives reloads within the tab; usually cleared when tab session ends | Yes to any same-origin script | Still easily stolen by XSS in that tab; shorter lifetime than `localStorage` does not cure XSS | Similar to `localStorage` |
| **`HttpOnly` Cookie** | Depends on `Max-Age`/`Expires` or session cookie | **No** via `document.cookie`/JavaScript | Cannot read raw cookie value directly, yet XSS can still send requests and read data during the session | Cookies auto-attach when policy permits; requires CSRF protection on state-changing operations |
| **Non-`HttpOnly` Cookie** | Depends on expiration attributes | Yes | Can be read just like tokens in `localStorage` | Yes due to automatic browser attachment, per cookie policy |

**No storage option eliminates XSS risk.** Evaluate the whole system: credential type, lifetime, revocation capability, what leaks if XSS occurs, authentication mechanism, and backend defenses.

### 3.1. Keeping Access Tokens Only in Memory

Example SPA holding a short-lived access token scoped within a module:

```javascript
// auth-state.js — temporary in-memory example
let accessToken = null;

export function setAccessToken(token) {
  accessToken = token;
}

export function clearAccessToken() {
  accessToken = null;
}

export async function apiGet(path) {
  if (!accessToken) throw new Error("Not authenticated");

  return fetch("https://api.example.com" + path, {
    headers: { Authorization: "Bearer " + accessToken }
  });
}
```

**Pros:** secrets are not explicitly written to persistent browser storage; reload/tab close clears state; straightforward `Authorization` usage for Bearer-accepting APIs.

**Trade-offs:** reloads drop login state and tabs do not share state automatically; a session-recovery strategy is needed for seamless UX. **XSS can still abuse the credential while the page is active**, even when the variable is not on `window`. Closures/module scope only limit casual access; they are not a security boundary against malicious code running in the same origin.

Real-world architectures often pair **short-lived in-memory access tokens + a better-protected refresh mechanism**. If the refresh endpoint relies on an `HttpOnly` cookie, address CSRF and cookie policies rather than assuming it is automatically a complete security protocol.

### 3.2. Tokens in localStorage

The following works functionally yet carries credential-storage risks:

```javascript
// Example illustrating risk; storing refresh tokens here is not recommended.
localStorage.setItem("access_token", token);
const saved = localStorage.getItem("access_token");

await fetch("https://api.example.com/api/me", {
  headers: { Authorization: "Bearer " + saved }
});
```

`localStorage` is convenient because it survives reloads and is shared across same-origin tabs. Yet that very persistence lets tokens be stolen by a **single XSS**, a privileged malicious browser extension, or compromised third-party scripts on the page. An attacker can then replay the token from another machine until it expires or is revoked.

Do not store **long-lived refresh tokens**, session IDs, or privileged credentials in `localStorage` just to avoid "losing login on page refresh." Encrypting tokens and storing the decryption key in JavaScript/`localStorage` **does not defeat XSS** either: malicious scripts can grab the key or invoke decryption directly. `sessionStorage` shortens cross-tab persistence yet suffers the same readability by same-origin JavaScript.

### 3.3. HttpOnly Cookies for Sessions or Refresh Tokens

Example response after successful backend authentication:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Attribute meanings:

| Attribute | Effect |
| --- | --- |
| `HttpOnly` | JavaScript cannot read/modify the cookie value via `document.cookie`; the browser can still send it on HTTP requests |
| `Secure` | Sent only over secure connections (HTTPS; development behavior on `localhost` can differ) |
| `SameSite=Lax` | Reduces many cross-site cookie sends; still permits certain safe top-level navigations, so does not replace CSRF tokens |
| `SameSite=Strict` | Stricter, though it can disrupt inbound links from other sites and login flows |
| `SameSite=None; Secure` | Allows cookie consideration in cross-site contexts; subject to browser third-party cookie restrictions/blocking |
| `Max-Age`/`Expires` | Sets cookie lifetime; must align with server-side session/token lifecycles |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` attribute; prevents setting the cookie across the wider domain |

The `__Host-session` cookie issued above by `api.example.com` is **host-only** for `api.example.com`, not shared freely across subdomains. `HttpOnly` does not hide cookies from the user's own DevTools or the receiving server; it restricts access by JavaScript.

With session cookies, the backend tracks session state and can revoke sessions centrally. If placing a **JWT inside an `HttpOnly` cookie** instead of an opaque session ID, CSRF risk remains because the cookie is still sent automatically. JWT format alone does not make cookie policies safer.

## 4. Cookies, CORS, and CSRF: Three Distinct Concerns

In the `https://app.example.com` → `https://api.example.com` example:

```javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
const profile = await response.json();
```

`credentials: "include"` tells the browser to consider sending eligible cookies even though the request is **cross-origin**. It does not override `SameSite`, `Secure`, domain/path, third-party cookie blocks, or user privacy settings. The API must return corresponding CORS headers:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

For requests using credentials mode `include`, **`Access-Control-Allow-Origin: *` is invalid**. If the request carries `Content-Type: application/json` or an `X-CSRF-TOKEN` header, the browser normally sends a **CORS `OPTIONS` preflight**; preflights must be handled before endpoint authentication checks. Preflights do not carry the actual request's session cookies.

**CSRF (Cross-Site Request Forgery)** is the risk of another site causing the browser to send a state-changing request to a logged-in site using automatically attached credentials such as cookies. Blocking JavaScript from reading responses via CORS is **not enough** to stop the server from executing the request. `SameSite=Lax` mitigates many cases, yet you still need to evaluate CSRF tokens/`Origin` checks for state-changing operations and your specific application model.

Example API using session cookies and CSRF tokens:

```http
GET /api/csrf HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: __Host-session=<opaque-random-id>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true

{"token":"<csrf-token>"}
```

Then the frontend sends:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: __Host-session=<opaque-random-id>
Content-Type: application/json
X-CSRF-TOKEN: <csrf-token>

{"productId":42,"quantity":2}
```

The CSRF token is issued for the session and checked by the server on dangerous requests; the API **never mutates state on `GET`**. The CSRF token can reside in JavaScript memory to set the header; it is **not a session secret** and **does not prevent XSS**. XSS running in the valid frontend can also fetch the CSRF token and act as the user.

> **Keep distinct:** CORS controls cross-origin JavaScript response reading; `SameSite` governs cookie sending by site; `HttpOnly` blocks JS reading cookies; authentication/authorization decide what a user may do; CSRF protection guards state-changing requests relying on auto-sent credentials.

## 5. Choosing a Token-Storage Architecture

### Approach A — Session Cookie + Stateful Backend

Fits first-party web apps with their own backend:

1. Browser submits credentials to the backend over HTTPS, after obtaining a CSRF token if cookie-based login requires it.
2. Backend authenticates, generates a **random, unpredictable** session ID, and stores the session server-side (optionally Spring Session/Redis for multi-node sharing).
3. Backend sets a `Secure; HttpOnly; SameSite` cookie with an appropriate lifetime.
4. Browser attaches the cookie on API calls. Backend checks session, per-resource authorization, and CSRF tokens on state-changing operations.
5. Logout revokes the server session and clears the cookie. Sensitive logins should enforce timeouts and session ID rotation to prevent session fixation.

**Benefits:** JavaScript never holds long-lived tokens; backend revokes sessions easily. **Costs:** requires session and CSRF management, careful handling of subdomains/cross-site cookies, and infrastructure scaling considerations.

### Approach B — Backend for Frontend (BFF)

When a frontend calls multiple downstream APIs or integrates OAuth/OIDC, a **BFF** is worth strong consideration: the browser holds a session cookie to a same-origin (or tightly configured same-site) backend, while the BFF keeps access/refresh tokens server-side and calls downstream APIs.

```mermaid
flowchart LR
    U["Browser / SPA"] -->|"HttpOnly Cookie + CSRF"| B["BFF / Spring"]
    B -->|"Bearer access token"| A["Downstream REST API"]
    B -->|"Refresh token (server-side)"| I["Authorization Server"]
```

This reduces the OAuth credentials visible to JavaScript and avoids storing refresh tokens in the browser. Still, **a BFF remains exposed to unauthorized actions under XSS**; XSS prevention, downstream API authorization, and CSRF defenses remain mandatory.

### Approach C — SPA Directly Using OAuth/OIDC Bearer Tokens

When no BFF exists and the frontend is an OAuth public client, use the **Authorization Code flow with PKCE** and validate `state` and redirect URIs per identity-provider rules; **never** embed a client secret in JavaScript. Keep access tokens **short-lived in memory** where feasible.

If public-client refresh tokens are needed, follow authorization server policies (e.g., rotation, token binding, tight lifetimes) while recognizing that refresh tokens present in the browser are attractive XSS targets. Rotation/expiry limits the blast radius of stolen tokens yet **does not stop active XSS**.

Never place access tokens in URLs/query strings, persistent `localStorage`, logs, analytics tools, or frontend error reports. When architecture permits, prefer a BFF/session model to shrink token exposure in JavaScript.

## 6. Illustrative Configuration with Java/Spring

### 6.1. Session Cookie Settings

In a **Spring Boot** app using HTTP sessions, configure in `application.yml`:

```yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        path: /
        http-only: true
        secure: true
        same-site: lax
```

Production deployments require HTTPS, omitting `Domain` on `__Host-` cookies, and server-side session timeouts per policy. Reverse proxies must forward HTTPS protocol metadata accurately if the app infers request scheme. `SameSite=Lax` suits many same-site flows; frontends and backends on **different sites** must evaluate `SameSite=None; Secure`, CSRF, and third-party cookie restrictions rather than blindly switching to `None`.

Illustrative Spring Security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .cors(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/csrf", "/api/public/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is a **skeleton configuration** using Spring Security's default form login. An SPA logging in via JSON needs an appropriate authentication endpoint/mechanism; this does not replace real auth configuration. `csrf(Customizer.withDefaults())` preserves CSRF protection on state-changing methods; the SPA needs a flow to **retrieve and submit CSRF tokens** and tests verifying login/logout under Spring Security's behavior.

Example endpoint exposing the CSRF token stored on the request by Spring Security:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfApi {
    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> csrf(HttpServletRequest request) {
        CsrfToken token =
            (CsrfToken) request.getAttribute(CsrfToken.class.getName());
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("token", token.getToken()));
    }
}
```

This reads `CsrfToken` placed on the request by the CSRF filter; test against your actual Spring Security version and `CsrfTokenRequestHandler` setup. With `CookieCsrfTokenRepository` and an SPA, the default header may be `X-XSRF-TOKEN`, and you must handle token exposure/rotation after authentication. Never use an **`HttpOnly` session cookie's** value as a CSRF token.

### 6.2. Proper CORS When the Frontend Is Cross-Origin

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Content-Type", "X-CSRF-TOKEN")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

When the backend checks CSRF tokens via `X-CSRF-TOKEN` and accepts JSON, the frontend can call:

```javascript
const base = "https://api.example.com";
const csrfResponse = await fetch(base + "/api/csrf", {
  credentials: "include"
});
if (!csrfResponse.ok) throw new Error("Failed to obtain CSRF token");
const { token: csrfToken } = await csrfResponse.json();

const result = await fetch(base + "/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42, quantity: 2 })
});
if (!result.ok) throw new Error("HTTP " + result.status);
```

This example assumes **already-authenticated login** and a compatible server CSRF setup. `Content-Type: application/json` and `X-CSRF-TOKEN` trigger a preflight; `OPTIONS` is handled by CORS before authentication. Actual responses must also include matching CORS headers. Placing frontend and backend behind a reverse proxy on the **same origin** often eliminates much of this CORS complexity.

## 7. Reducing XSS Risk Beyond Token Storage

**Priority order should start by preventing malicious script execution:**

1. **Context-aware escaping/output encoding:** use `textContent`/text bindings; never pass user input into `innerHTML`, `eval`, or `javascript:` URLs. Use vetted sanitization when business rules mandate HTML.
2. **Content Security Policy (CSP):** use properly randomized script nonces/hashes, restrict script sources, `object-src 'none'`, `base-uri 'none'`. CSP reduces attack surface without replacing XSS elimination.
3. **Third-party script and dependency governance:** minimize scripts executing inside the app origin; pin/audit dependencies and control CSP/script loading.
4. **Principle of least privilege:** keep access tokens scoped to narrow audiences/scopes with short TTLs, and enforce authorization on every endpoint and resource.
5. **Session lifecycle:** revoke sessions/refresh tokens on logout, handle token expiry cleanly, monitor anomalies, and never log credentials in URLs, logs, or analytics.

Illustrative CSP (nonces must be freshly randomized per response, never static):

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<random-per-response>'; object-src 'none'; base-uri 'none'
```

**Trusted Types** can be added in supporting browsers to lock down dangerous DOM sinks. Never relax CSP broadly with `unsafe-inline` just because a snippet gets blocked; fix script loading and roll out CSP in report-only mode before enforcing on large systems.

## 8. Testing and Diagnostics in Browsers and Spring

### 8.1. Checklist by Security Boundary

| Scenario | Expected Outcome |
| --- | --- |
| After login, inspect DevTools → Application → Cookies | Session cookie has `HttpOnly`, `Secure`, `SameSite`, right host/path scope, and lifetime |
| Run `document.cookie` on the legitimate page | `HttpOnly` session cookie value does not appear |
| Open DevTools → Application → Local Storage | No access/refresh tokens present if session/BFF architecture is used |
| Send `POST` with session cookie yet missing/wrong CSRF token | Backend rejects (typically `403`), order not persisted |
| Send request from disallowed origin | Browser blocks reading response; server-side authorization still enforces checks |
| Log out and replay old session ID | Server rejects the invalidated session |
| Reload/close tab with in-memory-only tokens | Token state clears; any session-recovery flow is explicitly designed |
| Render data containing special HTML characters | Displayed as plain text, zero script execution |

To inspect the HTTP response of the CSRF token endpoint (which may create a new session and emit a cookie, depending on config):

```bash
curl -i "https://api.example.com/api/csrf"
```

This checks only the HTTP response; `curl` does not enforce `HttpOnly`, `SameSite`, or CORS like a browser. Inspect `Set-Cookie` on the response that actually issues the cookie (e.g., login/session creation) in Network; JavaScript cannot read `Set-Cookie` via `response.headers.get("set-cookie")`.

### 8.2. MockMvc: Verifying Backend CSRF Enforcement

Suppose `POST /api/orders` requires an authenticated user and returns `201 Created` on success. With Spring Security Test:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void postWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(user("alice"))
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":2}"))
        .andExpect(status().isForbidden());
}

@Test
void postWithCsrfCanReachAuthorizedEndpoint() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(user("alice"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":2}"))
        .andExpect(status().isCreated());
}
```

This is a **test template**: it needs an initialized `mockMvc`, `@Test`, the security filter chain, controller, and data/test setup for `alice`. The second test may return another status depending on endpoint contract and permissions; the goal is proving requests traverse the CSRF filter and authorization, not assuming `with(csrf())` authorizes arbitrary resources.

Additional tests to include:

- **Cookies:** assert `Set-Cookie` includes `HttpOnly`/`Secure`/`SameSite`; test expired cookies and revoked sessions.
- **CORS:** valid origins receive an explicit `Access-Control-Allow-Origin`, never wildcard + credentials; preflights never return `401`.
- **XSS:** inject test HTML strings into product names/comments; verify the frontend renders them as text with zero script execution. Test in a real browser via Playwright/Cypress rather than relying on `MockMvc` for DOM safety.
- **Authorization:** account A's token or session must be rejected when accessing B's private resources, even if the frontend alters URLs.
- **Secrets:** tokens never appear in URLs, history, `localStorage` (unless intended), error responses, logs, or telemetry services.

## 9. Scenario Exercises

**Exercise 1 — Architecture comparison.** A banking SPA currently stores a 15-minute access token and a 30-day refresh token in `localStorage`. Identify the risks under XSS, how long credentials remain usable, and propose a safer BFF/session-cookie or refresh design. Cover CSRF, logout, and revocation.

**Exercise 2 — Behavior analysis.** A page uses a `Secure; HttpOnly; SameSite=Lax` cookie. An XSS script is injected via a comment. Can the script read the cookie string via `document.cookie`? Can it call `POST /api/orders` on the user's behalf? If the API uses a CSRF token, can the same-origin XSS script obtain that token?

**Hint:** It cannot read the `HttpOnly` cookie value directly; however, same-origin script can submit requests carrying the cookie and obtain any CSRF token reachable by the legitimate frontend. That is why fixing XSS and enforcing backend authorization remain essential.

**Exercise 3 — Debugging.** Frontend at `https://app.example.com` calls API at `https://api.example.com` with `credentials: "include"`. `OPTIONS` preflight returns `204`, yet the browser reports a CORS error and cannot read `GET /api/me`. The API returns `Access-Control-Allow-Origin: *`. Fix the CORS response and list the requirements for `Access-Control-Allow-Credentials`, cookies, `SameSite`, and `Secure`.

**Exercise 4 — Spring practice.** Configure Spring Security session-based login, enable CSRF, expose `GET /api/csrf`, and protect `POST /api/orders`. Write two `MockMvc` tests for missing/present CSRF tokens and one browser test verifying the `HttpOnly` cookie. Explain why `GET` must never perform write operations.

### Self-Assessment Questions

Can you answer clearly: **Does JavaScript need to read the token, or does the browser just need to carry the credential?** If JavaScript does not need to read it, why put a refresh token in `localStorage`? If storing access tokens in memory, how does the reload/refresh flow work? If using cookies, where is CSRF verified? And if XSS occurs, what actions can an attacker still execute?

## References

- [OWASP — HTML5 Security Cheat Sheet: Local Storage](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
