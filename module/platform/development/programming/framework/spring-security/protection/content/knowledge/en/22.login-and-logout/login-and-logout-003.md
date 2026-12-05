# Fresh CSRF Tokens After Authentication State Changes

## Objectives and Context

In a cookie/session-based Spring Security application, a flow can look completely normal: a user opens the login form, submits the right password, and receives a success response; immediately afterward, the SPA calls **POST /api/profile** and gets **403 Forbidden**. Another scenario: the user just logged out, clicks sign in again using the form in the old tab, and hits an **invalid CSRF token** error. These errors usually happen because **the old CSRF token is no longer valid after the authentication state changed**.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, focusing on Spring Security's HTTP and browser defense layers. The direct topic is **"Fresh CSRF Tokens After Authentication State Changes"**; examples cover both **Servlet/Spring MVC** and **Reactive/WebFlux**, while connecting to session protection, cookies, CORS, security headers, OAuth2/OIDC, and browser testing.

After this lesson, you can:

1. Diagram the **anonymous → login → authenticated → logout → anonymous** lifecycle and pinpoint when old CSRF tokens are discarded.
2. Distinguish **the CSRF token stored in the repository**, **the token returned to the browser**, and **the masked token value used to mitigate BREACH**.
3. Understand the responsibilities of **CsrfAuthenticationStrategy**, **CsrfLogoutHandler**, the **deferred/lazy CSRF token** mechanism, and stack-specific equivalents.
4. Design traditional form login/logout, SPAs, and BFFs to **fetch a fresh token after authentication state changes** without disabling CSRF.
5. Configure **HttpSecurity/SecurityFilterChain** on Servlet and **ServerHttpSecurity/SecurityWebFilterChain** on WebFlux.
6. Choose among **HttpSessionCsrfTokenRepository**, **CookieCsrfTokenRepository**, and Reactive repositories based on application requirements.
7. Troubleshoot **403s**, session ID rotation, blocked cookies, CORS preflights, multiple tabs, and custom authentication flows.
8. Verify through testing that **old tokens are rejected where revocation is required**, fresh tokens work, and the backend still enforces resource authorization.

## 1. Starting from a Real Bug: POST After Login Returns 403

Suppose an SPA executes these steps:

~~~text
[1] Unauthenticated browser
    GET /csrf                → receives token T0

[2] Browser submits login form
    POST /login + T0         → valid password, login succeeds

[3] Frontend keeps T0 in a JS variable or state manager
    POST /api/profile + T0   → 403 because old token is no longer valid

[4] Frontend fetches token from the current session
    GET /csrf                → receives token T1

[5] Frontend retries the user-initiated action
    POST /api/profile + T1   → passes CSRF check, still requires authz/business checks
~~~

In a typical Spring Security configuration using CSRF protection and session-based authentication, **the old CSRF token is cleared upon successful authentication**. When the frontend still sends T0, the token may no longer match the repository or current session. The rejection is **intentional security behavior**, not evidence that CsrfFilter should be disabled.

A similar error commonly occurs after **POST /logout**: the authenticated session's token is cleared, yet the page or JavaScript still holds the old token and uses it for another POST, including logging back in.

### 1.1. Three Diagnostic Questions

Do not start by asking "how do I turn off CSRF?" Instead, ask:

- **Did the previous request change authentication state?** Login, logout, auto-login, account switching, or a custom authentication flow can affect tokens/sessions.
- **Which phase did the browser's token come from?** An anonymous pre-login session, an authenticated pre-logout session, or another tab holding stale state?
- **Are the token repository and current cookie/session still in the same context?** If the session ID changed or the token was cleared, the token cached on the frontend may no longer be valid.

A **403** response can come from CSRF, authorization, or another filter. Check logs and requests rather than blaming every 403 on "token rotation."

### 1.2. CSRF Is Not Authentication

A CSRF token helps the server distinguish a state-changing request sent through a legitimate flow from a request an external website tries to make the browser send with its credentials. It **does not prove user identity** and **does not grant permission to modify data**.

| Mechanism | What must be verified? | What must NOT be assumed? |
| --- | --- | --- |
| **Authentication** | Who is the actual principal? | That the user intentionally initiated every cookie-bearing request. |
| **CSRF protection** | Does the unsafe request carry a valid token per repository/handler? | That the principal is allowed to modify every resource. |
| **Authorization** | Does the principal have permission for the specific resource/tenant? | That having a CSRF token is sufficient. |
| **Session management** | Are the session ID and security context still valid? | That a cookie present in the browser means the server session is alive. |
| **CORS** | Which origin's JavaScript can read cross-origin responses? | That all invalid POSTs are blocked before reaching the server. |
| **CSP/XSS defense** | How are scripts and data executed in the document? | That a same-origin XSS script cannot call the API. |

Therefore, a POST request carrying a **fresh CSRF token** can still return 401 (unauthenticated), 403 (insufficient permissions), or a business error. These outcomes must be distinguished individually.

## 2. Token Lifecycle Across Login and Logout

For an application using cookies/sessions and the stack's default CSRF mechanism, a helpful mental model is:

~~~mermaid
sequenceDiagram
    participant B as Browser / SPA
    participant S as Spring Security
    participant R as CSRF repository / session store

    B->>S: GET /csrf while anonymous
    S->>R: Load or create token T0
    R-->>S: T0
    S-->>B: Return token T0 + session cookie if needed

    B->>S: POST /login + T0 + credentials
    S->>R: Verify T0
    S->>S: Authentication succeeds
    S->>R: Clear old token per authentication strategy
    S->>S: Session strategy handles session ID
    S-->>B: Login success + new cookie/session if needed

    B->>S: GET /csrf while authenticated
    S->>R: Load or create token T1
    R-->>S: T1
    S-->>B: Return token T1

    B->>S: POST /api/profile + T1
    S->>R: Verify T1
    S->>S: Check authentication + authorization
    S-->>B: Business response

    B->>S: POST /logout + T1
    S->>R: Verify token T1
    S->>S: Logout handlers clear context/session/CSRF
    S-->>B: Logout success

    B->>S: GET /csrf after logout if re-login needed
    S->>R: Load or create token T2 for new context
    S-->>B: Return token T2
~~~

**T0, T1, and T2 are conceptual labels**, not mandatory framework formats or variable names. Certain repositories or token handlers may store/represent tokens differently. When evaluating behavior, the key question is not whether every observed string differs byte-for-byte, but **whether a pre-transition token is still accepted in the wrong context**.

### 2.1. Key Milestones to Remember

| Moment | User / state | Token to use | Notes |
| --- | --- | --- | --- |
| Open login page | Anonymous | T0 issued pre-login | Form POST /login also needs a CSRF token in session-based models. |
| Submit POST /login | Anonymous when request starts | T0 | CSRF is checked before authentication succeeds. |
| Immediately after login succeeds | Authenticated | **Do not keep reusing T0 by default** | Authentication strategy may clear the old CSRF token. |
| GET /csrf or render new page | Authenticated | T1 issued/loaded from repository | Deferred token must be accessed to issue a real token to the client. |
| Business POST/PUT/PATCH/DELETE | Authenticated | Valid T1 | Still requires object-level authorization. |
| POST /logout | Authenticated | T1 | CSRF verified before logout handlers clear state. |
| Immediately after logout | Anonymous | **Do not keep using T1** | Logout cleanup normally deletes the token and may invalidate the session. |
| New login page GET / GET /csrf | Anonymous | T2 | Prepares next login with a fresh context. |

### 2.2. Why Clear Tokens at Authentication Boundaries?

Before login and after login, the browser may still be **the same device**, yet **the privilege context has changed**. A CSRF token issued while anonymous should not unconditionally remain valid evidence for all actions once the user authenticates.

Upon logout, the authenticated context has ended. If the old token remained unmanaged, a page or tab might attempt to reuse it after session cleanup. Clearing tokens binds them to the appropriate authentication phase, though **it does not replace session invalidation or authorization**.

### 2.3. Rotating the Session ID and Clearing the CSRF Token Are Different Things

After Servlet login, Spring Security can invoke a **session fixation** defense strategy (such as changeSessionId) and a CSRF token cleanup strategy. Do not conflate them:

- **Session fixation protection**: protects the session identifier when the principal changes.
- **CsrfAuthenticationStrategy**: handles the CSRF token across authentication according to the repository.
- **CsrfLogoutHandler**: clears the CSRF token during logout via Spring Security's pipeline.
- **SecurityContext**: holds verified authentication details.

With a repository backed by HttpSession, rotating the ID or invalidating the session affects where the token lives; still, the exact behavior must be verified against the **actual session strategy and repository**. With a cookie-backed repository, you must never guess the relationship between session ID and CSRF token merely from cookie names.

## 3. Spring Security Mechanisms: Clearing Tokens on Authentication and Logout

### 3.1. Servlet: CsrfAuthenticationStrategy

In a Servlet application with CSRF protection, Spring Security uses **CsrfAuthenticationStrategy** alongside authentication to **clear the stored CSRF token**. This means:

~~~text
Login POST carrying valid old CSRF token
  → CsrfFilter verifies token
  → AuthenticationFilter authenticates principal
  → Authentication session strategy executes
  → Old CSRF token is cleared per configuration
  → Next unsafe request must use a token matching the new context
~~~

In standard Spring Security login setups, token cleanup is expected defensive behavior. With a **custom authentication filter**, **manual login**, or **manually populated SecurityContextHolder**, never assume every strategy ran automatically as in formLogin. Inspect the filter chain and invoke the proper lifecycle hooks or integrate equivalent security handling.

### 3.2. Servlet: CsrfLogoutHandler

When a valid logout request passes through **LogoutFilter**, the logout handler chain typically includes **CsrfLogoutHandler** to clear the stored CSRF token from the configured repository.

Logical sequence:

~~~text
POST /logout + cookie + token T1
  ↓
CsrfFilter validates T1
  ↓
LogoutFilter and handlers:
  - Clear Authentication / SecurityContext
  - Invalidate HttpSession if policy requires
  - Clear CSRF token T1
  - Clear remember-me / other credentials if configured
  ↓
LogoutSuccessHandler redirects or returns 204
~~~

