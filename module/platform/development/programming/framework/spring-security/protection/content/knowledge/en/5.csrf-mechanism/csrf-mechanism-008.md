# Protecting Login and Logout Requests

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Explain why **login** and **logout** are operations requiring CSRF protection, even though login can occur before a user has an authenticated session.
- Analyze **login CSRF** (forcing a browser to log into an attacker-controlled account) and **logout CSRF** (forcing a user out of their active session), along with the practical impact of each.
- Understand default behavior for `POST /login`, `POST /logout`, and `GET /logout` in Spring Security when CSRF is enabled; distinguish a **logout confirmation page** from the actual logout action.
- Build login/logout forms properly, transmit tokens via hidden fields or headers, and use standard mechanisms of Spring Security **Servlet** and **Reactive/WebFlux**.
- Describe how CSRF tokens can be cleared or rotated after authentication, logout, and session changes; design flows to **re-acquire tokens** for server-rendered pages and SPAs.
- Test requests with missing/invalid CSRF tokens, successful login/logout, stale sessions, and security conflicts when deploying behind multiple filter chains or reverse proxies.
- Distinguish application session logout from **access/refresh token revocation**, Identity Provider sessions, and OAuth2/OIDC flows.

## 1. Why Are Login and Logout Within CSRF Scope?

When discussing CSRF, many immediately think of money transfers or email changes. However, **logging in also establishes a new security state**, and **logging out alters the current session state**. Therefore, both must be treated as impactful operations, typically performed via **HTTP POST accompanied by a CSRF token**.

For example, an application `https://app.example.com` uses form login and a session cookie:

~~~http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

username=alice&password=secret
~~~

The request does not necessarily carry an authenticated session cookie: this step **creates the login context**. If the server accepts POSTs from any page without checking CSRF, an external website can deliberately submit credentials of **an account owned by the attacker** to that endpoint.

For logout:

~~~http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=session-of-alice
~~~

The browser can automatically attach the session cookie to the request if cookie policies permit. If the server does not verify the legitimate origin of the request, the user can be **forced to log out** merely by opening a malicious page.

> **Principle:** CSRF validates the legitimacy of **requests that change security state**. An endpoint is not inherently safe simply because it does not transfer money, and a user not yet being logged in does not mean a login POST needs no CSRF check.

In the **SPRING_SECURITY_HTTP_PROTECTION** module, protecting login/logout is part of HTTP/browser defense alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Spring Security provides mechanisms for both **Servlet** and **Reactive**; the implementer's responsibility is routing login/logout flows through the proper chain and supplying CSRF tokens correctly.

## 2. Login CSRF: Forcing a Victim to Log Into an Attacker-Controlled Account

### 2.1. Progression of a Login CSRF Attack

Suppose an attacker holds an `attacker-account` in a shopping system. They want the victim to use that account's session and inadvertently save browsing history, search queries, or personal details where the attacker can view them.

If the login endpoint lacks CSRF checking, the attacker's page can build a form:

~~~html
<!-- Attack scenario illustration: do not use in production systems. -->
<form id="forced-login" method="post"
      action="https://shop.example.com/login">
  <input type="hidden" name="username" value="attacker-account">
  <input type="hidden" name="password" value="attacker-controlled-password">
</form>
<script>
  document.getElementById("forced-login").submit();
</script>
~~~

If the browser sends the request and the application processes the login, the server can create or replace the authentication context and return a session cookie tied to the attacker's account. The victim continues interacting with the website believing they are in their own account.

~~~mermaid
sequenceDiagram
    actor U as Victim
    participant B as Browser
    participant X as Attacker Page
    participant S as Target Application

    U->>B: Open attacker-controlled page
    B->>X: Load HTML
    X-->>B: Form POST /login with attacker's credentials
    B->>S: POST /login
    alt Login lacks CSRF protection
        S->>S: Authenticate attacker account
        S-->>B: Login response/session cookie per policy
        U->>S: Continue operating under attacker's account
    else Login requires valid CSRF token
        S-->>B: Reject request missing/invalid token
    end
~~~

**Outcome to understand accurately:** Login CSRF generally **does not directly grant the attacker access to log into the victim's account**. The danger is causing the victim to interact inside the **attacker's account**, leaking user-entered data, linking the wrong accounts, or distorting workflows.

