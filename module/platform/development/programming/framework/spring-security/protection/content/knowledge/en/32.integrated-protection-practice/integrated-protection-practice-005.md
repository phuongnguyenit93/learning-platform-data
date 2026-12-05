# Protecting a WebFlux Application with CSRF and Security Headers

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security across CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; configuring both Servlet and Reactive stacks, testing web attacks, and diagnosing deployment conflicts.  
> **Lesson Goal:** Design, implement, and verify a **Spring WebFlux/Reactive** application using **`WebSession` cookies**, with login forms, JSON APIs, and security headers—specifically protecting **login, data mutations, and logout** with CSRF. Clearly separate Reactive APIs from Servlet APIs to prevent copying mismatched stack configurations.

## 1. Practice Scenario

An account management application is built with **Spring Boot WebFlux + Spring Security Reactive**. Users access it from a browser:

- `GET /`: public landing page.
- `GET /login`: login form.
- `POST /login`: authenticates username/password and creates an authenticated `WebSession`.
- `GET /csrf`: bootstraps the CSRF token for a same-origin or allowed cross-origin SPA.
- `GET /account`: private account page.
- `GET /api/profile`: JSON profile of the current principal.
- `PATCH /api/profile`: updates the display name.
- `POST /api/orders`: creates an order.
- `GET /api/orders/{id}`: reads an order when the user is the owner.
- `GET /admin/reports`: admin page.
- `POST /logout`: terminates `WebSession`/signs out.
- `GET /assets/**`: shared versioned JS/CSS.

Frontend and backend may share the public origin `https://portal.example.test` or be split across `https://app.example.test` and `https://api.example.test` behind a reverse proxy/CDN. **The browser automatically sends session cookies** per host/path/SameSite/credentials policy.

### 1.1. Learning Objectives

After this lesson, learners should be able to:

1. Explain why **WebFlux + JSON APIs** still require CSRF when authenticating with cookies.
2. Build a threat model protecting `WebSession`, CSRF tokens, admin/owner routes, and browser responses.
3. Configure `SecurityWebFilterChain` with `ServerHttpSecurity` for public, authenticated, admin, and default-deny routes.
4. Choose `WebSessionServerCsrfTokenRepository` for forms/sessions or `CookieServerCsrfTokenRepository` when JS genuinely needs to read a cookie token.
5. Materialize and expose CSRF tokens to HTML forms or JSON endpoints via `Mono<CsrfToken>`.
6. Manage the token lifecycle across pre-login, post-login, logout, timeout, and multiple tabs.
7. Enable and verify security headers: CSP, HSTS, frame protection, `nosniff`, cache-control, and `Referrer-Policy` per version.
8. Configure `Secure`, `HttpOnly`, `SameSite`, `Path`, session timeout, and session fixation/logout handling per runtime.
9. Configure allowlisted Reactive CORS for cross-origin frontends without confusing CORS with CSRF.
10. Test via `WebTestClient` using `mockUser()`, `csrf()`, and real HTTP session integration tests.
11. Verify in a real browser behind a TLS edge/CDN: cookies, CSP, HSTS, redirects, caching, and forwarded headers.
12. Diagnose 401/403 errors, missing headers, expired tokens, `OPTIONS` preflight issues, and stale sessions.

**Deliverable:** A defense design spanning **from WebFilter to browser and edge**—not just a compiling `SecurityWebFilterChain` bean.

## 2. Two Primary Protection Boundaries

```mermaid
flowchart TD
    B["Browser HTTPS\nWebSession cookie + form/SPA"] --> E["TLS edge / CDN / ingress\nhost & forwarded trust"]
    E --> N["Reactive Web Server\nReactor Netty or equivalent"]
    N --> F["WebFilterChainProxy\nSecurityWebFilterChain"]
    F --> C["CsrfWebFilter\nCORS, authentication, authorization"]
    C --> H["WebFlux Handler / Controller"]
    H --> S["Reactive service\nowner/tenant authorization"]
    S --> DB[("R2DBC / reactive repository")]
    F --> R["Response headers\nCSP, HSTS, cache, Set-Cookie"]
    R --> E
    E --> B
```

**Browser boundary:** JavaScript and HTML forms can be triggered in cross-origin contexts. Session cookies are **browser auto-attached credentials** per policy; CSRF tokens prove an unsafe request belongs to a protected flow.

**Server/edge boundary:** Browser-supplied data (URLs, IDs, `Origin`, forwarded headers, custom headers) is untrusted until verified against its source; even when authenticated, controllers/services must check **object-level** permissions.

### 2.1. Servlet Config Does Not Translate Mechanically to Reactive

| Servlet / MVC | WebFlux / Reactive |
|---|---|
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `MockMvc` | `WebTestClient` |
| `ForwardedHeaderFilter` | `ForwardedHeaderTransformer` |
| Servlet `StrictHttpFirewall` | Requires coordinated path validation/normalization across Reactive router, server, and edge; does **not** share the same Servlet firewall API |

**Warning:** Adding both `spring-boot-starter-web` and `spring-boot-starter-webflux` may default to MVC depending on config. For this lesson, use a **true WebFlux app** and verify the web application type; never assume reactive security is active merely because WebFlux is on the classpath.

### 2.2. Authentication, CSRF, and Authorization Are Three Checks

For `PATCH /api/profile`:

1. Is the session cookie recognized and authenticated by `WebSession`/security context?
2. Does `CsrfWebFilter` validate the CSRF token against the repository?
3. Which account may this user modify? Is the owner ID taken from the principal/service?
4. Is the body valid, and are there XSS/output encoding risks?
5. Do response cache/header policies fit public browsers?

A 403 status alone does not tell you which layer rejected the request; distinguish auth, CSRF, authorization, and edge blocks.

## 3. Threat Model for a Reactive Browser App

| Asset | Risk | Defense |
|---|---|---|
| WebSession cookie | Session hijack, wrong scope sending, session fixation | HTTPS, Secure/HttpOnly/SameSite, runtime rotation, timeout/logout |
| CSRF token | Cross-site unsafe requests | `CsrfWebFilter`, per-session token, token lifecycle |
| Login | Login CSRF, credential stuffing | POST + CSRF, password encoder, risk-based rate limit/MFA |
| Logout | Forced logout via GET/cross-site POST | POST + CSRF, invalidate `WebSession` |
| Profile/orders | IDOR, horizontal privilege escalation | Principal-bound service queries, owner/tenant auth |
| HTML pages | XSS, clickjacking, mixed content | Output encoding, CSP, frame protection |
| Browser APIs | Cross-origin read exposure | CORS allowlist, no wildcard credentials |
| Static assets | Dependency/content injection | Versioning/hashes, CSP `script-src`/`style-src` |
| Private responses | CDN cache leaks User A's data to User B | `no-store` + cache bypass |
| External URL/redirect | Host poisoning, downgrade, wrong prefix | Trusted forwarding, canonical URL/TLS |
| URI/path | Inconsistent decoding/normalization | Edge/server reject ambiguous paths; route tests |
| Diagnostics | Session ID/CSRF token leaked in logs | Redaction, correlation IDs |

### 3.1. CSRF Still Exists Even When APIs Return JSON

Do not equate "WebFlux is non-blocking" or "API returns `application/json`" with statelessness. If the server authenticates requests via a **`WebSession` cookie**, browsers can send that cookie without another site's JavaScript ever reading the cookie value.

A cross-site HTML form can dispatch certain POSTs that CORS does not block from being sent. Therefore unsafe methods using browser auto-credentials still require CSRF.

### 3.2. When Can CSRF Be Exempted?

A separate **Bearer-only machine API** accepting only `Authorization: Bearer` with zero cookie auth fallback can exempt CSRF by route/chain, because browsers do not auto-attach bearer headers to HTML forms. However, if a Bearer JWT lives inside a cookie or has a cookie fallback, CSRF risk remains.

In this lesson, **do not disable CSRF** for `POST /login`, `POST /logout`, `PATCH /api/profile`, or `POST /api/orders`.

## 4. Route Matrix and Security Contract

| Method | Path | Auth | Authorization | CSRF | Cache |
|---|---|---|---|---|---|
| GET | `/` | Public | Public | Not for safe GET | Content-dependent |
| GET | `/assets/**` | Public | Public | No | Cache versioned assets |
| GET | `/login` | Public | Public | No; HTML POST form needs token | `no-store` if carrying token |
| GET | `/csrf` | Public | Token bootstrap per WebSession | No | **`no-store` + CDN bypass** |
| POST | `/login` | Anonymous form flow | Authentication provider | **Yes** | `no-store` |
| GET | `/account` | Session | Authenticated | No | **`no-store`** |
| GET | `/api/profile` | Session | Authenticated/owner | No | **`no-store`** |
| PATCH | `/api/profile` | Session | Current owner | **Yes** | `no-store` |
| POST | `/api/orders` | Session | Business permission | **Yes** | `no-store` |
| GET | `/api/orders/{id}` | Session | Owner/role | No | **`no-store`** |
| GET | `/admin/reports` | Session | `ROLE_ADMIN` | No | `no-store` |
| POST | `/logout` | Session | Logout | **Yes** | `no-store` |
| OPTIONS | Allowed browser CORS routes | Preflight | Origin/method/headers | Browser preflight requires no token | Do not cross-cache variants |
| Any other route | `/**` | Undefined contract | **Deny by default** | Per method | Not public by default |

**Mandatory:** HTTP `GET`/`HEAD` must never trigger sensitive side effects. If a GET performs "delete/create/update" semantics, the default CSRF filter will not protect it.

### 4.1. Public Routes Still Need Security Filters

`permitAll` is an authorization rule; it does **not** remove `CsrfWebFilter` or security headers. Never bypass the entire chain for `/assets/**` or `/login` just because they are public unless there is a reviewed reason.

