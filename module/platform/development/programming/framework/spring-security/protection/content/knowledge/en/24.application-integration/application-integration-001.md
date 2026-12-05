# Server-Side Rendered Applications and Forms with Session Cookies

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Describe the **server-side rendering (SSR)** flow: the browser sends a GET request, the server renders HTML and a form, the user submits a POST request, and the server validates the session and CSRF token before updating data.
- Distinguish between a **cookie containing the session ID**, **authentication information stored on the server**, and a **CSRF token actively sent by the client**.
- Design a **form login → protected page access → form submission → Post/Redirect/Get → logout** flow in a way that aligns with HTTP and Spring Security.
- Integrate **CSRF, session fixation, SameSite, HttpOnly, Secure, security headers, CSP, and HSTS** protections without breaking the user experience.
- Build a **Spring MVC/Servlet + Thymeleaf** example and a **Spring WebFlux/Reactive + view template** variant with clear API differences.
- Analyze real-world deployment factors such as **reverse proxies, HTTPS termination, context paths, multiple nodes, multiple tabs, expired forms, and re-authentication**.
- Write `MockMvc`, `WebTestClient`, and browser tests to detect missing/invalid tokens, lost sessions, GET requests with side effects, and cookie misconfigurations.
- Recognize the responsibility boundaries among **Spring Security**, the view layer, the browser, the reverse proxy, the database, and business logic code.

## 1. What Is the SSR with Forms and Session Cookies Model?

In a **server-side rendered** application, page HTML is generated on the server before being sent to the browser. The user interacts with forms in the HTML, and a new request is sent to the server to process the data.

Consider a profile management application:

1. The user visits `GET /login`.
2. The server returns HTML containing username/password fields and a **CSRF token** for the form.
3. The browser sends `POST /login` containing credentials and the CSRF token.
4. After authentication, Spring Security manages the **SecurityContext** and session according to configuration; the browser receives a cookie containing the session identifier.
5. The user opens `GET /account/settings`; the browser **automatically sends the session cookie** to the target host if cookie policy permits.
6. The server looks up the session, performs authentication/authorization, and renders settings HTML with a **valid CSRF token**.
7. The user submits `POST /account/settings` containing the data and the CSRF token.
8. `CsrfFilter` checks the token; the security chain also handles authentication/authorization; the controller updates the data.
9. The server returns a redirect, and the browser sends a GET request for the result page — the **Post/Redirect/Get (PRG)** pattern.
10. The user submits `POST /logout` with a CSRF token to end the authenticated session.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Spring Security
    participant V as Controller + View
    participant D as Service + Database

    U->>B: Open /login
    B->>S: GET /login
    S->>V: Display form and CSRF token
    V-->>B: Login HTML
    U->>B: Enter username/password
    B->>S: POST /login + CSRF token
    S->>S: Validate CSRF and credentials
    S-->>B: Redirect + session cookie
    B->>S: GET /account/settings + session cookie
    S->>V: Allow reading user page
    V-->>B: Form HTML with CSRF token
    U->>B: Submit changes
    B->>S: POST /account/settings + cookie + token
    S->>S: Validate CSRF and access permissions
    S->>V: Allow processing request
    V->>D: Validate and save
    D-->>V: Result
    V-->>B: 303/302 redirect per implementation
    B->>S: GET /account/settings + cookie
    S->>V: Render updated info
    V-->>B: Result HTML
~~~

**Key takeaway:** The browser only needs to know the **session ID**; it does not need to hold the entire `SecurityContext` or server-side session storage details. However, precisely because the browser automatically sends cookies on in-scope requests, **CSRF** becomes an essential protection layer for state-changing forms.

This lesson integrates the defense layers of the **SPRING_SECURITY_HTTP_PROTECTION** module: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for both **Servlet** and **Reactive**. This is a classic architecture where layers must work **together**, rather than using one layer as a substitute for another.

## 2. Distinguishing Three Values in an Authenticated Form

Suppose the browser sends the following request:

~~~http
POST /account/settings HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SID_A
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=FORM_TOKEN_A
~~~

There are three concepts to keep separate:

| Component | What is it used for? | Who sends it? | Where is it verified? |
|---|---|---|---|
| **Session ID** `SID_A` | Look up an existing session, locate user context and session data | The browser **attaches the cookie automatically** when conditions are met | Servlet container/session infrastructure, Spring Security |
| **Authentication info in session** | Identify Alice's identity and authorities | Usually stored/managed server-side, **not a form field** | Spring Security authentication/authorization |
| **CSRF token** `FORM_TOKEN_A` | Prove the request carries a context-issued anti-forgery value | HTML form or JavaScript **actively sends it** | CSRF repository, request handler, and filter |

**Never use the session ID as a CSRF token.** The session ID is a highly sensitive credential; rendering it into a hidden field increases the risk of exposure and session hijacking. The CSRF token is generated and validated **independently** according to policy.

**Never use a CSRF token as access authorization.** A request with a valid token but no authenticated session or missing authority can still be rejected. Conversely, a request with an authenticated session cookie but a missing CSRF token must still be blocked if the HTTP method/endpoint falls within the protected scope.

### 2.1. An HttpOnly Cookie Does Not Prevent CSRF on Its Own

A cookie might be issued as follows:

~~~http
Set-Cookie: JSESSIONID=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `HttpOnly`: Prevents ordinary JavaScript from reading the cookie via `document.cookie`.
- `Secure`: Only sends the cookie over an appropriate secure connection, typically HTTPS.
- `SameSite=Lax`: Restricts many cross-site requests from carrying cookies, though exceptions remain such as top-level GET navigations and same-site cross-origin requests.
- `Path`: Limits the path scope for sending the cookie; not a strong security boundary between applications on the same host.

The browser **can still automatically attach an HttpOnly cookie** to eligible requests. Therefore, session-based POST requests still require a CSRF token under the threat model.

### 2.2. Same-Site Is Not Necessarily Same-Origin

Two pages `https://app.example.com` and `https://blog.example.com` can be **same-site yet different origins**. If a less-trusted subdomain is compromised, the browser may still send the app's cookie to the app host under the SameSite policy when a request originates from the blog. A properly session-bound CSRF token helps block a form POST lacking a valid token from another origin.

The Same-Origin Policy restricts scripts on the blog from reading the app's DOM/responses, but **not every request is prevented from being sent**. Do not use `SameSite=Strict` as a reason to disable CSRF for a form-based SSR application.

## 3. HTTP Methods in SSR and Forms Must Follow Proper Semantics

A form workflow should cleanly separate methods:

| Request | Purpose | Mutates data? | Default CSRF? |
|---|---|---|---|
| `GET /login` | Display the login form | No | No token required for GET |
| `POST /login` | Authenticate credentials, establish session | Potentially | **Token required** |
| `GET /account/settings` | Render the settings page | No | No token required for GET |
| `POST /account/settings` | Save settings | Yes | **Token required** |
| `GET /account/delete/confirm` | Display deletion confirmation page | No | No token required for GET |
| `POST /account/delete` | Delete account per policy | Yes | **Token required** |
| `GET /logout` | May display logout confirmation page | Must not directly log out under a safe design | No token required for GET |
| `POST /logout` | Perform logout | Yes | **Token required** |

By default, Spring Security ignores CSRF for **`GET`, `HEAD`, `OPTIONS`, and `TRACE`**; methods such as `POST`, `PUT`, `PATCH`, and `DELETE` are checked. Consequently, GET **must be strictly read-only**.

**Unsafe** example:

~~~html
<!-- Avoid: GET /logout can be triggered by browsers/crawlers/link previews -->
<a href="/logout?doIt=true">Log out now</a>
~~~

If the server intentionally performs logout on GET, a simple navigation can trigger logout CSRF; a `SameSite=Lax` cookie may still be sent on a cross-site top-level GET. Use a POST form with a CSRF token instead.

## 4. Servlet: Spring Classes Involved in SSR Forms

In the **Spring MVC + Spring Security Servlet** model, a request passes through multiple components:

~~~mermaid
flowchart TD
    A[Browser sends request + cookie] --> B[Servlet Filter Chain]
    B --> C[Spring Security FilterChainProxy]
    C --> D[Matching SecurityFilterChain]
    D --> E[Session and SecurityContext]
    E --> F[CsrfFilter on unsafe requests]
    F --> G[Authentication and Authorization]
    G --> H[DispatcherServlet / Controller]
    H --> I[Service / Database]
    I --> J[View resolver and Thymeleaf]
    J --> K[HTML / Redirect to browser]
~~~

This diagram is **simplified by function**; the exact filter order depends on the Spring Security version and configuration, and not every request passes through every step as a fixed linear pipeline. `LogoutFilter` or the form-login authentication filter can handle a request before it ever reaches a controller.

Key components to know:

| Component | Role |
|---|---|
| `SecurityFilterChain` | Set of filters and policies for a request scope |
| `HttpSession` | Stores session data via the Servlet container/session store |
| `SecurityContext` | Represents authentication in the request and the configured repository |
| `UsernamePasswordAuthenticationFilter` | Handles form POST login in a typical form-login configuration |
| `CsrfFilter` | Blocks unsafe requests with a missing or invalid CSRF token |
| `HttpSessionCsrfTokenRepository` | Stores/loads the expected CSRF token in `HttpSession` |
| `CsrfTokenRequestHandler` | Issues/resolves the token in the request, supporting appropriate token representations |
| `AuthorizationFilter` | Enforces authorization rules from `authorizeHttpRequests` |
| `LogoutFilter` | Processes logout requests by matcher without requiring a custom POST controller |
| `DispatcherServlet` and `@Controller` | Routes GET requests to render views and POST requests to business logic |
| Thymeleaf | Renders HTML; when properly integrated, can embed the CSRF token into forms |

A Spring Security application does not always store authentication in a session in one single fixed way. This lesson assumes **SSR + form login + session cookie**, the standard stateful session model.

## 5. Spring MVC/Servlet Integration Example

### 5.1. Expected Project Components

A sample project can use Spring Boot/Spring MVC with appropriate dependencies:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-validation    (if using Bean Validation)
spring-security-test              (test scope)
spring-boot-starter-test          (test scope)
~~~

This list is illustrative rather than a complete build file. With modern Spring Security versions, choose a compatible Spring Boot dependency BOM instead of manually mixing arbitrary versions. A `UserDetailsService`/authentication provider or real authentication mechanism is required; do not use hardcoded demo accounts in production.

### 5.2. SecurityFilterChain: Form Login and Preserving CSRF

Example configuration with a **custom login page**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletWebSecurityConfig {

    @Bean
    SecurityFilterChain webSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    "/css/**", "/js/**", "/images/**", "/login", "/error"
                ).permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(login -> login
                .loginPage("/login")
                .loginProcessingUrl("/login")
                .defaultSuccessUrl("/account/settings", false)
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .permitAll()
            )
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Explanation:**

- `GET /login` **must be provided by the application** once `loginPage("/login")` is configured.
- `POST /login` is handled by Spring Security according to `loginProcessingUrl`. Do not write your own POST controller on the same URL and authenticate a second time.
- `requestMatchers("/login").permitAll()` allows unauthenticated users to view the form; it **does not mean POST login is exempt from CSRF**.
- `POST /logout` is handled by Spring Security when valid. Do not implement `@PostMapping("/logout")` yourself just to call `session.invalidate()`.
- `csrf(Customizer.withDefaults())` preserves CSRF protection; Spring Security web usually enables it by default, and this line makes the requirement explicit.
- This configuration is written for a **stateful application using browser cookies**; do not copy a bearer-only API snippet containing `csrf.disable()` here.

### 5.3. GET Controller to Display the Login Page

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {

    @GetMapping("/login")
    String login() {
        return "auth/login"; // templates/auth/login.html
    }
}
~~~

The controller above **only renders the view**. The form posts to the URL handled by Spring Security. If the server uses a context path, build URLs appropriately instead of hardcoding root-relative strings.

### 5.4. Thymeleaf Login Template with CSRF Token

~~~html
<!-- templates/auth/login.html -->
<!doctype html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Sign In</title>
</head>
<body>
  <h1>Sign In</h1>

  <p th:if="${param.error}">Invalid login credentials.</p>
  <p th:if="${param.logout}">You have been logged out.</p>

  <form action="/login" method="post">
    <label for="username">Username</label>
    <input id="username" name="username"
           autocomplete="username" required>

    <label for="password">Password</label>
    <input id="password" type="password" name="password"
           autocomplete="current-password" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">

    <button type="submit">Sign In</button>
  </form>
</body>
</html>
~~~

When Spring Security and MVC/Thymeleaf are properly integrated, the `_csrf` request attribute can supply the form field name and token accepted by the server. The rendered HTML form value may be an **XOR-masked token**; do not assert exact string equality between the HTML value and the raw internal token as a strict rule.

**Never hardcode tokens**, never use `JSESSIONID` as the `_csrf` value, and never put passwords or CSRF tokens into URLs.

Thymeleaf integration note: When using `th:action` or the request data value processor mechanism, Spring can **automatically add a hidden CSRF field** to the form. The example above uses a static `action` and explicitly renders the field for clarity; when switching to `th:action="@{/login}"`, inspect the final rendered HTML and **avoid duplicate token fields**. Static URLs also need review if the application is deployed under a context path.