Specific impacts depend on product design. For instance:

- Browsing history, searches, and content get saved under the attacker's account.
- The user inadvertently enters an address, documents, or personal data into an account they do not own.
- An **account-linking** feature trusts an inappropriate login context, causing confusion or unintended linking.
- The app shows a logged-in state while the user does not recognize the active identity.

### 2.2. Why Does Login CSRF Still Matter Without an Existing Login Session?

This differs from profile-modifying CSRF. In login CSRF, **the POST request itself can be the request that establishes an authenticated session**. Thus the attacker does not necessarily need the browser to automatically send an already-existing auth cookie.

A `SameSite=Lax` cookie may exclude existing cookies from a cross-site POST, yet that **does not by itself stop the server from processing a login POST and issuing a new session cookie**, if browser and navigation context allow. Observe actual cookie policies and real browser behavior rather than concluding from a single attribute.

For defense, a legitimate login page can issue a **CSRF token for an unauthenticated session** (anonymous/pre-authentication session). When the user POSTs credentials, the server verifies the token **before authenticating**. The token cannot wait until after login to take effect; waiting until login succeeds misses the exact request needing protection.

### 2.3. A Valid Login Request

The `GET /login` page provides the token:

~~~html
<form action="/login" method="post">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username" required>

  <label for="password">Password</label>
  <input id="password" name="password" type="password"
         autocomplete="current-password" required>

  <input type="hidden" name="_csrf" value="CSRF_TOKEN_FROM_APPLICATION">
  <button type="submit">Log in</button>
</form>
~~~

`CSRF_TOKEN_FROM_APPLICATION` is a placeholder symbol; in practice it must be a token issued by Spring Security and embedded into the form. **A CSRF token is not a password** and **does not replace credential verification**. A request with a valid CSRF token yet wrong username/password must still fail authentication.

## 3. Logout CSRF: Forcing a User Out of Their Session

### 3.1. Consequences of Logout CSRF

An attacker can lure a victim into visiting a URL that triggers logout. If the application lets `GET /logout` **execute logout immediately**, a simple navigation can cause impact.

~~~html
<!-- External page can cause browser to navigate to this URL. -->
<a href="https://app.example.com/logout">
  View promotional offer
</a>
~~~

If logout is triggered via GET, the browser may send cookies on certain top-level navigations even when cookies use `SameSite=Lax`. That is one reason never to use GET for side-effecting operations.

With a POST logout endpoint lacking CSRF checks, an attacker can attempt to auto-submit a form. Whether it succeeds depends on cookies, `SameSite`, cross-origin/cross-site context, and server configuration.

Logout CSRF typically causes **session interruption**, loss of unsaved form data, poor user experience, or forcing the user through another authentication flow. It can also be paired with UI spoofing to trick users into re-entering credentials on an untrusted site. Never skip protection merely because the damage seems smaller than a money transfer.

### 3.2. POST Logout with Token: Recommended Approach

~~~html
<form action="/logout" method="post">
  <input type="hidden" name="_csrf" value="CSRF_TOKEN_FROM_APPLICATION">
  <button type="submit">Log out</button>
</form>
~~~

Desired behavior:

1. The browser receives a form containing a real token from the application.
2. When the user clicks **Log out**, the browser sends `POST /logout` with the session cookie if eligible **and** the `_csrf` value.
3. Spring Security verifies CSRF before proceeding with logout.
4. If the token is valid, logout handlers clean up the corresponding state.
5. After logout, tokens tied to the old context are generally no longer accepted.

Do not use an `<a href="/logout">` link and modify the server so **GET automatically logs out**. If a link-like appearance is desired, style a button inside a POST form, or have JavaScript submit a POST form carrying the token. If a user disables JavaScript, a pure HTML POST form still works.

## 4. Default Spring Security Behavior When CSRF Is Enabled

In standard web configurations based on form login, Spring Security enables CSRF protection by default. Requests using state-changing methods like `POST` usually require a token; methods considered safe like `GET` normally do not undergo token checks. That imposes a design requirement: **never use GET to change state**.

