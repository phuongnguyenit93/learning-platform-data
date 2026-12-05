# Designing Protection for an MVC Application with Forms and Session Cookies

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive.  
> **Context:** A **Spring MVC (Servlet), server-rendered HTML, form login, and session cookie** application. This is an integrated practice lesson covering design, configuration, failure testing, and acceptance verification; do not confuse Servlet APIs with WebFlux.

## 1. Problem Statement and Objectives

Protect an account management application with the following endpoints:

- `GET /` and `GET /assets/**`: public pages and static assets.
- `GET /login`: renders the login form.
- `POST /login`: Spring Security verifies the password, creates a session, and redirects.
- `GET /account`: private HTML for the current user.
- `POST /account/profile`: updates the display name via form submission.
- `GET /orders/{id}`: views an order owned by the user.
- `GET /admin/reports`: accessible only to `ROLE_ADMIN`.
- `POST /logout`: terminates the session.
- Undeclared routes: denied by default.

The browser accesses `https://portal.example.test`. The backend may be deployed behind a CDN/ingress where TLS terminates before reaching Spring.

After this lesson, the learner should be able to:

1. Build a threat model, classify routes, and choose per-request protections.
2. Write a `SecurityFilterChain` using `formLogin`, `authorizeHttpRequests`, and `logout`.
3. Enable/keep CSRF for **all unsafe browser forms**; do not confuse `permitAll` with token exemption.
4. Create Thymeleaf forms with CSRF tokens integrated by Spring MVC.
5. Protect the session ID against fixation and set `Secure`, `HttpOnly`, and `SameSite` cookie flags.
6. Check not only `authenticated()`, but also data **ownership**.
7. Configure CSP, HSTS, security headers, and cache-control for private HTML.
8. Understand when CORS is or is not needed and why it does not replace CSRF.
9. Test with MockMvc, a browser, and a public reverse proxy, collecting positive and negative evidence.
10. Diagnose 403 errors, missing cookies, wrong redirects, missing HSTS, and misconfigured caching.

**Completion criteria:** Legitimate users can perform actions; other users or forged requests produce no side effects; browsers receive the proper policies; proxies/CDNs do not weaken security decisions.

## 2. Component Diagram and Trust Boundaries

```mermaid
flowchart TD
    A["Browser HTTPS\nHTML form + cookie"] --> E["CDN / TLS edge\nHost, cache, routing"]
    E --> I["Ingress\nsanitized Forwarded headers"]
    I --> S["Servlet container + Spring Security\nFilterChainProxy"]
    S --> C["CsrfFilter + session authentication\nAuthorizationFilter"]
    C --> H["Spring MVC Controller"]
    H --> V["Service: validation + object ownership"]
    V --> D[("Database")]
    S --> R["Response\nSet-Cookie, Location, CSP, HSTS"]
    R --> I
    I --> E
    E --> A
```

There are three types of data arriving from the browser (along with transport/edge headers):

| Data | Origin | Trust Level |
|---|---|---|
| Session ID cookie | Created by server, auto-sent by browser | Trusted only after session lookup and validity check |
| CSRF token field | Server/rendered form or repository | Must be verified against request/session |
| Form field, URL path, ID | Sent by client | **Untrusted** for authorization decisions |
| `Origin`/`Referer` | Browser or arbitrary client | Supplementary signal, does not replace CSRF |
| `X-Forwarded-*` | May be fabricated by proxy/client | Trusted only after trusted edge sanitization |
| `Host`/`:authority` | Request arriving at edge | Edge must enforce vhost/allowlist |

**Most important trust boundary:** A CSRF token is not proof of identity; a session cookie is not proof of user intent; a security matcher is not object-level authorization.

### 2.1. Login and Update Flow

```text
GET  /login                 -> page + CSRF token
POST /login                 -> pre-login cookie + token + credentials
Spring Security            -> authenticates; rotates session ID
302  /account              -> Set-Cookie with appropriate flags
GET  /account              -> session cookie sent by browser
POST /account/profile      -> session cookie + valid CSRF token
Service                    -> updates based on current principal
303/302 /account?updated   -> private non-cached page
POST /logout               -> session cookie + CSRF token
GET  /account after logout -> no longer authenticated
```

Exact steps (redirect status, when the session is created, cookie name) depend on the version/configuration. The test suite must verify the application's actual contract, not just trust the diagram.

## 3. Threat Model: Assets, Attacks, Controls

| Asset | Attack Scenario | Control |
|---|---|---|
| Username/password | Brute force, credential stuffing, plaintext logging | Password hashing, rate limiting, risk-based MFA, log redaction |
| Session cookie | Session fixation, cookie theft, sent over HTTP | Session ID rotation, Secure/HttpOnly/SameSite, TLS |
| Update form | Cross-site POST using cookies | `CsrfFilter`, hidden token, HTTP method checks |
| Account data | User A accesses User B's order | Ownership check in service/repository |
| Admin pages | Ordinary user opens `/admin/**` | `hasRole("ADMIN")` and business permissions |
| User-supplied HTML | XSS, script injection | Output escaping, CSP, validation |
| Account pages | Clickjacking, fake iframe | `frame-ancestors`, frame headers |
| Private HTML | CDN/shared cache mixes users | `no-store` + cache bypass |
| Redirect/OAuth URL | Spoofed Host/forwarded headers | Trusted edge, canonical URL/allowlist |
| Ingress path | Encoded path bypasses filter/matcher | StrictHttpFirewall, normalize/reject |

### 3.1. Lesson Boundaries

The configuration illustrates **Spring Boot 3.x, Spring Security 6.x, MVC/Servlet, Java 17+**. Other Spring Boot/Security versions require verifying APIs for that version; code snippets depend on the project's controllers, templates, database, and user store, and are not a complete pre-built application.

For **WebFlux/Reactive**, the APIs differ: `ServerHttpSecurity`, `SecurityWebFilterChain`, `WebSession`, and `CsrfWebFilter`. Do not copy Servlet `HttpSecurity`/`HttpSession` into WebFlux as a substitute.