If an app uses a custom controller that only deletes cookies and returns 200, it may **bypass CsrfLogoutHandler**, session invalidation, and cleanup of other credentials. Prefer the **logout DSL** and plug in additional handlers rather than replacing the whole pipeline with incomplete manual code.

### 3.3. Reactive/WebFlux: Corresponding Components

In WebFlux, Spring Security uses **WebFilter**, **ServerCsrfTokenRepository**, and reactive login/logout components. The goal is the same: CSRF tokens follow authentication/logout transitions, and subsequent requests receive tokens aligned with the WebSession/cookie repository.

However, **never copy Servlet classes verbatim into Reactive**: HttpSessionCsrfTokenRepository, CsrfFilter, and HttpServletRequest do not belong to WebFlux. In WebFlux, inspect **ServerHttpSecurity**, CSRF token creation via **Mono<CsrfToken>**, WebSession, and the reactive handlers involved.

### 3.4. Do Not Generate New Tokens in JavaScript

An anti-pattern:

~~~javascript
// DOES NOT issue a valid CSRF token recognized by Spring Security.
const csrfToken = crypto.randomUUID();
await fetch("/api/profile", {
  method: "POST",
  headers: { "X-CSRF-TOKEN": csrfToken }
});
~~~

A random string generated by the frontend **is not a token issued/accepted by the server repository**. Valid CSRF tokens must come through a backend-synchronized mechanism, such as template rendering or **GET /csrf** backed by Spring Security's CSRF protection.

### 3.5. Do Not Conflate CSRF Tokens with Access Tokens

| Value | Purpose | Behavior after auth change |
| --- | --- | --- |
| **CSRF token** | Validates unsafe browser requests per repository/handler. | May be cleared on login/logout; re-fetch token in new flow. |
| **Session cookie** | Locates server session holding authentication context. | Login may rotate ID; logout invalidates session. |
| **OAuth2 access token** | Calls APIs for the target audience/scope. | Has its own lifetime/revocation; never replaces CSRF token. |
| **Refresh token** | Obtains new access tokens when permitted. | Has its own rotation/revocation policy; usually longer-lived. |
| **OIDC ID token** | Authenticates subject to the client per OIDC. | Not a CSRF token or general API access token. |
| **OAuth2 state** | Binds authorization callback to the initiated request. | Expires with the OAuth login flow; never replaces form CSRF token. |

Each token type has **a distinct issuer, recipient, purpose, and lifecycle**. Sharing the word "token" never makes them interchangeable.

## 4. Deferred CSRF Tokens: Cleared Without Automatically Reappearing

An easily overlooked detail in modern Spring Security is the **deferred/lazy CSRF token**. This avoids accessing the session/repository on requests that do not need a token.

### 4.1. Lazy Does Not Mean Unprotected

When a GET request does not need CSRF validation to proceed, the CSRF token may **not be loaded or generated immediately**. The framework can supply a **Supplier/CsrfToken** waiting to be evaluated; only when code actually reads the token value does the repository load/create and persist it appropriately.

Consequently:

~~~text
POST /login succeeds → old token is cleared
  ↓
Success HTTP response may not contain a new token
  ↓
Browser needs a token for the next POST
  ↓
GET /csrf or render a page with a form → code accesses token
  ↓
CSRF repository creates/loads appropriate token and returns it to browser
~~~

If the frontend assumes Spring Security always writes a new token cookie **directly in the POST /login response**, it may end up keeping the stale token.

### 4.2. When Is the New Token Materialized?

Common triggers:

- A server-rendered page includes a POST form and the template actually resolves the CSRF token for the hidden input.
- A **GET /csrf** controller injects CsrfToken and calls **getToken()**, triggering resolution.
- An SPA using a cookie repository configures a request handler to **force-load the token** on requests that should refresh the CSRF cookie.
- A framework-guaranteed code path accesses the deferred token per request handler requirements.

Conversely, GET /health or GET /public that never touches the CSRF token may not generate or save a new token; this is a normal optimization, not a bug when those endpoints do not need a token.

### 4.3. A Promise That Causes Bugs

A custom success handler like:

~~~java
// Illustrative: handler returns success without issuing a token itself.
response.setStatus(204);
~~~

does not guarantee a new token is returned to the SPA. **HTTP 204 has no body**; the session cookie may change, yet the frontend still needs a mechanism to fetch a valid token for the next unsafe request.

The API contract should make this explicit: after login/logout, the frontend must **invalidate its CSRF token cache** and **fetch a fresh token from a server-provided endpoint**, unless the application implements and thoroughly tests another synchronization mechanism.

## 5. BREACH Masking and the Difference Between Raw and Presented Tokens

An important point in Spring Security 6 is that the default setup may apply **XOR masking** to mitigate **BREACH** risks when CSRF tokens appear in compressed responses containing attacker-influenced data.

### 5.1. Why Can the Observed Token Change Even When the Session Doesn't?

Suppose the repository stores a **raw token R**. Each time a page renders, the request handler can generate a **masked token** from R combined with a fresh random mask:

~~~text
Repository:
  Raw token R  ────────────────┐
                               │
Response GET /form #1          │  random mask N1 → visible token M1
Response GET /form #2          │  random mask N2 → visible token M2
Response GET /form #3          │  random mask N3 → visible token M3

M1, M2, M3 can differ even though raw token R has not changed.
~~~

The server **unmasks** the value returned by the request and compares it against the raw token in the repository according to the selected handler.

**Takeaway:** Never treat "two GETs returned different CSRF strings, so the token definitely rotated" as proof. Conversely, repeating the same masked token may still succeed within the same context if the repository has not cleared the token. Always test **validity after state transitions**, not mere byte comparisons.

### 5.2. BREACH, XSS, and CSRF Are Different Layers

- **BREACH mitigation** addresses secret inference via compression/response-length side channels under specific conditions.
- **CSRF repository** determines which token is accepted during request processing.
- **XSS defense** prevents malicious scripts from running on the same origin, reading pages, and sending requests on the user's behalf.
- **Authentication/authorization** verifies the principal and business permissions.

Enabling masking does not stop XSS; an XSS script able to read responses/forms on a trusted origin can read the visible token and submit requests.

### 5.3. Cookie Tokens and Form Tokens May Differ in Format

When using **CookieCsrfTokenRepository**, the cookie typically holds the **raw token**. With a default XOR-masking handler, the token placed into request attributes/forms may be a **masked token**. An SPA reading the raw token straight from the cookie and putting it into a request header may get rejected if the request handler expects a masked form token.

This is why some Spring Security 6 SPA setups need a **custom CsrfTokenRequestHandler**, resolving **raw header tokens** when read from cookies while still supporting masked form parameters for HTML forms.

**Never fix this by disabling CSRF or blindly turning off all masking.** Follow a pattern officially supported by Spring Security and test it against your framework version.

## 6. Choosing a CSRF Repository: Where Does the Token Live?

The repository decides **where the raw token is stored** and how it is loaded/cleared. Two common Servlet choices:

| Repository | Storage location | Best fit | Notes on auth changes |
| --- | --- | --- | --- |
| **HttpSessionCsrfTokenRepository** | Server-side session. | Form login/server-rendered apps or session-backed APIs with a token endpoint. | Token ties to session; login/logout cleanup invalidates prior tokens per flow. |
| **CookieCsrfTokenRepository** | Browser cookie, following double-submit mechanics. | SPAs reading cookies or frontend/edge architectures with a CSRF cookie contract. | Cookie token may be cleared on login/logout; deferred generation must be triggered to get a new cookie. |
| **Custom CsrfTokenRepository** | Custom design. | Special infrastructure/integration requirements. | Must guarantee unpredictability, integrity/scope, and flow-aligned clearing/rotation; do not skip auth hooks. |

The repository **does not replace session authentication**. A cookie containing a CSRF token is not necessarily the session cookie; if the CSRF cookie is JavaScript-readable, treat it strictly as an **anti-CSRF token**, never as proof of user authentication.

### 6.1. CookieCsrfTokenRepository and HttpOnly

By default, prevent JavaScript from reading sensitive cookies. With **CookieCsrfTokenRepository**, an SPA can explicitly allow JavaScript to read the CSRF cookie:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Only use when the frontend genuinely needs to read the CSRF cookie in JavaScript.
CookieCsrfTokenRepository repo =
        CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

**withHttpOnlyFalse() should never be applied to session cookies.** It only changes readability of this repository's **CSRF cookie**; the session ID cookie must remain **HttpOnly**. With a **JSON-returning GET /csrf** endpoint, the frontend usually does not need to read any CSRF cookie directly and can keep HttpSessionCsrfTokenRepository.

### 6.2. Cookie Scope and Cross-Origin SPAs

Cookies are not isolated by **port**, but are scoped by **Domain/host, Path, Secure, and SameSite**. When frontend **app.example.com** calls API **api.example.com**, a host-only cookie set by api.example.com **does not appear in app.example.com's document.cookie** even though both hosts are same-site. If an SPA needs to read a CSRF cookie directly, design **scope and trust boundaries** carefully; never broaden Domain purely for convenience, as untrusted subdomains increase risk.

A cleaner approach is having the **SPA call GET /csrf via credentialed CORS**, receive the token in JSON, and send it in a POST header without letting frontend JS read API cookies via document.cookie.

### 6.3. Do Not Persist CSRF Tokens Indefinitely in localStorage

If the frontend stores a CSRF token in localStorage and reuses it across reloads, logins, logouts, or account switches, the token may **already be invalid**. This is not a reason to use localStorage to "stay logged in"; a CSRF token **is not a login credential**.

Simple strategy:

- Keep the token in **in-memory application state**, tied to the current session and auth state.
- **Clear the token cache** when starting login/logout or detecting a session principal change.
- **Re-fetch the token** once auth state stabilizes before the next unsafe request.
- If a tab reloads, initialize the token from the server rather than trusting an old token in localStorage.
- Never log full tokens or place tokens in URL queries/history/analytics.

Do not assume clearing localStorage or browser cookies **revokes the server session**: that is a separate responsibility.

## 7. Spring Security Servlet: Standard Pattern for Form Login and Fresh Tokens

With **Spring Boot 3.x / Spring Security 6.x / Spring MVC/Servlet**, you can keep the default CSRF configuration and expose a small endpoint for the frontend to fetch tokens.