| URL + Method | Typical Role | With CSRF Enabled and Standard Form Login/Logout Config |
|---|---|---|
| `GET /login` | Display login page | Allows viewing the form and receiving a token; if using a custom login page, the app must render it |
| `POST /login` | Submit username/password to authenticate | **Requires CSRF token** before processing login |
| `GET /logout` | Logout confirmation page in default supported config | **Does not log out immediately**; provides a confirmation UI that can submit a POST with token |
| `POST /logout` | Perform logout | **Requires CSRF token**, then executes logout if valid |
| `GET /profile` | Read info | Does not require CSRF by default; still requires access checks |
| `POST /profile` | Modify info | Requires CSRF if within protection scope |

**Critical distinction:** Spring Security **may respond to `GET /logout` with a confirmation page**. That **does not mean** it allows GET to log out. Only when the user confirms via a **POST with token** is logout executed under the default flow.

If CSRF is disabled or a custom logout matcher accepts GET, this behavior can change: GET may directly trigger logout. Never infer from an endpoint's name that GET is protected; inspect the actual configuration.

### 4.1. Why Doesn't `permitAll()` Bypass CSRF Checks?

A login page must be accessible to unauthenticated users, so configurations typically permit `/login`. However, **authorization** and **CSRF** are two distinct mechanisms:

- `permitAll()` lets a request pass **authorization** checks without requiring a logged-in user.
- `CsrfFilter` or `CsrfWebFilter` can still require a token on the corresponding POST.

In other words, **POST login can be both permitted for anonymous users and required to carry a valid CSRF token**. There is no contradiction here.

## 5. Login/Logout Configuration and UI for Servlet

### 5.1. Preserving Defaults with Form Login

In Spring Security Servlet, common components include:

- `UsernamePasswordAuthenticationFilter`: processes form login matching the configured URL.
- `CsrfFilter`: enforces CSRF validation on login/logout POSTs and protected unsafe requests.
- `LogoutFilter`: handles valid logout requests matching the configured matcher.
- `SecurityContextLogoutHandler`: clears security context and session in standard setups.
- `CsrfAuthenticationStrategy` and `CsrfLogoutHandler`: manage clearing CSRF tokens at appropriate security boundaries.

Example Servlet config enabling form login while keeping CSRF active:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This snippet uses the standard login/logout pages supplied by Spring Security; an appropriate user authentication mechanism (such as `UserDetailsService`) and real dependencies are required. `csrf(Customizer.withDefaults())` **makes the intent to retain CSRF explicit**; many default web configs already enable it without this line.

### 5.2. Creating a Custom Login Page for Servlet

To use a custom UI:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class CustomLoginSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(login -> login
                .loginPage("/login")
                .loginProcessingUrl("/login")
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .permitAll()
            );

        // Do not disable or ignore CSRF on /login and /logout.
        return http.build();
    }
}
~~~

With `loginPage("/login")`, the application itself must serve **`GET /login`**. Do not create a POST `/login` controller to manually perform authentication a second time: Spring Security's filter handles the POST URL per `loginProcessingUrl("/login")`.

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {

    @GetMapping("/login")
    String loginPage() {
        return "auth/login"; // templates/auth/login.html
    }
}
~~~

Thymeleaf template rendering the token provided by Spring Security:

~~~html
<!-- templates/auth/login.html -->
<form action="/login" method="post">
  <label for="username">Username</label>
  <input id="username" name="username" required autocomplete="username">

  <label for="password">Password</label>
  <input id="password" name="password" type="password"
         required autocomplete="current-password">

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Log in</button>
</form>
~~~

The form submits default field names `username` and `password` for form login; if `usernameParameter` or `passwordParameter` is customized, update the form accordingly. The `action` attribute is written directly for clarity; applications with a context path must generate URLs properly.

Spring MVC/Thymeleaf integrations can automatically insert a hidden CSRF field when `th:action` is used. Inspect the final rendered HTML to avoid duplicate `_csrf` fields. When rendering the token manually, **never hardcode a static value**.

### 5.3. Custom Logout Form

An authenticated page can place a button:

~~~html
<form action="/logout" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log out</button>
</form>
~~~

Standard form logout is handled by `LogoutFilter`, requiring no manual `@PostMapping("/logout")`. An overly custom logout handler risks skipping cleanup of `SecurityContext`, session, CSRF tokens, or remember-me. If extra cleanup is needed, prefer integrating via Spring Security's logout/handler configuration.

### 5.4. `GET /logout` in Applications with Custom UI