## 4. Route Contract Table

| Method / path | Who can call it? | CSRF | Response/cache |
|---|---|---|---|
| `GET /` | Public | No token required | Public depending on content |
| `GET /assets/**` | Public | No | Can cache hashed assets |
| `GET /login` | Public | Not for GET; HTML needs token for POST | Avoid shared-cache if it contains a token |
| `POST /login` | Anonymous logging in | **Required** in design | `no-store` |
| `GET /account` | Authenticated | Not for GET | `private, no-store` |
| `POST /account/profile` | Authenticated | **Required** | `no-store` |
| `GET /orders/{id}` | Owner or special privilege | No | `private, no-store` |
| `GET /admin/reports` | `ROLE_ADMIN` | No | `no-store` |
| `POST /logout` | Session/browser flow | **Required** | `no-store` |
| Other routes | Undefined | Depends on method, but authorization denies | Not public by default |

Principles:

- `GET` must not cause important state changes; POST/PUT/PATCH/DELETE are unsafe and require CSRF when browsers use cookies.
- `permitAll` is strictly an **authorization** decision; it does not disable `CsrfFilter`.
- Do not use `GET /logout` just for the convenience of attaching a link.
- Do not open `/**` and hope controllers manually enforce permissions on every route.
- `authenticated()` is not sufficient for resources with an owner.

## 5. Required Dependencies

Example of a Maven application managing versions via the Spring Boot parent/BOM:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-thymeleaf</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

If distributed sessions are needed, consider Spring Session with an appropriate repository; this changes where cookie/session lifecycle is managed and requires dedicated tests. **Do not add Spring Session just to set the Secure flag.**

## 6. Configuring SecurityFilterChain for MVC

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/", "/login", "/assets/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .requestMatchers("/account/**", "/orders/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(form -> form
                .loginPage("/login")
                .loginProcessingUrl("/login")
                .defaultSuccessUrl("/account", false)
                .failureUrl("/login?error")
                .permitAll())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .permitAll())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; style-src 'self'; " +
                    "img-src 'self' data:; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "form-action 'self'; frame-ancestors 'none'"))
                .httpStrictTransportSecurity(hsts -> hsts
                    .includeSubDomains(false)
                    .preload(false)
                    .maxAgeInSeconds(86400)));

        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
