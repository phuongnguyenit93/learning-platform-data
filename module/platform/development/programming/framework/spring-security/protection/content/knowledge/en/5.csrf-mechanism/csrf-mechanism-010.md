# SameSite and Its Relationship to Token-Based Protection

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Explain how the **`SameSite`** cookie attribute governs when a browser sends cookies in cross-site contexts, and distinguish it from application-side **CSRF tokens**.
- Distinguish **site**, **origin**, and **schemeful same-site**, thereby recognizing *same-site yet cross-origin* requests that `SameSite` does not block.
- Compare typical behavior of `SameSite=Strict`, `SameSite=Lax`, and `SameSite=None; Secure` across `GET` navigations, form `POST`s, iframes, embedded resources, and JavaScript `fetch`.
- Analyze why **`SameSite` is a supplementary defense layer** and does not completely replace properly designed synchronizer tokens or double-submit tokens.
- Configure session and CSRF token cookies in **Spring Security Servlet** and **Reactive/WebFlux**, separating responsibilities among Spring Security, Spring Boot, the container, and the browser.
- Handle intentional exceptions such as OAuth2/OIDC redirects, multi-subdomain apps, cross-origin SPA frontends/APIs, and cross-site cookie needs.
- Test in **real browsers** rather than inferring solely from HTTP clients; combine `MockMvc`/`WebTestClient` to verify server-side CSRF checks independently of cookie policy.
- Diagnose "lost login", `403`, CORS, blocked cookie, and cross-session token errors after changing `SameSite` attributes.

## 1. Two CSRF Defenses at Two Different Layers

Suppose an account-management application exposes an endpoint:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=new@example.test
~~~

The browser can **automatically send the session cookie** when a request is triggered from another page, if cookie rules allow it. In that case, the server identifies login session A yet **cannot be certain the request was actively submitted by the application's legitimate UI**.

Two defense layers are typically combined:

1. **`SameSite` on authentication cookies:** The browser decides **whether to send the cookie with the request** based on the relationship between the initiating site/navigation context and the target site. If the cookie is omitted, the request may lack credentials to act under the authenticated session.
2. **CSRF tokens:** The application requires state-changing requests to carry a token **actively placed in a hidden form field or HTTP header** by a legitimate client. The server verifies this token against a trusted session/context. Even when the browser sends the cookie, a `POST` lacking a matching token is still rejected.

> **Key takeaway:** `SameSite` controls **browser cookie transmission conditions**. CSRF tokens verify **server-side proof within the request**. They defend from two different angles and should be used together as **defense-in-depth** layers whenever an application uses browser-auto-attached credentials.

In the **SPRING_SECURITY_HTTP_PROTECTION** module, combining `SameSite` and CSRF tokens forms a cornerstone of HTTP and browser defense alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session management. This applies to both **Servlet** and **Reactive/WebFlux** applications.

## 2. Before Configuring: Distinguishing Origin from Site

### 2.1. An Origin Is a Scheme, Host, and Port Combination

An **origin** is defined by the triplet:

~~~text
origin = scheme + host + port
~~~

Examples:

| URL | Origin |
|---|---|
| `https://app.example.com:443/profile` | `https://app.example.com:443` |
| `https://api.example.com:443/orders` | `https://api.example.com:443` |
| `https://app.example.com:8443/admin` | `https://app.example.com:8443` |
| `http://app.example.com:80` | `http://app.example.com:80` |

Two URLs differing in host, port, or scheme are **cross-origin**, even if owned by the same organization under the same registered domain. The Same-Origin Policy and CORS generally operate at the **origin** level.

### 2.2. Site Typically Relies on Scheme and Registrable Domain

Under **schemeful same-site** rules in modern browsers, a *site* is generally determined from:

~~~text
site = scheme + registrable domain
~~~

The *registrable domain* is determined using the Public Suffix List (PSL), not simply by taking the last two labels of a hostname. Never write a naive "last two labels" algorithm to identify sites. IP addresses, `localhost`, and domains under public suffixes can follow distinct rules.

In this example where `example.com` is the registrable domain:

| Initiating Page | Request Target | Origin Relationship | Site Relationship |
|---|---|---|---|
| `https://app.example.com` | `https://app.example.com` | Same-origin | Same-site |
| `https://blog.example.com` | `https://app.example.com` | **Cross-origin** | **Same-site** |
| `https://ui.example.com:8443` | `https://api.example.com` | **Cross-origin** | **Same-site** if matching scheme and registrable domain |
| `http://app.example.com` | `https://app.example.com` | Cross-origin | **Cross-site under schemeful same-site** |
| `https://outside.example.net` | `https://app.example.com` | Cross-origin | Cross-site |

**Important:** Port affects origin, not site. Conversely, **HTTP vs. HTTPS scheme** matters for site under schemeful same-site.

### 2.3. Same-Site Does Not Mean Same Trust Level

The main application `https://app.example.com` may share a site with:

- `https://blog.example.com` operated by another team;
- `https://community.example.com` hosting user-generated content;
- `https://legacy.example.com` with weaker security controls;
- a compromised or misconfigured subdomain.

Requests from `blog.example.com` to `app.example.com` are **cross-origin yet same-site** when scheme and registrable domain match. `SameSite` **does not block cookies merely because two hostnames differ**.

This is an especially critical limitation: **an attacker controlling a same-site subdomain may be able to trigger requests carrying the application host's session cookie**, even though the Same-Origin Policy blocks reading the target app's responses. Session-bound CSRF tokens continue to provide an independent barrier.