### 5.5. Protected Page and Settings Form

Illustrative controller:

~~~java
import java.security.Principal;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
class AccountSettingsController {

    private final PreferencesService preferences;

    AccountSettingsController(PreferencesService preferences) {
        this.preferences = preferences;
    }

    @GetMapping("/account/settings")
    String settings(Model model, Principal principal) {
        String theme = preferences.readTheme(principal.getName());
        model.addAttribute("theme", theme);
        return "account/settings";
    }

    @PostMapping("/account/settings")
    String save(@RequestParam String theme,
                Principal principal,
                RedirectAttributes redirect) {

        if (!Set.of("light", "dark").contains(theme)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid theme");
        }

        preferences.updateTheme(principal.getName(), theme);
        redirect.addFlashAttribute("notice", "Settings saved.");
        return "redirect:/account/settings";
    }
}
~~~

Here `PreferencesService` is an **application service that must be implemented** to read/write the database, enforce resource-level authorization, and handle transactions. The controller only demonstrates HTTP mapping, input validation, and the PRG pattern; it does not imply that every system can simply take the Principal name and skip access checks in the service layer.

View template:

~~~html
<!-- templates/account/settings.html -->
<!doctype html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Account Settings</title>
</head>
<body>
  <h1>Settings</h1>
  <p th:if="${notice}" th:text="${notice}"></p>

  <form action="/account/settings" method="post">
    <label for="theme">Theme</label>
    <select id="theme" name="theme">
      <option value="light" th:selected="${theme == 'light'}">Light</option>
      <option value="dark" th:selected="${theme == 'dark'}">Dark</option>
    </select>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Save</button>
  </form>

  <form action="/logout" method="post">
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Log Out</button>
  </form>
</body>
</html>
~~~

**Both forms can share the CSRF token from the current request/session** if the repository/handler allows it. There is no requirement to invent a separate CSRF token for each business field. When the session changes due to login, logout, or timeout, previously issued tokens can become invalid.

### 5.6. Why Must Saving and Logout Use POST?

A GET link may open a confirmation page; it must not directly trigger a **business state change**. With the design above:

- `GET /account/settings` only reads data and renders HTML.
- `POST /account/settings` performs the write and must pass CSRF validation.
- `POST /logout` changes authentication state and is protected.
- `GET /logout`, if supported as a confirmation page, **must not be treated as already logged out**.

If an application customizes the logout matcher to accept GET, it may inadvertently open a **logout CSRF** vector. Never switch to GET logout just to "reduce missing-token errors."

## 6. Post/Redirect/Get (PRG) and Resubmission Safety

### 6.1. What Is PRG?

When a POST update succeeds, instead of returning the result page directly, the server can return a redirect:

~~~http
POST /account/settings HTTP/1.1
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=VALID_TOKEN
~~~

~~~http
HTTP/1.1 302 Found
Location: /account/settings
~~~

The browser then sends a GET request:

~~~http
GET /account/settings HTTP/1.1
Cookie: JSESSIONID=SESSION_A
~~~

PRG allows the user to press Refresh on the result page **without automatically resubmitting the previous POST**. Redirects from Spring MVC controllers in this example use the framework's standard mechanism; where clearer HTTP semantics are desired, `303 See Other` specifies that the client should use GET when following a redirect from a potentially state-changing request.

**Do not confuse PRG with CSRF:** PRG helps reduce accidental resubmission; **CSRF tokens** block forged cross-site requests. PRG also **does not replace an idempotency key** for transactions that must prevent duplicate processing.

### 6.2. Flash Attributes and Session

`RedirectAttributes.addFlashAttribute` typically stores messages in a **FlashMap** mechanism suitable for display after a redirect. Never use it as a secure vault or to store passwords/access tokens. Flash messages may rely on the session or framework-managed request mechanisms, so consider session sizing when operating across multiple nodes.

If a user opens multiple tabs, concurrent operations or other redirects can affect flash message display; do not use flash attributes to store critical business state.

### 6.3. Expired Tokens in Long-Lived Forms

A tab might open a form at time `T1`, and then the user logs out, logs back in, or hits a session timeout at time `T2`. When the old form is submitted, it may carry a token **no longer valid for the new session**, causing the server to return `403`.

This can be **correct** security behavior. The UI should explain the situation clearly and let the user reload the form or obtain a fresh token through a safe flow; **never disable CSRF** just so stale forms can still be submitted.

## 7. Session Lifecycle: Login, Identity Upgrade, and Logout

### 7.1. A Pre-Login Session May Still Exist

A Spring Security application may create an **anonymous/pre-authentication session** to store a CSRF token or data supporting login. Therefore, the presence of `JSESSIONID` before login **does not mean** the user is authenticated.

Typical login flow:

1. The browser sends GET for the login page; the server issues a form token if needed.
2. The browser sends POST with credentials + CSRF token.
3. Spring Security validates CSRF and performs authentication.
4. Upon successful authentication, **session fixation protection** may rotate the session ID to prevent an attacker from fixing a pre-login session ID.
5. Any pre-login CSRF token may be cleared; the page rendered after login may receive a fresh token.
6. The browser uses the active session cookie for subsequent requests.

Distinguish **rotating the session ID** from **rotating the CSRF token**: these are two separate mechanisms. Spring Security includes components that manage CSRF tokens during authentication/logout, and you should not write custom code copying the session ID into a hidden field to "sync" them.

### 7.2. Proper Logout

Spring Security Servlet provides logout handlers to clear the authentication/security context and typically invalidate `HttpSession` according to appropriate default configuration.

When receiving `POST /logout` with a CSRF token:

~~~http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SID_A
Content-Type: application/x-www-form-urlencoded

_csrf=TOKEN_A
~~~

The application validates the token before executing logout. The response may redirect to `/login?logout`. After logout, the previously authenticated session must no longer grant access to protected resources. **Merely seeing a redirect is not enough to prove logout cleared state**: you must verify the session itself.

If the application uses **remember-me**, a custom session store, OAuth2/OIDC, access/refresh tokens, or single sign-on, local logout **does not automatically revoke all tokens or Identity Provider sessions**. Logout design must explicitly account for those scopes.

### 7.3. Two Tabs, One Cookie Jar

Multiple tabs in the same browser profile usually **share session cookies**. When tab A logs out, tab B may still display stale HTML, but a POST request from tab B using the old session/token will be rejected or require re-authentication.

Do not use two tabs in the same browser context to simulate **two independent sessions** when testing CSRF token binding. Use two separate browser profiles/contexts or two independent cookie jars.

### 7.4. Session Timeout and Impact Verification

When a session times out, a POST request from an old page may return `403` because the expected token no longer exists, or redirect/`401` depending on authentication policy. Do not try to "let all old POSTs through" for convenience. A sounder design:

- Use clear timeouts and notify users when a form has gone stale.
- Allow reloading the form after signing in again.
- For long forms, consider a protected **draft** saving mechanism rather than trying to reuse expired session IDs or CSRF tokens.
- Verify that the server causes no side effects before detecting an invalid token or invalid session.

## 8. Session Cookies: Setting Attributes Correctly

### 8.1. Cookie Attributes and Responsibility Boundaries

| Attribute | Role | Notes |
|---|---|---|
| `Secure` | Sends cookie only over an appropriate secure transport | Requires HTTPS in production; proxy TLS termination must be configured properly |
| `HttpOnly` | Prevents ordinary scripts from reading the session ID directly | Does not stop the browser from attaching cookies automatically; same-origin XSS can still call APIs |
| `SameSite=Strict` | Strongly restricts cross-site requests from carrying cookies | May affect navigation from emails/SSO; does not block same-site subdomains |
| `SameSite=Lax` | Balances navigation usability and restricts many cross-site POSTs | Still typically sends cookies on cross-site top-level GETs; GET must remain read-only |
| `SameSite=None; Secure` | Allows cookies in many cross-site contexts | Browsers may block third-party cookies; separate CSRF protection is still needed |
| No `Domain` | Host-only cookie, not sent to all subdomains | A subdomain can still trigger requests **to the app host** |
| `Path` | Path scope for sending the cookie | Not an authorization boundary between apps on the same host |
| `Max-Age`/`Expires` | Browser-side cookie lifetime | Does not replace server-side session expiration |
| `__Host-` prefix | Requires Secure, Path=/, and no Domain in supporting browsers | Can narrow cookie-scope attacks if infrastructure supports this cookie name |

A reference header:

~~~http
Set-Cookie: JSESSIONID=random-opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

**Do not treat SameSite as a replacement for CSRF tokens.** *Same-site cross-origin* requests from less-trusted subdomains can still carry cookies. Login CSRF can also establish a new session without needing an already-authenticated cookie.

### 8.2. Servlet Cookie Configuration in Spring Boot

For a Spring Boot/Servlet application and a version supporting these properties:

~~~yaml
# application.yml — example when browsers access the app over HTTPS
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
  forward-headers-strategy: framework
~~~

`server.forward-headers-strategy` is only an example **when the app runs behind a trusted reverse proxy** that properly forwards headers. If deployed directly without a proxy, do not copy this setting blindly. Restrict trust to headers from managed proxies so clients cannot spoof scheme or host.

If using **Spring Session** or a custom cookie serializer, cookies may be issued by that layer instead of the standard Servlet container. In that case, configure attributes on the **component that actually issues the cookie**. Always inspect the final `Set-Cookie` header in browser responses.

### 8.3. Caution When Enabling Strict or None

- `Strict` reduces cross-site cookie transmission in many cases, but can cause links to private pages from external emails or websites to appear unauthenticated on the initial navigation.
- `Lax` is often a better fit for inbound navigation flows, yet does not prevent side effects on GET or protect against all same-site requests.
- `None; Secure` requires careful evaluation for genuine cross-site integrations such as iframes, cross-site frontends, or form POST callbacks. Browsers may still block third-party cookies even when `None` is set.
- OAuth2/OIDC callbacks use `state`/PKCE/nonce per protocol; they do not replace CSRF tokens for post-login business POST forms.

## 9. HTTP Security Headers, CSP, and HSTS in SSR Applications

SSR does not eliminate XSS risk by itself. An unescaped database value injected into HTML can execute as script right inside the application's origin; that script can read the CSRF token from a form and send same-origin requests.

### 9.1. Output Encoding at the Template Layer

When rendering user input as **plain text**:

~~~html
<p th:text="${displayName}">Username</p>
~~~

Use `th:text` to escape according to HTML text context. Never use `th:utext` on untrusted data unless a trusted **allowlist HTML sanitizer** has been applied and rich HTML is genuinely required.

In frontend JavaScript:

~~~javascript
// Display text from API/model:
document.querySelector("#status").textContent = serverMessage;

// Do not do this with untrusted input:
// document.querySelector("#status").innerHTML = serverMessage;
~~~

CSRF tokens block many forged requests from external origins, **but do not distinguish** legitimate scripts from XSS executing **within the same origin**.

### 9.2. CSP as an Additional Defense Layer

An application using only same-origin JavaScript can start with an example CSP policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

This is a **starting guideline**, not an optimal CSP for every frontend. `script-src 'self'` may not be strong enough if the origin can serve untrusted scripts. A stricter policy can use nonces/hashes and proper script governance.

In Spring Security Servlet, you can add:

~~~java
// Place inside HttpSecurity configuration before .build():
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; " +
            "script-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "frame-ancestors 'none'")));
~~~

If the application uses inline scripts, this policy may block them. Do not resolve this by hastily adding `'unsafe-inline'`; instead, consider moving scripts to managed files or using properly scoped nonces/hashes.

**CSP does not replace output encoding/HTML sanitization.** Nor does CSP generate CSRF tokens.

### 9.3. HSTS and HTTPS

**HSTS** is the `Strict-Transport-Security` response header instructing browsers to remember an HTTPS-only policy for a host and duration. In Spring Security, the HSTS header is typically managed on appropriate HTTPS responses, but achieving consistent protection requires:

- Real, working HTTPS with valid certificates;
- Properly configured reverse proxy/forwarded headers;
- Avoiding accidental HTTP redirect loops;
- Verifying the app issues `Secure` cookies appropriately;
- Considering `includeSubDomains` and `preload` only when **every** subdomain in scope meets long-term HTTPS requirements.

HSTS does not stop a forged POST over HTTPS that carries a cookie. It addresses transport/downgrade risks, **not business request validity**.

### 9.4. Clickjacking and Frame Embedding

Sensitive form pages can be embedded inside another website's iframe if framing policies are permissive. Use CSP `frame-ancestors` and, where appropriate, `X-Frame-Options` to restrict framing and mitigate clickjacking.

This is **not** a CSRF token. An attacker can make a browser submit a form in many ways without embedding an iframe. Keep both framing policies and the CSRF layer.

## 10. WebFlux/Reactive: SSR Still Uses WebSession and Forms

Spring WebFlux can render HTML through a view engine and handle forms similarly, but uses **`SecurityWebFilterChain`**, `ServerHttpSecurity`, and **reactive** types.

### 10.1. Mapping Between Servlet and WebFlux

| Role | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Session-based token repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Session API | `HttpSession` | `WebSession` |
| HTTP exchange | `HttpServletRequest` / `HttpServletResponse` | `ServerWebExchange` |
| Form controller | `@Controller` returning view name | `@Controller` returning `Mono<Rendering>` or `Mono<String>` |
| Testing | `MockMvc` | `WebTestClient` |
| Session cookie | Typically `JSESSIONID` | Often `SESSION` or a resolver-configured name |