```

This is a Servlet Spring Security 6.x configuration for practice; it needs to be wired to a `UserDetailsService`/authentication provider, controllers, and templates. **Do not hardcode a static password in production source code.**

### 6.1. Why Were These Choices Made?

| Decision | Reason |
|---|---|
| Public GET with explicit matchers | Prevents accidentally allowing all POSTs |
| `/admin/**` before `/account/**` | Enforces required role before fallback rules |
| `anyRequest().denyAll()` | Catches new unclassified routes |
| `formLogin` | Spring Security handles authentication and security context |
| `logout` | Session invalidated and redirects per contract |
| `sessionFixation.changeSessionId()` | Prevents session ID fixation after login |
| `csrf(defaults)` | Unsafe browser POSTs must include a token |
| CSP | Defense-in-depth against XSS/clickjacking |
| HSTS | Helps browsers remember HTTPS when requests are recognized as secure |
| Delegating PasswordEncoder | Includes algorithm identifier and supports hash migration |

### 6.2. What This Configuration Does Not Solve Yet

- It does not implement repositories, user stores, password policies, or login rate limiting.
- `authenticated()` does not automatically check order ownership.
- HSTS does not enable TLS on the public edge and does not fix trusted forwarding.
- CSP does not fix unescaped HTML output.
- Security headers do not guarantee a CDN will not cache private HTML.
- `logout` does not prove the session cookie is cleared with the right Path/Domain when a custom cookie serializer is present.

### 6.3. `permitAll` vs. `web.ignoring()`

Public assets and login still traverse the Spring Security chain when configured with `permitAll`. `web.ignoring()` bypasses the entire chain for ignored URLs, which can drop HTTP security headers and other controls. Do not use broad ignoring rules just to make static resources load faster.

### 6.4. Rule Ordering

Spring Security evaluates matchers in order within `authorizeHttpRequests`. `hasRole("ADMIN")` maps to the `ROLE_ADMIN` authority by convention; if an IAM issues `SCOPE_admin`, an adapter or specific authority check is required.

### 6.5. Do Not Disable CSRF for Login

`formLogin(...permitAll())` permits the login route during authorization, but `POST /login` is still an unsafe request and requires a CSRF token when the filter is active. **Do not add `csrf.ignoringRequestMatchers("/login")` just to avoid fixing the form.**

## 7. User Store and Passwords

A real application needs a proper authentication provider. Key principles:

- Passwords are hashed using BCrypt/Argon2 or another suitable algorithm; never store plaintext, MD5, or unstretched SHA hashes.
- Reversible encryption does not replace password hashing.
- Use a password encoder consistent with hashes stored in the DB; tune cost factors to hardware capacity.
- Never log login form bodies, passwords, reset tokens, or session IDs.
- Apply rate limiting, credential stuffing monitoring, and MFA/step-up for sensitive actions when needed.
- Login error messages should avoid leaking whether an account exists.

### 7.1. Test-Only Fixture

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@TestConfiguration
class TestUsers {
    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("fixture-password"))
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("fixture-admin-password"))
                .roles("USER", "ADMIN")
                .build());
    }
}
```

These password strings are strictly **non-secret test fixtures**. Integration tests use this user store under a test profile; production must replace it with a real identity source. Never use an in-memory fixture to manage production accounts.

## 8. Thymeleaf Login Page and CSRF

Controller:

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {
    @GetMapping("/login")
    String loginPage() {
        return "login";
    }
}
```

Template `templates/login.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Sign In</title>
  <link rel="stylesheet" th:href="@{/assets/app.css}">
</head>
<body>
  <main>
    <h1>Sign In</h1>
    <p th:if="${param.error}">Invalid username or password.</p>
    <p th:if="${param.logout}">You have been logged out.</p>
    <form method="post" th:action="@{/login}">
      <label for="username">Username</label>
      <input id="username" name="username"
             autocomplete="username" required>
      <label for="password">Password</label>
      <input id="password" type="password" name="password"
             autocomplete="current-password" required>
      <button type="submit">Sign In</button>
    </form>
  </main>
</body>
</html>
```

### 8.1. How Does the CSRF Token Appear?

When Spring MVC + Thymeleaf are properly integrated, `th:action` and `RequestDataValueProcessor` automatically inject a hidden CSRF input into `POST` forms. **Do not hardcode token values.**

Verification procedure:

1. Call `GET /login` using the full MVC context.
2. Inspect the **rendered HTML**, not just the template source.
3. Verify the hidden input has the expected name (`_csrf` in common configurations).
4. Submit `POST /login` with the same cookie/session and hidden token; login succeeds.
5. Remove the token while keeping valid credentials/session; it must be rejected by CSRF.
6. If the template engine or integration does not auto-inject the field, render the token manually per the contract.
7. Never emit both an auto-injected field and a duplicate manual field uncontrollably.

### 8.2. Render the Token Manually Only When Needed

```html
<!-- ONLY use if the form engine does NOT automatically add the field.
     Do not use alongside th:action if it already injects the CSRF hidden input. -->
<input type="hidden"
       th:name="${_csrf.parameterName}"
       th:value="${_csrf.token}">
```

In Spring Security 6, the request handler may mask tokens intended for HTML to mitigate BREACH risks; do not attempt to copy the raw token into a cookie and compare strings manually.

### 8.3. Never Send Username/Password via GET

Login forms must use POST and HTTPS. Do not put passwords in URL query parameters because they leak through browser history, proxy logs, and referrers. Also do not use GET logout, because session-invalidating side effects should not be triggerable via a simple image or link.

## 9. Display Name Update Form

### 9.1. Validated DTO

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class ProfileForm {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String value) {
        this.displayName = value;
    }
}
```

The form DTO contains only fields the user is allowed to change; it **never** accepts `userId`/`ownerId` to decide which account is modified.

### 9.2. Controller Obtains Principal from Spring Security

```java
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.*;

@Controller
class AccountController {
    private final AccountService accountService;

    AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @GetMapping("/account")
    String account(Model model, HttpServletResponse response) {
        response.setHeader("Cache-Control", "private, no-store");
        model.addAttribute("profileForm", new ProfileForm());
        return "account";
    }

    @PostMapping("/account/profile")
    String update(@Valid @ModelAttribute("profileForm") ProfileForm form,
                  BindingResult errors,
                  Authentication authentication,
                  HttpServletResponse response) {
        response.setHeader("Cache-Control", "private, no-store");

        if (errors.hasErrors()) {
            return "account";
        }

        accountService.updateDisplayName(
            authentication.getName(), form.getDisplayName());

        return "redirect:/account?updated";
    }
}
```

**Sample code scope:** `AccountService` must be implemented by the application; templates need additional model data to display the current profile or prettier validation errors. This is a security contract skeleton, not a complete buildable app.

### 9.3. Account Template

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Account</title>
  <link rel="stylesheet" th:href="@{/assets/app.css}">
</head>
<body>
<main>
  <h1>Account</h1>
  <form method="post" th:action="@{/account/profile}"
        th:object="${profileForm}">
    <label for="displayName">Display Name</label>
    <input id="displayName" type="text"
           th:field="*{displayName}" maxlength="80">
    <p th:if="${#fields.hasErrors('displayName')}"
       th:errors="*{displayName}">Invalid value</p>
    <button type="submit">Save</button>
  </form>
  <form method="post" th:action="@{/logout}">
    <button type="submit">Sign Out</button>
  </form>
</main>
</body>
</html>
```

Every POST form requires a CSRF token in the final HTML. `th:action` can inject it automatically via Spring MVC integration. The logout form must have a token; do not replace it with `<a href="/logout">` and turn off CSRF.

### 9.4. Preventing ID Tampering

Unsafe anti-pattern:

```java
// UNSAFE: client chooses the owner to modify.
accountService.updateDisplayName(
    request.getParameter("accountId"),
    request.getParameter("displayName"));
```

In the correct pattern, `authentication.getName()` is the current user verified by Spring Security. The service queries the account using the principal or a stable account ID from the identity layer, never trusting a hidden user ID in the form as proof of permission.

### 9.5. Validation Does Not Replace Output Encoding

`@Size` and `@NotBlank` validate input, but preventing XSS requires escaping on output. Thymeleaf `th:text` escapes text appropriately; never pass user-supplied strings to `th:utext` without a strict sanitization policy.

```html
<!-- Prefer rendering as plain text, never as user-supplied HTML. -->
<span th:text="${displayName}"></span>
```

CSP provides defense-in-depth, but does not replace output encoding.

## 10. Owner-Based Authorization: Preventing IDOR

`GET /orders/42` should only be accessible to users authorized for order 42, not every logged-in user.

### 10.1. Service Layer Queries by ID and Owner

```java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class OrderService {
    private final OrderRepository repo;

    OrderService(OrderRepository repo) {
        this.repo = repo;
    }

    @Transactional(readOnly = true)
    OrderView findForUser(long orderId, String username) {
        return repo.findViewByIdAndOwnerUsername(orderId, username)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

`OrderRepository` and `OrderView` are application-defined abstractions. Scoping the query with the owner condition ensures another user's data is never accidentally returned.

### 10.2. Controller Does Not Trust Owner from Request

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

@Controller
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{id}")
    String detail(@PathVariable long id,
                  Authentication authentication,
                  Model model) {
        model.addAttribute("order",
            orders.findForUser(id, authentication.getName()));
        return "order";
    }
}
```

If an admin role needs access beyond ownership, design an explicit audited service policy; never let a parameter like `isAdmin=true` from the browser grant privileges.

### 10.3. Permission Test Matrix

| Caller | Resource | Expected Result |
|---|---|---|
| Anonymous | `GET /orders/42` | Login redirect / 401 per contract |
| Alice | Alice's order | Allowed |
| Alice | Bob's order | 403/404 without leaking data |
| Bob | Bob's order | Allowed |
| Regular user | `GET /admin/reports` | 403 |
| Real admin | `GET /admin/reports` | Allowed |
| User lacking special permission | Sensitive resource | Denied even if authenticated |

Do not treat a 404 status alone as proof of ownership enforcement: verify the service query and confirm no data leaks via cache or headers.

## 11. CSRF: The Most Critical Part of a Form-Cookie App

Browsers **automatically send session cookies** on matching requests. An external site can create an HTML form that POSTs to our endpoint; if the server only checks the cookie, the request may be treated as coming from the logged-in user.

### 11.1. Forged Request Example per Threat Model

```html
<!-- Simulates a form structure from another site to understand CSRF.
     Do not use to attack services without authorization. -->
<form method="post"
      action="https://portal.example.test/account/profile">
  <input name="displayName" value="Value chosen by another party">
</form>
```

If the cookie is sent under browser policy, the request carries authentication but **lacks a valid CSRF token**. `CsrfFilter` must reject it before any update occurs.

### 11.2. Properties of the CSRF Mechanism

- Servlet Spring Security uses `CsrfFilter`.
- Safe methods like GET/HEAD/OPTIONS/TRACE normally do not require a token; **never put side effects in GET**.
- Unsafe methods POST/PUT/PATCH/DELETE require a token by default in a browser chain.
- A session-backed repository fits server-rendered MVC forms; there is no requirement to switch to a CSRF cookie.
- Spring Security may use deferred/masked tokens; verify against public interfaces rather than manually comparing raw tokens.
- A valid token does not replace an authenticated principal, role check, or owner check.

### 11.3. Is `CookieCsrfTokenRepository` Mandatory?

**No.** With Thymeleaf rendering forms on the server, the default session-based CSRF token repository is standard. A cookie repository is useful for certain SPAs where JS needs to read the token, but adds cookie/HttpOnly/request handler/BREACH contracts that must be carefully verified.

Never downgrade `HttpOnly` on the **session cookie** just so JS can read a CSRF token.

### 11.4. Login and Logout Also Need CSRF

`POST /login` and `POST /logout` are unsafe browser requests. When CSRF is enabled, both require a token per the flow. After login/session rotation or logout, old tokens may become invalid; the frontend must re-render fresh tokens for the current session.

`permitAll("/login")` does not exempt `POST /login` from token validation. Replacing logout with a GET link is not a valid solution.

### 11.5. Do Not Use SameSite or CORS to Replace CSRF

- `SameSite=Lax`/`Strict` mitigates many cross-site cookie scenarios, but does not replace a proof-of-intent token.
- `HttpOnly` prevents JS from reading the cookie, yet the browser still sends it automatically.
- `Secure` enforces HTTPS for the cookie, not update authorization logic.
- CORS restricts JS from reading cross-origin responses; an HTML form can still submit a request without reading the response.
- HSTS protects the HTTPS scheme, not authorization or token validation.

**Defense-in-depth:** HTTPS + cookie flags + CSRF + XSS defenses + authorization.

## 12. Session Lifecycle and Session Fixation

### 12.1. Rotate Session ID After Login

Session fixation is the risk of an attacker forcing a victim to use a session ID known to the attacker prior to login. Servlet Spring Security includes fixation defenses; the example enables `changeSessionId()`.

Tests need **real login/session flows**, not just MockMvc `with(user())`. Check the session ID before and after login in the test fixture, and verify the pre-login session cannot be reused as an authenticated session.

### 12.2. Session Cookie and Session Timeout

Boot Servlet example for an app published at root over HTTPS only:

```yaml
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        name: JSESSIONID
        secure: true
        http-only: true
        same-site: lax
        path: /
```

This is the **Servlet stack session cookie policy**. If using Spring Session Redis/JDBC or a custom `DefaultCookieSerializer`, verify which component actually issues the cookie to avoid conflicting configurations.

### 12.3. A Browser Cookie Does Not Mean the Server Session Is Alive

- `Max-Age`/`Expires`: how long the browser keeps the cookie.
- Server session timeout: whether the server still accepts the session.
- Logout: the server invalidates the session, not just redirecting the URL.
- A session cookie still in the browser after server expiration must trigger re-authentication.
- Verify sessions/transactions across multiple instances; sticky sessions or a shared session repository must be properly designed.

### 12.4. Logout Must Truly Invalidate the Session

Test sequence:

1. Log in via POST + CSRF, obtain session.
2. GET account is allowed.
3. POST logout + CSRF.
4. GET account again is no longer authorized.
5. Cookie clearing matches name/path/domain.
6. Browser Back/refresh does not serve fresh private data from a shared cache.
7. Old cookies/tokens cannot be reused to perform updates.

If the app uses a custom cookie name/path, simply calling `deleteCookies("JSESSIONID")` may not suffice. Cookie scope and session infrastructure must align.

### 12.5. Concurrent Sessions and Step-Up

Depending on risk, you may add concurrent session limits, log-out-all-devices, MFA, or reauthentication when changing password/email/payment settings. These features require a session registry, persistent session store, and multi-instance testing; do not assume a single DSL option is enough.

## 13. Cookie Policy Observable in the Browser

```http
Set-Cookie: JSESSIONID=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Purpose | Does Not Replace |
|---|---|---|
| `Secure` | Browser restricts cookie transmission to HTTPS | CSRF/XSS |
| `HttpOnly` | Scripts cannot read the session cookie directly | Browser auto-send |
| `SameSite=Lax` | Defense-in-depth against many cross-site requests | CSRF token |
| `SameSite=Strict` | Stricter cross-site restriction | Can break login federation |
| `SameSite=None` | Supports certain cross-site contexts, requires Secure | Third-party-cookie rules |
| `Domain` | Sets host/subdomain scope | Object authorization |
| `Path` | Sets request path scope for sending cookie | Security isolation |
| `Max-Age` | Browser lifetime | Server session expiry |

### 13.1. Prefer Host-Only Cookies When Possible

Do not set `Domain=.example.test` just so "all services share a session." One compromised subdomain increases blast radius; host-only cookies are preferable unless sharing is explicitly required.

### 13.2. The `__Host-` Prefix Is Not Magic

Browsers require `__Host-...` cookies to have `Secure`, no `Domain`, and `Path=/`. If the app is published under `/app` and requires `Path=/app`, you cannot satisfy `__Host-` simply by renaming the cookie without changing its scope.

### 13.3. Each Cookie Has a Distinct Purpose

The session cookie has `HttpOnly=true`. A CSRF cookie for an SPA may need JS read access depending on the repository, but that is a separate cookie. Never weaken session cookie attributes for frontend convenience.

## 14. HTTPS, HSTS, and TLS-Terminating Reverse Proxies

A deployment path may look like:

```text
Browser HTTPS → CDN/TLS edge → Internal HTTP :8080 → Spring MVC
```

Spring may see internal HTTP, causing redirects, secure-state cookie policies, or HSTS writers to behave unexpectedly. A trusted forwarding strategy or canonical public URL is required.

### 14.1. Configuration by Spring Boot Version

For Boot 2.2–4.1, a common option is:

```yaml
server:
  forward-headers-strategy: framework
```

When `framework` is chosen for Servlet, Spring registers `ForwardedHeaderFilter`. When `native` is chosen, servers like Tomcat use their native forwarding mechanism.

In Spring Boot 4.2, the new namespace per its documentation is `server.request.header.forwarded.strategy` with values `framework`/`web-server`/`none`; when a forwarded prefix is needed, check `use-prefix`. Do not keep both old and new properties simultaneously, and do not carry Tomcat configuration over to Reactor Netty when switching stacks.

### 14.2. Never Trust Forwarded Headers from the Internet

A client could send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Prefix: /admin
```

`ForwardedHeaderFilter` only parses metadata; **it does not authenticate the sender**. Infrastructure must:

1. Verify TLS/Host/SNI at the edge.
2. Strip/overwrite raw `Forwarded`/`X-Forwarded-*` headers from clients.
3. Block direct-origin backend access.
4. Never use raw XFF to grant privileges or determine internal admin status.
5. Maintain a trusted-hop contract across CDN/LB/ingress.
6. Test header spoofing from outside the edge.

### 14.3. HSTS and Redirects

`Strict-Transport-Security: max-age=86400` takes effect only when the browser receives it **over valid HTTPS**. HSTS applies by hostname, not by path, and does not replace the `Secure` cookie attribute. Review domains and policies carefully before enabling `includeSubDomains`/`preload`.

If HSTS is managed at the CDN/TLS edge, avoid having Spring emit a conflicting policy. If Spring owns it, requests must be recognized as HTTPS via trusted forwarding and the proper filter chain.

### 14.4. Avoid HTTPS Redirect Loops

If the public browser uses HTTPS but Spring sees internal HTTP and redirects to HTTPS, an infinite loop between ingress and backend can occur. Fix the scheme/forwarded metadata source and HTTPS enforcement ownership; do not disable HTTPS just to stop the loop.

## 15. CSP and Other Security Headers

Servlet Spring Security emits default headers such as `X-Content-Type-Options`, frame protection, and cache control on the filter chain. CSP must be tailored to frontend features.

### 15.1. Example CSP

```text
default-src 'self';
script-src 'self';
style-src 'self';
img-src 'self' data:;
object-src 'none';
base-uri 'self';
form-action 'self';
frame-ancestors 'none'
```

This is a **baseline template for Thymeleaf pages using same-origin assets**. If the application uses CDN-hosted assets, payment providers, allowed iframes, or WebSockets, open only the corresponding directives accurately; do not casually enable `unsafe-inline`/`unsafe-eval`.

### 15.2. CSP Does Not Replace Output Escaping

Every user-supplied string rendered into HTML must be escaped. Avoid `th:utext` without a proper sanitization policy. XSS can read page data and CSRF tokens even when the session cookie is HttpOnly.

### 15.3. Frame Protection

`frame-ancestors 'none'` works alongside `X-Frame-Options: DENY` when embedding is disallowed. If a trusted iframe use case exists, specify exact origins instead of removing site-wide frame protection.

### 15.4. Referrer-Policy

Especially when URLs contain reset/verification tokens, prevent token leakage via `Referer` to external origins. Configure `Referrer-Policy` via Spring Security DSL or the edge, paired with one-time tokens, short TTLs, and log redaction.

### 15.5. Security Headers Must Be Correct on the Final Response

CDNs/WAFs may add, strip, or overwrite headers, or serve error/redirect responses without reaching Spring. Test login, account, 302, 403, 404, and CDN HIT/MISS responses to see the actual policy the browser receives.

## 16. Cache-Control: Never Share-Cache Session Pages

`GET /account` is a safe method, yet it returns personalized HTML. It must never be treated as publicly cacheable.

```http
Cache-Control: private, no-store
```

- `no-store`: compliant caches must not store the request/response.
- `private`: shared caches must not store it.
- `no-cache`: allows storage while requiring revalidation; **does not replace no-store**.
- `Set-Cookie` alone does not guarantee a CDN will not cache the body.
- `Vary: Cookie` does not replace auth on a cache HIT and can cause cache key cardinality explosion.
- A CDN HIT response may **bypass Spring Security execution**.

### 16.1. Route Cache Policy

| Route | CDN Policy |
|---|---|
| `/assets/app.abc123.js` | Reasonable public TTL if hashed and immutable |
| `/` non-personalized public | Cache per contract |
| `/login`/`/logout` | Bypass if carrying state/token/session |
| `/account`/`/orders/**` | **Bypass + no-store** |
| `/csrf` or HTML containing tokens | Bypass + no-store |
| OAuth login/callback if any | Bypass |
| Private API/session/refresh | Bypass |
| Private 401/403/404 | Do not cross-cache across users |

### 16.2. Two-User Testing

```text
Alice GET /account -> Alice HTML; CDN BYPASS
Bob   GET /account -> Bob HTML;   CDN BYPASS
Alice GET /account -> Alice HTML; CDN BYPASS
Anon  GET /account -> login, no Alice/Bob data
```

If Bob sees Alice's data on a cache HIT, you must **disable shared caching, purge cached objects, and investigate the incident**—not just adjust a Spring header and leave stale cached objects behind.

## 17. CORS Is Not Required for Same-Origin Forms

Thymeleaf forms submitting to the same origin work without enabling CORS. If a separate-origin SPA/frontend exists:

- Strictly allowlist exact origins/methods/headers.
- If using credentials, configure allow-credentials and browser credentials accurately.
- Never use `Access-Control-Allow-Origin: *` on credentialed responses.
- Test OPTIONS preflight independently from POST.
- CDN responses varying by `Origin` must use an appropriate cache variant key/`Vary` header or bypass cache.

**CORS does not block all cross-site HTML form submissions**, because browsers can send requests without allowing scripts to read responses. CSRF tokens remain mandatory for browser-session unsafe requests.

### 17.1. If Adding a Bearer-Only API Later

Do not disable CSRF across all `/api/**`. Separate security chains by path/credential contract and verify the bearer-only chain **does not accept session cookie fallback**. Use a real browser session to confirm cookie-only requests are still rejected.

## 18. HTTP Firewall and Unusual Paths

Servlet Spring Security includes an `HttpFirewall`, typically `StrictHttpFirewall`, which rejects certain encoded or ambiguous request paths before matching.

Test cases on an authorized staging environment:

```text
/account/profile
//account/profile
/account/../admin
/account/%2e%2e/admin
/account%2fprofile
/account/profile;debug=true
```

Not every variant has to reach a Spring handler; proxies or containers may legitimately reject them. The safety criterion: no encoding or normalization variant may reach a protected handler while bypassing CSRF, matchers, or authorization. Never relax the firewall simply to work around broken proxy rewrites.

## 19. MockMvc: Testing Authentication, CSRF, and Authorization

To verify the full security chain, use Spring Boot test context / MockMvc auto-configuration rather than `standaloneSetup` when proving Spring Security behavior.

### 19.1. Profile and CSRF Test Example

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AccountSecurityIT {
    @Autowired MockMvc mvc;
    @MockitoBean AccountService accountService;

    @Test
    void anonymousCannotReadAccount() throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrlPattern("**/login"));
    }

    @Test
    void authenticatedPostWithoutCsrfIsForbidden()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice New"))
            .andExpect(status().isForbidden());
        verifyNoInteractions(accountService);
    }

    @Test
    void authenticatedPostWithCsrfUpdatesCurrentUser()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .param("displayName", "Alice New"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/account?updated"));

        verify(accountService)
            .updateDisplayName("alice", "Alice New");
    }

    @Test
    void ordinaryUserCannotAccessAdmin() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