### 2.4. What If the Cookie Is Host-Only?

A **host-only** cookie on `app.example.com` (omitting `Domain`) is sent only to **the `app.example.com` host**, not to `blog.example.com`. Yet if a page open on `blog.example.com` triggers a request **to `app.example.com` itself**, `app.example.com`'s host-only cookie **can still be sent to that target**.

In other words:

- **`Domain`/host-only:** governs **whether the cookie applies to the target hostname**.
- **`SameSite`:** adds a check comparing **the initiating site context against the target site**.
- **CSRF token:** verified server-side to confirm the request carries appropriate proof.

Do not confuse "cookies are not shared with subdomains" with "a subdomain cannot trigger browser requests carrying cookies to the main host".

## 3. Three `SameSite` Modes and Practical Behavior

Cookies can be issued via `Set-Cookie`:

~~~http
Set-Cookie: JSESSIONID=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`SameSite` is not a standalone HTTP response header; it is an **attribute of each cookie**. The browser stores and enforces it per request context.

### 3.1. `SameSite=Strict`

~~~http
Set-Cookie: SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Strict
~~~

`Strict` restricts sending the cookie on requests deemed **cross-site**, including many top-level navigations arriving from another website.

**Benefit:** Narrows cross-site requests capable of carrying authentication cookies.

**UX trade-off:** Users clicking a link from email, a chat app, or another website to open a private page on `app.example.com` may appear **not logged in on that initial navigation request**, even though the cookie exists in the browser. Once inside the target site, subsequent same-site requests carry the cookie normally. Exact behavior depends on the browser and navigation flow.

`Strict` does not block `POST`s originating from a less-trusted **same-site** subdomain. Nor does it replace CSRF token verification or stop a state-changing request from executing when cookies are sent within the same site.

### 3.2. `SameSite=Lax`

~~~http
Set-Cookie: SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Lax` is a common balance between restricting cross-site cookies and preserving navigation usability:

- Typically **omits cookies** on cross-site form `POST`s or embedded subresource requests.
- Typically **permits cookies** on cross-site **top-level navigations** using safe methods like **`GET`**.
- For **same-site** requests, `Lax` does not block cookies merely because `POST` is used.

Notable consequence: **`GET` must not change business state**. If `GET /logout` logs out immediately or `GET /orders/42/approve` approves an order, an off-site link can cause side effects when `Lax` cookies accompany the `GET` navigation.

Important browser note: some implementations have compatibility modes like **Lax-allowing-unsafe** temporarily applied to newly created cookies **that omit `SameSite`**, e.g., for a brief window after issuance. That behavior **is not equivalent** to explicitly declaring `SameSite=Lax` and is not uniformly guaranteed across browsers. Therefore, never rely on omitting the attribute or a single `POST` test to assume safety.

### 3.3. `SameSite=None; Secure`

~~~http
Set-Cookie: SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=None
~~~

`None` indicates the application wants browsers **to be able to send the cookie even in cross-site contexts**, provided cookie scoping and other policies allow. In modern browsers, `SameSite=None` must be paired with **`Secure`**.

Used in architectures genuinely requiring cookies inside iframes, certain cross-site integrations, or frontends/backends hosted on separate sites. However:

- `None` **does not guarantee** the cookie is always sent: browsers may restrict third-party cookies, enforce privacy policies, or users may block cookies.
- `Secure` requires an appropriate secure connection, typically HTTPS; it **does not** generate a CSRF token.
- If that cookie is an **authentication credential**, permitting cross-site transmission widens CSRF exposure. Proper token verification and complementary measures are essential.

### 3.4. Omitting `SameSite` Is Not a Security Design

Some browsers default near `Lax` when a cookie omits `SameSite`; other browsers, versions, or HTTP clients behave differently. Compatibility exceptions make behavior even harder to predict.

In production, **explicitly declare attributes** on every cookie, test across supported browsers, and never treat a browser default as your sole defense layer.

## 4. Visual Matrix: When Is the Session Cookie Sent?

Assume the cookie belongs to `https://app.example.com`, has `Secure` and matching hostname/path rules, with no third-party cookie blocking or unusual policies. This table summarizes **typical behavior**, not a guarantee for every browser.

| Request Context | `Strict` | `Lax` | `None; Secure` |
|---|---|---|---|
| `POST` sent from `https://app.example.com` itself | Yes | Yes | Yes |
| `POST` from `https://blog.example.com` to `https://app.example.com` (same-site, cross-origin) | Yes | Yes | Yes |
| **Top-level `GET` navigation** from `https://other.test` to `app.example.com` | Usually **no** | Usually **yes** | Yes if browser permits |
| **Top-level form `POST`** from `https://other.test` to `app.example.com` | No | Usually **no** | Yes if browser permits |
| Image/iframe `GET` loaded from `https://other.test` to `app.example.com` | No | Usually **no** | Yes if browser permits |
| Cross-origin `fetch` from `https://other.test` to `app.example.com` | No | No | Only if credentials/CORS/cookie policy permit |
| From `http://app.example.com` to `https://app.example.com` (different scheme, schemeful cross-site) | Per cross-site rules | Per cross-site rules | Per cross-site rules and `Secure` |