**What stays the same:** The browser sends cookies according to SameSite/Domain/Path/Secure; forms require a CSRF token when submitting write actions; cookie names do not prove request legitimacy.

### 10.2. Reactive SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveSsrSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/css/**", "/js/**", "/login").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(form -> form.loginPage("/login"))
            .logout(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

The application requires a **`ReactiveUserDetailsService`** or suitable provider to authenticate users; this example does not create users automatically.

**Distinction from Servlet:** Do not use `HttpSessionCsrfTokenRepository` or `HttpSecurity` in a WebFlux application. With `WebSession`, CSRF tokens and context are managed reactively, and you should not make blocking calls directly inside reactive handlers for database work.

### 10.3. Reactive Controller Rendering a Login Form with Token

In WebFlux configurations using `CsrfWebFilter`, a `Mono<CsrfToken>` can be placed in an exchange attribute. The controller retrieves the token and passes it to the model:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveLoginPageController {

    @GetMapping("/login")
    Mono<Rendering> login(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
            exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("auth/login")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This example assumes the exchange has passed through the security web filter and the token attribute is supplied according to the active version/integration. Subscribing to `Mono<CsrfToken>` resolves the token for view rendering; other integrations may populate the model token automatically.

The HTML form can essentially remain the same:

~~~html
<form action="/login" method="post">
  <input name="username" required>
  <input name="password" type="password" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Sign In</button>
</form>
~~~

When using a template engine in WebFlux, ensure it is configured compatibly with the reactive stack. With a custom login page, the app provides GET login; Spring Security still handles POST form login on the configured endpoint.

### 10.4. WebFlux Controller for Settings Form and PRG

Assume `ReactivePreferencesService` has:

~~~java
interface ReactivePreferencesService {
    Mono<String> readTheme(String username);
    Mono<Void> updateTheme(String username, String theme);
}
~~~

This is a **hypothetical service**, which must be implemented with a non-blocking storage layer or an appropriate reactive architecture. Controller:

~~~java
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.security.web.server.csrf.CsrfToken;

import reactor.core.publisher.Mono;

@Controller
class ReactiveSettingsController {

    private final ReactivePreferencesService preferences;

    ReactiveSettingsController(ReactivePreferencesService preferences) {
        this.preferences = preferences;
    }

    @GetMapping("/account/settings")
    Mono<Rendering> settings(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
            exchange.getAttribute(CsrfToken.class.getName());

        return Mono.zip(exchange.getPrincipal(), csrf)
            .flatMap(values -> preferences
                .readTheme(values.getT1().getName())
                .map(theme -> Rendering.view("account/settings")
                    .modelAttribute("theme", theme)
                    .modelAttribute("_csrf", values.getT2())
                    .build()));
    }

    @PostMapping("/account/settings")
    Mono<String> save(@RequestParam String theme,
                      ServerWebExchange exchange) {
        if (!Set.of("light", "dark").contains(theme)) {
            return Mono.error(new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid theme"));
        }

        return exchange.getPrincipal()
            .flatMap(p -> preferences.updateTheme(p.getName(), theme))
            .thenReturn("redirect:/account/settings");
    }
}
~~~

Meaning:

- GET **reads** the theme and renders the form with a token.
- POST **writes** after the CSRF web filter has processed the request; do not write manual token-comparison logic in the controller.
- A view name like `redirect:/...` enables the PRG pattern when supported by the configured view resolver.
- If the backing service uses blocking JDBC, never run blocking calls directly on the event loop; choose a reactive driver or isolate blocking workloads appropriately.
- Authorization and resource-ownership checks are still needed in the service, rather than trusting a client-supplied username.

### 10.5. WebSession Cookie Configuration

When using `CookieWebSessionIdResolver` and a Spring Framework version supporting initializers:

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

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));

        return resolver;
    }
}
~~~

If the application uses **Spring Session**, a custom resolver, or different auto-configuration, the actual cookie issuer may differ. Observe the final response headers rather than assuming this bean always takes precedence.

### 10.6. Does Reactive Logout Differ from Servlet?

In WebFlux, the default logout handler may clear the security context and CSRF information per configuration, yet **you should not automatically assume the entire `WebSession` is always invalidated just like typical Servlet behavior**.

If policy requires destroying the `WebSession`, configure an appropriate handler such as `WebSessionServerLogoutHandler` alongside the security context handler in the logout spec for your version. Always verify the primary requirement: **after logout, the old session is no longer treated as authenticated on protected routes**.

The logout form still uses POST and a CSRF token:

~~~html
<form action="/logout" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log Out</button>
</form>
~~~

## 11. Deploying Behind a Reverse Proxy and Across Multiple Instances

### 11.1. HTTPS Termination and Secure Cookies

An application may run internally over HTTP behind a reverse proxy while browsers only connect to `https://app.example.com`:

~~~text
Browser --HTTPS--> Reverse Proxy --Internal HTTP--> Spring Boot
~~~

If the application misunderstands the request scheme/host, it may produce:

- Cookies missing `Secure` or having incorrect attributes;
- Redirects to `http://...` instead of `https://...`;
- Absolute URLs with wrong host/port/context path;
- Login redirect loops;
- OAuth2/OIDC callbacks with mismatched redirect URIs.

The fix is to configure a **trusted proxy** that sends proper forwarded headers, have Spring Boot/Framework process them within allowed boundaries, and verify the browser-facing responses. Never trust spoofed forwarded headers directly from the public Internet.

### 11.2. Multi-Node Applications and Session Stores

A session created on instance A while the next request lands on instance B can cause lost sessions or tokens:

~~~mermaid
flowchart LR
    B[Browser holding JSESSIONID] --> L[Load Balancer]
    L --> A[Node A]
    L --> C[Node B]
    A --> S[(Session Store)]
    C --> S
~~~

There are two common deployment approaches:

- **Sticky sessions:** The load balancer tries to route requests for a session to the same node; this has limitations during node failover/scaling.
- **Shared session store:** Use a distributed mechanism such as Spring Session with an appropriate store, consistent expiration/serialization, and cross-node cookie handling.

If CSRF tokens are stored in `HttpSession`/`WebSession` while nodes use inconsistent session stores, POSTs may randomly fail with `403`. Inspect **session resolution, store replication, deployment rollovers, and cookie scope** instead of disabling CSRF.

### 11.3. Context Path and Form Action URLs

For an app deployed at `/portal`, a form with `action="/account/settings"` can submit to the host root **instead of** `/portal/account/settings`.

Thymeleaf can generate context-path-aware URLs:

~~~html
<form th:action="@{/account/settings}" method="post">
  <select name="theme">
    <option value="light">Light</option>
    <option value="dark">Dark</option>
  </select>
  <button type="submit">Save</button>
</form>
~~~

With proper Spring MVC/Thymeleaf configuration, `th:action` lets the integration's request data value processor automatically inject the hidden CSRF field. **Inspect the rendered HTML**; if another template already adds a manual `_csrf` field, do not duplicate it.

### 11.4. CORS and Same-Origin SSR

A traditional SSR application usually serves HTML and receives forms from the **same origin**. Broad credentialed CORS is typically unnecessary for forms to work.

If a cross-origin frontend/iframe/SPA is integrated, clarify:

- Are the two hosts same-site yet different origins?
- Do cookie `SameSite`/`Domain` settings allow the browser to send the cookie in that context?
- Does CORS allow JavaScript to read responses and send required headers?
- Does the endpoint require a valid session-bound CSRF token?
- Which origins are truly trusted? Are less-trusted subdomains permitted?

CORS does not replace CSRF. Plain HTML forms on another website **can submit POST requests without needing to read the response**, so never rely on "CORS blocks external sites" as a reason to skip CSRF.

## 12. Testing Servlet with MockMvc: Read Pages, Write Forms, and CSRF

An SSR test suite must verify more than a controller returning HTTP 200. It must confirm that **security filters are actually active**, forms include tokens, requests missing or tampering with tokens are blocked, and valid-token forms execute actions according to user permissions.

### 12.1. Minimum Functional Matrix

| ID | Scenario | Request | Expected Result to Verify |
|---|---|---|---|
| **SSR-01** | Unauthenticated visitor opens account page | `GET /account/settings` without session | Redirected to login/entry point per policy; no data exposed |
| **SSR-02** | Visitor opens login page | `GET /login` | HTML form contains a valid CSRF token |
| **SSR-03** | Login missing CSRF | `POST /login` with credentials, no token | Blocked; no authenticated session created |
| **SSR-04** | Login with token | `POST /login` with credentials and token | Reaches authentication; succeeds/fails based on credentials |
| **SSR-05** | User views settings | `GET /account/settings` with valid session | Returns expected view and **writes no data** |
| **SSR-06** | User saves with valid token | `POST /account/settings` + cookie + token | Passes CSRF, validates, and updates; PRG redirect |
| **SSR-07** | User saves missing token | `POST /account/settings` + cookie, no token | Rejected, **no side effects** |
| **SSR-08** | User saves with invalid token | `POST /account/settings` + cookie, altered token | Rejected, data unchanged |
| **SSR-09** | Session B token sent in session A | POST + cookie A + token B | Rejected with session-bound synchronizer token |
| **SSR-10** | User logs out without token | `POST /logout`, no token | Blocked, not logged out |
| **SSR-11** | User logs out with token | `POST /logout` + token | Logged out; old session is no longer authenticated |
| **SSR-12** | Long-open form across timeout/re-login | POST with old token | Handled per session/token policy; no unintended action |
| **SSR-13** | State-changing GET link sent | `GET /account/settings?theme=dark` | Theme **does not** change |
| **SSR-14** | Browser link from another site | Top-level GET and cross-site form POST | Cookies follow SameSite; POST missing token blocked if credential sent |
| **SSR-15** | App behind proxy / multi-node | Login → GET form → POST on another node | Cookie, session, and CSRF token stay consistent |