### 4.2. Domain Authorization Lives Beyond Matchers

`/api/orders/{id}.authenticated()` does not prove User A can read User B's order. Services/repositories must query by ID + owner/tenant (or check permissions post-lookup) and never let shared caches mix user data.

## 5. Choosing Stack and Dependencies

This lesson uses **Spring Boot 3.x + Spring Security 6.x + WebFlux + Java 17+** as its baseline; match APIs to your real version, especially Spring Boot 4.x/Spring Security 7.x.

Illustrative Maven dependencies:

```xml
<!-- Choose WebFlux; do not add spring-boot-starter-web just to get MVC APIs. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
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

If rendering HTML with Thymeleaf/WebFlux templates, add the matching template starter. If using R2DBC, add its driver/dependencies. **Do not use blocking JPA repositories** on reactive request paths as a default shortcut; while this is not a performance lesson, blocking code has real operational consequences.

### 5.1. Assumed Application Structure

```text
ReactiveSecurityConfig
  -> SecurityWebFilterChain
  -> PasswordEncoder / ReactiveUserDetailsService
  -> CSRF repo + CORS source + header config

PageController
  GET /login, /account
CsrfBootstrapController
  GET /csrf -> Mono<CsrfDto>
ProfileController
  GET/PATCH /api/profile
OrdersController
  POST /api/orders
  GET /api/orders/{id}
AdminController
  GET /admin/reports

ProfileService / OrderService
  reactive data/owner authorization