```

**Version and fixture notes:** `@MockitoBean` is from Spring Framework 6.2+; older Spring Boot versions use the corresponding mechanism. Assumed templates/controllers/services must exist in the test application. This illustrates the test contract and was not built during authoring.

### 19.2. Invalid Token and Invalid Input

```java
@Test
void invalidCsrfTokenIsForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken())
            .param("displayName", "Tampered"))
        .andExpect(status().isForbidden());
}

@Test
void invalidFormDoesNotUpdate() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .param("displayName", ""))
        .andExpect(status().isOk());

    verifyNoInteractions(accountService);
}
```

This pair of tests distinguishes **CSRF** from **Bean Validation**; both produce no side effects, but at different processing layers. When validation fails, the account template must have all required render data, so test fixtures must match.

### 19.3. Logout Only via POST with Token

```java
@Test
void logoutWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/logout")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

`with(user())` creates a test authentication in MockMvc and **does not prove** real login, session fixation protection, or logout cookie lifecycle. Real integration tests submitting POST login + token are required.

### 19.4. Real Session Fixation Test

1. GET login and capture the session/token per fixture.
2. POST login with valid credentials and CSRF token.
3. Verify the authenticated redirect.
4. Verify the post-login session ID differs from the pre-login ID per `changeSessionId()`.
5. Call GET account with the new session and confirm access.
6. Confirm the pre-login session cannot be used as an authenticated session.