Regarding `fetch`: browsers enforce a separate `credentials` mode. On cross-origin `fetch`, the default `credentials: "same-origin"` **omits cookies** even if `SameSite` would allow them. To ask the browser to consider sending cookies, `credentials: "include"` is typically needed, yet it **never overrides** `SameSite`, `Secure`, or cookie-blocking policies.

### 4.1. Decision Flowchart

~~~mermaid
flowchart TD
    A[Browser prepares to send request] --> B{Cookie matches domain/path and other rules?}
    B -- No --> X[Do not send cookie]
    B -- Yes --> C{Is request same-site?}
    C -- Yes --> G[SameSite does not block cookie]
    C -- No --> D{Cookie SameSite?}
    D -- Strict --> X
    D -- Lax --> E{Top-level navigation with safe method?}
    E -- Yes --> G
    E -- No --> X
    D -- None --> F{Secure and allowed by browser policy?}
    F -- Yes --> G
    F -- No --> X
    G --> H[Apply credentials mode, cookie policy, and send request]
~~~

This flowchart simplifies the core rules. Browsers also apply cookie partitioning, privacy policies, and contextual rules like nested navigations; diagrams never replace real browser testing.

## 5. Why Can't `SameSite` Fully Replace CSRF Tokens?

### 5.1. Same-Site Yet Cross-Origin Risk

Scenario:

- Banking app at `https://bank.example.com` uses a `SameSite=Strict` session cookie.
- A subdomain `https://promo.example.com` is compromised.
- The attacker submits a `POST` form from `promo.example.com` to `bank.example.com`.

Both hostnames share the scheme and registrable domain `example.com`, so browsers can treat the request as **same-site**. `bank.example.com`'s `Strict`/`Lax` cookie can still be sent **to `bank.example.com`** if other cookie rules match.

~~~html
<!-- Illustration of a forged request from another origin within the same site. -->
<form method="post" action="https://bank.example.com/profile/email">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

That alone does not let the attacker read legitimate DOM/forms served by `bank.example.com`. If the application **requires a session-bound CSRF token**, the attacker-crafted `POST` ordinarily lacks a valid token and is rejected.

**Lesson:** `SameSite` checks site, **not** exact origin. Any site containing less-trusted subdomains must not rely solely on `SameSite` to protect impactful requests.

### 5.2. State-Changing `GET` Risk

`SameSite=Lax` typically permits cookies in cross-site top-level `GET` navigations. If a server uses `GET` to delete, change email, transfer money, approve orders, or log out, an off-site link can trigger the action.

Spring Security by default **does not require CSRF tokens on `GET`** because HTTP defines `GET` as safe. The proper fix is **moving the action to an appropriate `POST`/`PUT`/`PATCH`/`DELETE`**, not merely tweaking `SameSite` or stuffing tokens into query strings.

### 5.3. Login CSRF Before an Authenticated Session Exists

An external page can submit a `POST /login` form containing **credentials of an attacker's account** to log the victim into that account.

Here `POST` login can **create a new session**, so `SameSite` omitting an existing session cookie does not stop login CSRF. The server must protect login requests within its own flow; with Spring Security form login, `POST` login typically requires a **CSRF token from the legitimate login page**, even before the user is authenticated.

The outcome may be the victim unwittingly operating inside the attacker's account and saving data where the attacker can view it. This is not the attacker automatically hijacking the victim's account; it is a distinct threat model.

### 5.4. `SameSite=None` May Be Required for Legitimate Features

A cross-site integration may compel an application to use `SameSite=None; Secure`. The browser can then send authentication cookies in contexts where attackers can also trigger requests, if other policies allow.

CSRF tokens provide a **server-side verification** boundary that does not depend entirely on the browser suppressing cookies. Whenever `None` is needed, the CSRF token layer becomes even more vital.

### 5.5. Browsers Are Not 100% Uniform

The same application may run on Chrome, Firefox, Safari, embedded webviews, enterprise environments, or automated tools. Cookie policies, third-party cookie blocking, default `SameSite` behavior, and compatibility exceptions can vary.

A CSRF token is an **application-enforced check** on requests reaching the server, reducing reliance on a single browser's cookie behavior. Tokens must still be issued and verified correctly, kept safe from XSS leakage, and never treated as a standalone defense against all attacks.

## 6. How Do the Two Layers Interact?

### 6.1. Synchronizer Token Pattern

For applications using `HttpSession` or `WebSession`:

1. The server issues an unpredictable CSRF token and stores it per session.
2. Legitimate pages receive the token via HTML/form or an appropriate API.
3. The browser sends the session cookie according to `SameSite`/cookie policy.
4. Forms or JavaScript **actively send** the CSRF token via the `_csrf` field or header.
5. The server looks up the expected token **for the current session** and compares it against the submitted token.

Valid `POST` example:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=alice@example.test&_csrf=SESSION_A_TOKEN
~~~

If the browser omits the session cookie due to `SameSite`, the application may treat the request as anonymous and reject or redirect to login. If the browser **does** send the cookie yet the `POST` **is missing/wrong on the token**, `CsrfFilter`/`CsrfWebFilter` still rejects it per configuration.

### 6.2. Double-Submit Cookie

Some SPAs receive a dedicated CSRF cookie, for example:

~~~http
Set-Cookie: XSRF-TOKEN=random-csrf-token; Path=/; Secure; SameSite=Lax
~~~

The legitimate client reads the token via an allowed channel and submits it back:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: SESSION=authenticated-session; XSRF-TOKEN=random-csrf-token
X-XSRF-TOKEN: random-csrf-token
Content-Type: application/json