### 7.1. SecurityFilterChain Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/assets/**").permitAll()
                        .requestMatchers("/csrf").permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form.permitAll())
                .csrf(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation ->
                                fixation.changeSessionId()))
                .logout(logout -> logout
                        .invalidateHttpSession(true)
                        .permitAll())
                .build();
    }
}
~~~

**Conditions to understand:**

- **POST /login** still requires a CSRF token. **permitAll** only controls login authorization; it does not bypass CsrfFilter.
- **POST /logout** still requires a CSRF token when CSRF is enabled. Default GET /logout renders a confirmation page rather than logging out in standard configurations.
- **changeSessionId()** defends against session fixation; it is not what issues a fresh CSRF token to the frontend.
- **/csrf** allows anonymous access because a token is needed **right before login**. The endpoint must never return session IDs or authentication tokens.
- With multiple SecurityFilterChains, verify which chain handles the relevant URLs and ensure no secondary chain accidentally disables CSRF on /login or /logout.
- Servlet's default CSRF repository typically uses the session. If the application switches repositories/handlers, design fresh-token issuance to match.

### 7.2. GET /csrf Token Endpoint

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken csrfToken) {
        // Accessing the actual value triggers resolution of deferred tokens.
        String value = csrfToken.getToken();

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                        "headerName", csrfToken.getHeaderName(),
                        "parameterName", csrfToken.getParameterName(),
                        "token", value));
    }
}
~~~

This endpoint illustrates the CSRF-token-issuing contract; responses may be blocked by authentication/CORS if the application is not aligned. In a session-based app, GET /csrf may cause the browser to receive an **anonymous HttpSession cookie** to store the pre-login token.

**Never expose token responses to all origins with credentials**, and never put tokens in URL queries. GET /csrf should carry **Cache-Control: no-store** and matching proxy/cache policies, as the response is bound to the browser/session context.

In Spring Security 6, the value returned by **getToken()** may be a **masked token** per request handler; it is still a valid value for the frontend to submit under the active configuration. Never replace it with a fixed string or a JS-generated value.

### 7.3. Server-Rendered Flow with Thymeleaf

With properly integrated Spring MVC/Thymeleaf, the login form can be written as:

~~~html
<form th:action="@{/login}" method="post">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username">

  <label for="password">Password</label>
  <input id="password" name="password" type="password"
         autocomplete="current-password">

  <button type="submit">Sign in</button>
</form>
~~~

With proper Spring MVC/Spring Security integration, **RequestDataValueProcessor** automatically inserts the hidden CSRF input on POST forms using **th:action**. Inspect the rendered HTML in the browser, because whether the token field appears depends on the template engine and actual configuration.

Expected rendered HTML structure:

~~~html
<form action="/login" method="post">
  <input name="username">
  <input name="password" type="password">
  <input type="hidden" name="_csrf"
         value="REAL_TOKEN_ISSUED_BY_SPRING_SECURITY">
  <button type="submit">Sign in</button>
</form>
~~~

The example value is a **placeholder**. Never hard-code it in production HTML. After successful login, navigating to a new server-rendered page containing a token-protected form retrieves a token from the new context, avoiding reuse of the pre-login form's token.

### 7.4. Post-Login Pages Use the New Token

Example POST form updating profile details:

~~~html
<form th:action="@{/profile}" method="post">
  <input name="displayName" autocomplete="nickname">
  <button type="submit">Save profile</button>
</form>
~~~

If this page is rendered **after login** and the engine injects the CSRF token properly, the POST request uses a token matching the authenticated session. Never copy the hidden **_csrf** field from the earlier login page into a client-cached form and reuse it after the session changed.

### 7.5. Logout and Re-Login

After a valid POST /logout, the application typically redirects to /login?logout or an equivalent page. While rendering the next login page, Spring Security can issue a fresh token for the **anonymous context**.

If the application replaces the logout success handler with **204 No Content**, the browser will not load a new login page automatically. The SPA must explicitly **GET /csrf** before the next POST /login; do not retain the pre-logout token in JavaScript state.

### 7.6. Custom Authentication: Risk of Skipping Cleanup Strategies

Some applications skip standard formLogin and write a custom controller:

~~~java
// Illustrative anti-pattern; NOT a complete login flow.
SecurityContextHolder.getContext().setAuthentication(authentication);
~~~

Manually placing Authentication into ThreadLocal **does not guarantee** that session strategies, CSRF authentication cleanup, SecurityContextRepository persistence, session fixation protection, and related events/handlers ran. In modern Spring Security, persisting the security context may also require **explicit saving** depending on configuration.

If a custom authentication filter is unavoidable, implement the full sequence:

1. CsrfFilter still protects session/cookie-based login requests.
2. AuthenticationManager/provider verifies real credentials.
3. Appropriate SessionAuthenticationStrategy/CSRF cleanup runs on the success path.
4. Session ID is protected against fixation.
5. SecurityContext is persisted via the appropriate repository.
6. Success/failure handlers neither leak credentials nor skip token refresh.
7. Integration tests verify **old tokens are rejected** after successful authentication per policy.

Never treat "manual login succeeded" as proof that Spring Security's token lifecycle is intact.

## 8. Session-Based SPAs: Token Contract Before and After Auth Changes

An SPA may store CSRF tokens in JavaScript variables, Redux/Pinia, or React state. That is convenient, provided the frontend **binds the token to the current session state** rather than keeping one value indefinitely.

### 8.1. Recommended Frontend–Backend Contract

| Endpoint | Method | Who can call? | Result | CSRF notes |
| --- | --- | --- | --- | --- |
| **/csrf** | GET | Anonymous and authenticated per policy | JSON token for current session; no public caching. | Triggers deferred token, obtains fresh value when needed. |
| **/login** | POST | Anonymous, valid credentials only | Establishes authenticated session or returns error. | Uses token fetched **pre-login**; that token may be cleared on success. |
| **/api/me** | GET | Authenticated | Current user/tenant per session. | Verifies post-login principal; does not replace CSRF. |
| **/api/profile** | POST | Authorized authenticated user | Updates profile data. | Uses token fetched **post-login**. |
| **/logout** | POST | Current session per logout policy | Invalidates auth state, returns 204 or redirects. | Uses pre-logout session token; that token may be cleared on success. |

**Note:** This is an illustrative contract. Default Spring Security may redirect after formLogin/logout; SPAs should agree on an explicit response contract (such as 204 on success) instead of relying on ambiguous client-side 302 handling.

### 8.2. Servlet Config Returning 204 for SPAs

~~~java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler;

@Configuration
class SpaSessionSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/csrf", "/assets/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .permitAll()
                        .successHandler((request, response, auth) ->
                                response.setStatus(
                                        HttpServletResponse.SC_NO_CONTENT))
                        .failureHandler((request, response, exception) ->
                                response.sendError(
                                        HttpServletResponse.SC_UNAUTHORIZED)))
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutSuccessHandler(
                                new HttpStatusReturningLogoutSuccessHandler(
                                        HttpStatus.NO_CONTENT))
                        .invalidateHttpSession(true)
                        .permitAll())
                .build();
    }
}
~~~

**This configuration is an alternative to section 7.1**; do not declare two filter chains with overlapping matchers in the same app. It keeps default formLogin **username/password form parameters** while adapting success/failure responses for SPAs. If the frontend POSTs JSON, implement an authentication mechanism designed to parse JSON; do not assume default formLogin parses JSON.

The backend also needs an authentication provider, cookie/session settings, the **GET /csrf** endpoint, per-API authorization, CORS if cross-origin, and proper security headers.

### 8.3. Frontend Flow with Explicit Token State

An SPA JavaScript example, with same-origin API or properly configured CORS:

~~~javascript
const apiBase = "https://api.example.com";

let csrf = null;
let currentUser = null;

async function fetchCsrf() {
  const response = await fetch(apiBase + "/csrf", {
    credentials: "include",
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error("Failed to obtain CSRF token for current session");
  }

  const data = await response.json();
  if (typeof data.headerName !== "string" ||
      typeof data.token !== "string") {
    throw new Error("Invalid CSRF response");
  }
  csrf = data;
  return csrf;
}

async function login(username, password) {
  // Token for anonymous phase.
  await fetchCsrf();

  const body = new URLSearchParams({ username, password });
  const response = await fetch(apiBase + "/login", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body,
    redirect: "error"
  });

  if (!response.ok) {
    throw new Error("Login failed");
  }

  // Discard anonymous session token T0.
  csrf = null;

  const me = await fetch(apiBase + "/api/me", {
    credentials: "include",
    cache: "no-store"
  });
  if (!me.ok) throw new Error("Failed to verify principal after login");
  currentUser = await me.json();

  // Materialize token T1 for authenticated phase.
  await fetchCsrf();
  return currentUser;
}

async function saveProfile(payload) {
  if (!csrf) await fetchCsrf();

  const response = await fetch(apiBase + "/api/profile", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    throw new Error("Failed to save profile: " + response.status);
  }
}

async function logout() {
  if (!csrf) await fetchCsrf();

  const response = await fetch(apiBase + "/logout", {
    method: "POST",
    credentials: "include",
    headers: {
      [csrf.headerName]: csrf.token
    },
    redirect: "error"
  });

  if (!response.ok) throw new Error("Logout not confirmed");

  // Token T1 no longer belongs to the new anonymous phase.
  csrf = null;
  currentUser = null;
  clearSensitiveClientState();

  // If still showing login form in the SPA:
  await fetchCsrf();
}
~~~

**clearSensitiveClientState()** is an application-implemented function, not a browser API. This snippet assumes the backend is configured to **return 204** on login/logout success; if the backend redirects, align the contract or handle navigation properly.

Important points:

- Calling GET /csrf **immediately after login** synchronizes the token with the new session/auth state; never infer a fresh token exists solely from HTTP 204.
- **Never store passwords or CSRF tokens in URLs, logs, or unnecessary localStorage**.
- If login or logout **suffers a network error after the server already mutated state**, the frontend does not know the exact state; verify the session rather than blindly retrying business actions.
- On **401/403 from the API**, distinguish missing authentication, CSRF, and authorization instead of clearing the token and retrying bulk POSTs.
- If the backend uses **CookieCsrfTokenRepository**, the token/header and request handler contract may differ from the JSON-token example. Never mix both strategies without testing.