With the default confirmation page, `GET /logout` can return a UI asking the user to confirm and supplying a CSRF token for POST. Once you customize the login page, UI, or security chain, **do not assume the default logout confirmation page is always auto-generated as before**. The application can render its own logout confirmation page where **the confirm button submits a POST with a token**.

If the product simply needs a Log out button right in the navigation bar, placing a POST form directly is sufficient; a separate GET confirmation page is not mandatory.

## 6. Reactive/WebFlux Configuration

### 6.1. CSRF Applies to Login/Logout in WebFlux

In WebFlux, corresponding components include `CsrfWebFilter`, `LogoutWebFilter`, `ServerHttpSecurity`, and `WebSession`/`ServerSecurityContextRepository`. Spring Security WebFlux enables CSRF by default and protects login/logout in corresponding form flows. Default logout is triggered by **POST**, not a state-changing GET.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(authorize -> authorize
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

This example uses default pages; real applications must configure a user source (such as `ReactiveUserDetailsService`). With a custom login page, use `formLogin(login -> login.loginPage("/login"))` and **render `GET /login` yourself**, similar to Servlet.

### 6.2. Rendering CSRF Tokens in a WebFlux View

Once a request passes through `CsrfWebFilter`, a `Mono<CsrfToken>` can be exposed via an exchange attribute for controllers to resolve when rendering views:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveLoginPage {

    @GetMapping("/login")
    Mono<Rendering> login(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf = exchange.getAttribute(
                CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("auth/login")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This example assumes the exchange attribute holds `Mono<CsrfToken>` per the active filter/version. Ensure the route is processed by the security web filter; if view integration already provides tokens automatically, use that integration directly. Templates submit the token via a hidden field like the Servlet example, handled by the WebFlux stack.

### 6.3. WebFlux Logout May Need to Explicitly Invalidate WebSession

Spring Security Reactive documentation notes that default logout clears the security context and CSRF token repository, **yet invalidating the entire `WebSession` may require extra configuration** when an application requires those semantics. This differs from typical default Servlet behavior, where `SecurityContextLogoutHandler` can invalidate `HttpSession`.

If an application needs to invalidate `WebSession` on logout, combine the provided handlers:

~~~java
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

// Placed inside ServerHttpSecurity's .logout(...) configuration:
.logout(logout -> logout.logoutHandler(
    new DelegatingServerLogoutHandler(
        new SecurityContextServerLogoutHandler(),
        new WebSessionServerLogoutHandler()
    )
))
~~~

This **replaces** `.logout(Customizer.withDefaults())` when explicit session invalidation is required; do not place both logout configurations side by side. Handlers may need adjustments if the app uses custom session stores or alternate logout mechanisms. The priority is keeping **POST logout protected by a CSRF token** and testing actual authentication state transitions.

## 7. CSRF Token Lifecycle Before and After Login/Logout

### 7.1. Pre-Login Token

A login page often needs to obtain a token while the user is **not yet logged in**. With the synchronizer token pattern, the repository can store a value in an unauthenticated session. This token helps the server verify that the login POST came from an application-issued flow.

Do not confuse an **unauthenticated session** with an **authenticated session**. An anonymous session may be created solely to hold a CSRF token or data needed for security flows; the mere existence of a session does not mean the user is logged in.

### 7.2. Upon Successful Authentication

In Spring Security Servlet, `CsrfAuthenticationStrategy` can clear the old CSRF token at the authentication boundary. In standard configurations, Spring Security also enforces **session fixation** protection, which may rotate the session ID on login.

Purpose:

- Prevent reusing a token issued before identity authentication in inappropriate contexts.
- Allow a fresh token to be issued for the post-login session/context.
- Maintain separation between **CSRF tokens** and **session identifiers**: both can rotate via distinct mechanisms.

With server-rendered pages, a GET page after login can immediately render a fresh token when needed. With SPAs, **a token held in memory or a cookie can become stale**.

### 7.3. Upon Logout

When logout succeeds, the application clears or resets authentication state per configuration. Components such as `CsrfLogoutHandler` on Servlet clear stored CSRF tokens.

Clients must not keep using a pre-logout token as if still within the same authenticated session. If the application displays a login form after logout, it must ensure an **appropriate fresh token** is issued for the next login request.

### 7.4. Tokens Loaded/Generated on Demand

Modern Spring Security Servlet features **deferred CSRF tokens**, meaning tokens are not necessarily loaded or created on every GET. They are typically needed when rendering a form or checking an unsafe request.

Consequence for SPAs:

1. The SPA holds token `T0` before login.
2. POST login with `T0` succeeds.
3. Authentication mechanisms clear the old token.
4. The SPA immediately sends a business POST while still holding `T0`.
5. The POST may return `403` because `T0` is no longer valid.

**Resolution:** the client fetches/initializes a new token after login before sending subsequent unsafe requests. Likewise, after logout or session transitions, the client must refresh the token when subsequent actions require CSRF.

Never resolve this by disabling CSRF on post-login endpoints.

### 7.5. Lifecycle Table

| Stage | Session / Authentication | CSRF Token | UI Action |
|---|---|---|---|
| Pre-login, opening login page | Unauthenticated; may have anonymous session | Issue token for form when needed | Render proper hidden field/header |
| Submitting POST login | Unauthenticated prior to request | Must send valid token | Send credentials **and** token |
| Login succeeds | New authentication context | Old token may be cleared/rotated | Fetch new token before next unsafe request |
| Logged in | Valid authenticated session | Token for active session/context | Send token on POST/PUT/PATCH/DELETE |
| Submitting POST logout | Active authenticated session | Send current token | Submit form/header carrying token |
| Logout succeeds | Auth context cleared; session destroyed depending on stack/config | Old token cleared/invalidated per policy | Clear UI state; if showing login form, supply fresh token |
| Session timeout | Old session/token expired | Token on old form may be invalid | Notify user and reload form/token |

## 8. Login/Logout via SPAs or JSON-Based Applications

### 8.1. Using a CSRF Header Instead of a Hidden Field

In an SPA, the client can send the token via header:

~~~javascript
// Illustrative function: token and headerName must be supplied by the application.
async function submitLogin(username, password, token, headerName) {
  const data = new URLSearchParams({ username, password });

  const response = await fetch("/login", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      [headerName]: token,
      "Content-Type": "application/x-www-form-urlencoded"
    },
    body: data,
    redirect: "manual"
  });

  return response;
}
~~~

Spring Security's standard form login expects `application/x-www-form-urlencoded` with `username` and `password` fields; it **does not accept JSON by default**. If a backend defines a custom JSON login endpoint, use an appropriate authentication filter/handler and preserve CSRF if browser-auto-sent credentials exist.

`redirect: "manual"` in the example simply illustrates the client handling navigation results explicitly. In real browsers, redirect responses may appear as opaque redirects where `Location` is not easily readable; SPAs need clear navigation/result-handling design. For traditional form login, letting the browser follow redirects automatically is usually simpler.

### 8.2. POST Logout via Fetch

~~~javascript
async function submitLogout(token, headerName) {
  const response = await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: { [headerName]: token }
  });

  if (!response.ok) {
    throw new Error("Logout did not complete");
  }

  // The application must update UI and client state based on the actual outcome.
  window.location.assign("/login?logout");
}
~~~