{"theme":"dark"}
~~~

There are **two cookies with two roles**:

- `SESSION` or a cookie holding an access token: the **authentication credential** the browser can auto-send.
- `XSRF-TOKEN`: the cookie dedicated to supplying/comparing the CSRF token per repository design.

Browsers also apply `SameSite` to the **CSRF cookie**, independently of the session cookie's `SameSite`. Thus a request could receive the session cookie without the CSRF cookie, or vice versa, if attributes and contexts differ.

**Security note:** A **naive** double-submit cookie comparing only cookie and header/form can be weak against **cookie injection** (e.g., from a subdomain able to set `Domain=example.com` cookies). Stronger variants use **session-bound HMAC-signed tokens** alongside host-only cookie policies. `SameSite` and standard `CookieCsrfTokenRepository` **do not automatically turn** double-submit into a signed session-bound token.

### 6.3. Do Not Confuse `SameSite` with Token Masking

Modern Spring Security can use XOR masking when rendering CSRF tokens to mitigate BREACH risks. Seeing the form token string **change on each render** does not mean the session cookie's `SameSite` changed or the canonical CSRF token in the repository rotated.

Distinguish three layers:

| Mechanism | What Problem Does It Solve? |
|---|---|
| `SameSite` | Whether the browser sends the cookie in the current site context |
| Token repository + CSRF filter | Whether the server accepts a state-changing request based on a valid token |
| XOR masking / token request handler | How the CSRF token is encoded/decoded when writing responses and reading requests |

## 7. Other Cookie Attributes That Must Accompany `SameSite`

| Attribute | Role | Relationship to CSRF |
|---|---|---|
| `Secure` | Restricts cookie to appropriate secure connections | Required for `SameSite=None` and HTTPS environments; does not verify CSRF itself |
| `HttpOnly` | Prevents ordinary JavaScript from reading cookie via `document.cookie` | Appropriate for **authentication session cookies**; does not stop browser auto-sending |
| `Domain` | Defines hostname scope; can expand to subdomains | Overly broad scope increases cookie-injection and trust-boundary risks |
| `Path` | Restricts paths receiving the cookie | Not a strong security boundary between apps on the same host |
| `SameSite` | Restricts cookies by request site | Supporting defense layer; does not replace tokens |
| `Max-Age`/`Expires` | Browser-side cookie lifetime | Does not replace server-side session/token invalidation policies |
| `__Host-` prefix | Cookie must have `Secure`, `Path=/`, and no `Domain` in supporting browsers | Prevents subdomains from setting that prefixed cookie for a parent host; helpful for scoping |
| `__Secure-` prefix | Cookie must have `Secure` in supporting browsers | Does not enforce host-only; weaker scoping guarantees than `__Host-` |

A typical session cookie configuration might look like:

~~~http
Set-Cookie: __Host-SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Omitting `Domain` keeps the cookie host-only. When using `__Host-`, all browser requirements must be met. Verify the cookie name actually used by your **session resolver/container** rather than changing names in docs without updating config.

**Do not** set `HttpOnly` on a CSRF cookie that an SPA **must** read via `document.cookie` if no other token-delivery channel exists. Configure authentication cookies and CSRF cookies **separately by function**.

## 8. Configuration on Spring Security Servlet

### 8.1. `SameSite` Is Usually Cookie/Session Configuration, Not `CsrfFilter`

Spring Security Servlet handles **CSRF request verification** via `CsrfFilter` and token repositories; the session cookie's `SameSite` attribute is typically configured via Spring Boot, the servlet container, or Spring Session.

If an application uses Spring Boot with a Servlet container and a version supporting these properties, you can configure:

~~~yaml
# application.yml — Spring Boot Servlet example running over HTTPS
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
~~~

Inspect the actual `Set-Cookie` header:

~~~http
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

**Important:**

- `same-site: lax` configures the cookie; it **does not enable or replace CSRF token checks**.
- `secure: true` fits HTTPS clients; when testing over plain HTTP, cookies may not be sent as expected. Behind a TLS-terminating reverse proxy, check forwarded headers and container config so browsers receive the proper cookie.
- When using **Spring Session** or a custom cookie serializer, Spring Session's cookie emission may need separate configuration and can differ from `server.servlet.session.cookie`.
- Verify cookie name, `Domain`, and `Path` from real HTTP responses rather than assuming from config files alone.

### 8.2. Per-Session CSRF Tokens Still Verify Independently

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

Here:

- **Cookie `SameSite`** is enforced by **the browser** when sending the session ID.
- `HttpSessionCsrfTokenRepository` stores expected CSRF tokens per session.
- `CsrfFilter` validates submitted CSRF tokens on protected requests without assuming browsers enforce any particular `SameSite` policy.

Spring Security enables CSRF by default for standard session-based web setups; the explicit repository is shown to illustrate the model.

### 8.3. Form `POST` with a CSRF Token

With Spring MVC + Thymeleaf:

~~~html
<!-- GET /profile/edit only returns the read/form page -->
<form action="/profile/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update email</button>
</form>
~~~

Use the real token from the `_csrf` request attribute; **never** embed the session ID in the form or hardcode a token. With `th:action` and certain form integrations, the framework may automatically insert a hidden CSRF field; inspect final HTML to avoid duplicate fields.

The `POST` controller executes business logic after security filters validate the request:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;