### 8.4. When Frontend Sends Multiple Consecutive Unsafe Requests

When a user triggers multiple concurrent POSTs, one token value in the authenticated session can serve those requests **if the repository and policy allow it**. Do not assume rotation is mandatory after **every single POST**. Spring Security does not mean "one-time CSRF token per request."

Conversely, if **one request in a batch** alters authentication (login/logout/account switching), remaining unsafe requests might carry the old-state token and fail, or behave dangerously if a custom token lifecycle is misimplemented.

Design a frontend **auth-transition barrier**:

~~~text
Detect user login/logout/account switch
  → pause new mutations from old session
  → complete state transition
  → clear token cache and stale user state
  → verify current principal
  → GET /csrf for new context
  → allow subsequent mutations
~~~

This is a client coordination principle, not a Spring Security API named "barrier." It helps prevent race conditions, while the backend must still enforce session/authorization on every request.

### 8.5. Network Errors After Logout Do Not Mean Logout Failed

A logout request may have succeeded on the server while the response was blocked by proxy/CORS or lost to a network drop. The frontend must not claim "definitely still logged in" just because fetch threw. Call **GET /api/me** with current cookies to verify state, or show an indeterminate state when offline.

Likewise, **never automatically replay a POST creating an order or transferring funds** simply because a CORS error occurred around a login state change. Refreshing CSRF tokens fixes token errors; it is not a business idempotency mechanism.

## 9. SPAs Reading a CSRF Cookie: Different from JSON-Returned Tokens

Another option is having the SPA read the **XSRF-TOKEN** cookie and send it in the **X-XSRF-TOKEN** header, common when frontend frameworks have built-in XSRF cookie support.

### 9.1. Configuring the Cookie Repository

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Snippet inside HttpSecurity configuration:
http.csrf(csrf -> csrf
        .csrfTokenRepository(
                CookieCsrfTokenRepository.withHttpOnlyFalse()));
~~~

This lets JavaScript **read the CSRF cookie**, not the session cookie. **Never use withHttpOnlyFalse on the session ID cookie**. Browser cookie scoping rules still apply, especially when the frontend is on app.example.com and the API sets host-only cookies on api.example.com.

### 9.2. XOR Masking Issues with Cookie-Derived Headers

Spring Security 6 uses **XorCsrfTokenRequestAttributeHandler** by default. While the cookie holds the raw token, a default handler may expect a masked token from forms. If an SPA simply copies the raw cookie token into a header without configuring an appropriate handler, requests can fail with CSRF 403.

A pattern documented by Spring Security:

- Preserve **XOR masking** for tokens placed in request attributes/forms to mitigate BREACH risks.
- Use **CsrfTokenRequestAttributeHandler** to resolve raw tokens sent in SPA headers.
- Explicitly **load deferred tokens** so the cookie is re-created after old tokens are cleared, rather than waiting for an HTML form to access the token.
- After login/logout, ensure the browser receives a **fresh token cookie** via an appropriate request.

### 9.3. Example CsrfTokenRequestHandler for Servlet SPAs

~~~java
import java.util.function.Supplier;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
            new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
            new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> deferredCsrfToken) {

        // Keep masked token in request attribute for HTML forms.
        xor.handle(request, response, deferredCsrfToken);

        // Force deferred token loading/creation when cookie issuance is needed.
        deferredCsrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String headerValue =
                request.getHeader(csrfToken.getHeaderName());

        // SPA sends raw token in header; HTML forms use masked values.
        return (StringUtils.hasText(headerValue) ? plain : xor)
                .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Wire the handler with CookieCsrfTokenRepository:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Snippet inside HttpSecurity configuration:
http.csrf(csrf -> csrf
        .csrfTokenRepository(
                CookieCsrfTokenRepository.withHttpOnlyFalse())
        .csrfTokenRequestHandler(
                new SpaCsrfTokenRequestHandler()));
~~~

**Conditions:** This example follows the Spring Security 6.x API model; verify against your exact version and test thoroughly before production use. Force-loading the token **before authentication** does not mean the login response **always sets a new CSRF cookie after the strategy clears the old token**. The SPA still needs a follow-up request (e.g., GET /csrf or an eligible resource GET) for the new token to be issued/read after authentication state changes.

### 9.4. Comparing the Two SPA Strategies

| Criterion | JSON-returning GET /csrf | Readable XSRF-TOKEN cookie |
| --- | --- | --- |
| **Must CSRF cookie be JS-readable?** | Not required; can use session repository. | Yes, if frontend reads the cookie directly. |
| **Token retrieval flow** | Fetch policy-protected token endpoint. | Frontend reads cookie after token-creating/refreshing response. |
| **Cross-origin, same-site** | Can use credentialed CORS and JSON response. | Must watch cookie Domain/host since JS only reads document-scoped cookies. |
| **XOR masking interaction** | Header uses token per active response handler. | Usually needs distinguishing raw headers from masked form tokens. |
| **After login/logout** | Explicit GET /csrf to obtain new token. | Ensure a new cookie is issued after old token deletion. |
| **XSS risk** | JS on trusted origin can read token response. | JS on origin can read CSRF cookie. |
| **Session cookie** | Should stay HttpOnly, Secure. | Must still stay HttpOnly, Secure; CSRF cookie is a separate value. |

Neither option prevents an XSS script on a trusted origin from using the token. Combine **output encoding, CSP, script controls**, and server-side authorization.

## 10. WebFlux/Reactive: Refreshing CSRF Tokens with WebSession

Spring Security WebFlux shares the same browser-defense goals, using **ServerHttpSecurity**, **SecurityWebFilterChain**, **WebSession**, **ServerCsrfTokenRepository**, and Reactive APIs.

### 10.1. SecurityWebFilterChain Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveCsrfLifecycleSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/csrf", "/assets/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .logout(Customizer.withDefaults())
                .build();
    }
}
~~~

Key points:

- **POST /login** and **POST /logout** using WebSession/cookies must be protected by CSRF tokens.
- **GET /csrf** must allow anonymous browsers pre-login and authenticated calls to refresh post-login.
- WebFlux does not use Servlet's **HttpServletRequest, HttpSessionCsrfTokenRepository**, or SecurityFilterChain.
- This snippet illustrates default form login. SPAs need explicit login/logout response contracts instead of assuming fetch follows redirects as page navigation.
- With multiple security chains, inspect matchers/ordering so no secondary chain accidentally disables CSRF.

### 10.2. Retrieving Mono<CsrfToken> from ServerWebExchange

In WebFlux, Spring Security can store **Mono<CsrfToken>** in ServerWebExchange attributes. Example controller returning the resolved token:

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfTokenController {

    @GetMapping("/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> csrfToken =
                exchange.getAttribute(CsrfToken.class.getName());

        if (csrfToken == null) {
            return Mono.error(new IllegalStateException(
                    "CSRF token attribute is unavailable"));
        }

        return csrfToken.map(token ->
                ResponseEntity.ok()
                        .cacheControl(CacheControl.noStore())
                        .body(Map.of(
                                "headerName", token.getHeaderName(),
                                "parameterName", token.getParameterName(),
                                "token", token.getToken())));
    }
}
~~~

This applies to **Spring Security WebFlux when the CSRF token is placed in the ServerWebExchange attribute** by the corresponding handler. If the app uses custom request handlers, filter chains, or different form rendering, check the actual attribute/token publisher. Never call **block()** on Mono inside a reactive HTTP request path.

**Subscribing to/resolving the token publisher** is crucial: merely placing a Mono in a model without rendering/subscribing may leave the repository without a newly created/saved token.

### 10.3. WebSession and CSRF Tokens Have Related, Non-Identical Lifecycles

In a stateful WebFlux model:

~~~text
Anonymous WebSession / CSRF context
   → Token T0

Authentication succeeds
   → SecurityContext/WebSession updated
   → Old CSRF token cleared per configured mechanism

GET /csrf in authenticated phase
   → Token T1 materialized

Logout succeeds
   → SecurityContext / CSRF token cleared
   → Whether WebSession is fully invalidated
      depends on logout handlers/session policy

GET /csrf in new anonymous phase
   → Token T2
~~~

In WebFlux, verify whether **WebSession is actually invalidated** if business rules demand wiping all session data. Clearing SecurityContext and the CSRF token does not automatically prove custom WebSession attributes were wiped.

When you need to explicitly invalidate WebSession, Spring Security WebFlux provides **WebSessionServerLogoutHandler** to combine with **SecurityContextServerLogoutHandler**. If replacing default logout handlers, ensure CSRF repository/credential cleanup remains intact per design.

### 10.4. WebSession ID Cookie over HTTPS

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("__Host-APPSESSION");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax"));

        return resolver;
    }
}
~~~

The **__Host-** prefix requires Secure, Path=/, and no Domain. This configures the WebSession cookie **over HTTPS**, not Servlet's **server.servlet.session.*** properties. If Spring Session Reactive or the app already registers a WebSessionIdResolver, avoid conflicting beans.

### 10.5. Checking Rendered Forms with Token Publishers

If a WebFlux server-rendered page renders a POST form, ensure the reactive token is resolved so the **hidden _csrf input** holds a real value. A placeholder form is insufficient:

~~~html
<form method="post" action="/logout">
  <input name="_csrf" type="hidden"
         value="REAL_TOKEN_RENDERED_FROM_REACTIVE_REPOSITORY">
  <button type="submit">Sign out</button>
</form>
~~~

If the frontend is purely an SPA, use JSON-returning GET /csrf as in section 10.2 and keep the token in memory state following the same principles as Servlet.

### 10.6. Reactive Clients and Asynchronous Pipelines

Do not call GET /csrf and immediately fire a POST using the old token before the GET completes. On the frontend, use **await**:

~~~javascript
const newCsrf = await fetchCsrfForCurrentSession();
await performMutationWithCsrf(newCsrf);
~~~

**fetchCsrfForCurrentSession** and **performMutationWithCsrf** are application functions, not built-in APIs. On the backend, reactive filters and WebSession stores may persist asynchronously; tests must await response completion and reuse the right cookie jar before sending subsequent requests.

Never resolve race conditions by disabling CSRF or skipping session checks.

## 11. CORS and Cookies When SPA Frontend Is Cross-Origin

A "CSRF token is not fresh" bug in practice may actually be **the browser failing to send the new session cookie** or failing to read the GET /csrf response due to CORS.