This snippet fits only when frontend and backend share an origin and a valid token has already been acquired. `fetch` may follow logout redirects automatically; check `response.ok`/URL and handle UI updates appropriately for your app. For logout APIs returning `204`, handlers and navigation differ.

Never merely clear an `accessToken` variable in JavaScript and assume the user is logged out of the server's cookie session; client-side state cleanup and server-side session/token revocation are separate steps.

### 8.3. CookieCsrfTokenRepository and Raw Tokens After Login

Applications can use `CookieCsrfTokenRepository` (Servlet) or `CookieServerCsrfTokenRepository` (Reactive) for SPAs reading tokens from cookies and sending headers. Key points:

- A CSRF cookie readable by JavaScript **differs** from authentication cookies, which should set `HttpOnly`.
- The CSRF cookie read is a **raw token**; handlers in some Spring Security versions may use **XOR/masked tokens** when rendering HTML. Configure a request handler supporting raw headers alongside masked forms.
- After authentication/logout, the cookie holding the old token may be cleared. With deferred tokens, **there must be a reissuance step** so the next request has a valid token.
- Plain `CookieCsrfTokenRepository` does not automatically implement **session-bound signed double-submit HMAC**. If your threat model requires that, design and verify it separately.

Tools such as browser DevTools confirm whether the token actually appeared in the header before POST and which responses cleared or issued new cookies.

