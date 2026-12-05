# Logout CSRF and Choosing State-Changing Methods

## Lesson Objectives

**Logging out (logout)** is an action that changes authentication state: a session currently allowed to access resources becomes invalid, or related login credentials are revoked. Consequently, a GET link capable of logging a user out immediately can create **Logout Cross-Site Request Forgery (Logout CSRF)**: another website, a link preview agent, or an unintended navigation flow triggers the browser to perform a logout without the user's intent.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The overarching goal is applying HTTP and browser defense layers with Spring Security — **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection** — with examples on **Servlet/Spring MVC** and **Reactive/Spring WebFlux**.

After this lesson, you can:

1. Explain **Logout CSRF**, its impact, and how it differs from **Login CSRF**, business CSRF, session fixation, and session hijacking.
2. Choose the right HTTP method: **GET to view a confirmation/status page, POST to perform logout**; never confuse safe methods with idempotent methods.
3. Analyze why **SameSite, SOP, CORS, Content-Type, and preflight** do not replace CSRF tokens for cookie/session-based logout.
4. Describe the default behavior of **Spring Security Servlet** for GET /logout and POST /logout when CSRF is enabled, along with the risks of disabling CSRF or misconfiguring matchers.
5. Use **SecurityFilterChain/HttpSecurity**, HTML/Thymeleaf forms, and SPA logout configurations with proper CSRF protection.
6. Implement **Reactive/WebFlux** logout via ServerHttpSecurity, distinguishing clearing SecurityContext from **invalidating WebSession**.
7. Clarify logout scope: **browser cookies, server sessions, remember-me, access/refresh tokens, IdP SSO, multiple tabs, and multiple devices**.
8. Run negative tests with **MockMvc, WebTestClient, DevTools, and curl**, and troubleshoot production configuration issues.

## 1. Logout CSRF: Who Can End Someone Else's Session?

Suppose a user is logged into **https://account.example.com**. The session cookie is stored by the browser and automatically sent in matching contexts. An application designs an endpoint as follows:

~~~http
GET /logout HTTP/1.1
Host: account.example.com
Cookie: __Host-APPSESSION=opaque-id
~~~

If **GET /logout actually invalidates the session**, an external page can navigate the user to that URL, or a link-fetching mechanism can trigger the URL without an intentional logout action.

Example **external link**:

~~~html
<a href="https://account.example.com/logout">
  View notification
</a>
~~~

In some contexts, the user can be routed to the logout endpoint instead of the notification page. With **SameSite=Lax** on a cross-site top-level GET navigation, the browser may send eligible session cookies. The server sees a valid cookie-bearing request with no proof that the user intended to log out.

### 1.1. Attack Model

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as User Browser
    participant E as External Website
    participant S as Spring Application
    U->>S: Valid login
    S-->>B: Set-Cookie: session=opaque; Secure; HttpOnly; SameSite=Lax
    U->>E: Open external page
    E->>B: Trigger navigation to GET /logout
    B->>S: GET /logout + Cookie if browser permits
    alt Misdesigned GET endpoint performs logout
        S->>S: Invalidate session
        S-->>B: Redirect to login
    else GET only displays confirmation
        S-->>B: Confirmation page, session unchanged
    end
~~~

The primary goal of logout CSRF **is not necessarily session hijacking**. It typically aims to **force a logout or cause disruption**, which can lead to lost unsaved work, interrupted transactions, account confusion, or opportunities for further social engineering scenarios. Severity depends on application functionality and actual impact.

Logout CSRF does not by itself expose passwords, tokens, or turn the user into the attacker's account. If those behaviors occur, evaluate other vulnerabilities in combination.

### 1.2. Request Sources That Should Not Count as Valid Logout Actions

| Source | Why can GET be triggered? | Risk when GET has side effects |
| --- | --- | --- |
| **User clicks a link from an external site** | Normal browser navigation | Browser may send session cookies, causing unintended logout. |
| **Internal page displays a link in the UI** | Links represent read/navigation actions per HTTP expectations | An accidental click or automated agent may invalidate the session. |
| **Link previews, bots, or crawlers** | May fetch URLs to inspect content, though not all agents carry cookies | GET must not mutate state, especially when a cookie jar may be present. |
| **Prefetch/prerender or navigation optimization features** | Browsers/apps may preload paths in advance | Simply loading a URL does not mean the user consented to log out. |
| **Images/iframes/embedded resources** | Browsers may initiate certain cross-origin requests per policy | Whether cookies are sent depends on SameSite and request type; GET must still have no side effects. |
| **Non-browser HTTP clients** | Can invoke endpoints directly | CORS does not protect endpoints from such clients; auth/rate limits are needed as appropriate. |

Do not assert that **every** prefetch or link preview sends session cookies or guarantees a logout; browser policies, URLs, and environments vary. The design principle remains: **GET must never perform session invalidation**.

### 1.3. Logout CSRF Differs from Other CSRF/Session Attacks

| Concept | What is affected? | Defenses to focus on |
| --- | --- | --- |
| **Logout CSRF** | Victim's session is terminated unintentionally. | POST logout with CSRF token; keep GET free of session changes. |
| **Login CSRF** | Victim is put into an unintended login state, possibly the attacker's account. | Pre-login CSRF token, OAuth2/OIDC state/correlation. |
| **Business CSRF** | Logged-in victim is tricked into performing state-changing actions like canceling orders. | CSRF token, proper HTTP method, resource authorization. |
| **Session fixation** | Session ID may be chosen/known prior to authentication. | Rotate/change session ID after login. |
| **Session hijacking** | Session credential is stolen or reused. | TLS, Secure/HttpOnly, XSS defense, timeouts, and revocation. |
| **Post-logout open redirect** | Redirect URL is controlled by the attacker. | Allowlisted redirect targets, never use arbitrary input as URL. |

A system can protect logout against CSRF yet still suffer session hijacking if session IDs leak. **One defense layer does not prove all remaining layers are sound**.

## 2. Choosing the HTTP Method: Safe, Idempotent, and State Transition

To design logout properly, distinguish three concepts:

- **Safe method** in HTTP: the client does not request business state modification; e.g., **GET** and **HEAD**.
- **Idempotent method**: executing the same request multiple times has the **same intended effect** as executing it once; e.g., **PUT** and **DELETE** in HTTP semantics.
- **CSRF-protected state transition**: a state-changing action relying on browser-attached credentials must have a mechanism confirming the request was legitimately initiated.

**Safe and idempotent are not synonymous.** An application can design POST to handle retries cleanly, yet POST **is not an HTTP idempotent method by protocol definition**.

### 2.1. Method Matrix for Logout and Related Operations

| HTTP method | Safe per HTTP? | Idempotent per HTTP? | Should it be used to log out a session? |
| --- | --- | --- | --- |
| **GET** | Yes | Yes | **No** logout execution; may display a confirmation or status page. |
| **HEAD** | Yes | Yes | **No** logout execution. |
| **OPTIONS** | Yes | Yes | Not used to end sessions; browsers may send OPTIONS CORS preflights. |
| **TRACE** | Yes in HTTP semantics | Yes | Not used for logout; many systems disable TRACE due to deployment risks. |
| **POST** | No | No by default | **Common choice for logout**, with a CSRF token when cookie/session-based. |
| **PUT** | No | Yes | Not a typical logout contract; only use if designing a specific resource API with full checks. |
| **PATCH** | No | No by default | Not a default choice; can mutate state and requires dedicated security. |
| **DELETE** | No | Yes | Can fit an explicit session-resource management API, but does not prevent CSRF automatically and differs from Spring Security defaults. |

Note: **CORS-safelisted methods** consist of GET, HEAD, and POST. They **differ** from HTTP safe methods; POST can mutate state yet still skip preflight when other CORS conditions apply.

### 2.2. Why Is GET Unsuitable Even Though Logout Seems "Repeatable"?

Someone might argue: "After logging out, calling it again still leaves the user logged out, so GET is fine." This argument **confuses idempotency with safety**.

- GET is a **retrieval** request that browsers, crawlers, or prefetchers can load for previewing.
- Invalidating a session is **a security state change** that can disrupt workflows.
- Even if a second logout call has no further effect, **the first call must still be an intentional action**.
- POST clearly expresses a state-changing operation, though **choosing POST alone does not stop CSRF**: external sites can submit POST forms under matching conditions.

A well-designed logout endpoint can **handle a second POST harmlessly** or return a clear status once the session has ended. That is idempotency at the **application layer**, not making POST an HTTP-spec idempotent method.

### 2.3. Appropriate URL Patterns

A common design:

~~~text
GET  /logout       → Displays confirmation screen/CSRF token; DOES NOT log out.
POST /logout       → Validates CSRF token, then performs logout.
GET  /login?logout → Logged-out notice page; performs no further logout.
~~~

You can use a custom URL like **POST /account/logout**, provided frontend code, Spring Security matchers, CORS policies, and tests stay aligned. When GET renders a confirmation page, that response only reads/renders and never invalidates the session.

### 2.4. PRG and Post-Logout Redirects

For traditional form-based UIs, a common flow is:

~~~text
POST /logout + valid _csrf
  → Spring Security clears session state
  → 302/303 redirect to /login?logout
  → Browser GETs the logged-out page
~~~

**POST–Redirect–GET** renders the destination page cleanly and avoids refreshing a POST response in standard UIs. Redirecting does not replace CSRF; CSRF is verified **before** logout executes.

If designing custom redirects, avoid taking arbitrary cross-origin URLs from query parameters like next, returnTo, or redirect, as that can create **open redirects** or phishing flows.

## 3. Cookies, SameSite, SOP, and CORS Do Not Replace Logout CSRF Protection

### 3.1. Why Can HttpOnly Cookies Still Participate in CSRF?

Suppose the application sets:

~~~http
Set-Cookie: __Host-APPSESSION=opaque-value; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

- **HttpOnly** prevents normal JavaScript from reading the cookie via document.cookie.
- **Secure** restricts sending the cookie to secure channels per browser policy, primarily HTTPS.
- **SameSite=Lax** restricts many cross-site contexts, but can allow the cookie on cross-site **top-level GET navigations**.
- **Path=/** and no Domain satisfy the constraints of the **__Host-** prefix.
- Cookies can be **sent automatically by the browser without scripts needing to read their value**.

Therefore, HttpOnly reduces the risk of direct session ID theft, but **does not prevent a browser-sent request when conditions permit**. CSRF must be evaluated independently.

### 3.2. SameSite Differs from Same-Origin Policy

Example:

~~~text
https://app.example.com       → origin A, site https://example.com
https://api.example.com       → origin B, site https://example.com
https://untrusted.example.com → origin C, site https://example.com
https://outside.test          → origin D, site https://outside.test
~~~

A, B, and C are **different origins** yet usually **same-site** under schemeful site rules. An untrusted subdomain can send same-site requests to the API. **SameSite is not an absolute security boundary between subdomains**.

| Policy | What risk does it help reduce? | What is still needed? |
| --- | --- | --- |
| **SameSite=Strict** | Reduces cookie sending on many cross-site requests. | CSRF token, handling same-site flows from untrusted subdomains. |
| **SameSite=Lax** | Restricts cookies on many cross-site POSTs/forms; allows certain top-level GET navigations. | Never let GET perform logout. |
| **SameSite=None; Secure** | Allows certain cross-site integrations when other cookie policies permit. | CSRF token, handling third-party cookie restrictions, and proper integration design. |

Do not rely on undeclared **default** SameSite behavior. Browsers may have compatibility exceptions/variations; declare the policy explicitly and test it.

### 3.3. HTML Forms Can Send POST Without a CORS Preflight

An external website can create a form:

~~~html
<form method="post" action="https://account.example.com/logout">
  <button type="submit">Continue</button>
</form>
~~~

Standard HTML forms can send cross-origin POSTs without an OPTIONS preflight like JSON fetches with custom headers. CORS may prevent the external site's JavaScript from **reading the response**, yet the request may have already reached the server.

With a proper design, **a POST /logout lacking a CSRF token must be rejected**, regardless of whether the external website can read the response.

### 3.4. Custom Headers May Trigger Preflight, Not Replace Tokens

A legitimate SPA might send:

~~~javascript
await fetch("https://api.example.com/logout", {
  method: "POST",
  credentials: "include",
  headers: {
    "X-CSRF-TOKEN": csrfToken
  }
});
~~~

The **X-CSRF-TOKEN** header normally causes cross-origin fetch to require an OPTIONS preflight because it is not CORS-safelisted. However:

- **OPTIONS passing** only proves the browser is permitted to proceed under the CORS policy.
- **The actual POST** still requires a valid token, session, and required security checks.
- If the server only checks that the X-CSRF-TOKEN header **exists** without validating its value, that is not complete CSRF protection.
- **Credential mode include** does not bypass Domain/Path/Secure/SameSite or third-party cookie restrictions.

### 3.5. Origin, Referer, and Fetch Metadata Are Only Supplementary Layers

Browsers can send:

~~~http
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
~~~

These headers help classify request sources/contexts in supporting browsers. They **are not proof of authenticated identity**, since non-browser HTTP clients can set similar values themselves.

**Origin** can be absent or null in certain contexts. **Referer** is governed by referrer policies and can be stripped. **Sec-Fetch-Site: same-site** does not prove every subdomain is trustworthy. If used as a defense-in-depth layer, define clear **fallback policies, legitimate exceptions, and exact origin comparisons**.

Never replace CSRF tokens on session-based logout with a naive check like "Origin contains example.com."

## 4. Spring Security Servlet: Default GET Shows Confirmation, POST Performs Logout

In a Spring Security Servlet application using the default logout mechanism with **CSRF enabled**, understand the two requests sharing the same path with **different methods**:

- **GET /logout**: when Spring Security's default logout page is enabled, the browser receives a **logout confirmation page** containing a mechanism to submit a POST request with a CSRF token. **It does not invalidate the session merely on GET**.
- **POST /logout**: when carrying a **valid CSRF token**, Spring Security runs **LogoutFilter** and configured handlers to complete logout.
- **POST /logout with missing/invalid token**: rejected by CSRF protection, usually 403, without performing logout.
- **After logout**: the default Servlet mechanism redirects to **/login?logout**, unless the application replaces the success handler.

### 4.1. Processing Flow

~~~mermaid
flowchart TD
    A["Browser sends /logout request"] --> B{"HTTP method?"}
    B -->|GET| C["Show confirmation page, do not invalidate session"]
    B -->|POST| D{"Valid CSRF token?"}
    D -->|No| E["403 / rejected, session intact"]
    D -->|Yes| F["LogoutFilter + LogoutHandlers"]
    F --> G["Invalidate session / clear SecurityContext and related tokens"]
    G --> H["LogoutSuccessHandler"]
    H --> I["Redirect or return 204 for SPA"]
~~~

This diagram shows the **expected behavior in Spring Security Servlet with CSRF enabled**. With custom filter chains or logout matchers, verify what the application actually executes rather than guessing from method/URL names.

### 4.2. The Danger of Disabling CSRF

If a Servlet configuration broadly disables CSRF:

~~~java
// Inappropriate if the application still relies on cookies/sessions for authentication.
http.csrf(csrf -> csrf.disable());
~~~

then Spring Security's default GET /logout behavior can change from **showing a confirmation page** to **logging out immediately**, because the CSRF-based POST constraint is no longer applied by default. This often surprises teams migrating from test APIs to applications with form login/sessions.

**Do not disable CSRF application-wide just to make API POSTs work.** Classify which APIs rely on browser-attached credentials, which use non-auto-attached Bearer tokens, and which endpoints have special technical requirements; only consider **narrow** exceptions after threat-model analysis.

### 4.3. Misconfiguring Logout Matchers Can Re-Open GET

Even with CSRF enabled, a developer might replace a POST matcher with a method-agnostic matcher, or create an MVC GET handler that manually invalidates the session. In that case, logout CSRF can reappear.

**Rule:** matching the right path is only half the requirement; logout matchers must account for **HTTP method** and CSRF protection. Inspect the **actually active** configuration of each SecurityFilterChain, not just the /logout name.

### 4.4. LogoutFilter, Authorization, and permitAll

In Servlet applications, **LogoutFilter** typically executes before **AuthorizationFilter**. Thus, the logout endpoint provided via the Spring Security logout DSL **usually does not need an explicit permitAll just for the filter to run logout**.

A post-logout **result page** served by MVC (e.g., GET /signed-out) may need anonymous access because the session has ended. That **does not mean disabling CSRF for POST /logout**.

### 4.5. What Spring Security Servlet Does by Default

When a valid POST logout runs under default configuration, the chain may include:

- **SecurityContextLogoutHandler**: invalidates the HttpSession, clears authentication/security context state, and updates the corresponding repository.
- **Remember-me cleanup** if remember-me is enabled and related services/handlers are wired.
- **CsrfLogoutHandler**: clears the previously stored CSRF token per repository.
- **LogoutSuccessEvent**: publishes a logout event via the framework mechanism.
- **LogoutSuccessHandler**: redirects to the success URL (commonly /login?logout) or returns an HTTP status per configuration.