Suppose:

~~~text
Frontend HTML: https://app.example.com
API/session:   https://api.example.com
Attacker site: https://outside.test
~~~

**app.example.com** and **api.example.com** are typically **same-site yet cross-origin**. Even though SameSite=Lax allows cookies in certain same-site contexts, the Fetch API defaults to **credentials: same-origin**, so the frontend needs **credentials: include** for cross-origin API cookies.

### 11.1. Servlet CORS Configuration

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSpaCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/csrf", cors);
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/logout", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

In the Servlet SecurityFilterChain, wire CORS accordingly:

~~~java
// Add to HttpSecurity when using the CORS source above:
http.cors(Customizer.withDefaults());
~~~

This is a **separate CORS snippet for session-based apps**; never declare two beans of the same type with conflicting policies. Registering **/csrf, /login, /logout** is especially important because tokens are fetched before login, after login, and after logout.

### 11.2. Reactive/WebFlux CORS

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveSpaCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/csrf", cors);
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/logout", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Wire into the WebFlux SecurityWebFilterChain:

~~~java
// Inside the corresponding ServerHttpSecurity configuration:
http.cors(cors -> cors.configurationSource(corsConfigurationSource()));
~~~

**Never use Servlet's UrlBasedCorsConfigurationSource with WebFlux**. In both stacks, only allow approved origins; never return **Access-Control-Allow-Origin: *** together with **Access-Control-Allow-Credentials: true** on credentialed responses.

### 11.3. Preflight Is Not a CSRF Token Refresh

A POST with a custom header:

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: __Host-APPSESSION=opaque
X-CSRF-TOKEN: csrf-value
Content-Type: application/json
~~~

normally causes the browser to send a preflight first:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

**OPTIONS preflights usually do not carry session cookies** and **do not refresh CSRF tokens**. They merely ask whether the browser may proceed with the cross-origin request under CORS. The actual POST still requires a valid fresh token plus authentication/authorization.

Do not set every endpoint to **permitAll** just because OPTIONS returned 401. CORS must execute before filters that reject preflight due to missing cookies.

### 11.4. Distinguishing Three Post-Login Failure Types

| Symptom | Suspected layer | Verification |
| --- | --- | --- |
| **GET /csrf returns 401** | Token endpoint requires auth or session expired. | Allow anonymous on /csrf per policy; check SecurityFilterChain. |
| **GET /csrf response unreadable** | Actual response CORS, credentials, redirect, or CSP connect-src. | DevTools Network/Console, headers on actual GET. |
| **GET /csrf succeeds, POST 403** | Stale token, mismatched session cookie, request handler, authorization. | Compare token/header with repository, logs, and principal. |
| **OPTIONS 403, no POST seen** | Preflight CORS/gateway/auth filter. | Check CORS path/method/header config and filter ordering. |
| **POST executed yet JS reports CORS** | Actual response lacks CORS or redirected cross-origin. | Inspect server state before retrying mutations. |
| **Token missing from cookie after login** | Deferred token not materialized or cookie cleared/blocked. | Call GET /csrf and inspect Set-Cookie and cookie blocked reasons. |

### 11.5. Frontend CSP Can Block Fetch /csrf

If the frontend HTML document carries CSP:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self'
~~~

then fetching **https://api.example.com** can be blocked by **connect-src** before leaving the browser. No HTTP /csrf response ever arrives for the frontend, and the bug is not in the CSRF repository.

Configure CSP on **the origin serving the frontend HTML**:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.com; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

This is only an example to tailor to legitimate resources. **CSP set on a JSON API response** does not automatically apply to a document on another host.

## 12. Multiple Tabs, Account Switching, and Stale CSRF Tokens

Each tab keeps its own JavaScript state, while sharing a cookie jar within the same browser profile. This creates race conditions:

~~~text
Tab A: user is authenticated, holding token T1
Tab B: same browser executes POST /logout with T1
Server: session/auth/token T1 cleared
Tab A: still displays UI and holds T1 in memory
Tab A: POST /api/orders with T1
      → must be rejected if old session/token is invalid
~~~

If Tab B subsequently logs into another account, a fresh token may be issued. If Tab A still trusts the old identity/CSRF token, the UI may show **the previous account** while new requests run against **the current session**.

### 12.1. Frontend Measures

- Never persist CSRF tokens long-term in localStorage as "reusable forever."
- After login/logout/account switching, broadcast an **auth state changed** signal to sibling tabs.
- Upon receiving the signal, **clear token caches and stale user state**; each tab re-fetches the principal and CSRF token from the server as needed.
- On tab focus/visibilitychange or after long idle periods, revalidate the session if product rules require.
- Never send one account's token on behalf of another account; tokens are not account identifiers, yet they bind to a specific **session/auth-state lifecycle**.
- During state transitions, temporarily lock new mutations to prevent requests with stale tokens.
- The backend remains the final principal/authorization check; BroadcastChannel is not a security boundary.

Example:

~~~javascript
const authChannel = new BroadcastChannel("auth-state");

function notifyAuthChanged() {
  authChannel.postMessage({ type: "AUTH_CHANGED" });
}

authChannel.addEventListener("message", (event) => {
  if (event.data?.type !== "AUTH_CHANGED") return;

  csrf = null;                // Application state.
  currentUser = null;         // Application state.
  scheduleAuthRevalidation(); // Application-implemented function.
});
~~~

BroadcastChannel only communicates across eligible contexts, primarily same-origin; it does not span arbitrarily between **app.example.com** and **api.example.com**. Frozen or offline tabs may miss messages. **Do not broadcast raw CSRF tokens to all tabs if only invalidation notification is needed.**

### 12.2. Account Switching Must Identify Real Authentication Changes

An application might switch tenants/workspaces **without changing Authentication**, or sign into another user and **replace the actual principal**. These two cases have different lifecycles:

- **Switching workspaces**: the CSRF token does not necessarily have to rotate, though the server must still check the principal's permissions for the new workspace.
- **Switching principals/authentication context**: can trigger CSRF cleanup/session rotation; the frontend should fetch a fresh token.
- **OAuth2/OIDC login via redirect**: requires state binding and refreshing tokens for the new session after a successful callback.
- **Remember-me auto-login**: may establish Authentication without going through form POST /login; inspect real lifecycle and subsequent CSRF validity.
- **Access token refresh in stateless APIs**: does not equate to changing HttpSession or CsrfTokenRepository. Do not forcibly rotate CSRF tokens if the architecture doesn't use them.
- **Admin impersonation/switch user**: a high-risk operation requiring authorization, auditing, and proper CSRF/session binding.

Do not forcibly rotate tokens on every UI attribute change, yet never let a **real authentication transition** bypass token cleanup.

### 12.3. Never Blindly Auto-Retry Mutations on 403

Suppose POST /payments returns 403. The frontend **must not assume** it is merely a stale CSRF token, fetch a fresh token, and replay the transaction indefinitely.

Instead:

1. Classify the server error: CSRF, authorization, session expired, or validation.
2. Verify the current principal/session.
3. Only refresh the token when warranted.
4. For sensitive mutations, consider requiring **user re-confirmation** if auth state changed.
5. Use **idempotency keys**/state checks for operations vulnerable to duplicate execution.
6. Never retry when uncertain whether the server already processed the previous request, especially on network/CORS errors rather than confirmed CSRF 403s.

### 12.4. Remaining Session Cookies Do Not Guarantee Valid Tokens

A session cookie can remain visible in DevTools after login/logout while the server session has already rotated or been invalidated; conversely, a CSRF cookie may be cleared right when a new authentication cookie is issued.

Diagnostics must inspect **Cookie/Set-Cookie, the session repository, the GET /csrf response, and the current principal**, not just a single cookie name.

## 13. Testing the CSRF Token Lifecycle Across Authentication Transitions

Tests must prove **server behavior**, not merely a 200/403 status. Prefer flows that reuse cookies/sessions across requests, because token repositories depend on the active session.

### 13.1. Minimum Test Matrix

| Step | Pre-request state | Request | Behavior to verify |
| --- | --- | --- | --- |
| 1 | Anonymous | GET /csrf | Receives token T0 issued by server for current context. |
| 2 | Anonymous | POST /login missing token | Rejected by CSRF; no authenticated principal created. |
| 3 | Anonymous | POST /login with token T0, wrong password | Does not authenticate user; error matches contract. |
| 4 | Anonymous | POST /login with T0, right password | Authenticated session created; old token cleaned up per config. |
| 5 | Authenticated | POST /api/profile with old T0 | Rejected by CSRF if T0 was revoked per policy. |
| 6 | Authenticated | GET /csrf | Receives token T1 matching current session/auth phase. |
| 7 | Authenticated | POST /api/profile with T1 and authorized user | Passes CSRF; controller handles valid request. |
| 8 | Authenticated | POST /api/profile with T1, unauthorized user | Rejected by authorization despite valid CSRF. |
| 9 | Authenticated | POST /logout with T1 | Valid logout; session/security context/token cleaned up. |
| 10 | Post-logout anonymous | POST /login reusing T1 | Rejected if old-phase token T1 was cleared. |
| 11 | Post-logout anonymous | GET /csrf | Receives T2 for new phase. |
| 12 | Anonymous | POST /login with T2, valid credentials | Logs back in cleanly. |

Note: never assert every token string must differ byte-for-byte when **XOR masking** is enabled. In steps 5 and 10, tests must verify **the server rejects the old token in the post-transition session/context**, not merely compare Strings.

### 13.2. MockMvc: Checking Valid/Invalid CSRF in Servlet

With **spring-security-test**, you can test an unsafe POST:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfBasicMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingCsrfIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("learner"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Test\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("learner"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Test\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfCanReachController() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("learner"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Test\"}"))
            .andExpect(status().isNoContent());
    }
}
~~~

**Assumptions:** Endpoint POST /api/profile exists, the test user is authorized, and the controller returns **204** for valid input. In other apps, update the expected status per contract. This test only proves **CSRF protection** is active and lets valid requests through; it **does not verify T0 is cleared after login**.

That is because **with(csrf())** is a spring-security-test utility simulating a request with a valid token. It does not simulate a real browser journey across session cookies, login, and rotation.

### 13.3. MockMvc: Actually Testing the Transition from T0 to T1