## 9. Why Should You Not Disable CSRF for `/login` and `/logout`?

When encountering `403` during login/logout, a tempting yet flawed shortcut is:

~~~java
// Dangerous configuration example if used to "fix" login/logout 403:
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/login", "/logout")
);
~~~

Or disabling globally:

~~~java
// Do not use as a default solution for cookie/session-based web apps:
http.csrf(csrf -> csrf.disable());
~~~

**Consequence:** POST login loses login-CSRF controls; POST logout can be triggered without a token. If at the same time the logout matcher accepts GET, a simple navigation can directly log the user out.

Instead of removing protection, diagnose the root cause:

- Did the custom login page render the hidden token?
- Does the form submit to the exact `loginProcessingUrl` and matching security chain?
- Did the SPA send the right header name/token, and refresh the token after login/logout?
- Does the session cookie match host/path/protocol and remain valid?
- Was the request blocked by CSRF, or by authentication/authorization/CORS?
- Does the app have multiple `SecurityFilterChain` or `SecurityWebFilterChain` beans with overlapping matchers?

For an API **genuinely accepting only client-attached bearer tokens in `Authorization`** with no browser-auto-sent cookies/credentials, a different CSRF decision may apply to **that isolated API scope**. That is never a reason to exempt form login/logout in a session-based app from CSRF.

## 10. What Needs to Be Cleaned Up on Logout?

CSRF protection on POST logout addresses only **whether the request is legitimate**. Once valid, full authentication state must be cleaned up.

| State Type | What Typically Needs to Happen | Notes |
|---|---|---|
| `SecurityContext` | Clear authentication context in request/store as appropriate | Do not merely redirect the UI |
| Servlet `HttpSession` | Typically invalidated by default logout handler | Configurable; test with real sessions |
| Reactive `WebSession` | May need extra handler configuration to invalidate the entire `WebSession` | Do not assume Servlet behavior applies by default to WebFlux |
| Remember-me cookie/token | Clear per configured remember-me mechanism | Do not overlook automatic re-login paths |
| CSRF token | Clear/invalidate token from old context | Reissue a fresh token when login/forms are needed |
| Access token/refresh token | Revoke or let expire per dedicated token policy | Web logout does not auto-revoke all tokens across devices |
| Session at Identity Provider | Must use coordinated logout flow if single sign-out is required | Local logout does not equal SSO logout |
| UI/browser cache | Clear user state, cached data, navigate | Never treat this as replacing server logout |

**OAuth2/OIDC case:** `state` and PKCE protect the login flow across redirects/authorization codes; they **do not replace** CSRF tokens on business POSTs of the application session. The OAuth2 login callback can be GET by protocol and must be protected using state/nonce and flow-appropriate checks—not by stuffing `_csrf` into every GET.

Application logout (RP/local logout), Identity Provider logout, and token revocation can be **three separate actions**. Verify project requirements and corresponding endpoints; never assume `POST /logout` revoked all SSO sessions or refresh tokens.

## 11. Testing Login/Logout with Spring Security Servlet

### 11.1. Expected Behavior Matrix

| Scenario | CSRF Token | Expected Outcome |
|---|---|---|
| `POST /login` with valid credentials, missing token | Missing | Rejected before login step, usually `403` |
| `POST /login` with valid credentials, wrong token | Wrong | Rejected |
| `POST /login` with wrong credentials, valid token | Valid | Passes CSRF step, fails authentication (e.g., redirect `/login?error`) |
| `POST /login` with valid credentials, valid token | Valid | Logs in successfully per config |
| `GET /logout` in default CSRF-enabled config | Not required for GET | Shows confirmation step, **does not log out directly** |
| `POST /logout` while logged in, missing token | Missing | Rejected; session remains active |
| `POST /logout` while logged in, valid token | Valid | Logs out, cleans state, and responds per config |
| `POST /logout` using token from another session | Session mismatch | Rejected if token repository is session-bound |
| Form opened before session expired | Old token | Must handle session expiration without acting under old session |

This table assumes CSRF protection is active and endpoints actually traverse the standard filter chain. Exact responses depend on authentication entry points, success/failure handlers, and application configuration.