Distinguish **default Servlet/session actions** from credentials not automatically managed by LogoutFilter, such as application-stored refresh tokens, other server-side device sessions, or IdP sessions.

## 5. Configuring Servlet and Secure Logout Forms

Java example for **Spring Boot 3.x / Spring Security 6.x / Servlet**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletLogoutSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/assets/**", "/login", "/signed-out")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .logoutSuccessUrl("/signed-out")
                        .invalidateHttpSession(true)
                        .clearAuthentication(true)
                        .permitAll())
                .build();
    }
}
~~~

This is a **conceptually complete illustrative configuration**, assuming an authentication provider/login page and related resources are configured in the real application. **/signed-out** needs an actual GET endpoint/view to display the status, or the redirect must point to an existing page.

Options explained:

1. **csrf(Customizer.withDefaults())**: preserves CSRF protection, including POST /logout.
2. **logoutUrl("/logout")**: sets the logout filter path; with CSRF enabled, default behavior requires POST.
3. **logoutSuccessUrl("/signed-out")**: redirects to a notice page, not a new logout action.
4. **invalidateHttpSession(true)**: explicitly requires invalidating the session.
5. **clearAuthentication(true)**: explicitly clears authentication state in the security context.
6. **permitAll()** inside the logout DSL: permits access to logout-related URLs configured by logout; **does not skip CSRF checks**.

Under Spring Security's default configuration, many of these options are already handled automatically; listing them clarifies **each component's responsibility**.

### 5.1. HTML Logout Form Using POST

~~~html
<!-- Example server-rendered HTML form with a real CSRF token. -->
<form method="post" action="/logout">
  <input type="hidden" name="_csrf"
         value="TOKEN_ISSUED_BY_SPRING_SECURITY">
  <button type="submit">Sign out</button>
</form>
~~~

The token value is a **placeholder**, never hardcode it in the application. Server/template integration must generate and render the real token according to the configured **CsrfTokenRepository** and request handler. The browser sends POST along with the session cookie and token; Spring Security verifies the token before executing logout.

### 5.2. Thymeleaf and Auto-Inserting the Hidden CSRF Field

When using Spring MVC + Thymeleaf with proper integration:

~~~html
<form th:action="@{/logout}" method="post">
  <button type="submit">Sign out</button>
</form>
~~~

Spring MVC's **RequestDataValueProcessor** mechanism can inject the hidden CSRF field into POST forms using th:action. However, do not **assume** every template engine does this; inspect the **rendered HTML in DevTools**. If the token field is missing, expose CsrfToken and add the field manually without duplicating it if integration already inserts one.

### 5.3. What If You Want a Link Instead of a POST Button?

A link:

~~~html
<a href="/logout">Sign out</a>
~~~

with default Spring Security Servlet and CSRF enabled usually **leads to a confirmation page** instead of logging out immediately. That is a valid fallback for users without JavaScript: GET only displays the confirmation form, and then a **POST with a CSRF token** completes logout.

If you want a button styled like a link that logs out on click, create a **POST form** and style the submit button to fit the UI design. Do not change the logout handler to GET just to keep an `<a>` tag.

### 5.4. Confirmation Pages Need No Side Effects

A GET page can render:

~~~html
<h1>Confirm sign out</h1>
<p>Signing out will end your session on this browser.</p>
<form method="post" action="/logout">
  <input type="hidden" name="_csrf"
         value="VALID_SESSION_TOKEN">
  <button type="submit">Confirm sign out</button>
</form>
~~~

GET does not invalidate the session, delete tokens, or clear cookies. Only a **valid POST** executes the state transition. If the session expires before the user confirms, the application should return a clear status or prompt to refresh the session; never drop CSRF because an old token expired.
## 6. Logout Is More Than Deleting Cookies: Session Lifecycle and LogoutHandler

A successful logout must clearly define: **which credentials the server will no longer accept**, which data must be cleared in the browser, and through which mechanisms the user could still re-authenticate automatically.

### 6.1. Three Layers Requiring Cleanup

~~~mermaid
flowchart LR
    B["Browser: cookies + UI state"] --> S["Spring Security: SecurityContext + session"]
    S --> R["Session repository / remember-me / refresh token store"]
    R --> I["IdP or external identity provider"]
    L["POST /logout + valid CSRF"] --> S
    S --> B
    S --> R
    R -.->|"Does not auto-logout"| I
~~~

In a session model:

1. **The browser** may still hold a session cookie even after the server session is invalidated.
2. **The server** must invalidate the session or clear authentication so new requests cannot authenticate with the old session.
3. **Remember-me and refresh tokens** are separate long-lived credentials requiring revocation per policy.
4. **An IdP SSO session** is a separate trust boundary that does not end automatically when the app logs out.
5. **localStorage/IndexedDB/Cache Storage** may retain data unless cleaned up by the frontend.

Never just delete a cookie in JavaScript and claim the server logged out. A previously copied session ID remains usable if the session repository has not invalidated it.

### 6.2. Clearing SecurityContext and HttpSession in Servlet

In Servlet, **SecurityContextLogoutHandler** can invalidate HttpSession and clear SecurityContext. **Prefer the logout DSL** to keep the default handler chain. If you must write a custom MVC endpoint, invoke the actual logout component:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomLogoutController {
    private final SecurityContextLogoutHandler handler =
            new SecurityContextLogoutHandler();

    // Illustrates a minimal approach only; does not replace the full logout DSL.
    @PostMapping("/custom-logout")
    void customLogout(Authentication authentication,
            HttpServletRequest request,
            HttpServletResponse response) {
        handler.logout(request, response, authentication);
    }
}
~~~

**Warning:** This sample does not reproduce remember-me cleanup, CSRF token cleanup, audit events, or success handlers. The endpoint still needs **CSRF protection**, proper authorization/routing, and cleanup of other credentials. A controller that only updates UI or deletes cookies **is not a secure logout**.

### 6.3. LogoutHandler Differs from LogoutSuccessHandler

| Component | Role | Example |
| --- | --- | --- |
| **LogoutFilter** | Identifies logout request URL/method and invokes the handler chain. | POST /logout. |
| **LogoutHandler** | Cleans up session/security state. | Invalidate HttpSession, remember-me token cleanup. |
| **LogoutSuccessHandler** | Sends the response after cleanup. | Redirect, 204, logout confirmation. |
| **CsrfFilter** | Verifies CSRF token on POST logout. | Missing/invalid token rejected. |
| **Session repository** | Manages server-side session lifecycle. | HttpSession, Spring Session/Redis. |

A success handler returning 204 does not by itself prove the session was invalidated if a custom logout chain omitted the necessary cleanup.

### 6.4. Cookies Must Be Deleted with Exact Name and Scope

~~~http
Set-Cookie: __Host-APPSESSION=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Deletion must match **cookie name, Domain (if set), and Path**. If creation used Path=/app while deletion uses Path=/, the old cookie can remain. The **__Host-** prefix mandates Secure, Path=/, and no Domain for browsers to accept the cookie.

You can add this in the logout DSL:

~~~java
// Inside HttpSecurity configuration for applications using this cookie.
.logout(logout -> logout
        .deleteCookies("__Host-APPSESSION")
        .invalidateHttpSession(true))
~~~

**deleteCookies is not guaranteed to behave identically across every servlet container/cookie configuration**. Inspect the Set-Cookie response in DevTools, and more importantly, verify the server **no longer accepts the old session ID**.

### 6.5. Clear-Site-Data Is Useful, Though Its Scope Can Be Broad

A logout response can ask the browser to clear cookies, storage, or cache:

~~~http
Clear-Site-Data: "cookies", "storage"
~~~

Spring Security Servlet supports a header writer on logout:

~~~java
import org.springframework.security.web.authentication.logout.HeaderWriterLogoutHandler;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter;
import org.springframework.security.web.header.writers.ClearSiteDataHeaderWriter.Directive;

// Snippet inside HttpSecurity configuration, not an entire filter chain.
HeaderWriterLogoutHandler clearCookies =
        new HeaderWriterLogoutHandler(
                new ClearSiteDataHeaderWriter(Directive.COOKIES));

http.logout(logout -> logout.addLogoutHandler(clearCookies));
~~~

Clear-Site-Data requires a **secure context**, has varying browser support, and its cookie/storage clearing scope may affect other apps sharing the site/origin. Only include needed directives and test thoroughly. **This header does not replace server-side session invalidation, nor does it revoke refresh tokens or SSO sessions**.

### 6.6. Logout Auditing Must Not Leak Secrets