Never log full JSESSIONID values in test output or CI artifacts.

### 19.5. Object Ownership Integration Test

Use DB fixtures with Alice's and Bob's orders; log in as Alice and call `/orders/{aliceId}` and `/orders/{bobId}`. Verify Alice sees her own order and does not see Bob's content (403/404 per policy). Test ID enumeration and never assume `authenticated()` implies ownership.

## 20. Browser E2E: Cookie Flags, Forms, and CSP

MockMvc does not simulate full browser SameSite/Secure/HSTS/CSP behavior. Run E2E tests against the **public staging URL**.

```typescript
import { test, expect } from '@playwright/test';

const base = process.env.STAGING_PUBLIC_BASE_URL ?? '';
const username = process.env.E2E_USERNAME ?? '';
const password = process.env.E2E_PASSWORD ?? '';

test('form login creates a secure session cookie', async ({ page }) => {
  if (!base || !username || !password) {
    throw new Error('Missing staging base URL or credentials');
  }

  await page.goto(base + '/login');
  await page.getByLabel('Username').fill(username);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();

  await expect(page).toHaveURL(/\/account/);

  const cookies = await page.context().cookies(base);
  const session = cookies.find(
    c => c.name === 'JSESSIONID' || c.name === 'SESSION'
  );
  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);

  await page.goto(base + '/account');
  await expect(page.getByRole('heading', { name: 'Account' }))
      .toBeVisible();
});
```