@Controller
class ProfileController {

    @GetMapping("/profile/edit")
    String showForm() {
        return "profile/edit";
    }

    @PostMapping("/profile/email")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void updateEmail(@RequestParam String email) {
        // Real service must identify the current user,
        // check authorization, validate, and persist data.
    }
}
~~~

Even when `SameSite=Lax` blocks most cross-site `POST`s, the server still **demands the token**. If an attacker has a *same-site* request path from a compromised subdomain, token verification still protects the operation.

### 8.4. When Using `CookieCsrfTokenRepository` for SPAs

Spring Security Servlet also provides `CookieCsrfTokenRepository`:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
        CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

This repository supports flows where the client reads a token from a cookie and submits it in a header (usually `X-XSRF-TOKEN`). `withHttpOnlyFalse()` applies to the JavaScript-readable CSRF cookie, **never to the authentication session cookie**.

The `XSRF-TOKEN` cookie can have its own `SameSite`. Inspect `Domain`/`Path` scoping and cookie-injection risks. In Spring Security Servlet versions with default XOR masking, SPAs sending raw tokens from cookies via headers may require an appropriate `CsrfTokenRequestHandler`; never resolve mismatches by disabling CSRF on cookie-authenticated APIs.

## 9. Configuration on Spring Security Reactive/WebFlux

### 9.1. Retaining CSRF Checks with `WebSession`