You can log user ID, tenant (if applicable), timestamp, logout type, cleanup outcome, and sanitized correlation IDs. Avoid logging full session IDs, CSRF tokens, refresh tokens, or signatures. If recording IP addresses, derive them from a **trusted proxy chain**, never trusting arbitrary client-supplied X-Forwarded-For headers.

## 7. SPA Logout: CSRF-Protected POST, Clear Status, and Scoped CORS

An SPA at **https://app.example.com** sending logout to **https://api.example.com** using API session cookies must coordinate:

- **Valid CSRF token** obtained by the frontend from the application.
- **credentials: include** so the browser considers sending cross-origin cookies.
- **CORS** for the exact origin, methods, headers, and actual response.
- **Frontend state cleanup** once the server confirms logout or per explicit error-handling rules.

### 7.1. Return 204 Instead of HTML Redirect If the Frontend Handles Navigation

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
~~~

A fetch to an API returning a 302 redirect may follow the redirect as a network call, yet **does not navigate the SPA window**. If the post-redirect response lacks CORS headers, the frontend may report an error **even though the server session was already invalidated**.

### 7.2. Servlet Configuration for SPA Logout

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class SpaLogoutServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .logoutSuccessHandler(
                                new HttpStatusReturningLogoutSuccessHandler(
                                        HttpStatus.NO_CONTENT))
                        .invalidateHttpSession(true)
                        .deleteCookies("__Host-APPSESSION"))
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/logout", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This is an **alternative Servlet approach to section 5**; do not declare two SecurityFilterChain beans with overlapping matchers without explicit ordering/routing. Add the actual authentication provider, token-issuing endpoint, cookie configuration, and authorization rules. If the SPA needs GET /csrf, configure CORS for that endpoint too. **POST /logout still requires a CSRF token**.

### 7.3. Frontend Calling POST Logout

~~~javascript
const apiBase = "https://api.example.com";

async function logout(csrf) {
  // csrf = {headerName, token} issued by the backend for this session.
  const response = await fetch(apiBase + "/logout", {
    method: "POST",
    credentials: "include",
    headers: {
      [csrf.headerName]: csrf.token
    },
    cache: "no-store",
    redirect: "error"
  });

  if (!response.ok) {
    throw new Error("Logout not confirmed: " + response.status);
  }

  clearSensitiveClientState();
  navigateToLogin();
}
~~~

**clearSensitiveClientState** and **navigateToLogin** are application-defined functions, not built-in browser APIs. **redirect: error** is appropriate only if the API truly returns 204 instead of a default redirect; never use a client-generated random CSRF value.

### 7.4. If the Logout Response Is Lost or Blocked by CORS

~~~text
Browser sends valid POST /logout
  → Server invalidates session
  → Response is lost or CORS on actual response is misconfigured
  → fetch throws an error
~~~

You cannot infer from a fetch error that the server failed to log out. Display an **indeterminate** state, block sensitive actions, and re-verify via a protected GET /api/me. Receiving 401 per contract lets the UI transition to logged-out state. When offline, clear client-side sensitive data per policy, but **do not claim all server credentials were revoked** until verified.

Design POST logout retry handling so repeated calls do not cause unintended side effects. Do not blindly retry other transactional requests solely due to a CORS error.

### 7.5. Multiple Tabs and Post-Logout Caching

Tabs in the same browser profile share cookies while keeping independent UI state. BroadcastChannel can assist synchronization:

~~~javascript
const channel = new BroadcastChannel("auth-events");

function announceLogout() {
  channel.postMessage({ type: "LOGGED_OUT" });
}

channel.addEventListener("message", (event) => {
  if (event.data?.type === "LOGGED_OUT") {
    clearSensitiveClientState();
    navigateToLogin();
  }
});
~~~

BroadcastChannel **does not revoke sessions**, and offline tabs may miss events. Handle bfcache, IndexedDB, localStorage, Cache Storage, and service workers properly for user data. **Cache-Control: no-store** helps, yet does not automatically wipe data explicitly persisted by the application.
## 8. Spring Security Reactive/WebFlux: POST Logout and WebSession

**WebFlux** uses **SecurityWebFilterChain**, **ServerHttpSecurity**, **LogoutWebFilter**, and **WebSession**, rather than Servlet's HttpSession/LogoutFilter. Nevertheless, browsers enforce the exact same HTTP method, CORS, SameSite, and CSRF rules.

With CSRF enabled and default logout, **LogoutWebFilter handles POST /logout**, while GET can serve a confirmation page if provided by the framework/application.

### 8.1. Basic SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveLogoutSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/public/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout.logoutUrl("/logout"))
                .build();
    }
}
~~~

Explanation:

- **LogoutWebFilter** matches POST /logout by default, requiring no MVC controller.
- **CSRF token** must match WebSession/ServerCsrfTokenRepository.
- **ServerHttpSecurity** is the WebFlux API; never use HttpSecurity to configure this stack.
- **WebSession** has a separate lifecycle from Servlet HttpSession.
- Check whether the actual app renders a GET confirmation page if your design uses a GET link.

### 8.2. Invalidating the Entire WebSession When Needed

Spring Security WebFlux documentation notes that **default logout clears the security context and CSRF repository**, so if you also need to **invalidate the WebSession**, add **WebSessionServerLogoutHandler**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.HttpStatusReturningServerLogoutSuccessHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

@Configuration
@EnableWebFluxSecurity
class ReactiveFullLogoutConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        DelegatingServerLogoutHandler cleanup =
                new DelegatingServerLogoutHandler(
                        new SecurityContextServerLogoutHandler(),
                        new WebSessionServerLogoutHandler());

        return http
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                .csrf(Customizer.withDefaults())
                .logout(logout -> logout
                        .logoutUrl("/logout")
                        .logoutHandler(cleanup)
                        .logoutSuccessHandler(
                                new HttpStatusReturningServerLogoutSuccessHandler(
                                        HttpStatus.NO_CONTENT)))
                .build();
    }
}
~~~

This is an **alternative** to section 8.1; do not declare two overlapping SecurityWebFilterChain beans in the same application. The snippet chooses **204 No Content** over redirect to suit SPAs.

Important note: because this configuration **replaces the ServerLogoutHandler**, inspect cleanup for the **CSRF repository**, custom remember-me/credentials, and audit integrations that default logout might handle differently. **Invalidating WebSession** deletes that session's data, though it does not automatically revoke tokens stored in an independent repository.

### 8.3. CORS for SPA Logout in WebFlux

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveLogoutCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/logout", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Wire it into the chosen SecurityWebFilterChain:

~~~java
// Add inside the chosen ServerHttpSecurity configuration:
http.cors(cors -> cors.configurationSource(corsConfigurationSource()));
~~~

Do not confuse **org.springframework.web.cors.reactive** with Servlet CORS source classes. If GET /csrf is needed to supply tokens to an SPA, add that path with an appropriate CORS allowlist. **OPTIONS preflights usually lack session cookies**, yet the actual POST logout must pass CSRF and WebSession handling.

### 8.4. WebFlux CSRF Tokens May Be Provided Asynchronously

WebFlux uses **ServerCsrfTokenRepository**, and CsrfToken may be exposed as **Mono<CsrfToken>**; custom forms must properly resolve/render the token value rather than hardcoding it.

~~~html
<!-- Illustrative form; the token value must be issued by the server. -->
<form method="post" action="/logout">
  <input type="hidden" name="_csrf"
         value="TOKEN_FROM_SERVER_CSRF_REPOSITORY">
  <button type="submit">Sign out</button>
</form>
~~~

A Reactive application must also consider WebSession/CSRF token lifecycle after login and logout: an old session's token may become invalid for a new session.

### 8.5. WebSession ID Cookie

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

This example targets **HTTPS production**. The __Host- prefix requires no Domain, Secure, and Path=/. If Spring Session Reactive or existing configuration already defines a resolver, choose a single bean owner to prevent conflicts. Do not use **server.servlet.session.*** to configure WebSession.

## 9. Logout by Credential Type and Scope

The term **logout** can mean different actions depending on authentication style and product requirements:

| Credential or state | What should logout do? | What is not achieved automatically? |
| --- | --- | --- |
| **HttpSession / WebSession** | Revoke/clear server-side authentication/session state. | Does not terminate sessions on other devices unless the repository supports that requirement. |
| **Session cookie** | Instruct browser to delete cookie with matching scope. | Does not guarantee the session ID is invalidated on the server. |
| **Remember-me** | Clean up persistent cookie/token per remember-me service/repository. | Simple session timeout does not remove this credential. |
| **JWT access token** | Remove from client and revoke/constrain server-side if needed. | Clearing localStorage does not revoke already-copied JWTs. |
| **Refresh token** | Revoke current token/token family per policy. | Does not automatically expire just because the access token expired. |
| **IdP SSO session** | Use the IdP's logout protocol if needed. | Local app logout does not implicitly log out of the IdP. |
| **Client cache/storage data** | Wipe sensitive data and isolate per account/tenant. | Clearing session does not clear IndexedDB or Cache Storage. |