```

A `ReactiveUserDetailsService` or authentication provider must be configured; the security chain snippet does not create a user/password database by itself.

## 6. SecurityWebFilterChain: Baseline Configuration

```java
package example.webflux.security;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET,
                    "/", "/login", "/csrf", "/assets/**", "/error")
                    .permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .pathMatchers("/account/**", "/api/**")
                    .authenticated()
                .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "style-src 'self'; " +
                        "connect-src 'self'; " +
                        "img-src 'self' data:; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "form-action 'self'; " +
                        "frame-ancestors 'none'"))
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(1))
                    .includeSubdomains(false)))
            .build();
    }
}
```

**This is a WebFlux illustrative skeleton** needing authentication sources, controllers/routes, templates, and tests. Specifically:

- Default `formLogin` fits HTML form authentication and issues redirects.
- Default `logout` uses POST logout and CSRF semantics; test POST explicitly.
- `csrf(Customizer.withDefaults())` preserves unsafe-request protection (already enabled by default, stated explicitly to lock the contract).
- `headers(...)` adds CSP and configures HSTS with a demo TTL; other default headers remain active unless disabled.
- `anyExchange().denyAll()` prevents new endpoints from becoming public accidentally.
- `/api/**.authenticated()` only protects HTTP access; services still enforce owner/tenant checks.
- HSTS depends on public HTTPS recognition/trusted forwarding and clear header ownership.
- If frontend assets rely on inline scripts/styles, this CSP blocks them; externalize assets or use properly designed nonces/hashes.

### 6.1. Why Not Use `HttpSecurity`?

`ServerHttpSecurity` configures the WebFlux `WebFilter` chain. Servlet `HttpSecurity` produces a Servlet `SecurityFilterChain`, not Reactive. MVC examples using `HttpServletRequest`/`HttpSession` will not test or protect a WebFlux runtime.

### 6.2. Why Choose Default Deny?

A newly added `GET /debug/export` controller will not become accessible automatically. The author must consciously classify it as public, role-restricted, or authenticated and update matchers and tests. Other apps may use `anyExchange().authenticated()`, but in this lab **`denyAll`** surfaces gaps cleanly.

### 6.3. Role Policy

`hasRole("ADMIN")` normally requires authority `ROLE_ADMIN`. If an identity provider supplies `SCOPE_admin` or a custom `roles` claim, map authorities explicitly per contract. Never treat an arbitrary token scope as a `WebSession` admin role automatically.

### 6.4. Multiple SecurityWebFilterChains

If the same application also exposes a Bearer-only machine API at `/api/m2m/**`:

- Create a dedicated `@Order(1)` chain with `securityMatcher` via `PathPatternParserServerWebExchangeMatcher`, Resource Server, and `NoOpServerSecurityContextRepository` where appropriate.
- Exempt CSRF on the machine chain **only** when zero cookie fallback exists.
- Put the browser chain at `@Order(2)`, with CSRF enabled and fallback deny.
- Test that browser cookie-only calls to the machine API return 401 even when logged in.
- Test that invalid Bearer + valid cookie does not fall back.
- Never apply `csrf.disable()` across the entire WebFlux app just for m2m endpoints.

This lesson focuses on the **browser WebFlux chain**; the Bearer-only chain is an integration boundary to keep in mind.

## 7. CSRF on WebFlux: Underlying Mechanism

Reactive Spring Security uses `CsrfWebFilter` and a `ServerCsrfTokenRepository` to generate, store, and load expected tokens. For `WebSession` browser flows, the standard repository is `WebSessionServerCsrfTokenRepository`.

When an unsafe request arrives:

1. Determine whether the method/path requires CSRF validation.
2. Load the expected token via the reactive repository.
3. Resolve the submitted token from the request header or parameter.
4. Compare tokens using the version's request handler/repository mechanism.
5. If missing or invalid, reject before the handler mutates state.
6. If valid, the request still must pass authentication, authorization, and domain permissions.

### 7.1. Safe vs. Unsafe Methods

Under the default CSRF matcher, safe methods (`GET`, `HEAD`, `OPTIONS`, `TRACE`) do not require a token, whereas `POST`, `PUT`, `PATCH`, and `DELETE` require a token when CSRF is enabled.

**Therefore**:

- `GET /csrf` can bootstrap a token without demanding one.
- `POST /login` requires a token even before the user is authenticated.
- `PATCH /api/profile` requires both a token and a session.
- `POST /logout` requires a token.
- `GET` must never mutate sensitive state.

Never expose a GET endpoint "for UI convenience" that performs state changes expecting the default CSRF filter to protect it.

### 7.2. Tokens You Should Never Roll Yourself

Do not generate `UUID.randomUUID()` in a controller and compare headers in a service without proper repository/session binding and lifecycle handling. Never use a hardcoded shared token across users, store tokens in global static variables, or assume raw tokens always follow one fixed string format.

### 7.3. Repository Storage vs. Transport

`ServerCsrfTokenRepository` manages the expected token on the server. On the wire, the token may travel via:

- A hidden field in an HTML form.
- A JSON response from `GET /csrf`.
- A separate `XSRF-TOKEN` cookie (if using the cookie repository).
- Response headers or bootstrapped HTML per reviewed contract.

**Never conflate the CSRF token's transport with the authentication session cookie.**

## 8. Using WebSessionServerCsrfTokenRepository

For WebFlux forms or SPAs bootstrapping via `GET /csrf`, a session-backed repository is an easy-to-audit baseline:

- The expected CSRF token is tied to `WebSession`.
- The session cookie identifies the session, while the CSRF token must also be sent via header or form.
- JavaScript never needs to read the session cookie.
- Avoids opening a JS-readable cookie solely to pass CSRF tokens.
- Spring Security uses reactive APIs, never touching `HttpSession`.

Explicit configuration (if pinning the choice):

```java
import org.springframework.security.web.server.csrf
    .WebSessionServerCsrfTokenRepository;

// Inside ServerHttpSecurity configuration in WebFlux:
http.csrf(csrf -> csrf.csrfTokenRepository(
    new WebSessionServerCsrfTokenRepository()
));
```

This is a config snippet inside `ServerHttpSecurity`, not a standalone bean with imports/authorization. WebFlux defaults may already use an equivalent repository; configuring it explicitly helps lock down the contract.

### 8.1. Per-Session Tokens Need Not Change on Every GET

The repository may return the same expected token within a single `WebSession`. Do not write tests asserting that every `GET /csrf` produces a new string. Verify instead that:

- A token is present and accepted within that session.
- A token from another session is rejected.
- Old tokens after login, logout, or session invalidation follow the runtime version's lifecycle rules.
- Tokens are never cross-served across users by a CDN.

### 8.2. Token Bootstrap May Materialize a WebSession

`GET /csrf` generally needs to materialize the token and may create a `WebSession`/cookie when backed by `WebSession`. That does **not** mean the user is authenticated. An anonymous `WebSession` may be necessary for login CSRF.

If a session already exists, responses do not have to emit a new `Set-Cookie`.

## 9. Reactive GET /csrf for SPAs

A clean endpoint for an SPA to obtain a CSRF token before `POST /login` and after authentication state transitions.

### 9.1. DTO Without Exposing WebSession Internals

```java
package example.webflux.api;

public record CsrfDto(
    String headerName,
    String parameterName,
    String token
) {}
```

Include only the fields the frontend needs. Never return session IDs, usernames/passwords, authentication objects, or internal security contexts.

### 9.2. Reactive Controller

```java
package example.webflux.api;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfDto>> csrf(ServerWebExchange exchange) {

        // CsrfWebFilter attaches Mono<CsrfToken> to exchange attributes.
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "Reactive CSRF token attribute missing"));
        }

        return tokenMono.map(t -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfDto(
                t.getHeaderName(),
                t.getParameterName(),
                t.getToken())));
    }
}
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "headerName": "X-CSRF-TOKEN",
  "parameterName": "_csrf",
  "token": "<token-issued-for-this-WebSession>"
}
```

**Note:** Exact `headerName`/`parameterName`/`token` values depend on the repository/handler and version; avoid hardcoding outside the contract. The endpoint may emit `Set-Cookie: SESSION=...` when initializing a `WebSession`, though not every GET must set a cookie.

### 9.3. Why Subscribing to the Mono Is Essential

Reactive streams are lazy. If code grabs the attribute without subscribing or mapping the token, token generation/saving may never execute. Returning `Mono<ResponseEntity<...>>` ensures the framework subscribes and materializes the token when writing the response.

### 9.4. Never Put `GET /csrf` in a Public Cache

The token endpoint is **anonymously accessible**, not **shared-cacheable**:

- `Cache-Control: no-store`.
- CDN bypasses `/csrf`.
- Never log raw tokens at ingress/WAF/APM.
- CORS allowlists only trusted frontend origins.
- Never expose tokens with wildcard ACAO + credentials.
- Never shared-cache HTML/SPA bootstrap payloads containing embedded tokens.

**Anonymously accessible** enables login; it does not grant arbitrary external origins permission to read the token in a browser.

## 10. Server-Rendered Forms in WebFlux: Putting Tokens in HTML

When WebFlux renders Thymeleaf or another reactive template engine, confirm the token appears in the final rendered HTML form. **Do not assume** every automatic hidden-field behavior from Spring MVC/Servlet works identically in WebFlux.

### 10.1. Controller Exposing Token to the Model

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class LoginPageController {

    @GetMapping("/login")
    Mono<Rendering> login(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF token missing"));
        }

        return tokenMono.map(token ->
            Rendering.view("login")
                .modelAttribute("_csrf", token)
                .build());
    }
}
```

`Rendering` is part of the WebFlux view API. Functional WebFlux routes or other Thymeleaf setups may supply model attributes differently; always inspect the final HTML.

### 10.2. HTML Template with Hidden CSRF Input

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
    <form method="post" th:action="@{/login}">
      <input type="hidden"
             th:name="${_csrf.parameterName}"
             th:value="${_csrf.token}">

      <label for="username">Username</label>
      <input id="username" name="username" required
             autocomplete="username">

      <label for="password">Password</label>
      <input id="password" name="password" type="password"
             autocomplete="current-password" required>

      <button type="submit">Sign In</button>
    </form>
  </main>
</body>
</html>
```

**Verify rendered output:** Input name/token resolve cleanly from `CsrfToken`, leaving no raw template expressions. If your template integration **already auto-injects the CSRF field**, do not blindly insert a duplicate field; pick one clear mechanism and test form parsing.

### 10.3. Logout Forms Also Need a Token

```html
<form method="post" th:action="@{/logout}">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Sign Out</button>
</form>
```

Pages rendering a logout form need `_csrf` in the model by the same mechanism. Never swap it for `<a href="/logout">` or enable GET logout just for a clickable link.

### 10.4. JSON API Forms vs. HTML Forms Use Different Transports

- HTML forms submit the token as a hidden parameter.
- SPAs normally submit the token in the `X-CSRF-TOKEN` header.
- Spring's CSRF filter does not parse JSON request bodies looking for an arbitrary `_csrf` field.
- Depending on the request handler/version, tokens rendered into HTML may use masking/XOR; test the actual integration.
- Form POSTs must still pass authentication, authorization, and validation.

## 11. Fetch-Based SPAs: Tokens Before and After Authentication

For a same-origin SPA at `https://portal.example.test`, design the token lifecycle:

```mermaid
stateDiagram-v2
    [*] --> NoToken
    NoToken --> AnonymousToken: GET /csrf (T0)
    AnonymousToken --> AuthenticatedNeedToken: POST /login + T0
    AuthenticatedNeedToken --> AuthenticatedToken: GET /csrf (T1)
    AuthenticatedToken --> AuthenticatedToken: PATCH /api/profile + T1
    AuthenticatedToken --> AnonymousNeedToken: POST /logout + T1
    AnonymousNeedToken --> AnonymousToken: GET /csrf (T2)
```

**T0/T1/T2 are logical labels**, not guarantees that every GET or transition emits a brand-new string. Test that the server accepts the post-transition token and rejects stale tokens per your repository/handler semantics.

### 11.1. Same-Origin JavaScript Client

```javascript
let csrf = null;

async function fetchCsrf() {
  const response = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });
  if (!response.ok) throw new Error("Unable to fetch CSRF");

  const body = await response.json();
  if (!body.token || !body.headerName) {
    throw new Error("Invalid CSRF response contract");
  }
  csrf = { token: body.token, headerName: body.headerName };
  return csrf;
}

async function postLogin(username, password) {
  await fetchCsrf(); // T0 before login.

  const response = await fetch("/login", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body: new URLSearchParams({ username, password })
  });

  if (!response.ok) throw new Error("Login failed");
  csrf = null;         // Old token may have expired.
  await fetchCsrf();   // T1 for the next unsafe request.
}

async function patchProfile(displayName) {
  if (!csrf) await fetchCsrf();

  const response = await fetch("/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    // 403 may also be authorization, WAF, or expired token.
    // Do not blindly retry mutations infinitely.
    throw new Error("Unable to update profile");
  }
}

async function postLogout() {
  if (!csrf) await fetchCsrf();

  const response = await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: { [csrf.headerName]: csrf.token }
  });

  if (!response.ok) throw new Error("Logout not confirmed");
  csrf = null;
  await fetchCsrf();   // T2 if the SPA does not reload the page.
}
```

### 11.2. Warning About Default WebFlux `formLogin` Redirects

`formLogin(Customizer.withDefaults())` returns **302 redirects** to post-login or error pages. `fetch` follows redirects in browser-defined ways, so `response.ok` alone does not prove authentication succeeded.

Give the frontend a clear contract by picking one model:

- **HTML redirect flow:** traditional form submission/navigation; the browser handles 302 and renders the session page.
- **SPA status API flow:** customize reactive `ServerAuthenticationSuccessHandler`/`ServerAuthenticationFailureHandler` to emit 204/401 (and similarly a logout success handler), then verify token refresh.

Never build a custom REST controller that checks passwords and writes `WebSession` manually just to dodge form-login filters.

### 11.3. Example Success/Failure Handlers for SPAs (When Needed)

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.WebFilterExchange;
import org.springframework.security.web.server.authentication
    .ServerAuthenticationSuccessHandler;
import org.springframework.security.web.server.authentication
    .ServerAuthenticationFailureHandler;

ServerAuthenticationSuccessHandler success = (web, auth) -> {
    var response = web.getExchange().getResponse();
    response.setStatusCode(HttpStatus.NO_CONTENT);
    response.getHeaders().setCacheControl("no-store");
    return response.setComplete();
};

ServerAuthenticationFailureHandler failure = (web, ex) -> {
    var response = web.getExchange().getResponse();
    response.setStatusCode(HttpStatus.UNAUTHORIZED);
    response.getHeaders().setCacheControl("no-store");
    return response.setComplete();
};

// Wire into:
// .formLogin(login -> login
//     .authenticationSuccessHandler(success)
//     .authenticationFailureHandler(failure))
```

This is a **config fragment** to embed in chain setup, not an independently compilable Java class. You still need an authentication manager/user store and cookie/session lifecycle tests.

### 11.4. Do Not Auto-Retry Mutations After 403

A 403 may signal CSRF, missing roles/ownership, or a network drop after side effects already ran. The frontend may fetch a new token and ask the user to confirm, but never automatically replay `POST /api/orders` or `PATCH` indefinitely.

## 12. WebSession Cookie, Timeout, and Logout

Typical Spring Boot WebFlux settings for public HTTPS (verify for your version):

```yaml
server:
  reactive:
    session:
      timeout: 20m
      cookie:
        name: SESSION
        secure: true
        http-only: true
        same-site: lax
        path: /
```

**Verify at runtime:** Spring Session, custom `WebSessionIdResolver` beans, Netty/proxy configs, and Boot versions determine the final cookie name and flags. These properties express an **illustrative policy**, not a guarantee across every infrastructure.

### 12.1. Required Auth Cookie Attributes

```http
Set-Cookie: SESSION=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Effect | Does Not Replace |
|---|---|---|
| `Secure` | Browser sends only over HTTPS per spec | CSRF, authorization |
| `HttpOnly` | JavaScript cannot read session ID | Browser auto-sending |
| `SameSite=Lax` | Blocks many cross-site cookie sends | CSRF token |
| `SameSite=Strict` | Stronger cross-site restriction | Can break SSO/deep links |
| `SameSite=None` | Permits cross-site contexts (requires Secure) | Browser third-party cookie restrictions |
| `Domain` | Host/subdomain transmission scope | App-to-app authorization |
| `Path` | URL path transmission scope | Authorization boundary |
| `Max-Age` | Browser cookie retention time | Server session timeout |

### 12.2. Host-Only Cookies

Never set `Domain=.example.test` merely because multiple company subdomains exist. Unless sharing is explicitly required, host-only cookies shrink the attack surface from compromised subdomains. Broad `Domain`/`Path` values require security review.

### 12.3. Session Fixation

Goal: post-login, any pre-authentication session ID cannot continue acting as an authenticated session. WebFlux security/session implementations have version-specific semantics and may rotate session IDs. **Verify** session IDs before and after auth success—do not try to copy Servlet's `sessionManagement().sessionFixation().changeSessionId()` DSL, which has no direct equivalent here.

### 12.4. Logout Means Destroying the Session

After `POST /logout` with a valid token:

1. Security context is no longer authenticated.
2. `WebSession`/session repository reflects logged-out state per contract.
3. Cookie clearing/expiry uses matching name, path, and domain.
4. `GET /account` or `/api/profile` with the old session returns no private data.
5. CDNs do not serve cached private HTML/JSON from the prior session.
6. Frontend drops old CSRF tokens and bootstraps a fresh one if staying on the login view.

With distributed Spring Session, logout must remove state in the shared session store, not just on one instance.

### 12.5. Session Timeout and Multiple Tabs

- Tab A logs out, Tab B holds an old CSRF token: unsafe requests must not execute.
- Session timeout invalidates server acceptance even if the browser still holds the cookie.
- Re-login may create or rotate `WebSession`, requiring token refresh.
- Frontend must handle 401/403 by root cause rather than disabling CSRF to avoid UX issues.
- Never log raw session cookies, even in test artifacts.

## 13. Conditional Alternative: CSRF Cookie Repository for SPAs

Some SPA frameworks expect JavaScript to read an `XSRF-TOKEN` cookie and send an `X-XSRF-TOKEN` header:

```http
Set-Cookie: XSRF-TOKEN=<csrf-token>; Path=/; Secure; SameSite=Lax
X-XSRF-TOKEN: <csrf-token>
```

**This is not the session cookie.** The `WebSession` `SESSION` cookie must remain `HttpOnly=true`.

### 13.1. CookieServerCsrfTokenRepository

```java
import org.springframework.security.web.server.csrf
    .CookieServerCsrfTokenRepository;

CookieServerCsrfTokenRepository repo =
    CookieServerCsrfTokenRepository.withHttpOnlyFalse();

// Inside ServerHttpSecurity:
// http.csrf(csrf -> csrf.csrfTokenRepository(repo));
```

Choose the cookie repository only when the frontend genuinely requires reading tokens from cookies. For WebFlux SPAs, **`GET /csrf` JSON backed by `WebSession`** is usually simpler and avoids exposing a JS-readable cookie.

### 13.2. Deferred Tokens and XOR Masking by Spring Security Version

Modern Spring Security releases use deferred CSRF tokens and BREACH-mitigating request handlers. With a cookie repository:

- The raw token in `XSRF-TOKEN` may differ from the masked token rendered in HTML.
- Clients send the plain cookie token in `X-XSRF-TOKEN`.
- Your version's request handler must reconcile plain headers vs. masked form/attribute tokens properly.
- Tokens may be cleared or re-issued during login/logout flows.
- If adding a cookie repo causes POSTs to return 403, inspect **handler + token lifecycle** instead of disabling CSRF.

**Never copy Servlet request handlers** (`CsrfTokenRequestHandler` and `XorCsrfTokenRequestAttributeHandler`) into WebFlux; if customizing Reactive handling, use `ServerCsrfTokenRequestHandler` and version-specific APIs per documentation.

### 13.3. Host-Only CSRF Cookies and Cross-Subdomain SPAs

If the API at `api.example.test` issues a host-only `XSRF-TOKEN` cookie, JS at `app.example.test` **cannot read it** via `document.cookie`. Never broaden `Domain=.example.test` just to fix that, as it changes the trust boundary across subdomains.

A cleaner approach: the `app` SPA calls `GET https://api.example.test/csrf` with `credentials: "include"` and an exact CORS allowlist to receive JSON while keeping the auth session cookie `HttpOnly`.

### 13.4. Avoid Homegrown Double-Submit Cookies

Naive "cookie value equals header value" checks without session binding/HMAC and cookie-injection threat modeling introduce risks. Prefer official repositories; any custom double-submit scheme requires security review plus tests for subdomain cookie injection, path collisions, and rotation.

## 14. Reactive CORS: Allow Only Necessary Frontend Origins

If the SPA shares the API's origin, **do not** enable CORS just to call `/api/profile`. When `https://app.example.test` calls `https://api.example.test`, it is **cross-origin** even if same-site. Browser `fetch` requires `credentials: "include"` for cookies, and the backend requires explicit CORS.

### 14.1. Per-Route CORS Policy

| Route | Allowed Origin | Credentials |
|---|---|---|
| `/csrf` | `https://app.example.test` | Yes when bootstrapping session |
| `/login` | `https://app.example.test` | Yes for browser cookie login |
| `/logout` | `https://app.example.test` | Yes |
| Browser `/api/**` | `https://app.example.test` | Yes |
| `/admin/**` | Separate admin origin if that frontend exists | Per session + role |
| `/actuator/**` | No browser CORS by default | No |
| `/api/m2m/**` | No browser CORS by default | Bearer-only services |
| Undeclared | None | No |

**Never combine `allowedOriginPatterns("*")` with `allowCredentials(true)`.** Spring reflects matched origins for patterns, allowing any origin to read credentialed responses. Use an exact allowlist.

### 14.2. Reactive CorsConfigurationSource

```java
package example.webflux.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive
    .UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(
            List.of("https://app.example.test"));
        cfg.setAllowCredentials(true);
        cfg.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE"));
        cfg.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
        cfg.setExposedHeaders(List.of("X-Request-ID"));
        cfg.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/**", cfg);
        source.registerCorsConfiguration("/csrf", cfg);
        source.registerCorsConfiguration("/login", cfg);
        source.registerCorsConfiguration("/logout", cfg);
        return source;
    }
}
```

This example assumes a **browser-only `/api/**`** WebFlux app. If the app also serves Bearer-only or admin APIs, **narrow route CORS configs** rather than registering `/api/**` globally. Origin lists should come from fail-closed per-environment configuration (local/staging/prod); hardcoding here illustrates semantics only.

### 14.3. Integrating into ServerHttpSecurity

```java
import org.springframework.security.config.Customizer;
import org.springframework.web.cors.reactive
    .UrlBasedCorsConfigurationSource;

// Inside the SecurityWebFilterChain bean:
http.cors(cors -> cors.configurationSource(corsSource));
http.csrf(Customizer.withDefaults());
```

Preflight requests usually carry no authenticated `WebSession` cookie, so CORS must execute **before** login-enforcing security rules. Never use `permitAll()` on `OPTIONS` as a substitute for emitting ACAO/ACAM/ACAH headers.

### 14.4. Do Not Register Duplicate CORS Owners

Running a global `CorsWebFilter`, `ServerHttpSecurity.cors`, and an ACAO-emitting ingress simultaneously causes:

- Duplicate `Access-Control-Allow-Origin` headers.
- Correct headers on 200 but broken headers on 401/403.
- CDN reflecting origins outside the allowlist.
- Edge passing preflights for routes the backend rejects.
- Origins gaining read access to unintended APIs.

Designate one owner, keep policy consistent, and test viewer responses.

### 14.5. CORS Does Not Replace CSRF

An allowed `Origin` + authenticated cookie **missing a CSRF token** on `PATCH /api/profile` must still receive 403 with zero side effects. Passing preflight only lets the browser **attempt** the actual request; it is not authentication.

## 15. Security Headers in WebFlux

Reactive Spring Security adds default security headers to responses traversing the security chain. Because defaults vary across versions, explicitly define your policy:

| Header | Purpose | WebFlux Notes |
|---|---|---|
| `Content-Security-Policy` | Restricts JS/CSS/connect/form/frame sources | **Configure explicitly**; do not expect a complete default |
| `Strict-Transport-Security` | Browser remembers HTTPS for the host | Effective only over valid HTTPS |
| `X-Content-Type-Options: nosniff` | Mitigates MIME sniffing | Verify on JS/CSS/JSON |
| `X-Frame-Options: DENY` | Prevents clickjacking | Pair with CSP `frame-ancestors` |
| `Cache-Control` | Prevents storing/shared-caching private data | Origin and CDN must agree |
| `Referrer-Policy` | Limits leaking URLs/query tokens externally | Set explicitly per risk |
| `Permissions-Policy` | Restricts browser capabilities | Often added by app or edge |
| `Cross-Origin-Opener-Policy` | Isolates browsing context | Check compatibility with OAuth popups |
| `Cross-Origin-Resource-Policy` | Restricts cross-origin resource reuse | Check static/media embedding needs |
| `Cross-Origin-Embedder-Policy` | Cross-origin isolation | May affect third-party assets |

**CSP does not replace output encoding; HSTS does not replace CSRF; `nosniff` is not authorization; CORS does not replace sessions.** These layers reinforce one another.

### 15.1. Defaults Do Not Equal a Complete Policy

Spring Security supplies baseline security headers, yet **never assume CSP, `Referrer-Policy`, `Permissions-Policy`, or COOP/COEP/CORP match your requirements by default**. Inspect headers on the actual final response.

### 15.2. Never Disable All Headers

Anti-pattern:

```java
// DO NOT use just because one header conflicts with the frontend.
http.headers(ServerHttpSecurity.HeaderSpec::disable);
```

Disabling headers drops `nosniff`, frame protection, cache control, HSTS, and other protections together. Adjust only the specific policy after diagnosing the conflict and running regression tests.

## 16. Content Security Policy for HTML/SPAs

Example header suitable for an SPA with same-origin assets:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

- `default-src 'self'`: fallback source restriction.
- `script-src 'self'`: loads JS only from same origin per policy; inline JS blocked by default.
- `style-src 'self'`: same-origin CSS.
- `connect-src 'self'`: permits `fetch`, XHR, and WebSockets to the same origin.
- `img-src 'self' data:`: permits data-URI images as needed; review actual requirements.
- `object-src 'none'`: blocks plugin objects.
- `base-uri 'self'`: reduces base-URL injection risk.
- `form-action 'self'`: restricts form submissions to same origin.
- `frame-ancestors 'none'`: prevents embedding in iframes.

### 16.1. CSP and Cross-Origin APIs

If an SPA at `https://app.example.test` calls `https://api.example.test`, **the SPA page's CSP** needs `connect-src 'self' https://api.example.test`. The API still needs a CORS allowlist for the app origin; these two policies are independent.

If CSP blocks the call, the request never reaches the backend; do not tweak `CorsConfiguration` when DevTools reports a `connect-src` violation.

### 16.2. Inline Scripts and Event Handlers

If the frontend uses inline scripts or `onclick=...`, `script-src 'self'` blocks them. Preferred order:

1. Move JS into versioned/hashed external same-origin files.
2. If inline scripts are unavoidable, design a proper nonce or hash lifecycle.
3. Never add blanket `'unsafe-inline'`/`'unsafe-eval'` just to silence CSP errors.
4. Roll out report-only mode and inspect violations under control.

### 16.3. CSP Report-Only Before Enforcement

Use `Content-Security-Policy-Report-Only` to observe violations before enforcing. Remember report-only **does not block attacks**, and violation reports may include sensitive URLs or snippets—apply retention limits, rate limits, and redaction. Enforce once stable and keep monitoring.

### 16.4. Frame Protection and Clickjacking

`frame-ancestors 'none'` complements or supersedes `X-Frame-Options: DENY` in modern browsers. If trusted partner embedding is needed, allowlist specific origins in `frame-ancestors` with compatible XFO rather than opening the entire domain.

### 16.5. XSS Can Still Steal CSRF Tokens

Same-origin XSS can fetch `GET /csrf` and issue unsafe requests. Even with an `HttpOnly` session cookie, XSS can act on the user's behalf. Output encoding/sanitization, CSP, and dependency hygiene remain essential.

## 17. HSTS: Real HTTPS Behind a Proxy

Example HSTS header:

```http
Strict-Transport-Security: max-age=86400
```

Spring Security emits HSTS when the request is recognized as HTTPS per policy. However, when TLS terminates at the edge and WebFlux sees internal HTTP:

```text
Browser HTTPS https://portal.example.test
    -> TLS edge
    -> HTTP http://reactive.internal:8080
    -> WebFlux ServerWebExchange
```

Without a **trusted forwarded scheme**, redirects, absolute URLs, and HSTS headers can break.

### 17.1. What Does HSTS Mean?

- Browsers remember to require HTTPS for the host once received over a **valid HTTPS connection**.
- `includeSubDomains` affects every subdomain; never enable without a full subdomain inventory.
- `preload` is a long-lived domain-wide commitment requiring strict process and criteria.
- HSTS does not encrypt the edge→backend hop.
- HSTS does not prevent CSRF or XSS.
- `max-age=86400` is a demo/rollout TTL, not automatically a final production policy.

### 17.2. Designate One HSTS Owner

Choose either:

- **TLS edge/CDN** emits HSTS across all public HTTPS responses.
- **Spring Security WebFlux** emits it when secure request state is accurately detected.

Avoid conflicting policies from both layers. Test origin responses, CDN HIT/MISS, 302s, 4xxs, and public HTTPS paths.

### 17.3. Never Disable HSTS Just to Stop a Redirect Loop

If the public browser uses HTTPS while Spring thinks it is HTTP due to bad headers, fix the trusted forwarded strategy/edge scheme. Inspect `Location` and scheme across hops rather than stripping HTTPS enforcement.

## 18. Referrer-Policy and Other Headers

Apps with email verification, password resets, or OAuth callbacks may carry tokens/state in URLs. Choose a `Referrer-Policy` that minimizes URL leakage to external origins.

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Adjust per sensitivity; on pages holding URL tokens, consider `no-referrer`, short-lived one-time tokens, and avoiding unnecessary third-party resource loads.

### 18.1. `X-Content-Type-Options`

`X-Content-Type-Options: nosniff` prevents unintended MIME sniffing. Always serve static JS/CSS with accurate `Content-Type` headers rather than relying on `nosniff` to paper over a misconfigured static server.

### 18.2. `Permissions-Policy`

Example if the app needs no camera/microphone/location:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Adds browser capability restrictions unrelated to CSRF/sessions. Check browser support and feature requirements before applying.

### 18.3. COOP/COEP/CORP

Cross-origin isolation headers affect OAuth popups, `window.opener`, web workers, and third-party scripts/media. Never enable them blindly just to "check off all security headers" without threat modeling and compatibility tests.

## 19. Cache-Control for Private WebFlux Responses

`GET /api/profile` is a safe request returning private data. Require:

```http
Cache-Control: private, no-store
```

In a Reactive controller, set it explicitly:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

Mono<ResponseEntity<ProfileDto>> readProfile(...) {
    return profileService.currentProfile(...)
        .map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(p));
}
```

This is a **handler fragment**; `ProfileDto`, `profileService`, and parameters belong to the app. `no-store` is essential on private routes; `private` can be added per policy without replacing `no-store`.

### 19.1. CDN Bypass Is Mandatory

A CDN can return a cache HIT **before WebFlux `SecurityWebFilterChain` ever executes**. Once a private response is cached and served to another user, Spring Security has no chance to enforce permissions.

Cache partitioning:

| Route | Policy |
|---|---|
| `/assets/app.<hash>.js` | Public cache TTL/immutable when fingerprinted |
| `/csrf` | **`no-store` + CDN BYPASS** |
| `/login`/`/logout` | Never shared-cache auth/token responses |
| `/account` | `no-store` + CDN BYPASS |
| `/api/profile`, `/api/orders/**` | `no-store` + CDN BYPASS |
| `/admin/**` | `no-store` + CDN BYPASS |
| OAuth state/callback/token | `no-store` + CDN BYPASS |
| Non-personalized public catalog | Cache per `Vary` and business policy; test HIT/MISS |

### 19.2. `no-cache` Does Not Replace `no-store`

`no-cache` allows storage while requiring revalidation. For private HTML/token/session data, `no-store` is required. `Set-Cookie` does not guarantee every CDN skips caching; verify provider policies explicitly.

### 19.3. Two-User Verification

```text
Alice GET /api/profile -> Alice data; CDN BYPASS
Bob   GET /api/profile -> Bob data;   CDN BYPASS
Alice GET /api/profile -> Alice data; CDN BYPASS
Anon  GET /api/profile -> login/401; never Alice/Bob
```

If Bob sees Alice's data on a cache HIT, treat it as a **data exposure incident**: disable caching, purge objects, and investigate per incident procedures—never simply tweak a header and assume stale cached objects vanish.

## 20. Reactive Service: Non-Blocking Ownership Enforcement

Simple example with an application-defined reactive repository:

```java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@Service
class OrderService {

    private final ReactiveOrderRepository repository;

    OrderService(ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderView> findForOwner(long orderId, String username) {
        return repository.findViewByIdAndOwnerUsername(
                orderId, username)
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(HttpStatus.NOT_FOUND)));
    }
}
```

`ReactiveOrderRepository` and `OrderView` are domain abstractions to implement. Query by both `id` and `ownerUsername`, rather than fetching by ID alone and assuming the URL is safe.

### 20.1. Controller Reads Principal from Reactive Context

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class OrderApiController {
    private final OrderService orders;

    OrderApiController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/api/orders/{id}")
    Mono<OrderView> detail(@PathVariable long id,
                           Mono<Authentication> authentication) {
        return authentication.flatMap(auth ->
            orders.findForOwner(id, auth.getName()));
    }
}
```

How principal/reactive authentication is injected depends on Spring Framework version and argument resolvers; `Principal` or reactive security context adapters may be used as appropriate. The invariant is **reading the framework-verified principal**, never trusting an `ownerId` from query/body. This controller is a skeleton, not an independently compilable project.

### 20.2. Domain Authorization Beyond Security Matchers

- User A with a valid CSRF token/session still cannot view User B's orders.
- Admin access may be granted via a separate audited policy.
- Tenant boundaries must be enforced at the service/repository layer.
- Never make blocking database calls on the event loop out of convenience.
- Returning 404 for non-owned resources reduces existence leakage, provided it aligns with business rules.

## 21. WebTestClient Tests: Prefer Full-Chain Execution

`WebTestClient` can bind directly to a controller or run against the full application. To prove Spring Security behavior:

- Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `@AutoConfigureWebTestClient` where appropriate.
- Or bind the application context and apply the reactive `springSecurity()` configurer.
- Confirm `SecurityWebFilterChain`/`CsrfWebFilter` actually execute.
- Never treat `WebTestClient.bindToController(...)` alone as a security integration test.

### 21.1. Test Dependencies

```xml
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

Check your exact version, as Spring Boot 4.x alters test starter/module layouts. Snippets follow the 3.x/6.x baseline and require matching controllers and fixtures to run.

## 22. Positive/Negative WebTestClient CSRF Tests

Test class assumes `WebTestClient` is bound to the full application with `SecurityWebFilterChain`, and `POST /api/orders` returns 201 for valid requests.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveSecurityIT {

    @Autowired WebTestClient webTestClient;

    @Test
    void authenticatedPostWithoutCsrfIsForbidden() {
        webTestClient.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"productId\":42,\"quantity\":1}")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void authenticatedPostWithCsrfCanProceed() {
        webTestClient.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"productId\":42,\"quantity\":1}")
            .exchange()
            .expectStatus().isCreated();
    }
}
```

**Critical limitation:** `mockUser()` and `csrf()` are security logic test helpers; they **do not** prove browsers send `WebSession` cookies, CSRF endpoint lifecycles, `SameSite`, HTTPS, or CDN behavior. Add real HTTP session integration tests and browser E2E.

### 22.1. Invalid CSRF Tokens

Check how your reactive test helper constructs invalid tokens; if `csrf()` lacks a direct equivalent to Servlet's `useInvalidToken()`, grab token T1 from `WebSession` A and submit it with session B—or tamper with the header value in an HTTP-level test—to trigger a real mismatch.

**Never copy Servlet's `csrf().useInvalidToken()` API to `WebTestClient` if your Reactive version does not support it.**

### 22.2. Verify Zero Side Effects

A 403 proves rejection, not that an order wasn't created in a custom pipeline. With mocked services or repository fixtures:

- Record order count before the request.
- Submit POST missing/with invalid CSRF.
- Verify order count is unchanged or the service was never invoked.
- Submit POST with a valid token.
- Verify exactly one order is created.

Also verify asynchronous side effects or message queues if reactive jobs are spawned.

### 22.3. Anonymous vs. Authenticated

`mockUser()` injects a fake authenticated principal. Write separate tests for unauthenticated tokenless POSTs, anonymous private GETs, authorized users, and unauthorized roles to distinguish CSRF from authorization.

## 23. Testing CSRF Bootstrap and Lifecycle on WebFlux

### 23.1. Anonymous Token GET

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

@Test
void anonymousCanBootstrapCsrf() {
    webTestClient.get().uri("/csrf")
        .accept(MediaType.APPLICATION_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueMatches(
            "Cache-Control", ".*no-store.*")
        .expectBody()
        .jsonPath("$.token").isNotEmpty()
        .jsonPath("$.headerName").isNotEmpty();
}
```

This verifies only that the endpoint returns a token with `no-store`. When `WebSession`-backed, also verify response cookies, session binding, and the browser flow.

### 23.2. Request Sequence with Real Cookie / WebSession

Use an HTTP-level test client with a cookie jar or propagate `ResponseCookie`:

```text
1. GET /csrf
   -> record token T0 and session cookie if issued.

2. POST /login
   Cookie: <anonymous WebSession>
   X-CSRF-TOKEN: T0
   Content-Type: application/x-www-form-urlencoded
   username=alice&password=<fixture>

3. Verify login success contract (redirect or 204),
   new cookie / rotated session per runtime.

4. GET /csrf with authenticated WebSession
   -> valid token T1.

5. PATCH /api/profile with WebSession and T1
   -> business action succeeds.

6. PATCH /api/profile with WebSession but no token
   -> 403 and zero side effects.

7. POST /logout with WebSession and token T1
   -> logout succeeds, session invalidated.

8. GET private API with old session
   -> no longer authenticated.

9. Anonymous GET /csrf then re-login with token T2 if SPA stays open.
```

**Subtlety:** `WebTestClient` does not automatically carry cookies across `exchange()` calls like a browser cookie jar. In integration tests, propagate `ResponseCookie` explicitly or use a real HTTP client/browser. Never print raw `SESSION` values in logs.

### 23.3. Login CSRF

Verify `POST /login` with valid credentials but **no CSRF token** is rejected before authentication succeeds. This defends against *login CSRF*—tricking a victim into using an attacker-controlled account. Test valid-token/wrong-credentials separately.

### 23.4. Logout CSRF

`POST /logout` missing or carrying an invalid CSRF token must not terminate an authenticated `WebSession` per contract. Never enable GET logout as a state-changing route. Test valid-token logout followed by a failed private GET.

### 23.5. Session Fixation

With a real login flow, compare session identifiers before and after authentication per version policy; never rely on `mockUser()` to prove fixation protection. Compare via assertions without logging full session IDs.

### 23.6. Post-Logout Tokens

Do not assume every token string changes; verify the expected token belongs to the active session and stale post-invalidation requests cannot mutate state. If the frontend stays on the login screen after logout, bootstrap a fresh token.

## 24. Security Header Tests with WebTestClient

Responses traversing the full security chain should carry policy headers. Example:

```java
import org.junit.jupiter.api.Test;

@Test
void browserPageHasSecurityHeaders() {
    webTestClient.get().uri("/login")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueMatches(
            "Content-Security-Policy",
            ".*default-src 'self'.*")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

**HSTS caveat:** When `WebTestClient` uses `http://`, an absent HSTS header is expected under secure-request semantics. Verify HSTS against a **public HTTPS staging endpoint** or accurately mocked secure-state requests—never disable secure-only checks just to pass a test.

### 24.1. Frame Protection

Verify `X-Frame-Options: DENY` per policy, plus CSP `frame-ancestors 'none'` when disallowing iframes. Browser E2E tests should verify embedding rejection where required.

### 24.2. Cache-Control on Token/Private Routes

```java
@Test
void csrfBootstrapCannotBeSharedCached() {
    webTestClient.get().uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueMatches(
            "Cache-Control", ".*no-store.*");
}
```

Origin tests do not prove CDN `BYPASS`; test through the edge and check `Age`, `Cache-Status`, provider headers, and logs.

### 24.3. Real CSP Goes Beyond a Header String

Test in a browser that JS loads properly, the console shows zero CSP violations, and templates have no inline scripts accidentally blocked. Presence of a header string alone does not prove the policy lacks `unsafe-inline` or avoids runtime conflicts.

## 25. WebTestClient CORS Preflight

Assume the CORS source allows only `https://app.example.test`.

```java
import org.springframework.http.HttpHeaders;

@Test
void allowedOriginPreflightHasExactCorsHeaders() {
    webTestClient.options().uri("/api/profile")
        .header(HttpHeaders.ORIGIN,
            "https://app.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
            "PATCH")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://app.example.test")
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS,
            "true");
}

@Test
void untrustedOriginGetsNoCorsPermission() {
    webTestClient.options().uri("/api/profile")
        .header(HttpHeaders.ORIGIN,
            "https://evil.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
            "PATCH")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
}
```

Spring's default CORS processor returns 403 on disallowed preflights; if the edge responds differently, test per route contract while preserving the invariant **no ACAO is emitted for unknown origins**.

### 25.1. Preflight Carries No Auth Cookies

Browser `OPTIONS` preflights omit authenticated session cookies. If they redirect 302 to login, inspect `cors(...)` integration, chain selection, and edge CORS handling. Never use `anyExchange().permitAll()` to open the whole app as a workaround.

### 25.2. Passing CORS Can Still Fail CSRF

Actual `POST`/`PATCH` requests still require `WebSession` + token. Test allowed Origin missing CSRF: 403 with zero side effects. Test allowed Origin + valid token + wrong owner: 403/404 per domain policy.

## 26. Browser E2E: Where Policies Actually Take Effect

`WebTestClient` does not run a real cookie jar, HSTS store, CSP engine, or SOP. Run Playwright/Cypress/manual DevTools checks on staging with a valid TLS certificate.

### 26.1. End-to-End Flow to Verify

1. Clean browser opens `https://portal.example.test`.
2. Anonymous `GET /csrf` succeeds, `no-store`, optionally initializes `WebSession`.
3. `POST /login` sends T0; login succeeds.
4. Browser stores session cookie with accurate `Secure`/`HttpOnly`/`SameSite`.
5. Post-login `GET /csrf` returns valid T1.
6. `PATCH /api/profile` with session cookie + T1 updates the right user.
7. `PATCH` with same session **missing token** returns 403, DB unchanged.
8. `GET` on another user's private resource is blocked by owner authorization.
9. `POST /logout` with CSRF de-authenticates the session.
10. Private `GET` after logout returns no data.
11. CSP, HSTS, `no-store`, and preflight/CORS hold on **public HTTPS responses**.
12. Test multi-tab/logout/session expiry and confirm stale tokens cause no mutations.

### 26.2. Playwright Cookie Flags

```typescript
import { test, expect } from '@playwright/test';

const BASE = process.env.STAGING_PUBLIC_BASE_URL ?? '';

test('reactive login maintains secure browser session', async ({ page }) => {
  if (!BASE) throw new Error('Missing staging public URL');

  await page.goto(BASE + '/login');
  await page.getByLabel('Username')
      .fill(process.env.E2E_USER ?? '');
  await page.getByLabel('Password')
      .fill(process.env.E2E_PASSWORD ?? '');
  await page.getByRole('button', { name: 'Sign In' }).click();

  await expect(page).toHaveURL(/\/account/);

  const cookies = await page.context().cookies(BASE);
  const session = cookies.find(
    c => c.name === 'SESSION' || c.name === 'JSESSIONID');

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
});
```

This is a **skeleton** needing real project templates, labels, redirects, and synthetic credentials. The WebFlux cookie name may differ by resolver; check runtime config. Never store full HARs or session cookies in shared artifacts.

### 26.3. Browser CSP Enforcement

- Check console/traces for `script-src`/`connect-src` violations.
- Do not let the frontend add blanket `unsafe-inline` as a workaround.
- Confirm user-generated content escapes as text without executing injected markup/scripts.
- Test iframe embedding against your policy.
- If using report-only CSP, remember it is not enforcing yet.

### 26.4. Browser HSTS

Test over public HTTPS with a valid certificate and `Strict-Transport-Security` on the target hostname; never use `curl -k` or mock HTTP to conclude the browser remembers HSTS.

## 27. Reactive Reverse Proxies and Forwarded Headers

In staging/production, paths may look like:

```text
Browser:
  https://portal.example.test:9443/app/account
Ingress:
  /app/account -> /account
Backend:
  http://webflux.internal:8080/account
```

The app may construct absolute redirects, cookie `Path`s, and HSTS based on secure state. Trusted forwarded metadata is needed:

- `Forwarded` (RFC 7239) if supported by the proxy.
- `X-Forwarded-Proto`.
- `X-Forwarded-Host`.
- `X-Forwarded-Port`.
- `X-Forwarded-Prefix` if public prefixes differ from the backend.
- `X-Forwarded-For` for IP auditing/rate limiting, never for authentication.

### 27.1. Reactive ForwardedHeaderTransformer

In WebFlux, `ForwardedHeaderTransformer` applies metadata to `ServerHttpRequest` per contract. It **does not prove an Internet client did not spoof those headers**; the edge must strip/overwrite them and block direct backend access.

### 27.2. Spring Boot Forwarding Strategy by Version

In many Spring Boot 2.2–4.1 deployments:

```yaml
server:
  forward-headers-strategy: framework
```

Spring Boot 4.2 introduces the new `server.request.header.forwarded.strategy` namespace per its documentation, with opt-in prefix handling where applicable. **Never combine both properties or rely on examples for the wrong version.**

### 27.3. Illustrative Nginx Edge

```nginx
server {
    listen 9443 ssl;
    server_name portal.example.test;

    # TLS, default-vhost deny, and network controls in production
    # must be configured completely.

    location /app/ {
        proxy_pass http://webflux.internal:8080/;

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

This demos a direct edge. Behind a CDN/LB, `$remote_addr` is the CDN/LB hop IP, requiring dedicated trusted real-IP logic; **never** grant privileges from raw client `X-Forwarded-For` headers.

### 27.4. Header Spoofing Test

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:9443/app/login'
```

Run only against authorized staging environments. The edge must reject or strip/overwrite spoofed metadata. Never let `Location`, CSP origins, cookie `Path`, or HSTS be steered by client headers.

### 27.5. Cookie Path with a Prefix

`Path=/` may send cookies more broadly than necessary if multiple apps share a hostname. If choosing `Path=/app`, verify cookie issuance under the public prefix, `WebSession` ID resolver, frontend `fetch`, and logout clearing all use the matching `Path`. Forwarded prefixes do not guarantee a custom `WebSession` resolver updates its cookie `Path` automatically.

### 27.6. Prevent Origin Bypass

If `webflux.internal:8080` is reachable from the Internet, attackers can bypass the WAF/edge and forge forwarded headers. Use firewalls/NetworkPolicies/security groups/mTLS to accept only trusted hops. CORS/CSRF do not replace network boundaries.

## 28. URI Normalization and Reactive Defenses

Servlet places `StrictHttpFirewall` in `FilterChainProxy`. WebFlux lacks that exact servlet filter class, so keep these aligned:

- Request-target parsing in Reactor Netty / the server.
- Path matching in Spring WebFlux routers and security `pathMatchers`.
- Reverse proxy normalization and rewrites.
- URL decoding, encoded slashes, dot segments, and semicolon matrix parameters.
- Allowed HTTP methods and method-override handling.
- URLs rejected at the edge before reaching origin.

### 28.1. Negative Path Tests

```text
/api/profile
//api/profile
/api/../admin/reports
/api/%2e%2e/admin/reports
/api%2fprofile
/api/profile;role=ADMIN
/app/../admin/reports
```

On staging, responses may be 400/404 or rejected at the edge/container; the invariant is that no encoded or normalized path reaches a protected handler while bypassing authentication, CSRF, chain matchers, or roles.

### 28.2. Do Not Relax Parsing Just to Fix Ingress

If a faulty proxy rewrite causes valid URLs to return 404/403, fix the routing contract. Never globally allow encoded slashes or semicolons without assessing security matchers and domain routing.

## 29. Observability and Diagnosing 401/403

| Symptom | Likely Source | What to Check |
|---|---|---|
| POST login 403 | Missing/invalid CSRF token | `GET /csrf`, `WebSession` cookie, header/form field |
| Login redirects cleanly, PATCH 403 | Stale pre-login token, rotated session, or role | Refresh token, filter/order config |
| Private GET 302 | Default `formLogin` entry point | Browser HTML vs. AJAX 401 contract |
| Logout 403 | Missing/stale token or cookie not sent | Token/session lifecycle |
| Session vanishes between requests | Cookie `Path`/`Domain`/`SameSite`/`Secure`, distributed store | Browser Storage + `WebSession` store |
| HSTS missing on public HTTPS | Spring sees internal HTTP or edge overwrites | Forwarded strategy, TLS/HSTS owner |
| CSP blocks frontend | Inline JS or `connect-src` missing API | Browser console/violations |
| OPTIONS 401/302 | CORS not running before auth | Reactive `CorsSource`/filter ordering |
| Actual GET reports CORS | ACAO missing on response/error, browser CSP, edge | `Origin`, viewer response, cache status |
| 403 on encoded URI | Edge/router/path normalization | Correlation ID, effective path |
| Bob sees Alice's data | CDN shared cache or owner check | Cache bypass, session/tenant tracing |
| 403 with no Spring log | WAF/CDN responded before origin | Edge logs and origin request ID |

### 29.1. Do Not Blame CSRF for a 403 Before Checking the Selected Chain

A 403 can come from:
- The CORS processor.
- `CsrfWebFilter`.
- Authorization rules.
- Business owner checks.
- WAF/ingress.
- Downstream service exception mapping.

Correlate request IDs and check side effects rather than disabling a filter when another layer caused the error.

### 29.2. Avoid Logging Secrets

Never log raw `WebSession` cookies, CSRF tokens, passwords, `Authorization: Bearer` headers, OAuth state, or sensitive user attributes—especially if DEBUG/TRACE is enabled in production.

Safe to log:
- Request/correlation ID.
- HTTP method / route template.
- Origin allowed/denied category.
- Authenticated/anonymous category.
- CSRF pass/fail **without token values**.
- Policy version, cache HIT/MISS.
- Status code and which layer emitted 401/403.

## 30. Integrated Acceptance Matrix

| Layer | Positive Test | Negative Test |
|---|---|---|
| WebFlux stack | `SecurityWebFilterChain` runs in full app | Mistaken Servlet beans never count as passing |
| Route auth | Authenticated user reads account | Anonymous protected GET is blocked |
| Admin role | `ROLE_ADMIN` opens admin | Ordinary user gets 403 |
| Owner | Alice reads Alice's order | Alice cannot read Bob's |
| CSRF bootstrap | Anonymous `GET /csrf` returns token | Token endpoint is not shared-cached |
| CSRF login | POST login with valid token | Missing/invalid token gets 403 |
| CSRF unsafe | PATCH/POST with valid token | Valid session missing/invalid token gets 403, no side effects |
| CSRF logout | POST logout with valid token | GET/tokenless logout does not end session |
| Session fixation | Clean session lifecycle after login | Fixed/stale authenticated ID rejected |
| Session timeout | Timeout/re-login UX works | Expired session loses access |
| Cookie flags | Secure/HttpOnly/SameSite set properly | JS cannot read session cookie |
| CORS | Exact-Origin preflight passes | Untrusted Origin/null gets no ACAO |
| CORS + CSRF | Allowed Origin POST with valid token | Allowed Origin POST missing token still fails |
| CSP | Same-origin assets/approved API work | Unapproved inline scripts/connects blocked |
| Frame protection | Top-level page renders properly | Disallowed iframe embedding blocked |
| HSTS | Public HTTPS receives policy | Bad headers/proxies cannot downgrade |
| Referrer-Policy | URL tokens do not leak | External links omit sensitive query tokens |
| Cache | Static hashed assets cached cleanly | Account/CSRF/private APIs BYPASS |
| CDN isolation | Alice/Bob responses separated | No cross-user cache HITs |
| Forwarded trust | Redirects preserve HTTPS/host/port/prefix | Client-spoofed host/proto/prefix stripped/rejected |
| Firewall/path | Canonical URLs hit expected handlers | Encoded paths do not bypass |
| Observability | Request ID and error category present | Zero raw secrets in logs |

A `403` test counts as **CSRF PASS** only when verified to originate from `CsrfWebFilter` with zero business execution. A CSP header counts as **browser CSP PASS** only after browser enforcement/violation checks pass.

## 31. Iterative Implementation Exercises

### Round A — Reactive Security Foundation

1. Build a WebFlux app with zero Servlet controller/security APIs.
2. Configure `SecurityWebFilterChain` with the route matrix and default deny.
3. Configure reactive authentication sources and test users/admins.
4. Run `WebTestClient` against the full application context.
5. Test anonymous, account, admin, and owner access.

**Output:** The right filter chain is selected; roles and ownership cannot be bypassed.

### Round B — CSRF and Sessions

1. Keep `csrf(defaults)` and the `WebSession`-backed repository.
2. Add a `no-store` reactive `GET /csrf` endpoint.
3. Build an HTML login form or SPA fetch flow carrying tokens.
4. Test missing/valid login tokens and post-auth session lifecycles.
5. Test PATCH/POST with missing/invalid/valid tokens; verify zero side effects.
6. Test logout with missing/valid tokens, session invalidation, and token refresh.
7. Test timeout, multi-tab behavior, and session cookie flags.

**Output:** A session cookie alone cannot mutate state.

### Round C — Security Headers and Browsers

1. Tailor CSP to frontend assets.
2. Verify XFO/`frame-ancestors`, `nosniff`, and `Referrer-Policy` as needed.
3. Design HSTS ownership and rollout on public HTTPS.
4. Set `no-store` on private/token routes and configure CDN bypass.
5. Run browser E2E checks for CSP, headers, and cookies.

**Output:** Browsers receive and enforce policies without breaking functionality.

### Round D — CORS and Public Edge

1. Determine whether SPA/API are same-origin or cross-origin; do not open CORS needlessly.
2. Configure exact CORS allowed origins, methods, headers, and credentials.
3. Test `OPTIONS` preflight, actual cookie+CSRF requests, and denied Origins.
4. Edge sanitizes forwarded headers and blocks direct-origin bypass.
5. Test redirects, cookie `Path`, and HSTS across public prefixes/ports.
6. Test CDN cache BYPASS and Alice/Bob isolation.

**Output:** Protection holds on the real user path, not just localhost.

## 32. Capstone Scenario: WebFlux "With Security Enabled" Still Leaks Data

Production topology:

```text
Frontend: https://app.example.test
API:      https://api.example.test
Edge:     TLS termination + CDN
Backend:  http://webflux.internal:8080
Auth:     WebSession cookie
CSRF:     only fetched in frontend init state
```

Mistakes made by the team:

1. `http.csrf(csrf -> csrf.disable())` because JSON POSTs returned 403.
2. Changed `Secure=false` because the internal backend runs HTTP.
3. SPA calls `GET /csrf` **once** before login and never refreshes after auth/logout.
4. CORS uses `allowedOriginPatterns("*")` with credentials.
5. CSP sets `script-src 'self' 'unsafe-inline'` to fix UI issues.
6. CDN caches all `GET /api/**` responses, including profile and CSRF.
7. HSTS is missing because WebFlux cannot see public HTTPS.
8. Logout form converted to GET to skip CSRF.
9. API checks only `authenticated()`, with no owner ID check.
10. Team ran `MockMvc` tests and declared Reactive security passing.

### 32.1. Learner Assignment

Write a remediation plan and verification test suite covering:

- Proper WebFlux APIs and full `WebTestClient` context.
- CSRF enabled for login, mutations, and logout with `WebSession`.
- Lifecycle-aligned token bootstrap and refresh.
- Cookie `Secure`/`HttpOnly`/`SameSite` aligned to **public HTTPS**, not internal HTTP.
- Exact-origin CORS with proper credentials; zero wildcards.
- Strict CSP using external assets or nonces/hashes instead of `unsafe-inline`.
- Clear HSTS ownership and trusted `Forwarded` handling.
- `no-store` + CDN `BYPASS` for private/token routes.
- Service-layer owner authorization.
- Browser E2E behind the public proxy plus Alice/Bob isolation.

### 32.2. Suggested Solution

1. Restore `csrf(defaults)` in `SecurityWebFilterChain`; investigate 403s via token/session lifecycle rather than disabling CSRF.
2. Use `GET /csrf` returning a `Mono` token bound to `WebSession`; POST login with T0; refresh T1 post-login and T2 post-logout per test semantics.
3. Set `WebSession` cookie `Secure=true`, `HttpOnly=true`, appropriate `SameSite` for frontend topology, and `Path`/`Domain` matching public URLs.
4. Configure `ServerHttpSecurity.cors` with exact `https://app.example.test`, allowing `X-CSRF-TOKEN` preflight headers and credentials; remove wildcards.
5. Move inline scripts to external assets or nonces/hashes and verify browser CSP.
6. Pick either edge or Spring as HSTS owner, sanitize `X-Forwarded-*`, and enforce network boundaries.
7. Configure CDN bypass on `/csrf`, `/api/profile`, `/api/orders/**`, login/logout, and session responses; purge any stale cached objects.
8. Query orders by `id + owner` and test Alice/Bob separation.
9. Run full-chain `WebTestClient` plus browser/edge E2E; never treat `MockMvc` as a reactive test.
10. Coordinate rollbacks across app config, CDN, and edge policies on critical regressions.

**Key takeaway:** "WebFlux non-blocking" does not eliminate browser risks. Systems are secure only when cookie sessions, CSRF, headers, authorization, and deployment paths all align.

## 33. Grading Rubric

| Criterion | Weight | Passing Criteria |
|---|---:|---|
| Threat model and route contract | 10% | Distinguishes browser/session vs. tokens, owner/admin |
| SecurityWebFilterChain | 15% | Accurate Reactive APIs, matchers, roles, default deny |
| CSRF form/SPA | 20% | GET bootstrap, login/mutation/logout tokens, zero side effects |
| WebSession/cookies | 15% | Secure/HttpOnly/SameSite, timeout, logout/fixation |
| Security headers | 15% | CSP/HSTS/nosniff/frame/referrer/cache policies |
| CORS/proxy/CDN | 10% | Exact origins, trusted forwarding, private bypass |
| Testing & evidence | 15% | WebTestClient/browser/edge positive/negative, Alice/Bob |
| **Total** | **100%** | Zero critical browser-security gaps |

**Critical failure:** CSRF disabled in cookie-session zone; private data leaked via shared CDN; non-Secure `WebSession` cookies on public HTTPS; login/logout skipping CSRF; User A reading User B's order; header spoofing redirecting to an attacker host; relying solely on `MockMvc` without testing WebFlux runtime.

## 34. Pre-Merge and Pre-Release Checklist

- [ ] Project genuinely runs WebFlux, not accidentally MVC via dependencies.
- [ ] Security uses `ServerHttpSecurity`/`SecurityWebFilterChain`, never Servlet DSL.
- [ ] All routes classified as public, authenticated, admin, or owner-bound.
- [ ] `anyExchange().denyAll()` or fallback policy is reviewed.
- [ ] `permitAll` is not mistaken for a CSRF exemption.
- [ ] `CsrfWebFilter`/repository enabled for unsafe browser methods.
- [ ] `WebSessionServerCsrfTokenRepository` or alternative repository has a clear contract.
- [ ] Anonymous `GET /csrf` or login form supplies a token before `POST /login`.
- [ ] Token is materialized in `Mono`/HTML responses and bound to the right session.
- [ ] `GET /csrf` has `no-store`, CDN `BYPASS`, and zero token logging.
- [ ] Login POST missing/carrying an invalid token is rejected.
- [ ] Frontend refreshes CSRF tokens after login per lifecycle.
- [ ] Business PATCH/POST missing/carrying invalid tokens cause zero side effects.
- [ ] Valid tokens still undergo owner/tenant/role authorization.
- [ ] Logout uses POST + token, invalidates `WebSession`, and clears client state.
- [ ] Frontend refreshes tokens after logout if staying in the SPA.
- [ ] Session fixation lifecycle tested with real cookies/sessions.
- [ ] Session expiry, multi-tab state, and network retries have safe UX.
- [ ] Session cookies have `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` aligned to public browser URLs.
- [ ] `HttpOnly` is not lowered on session cookies just to read CSRF.
- [ ] `CookieServerCsrfTokenRepository` is used only when the frontend genuinely needs it.
- [ ] Cookie CSRF XOR/deferred token handling verified for the exact version.
- [ ] Servlet CSRF request handlers are never copied into WebFlux.
- [ ] Same-origin SPA/API does not enable unnecessary CORS.
- [ ] Cross-origin API allows only exact allowlisted Origins with proper `allowCredentials`.
- [ ] CORS `OPTIONS` preflight executes before auth-dependent rejections.
- [ ] Passing CORS never skips CSRF or authorization on actual requests.
- [ ] CORS uses no credentialed wildcards and never allows `Origin: null`.
- [ ] CSP `script`/`style`/`connect`/`form`/`frame` directives match assets.
- [ ] Inline scripts use external assets/nonces/hashes rather than arbitrary `unsafe-inline`.
- [ ] Output encoding/sanitization prevents XSS alongside CSP.
- [ ] XFO/`frame-ancestors` align with iframe policy.
- [ ] `nosniff`, `Referrer-Policy`, and browser headers match requirements.
- [ ] HSTS ownership and proxy HTTPS detection are verified with a rollout plan.
- [ ] CDN bypasses private HTML/API/CSRF/session/OAuth; origin sets `no-store`.
- [ ] Static hashed assets cache properly without mixing with private responses.
- [ ] Browser tests confirm Alice/Bob/anon never receive cross-user cached private data.
- [ ] Proxies strip/overwrite spoofed `Forwarded`/`X-Forwarded-*` headers.
- [ ] Backend has zero direct-origin bypass.
- [ ] Public scheme/host/port/prefix/cookie `Path`/redirects are accurate.
- [ ] WebFlux path normalization prevents encoded paths from bypassing matchers.
- [ ] `WebTestClient` actually executes the full reactive security pipeline.
- [ ] CSRF tests use `mockUser()` + `csrf()` appropriately alongside real-session tests.
- [ ] Login/logout tests use real `WebSession`s rather than mock principals alone.
- [ ] Header tests check both origin responses and public HTTPS responses.
- [ ] Browser E2E tests verify cookie flags, CSP, HSTS, CORS, redirects, and logout.
- [ ] 401/403 responses are traced to CORS, CSRF, authz, or WAF with zero side effects.
- [ ] Logs/telemetry never store raw cookies, CSRF tokens, passwords, or Bearer tokens.
- [ ] Security configs, Spring Boot/Security upgrades, and ingress/CDN/cookie changes trigger regression suites.
- [ ] Rollback covers app, config, ingress, CDN cache rules, and cache purging when needed.

## 35. Version-Matched References

Verify documentation against the **exact Spring Boot/Spring Security version** you are deploying; Servlet examples or newer Spring Security APIs may not apply unchanged to WebFlux 6.x.

1. [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
2. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, repositories, and token integration.
3. [Spring Security — Reactive Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): browser response headers, HSTS, CSP.
4. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): `CorsConfigurationSource`/WebFilter integration.
5. [Spring Security — Reactive Authentication](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html): authentication chains and login.
6. [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient`, `mockUser`/CSRF.
7. [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html): logout semantics.
8. [Spring Framework — WebFlux Controllers](https://docs.spring.io/spring-framework/reference/web/webflux/controller.html): reactive handlers and response types.
9. [Spring Framework — WebFlux CORS](https://docs.spring.io/spring-framework/reference/web/webflux-cors.html): reactive CORS config.
10. [Spring Framework — WebFlux WebSession](https://docs.spring.io/spring-framework/reference/web/webflux-websession.html): `WebSession` behavior.
11. [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): reactive session cookies and forwarded headers by version.
12. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): browser credential/CSRF token threat models.
13. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): fixation, cookie flags, sessions.
14. [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): strict CSP, report-only/nonce/hash.
15. [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): HSTS, nosniff, Referrer-Policy, framing.
16. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, owner checks.
17. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, Secure, HttpOnly, Path/Domain.
18. [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): browser enforcement.
19. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS.
20. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight and credentialed requests.
21. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/no-store and shared caches.
22. [Playwright — Browser Tests](https://playwright.dev/docs/intro): cookies, redirects, and browser E2E.

**Remember:** **WebFlux Reactive** applications must be protected with **`SecurityWebFilterChain`/`ServerHttpSecurity`**, using **`CsrfWebFilter` and `WebSession`** whenever browsers use cookies. Require CSRF tokens on **POST login, data PATCH/POST mutations, and POST logout**, tracking token lifecycles across authentication transitions and session expiry. Headers like **CSP, HSTS, `nosniff`, frame protections, `Referrer-Policy`, and `Cache-Control`** only work when browsers actually receive the right responses; reverse proxies and CDNs can modify or bypass them. **`WebTestClient` + browser E2E + public edge testing** form three complementary sources of evidence: valid Java code at the origin alone cannot protect a system if cookies, caches, or trusted forwarding are misconfigured in deployment.