WebFlux uses `CsrfWebFilter`, `ServerHttpSecurity`, and `ServerCsrfTokenRepository` implementations such as `WebSessionServerCsrfTokenRepository`.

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
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(authorize -> authorize
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

If a `POST` arrives with a valid `SESSION` cookie, the server still requires a submitted token in a form/header per CSRF policy. If the cookie is blocked by `SameSite`, the request may lose its login context—yet **that is a cookie-layer outcome**, not proof that CSRF tokens were verified.

### 9.2. Configuring `SameSite` for the `WebSession` Cookie

With Spring WebFlux's `CookieWebSessionIdResolver` and `addCookieInitializer`, you can customize the emitted cookie:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class WebSessionCookieConfig {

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

This illustrates a WebFlux app running over **HTTPS** on a Spring Framework version supporting this API. Verify whether Spring Boot, Spring Session, or a custom resolver manages cookies instead of this bean; never assume every Reactive app uses the exact same resolver.

In production, verify the response:

~~~http
Set-Cookie: SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`SameSite=Lax` is emitted as a **cookie attribute**; it is not a direct option on `CsrfWebFilter`. If the app accepts `WebSession` cookies from browsers, `WebSession`-bound CSRF tokens remain a necessary defense for unsafe requests.

### 9.3. Templates and Reactive CSRF Tokens

WebFlux can expose `Mono<CsrfToken>` on `ServerWebExchange` so views can obtain the token:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveProfilePage {

    @GetMapping("/profile/edit")
    Mono<Rendering> edit(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
                exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("profile/edit")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This assumes requests traverse `CsrfWebFilter` and the exchange attribute contains the token publisher. Views render the token into the corresponding form. In real systems, template/request-handler integration may supply the token automatically; never generate random tokens manually in controllers to replace the repository.

### 9.4. Cookie CSRF on Reactive

`CookieServerCsrfTokenRepository` supports cookie-based CSRF tokens in WebFlux. Just as on Servlet, that **does not eliminate** the need to evaluate `SameSite` on **authentication** cookies, CSRF cookie scoping, SPA CORS, or cookie injection risks.

If the frontend is same-site yet cross-origin, test how the SPA actually fetches the token and sends headers. Raw tokens read from cookies may require a request handler compatible with your repository and Spring Security version.

## 10. SPAs, CORS, and Cross-Origin Flows

### 10.1. Same-Site Yet Cross-Origin

For example, frontend at `https://ui.example.com` and API at `https://api.example.com`:

- Both origins are **different**, yet may share the **same site**.
- `SameSite=Lax` on the API's cookie **does not block** requests merely because origins differ.
- However, cross-origin `fetch` **does not send credentials by default**; `credentials: "include"` is required for the browser to consider sending cookies.
- The API must configure CORS for genuinely trusted origins, methods, headers, and credentials when needed.
- A host-only cookie belonging to `api.example.com` is still sent **to the API**, yet JavaScript running on `ui.example.com` cannot read the API's host-only cookie via `document.cookie`.

Example request from a frontend that already obtained a valid CSRF token via an application-designed channel:

~~~javascript
const token = getCsrfTokenFromApplication(); // Example: from allowed HTML/endpoint.

const response = await fetch("https://api.example.com/profile/email", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": token
  },
  body: JSON.stringify({ email: "alice@example.test" })
});

if (!response.ok) {
  throw new Error("Update failed: HTTP " + response.status);
}
~~~

`getCsrfTokenFromApplication()` here is a **placeholder representing a token-issuance channel that must be designed**, not a built-in JavaScript/Spring Security API. Never copy the snippet assuming a cross-origin frontend can automatically read the API's cookies.

### 10.2. Truly Cross-Site

Frontend `https://portal.other.test` and API `https://api.example.com` are cross-site. If the API relies on authentication cookies, `SameSite=Strict` and `Lax` typically prevent cookies from accompanying cross-site JavaScript `POST`s.

If business requirements genuinely need credentialed requests:

- `SameSite=None; Secure` may be needed on the appropriate cookies.
- The client needs `credentials: "include"` alongside matching CORS responses.
- Browsers may still block third-party cookies despite `SameSite=None`.
- The server **still needs CSRF tokens** whenever credentials can be auto-sent by browsers.
- Never combine `Access-Control-Allow-Origin: *` with credentialed CORS responses; allow only policy-controlled origins.

Do not treat `SameSite=None` as a "fix for all CORS errors". It adjusts only one cookie condition; CORS is a separate policy and CSRF is server-side request validation.

### 10.3. Why Doesn't CORS Replace `SameSite` or CSRF?

| Mechanism | Question Answered |
|---|---|
| `SameSite` | Will the browser send the cookie in this site context? |
| CORS | May JavaScript at origin A call/read responses from origin B under browser policy? |
| CSRF token | Does the state-changing request carry a token accepted by the server for the right context? |
| Authentication/authorization | Who is the user/client, and do they have permission to act? |
| CSP | Where may the page load/execute scripts and resources from? |

CORS can require a **preflight** for cross-origin JavaScript requests carrying an `X-CSRF-TOKEN` header. Yet a simple HTML form can send a cross-site `POST` **without preflight**. If the server accepts a cookie-bearing `POST` without CSRF defense, denying external JavaScript permission to read the response **does not prevent the state change**.

## 11. OAuth2/OIDC, Login, and `SameSite` Exceptions

### 11.1. Redirecting Back from an Identity Provider to the Application

An application using OAuth2/OIDC login typically sends users from `app.example.com` to an Identity Provider and then redirects back to the application's callback.

If the application's cookie uses `SameSite=Strict`, the **cross-site** navigation back from the Identity Provider may omit cookies needed for the in-progress login session. This can break `state`/authorization-request matching or make users feel their session was lost, depending on how state is stored.

`SameSite=Lax` generally works better with cross-site **top-level `GET` redirects**. However, when using `response_mode=form_post` or cross-site `POST` callbacks, `Lax` typically omits the corresponding cookie; a different cookie/session mechanism or configuration may be needed for that flow.

### 11.2. OAuth `state`/PKCE Are Not CSRF Tokens for All Business Operations

In OAuth2/OIDC, `state` binds authorization requests/responses and mitigates callback CSRF/flow-swapping; PKCE binds authorization codes to the initiating client. These protect the **login/authorization protocol**.

Once logged in, requests like `POST /profile/email` relying on session cookies **still need dedicated CSRF protection**. Never conclude "we have OAuth state so business POSTs don't need CSRF tokens".

### 11.3. Login CSRF and Logout CSRF

Even when `SameSite` keeps session cookies out of cross-site `POST`s, **`POST` login** can still establish a new session. Login CSRF can trap a user inside an attacker's account unless login requests are properly protected.

For **logout**, a `GET` that immediately logs out is weak design, especially since `SameSite=Lax` can send cookies on top-level `GET`s. With CSRF enabled, Spring Security usually requires **`POST /logout` with a token**, whereas `GET /logout` in default flows serves only as a confirmation page.

Never "fix" blocked logouts by enabling direct `GET` logout or disabling CSRF globally.

## 12. Testing: Clearly Separating Two Question Groups

A solid test suite separates:

1. **Cookie/browser layer:** Does the browser send or omit the cookie under `SameSite`, site context, and request type?
2. **Server CSRF layer:** If a request reaches the server, are missing/wrong/cross-session tokens rejected?

A `MockMvc` or `WebTestClient` test proves the CSRF filter works, yet **does not fully simulate browsers enforcing `SameSite`**. Conversely, a browser test showing a cookie was omitted does not prove the server stays safe if cookies are sent from another context.

### 12.1. Browser E2E Matrix

Host test apps over HTTPS across at least three origins:

~~~text
https://app.example.test        # Target application
https://blog.example.test       # Cross-origin, same-site (if same scheme)
https://attacker.other.test     # Cross-site
~~~

These names are **test-environment placeholders** requiring proper DNS/hosts, certificates, and mappings; never assume such hostnames resolve on the public Internet.

| Test Case | Source → Target | Method / Context | `Strict` Cookie | `Lax` Cookie | Additional Verification |
|---|---|---|---|---|---|
| A | app → app | Same-origin form `POST` | Yes | Yes | Valid token passes CSRF; missing token rejected |
| B | blog → app | Same-site cross-origin form `POST` | Usually yes | Usually yes | **Missing token must still be blocked** |
| C | attacker → app | Top-level `GET` navigation | Usually no | Usually yes | `GET` must not mutate state |
| D | attacker → app | Cross-site form `POST` | No | Usually no | Cookie absence does not replace token tests |
| E | attacker → app | Cross-site iframe/image `GET` | No | Usually no | `None` may send cookie if browser permits |
| F | app → app | `POST` after login/logout session change | Yes | Yes | Old token rejected if invalidated |
| G | other-site portal → app | Cross-site `fetch` `POST` | No | No | `None`, credentials, CORS, and CSRF must all align |

For `SameSite=None; Secure`, browsers can send cookies cross-site **if** third-party cookie policies and other rules allow. Test evidence must inspect the **actual request `Cookie` header**, not merely response status codes.

### 12.2. Verification Workflow with DevTools

In an authorized test application:

1. **Inspect login response:** Check `Set-Cookie` on authentication cookies, especially `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`.
2. **Trigger request from a same-site subdomain:** From `blog.example.test`, send a `POST` to the test app. Confirm whether the browser sends the session cookie and that the server rejects requests lacking a CSRF token.
3. **Open a `GET` link from a different-site page:** Check whether `Lax` sends the cookie on top-level navigation and, critically, that `GET` performs no business mutation.
4. **Submit a cross-site `POST`:** Observe cookies being dropped under `Strict`/`Lax`; do not conclude server-side CSRF is safe solely because the browser dropped the cookie.
5. **Test missing and wrong tokens:** In a request **verified to carry session credentials**, remove the CSRF header/form field or alter the token; it must be rejected if within CSRF scope.
6. **Test OAuth/SSO:** Observe cookies during `GET` or `POST` callback redirects; verify `state`/PKCE and login session continuity.
7. **Test cross-origin SPA:** Distinguish CORS preflight failures, unsent cookies, and `POST`s carrying cookies yet getting `403` due to tokens.
8. **Test across browsers:** At least target browsers and third-party cookie-blocking modes if cross-site cookies are used.

In production, never send real credentials or CSRF tokens to telemetry tools or share unredacted HAR logs publicly. Redact tokens/cookies when saving diagnostics.

### 12.3. Testing the Servlet CSRF Layer with MockMvc

Assume a Spring MVC app has `POST /profile/email` returning `204 No Content` on success. With `spring-security-test`, verify the CSRF step:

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
class SameSiteAndCsrfServletTests {

    @Autowired MockMvc mvc;

    @Test
    void unsafeRequestWithoutTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "alice@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void unsafeRequestWithInvalidTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("email", "alice@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void unsafeRequestWithTokenCanPassCsrf() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "alice@example.test"))
            .andExpect(status().isNoContent());
    }
}
~~~