### 9.1. JWT Bearer Differs from Auto-Sent Cookies

A frontend explicitly attaching:

~~~http
Authorization: Bearer opaque-or-jwt-access-token
~~~

differs from a browser automatically attaching session cookies. Tokens in localStorage/JS variables **are not automatically attached by the browser to Authorization headers** on arbitrary websites; application code sends them intentionally.

However, if an access token is copied and the server only checks signature and exp, deleting the token on the frontend does not invalidate the copied token. You need **short lifetimes, revocation/denylists, or session/token binding** per real-world policy.

If refresh tokens use **auto-sent HttpOnly cookies**, the refresh/revocation endpoint still requires CSRF evaluation even though access tokens travel in Bearer headers.

### 9.2. Remember-Me Can Re-Authenticate After Logout

If remember-me is enabled yet only HttpSession is invalidated:

~~~text
HttpSession ends
  ↓
Remember-me credential remains valid
  ↓
Application may re-authenticate per remember-me policy
~~~

Servlet's logout DSL integrates RememberMeServices when properly configured. If a user logs out and immediately signs back in without a password, investigate **remember-me**, OIDC SSO, and refresh tokens before assuming HttpSession invalidation failed.

### 9.3. Local App Logout Differs from OIDC/SSO Logout

An application using OAuth2/OIDC login may involve:

1. **Spring application session**.
2. **IdP SSO session**.
3. **Access/refresh tokens** stored on the client/BFF backend.
4. **Sessions of other applications** signed in with the same IdP.

Local app logout only clears the app boundary unless further coordinated. When IdP logout is required, use **OIDC RP-Initiated Logout** or a provider-supported mechanism, configuring endpoints and post-logout redirects securely. Never take arbitrary user-supplied destination URLs, and never turn an internal GET /logout into a trigger for global logout.

**Front-channel logout** (via browser) and **back-channel logout** (authenticated server-to-server notification) differ from a user's POST /logout. When an IdP sends a back-channel logout token, verify **signature, issuer, audience, iat/exp/jti, sid/sub**, and replay protection per protocol. Callbacks not using browser CSRF tokens require a narrow exception with dedicated token verification, never disabling CSRF globally.

### 9.4. Logout One Device or All Devices?

| Scope | State that may need handling |
| --- | --- |
| **Current tab** | Tab UI state, though cookies/sessions may still be used by other tabs. |
| **Current browser profile** | Session cookie and server session bound to the profile. |
| **Single device** | Sessions/token families tied to the device, related tabs, and browsers. |
| **All devices** | All active sessions and refresh tokens for the account per policy. |
| **Entire SSO system** | Coordinated logout with IdP and linked apps if supported by protocol. |

Never display "signed out everywhere" just because the current browser deleted a cookie. Enforcing broader scopes requires server-side tracking and revocation of individual sessions or token families.

## 10. Using DELETE, GET Confirmation, or Automated Revocation

### 10.1. DELETE /sessions/current Can Be a Valid API

A REST API can model a session as a resource:

~~~http
DELETE /api/sessions/current HTTP/1.1
Host: api.example.com
Cookie: __Host-APPSESSION=opaque
X-CSRF-TOKEN: valid-session-token
~~~

This can be a sound API design if the server verifies **authentication, CSRF, and revocation permissions**. DELETE is idempotent in HTTP semantics, yet **does not automatically prevent CSRF**. It is not the default URL/method of Spring Security's logout DSL; it requires a dedicated matcher/handler with proper safeguards.

Non-browser clients can invoke DELETE directly; CORS/preflight is not authorization. If the same API accepts browser cookies, evaluate CSRF for DELETE.

### 10.2. Logout Due to Timeout, Password Change, or Admin Revocation

Some sessions terminate due to **server-side events** not initiated by browser POST /logout:

- **Idle timeout** or absolute session lifetime.
- User changes password and policy revokes other sessions.
- Admin locks the account.
- Risk engine flags a suspicious session.
- IdP sends a verified back-channel logout.

Do not force the server to call an HTTP GET/POST /logout like a browser. Internal mechanisms can directly **invalidate sessions/revoke tokens** via the corresponding APIs; such actions must authenticate/authorize according to their **command source**.

### 10.3. GET Should Only Read Status or Display Confirmation

GET /logout can serve a **confirmation page** like Servlet's default, or GET /session-status can return **current status** if designed safely. Neither may invalidate the session.

When users want single-click logout, use a **button inside a POST form** or JavaScript sending a POST with a CSRF token. Never open the logout matcher to GET just to use an `<a>` tag.

### 10.4. Do Not Implement Logout by "Trying Logout on Any 401"

An SPA encountering 401 due to an expired access token should not blindly fire bulk POST /logout calls or wipe everything without distinguishing:

- 401 from expired token needing policy-based refresh?
- 401 from an already-invalidated session?
- 403 from CSRF token or missing permissions?
- CORS/CSP/network failure blocking frontend from reading the response?
- Whether to prompt the user before discarding unsaved drafts?

Model testable state transitions and avoid infinite refresh–logout–login loops.
## 11. Testing: Logout Must Only Happen When All Conditions Are Met

A strong test suite does not merely check that POST /logout returns 302 or 204. It proves **rejected requests leave the session intact**, while valid logout **genuinely blocks access via the old session**.

The examples below target **test environments you control**. Never run actions affecting real accounts, and never print real session IDs or CSRF tokens in test reports.

### 11.1. Core Test Matrix

| Case | Expected outcome | What must be proven |
| --- | --- | --- |
| **GET /logout** when CSRF enabled and confirmation page active. | Shows confirmation page, no logout. | Session remains valid for authorized requests after GET. |
| **HEAD /logout**. | No logout. | No invalidation even when clients probe URLs. |
| **POST /logout missing CSRF**. | Typically 403. | Session stays intact, LogoutHandler does not run. |
| **POST /logout wrong CSRF**. | Typically 403. | User credentials not revoked by invalid-token request. |
| **POST /logout with valid token**. | Redirect or success status per contract. | Old SecurityContext/session is no longer accepted. |
| **GET /logout after disabling CSRF** in default Servlet config. | Risks executing logout. | Test catches unintended GET side effects. |
| **Cross-site top-level GET** to /logout. | No logout in secure config. | SameSite=Lax does not create a GET logout flaw. |
| **Cross-site form POST missing token**. | Rejected. | CORS is not the sole defense layer. |
| **SPA logout with custom header**. | Valid OPTIONS then valid-token POST. | Preflight is not the logout request; actual response has CORS. |
| **OPTIONS /logout from disallowed origin**. | Not granted CORS access. | Allow-Origin does not reflect arbitrary origins. |
| **Logout succeeds while cookie remains**. | Old session still invalid. | Distinguishes cookie jar from session store. |
| **Multiple tabs**. | New requests from another tab cannot use old session. | UI/cache may be stale, yet server refuses new data. |
| **Remaining remember-me/refresh token**. | Follows published logout policy. | No unintended silent re-authentication. |
| **OIDC local logout**. | App session revoked; IdP session handled separately. | Do not claim full SSO logout without implementing that flow. |

### 11.2. MockMvc: Testing Missing, Invalid, and Valid CSRF