This is a skeleton needing project-specific selectors, synthetic credentials, cookie names, and public URLs. Do not push raw passwords or JSESSIONIDs into shared browser traces.

### 20.1. Browser POST Missing CSRF

Use a real post-login session and send a POST without the token while still sending the session cookie. Expect rejection **without updating the display name**. If the frontend auto-attaches tokens, the negative test must omit the token via a controlled request without deleting the cookie (missing cookies cause an authentication error, not proof of CSRF).

### 20.2. Browser Logout

Submit the POST logout form from rendered HTML and verify the session can no longer access `/account`. Browser Back may show a cached snapshot, but new requests must not return private data under the old session.

### 20.3. Browser CSP

Verify scripts/CSS load from the expected origin without `unsafe-inline`; test rendering a display name containing HTML characters as plain text; verify the page cannot be embedded from an unauthorized origin. Do not assume `curl -I` proves the browser has remembered HSTS.

## 21. Reverse Proxy and Cookie Path with a Public Prefix

Suppose:

```text
Public:  https://portal.example.test:9443/app/account
Ingress: /app/account -> /account
Backend: http://mvc.internal:8080/account
```

An Nginx edge demo:

```nginx
server {
    listen 9443 ssl;
    server_name portal.example.test;

    # TLS certificates, default vhost deny, and network policy
    # are managed in the full production configuration.

    location /app/ {
        proxy_pass http://mvc.internal:8080/;

        proxy_set_header Host portal.example.test:9443;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 9443;
        proxy_set_header X-Forwarded-Prefix /app;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

This illustrates a **direct Internet edge**; if a CDN sits in front, `$remote_addr` is no longer the end-user IP without trusted real-IP handling. `server_name` alone does not block unknown hosts; default vhost/host validation is needed.

### 21.1. Four Things to Test Through the Edge

1. `GET /app/login` HTML form action points to `/app/login`.
2. `POST /app/account/profile` reaches the right backend route and CSRF still works.
3. `Location` after login/logout contains scheme/host/port 9443 and prefix `/app` **once**.
4. The session cookie `Path` causes the browser to send it back on `/app/**` without losing the session.

Do not simultaneously set Servlet context path `/app` and strip the prefix at the proxy unless routing is explicitly designed for it. Spring Boot 4.2 also has opt-in rules for forwarded prefixes when needed; test on the real version.

### 21.2. Cookie Path Does Not Automatically Change with Forwarded Prefix

Session serializers/containers may use their configured path and will not automatically restore `/app` simply because `X-Forwarded-Prefix` exists. Inspect browser `Set-Cookie` and returned cookies; `Path=/` may work, though its scope is broader and needs review when multiple apps share a host.

### 21.3. Header Spoofing Through the Edge

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:9443/app/login'
```

Test only against authorized staging environments. The edge must reject or overwrite forged headers; never let `Location` redirect to an attacker domain or wrong HTTPS/port/prefix.

### 21.4. Prevent Direct-Origin Bypass

A firewall/NetworkPolicy/mTLS rule must block clients outside trusted proxies from reaching the backend port. If a client bypasses the edge, it can forge `X-Forwarded-*` headers and trick the app into trusting fake metadata; framework filters do not authenticate the source.

## 22. Acceptance Test Matrix

| Layer | Positive | Negative |
|---|---|---|
| TLS/Host | HTTPS with valid certificate | Wrong Host/SNI or HTTP downgrade |
| Authentication | Login with valid credentials | Wrong password, disabled account |
| Session | Post-login session accesses account | Expired or logged-out session |
| Session fixation | ID rotates after login | ID stays fixed across login |
| CSRF | Form POST with valid token | Missing/wrong token, no side effects |
| Login CSRF | POST login with valid token | POST login without token |
| Logout | POST with valid token invalidates | GET/no-token logout blocked per policy |
| Authorization | User views own order | User views someone else's order |
| Role | Admin accesses reports | Regular user accesses reports |
| Validation | Valid display name | Empty/too long |
| XSS | Displayed info is escaped | HTML-like input is not interpreted |
| CSP | Same-origin assets load properly | Inline scripts/iframes blocked |
| HSTS | Public HTTPS receives policy | Spoofed proto metadata does not control policy |
| Cookie | Secure/HttpOnly/SameSite/Path correct | Browser does not send cookie out of scope |
| CORS | Same-origin forms work | Unknown origins cannot read credentialed APIs |
| Cache | Static assets cached appropriately | Alice/Bob private HTML does not leak |
| Proxy | Redirects use public host/port/prefix | Spoofed forwarding headers rejected |
| Firewall | Canonical paths | Encoded paths do not bypass matchers |
| Observability | Controlled correlation ID present | Logs contain no raw secrets |

Do not mark a test passing solely based on a 403 status code; verify the rejecting layer and absence of side effects. For caching, test both **HIT and MISS** with two real sessions.

## 23. Integrated Practice Scenario

A team deploys:

```text
Public:  https://portal.example.test:9443/app
Backend: http://mvc.internal:8080
Form:    login, profile update, logout
Cookie:  JSESSIONID
CDN:     static assets and some GETs
```

The team makes mistakes:

1. Disables CSRF because some POST requests returned 403.
2. Sets cookie `secure=false` because the backend runs HTTP.
3. Opens `Domain=.example.test` company-wide.
4. Allows all `/orders/**` with just `authenticated()`, no owner check.
5. Caches all GETs at the CDN with a 300-second TTL.
6. Forwards `X-Forwarded-Host` from Internet requests as trusted data.
7. Uses `unsafe-inline` in CSP "so the UI isn't blocked".
8. Implements logout via a GET link.

### 23.1. Learner Assignment

Propose one fix and at least one test for each risk: CSRF, cookie Secure/Domain, owner authorization, shared cache, forwarding spoof, CSP, and logout.

### 23.2. Solution Outline

- Re-enable CSRF, ensure hidden tokens appear in rendered HTML, and test with a real session for missing/invalid/valid tokens.
- Set `Secure=true` because traffic is browser-facing HTTPS; an internal HTTP hop does not justify weakening cookie protection.
- Keep host-only cookies unless there is a reviewed, legitimate sharing contract.
- Query orders by `id + owner` in the service layer.
- Configure CDN bypass for private/login/CSRF/OAuth HTML, emit `no-store`, and purge previously mis-cached objects.
- Strip/overwrite forwarded headers at the trusted edge and block direct backend access.
- Replace inline JS with same-origin files or reviewed CSP nonces/hashes; avoid blanket `unsafe-inline`.
- Use POST logout with a token, invalidate the session, and verify post-logout requests fail.
- Verify `https://portal.example.test:9443/app/...` redirects, cookie Path, and form actions through a real browser.

**Conclusion:** A 403 error behind a proxy must not be "fixed" by removing `CsrfFilter`. Investigate whether the browser has the cookie, the token, the right URL, the right filter chain, and trusted forwarding.

## 24. Grading Rubric

| Category | Weight | Passing Criteria |
|---|---:|---|
| Threat model and route matrix | 10% | Accurate classification of browser forms, sessions, owner/admin |
| SecurityFilterChain | 15% | Login/logout, role rules, default deny |
| CSRF + form rendering | 15% | Valid token in forms, missing/invalid blocked |
| Session + cookie | 15% | Rotation, invalidation, Secure/HttpOnly/SameSite |
| Object authorization | 15% | Alice cannot read/modify Bob's data |
| Headers/CSP/cache | 10% | Appropriate CSP, HSTS, and no-store |
| Proxy/deployment trust | 10% | Accurate public URLs, spoofing/direct bypass blocked |
| Testing and evidence | 10% | MockMvc/browser/edge positive and negative coverage |
| **Total** | **100%** | No critical vulnerabilities left open |

Critical failure conditions: disabling CSRF for browser cookie endpoints, non-Secure public session cookies on production HTTPS, caching leaking data across users, bypassed owner checks, or client-spoofed Host/proto causing abnormal redirects.

## 25. Pre-Merge Checklist

- [ ] Enumerated all public, authenticated, admin, and owner-bound routes.
- [ ] SecurityFilterChain uses default `denyAll` or a reviewed fallback.
- [ ] `permitAll` is not confused with a CSRF exemption.
- [ ] Form login POST goes through the Spring Security authentication manager.
- [ ] Password hashing, log redaction, and rate limiting are appropriate.
- [ ] Thymeleaf renders CSRF fields in final HTML, not just in template source.
- [ ] POST login/profile/logout requests missing or carrying invalid CSRF tokens are rejected.
- [ ] CSRF negative tests run with a valid session and verify no side effects.
- [ ] Session ID rotates after login per fixation policy.
- [ ] Logout invalidates the session; old sessions lose access.
- [ ] Auth cookies have Secure/HttpOnly/SameSite/Domain/Path matching the public URL.
- [ ] HttpOnly is not weakened on the session cookie to read CSRF.
- [ ] Client-supplied account IDs are never used instead of the principal.
- [ ] Owner checks are enforced in the service/repository layer.
- [ ] Regular users cannot access admin routes.
- [ ] Validation and output escaping are tested with user-like input.
- [ ] CSP contains no unreviewed `unsafe-inline`/`unsafe-eval`.
- [ ] Frame protections, nosniff, and Referrer-Policy match policy.
- [ ] HSTS has clear ownership and is only remembered over valid HTTPS.
- [ ] CORS is enabled only when needed, with no wildcard credentials.
- [ ] Private HTML/session/CSRF/OAuth responses use `no-store` and CDN bypass.
- [ ] Static assets use appropriate caching and versioning.
- [ ] Proxies strip/overwrite raw Forwarded/X-Forwarded-* headers from the Internet.
- [ ] Backend has no direct-origin bypass.
- [ ] Redirects/form actions/cookie Path match the public prefix and port.
- [ ] HTTP firewall is not relaxed just to work around broken rewrites.
- [ ] MockMvc tests cover anonymous/role/owner/CSRF/session behavior.
- [ ] Browser E2E tests cover login, cookie flags, forms, and logout.
- [ ] CDN tests verify two users/tenants across cache HIT/MISS.
- [ ] Logs contain no passwords, raw cookies/JSESSIONID, CSRF tokens, or JWTs.
- [ ] Changes to Spring Boot/security, ingress, CDN, or host/port/prefix trigger the regression suite.

## 26. References

Always verify against the exact Spring Boot/Spring Security version in use:

1. [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): SecurityFilterChain, filters.
2. [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matchers/default-deny.
3. [Spring Security — Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html): login flow.
4. [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout/invalidation.
5. [Spring Security — CSRF Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): repository, token, rendering.
6. [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): fixation, sessions.
7. [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, HSTS, cache headers.
8. [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `csrf()`, `user()`.
9. [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `server.servlet.session.cookie.*`.
10. [Thymeleaf + Spring](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html): form binding and `th:action`.
11. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
12. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
13. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
14. [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
15. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): browser cookie policy.
16. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private, no-store, shared cache.
17. [Playwright — Browser Testing](https://playwright.dev/docs/intro): browser E2E.

**Remember:** For **form-rendered MVC applications using session cookies**, security requires multiple layers working together: **form login, CSRF tokens, session fixation defense, Secure/HttpOnly/SameSite cookies, user/owner authorization, CSP/HSTS, cache bypass, and a trusted reverse proxy**. MockMvc tests filters/controllers, the browser tests cookies/HTML/CSP, and E2E through the CDN tests the deployment path. If a layer is not tested along its real execution path, valid Java configuration alone is not enough to declare it secure.