`with(user("alice"))` is mock authentication; it **does not necessarily emit cookies like a real browser**. These tests verify **server-side token checks**, not browser `SameSite=Lax`/`Strict` enforcement. To verify session binding, write integration tests with two sessions A/B attempting to use session A's token in session B.

### 12.4. Testing the Reactive CSRF Layer with WebTestClient

Assuming WebFlux exposes a matching endpoint returning `204` and requests go through Spring Security:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class SameSiteAndCsrfReactiveTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void csrfTokenStillRequiredForPost() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validTokenPassesCsrfLayer() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

The final test assumes the endpoint and request body match the example; adjust request/expectations if the handler requires a body or enforces extra business rules. It proves the CSRF `WebFilter` works, **not cookie `SameSite` enforcement directly**.

### 12.5. Why Aren't cURL/Postman Enough to Test `SameSite`?

HTTP tools can explicitly write:

~~~http
Cookie: JSESSIONID=SESSION_A
~~~

regardless of which origin the request represents. They do not automatically reproduce how browsers **decide whether to attach or omit cookies** under `SameSite`.

Therefore:

- Use cURL/Postman to **test server logic**: CSRF tokens, authentication, permissions, and error codes.
- Use browser automation or DevTools to **test cookie policies** in real cross-site/same-site contexts.
- Combine both test layers rather than relying on only one.

## 13. Diagnosing Errors When Deploying `SameSite` Alongside CSRF

| Symptom | Possible Explanation | Investigation / Fix |
|---|---|---|
| Clicking an email link into the app appears logged out | `Strict` cookie omitted on first cross-site navigation | Check top-level `GET` and consider `Lax` if UX needs it |
| Cross-origin SPA `POST` returns `401` | `fetch` omitted cookies due to `credentials`, cookie scope, or `SameSite` | Inspect actual `Cookie` header, host, scheme, and `credentials` |
| SPA `POST` carries cookie yet returns `403` | CSRF token missing/wrong/expired or mismatched session | Inspect form/header, repository, and handler; never disable CSRF |
| Browser reports preflight error | CORS policy rejects origin/method/header/credentials | Fix CORS separately; do not treat as a `SameSite` or CSRF bug |
| `SameSite=None` cookie not stored/sent | Missing `Secure`, non-HTTPS, or third-party cookie policy | Check browser cookie warnings; enforce HTTPS and design fallbacks |
| OAuth redirect returns missing state/session | `Strict` cookie or `POST` callback incompatible with `Lax` | Review redirect mode, site context, and authorization request storage |
| `Lax` still sends cookie from unfamiliar subdomain | Request is **same-site** despite being cross-origin | Retain CSRF tokens and isolate untrusted subdomains |
| `GET` from another site triggers logout | `GET` endpoint mutates state and `Lax` sends cookies | Move logout to `POST` with token; keep `GET` confirmation-only |
| CSRF cookie present yet SPA cannot read it | `HttpOnly` on CSRF cookie, wrong host-only host, or deferred token not issued | Design token-delivery channel/handler properly; never make session cookies readable |
| Raw token from cookie rejected | Handler expects masked/XOR token | Configure handler matching your SPA and Spring Security version |
| System sees two cookies with the same name | Differing `Domain`/`Path` scope or cookie injection | Review duplicate cookie parsing, host-only, `__Host-`, and token design |
| Only one browser fails to log in | Differences in third-party cookie policies or `SameSite` behavior | Reproduce systematically on target browser; never drop CSRF to "fit browser" |
| `Set-Cookie` lacks `SameSite` configured in YAML | Cookie issued by Spring Session, custom serializer, or container | Identify the layer emitting the cookie; inspect responses through proxies |

### 13.1. Pre-Fix Configuration Checklist