Example test with **Spring Security Servlet**, spring-security-test, and default logout configuration:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestBuilders.logout;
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
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LogoutCsrfMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingCsrfDoesNotLogout() throws Exception {
        mvc.perform(post("/logout")
                .with(user("learner")))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfDoesNotLogout() throws Exception {
        mvc.perform(post("/logout")
                .with(user("learner"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfCanLogout() throws Exception {
        // spring-security-test logout() sends POST with a valid CSRF token.
        mvc.perform(logout())
            .andExpect(status().is3xxRedirection());
    }
}
~~~

This example assumes the default **redirect** logout success handler. If your app returns **204** as in section 7, update the final assertion to **isNoContent()**. The focus here is testing **CSRF with the logout method**, not asserting every app returns the same status.

**Important additional test:** Using the same test browser session from login, verify **GET /api/me** succeeds, try POST logout with missing/invalid CSRF, then confirm GET /api/me **still succeeds**. After POST logout with valid CSRF, GET /api/me with the **old session** must be rejected per contract (401, redirect to login, or equivalent).

Mock principals injected via **with(user(...))** per request do not prove real session persistence/invalidation. Add **integration tests with a cookie jar, HttpSession, and session repository** to verify the full lifecycle.

### 11.3. Testing GET /logout Has No Side Effects

With Servlet CSRF enabled, the framework-provided confirmation page is typically served via GET:

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

// Illustrative snippet inside a Spring Security-bound test.
mvc.perform(get("/logout"))
    .andExpect(status().isOk());
~~~

The **isOk()** assertion only holds when the **generated confirmation page is enabled**; custom logout pages, security chains, or context paths may behave differently. More important than status is **no logout on GET**, which requires verifying the session remains valid afterward.

### 11.4. WebTestClient: POST Without and With CSRF

A **WebFlux** test snippet using spring-security-test:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

// webTestClient already configured with the application's security chain.
webTestClient
    .mutateWith(mockUser("learner"))
    .post().uri("/logout")
    .exchange()
    .expectStatus().isForbidden();

webTestClient
    .mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/logout")
    .exchange()
    .expectStatus().isNoContent();
~~~

The second test assumes **HttpStatusReturningServerLogoutSuccessHandler(HttpStatus.NO_CONTENT)** from section 8.2. Adjust the assertion if using default redirect logout.

**mockUser** injects a per-request mock principal and does not replace integration tests running a real WebSession. To verify WebFlux logout end-to-end, test reusing the session cookie across requests, confirm WebSessionServerLogoutHandler invalidated the session, and verify post-logout GETs are unauthenticated.

### 11.5. DevTools: Inspecting Real Requests

In **Network → Request Headers/Response Headers** and **Application/Storage → Cookies**:

1. Log into a **test account** with a valid session cookie.
2. Open GET /logout and inspect the confirmation page. **The session must remain active**.
3. Send POST /logout without a token in a test run and observe the status (usually 403) with no cleanup executed.
4. Submit POST with the valid token from the form; check status, Set-Cookie, Location, and Clear-Site-Data if present.
5. Call **GET /api/me** again: the old principal/session must no longer be accepted.
6. For cross-origin SPAs, inspect whether **OPTIONS** occurs due to X-CSRF-TOKEN, and check method, origin, and headers.
7. Verify the **actual response** of POST includes valid CORS headers so JS can read the outcome.
8. If remember-me or refresh tokens exist, test re-authentication per contract; distinguish local app from IdP SSO.
9. With multiple tabs, verify each tab's UI state and post-logout requests.
10. If a cookie remains in Storage while the server session is invalid, do not assume logout failed based solely on the cookie.

### 11.6. curl: Server-Side Checks, Not Full Browser Simulation

In an authorized local or staging environment:

~~~bash
# POST missing CSRF token; with session-based CSRF it is typically rejected.
curl -i -X POST "http://localhost:8080/logout"

# Verify GET logout does not perform cleanup.
curl -i "http://localhost:8080/logout"
~~~

For meaningful CSRF tests, use the **cookie jar from the test login session and the CSRF token issued for that session**. Calling curl without a session may return a different result due to unauthenticated status or filter chain routing.

**curl does not enforce browser SOP/CORS/SameSite/CSP or full cookie policies**. Use curl to verify HTTP responses, and **a real browser** to verify logout CSRF scenarios via external forms or navigations.

### 11.7. Testing CORS Preflight Separately

~~~bash
curl -i -X OPTIONS "https://api.example.com/logout" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: x-csrf-token"
~~~

For a valid origin, the preflight response should allow the method and header per policy. Also test a disallowed origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/logout" \
  -H "Origin: https://outside.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: x-csrf-token"
~~~

Disallowed origins must not receive credentialed CORS access. **Neither OPTIONS request may invalidate a session**; they only evaluate CORS. When the browser sends the actual POST, CSRF/token/authorization still apply.

## 12. Troubleshooting Implementation Bugs and Security Layer Conflicts

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| **Clicking GET /logout link logs out immediately.** | CSRF disabled or a matcher/controller performs logout on GET. | Check CsrfFilter, LogoutFilter matcher, security chain, and GET routes. |
| **GET /logout returns a confirmation page.** | Default behavior with CSRF enabled. | Not a bug; POST with token executes logout. |
| **POST /logout returns 403.** | Missing/invalid token, expired session token, or CSRF-enforcing chain. | Match session cookie, CSRF repository/handler, and request headers. |
| **POST /logout has token but returns 401/login redirect.** | Expired session, wrong URL matcher, custom auth/routing. | Check Network, logs, and filter chain; do not hastily drop CSRF. |
| **SPA server logout succeeds, yet JS reports CORS error.** | Actual response missing Allow-Origin/Allow-Credentials or redirects cross-host. | Inspect actual POST response, not just OPTIONS. |
| **OPTIONS /logout returns 401/403.** | Proxy/auth filter blocks preflight or CORS policy disallows it. | Check CORS ordering vs security filters, Origin/method/headers. |
| **Cookie absent on POST.** | credentials mode, Domain/Path/Secure/SameSite, third-party policy. | DevTools Cookies blocked reasons and target URL. |
| **Cookie remains yet API returns 401.** | Server session invalidated, cookie jar not cleared. | Distinguish browser cookie from session repository; test server state. |
| **Cookie not deleted after logout.** | Mismatched cookie name/Path/Domain or servlet container behavior. | Check actual Set-Cookie, __Host- rules, Clear-Site-Data if appropriate. |
| **WebFlux POST logout clears principal, but WebSession still holds data.** | Missing WebSessionServerLogoutHandler or custom cleanup. | Inspect SecurityContext vs WebSession, handler composition. |
| **Immediately logged back in after logout.** | Active remember-me, refresh token, or IdP SSO session. | Distinguish credential types and logout policy. |
| **Tab B still displays old data after Tab A logs out.** | UI cache/bfcache or missing cross-tab sync. | Re-query API, clear storage, sync UI; do not rely on stale display. |
| **Reusing old CSRF token after logout gives 403.** | CsrfLogoutHandler cleared token or session changed/expired. | Fetch fresh token per flow; do not disable CSRF. |
| **GET /logout invoked by bot/crawler.** | URL discovered and fetched automatically. | GET must never log out; keep it confirmation/read-only. |
| **After local OIDC logout, IdP still has session.** | RP-initiated logout not implemented or provider policy. | Distinguish local vs SSO logout and device scope. |
| **Logout redirects to foreign host.** | Untrusted next/returnUrl or Host/Forwarded headers. | Allowlist redirects, trusted proxy chain, public host config. |
| **Proxy returns 405/403 before Spring.** | Gateway/WAF blocks method/path inconsistently. | Check layered logs and allowlist correct methods. |
| **CSP blocks logout form submit or fetch.** | HTML frontend form-action/connect-src missing target origin. | Inspect CSP on the HTML document and Console, not just JSON API headers. |

### 12.1. Useful Investigation Order

1. Determine the **actual HTTP method** of the logout request and final URL after redirects.
2. Check if the **browser actually sent the request** or if CSP/CORS/Mixed Content blocked it first.
3. Verify whether the **session cookie** accompanied the actual request.
4. Check the **CSRF token**, repository, session state, and applied filters.
5. If OPTIONS occurred, separate **preflight** from the **actual POST logout**.
6. Read **server logs** to see if LogoutHandler ran and if the repository invalidated the session.
7. Test a **protected GET API with the old session ID** after logout to confirm access is gone.
8. Inspect remember-me/refresh tokens/IdP if the user auto-logs back in.
9. Verify cookie/cache/storage cleanup and multi-tab synchronization.
10. Adjust CSRF, CORS, CSP, HSTS, firewall, or proxy rules only after pinpointing the failing layer.

### 12.2. HTTP Firewall, Proxy, and HTTPS/HSTS

When Spring Boot sits behind a reverse proxy:

~~~text
Browser --HTTPS--> Proxy / Gateway --internal HTTP or HTTPS--> Spring
~~~

Logout issues can arise when:

- Proxy permits GET /logout but blocks POST /logout or OPTIONS /logout.
- HTTP firewall rejects encoded URLs/methods unexpectedly.
- Redirect URLs are built from spoofed Host/X-Forwarded-Host headers.
- Untrusted X-Forwarded-Proto misleads the server about the public scheme.
- Secure cookies are not set or not sent over HTTPS properly.
- Cached HSTS rules alter HTTP→HTTPS navigation behavior in the browser.
- App and proxy apply conflicting Content-Security-Policy or CORS headers on actual responses.

Configure a **trusted proxy chain**, sanitize Forwarded/X-Forwarded-* headers, and enforce a public host allowlist. **HSTS does not prevent logout CSRF**; it enforces HTTPS usage per policy. HTTP firewalls do not replace tokens, authorization, or session checks.
## 13. Case Studies

### Scenario A — GET /logout from an External Link

A user has a SameSite=Lax cookie and clicks a link on outside.test pointing to https://account.example.com/logout. The GET endpoint immediately invalidates the session. Is this logout CSRF?

**Answer:** Likely **logout CSRF**, because the user did not intentionally request logout yet a GET request ended the session. SameSite=Lax still allows cookies on cross-site top-level GET navigations. Keep GET as a confirmation page only and require **POST with a CSRF token** for actual logout.

### Scenario B — GET Only Opens Confirmation Page

GET /logout renders a confirmation form; the session remains intact. Only POST /logout with a valid CSRF token invalidates the session. Does a GET link to this page violate HTTP semantics?

**Answer:** No, provided GET **does not alter authentication state** and only renders confirmation content/CSRF token. This uses GET as a safe operation and POST for the state transition.

### Scenario C — Does POST Automatically Prevent CSRF?

An app switches GET /logout to POST /logout but disables CsrfFilter. An external page creates a POST form targeting the endpoint. Has the app adequately defended against logout CSRF?

**Answer:** No. POST expresses a state-changing action, yet **external HTML forms can send POST requests** without preflight under matching conditions. Session-based logout requires a **valid CSRF token** and additional threat-model-appropriate controls.

### Scenario D — Disabling CSRF Site-Wide

A developer disables CSRF to test a JSON API. Afterward, Spring Security Servlet's default GET /logout starts executing logout instead of showing the confirmation page. Should this be investigated?

**Answer:** Yes. Disabling CSRF alters default logout constraints and can turn GET into a side-effectful logout. Audit the security chain and **do not broadly disable CSRF** while browser sessions/cookies are active.

### Scenario E — Does HttpOnly Prevent Logout CSRF?

The session cookie uses Secure, HttpOnly, and SameSite=Lax. A developer argues external sites cannot read the cookie, so they cannot force logout. Is that conclusion right?

**Answer:** No. CSRF does not require reading the cookie; browsers **send cookies automatically** per policy. HttpOnly mitigates reading session IDs via JavaScript, not verifying logout intent.

### Scenario F — Same-Site Subdomain

untrusted.example.com is untrusted yet shares the schemeful site with api.example.com. The API decides to skip CSRF on logout because Sec-Fetch-Site is same-site. Is this safe?

**Answer:** No. Same-site does not prove a subdomain is trustworthy. Fetch Metadata is only a supplementary signal, and non-browser clients can spoof headers. Proper CSRF protection is still needed.

### Scenario G — GET /logout Fetched by a Crawler

A crawler or link-preview feature accesses GET /logout without any user clicking a button. The server invalidates the session. What flaw does this side effect reveal?

**Answer:** The endpoint violates **safe method semantics**. Any GET URL may be fetched for reading/previewing and must never mutate state. While crawlers may not hold user cookies, the design must still remain safe on GET.

### Scenario H — GET /logout Returns 200

MockMvc checks that GET /logout returns 200 from the confirmation page. Is this enough to prove no logout CSRF exists?

**Answer:** Not yet. You must **reuse the same session across a subsequent request** to prove GET did not invalidate it, and verify POST missing/invalid CSRF does not log out. HTTP 200 alone does not prove whether server state changed.

### Scenario I — POST Missing Token Returns 403

A logged-in browser sends POST /logout without _csrf and receives 403. The frontend reports this as a bug to fix by disabling CSRF. Correct?

**Answer:** No. That is usually the expected behavior of **CsrfFilter**. Issue a valid token and submit it properly against the cookie/CSRF repository. Never fix a missing-token request by removing the defense.

### Scenario J — GET /logout Has Confirmation, but SPA Wants One Click

The frontend team wants a "Sign out" link requiring only one click. Should GET /logout perform logout directly?

**Answer:** No. Use a **button inside a POST form** with a CSRF token, or JavaScript submitting POST. A GET link can navigate to a confirmation page; do not move side effects to GET for UI convenience.

### Scenario K — CORS Preflight Succeeds

Frontend sends POST logout with X-CSRF-TOKEN; OPTIONS returns 204 allowing origin and header. The actual POST carries an invalid token and gets 403. Did CORS fail?

**Answer:** No. **A successful CORS preflight** does not validate CSRF. Rejecting the actual POST due to an invalid token is the expected behavior.

### Scenario L — POST Succeeds, but Fetch Reports CORS Error

The server invalidated the session and returned a default redirect to HTML login; frontend fetch reports a CORS error. Should it retry logout repeatedly and tell the user the server did not log out?

**Answer:** No. Failure to read the response **does not prove logout did not happen**. Check the actual response and verify session state via GET /api/me; configure a 204 success handler for SPAs if appropriate.

### Scenario M — Cookie Still Present in DevTools

POST /logout with valid CSRF invalidated HttpSession, yet the old cookie remains in browser Storage. Can you conclude the user is still logged in?

**Answer:** No. The cookie jar and session store are independent. If the server no longer accepts the old session ID, session-based logout succeeded; still, clean up the cookie with matching Path/Domain to avoid confusion.

### Scenario N — Cookie Deleted, Session Intact

The app sends Max-Age=0 to delete the cookie without invalidating the server-side session. A previously stolen copy of the session ID still works. What is wrong?

**Answer:** Only the client credential was cleared without revoking the server session. **Server-side invalidation** is required to stop replay using copied IDs.

### Scenario O — Custom LogoutHandler Only Returns 204

A developer writes a custom POST /logout controller returning 204 without calling SecurityContextLogoutHandler or the repository. The frontend switches the UI to login. Did logout truly happen?

**Answer:** Not guaranteed. HTTP 204 is just a **response status**, not proof the session was invalidated. Use the logout DSL or explicitly run full SecurityContext and session/token cleanup.

### Scenario P — WebFlux Clears SecurityContext, WebSession Remains

A Reactive app stores sensitive data in WebSession. Default logout clears the security context without invalidating the entire WebSession. If full session deletion is required, what should be done?

**Answer:** Wire **WebSessionServerLogoutHandler** alongside SecurityContextServerLogoutHandler via DelegatingServerLogoutHandler or an equivalent mechanism, and test the session post-logout. Independent token/repositories still need cleanup.

### Scenario Q — JWT Access Token Still Valid

An SPA deletes its JWT from localStorage and displays "Signed out of all devices." A stolen copy of the JWT can still call APIs until exp. Is the UI claim accurate?

**Answer:** No. Clearing localStorage only affects one storage location. Address **revocation/denylisting, lifetimes**, and actual logout scope; never claim all-device revocation without a server mechanism.

### Scenario R — Remember-Me Logs Back In Automatically

A user logs out of HttpSession, yet upon reload is authenticated again via a remember-me cookie. Did Spring Security fail to invalidate the session?

**Answer:** Not necessarily. Remember-me is an independent long-lived credential; check RememberMeServices, token repository cleanup, and post-logout policy.

### Scenario S — App Logout Differs from IdP Logout

A user logs out of an OIDC-enabled app, yet clicking login again signs right back in at the IdP without a password prompt. Does this prove the app failed to log out?

**Answer:** No. The app session and IdP SSO session are separate. Verify the old app session was invalidated; if IdP logout is desired, implement a provider-supported flow.

### Scenario T — OIDC Back-Channel Logout

The IdP sends a signed server-to-server logout message. A developer demands a browser CSRF form token for that callback, then disables CSRF site-wide when the callback fails. Reasonable?

**Answer:** No. Back-channel logout has its own authentication model: **verify the logout token/issuer/audience/signature/replay** per protocol. If a CSRF exemption is needed, scope it strictly to **that exact callback** and keep CSRF enabled for browser logout.

### Scenario U — Does DELETE Session Skip CSRF?

An API defines DELETE /api/sessions/current, called by browsers using session cookies. The team argues DELETE is idempotent so CSRF is unnecessary. Correct?

**Answer:** No. Idempotency does not prove user intent. DELETE is an **unsafe HTTP method** and requires CSRF protection when relying on browser-attached credentials. The endpoint must also authenticate and verify ownership of the revoked session.

### Scenario V — Refreshing Page After Logout

The browser completes POST logout and redirects to GET /signed-out. When the user reloads this page, the app invokes the logout handler again. What is wrong with the design?

**Answer:** The GET notice page **must not retain side effects**. Only POST /logout executes logout; GET /signed-out purely renders the result.

### Scenario W — POST Logout Across Multiple Tabs

Tab A logs out; Tab B still shows the old profile from cache. A new GET /api/me on Tab B returns 401. Did server logout fail?

**Answer:** No. The server already rejected the old session; Tab B's UI is simply out of sync. Clear cached state, revalidate the principal, and synchronize UX appropriately.

### Scenario X — SameSite=None Cookie for Partner Integration

The app uses a cross-site widget, so the session cookie is SameSite=None; Secure. Can CSRF be skipped on POST /logout because CORS only allows the official frontend?

**Answer:** No. Cross-site cookies expand the surface of credential-bearing requests. CORS does not block all form POSTs. Keep valid CSRF tokens and test real cookie policies.

### Scenario Y — Request Through a Proxy

The proxy blocks OPTIONS /logout while allowing POST /logout, whereas the SPA sends X-CSRF-TOKEN requiring preflight. The team wants to remove the token header to avoid OPTIONS. How should they resolve this?

**Answer:** Fix **CORS/preflight routing** at the proxy/security filter and preserve CSRF protection. If needed, submit the token in a designed valid form body; never drop CSRF checks just to dodge preflight.

### Scenario Z — Open Redirect After Logout

The app reads returnTo=https://outside.test/phishing from the query string and redirects there after logout. What is the risk?

**Answer:** **Open redirect**, enabling phishing redirects right after a sensitive action. Use validated internal paths or an origin/route allowlist; never accept arbitrary client-supplied URLs.

## 14. Secure Implementation Checklist

### 14.1. HTTP Methods and CSRF

- [ ] **GET/HEAD/OPTIONS** never mutate session or business state.
- [ ] **POST /logout** is the primary browser logout endpoint, requiring a CSRF token if cookie/session-based.
- [ ] No **GET** matcher/logout controller invalidates sessions.
- [ ] GET /logout (if present) only renders a confirmation page; GET /signed-out only displays the outcome.
- [ ] CSRF is not disabled application-wide to fix 403s, especially with form login/sessions active.
- [ ] POST /logout with missing/invalid CSRF **does not alter the session**.
- [ ] CSRF tokens are issued/read from the session-matching repository and re-issued across login/logout/session changes.
- [ ] Proper methods and tokens apply to every session-revoking endpoint, including DELETE APIs called by browsers with cookies.
- [ ] SameSite, CORS preflight, and Sec-Fetch-Site are never treated as default replacements for tokens.

### 14.2. Spring Security Servlet

- [ ] Verify which **SecurityFilterChain** actually applies to /logout.
- [ ] Keep **LogoutFilter** and required LogoutHandlers; never rely solely on UI/cookie clearing in a controller.
- [ ] Server session is invalidated per policy and SecurityContext is cleared.
- [ ] Remember-me cleanup is implemented when remember-me is active.
- [ ] Old CSRF token is cleared, with a clear flow for obtaining a new token post-login/logout.
- [ ] Logout success URL is controlled, preventing open redirects.
- [ ] **GET /logout with CSRF enabled** does not execute logout under default configuration.
- [ ] If customizing the path (e.g., /account/logout), frontend/templates/tests all match that path.
- [ ] deleteCookies/Clear-Site-Data are tested in real browsers with properly scoped directives.

### 14.3. Spring Security Reactive/WebFlux

- [ ] Use **SecurityWebFilterChain/ServerHttpSecurity**; never mix Servlet APIs.
- [ ] **LogoutWebFilter** handles POST /logout with CSRF protection active.
- [ ] Tokens from **ServerCsrfTokenRepository** are properly resolved and rendered in forms/SPAs.
- [ ] When invalidating the **entire WebSession** is required, configure WebSessionServerLogoutHandler.
- [ ] When supplying custom ServerLogoutHandlers, verify cleanup of SecurityContext, CSRF, token stores, and events.
- [ ] WebSession cookies (if used) carry valid Secure, HttpOnly, SameSite, and Path/Domain attributes.
- [ ] Test that old WebSession/session IDs lose access after a valid POST logout.

### 14.4. SPA and Browser

- [ ] SPA sends **POST** with backend-issued CSRF token and appropriate credentials mode.
- [ ] CORS allows only **specific origins**, never wildcard Allow-Origin with credentials.
- [ ] OPTIONS is handled before auth filters that could block preflight, while actual POST still verifies CSRF.
- [ ] Choose a **204/JSON** success handler if the frontend handles navigation; do not confuse fetch redirects with top-level navigation.
- [ ] Diagnose network/CORS errors via Network tab and server logs before assuming session state.
- [ ] UI clears sensitive data across tabs, storage, caches, and service workers per policy.
- [ ] Never log session IDs, refresh tokens, CSRF tokens, or credentials.
- [ ] Display active identity/session clearly to prevent account confusion across logout and re-login.

### 14.5. Tokens, SSO, and Multi-Device

- [ ] Define whether logout targets **tab, browser profile, device, all devices**, or full SSO.
- [ ] Revoke remember-me and refresh tokens per real policy.
- [ ] For JWTs, determine whether revocation/denylisting, short lifetimes, or equivalent mechanisms are required.
- [ ] Distinguish **local app session** from **IdP SSO session**.
- [ ] Use proper OIDC logout mechanisms when needed; never open arbitrary GET /logout endpoints.
- [ ] Back-channel logout verifies token/signature/audience/replay independently; any CSRF exemption is narrow.
- [ ] Multiple instances/session stores synchronize invalidation rather than clearing only one server's local cache.

### 14.6. Pre-Deployment Negative Testing

- [ ] GET /logout **does not invalidate the session**.
- [ ] POST missing/invalid CSRF is rejected and the user stays logged in.
- [ ] POST with valid CSRF revokes access for the old session.
- [ ] OPTIONS preflight **never runs logout**.
- [ ] Origins outside the allowlist **do not receive credentialed CORS access**.
- [ ] Other tabs, browser restarts, cached UI, or leftover cookies do not allow the old session to access resources.
- [ ] Long-lived tokens/SSO behave according to the published logout scope.
- [ ] Proxies, HTTP firewalls, HSTS/CSP, and HTTPS do not make GET logout or POST logout execute under the wrong method.
- [ ] No open redirects or credential leaks in Location/Referer/logs after logout.
- [ ] All conclusions are backed by evidence from **real browser requests and server session/token state**, not merely HTTP status codes.

## 15. Key Takeaways

1. **Logout CSRF** is forcing a user's browser to end a session unintentionally. Impact is typically disruption/state confusion, and can assist secondary attack scenarios depending on the app.
2. **GET is an HTTP safe method**, so GET /logout must never invalidate a session. A GET **confirmation page** is valid; **only POST executes logout**.
3. **POST alone does not prevent CSRF**: external HTML forms can submit POST without CORS preflight. Session-based logout must validate a CSRF token.
4. In **Spring Security Servlet with CSRF enabled**, GET /logout displays a confirmation page by default, and only valid POST /logout invokes LogoutFilter. **Disabling CSRF can make GET /logout log out immediately**.
5. **LogoutFilter/LogoutHandler** handle session and credential cleanup; **LogoutSuccessHandler** only shapes the subsequent response. Clean redirects/statuses do not prove the old session was revoked.
6. **SameSite/HttpOnly/Secure, SOP/CORS, Origin/Referer/Fetch Metadata** are defense-in-depth layers. CORS restricts cross-origin response reading and does not replace CSRF or authentication.
7. For **SPAs**, use POST with token and credentials, narrow CORS allowlists, and 204 responses when the frontend drives navigation. Distinguish **preflight** from actual logout requests and check server state on network failures.
8. For **WebFlux**, LogoutWebFilter and CSRF protect POST; to invalidate the entire **WebSession**, compose WebSessionServerLogoutHandler alongside SecurityContext cleanup.
9. **Local app logout, refresh tokens, remember-me, JWT access tokens, and IdP SSO represent different scopes**. Never claim global logout when only clearing the current cookie/session.
10. **Deleting cookies does not equal revoking sessions**; an old cookie may remain yet be useless if the server properly invalidated the session. Always test requests with the old session after logout.
11. When troubleshooting, verify **method, CSRF token, cookie/session, security chain, actual CORS response, document CSP, proxy, and token lifecycle** at their exact boundaries.
12. The essential test: **GET does not log out; POST with wrong token does not log out; POST with valid token ends the session; the old session can no longer access protected resources**.

## Further Reading

Official Spring Security documentation provides version-specific mechanism and API details. Cross-check your target framework version during implementation:

- [Spring Security — Servlet: Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security — Servlet: CSRF, Logging Out](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive: Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html)
- [Spring Security — Reactive: CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet: Testing Logout](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/logout.html)