With an **HttpSession**-backed repository, a test can carry the same **MockHttpSession** across requests. Illustrative snippet:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpSession;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfRotationFlowMvcTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private String tokenFrom(MvcResult result) throws Exception {
        return json.readTree(
                result.getResponse().getContentAsString())
                .path("token").asText();
    }

    @Test
    void tokenBeforeLoginMustNotAuthorizePostAfterLogin()
            throws Exception {

        // GET generates token for the anonymous session.
        MvcResult before = mvc.perform(get("/csrf"))
                .andExpect(status().isOk())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) before.getRequest().getSession(false);
        String t0 = tokenFrom(before);

        // Requires test user "learner" in UserDetailsService.
        MvcResult login = mvc.perform(post("/login")
                .session(session)
                .header("X-CSRF-TOKEN", t0)
                .param("username", "learner")
                .param("password", "test-secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        // Current session after login (ID may have rotated).
        MockHttpSession loggedInSession =
                (MockHttpSession) login.getRequest().getSession(false);

        mvc.perform(post("/api/profile")
                .session(loggedInSession)
                .header("X-CSRF-TOKEN", t0)
                .contentType("application/json")
                .content("{\"displayName\":\"After login\"}"))
            .andExpect(status().isForbidden());

        MvcResult after = mvc.perform(get("/csrf")
                .session(loggedInSession))
            .andExpect(status().isOk())
            .andReturn();
        String t1 = tokenFrom(after);

        mvc.perform(post("/api/profile")
                .session(loggedInSession)
                .header("X-CSRF-TOKEN", t1)
                .contentType("application/json")
                .content("{\"displayName\":\"After login\"}"))
            .andExpect(status().isNoContent());
    }
}
~~~

**Important prerequisites for this example**:

- Requires a test **UserDetailsService/AuthenticationProvider** with learner/test-secret and a **redirecting** formLogin success handler. If using a 204 SPA handler, update assertions.
- Requires **GET /csrf** as in section 7.2 and **POST /api/profile** returning 204 when valid.
- Based on **HttpSessionCsrfTokenRepository** and MockMvc; when using CookieCsrfTokenRepository, maintain a **cookie jar** and process Set-Cookie rather than relying solely on MockHttpSession.
- Under other session fixation strategies (invalidate/migrateSession), how the post-login session is retrieved may need adjustment.
- Never print real session IDs/tokens in logs; keep tokens strictly inside test variables.
- With proxies or external session stores, run additional HTTP/real-browser tests to verify cookies and persisted state.

If you do not expose a /csrf endpoint, integration tests can parse the hidden token from an HTML form or use an appropriate repository test helper. The essence remains **carrying one browser/session across requests**, never fabricating a client-side token.

### 13.4. Testing Logout Then Obtaining T2

After login and obtaining T1, test the next transitions:

~~~java
// Pseudocode for an integration test maintaining session/cookies properly.
POST("/logout", session, csrf = T1)
  -> expect successful logout;
GET("/api/me", oldSession)
  -> expect not authenticated;
GET("/csrf", currentBrowserCookieJar)
  -> obtain T2;
POST("/login", currentBrowserCookieJar, csrf = T2, validCredentials)
  -> expect authenticated;
~~~

This **is not compilable Java syntax**, rather a flow specification to implement in your test harness. In multi-instance systems, also test across a proxy and shared session repository to verify post-logout tokens work consistently on any instance.

### 13.5. WebTestClient: Testing the CSRF Filter in WebFlux

With spring-security-test WebFlux, you can use **mockUser** and **csrf()**:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

// Inside a test; webTestClient is bound to the app.
webTestClient
    .mutateWith(mockUser("learner"))
    .post().uri("/api/profile")
    .exchange()
    .expectStatus().isForbidden();

webTestClient
    .mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/api/profile")
    .exchange()
    .expectStatus().isNoContent();
~~~

This example assumes matching endpoints and test-user permissions; expected statuses vary per app. It **does not** prove pre/post-login tokens actually rotate inside WebSession. To verify the Reactive lifecycle, test **GET /csrf → POST /login → GET /csrf → business POST → POST /logout → GET /csrf** while preserving cookies/sessions across HTTP requests and checking WebSession repository state.

### 13.6. End-to-End Browser Testing: Do Not Rely Only on Mock Requests

A real browser test script can follow these steps:

1. Open the login page in a clean test profile.
2. Observe GET /csrf or the hidden _csrf token on the form.
3. Log in with a test account; inspect **Set-Cookie** and session ID rotation if applicable.
4. Immediately post-login, attempt a POST with the **pre-login token** in an authorized test harness: it must be rejected when policy clears old tokens.
5. Call GET /csrf from the current browser session and submit a valid POST with the fresh token.
6. Log out via POST with a valid token.
7. Call a protected API using the old session: it must be rejected.
8. Reload the login page / call GET /csrf and attempt re-login with the fresh token.
9. Open two tabs, log out in Tab B while Tab A holds the old CSRF token; verify new requests in Tab A cannot retain old privileges.
10. Test across CORS proxies/load balancers when frontend and API live on different origins.

Use test users and endpoints without real side effects. For actions that could create orders or payments, use dummy data and **idempotency checks**.

## 14. Diagnosing 403s After Login/Logout

### 14.1. Symptom and Investigation Matrix

| Symptom | Common causes to check | Resolution |
| --- | --- | --- |
| Login succeeds, next POST returns 403. | Pre-login CSRF token was cleared; frontend kept T0. | Call GET /csrf in authenticated session; use fresh token. |
| Logout succeeds, re-login returns 403. | Old-session token T1 remains in form/SPA cache. | Clear cache and fetch T2 from GET /csrf or fresh login page. |
| Browser receives Set-Cookie clearing XSRF-TOKEN on login. | CsrfAuthenticationStrategy cleared token cookie. | Issue/fetch fresh token post-auth; account for deferred tokens. |
| XSRF cookie not re-written after login. | Deferred token not yet materialized. | Call GET /csrf or configure handler to force-load where appropriate. |
| GET /csrf returns 200, yet token string differs every call. | Per-response XOR masking. | Test whether token is accepted; do not assume raw token rotated. |
| GET /csrf returns 200, yet POST with raw cookie token gets 403. | Default XOR handler expects masked value. | Configure SPA CsrfTokenRequestHandler matching repository. |
| GET /csrf returns 401 before login. | Token-issuing endpoint requires authentication. | Permit anonymous access to /csrf; keep CSRF on POST /login. |
| POST /login returns 403. | Missing token T0 or mismatched anonymous session. | Check browser cookies, hidden field/header, repository. |
| POST /logout returns 403 while logged in. | T1 missing/wrong, rotated, or cookie not sent. | Fresh token + active session; inspect CsrfFilter logs. |
| OPTIONS preflight returns 401/403. | CORS handled after authentication/gateway. | Fix CORS policy and filter ordering; OPTIONS is not POST. |
| Browser fetch /csrf reports CORS error. | Actual response lacks credentialed CORS headers. | Add CORS allowlist for /csrf; never use wildcard. |
| Browser does not send API cookie after login. | credentials: include, Secure/SameSite/Domain/Path, third-party policy. | Network Cookie blocked reasons. |
| POST has valid CSRF yet still gets 403. | Resource-level authorization or another security matcher. | Inspect authorization logs, principal, tenant, HTTP method. |
| Browser keeps sending old token in Tab A. | Tab B logged out/in, Tab A state out of sync. | Auth state notifications, revalidate principal/token. |
| MockMvc with(csrf()) passes while real SPA fails. | Mock csrf() skips real repository/rotation/cookie mechanics. | Multi-request integration tests with a cookie jar. |
| Session ID rotated yet old token still works. | Custom auth skipped CSRF strategy or uses separate repository. | Audit auth/session lifecycle; test old-token rejection. |
| After SSO callback, POST returns 403. | OIDC login changed session/token while SPA kept old value. | Revalidate principal and fetch fresh token after callback. |
| Fresh token works only on one instance. | Session/CSRF repository not shared or proxy routing wrong. | Spring Session, Redis, load balancer/session ID. |
| GET /csrf blocked by CSP. | Frontend HTML connect-src omits API origin. | Update CSP on HTML document per allowlist. |
| POST executed yet frontend reports network/CORS error. | Actual response or redirect blocked from reading. | Verify server state; never replay mutations blindly. |
| Custom logout returns 204 yet old token/session still valid. | Bypassed Spring logout handlers or repository cleanup. | Use logout DSL; test invalidation. |
| Stateless Bearer API does not use CSRF tokens. | No browser auto-attached credentials in that model. | Assess threat model before toggling CSRF; check refresh cookies. |

### 14.2. Actionable Investigation Order

1. **Identify method, URL, and security chain**: is the request hitting POST /login, POST /logout, or a business POST? Is another filter chain handling it?
2. **Check auth state before and after the request**: did the current principal and session change?
3. **Inspect login/logout responses**: was the session cookie created/rotated/cleared or rejected by the browser?
4. **Trace the CSRF token source**: hidden field, JSON from /csrf, XSRF-TOKEN cookie, or client cache?
5. **Identify active repository/handler**: HttpSession, cookie, custom, XOR/default/plain handler?
6. **Check deferred tokens**: did the endpoint/rendering actually access the new token value?
7. **Inspect the failing unsafe request**: header/parameter name, token value, matching session Cookie, content type?
8. **Distinguish CSRF 403 from authorization 403** via sanitized security logs.
9. **Separate network/CORS/CSP from server logic**: was OPTIONS blocked or did the actual POST reach the server?
10. **Check multiple instances/tabs** and refresh/remember-me/SSO if auth state could change unexpectedly.
11. **Run negative tests** ensuring old tokens are rejected where required and new tokens succeed, rather than checking if strings differ.
12. **Adjust policies only after isolating the failing layer**; never disable CSRF site-wide to hide a 403 symptom.

### 14.3. DevTools: Fields to Inspect

In **Application → Cookies**, inspect:

- **Session cookie**: name, Domain/Path, Secure, HttpOnly, SameSite, Expires/Max-Age.
- **CSRF cookie** (if used): is it cleared or re-created across login/logout/GET token?
- Was any cookie **blocked** due to Secure, SameSite, or third-party cookie policies?
- Which cookies did the browser actually send on the **real request**, not just what sits in Storage?