- Does the session cookie have the right `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`?
- Is the request actually **same-site** or **cross-site**, and do schemes differ?
- Is it a **top-level `GET` navigation** rather than `POST`/`fetch`/iframe?
- Did the browser actually send the authentication cookie?
- Is the CSRF token sourced from `HttpSession`/`WebSession` or a cookie repository?
- Did the client send the token in the right hidden field/header and raw/masked format?
- Did the request hit the intended security chain and CSRF matcher?
- If involving OAuth redirects or cross-origin frontends/APIs, are CORS and session contexts aligned?
- Did the HTTP error come from authentication, authorization, the CSRF filter, or network/browser layers?
- Do any `GET` actions have unintended business side effects?

Never adopt "disabling CSRF made it work" as the final configuration for cookie-based web apps. That proves only that something is wrong in the token flow or policy, not that CSRF is no longer relevant.

## 14. Self-Assessment Exercises

**Scenario 1 — same-site cross-origin.** `https://blog.example.com` is attacker-controlled while `https://app.example.com` uses a `SameSite=Strict` session cookie. The attacker submits a `POST` from the blog to the app. Is the session cookie guaranteed to be blocked?

**Answer:** **No.** The two origins differ yet may share the same site under schemeful same-site. The app's cookie can still accompany requests to the app; the server must validate CSRF tokens on state-changing actions.

**Scenario 2 — `GET` link from another site.** The cookie uses `SameSite=Lax`; a user clicks a `GET /logout` link from an external website, and the app logs them out immediately. Why is this risky?

**Answer:** `Lax` typically sends cookies on cross-site top-level `GET` navigations. `GET` was used to change state. Logout must use `POST` with a CSRF token; any `GET` endpoint should only display a confirmation page.

**Scenario 3 — same-site cross-origin SPA.** Frontend `https://ui.example.com` calls API `https://api.example.com` with `SameSite=Lax`, yet `fetch` sends no cookies. Is `Lax` blocking because hostnames differ?

**Answer:** Not necessarily. Both hosts can be same-site; the issue may be `fetch` defaulting to `credentials: "same-origin"`, cookie host scope, or CORS. Check `credentials: "include"` and related policies while preserving proper CSRF tokens.

**Scenario 4 — `None` without `Secure`.** The server emits `Set-Cookie: SESSION=...; SameSite=None` over HTTP. Why doesn't the browser accept the cookie as expected?

**Answer:** In modern browsers, `SameSite=None` requires `Secure` and an appropriate secure connection. Use HTTPS properly, inspect real responses, and account for third-party cookie policies.

**Scenario 5 — "`SameSite` is enough."** A team removes CSRF tokens from business `POST`s after enabling `SameSite=Lax`. What is missing from their threat model?

**Answer:** Same-site requests from less-trusted subdomains can still carry cookies; `Lax` permits certain `GET` navigations; login CSRF and legitimate cross-site flows have exceptions; browser policies vary. CSRF tokens continue verifying requests on the server even when cookies are sent.

**Scenario 6 — OAuth callback `POST`.** An app uses `SameSite=Lax` and OAuth `response_mode=form_post`. When the Identity Provider POSTs back to the callback, the pre-login session is no longer recognized. Why?

**Answer:** Cross-site `POST`s typically omit `Lax` cookies. Review how OAuth request state is persisted, the response mode, and required cookie attributes for that architecture—without disabling `state` checks or global CSRF.

**Scenario 7 — deceptive test.** `MockMvc` `POST` with `with(csrf())` passes. Can we conclude `SameSite` blocks every cross-site `POST`?

**Answer:** No. `MockMvc` helpers test server-side CSRF filter logic and do not execute browser `SameSite` cookie algorithms. Browser tests across real sites/contexts are required.

## Conclusion

**`SameSite` is a browser-enforced cookie attribute** that limits auto-sent credentials in cross-site requests. `Strict` restricts most aggressively yet can impact navigation flows; `Lax` balances UX and blocks many cross-site `POST`s while usually still permitting cookies on top-level `GET`s; `None; Secure` supports cross-site integrations yet widens cookie transmission exposure and remains subject to browser policies.

**CSRF tokens are a server-enforced check** on state-changing requests, especially valuable whenever cookies are still sent—such as **same-site yet cross-origin** requests or systems requiring `SameSite=None`. Neither layer replaces the other. Beyond tokens, `GET` endpoints must remain read-only, login/logout must be designed properly, and cookies need `Secure`, `HttpOnly`, and tight host/path scoping.

On **Spring Security Servlet** and **Reactive/WebFlux**, configure `SameSite` where session cookies are actually emitted, retain `CsrfFilter`/`CsrfWebFilter` with appropriate token repositories/handlers, and test both **browser cookie behavior** and **server-side token verification**. This layered approach sits alongside CORS, CSP, HSTS, security headers, HTTP firewall, and session protection in **SPRING_SECURITY_HTTP_PROTECTION**.

## References

- [MDN — Set-Cookie and the SameSite attribute](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Strict`, `Lax`, `None`, `Secure`, cookie prefixes, and compatibility notes.
- [web.dev — SameSite cookies explained](https://web.dev/articles/samesite-cookies-explained): site, same-site, cross-site, and browser scenarios.
- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens, repositories, request handlers, and SPA applications.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF mechanisms for Reactive applications.
- [Spring Framework — CookieWebSessionIdResolver](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html): configuring `WebSession` cookies.