### 11.2. MockMvc: Checking Missing/Invalid Tokens Before Login

Example using `spring-security-test` with `MockMvc` configured to run the security filter chain. `POST /login` is handled by form login; with deliberately wrong credentials, a valid token lets the request reach **authentication failure** instead of being blocked at CSRF:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class LoginCsrfServletTests {

    @Autowired MockMvc mvc;

    @Test
    void loginWithoutCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/login")
                .param("username", "not-a-real-user")
                .param("password", "incorrect-password"))
            .andExpect(status().isForbidden());
    }

    @Test
    void loginWithInvalidCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/login")
                .with(csrf().useInvalidToken())
                .param("username", "not-a-real-user")
                .param("password", "incorrect-password"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfTokenReachesAuthenticationFailure() throws Exception {
        mvc.perform(post("/login")
                .with(csrf())
                .param("username", "not-a-real-user")
                .param("password", "incorrect-password"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

The final test relies on standard form login **redirecting when credentials fail**. It proves the POST cleared CSRF to reach authentication, **not that login succeeded**. Testing successful login requires a valid test user and verifying `SecurityContext`/session afterward.

### 11.3. MockMvc: Verifying POST Logout

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class LogoutCsrfServletTests {

    @Autowired MockMvc mvc;

    @Test
    void logoutWithoutCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/logout").with(user("alice")))
            .andExpect(status().isForbidden());
    }

    @Test
    void logoutWithCsrfTokenPassesCsrfCheck() throws Exception {
        mvc.perform(post("/logout")
                .with(user("alice"))
                .with(csrf()))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

`with(user("alice"))` simulates authentication to test the filter. To prove logout **actually invalidates the session**, add an integration test: perform a real login, save the pre-logout cookie/session, POST logout with a real token, then access a protected endpoint with the old cookie and confirm the session is no longer authenticated.

## 12. Testing Reactive/WebFlux with WebTestClient

Use `springSecurity()` so `WebTestClient` traverses the security web filter chain. Example with form login/logout and default redirect handling:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringBootTest
class LoginLogoutCsrfReactiveTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void loginWithoutCsrfTokenIsForbidden() {
        client().post().uri("/login")
            .body(BodyInserters.fromFormData(
                "username", "not-a-real-user")
                .with("password", "incorrect-password"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void loginWithCsrfTokenReachesAuthFlow() {
        client().mutateWith(csrf())
            .post().uri("/login")
            .body(BodyInserters.fromFormData(
                "username", "not-a-real-user")
                .with("password", "incorrect-password"))
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void logoutWithoutCsrfTokenIsForbidden() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/logout")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void logoutWithCsrfTokenReachesLogoutFilter() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/logout")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
~~~

This example assumes Spring Security WebFlux uses standard form login/logout endpoints and success/failure flows redirect. `mutateWith(csrf())` tests the CSRF step in tests; it **does not replace** real browser testing of cookies, tokens obtained via GET, and `WebSession` invalidation outcomes.

To verify `WebSession` invalidation after logout, run a real integration flow with cookies from POST login, confirm POST logout, and verify requests with the old cookie are no longer treated as authenticated. If `WebSession` invalidation is required, ensure the appropriate handler is configured.

## 13. Diagnosing Common Failures

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `GET /login` works, yet POST returns `403` | Form lacks hidden CSRF field or wrong token | Inspect final HTML, request body, and expected token store |
| Custom login form submits yet skips authentication flow | `loginProcessingUrl` differs from `action`, or another security chain matches | Align URL and matchers; do not add duplicate POST controller |
| Login succeeds, yet immediate next POST `403` | Old token cleared post-auth; deferred token not reissued | Fetch/render fresh token after login |
| Logout via GET link does nothing | Default config requires POST with CSRF; GET only confirms | Use POST form; never open GET logout as a "fix" |
| `GET /logout` logs out immediately | CSRF disabled or logout matcher opened to GET | Review CSRF and logout matchers; revert to POST with token |
| POST logout missing token, user stays logged in | Filter rejected request before logout | Supply valid token to form/header |
| POST logout redirects, yet old cookie still grants access | Incomplete session/security context cleanup, remember-me, or separate `WebSession` | Inspect handlers, actual auth mechanisms, and test real sessions |
| WebFlux logout leaves `WebSession` alive | Default logout may not invalidate entire `WebSession` | Consider `WebSessionServerLogoutHandler` |
| SPA `/logout` fails with CORS/preflight error | Frontend/API differ in origin; misaligned headers/credentials/CORS | Separate CORS from CSRF and fix valid policy |
| New login form post-logout keeps returning `403` | Client kept stale CSRF token while cookie token cleared | Fetch a new token after logout |
| Tests with `csrf()` pass while real browser fails | Test helper does not simulate full cookies/DOM/redirects | Add integration tests fetching tokens from GET with real cookies |
| Random failures across multiple nodes | Inconsistent session store or keys/cookies | Inspect replication/affinity, proxies, and cookie scope |

**Controlled observability:** When analyzing `403`, determine whether it came from the CSRF filter or authorization. Never log raw values of session IDs, CSRF tokens, or access tokens. You may record **path, method, token presence/absence, header/field name, matching chain, and error class**.

A `401`, redirect to login, or CORS failure can originate from other causes; do not attribute everything to CSRF. On Servlet, relevant indicators include `MissingCsrfTokenException`/`InvalidCsrfTokenException`; on Reactive, inspect `CsrfWebFilter` and request handler/configuration.

## 14. Self-Check Scenarios

**Scenario A — unauthenticated users need no CSRF?** An app skips CSRF on `POST /login` because users have no authenticated session yet.

**Explanation:** Unsuitable for browser form login. Login CSRF can force a user into an attacker's account; `GET /login` should issue a token even before authentication.

**Scenario B — GET logout is more convenient.** A team changes `GET /logout` to log out directly so menu links can use `<a href>`.

**Explanation:** GET is a safe method that navigations/links can trigger. Performing logout over GET opens logout CSRF; use POST with a token instead.

**Scenario C — valid CSRF token yet wrong password.** Login POST includes a valid `_csrf` and wrong password.

**Explanation:** The token only clears the CSRF check. Authentication must still reject it; never treat a CSRF token as login proof.

**Scenario D — first POST after SPA login fails.** Login succeeds with a valid token, and then the SPA keeps using the pre-login token.

**Explanation:** Old CSRF tokens can be cleared upon successful authentication. The SPA must fetch a new token per repository/handler design, especially with deferred tokens.

**Scenario E — WebFlux logout does not invalidate `WebSession`.** POST logout succeeds, yet `WebSession` data remains alive.

**Explanation:** Default reactive logout may clear security context/CSRF tokens without destroying the entire `WebSession`. If policy demands invalidating `WebSession`, configure and test an appropriate handler.

**Scenario F — logging out of the app means logging out of the Identity Provider?** A user POSTs `/logout` on the app, yet SSO re-login proceeds without prompting for a password.

**Explanation:** Local logout and the Identity Provider's SSO session are two separate contexts. Implement RP-initiated logout/single logout if product requirements call for it, alongside CSRF protection on relevant endpoints.

## Summary

**Both login and logout must be treated as requests that change security state.** Login CSRF can trap a victim inside an attacker's account; logout CSRF can force a victim out of their session or disrupt work. Therefore, login/logout forms in browser-based apps should submit **POST requests with valid CSRF tokens**, even when the user is unauthenticated prior to login.

Spring Security **Servlet** uses `CsrfFilter`, form login/logout mechanisms, sessions, and related handlers; Spring Security **Reactive/WebFlux** uses `CsrfWebFilter`, `LogoutWebFilter`, and corresponding `WebSession`/security contexts. In standard CSRF-enabled setups, `GET /logout` is a confirmation step rather than the logout action, while `POST /logout` requires a token. After login/logout, old tokens may become invalid and SPAs must acquire fresh tokens. Practical testing must cover request legitimacy, post-logout authentication state, session integrity, and interactions with CORS, cookies, SSO, and other HTTP protection layers.

## Spring Security Documentation References

- [CSRF protection — Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): logging in/out, tokens, forms, SPAs, deferred tokens.
- [Handling Logouts — Servlet](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): POST logout, GET confirmation, logout handlers.
- [CSRF protection — WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): protecting login/logout in reactive applications.
- [Logout — Reactive](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): logout filters, security context, `WebSession` logout handler.