In **Network**, inspect:

- What body/headers does GET /csrf return? Is **Cache-Control: no-store** present?
- Does POST /login carry the CSRF header/parameter alongside the session cookie?
- Does POST /api/profile use the pre-auth or post-auth token?
- Is there an OPTIONS preflight, and was it blocked by the authentication layer?
- Does the actual POST response carry matching **Access-Control-Allow-Origin/Allow-Credentials**?
- Did the server return 401/403/302/204? Did a cross-origin redirect strip CORS or session cookies?

DevTools displays HttpOnly cookie metadata to an authorized debugger, **which does not mean normal JavaScript can read HttpOnly cookies**.

### 14.4. Using curl to Check CORS Without Inferring Browser Behavior

Simulating a preflight in a test environment:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Simulating a disallowed origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://outside.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Disallowed origins must not receive credentialed CORS access per policy. However, **curl does not enforce SOP/CORS/SameSite/CSP** like a browser, and HTTP clients can spoof Origin or Sec-Fetch-Site. To verify whether the browser sends cookies and can read responses, test in a real browser.

### 14.5. Proxies, Firewalls, HSTS, and Caches

In production:

~~~text
Browser HTTPS
    → Reverse proxy / WAF
    → Spring Security
    → Session / CSRF repository
~~~

Issues commonly misattributed to CSRF token rotation:

- Proxy blocks OPTIONS /csrf or POST /login differently from the app security chain.
- Proxy alters Host/X-Forwarded-Proto, causing HTTPS-to-HTTP redirects or broken Secure cookies.
- Multi-instance Redis session store has mismatched TTLs or key namespaces.
- Session and CSRF cookies have different Path/Domain scopes, causing POST to omit one cookie.
- Frontend HTML CSP **connect-src** blocks GET /csrf.
- HTTP firewall rejects unusually encoded URLs/methods before CsrfFilter.
- Cache/CDN serves another session's token because the token response was cached improperly.
- **Clear-Site-Data** on logout wipes more storage than expected, removing needed SPA state.

Configure a **trusted proxy chain**, host allowlists, TLS/HSTS, and proper cache policies. **HSTS does not issue fresh CSRF tokens**, and HTTP firewalls do not replace token verification.

## 15. Case Studies

### Scenario A — Login Succeeds, Then POST Returns 403

An SPA fetches token T0 pre-login, uses T0 for a successful POST /login, then calls POST /api/profile with T0 and gets 403. Is CsrfFilter definitely misconfigured?

**Answer:** No. The old token may have been **cleared by CsrfAuthenticationStrategy** on successful authentication. The frontend must fetch a fresh token matching the authenticated session (e.g., GET /csrf) and send the valid request. Also check security logs to distinguish CSRF 403 from authorization 403.

### Scenario B — Login Page Needs a Token Without a Principal

An application only allows logged-in users to call GET /csrf. The login page has no token, so POST /login cannot pass CsrfFilter. Should CSRF be disabled on POST /login?

**Answer:** No. **Login is itself a state transition** and faces login CSRF risks. Permit anonymous access to GET /csrf or valid form rendering while keeping CSRF validation on POST /login.

### Scenario C — Server Returns 204 Without Sending a New XSRF Cookie

After login succeeds, the server returns 204; the old CSRF cookie is cleared, yet the browser has not received a new cookie. Is the server definitely failing to generate tokens?

**Answer:** No. A **deferred CSRF token** may not be materialized during the login success response. A follow-up request accessing the token (such as GET /csrf) or an SPA request handler configured to force-load tokens is needed to recreate the cookie.

### Scenario D — Two GET /csrf Calls Return Different Strings

A tester calls GET /csrf twice in the same session, receives two different token strings, and concludes Spring rotated the raw token on every GET. Is that conclusion certain?

**Answer:** No. **XOR masking** changes the masked token on every response even while the raw token in the repository stays unchanged. Test repository behavior or request acceptance rather than comparing strings.

### Scenario E — XSRF-TOKEN Cookie Holds Raw Value

An SPA uses CookieCsrfTokenRepository, reads raw XSRF-TOKEN from document.cookie, and sends it in X-XSRF-TOKEN. Spring Security's default XOR handler returns 403 on POST. How to fix it?

**Answer:** Use an **SPA-compatible CsrfTokenRequestHandler** distinguishing raw headers from masked form tokens, and ensure deferred tokens load when needed. Never disable CSRF or misdiagnose it as a password/scope bug.

### Scenario F — GET /csrf Works, Yet Session Cookie Is Absent on POST

GET /csrf succeeds from app.example.com to api.example.com, but POST /api/profile omits the session cookie because fetch missed credentials: include. Is having the right token enough?

**Answer:** No. A CSRF token does not replace authentication/sessions. Cross-origin fetch needs the proper credentials mode, and cookies must match Secure, Domain/Path, SameSite, and browser policies.

### Scenario G — OPTIONS Returns 401

An SPA POSTs JSON with X-CSRF-TOKEN to a cross-origin API; the OPTIONS preflight lacks cookies and gets 401. A developer wants to turn off CSRF. Correct?

**Answer:** No. OPTIONS is a **CORS preflight**, which normally omits session cookies. Configure CORS to execute before filters that reject unauthenticated requests; the actual POST must still pass CSRF and authorization.

### Scenario H — CORS Returns 200, Yet Frontend Cannot Read Token

Server GET /csrf returns 200 with a valid token, yet the actual response lacks Allow-Origin/Allow-Credentials. The frontend sees a CORS error and assumes no token was generated. Correct conclusion?

**Answer:** Not necessarily. The server may have generated the token, while the browser blocked JavaScript from reading the response. Check actual response CORS headers, cookies, and proxies before touching the CSRF repository.

### Scenario I — Old Token Still Accepted After Custom Login

A team manually calls SecurityContextHolder.setAuthentication and returns 200; pre-login token T0 still works on post-login POSTs. What risk does this indicate?

**Answer:** Custom auth likely **bypassed authentication session strategies/CSRF cleanup**. Wire proper SecurityContext persistence, session fixation protection, token lifecycle hooks, and tests verifying old-token rejection per policy.

### Scenario J — Rotating Only the Session ID

The server rotates the session ID after login without actively clearing the CSRF token in a custom repository. Can the token be assumed rotated just because the session ID changed?

**Answer:** No. Session ID rotation and CSRF token rotation/cleanup are **two distinct mechanisms**. Test the actual repository and token acceptance.

### Scenario K — Re-Logging In After Logout Using T1

A user logs out via POST with valid T1; the SPA retains T1 and sends POST /login with valid credentials. The server returns 403. What should be done?

**Answer:** The pre-logout token was likely cleared by CsrfLogoutHandler. The frontend must **clear its CSRF cache, call GET /csrf post-logout** to obtain anonymous token T2, and then sign in again.

### Scenario L — POST /logout Returns 204, Yet Old Session Still Accesses API

A custom controller returns 204 and clears localStorage without invoking Spring logout handlers. The old token/session still works. Is the logout endpoint right?

**Answer:** No. Status 204 does not prove session/token cleanup. Use the logout DSL or explicitly run full **SecurityContext, session invalidation, CSRF cleanup, and credential store revocation** per policy.

### Scenario M — Tab A Uses Old Token After Tab B Logs Out

Two tabs share a browser profile; Tab B logs out while Tab A still holds T1 and the old user's UI. When Tab A sends a POST, what must the server do?

**Answer:** Refuse old privileges once the session is invalidated. The SPA should synchronize auth state and refresh tokens/principals, while the backend remains the final authorization boundary.

### Scenario N — Does BroadcastChannel Prove Token Validity?

Tab B sends a BroadcastChannel event containing token T2 to Tab A, and Tab A uses it immediately without revalidating the session. Optimal design?

**Answer:** Not by default. BroadcastChannel is only a **same-origin synchronization channel**, offering no guarantee about live session state or absence of XSS in a tab. Prefer broadcasting only that auth state changed, letting each tab re-fetch its principal/CSRF token from the server.

### Scenario O — Switching Tenants Without Changing Authentication

A user selects another workspace while keeping the same principal and session; the SPA forcibly rotates the CSRF token on every workspace switch. Is that mandatory?

**Answer:** No. CSRF rotation depends on authentication/session lifecycles and repository policies. **Switching tenants is an authorization/business-context change** that the server must validate, yet it does not require rotating CSRF tokens if Authentication remains unchanged.

### Scenario P — Pre-Redirect Token Rejected After OIDC Callback

An SPA starts OIDC login, redirects through the IdP, and returns; the CSRF token from the pre-redirect tab is no longer valid. How should this be handled?

**Answer:** After a successful callback, revalidate the principal and **fetch a fresh CSRF token for the current session**. OAuth2/OIDC state/PKCE/nonce protect the login flow; they do not replace CSRF tokens for post-login business POSTs.

### Scenario Q — Using State and CSRF Token Interchangeably?

An app reuses the authorization callback's OAuth2 state as the X-CSRF-TOKEN header on POST /api/profile. Is that right?

**Answer:** No. **state** binds an authorization response to the initial login request. A **CSRF token** protects unsafe requests via CsrfTokenRepository. They serve different purposes and lifecycles.

### Scenario R — Raw Token Cookie Deleted After Login

Frontend reads XSRF-TOKEN and sees the cookie deleted after login. A developer writes the old cookie back via document.cookie to avoid calling GET /csrf. Safe?

**Answer:** No. Manually restoring old tokens defeats cleanup and desynchronizes client/server state. Let the repository/handler issue a fresh token per the designed flow.

### Scenario S — Cache/CDN Stores /csrf Response

A CDN publicly caches GET /csrf responses and serves the same token response to multiple browsers. Appropriate?

**Answer:** No. CSRF responses tie to individual repositories/sessions/contexts and must never be publicly cached. Enforce **Cache-Control: no-store**, and verify proxy/CDN and cookie caching rules.

### Scenario T — Does HttpOnly=false on CSRF Cookie Mean Session Cookie Must Match?

An app enables CookieCsrfTokenRepository.withHttpOnlyFalse() so the SPA can read the token. A teammate suggests setting HttpOnly=false on the session ID cookie for consistency. Accept?