### 12.2. MockMvc: Checking Login Page and Unauthenticated Requests

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SsrPageServletTests {

    @Autowired MockMvc mvc;

    @Test
    void loginPageContainsCsrfField() throws Exception {
        mvc.perform(get("/login"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("name=\"_csrf\"")));
    }

    @Test
    void accountPageRequiresAuthentication() throws Exception {
        mvc.perform(get("/account/settings"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

This example assumes the custom login page, Thymeleaf template, and `SecurityFilterChain` are configured as in Section 5. `name="_csrf"` is the common default; if a repository or request handler renames the field, adjust the assertion accordingly.

**Limitation:** Checking that HTML contains the field name does not prove the token value is valid. For deeper integration coverage, extract the CSRF token value from the HTML and submit it using the **same session**.

### 12.3. MockMvc: Valid, Missing, and Invalid Tokens

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SsrFormServletTests {

    @Autowired MockMvc mvc;

    @Test
    void validCsrfTokenAllowsPostRedirectGet() throws Exception {
        mvc.perform(post("/account/settings")
                .with(user("alice"))
                .with(csrf())
                .param("theme", "dark"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/account/settings"));
    }

    @Test
    void missingCsrfTokenIsRejected() throws Exception {
        mvc.perform(post("/account/settings")
                .with(user("alice"))
                .param("theme", "dark"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfTokenIsRejected() throws Exception {
        mvc.perform(post("/account/settings")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("theme", "dark"))
            .andExpect(status().isForbidden());
    }
}
~~~

`with(user("alice"))` sets up **mock authentication** so unauthenticated errors are not confused with CSRF failures. `with(csrf())` is a test helper for tokens and **does not exercise the real GET HTML → browser reading token → sending real cookie flow**. Tests must have matching endpoints/services and isolated fixture data.

### 12.4. Verifying Zero Side Effects in Negative Cases

A POST missing a token that returns `403` yet still modifies the database is still a security bug. After every negative test, verify:

~~~text
Before:
    theme(Alice) = "light"

Send POST /account/settings under Alice's session, missing CSRF token.

Response:
    403 per test policy.

After:
    theme(Alice) is still "light"
    no SettingsChanged event emitted
    no business transaction committed
~~~

You can use a test database, fake service, or event recorder to assert this. `@SpringBootTest`/MockMvc does not generate these business assertions automatically. When tests run in parallel, each test needs independent data and must not rely on test method execution order.

### 12.5. Realistic Session and Token Tests

A stronger integration test should:

1. GET `/login`, extract the token and any pre-authentication cookie created.
2. POST `/login` with the same cookie, token, and valid test credentials.
3. Follow the redirect, capture the post-login session cookie, and GET `/account/settings`.
4. Extract the **new** CSRF token from the rendered form; the token may be masked.
5. POST the data with the session cookie and new token.
6. Repeat POST attempts with missing/invalid tokens and verify data remains unchanged.
7. Log out with a valid token; send a request using the old cookie and confirm the session is no longer authenticated.

Within a `MockMvc` test, you can use `MockHttpSession` or appropriate cookie/session APIs to preserve state across steps. To measure exact **browser cookie behavior** and SameSite rules, use real browser automation instead of expecting MockMvc helpers to simulate everything.

## 13. Testing WebFlux with WebTestClient

For the Reactive application in Section 10, the filter chain can be tested using `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class SsrReactiveFormTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void validTokenAllowsPostAndRedirect() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/account/settings")
            .body(BodyInserters.fromFormData("theme", "dark"))
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void missingTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/account/settings")
            .body(BodyInserters.fromFormData("theme", "dark"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void wrongTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/account/settings")
            .header("X-CSRF-TOKEN", "invalid-token")
            .body(BodyInserters.fromFormData("theme", "dark"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This test assumes the `POST /account/settings` handler returns a redirect on successful update, has a valid service/fixture, and uses a CSRF request handler accepting the `X-CSRF-TOKEN` header. When using a custom cookie repository or request handler, test with the exact configured header name.

`mutateWith(mockUser("alice"))` and `mutateWith(csrf())` test the CSRF web filter, **but do not prove that the WebSession cookie is issued or rotated properly in a browser**. E2E tests or HTTP integration tests preserving real cookies are still required for that step.

### 13.1. Testing Reactive Logout

Design dedicated test cases for:

- `POST /logout` while logged in without CSRF → must not log out.
- `POST /logout` while logged in with a valid token → clears security context per configuration.
- GET a protected resource using the **pre-logout session cookie** → access is denied once logout is complete.
- If policy requires **invalidating the entire WebSession**, explicitly assert WebSession state after logout; configure an additional handler if needed.

Never claim logout is complete solely because the API returned an HTTP redirect.

## 14. End-to-End Testing in a Real Browser

### 14.1. Standard Scenario

In an authorized test environment, run through:

1. Open `GET /login` in a **fresh browser context**.
2. Inspect the rendered HTML: CSRF field name, token, `action`, `method`, and URL including the correct context path.
3. Log in with a test account. Inspect `JSESSIONID` or the actual session cookie, including `HttpOnly`, `Secure`, `SameSite`, `Domain`/`Path`.
4. Follow the redirect to the authenticated page. Verify server-side `SecurityContext` or an endpoint displaying current identity; do not read the session ID directly with JavaScript.
5. GET the theme settings form, submit a valid POST, and confirm **PRG**: the browser redirects to GET and the theme is updated.
6. Repeat a POST with the **token removed** while keeping the session cookie; it must be blocked by CSRF and leave data unchanged.
7. Repeat a POST with an **altered token**; it must be blocked likewise.
8. Open browser context B to create another session, and try using token B with cookie A; it must be rejected when the token repository is session-bound.
9. Log out via POST with a valid token, retry the old cookie, and confirm no authenticated session remains.
10. Keep a form open across logout/login or session timeout, then submit; ensure a safe response and clear recovery path.

### 14.2. SameSite/CORS Scenario

For a multi-origin setup, configure dedicated test websites:

~~~text
https://app.example.test          SSR application
https://blog.example.test         Cross-origin yet potentially same-site
https://outside.other.test        Cross-site
~~~

Verify in **Network DevTools**:

- Do requests from `blog` to `app` send the session cookie? SameSite Strict/Lax can still send cookies on same-site requests.
- Does a cross-site top-level GET send a `Lax` cookie? If so, GET must cause no side effects.
- Does a cross-site form POST send a cookie depending on policy? If a cookie is present, the server must block requests lacking a token.
- A CORS error stems from preflight or response-reading restrictions, **and does not prove** the CSRF filter rejected the POST.
- When running over `https://...`, do `Secure` cookies and forwarded headers behave properly?

These hostnames are **test fixtures**; they require appropriate DNS/hosts, TLS certificates, and mappings. Never test exploits that affect production data.

### 14.3. Diagnostic Information to Collect

| Observation | Diagnostic Value |
|---|---|
| HTTP method/path | GET vs. POST, and whether the URL includes the right context path |
| Status/redirect target | Blocked at login, CSRF, authorization, or validation |
| `Set-Cookie` attributes | Whether the session cookie is issued properly |
| `Cookie` header on POST | Whether the browser automatically attaches the session cookie |
| Hidden CSRF field/header | Presence and field/header name, **never log raw token values** |
| Authentication principal/authorities | Correct user and permissions per policy |
| Session store/node | Whether the request resolved the right session/token |
| Database before/after | Whether a missing/invalid token caused any side effect |
| CSP/HSTS/response headers | Whether browser protections are actually emitted rather than only configured on paper |
| CORS preflight | Whether an OPTIONS request occurred and whether the actual POST reached the server |

## 15. Diagnosing Common Conflicts

| Symptom | Likely Cause | How to Check/Fix |
|---|---|---|
| `GET /login` renders, but `POST /login` returns `403` | Form missing token, wrong/mismatched-session token | Inspect rendered HTML, `_csrf` field, and session cookie between GET and POST |
| First POST after login returns `403` | Pre-login CSRF token was cleared/rotated; SPA still holds old token | Fetch fresh token after login; in SSR, GETting the new page usually renders a new token |
| Form POST returns `404` after deploying under `/portal` | `action="/..."` drops the context path | Generate URLs via template engine; check target URL in Network DevTools |
| POST has a token yet still returns `403` | Missing authority, wrong raw/masked format, or different security chain | Separate CSRF from authorization; inspect request handler |
| Login cookie is not sent | `Secure`, `SameSite`, `Domain`, `Path`, browser policy, or proxy | Inspect `Set-Cookie` and `Cookie` headers in browser |
| Redirect from HTTPS back to HTTP | Misconfigured proxy TLS termination/forwarded headers | Fix trusted proxy and Spring forwarding configuration |
| Login redirect loop | Session cookie missing or not sent, authentication not saved | Check session store, proxy, cookie, and `SecurityContextRepository` |
| Intermittent errors when scaling multiple nodes | Session/token lives only on node A, node B lacks it | Check shared store/sticky sessions and serializer compatibility |
| GET URL modifies data without a token | GET is in the default safe methods list | Move action to a protected POST/PUT/PATCH/DELETE |
| CORS blocked when submitting from another origin | Multi-origin form/API integration violates policy | Distinguish CORS/SameSite/CSRF; do not open wildcard credentialed CORS |
| `GET /logout` does not automatically log out | GET can only show a confirmation page when CSRF is enabled | Use a POST form with a token |
| Logout redirects, yet old cookie still works | Session/auth context not cleared, remember-me, or different WebSession policy | Test protected endpoints after logout and inspect handlers |
| CSP blocks inline scripts in production | `script-src` policy disallows inline snippets | Move scripts to managed sources or use appropriate nonces/hashes |
| Multi-tab page submits stale token | Login/logout/session timeout happened in another tab | Prompt user to reload form and fetch token for new session |
| `MockMvc` `with(csrf())` passes, yet browser fails | Broken real template/URL/cookie integration | Test GET form → preserve session → POST in a real browser |

### 15.1. Distinguishing HTTP Errors

- `401 Unauthorized` typically indicates missing/failed authentication in an API, though traditional form login may return a **redirect** instead.
- `403 Forbidden` can stem from either **CSRF token** rejection or **authorization** denial; status code alone is insufficient to tell them apart.
- `400 Bad Request` can result from validation errors, parsers, or mismatched method/body.
- A CORS error in the browser can happen before the actual POST request is sent, or prevent JavaScript from reading the response.
- `5xx` indicates a server error; never use a catch-all handler that swallows a security exception and proceeds to write data.

When logging, **never log raw session IDs, access tokens, or CSRF tokens**. Only log method, URL, matched chain, token presence, field/header name, exception class, and authorization outcome.

## 16. Implementation Checklist for Form-and-Cookie SSR Applications

| Item | Verification Question |
|---|---|
| SSR HTML | Does GET only read and render forms, with user data properly escaped for its context? |
| Form method | Do all write actions use POST/PUT/PATCH/DELETE, with zero side-effecting GETs? |
| CSRF | Do login, logout, profile updates, and other unsafe requests validate a legitimate token? |
| Token rendering | Does the hidden field/header use the right name, with no hardcoding and never the session ID? |
| Session cookie | Are `Secure`, `HttpOnly`, `SameSite`, and `Path`/`Domain` properly configured? |
| Session lifecycle | Are session fixation protection, timeouts, and invalidation/logout properly enforced? |
| Authentication | Is the login processing URL handled by the security filter with a valid user provider? |
| Authorization | Are both routes and individual business records protected by access checks? |
| PRG | Do successful POSTs redirect so refreshing does not resubmit the POST? |
| Input | Is server-side validation enforced without trusting client hidden fields or disabled inputs? |
| XSS | Are template auto-escaping, safe DOM sinks, and an appropriate CSP in place? |
| HTTPS/HSTS | Are HTTPS and reverse proxy forwarding correct, and is the `Secure` cookie actually emitted? |
| CORS | Have you avoided enabling broad credentialed CORS just for same-origin forms? |
| HTTP firewall | Have you avoided disabling request-path/method protections just to "fix" broken URLs? |
| Multi-node | Do you have a session store/affinity strategy and failover/scaling support? |
| Testing | Do tests cover positive flows plus missing/invalid CSRF, cross-session tokens, logout, and zero side effects? |

## 17. Self-Assessment Questions

**Question 1.** Why do server-rendered forms using session cookies typically need a CSRF token even when the cookie is marked `HttpOnly`?

**Answer:** `HttpOnly` prevents ordinary JavaScript from reading the cookie, yet the browser still automatically attaches the cookie whenever an eligible request is triggered. A CSRF token is a value actively sent by legitimate clients so the server can distinguish real submissions from forged requests that do not know the token.

**Question 2.** In an MVC + Thymeleaf app, should you write a POST `/login` controller to process username/password?

**Answer:** With `formLogin()` and `loginProcessingUrl("/login")`, Spring Security's form-login filter handles the POST. The application only needs to provide **GET `/login`** when using a custom login page. Do not create a competing POST controller unless you have a specialized custom authentication design.

**Question 3.** A form opened before logging in is later submitted via POST and returns `403`. Is this necessarily a framework security bug?

**Answer:** No. Old tokens or sessions can become invalid after authentication, logout, or timeout. Tokens should be issued for the new session with UX that reloads the form, rather than disabling CSRF.

**Question 4.** PRG already reduces duplicate POST submissions on Refresh; why is a CSRF token still necessary?

**Answer:** PRG is a navigation pattern to reduce accidental resubmission. It does not prevent another website from triggering a POST that carries the session cookie. A CSRF token protects request legitimacy.

**Question 5.** In WebFlux, can you use `HttpSessionCsrfTokenRepository` just as in MVC?

**Answer:** No. WebFlux uses Reactive mechanisms such as `WebSessionServerCsrfTokenRepository` and `CsrfWebFilter`; the APIs and filter names differ from Servlet, even though the cookie and form threats remain the same.

**Question 6.** An app runs behind an HTTPS reverse proxy, yet login redirects point to `http://...`. What could cause this?

**Answer:** The app may not be recognizing the original scheme/host from forwarded headers, or the proxy may be misconfigured. Check trusted proxy settings, forwarding strategy, TLS termination, and actual URL rendering.

**Question 7.** An application has CSP, HSTS, SameSite cookies, and CSRF. Why is output encoding in Thymeleaf still required?

**Answer:** If untrusted data renders as script in the same origin, XSS can read/use the CSRF token and submit authenticated requests within the session. CSP is a supporting layer, not a replacement for output encoding/sanitization.

**Question 8.** Why do `MockMvc` tests using `with(user())` and `with(csrf())` fail to prove that `SameSite` session cookies work properly?

**Answer:** Those helpers mock the principal and token at the server test layer without executing browser cookie storage or cross-site policy algorithms. Real browser tests over HTTPS and separate test origins are needed for that.

## Conclusion

A **server-side rendered application with HTML forms and session cookies** is a natural fit for Spring Security, provided the boundaries are designed correctly. The browser **automatically sends the session cookie**, Spring Security uses the session to manage the authentication context, and forms **actively submit a CSRF token** to protect state-changing requests such as login, data updates, and logout. Those actions use POST (or another appropriate write method), whereas GET remains strictly read-only.

In **Servlet/Spring MVC**, the core components include `HttpSecurity`, `SecurityFilterChain`, `HttpSession`, `CsrfFilter`, `@Controller`, and Thymeleaf. In **Reactive/WebFlux**, their counterparts are `ServerHttpSecurity`, `SecurityWebFilterChain`, `WebSession`, `CsrfWebFilter`, and view/reactive controllers. **PRG** makes form-saving workflows smoother without replacing CSRF; **SameSite/HttpOnly/Secure, CSP, and HSTS** add cookie, script, and transport layers rather than validating requests in place of tokens.

Before going to production, verify **real cookies, real forms, real tokens, real session lifecycles, and real reverse proxies**; test helpers like `MockMvc` and `WebTestClient` are valuable, yet cannot replace browser E2E verification. This forms the foundation for integrating HTTP defense layers consistently across the **SPRING_SECURITY_HTTP_PROTECTION** module.

## References

- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens, form handling, repositories, login/logout.
- [Spring Security — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html): form login configuration and custom login pages.
- [Spring Security — Handling Logouts (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout handlers and POST with CSRF mechanism.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): Reactive CSRF web filter and repository.
- [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): logout and WebSession/security context handling.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, HSTS, and browser protection headers.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, Secure, HttpOnly, and cookie scope.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens and defense-in-depth.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding and untrusted data handling.