**Answer:** No. **CSRF cookies** and **session cookies** have different roles. The session ID is an authentication credential that should stay HttpOnly/Secure, whereas making the CSRF cookie JS-readable is a deliberate trade-off.

### Scenario U — XSS Reads Fresh Tokens

An app has GET /csrf and HttpOnly session cookies. An XSS script running in the trusted frontend document still calls GET /csrf and sends POSTs. Does this contradict CSRF protection?

**Answer:** No. CSRF primarily defends against requests from **external sources unable to read valid tokens**. An XSS script inside the origin inherits the page's access; you need **output encoding, CSP, script controls, authorization**, and layered defenses.

### Scenario V — MockMvc with(csrf()) Misses Rotation Regressions

All tests using with(csrf()) pass, yet real users hit 403 after login. What test is missing?

**Answer:** A **multi-request integration test preserving cookies/sessions**: GET token T0, POST login with T0, verify old T0 is rejected post-login, GET token T1, verify new T1 passes CSRF; repeat across logout. The with(csrf()) helper does not simulate this lifecycle.

### Scenario W — Does a JWT-Only API Need This Token?

A stateless API only accepts Bearer tokens explicitly attached in the Authorization header, with no session cookies or browser-auto-attached credentials. Must it call GET /csrf on every access token refresh?

**Answer:** Not necessarily. Evaluate CSRF based on **browser-auto-attached credentials** and your threat model. If the system uses refresh cookies or any session-backed endpoint, that endpoint still needs dedicated CSRF analysis. Never disable CSRF globally without classifying endpoints first.

### Scenario X — Fresh Token Valid, Yet POST Still Gets 403

Frontend fetches a fresh GET /csrf post-login and sends a POST with that token, yet the server rejects it because the user does not belong to the resource's tenant. Did token refresh fail?

**Answer:** No. The token may have passed CSRF while **authorization** still checks user/tenant permissions. Inspect server logs and response contracts to separate CSRF 403s from permission 403s.

### Scenario Y — Spring Session Across Multiple Instances

GET /csrf hits instance A and POST /login hits instance B; the token is missing because local session stores are unshared. Should CSRF middleware be removed?

**Answer:** No. Use a **shared session repository** or consistent routing by design (e.g., Spring Session/Redis), and verify TTLs, session IDs, and cookies. Infrastructure-induced token drift is no reason to drop CSRF.

### Scenario Z — Client Retries Order POST After 403

An SPA receives 403, immediately calls GET /csrf, and infinitely retries the order-creation POST. Is this safe?

**Answer:** No. 403 may come from authorization; network/CORS failures can happen after the server already processed the request. Classify errors, verify the principal, refresh tokens selectively, and use **idempotency** for operations risking duplication.

## 16. Implementation and Review Checklist

### 16.1. Define the Actual Lifecycle

- [ ] Have a diagram of **anonymous → login → authenticated → logout → anonymous** and equivalent flows like SSO, remember-me, and account switching.
- [ ] Know **which transitions are real Spring Security authentication changes** versus simple UI/workspace updates.
- [ ] Know which **authentication/logout strategies** clear old CSRF tokens in your exact framework version and configuration.
- [ ] Know whether **session ID rotation** occurs, keeping it distinct from CSRF token cleanup.
- [ ] For custom authentication filters/controllers, verify session strategies, context persistence, and CSRF lifecycles run.
- [ ] Know when **deferred tokens** load/generate and which response actually delivers the new token to the client.

### 16.2. Choose Repository and Request Handler

- [ ] Choose **HttpSessionCsrfTokenRepository** or **CookieCsrfTokenRepository** based on requirements, not habit.
- [ ] If the SPA uses GET /csrf, permit anonymous access and return tokens from the active repository.
- [ ] GET /csrf returns **Cache-Control: no-store**, never leaking tokens in logs, URLs, or shared caches.
- [ ] If reading raw cookies via JavaScript, configure **CookieCsrfTokenRepository.withHttpOnlyFalse()** strictly for the CSRF cookie, never the session ID.
- [ ] With Spring Security 6 / XOR masking, configure request handlers for raw headers vs masked form parameters.
- [ ] Never compare token strings across two GETs as proof the raw token rotated.
- [ ] CSRF/session cookies use proper Host/Domain/Path/Secure/SameSite scoping; never widen Domain just so another subdomain's JS can read it.

### 16.3. Servlet/Spring MVC

- [ ] POST /login and POST /logout retain CSRF protection under the session-based model.
- [ ] Custom login pages render a real hidden CSRF input, not a placeholder.
- [ ] After form login succeeds, the next unsafe request uses **the authenticated session's token**.
- [ ] After logout succeeds, the frontend never reuses the expired session's token.
- [ ] Use the **logout DSL/LogoutFilter** to preserve required handlers instead of merely returning an HTTP status.
- [ ] Old sessions are invalidated, old tokens cleared, and remember-me/refresh tokens handled per policy.
- [ ] With multiple filter chains, the right chain handles /csrf, /login, /logout, and business APIs.
- [ ] Backend enforces resource authorization regardless of a valid CSRF token.

### 16.4. WebFlux/Reactive

- [ ] Use **ServerHttpSecurity/SecurityWebFilterChain**; never mix Servlet classes.
- [ ] **Mono<CsrfToken>** is resolved before rendering forms or returning /csrf responses.
- [ ] WebSession/token repositories align with auth/logout lifecycles and backing stores.
- [ ] When full WebSession invalidation is required, configure matching logout handlers; never assume SecurityContext cleanup alone suffices.
- [ ] Multi-step HTTP tests use a real cookie jar in addition to mockUser()/csrf().
- [ ] WebSession cookies and CORS are properly configured for HTTPS/Reactive frontends.

### 16.5. SPA, CORS, and Multiple Tabs

- [ ] Tokens live in memory state and are **invalidated** on principal-changing login/logout/account switching.
- [ ] Frontend fetches **GET /csrf after auth changes** or uses an equivalent tested mechanism.
- [ ] Every POST/PUT/PATCH/DELETE carries a valid token and matching cookie/session; never generate tokens on the browser.
- [ ] CORS allowlist covers **/csrf, /login, /logout, and APIs** when cross-origin.
- [ ] OPTIONS preflight executes before authentication while actual POSTs still pass through CsrfFilter.
- [ ] Actual responses for /csrf and POSTs carry exact CORS headers; never use wildcard Allow-Origin with credentials.
- [ ] Frontend HTML CSP **connect-src** permits required API URLs without unconditional wildcards.
- [ ] Sibling tabs receive **auth state changed** notifications, revalidate principal and token, and never trust stale cached tokens.
- [ ] Auth transitions pause new mutations when needed; never infinitely replay transactions on 403.
- [ ] Session cookies remain **HttpOnly, Secure, SameSite** and properly scoped even if CSRF cookies are JS-readable.

### 16.6. Negative Tests Required Before Release

- [ ] POST /login missing/wrong token is rejected before creating an authenticated session.
- [ ] POST /login with valid token T0 and valid credentials creates the right principal.
- [ ] Token T0 **is no longer accepted** in the authenticated phase when cleanup policy requires it.
- [ ] Post-login GET /csrf generates/returns valid token T1 for the current session.
- [ ] Business POST with T1 and proper permissions succeeds; unauthorized access is still rejected.
- [ ] POST /logout with T1 cleans up session/token per policy.
- [ ] Pre-logout token T1 cannot be reused to log back in once revoked.
- [ ] Post-logout GET /csrf generates/returns T2 for the anonymous phase.
- [ ] MockMvc/WebTestClient suites include **session/cookie continuity** tests beyond with(csrf())/mockUser().
- [ ] Real browser tests verify **Cookie/Set-Cookie, CORS responses, deferred tokens, CSP, and multi-tab sync**.
- [ ] Multiple instances/load balancers keep the token repository synchronized.
- [ ] Logs/audits clearly separate **CSRF failures, authorization failures, and network errors** without leaking secrets.

## 17. Key Takeaways

1. **CSRF tokens follow the security context/repository lifecycle** in cookie/session-based applications; never retain old tokens indefinitely across login/logout.
2. In Spring Security Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** clean up tokens at auth transitions; verify actual hooks on custom auth/logout paths.
3. **Session fixation rotation** and **CSRF token cleanup** are separate concerns. Never infer token rotation just because the session ID changed.
4. **Deferred CSRF tokens** mean old tokens are cleared on login/logout while **new tokens may not appear** until the frontend or template explicitly accesses them.
5. **XOR masking for BREACH mitigation** can make browser-returned token strings vary per response while the raw repository token stays unchanged. Verify validity across transitions instead of comparing strings.
6. With **server-rendered forms**, template integration should emit hidden CSRF inputs from the new session. With **SPAs**, use **GET /csrf** and in-memory state, refreshing after auth changes.
7. With **CookieCsrfTokenRepository**, the CSRF cookie may hold a raw token; JS reading cookies needs a handler compatible with XOR masking. **Never set HttpOnly=false on the session cookie** just because the CSRF cookie must be readable.
8. With **WebFlux**, use **ServerHttpSecurity**, **ServerCsrfTokenRepository**, and **WebSession/Mono<CsrfToken>** reactively; never mix Servlet classes into Reactive flows.
9. **CORS preflight, SameSite, SOP, CSP, and HSTS** do not replace CSRF tokens or server-side auth/authz. Across origins, verify **cookies, actual CORS responses, and CSP connect-src**.
10. **Multiple tabs, account switches, OAuth2/OIDC callbacks, and remember-me** can change authentication outside frontend expectations; tabs must revalidate principal and token.
11. **403 is not always CSRF**. Check filter chains/logs to separate stale tokens, expired sessions, authorization, CORS, CSP, and proxies.
12. **Core test:** pre-login T0 logs in; post-login fetch T1; T0 no longer works in the new phase; post-logout fetch T2; old-phase tokens are rejected once revoked.

## References

When implementing, cross-check the Spring Security Reference matching your project's **exact version**, especially sections on SPAs, deferred CSRF tokens, and BREACH protection:

- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet Authentication/Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security Reference — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html)
- [Spring Security Reference — MockMvc CSRF testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)

**Closing rule:** Whenever the browser's authentication state changes, know **which token was just revoked, when the new token is materialized, whether the browser received it, and what identity/permissions the server still enforces on the next request**.



