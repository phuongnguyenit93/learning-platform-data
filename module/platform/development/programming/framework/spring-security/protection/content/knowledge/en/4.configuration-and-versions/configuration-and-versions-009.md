# Dedicated SPA CSRF Configuration Starting in Spring Security 7.0

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Goal:** Understand and apply dedicated Cross-Site Request Forgery (CSRF) configuration for Single-Page Applications (SPAs) starting in **Spring Security 7.0**, mastering Servlet/Reactive boundaries, cookies, BREACH, deferred tokens, login/logout, CORS, and HTTP protection testing.  
> **Versions:** References Spring Security **7.0** and migration from **6.5**. The 7.0 line adds `CsrfConfigurer.spa()` for **Servlet `HttpSecurity`**; do not assume WebFlux has an identically named API.

## 1. Why do SPAs need dedicated CSRF configuration?

Traditional web pages typically submit server-rendered HTML forms. Spring Security can inject the CSRF token into a hidden `_csrf` field; the browser submits that token on POST. By contrast, React/Vue/Angular SPAs usually load one initial HTML page and then call JSON APIs via `fetch`/XHR without using server-rendered HTML forms on every request.

When users log in with session cookies, browsers **automatically attach** authentication cookies to requests; an external website can trick the browser into sending state-changing requests to the server. Therefore, even for a JSON API, if **cookies/sessions** are used, CSRF protection is still needed—along with a way for JavaScript to obtain the token and send it back in a **header that browsers do not attach automatically**.

Example:

```text
User logs in -> session cookie for api.example.com
                                |
                   Browser auto-sends cookie to API
                                |
    Malicious website --------> POST /api/transfer
                                |
                 Valid auth cookie is NOT ENOUGH
                 Valid CSRF token must be verified
```

**Do not confuse layers:** CSRF does not replace authentication/authorization; CORS does not replace CSRF either. CORS restricts cross-origin JavaScript from reading responses under browser policy, yet does not stop every cross-site request with side effects. `SameSite` cookies help as an extra layer, though they are not a reason to turn off CSRF by default for cookie-based apps.

### Learning outcomes

After this lesson, you can:

1. Explain why default Servlet CSRF with a session repository does not automatically emit an `XSRF-TOKEN` cookie for SPAs.
2. Distinguish the *raw token* in the cookie from the randomly masked token representation used to defend against **BREACH**.
3. Understand deferred loading and why tokens must be re-issued after authentication/logout.
4. Configure `http.csrf(csrf -> csrf.spa())` on Servlet starting in **Spring Security 7.0**.
5. Integrate frontends in a same-origin architecture and handle cross-origin frontend/backend setups.
6. Avoid copying `.spa()` into WebFlux's `ServerHttpSecurity`; choose a Reactive-appropriate token issuance/validation strategy.
7. Test missing, invalid, and valid tokens, stale tokens after login/logout, CORS preflights, CSRF chain selection, and other protection headers.

## 2. Version matrix: what is genuinely new in 7.0

| Spring Security line | Default Servlet CSRF | SPA integration |
| --- | --- | --- |
| **5.x** | CSRF enabled, typically using `HttpSessionCsrfTokenRepository` | Cookie repository usable, though major upgrades require revisiting token lifecycle |
| **6.0–6.4** | CSRF enabled; deferred tokens and BREACH masking by default | Typically requires `CookieCsrfTokenRepository` and a custom `CsrfTokenRequestHandler`, plus token initialization after login/logout |
| **6.5** | Same 6.x CSRF model; docs include custom SPA handler example | No `CsrfConfigurer.spa()` yet; use manual configuration if still on 6.5 |
| **7.0+ Servlet** | CSRF still enabled; default repository does not change automatically on upgrade | **Adds `CsrfConfigurer.spa()`**, configuring a cookie-based repository and SPA-friendly handler |
| **7.0+ Reactive/WebFlux** | CSRF enabled, default `WebSessionServerCsrfTokenRepository` | `ServerHttpSecurity.CsrfSpec` **does not have `spa()`**; design WebFlux separately |

In Spring Security 7, you must use the Lambda DSL required by the new line. `csrf(csrf -> csrf.spa())` is an **explicit configuration enabled on a Servlet chain**, not an automatic switch that "turns the entire app into an SPA" upon updating dependencies.

The official Javadoc for `CsrfConfigurer.spa()` states `Since: 7.0`; it configures a cookie repository and a request handler that resolves raw tokens from headers. That differs from calling `csrf(Customizer.withDefaults())`. Check the resolved `spring-security-config` version via Maven/Gradle rather than relying solely on the Boot version in `pom.xml` or `build.gradle`.

**Sign of version mismatch:** IDE reports `Cannot resolve method 'spa'` on `CsrfConfigurer` in a Security 6.5 project; follow the 6.5 guide or upgrade the entire compatible Boot/Framework/Security stack—**never** force a standalone Security 7 module onto an older Spring Boot.

## 3. Servlet CSRF structure: repository, handler, and filter

Spring Security Servlet normally uses three components:

| Component | Responsibility | Default or SPA mode |
| --- | --- | --- |
| `CsrfFilter` | Identifies protected requests, loads and validates tokens | Applied per selected security chain |
| `CsrfTokenRepository` | Generates, saves, and loads expected tokens | Default `HttpSessionCsrfTokenRepository`; `spa()` picks `CookieCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | Exposes tokens to the app and reads submitted tokens | Default `XorCsrfTokenRequestAttributeHandler`; SPAs need a header carrying the **raw token** |

Key insight: **where tokens are stored**, **how tokens are presented to clients**, and **how submitted tokens are resolved** are three distinct decisions. Merely seeing an `XSRF-TOKEN` cookie does not prove CSRF enforcement is active; test a POST with missing/invalid tokens.

### 3.1. Default uses sessions, not automatic cookies for JavaScript

```java
http.csrf(Customizer.withDefaults());
```

In Servlet apps, the default repository is `HttpSessionCsrfTokenRepository`. The expected token is stored in `HttpSession`; the app can expose it to JSP/Thymeleaf or controllers. This fits server-rendered forms, whereas SPAs need an explicit way to obtain the token.

When using cookies, `CookieCsrfTokenRepository` reads tokens from the `X-XSRF-TOKEN` header (or `_csrf` parameter) by default and writes the `XSRF-TOKEN` cookie. With `withHttpOnlyFalse()`, JavaScript can read the cookie to copy it into the header. **This is a dedicated CSRF cookie, not the authentication session cookie**: keep the session cookie `HttpOnly` whenever possible.

### 3.2. BREACH: why does the token in HTML differ from the cookie value?

Since Spring Security 6, `XorCsrfTokenRequestAttributeHandler` masks tokens with randomness to mitigate secret leakage via response compression (BREACH). The token value rendered into HTML/forms can **change on every request**, even when the underlying token has not changed.

The cookie holds the **raw token** for JavaScript to read; the SPA sends that same value in a header. If the server applies the default XOR handler to read the header, it may expect a masked token while the frontend only has the raw token, causing 403s. Do not work around this by disabling BREACH protection app-wide.

```text
Repository stores expected token: T
               |
               +--> HTML form / _csrf attribute
               |         masked token: M(T, random)
               |         default XOR handler decodes on form submit
               |
               +--> Cookie XSRF-TOKEN: T
                         JavaScript reads T (only when cookie is in scope)
                         Request header X-XSRF-TOKEN: T
                         SPA handler reads as plain token
```

SPA mode needs **two token-reading paths**: the raw value from SPA request headers, and the masked token for traditional forms/request parameters. Security 7's `csrf.spa()` solves this out of the box in Servlet apps.

### 3.3. Deferred loading: why may a token not appear on every GET?

In Spring Security 6+, token loading can be deferred until actually needed. This avoids unnecessary session/repository access, yet can leave an SPA without a fresh cookie on a GET where developers assumed "a token must appear."

In addition, `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` may clear the previous token upon successful authentication or logout. The old token becomes invalid; the frontend must re-fetch a token **after authentication state transitions**.

`csrf.spa()` configures the SPA handler and cookie generation suited to this flow; nevertheless, **do not assume every login flow, redirect, proxy, CORS setup, or client automatically observes the new cookie at the right moment**. Verify cookies on live responses, and use a safe bootstrap request to obtain fresh tokens when needed.

## 4. Configuring Spring Security 7 Servlet with `csrf.spa()`

Example of a Spring MVC app serving a same-origin SPA behind a reverse proxy: the frontend calls `/csrf` and `/api/orders` on the same origin as the backend (the proxy may route internally to different services). The app uses form login and session cookies.

### 4.1. Complete `SecurityFilterChain`

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SpaSecurityConfiguration {

    @Bean
    SecurityFilterChain spaWeb(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/", "/index.html", "/assets/**", "/csrf").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .csrf(csrf -> csrf.spa())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

**Understand each piece accurately:**

1. `csrf(csrf -> csrf.spa())` is **new in Servlet Security 7.0**, not `csrf.disable()`.
2. `spa()` configures `CookieCsrfTokenRepository.withHttpOnlyFalse()` and the SPA request handler. It does **not** automatically configure URL permissions, CORS allowlists, session cookie policies, CSP, or JWT auth.
3. All critical URLs are handled by this single chain because there is no narrow `securityMatcher`. With multiple chains, apply SPA config to the **chain receiving cookie-based browser requests**.
4. `permitAll()` on `GET /csrf` only skips authorization: it does not turn off CSRF on POSTs. CSRF still protects unsafe HTTP methods per the default matcher.
5. `formLogin` and `logout` must align with SPA login state and token bootstrapping; custom login endpoints or JSON login require corresponding configuration.
6. The CSP here is only a baseline. If the frontend loads scripts from CDNs or calls cross-origin APIs, configure `script-src`/`connect-src` for those exact sources.

This code assumes endpoints and frontend pages exist. Without an `/api/orders` controller, tests will get 404 even when the security chain works properly. In a Boot app that already has security config, **do not add an overlapping second chain** just to call `spa()`; update the chain owning those URLs.

### 4.2. Bootstrap endpoint to proactively fetch a fresh cookie

When an SPA needs to guarantee a token exists before a POST (especially after login/logout), you can expose a GET endpoint solely to initialize the token:

```java
package com.example.security;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public ResponseEntity<Void> csrf(CsrfToken token) {
        // Force loading the token on the bootstrap request.
        token.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

This is an **optional addition**, not mandatory for every app using `spa()`. The response may emit `Set-Cookie: XSRF-TOKEN=...` depending on whether the token/cookie already exists and repository policy. The browser receives the cookie, and frontend code reads `document.cookie` **only if the cookie's domain/path is visible to the page**. The `/csrf` endpoint does not need to return the token in JSON under a same-origin cookie setup.

If the cookie is cleared after authentication or logout, or if a login redirect prevents the frontend from observing the fresh cookie, call `GET /csrf` again before the next unsafe request. Set `Cache-Control: no-store` and verify CDNs/proxies do not accidentally cache the bootstrap response.

### 4.3. Expected flow

```text
Browser GET /index.html
       |
       v
SPA calls GET /csrf (same origin)
       |
       v
Spring Security CSRF repo creates/loads token T
       |
       v
Set-Cookie: XSRF-TOKEN=T  (when needed)
       |
       v
JavaScript reads cookie XSRF-TOKEN=T
       |
       v
POST /api/orders
  Cookie: JSESSIONID=...; XSRF-TOKEN=T
  X-XSRF-TOKEN: T
       |
       v
CsrfFilter compares header token against repository
       |
       +-- Missing/invalid -> 403
       +-- Valid -> authorization and controller proceed
```

**Double-submit cookie does not mean "the browser simply sends two cookies automatically."** Spring Security SPA mode requires the frontend to **read the token and explicitly copy it into the header**; a forged request from an external website cannot read or attach that header when Same-Origin Policy and CORS are configured properly.

## 5. Frontend code: reading the cookie and sending the request header

The plain JavaScript example below targets a **same-origin** setup: `https://app.example.com` serves the frontend and a reverse proxy exposes `/csrf` and `/api/orders` on the same origin. The backend CSRF cookie must have a matching `Path` readable by JavaScript on this origin.

```javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const item = document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}

async function refreshCsrfCookie() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Cannot initialize CSRF token");
}

async function createOrder(order) {
  let token = readCookie("XSRF-TOKEN");
  if (!token) {
    await refreshCsrfCookie();
    token = readCookie("XSRF-TOKEN");
  }
  if (!token) throw new Error("CSRF cookie not visible to this page");

  const response = await fetch("/api/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(order)
  });
  if (!response.ok) throw new Error("Request was not accepted");
  return response;
}
```

After successful login/logout, the app should reset token state and **explicitly call `refreshCsrfCookie()`** before the next unsafe request, or rely on a full page reload that sets the fresh cookie. On 403, do not retry infinitely; the cause may be a stale token, expired session, insufficient permissions, or misconfigured CORS/proxy.

**Do not copy `document.cookie` logic straight into a cross-origin SPA expecting to read the API's cookie.** A script at `https://app.example.com` cannot read a **host-only** cookie set by `https://api.example.com` even when CORS permits `fetch`. Choose a same-origin/BFF proxy, a controlled API token bootstrap (section 8), or cross-subdomain cookie sharing after a risk review; never broaden cookie `Domain` just to get past an error.

## 6. On Spring Security 6.5: manual configuration instead of `spa()`

Before the dedicated 7.0 API existed, Spring Security 6.x documentation showed combining a **cookie repository** with a **custom SPA request handler**. Understanding this shows exactly what `spa()` encapsulates and supports migration when projects cannot upgrade to 7 yet.

### 6.1. Servlet 6.5 example

```java
package com.example.security;

import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

// Handler for Spring Security 6.5 Servlet;
// no need to copy to Security 7 once using csrf.spa().
final class LegacySpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        // Forms/server-rendered responses retain BREACH protection.
        this.xor.handle(request, response, csrfToken);

        // Force token load so the cookie is issued when needed.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken token) {

        String header = request.getHeader(token.getHeaderName());
        // SPA sends raw token in header; forms submit masked token.
        return (StringUtils.hasText(header) ? plain : xor)
            .resolveCsrfTokenValue(request, token);
    }
}
```

Wire the handler into **Spring Security 6.5 Servlet configuration**:

```java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new LegacySpaCsrfTokenRequestHandler())
);
```

**Note:** `LegacySpaCsrfTokenRequestHandler` here is a project-defined class, **not** a public Spring Security bean of that name. Do not carry this manual code into 7.x once `csrf.spa()` meets your needs; maintaining two overlapping mechanisms makes debugging harder.

### 6.2. Comparing the old and new approaches

| Concern | Servlet 6.5 | Servlet 7.0+ |
| --- | --- | --- |
| Expected token storage | Manually configured `CookieCsrfTokenRepository.withHttpOnlyFalse()` | `spa()` configures a cookie repository |
| Reading raw token from header | Custom SPA handler delegates to `CsrfTokenRequestAttributeHandler` | Internal handler configured by `spa()` |
| Keeping BREACH on form tokens | Custom handler delegates to `XorCsrfTokenRequestAttributeHandler` | Handled internally |
| Deferred tokens & cookies after auth events | Custom handler calls `csrfToken.get()` to trigger loading per request | SPA mode manages appropriate token loading/exposure |
| Config verbosity | Multiple lines and custom class | `csrf(csrf -> csrf.spa())` |
| CORS, cookie scope, client CSRF header | **Still must be solved** | **Still must be solved** |

**Key migration detail:** replace the two manual repository/handler lines with `spa()` only if user-facing behavior stays intact. If the project customized `CookieCsrfTokenRepository` (cookie name, path, cookie customizer, Domain, Secure, SameSite), `spa()` may not preserve those customizations automatically. Inspect the resulting repository and `Set-Cookie` responses; never drop required security attributes just for shorter code.

### 6.3. What `spa()` does *not* solve automatically

- Distinguishing session auth from bearer tokens and security chain scope.
- Cookie `Domain`, `Path`, `Secure`, and `SameSite` for your deployment topology.
- CORS allowlists, preflight headers/credentials, and browser third-party cookie policies.
- CSP against XSS, output escaping, frame options, and HSTS behind reverse proxies.
- How real clients obtain tokens, especially cross-origin frontends.
- Handling auth transitions when login/logout rotates session/tokens without the SPA refreshing its cookie.
- Ensuring HTML caching/CDNs never leak tokens or serve one user's token to another.

The new API is a **configuration convenience**, not a "complete security solution in one method call."

## 7. Servlet and Reactive do NOT share the same `spa()` API

This is an easy boundary to miss when a team maintains both Spring MVC and Spring WebFlux services.

| Criterion | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain bean | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Cookie repository | `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| Request handler | `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| Default masking (6+) | `XorCsrfTokenRequestAttributeHandler` | `XorServerCsrfTokenRequestAttributeHandler` |
| **`spa()` API since 7.0** | **Yes, `CsrfConfigurer.spa()`** | **Absent from `ServerHttpSecurity.CsrfSpec` in 7.0** |
| Testing | `MockMvc` + `spring-security-test` | `WebTestClient` + `spring-security-test` |

If you copy:

```java
// INVALID for WebFlux Spring Security 7.0:
serverHttpSecurity.csrf(csrf -> csrf.spa());
```

the compiler will not find `spa()` on `ServerHttpSecurity.CsrfSpec`. Never try to work around this by casting to Servlet `CsrfConfigurer` or importing `CookieCsrfTokenRepository` into WebFlux. They represent two distinct HTTP pipelines.

### 7.1. Recommended Reactive strategy when keeping default BREACH protection

In WebFlux, a clean pattern is keeping the **default WebSession repository** and exposing the token to the SPA via a `GET /csrf` endpoint. The server returns the token exposed by the request handler, and the SPA echoes that exact value in the request header. With the default WebFlux XOR handler, that token may be **masked**; the frontend **must not try to swap it with a raw cookie token**.

Standalone WebFlux example:

```java
package com.example.security.reactive;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webFlux(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/csrf").permitAll()
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Above, `csrf(Customizer.withDefaults())` preserves WebFlux's default CSRF without `spa()`. Next, expose the token from the exchange attribute:

```java
package com.example.security.reactive;

import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfEndpoint {

    @GetMapping("/csrf")
    public Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());
        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter did not expose a token"));
        }

        return tokenMono.map(token ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                    "headerName", token.getHeaderName(),
                    "token", token.getToken()
                ))
        );
    }
}
```

`CsrfWebFilter` exposes `Mono<CsrfToken>` on `ServerWebExchange` under `CsrfToken.class.getName()`; the controller **subscribes by returning a Mono**, never calling `block()` on the event loop. The token exposed by the handler must be sent back unmodified by the client in the returned header name. This is a **different** approach from Servlet SPA reading a raw cookie: never mix token formats or handlers between the two approaches.

The endpoint serves a single purpose: issuing a token to the client in the matching session/exchange. Set `Cache-Control: no-store` on the response and never log tokens. If the endpoint allows anonymous access so clients can fetch tokens before login, review CORS, rate limits, cookies/sessions, and post-login/logout refresh; issuing a CSRF token is **not** equivalent to issuing an authenticated session.

### 7.2. Frontend consuming the Reactive endpoint

JavaScript example with a same-origin API:

```javascript
async function getCsrfEnvelope() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Cannot obtain CSRF token");
  return response.json();
}

async function updateProfile(profile) {
  const csrf = await getCsrfEnvelope();
  return fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(profile)
  });
}
```

Fetching the token before requests avoids stale tokens after login/logout at the cost of an extra HTTP call. You can cache the token client-side for the session lifetime and refresh on auth transitions, provided you test stale-token behavior and avoid storing tokens in `localStorage` or logs. If the API is cross-origin, configure `fetch` credentials and the **CORS allowlist** while keeping cookie scopes accurate.

### 7.3. When using the Reactive cookie repository

WebFlux also has:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
);
```

However, this **only swaps the repository**—it is not equivalent to `HttpSecurity.csrf(csrf -> csrf.spa())`: the default `XorServerCsrfTokenRequestAttributeHandler` resolves masked tokens. An SPA reading a **raw cookie** and sending a raw header may fail against the default handler. If you need a cookie/header flow like Servlet, choose and configure a matching Reactive request handler and ensure tokens are loaded when needed; replacing it with `ServerCsrfTokenRequestAttributeHandler` can **drop BREACH protection**, requiring risk assessment and testing.

A less ambiguous option when JavaScript does not strictly need to read cookies is keeping **WebSession repository + `GET /csrf` returning the handler-exposed token** as in sections 7.1–7.2.

## 8. Same-origin, cross-origin, and cookies: three layers not to conflate

### 8.1. Same-origin via proxy/BFF

Example:

```text
Browser: https://app.example.com
  GET /index.html  ----> CDN/BFF
  GET /csrf        ----> proxy -> Spring Servlet
  POST /api/orders ----> proxy -> Spring Servlet

Browser sees ONLY ONE ORIGIN https://app.example.com
XSRF-TOKEN cookie on app.example.com can be read by JavaScript
Auth session cookie still needs appropriate HttpOnly/Secure/SameSite
```

The advantage is no CORS needed for same-origin fetches and far less confusion over cookie hostnames and credentials. Still, the proxy must forward `Set-Cookie` and `Cookie` properly, preserve Path/Domain, respect caching and HTTPS, and never let login/token endpoints bypass the security chain.

### 8.2. SPA and API on different subdomains

```text
Frontend: https://app.example.com
API:      https://api.example.com

They are DIFFERENT ORIGINS, though potentially SAME-SITE if sharing scheme and registrable domain.
A host-only cookie set by api.example.com:
  -> browser may send it to api.example.com if policy permits
  -> JavaScript on app.example.com CANNOT read that host-only cookie
```

`Access-Control-Allow-Origin: https://app.example.com` lets the frontend read **API responses** under CORS policy; it **does not grant JavaScript access to `api.example.com`'s host-only cookies via `document.cookie`**.

Design options:

| Option | Benefit | Trade-offs to evaluate |
| --- | --- | --- |
| Same-origin reverse proxy/BFF | JS reads XSRF cookie on the same host; no CORS for API calls | Proxy paths, `Set-Cookie`, sessions, and caching |
| `GET /csrf` endpoint returning JSON token | No need for JS to read cookies on the API host | Strict CORS allowlist/credentials, no-store caching, prevent token leakage to foreign origins |
| Cookie `Domain=.example.com` | Scripts on sibling subdomains can see non-HttpOnly cookies in scope | Larger attack surface: compromised subdomain, cookie injection, trust boundaries |
| Switch to Bearer-only API per threat model | No browser auto-sent auth cookie, changing CSRF exposure | Token storage/XSS, auth scheme, must never silently accept cookies |

Never set `Domain=.example.com` on the **authentication session cookie** just so JavaScript can read a CSRF token. Auth cookies should stay tightly scoped; even when sharing a CSRF cookie, assess the risk of untrusted subdomains writing or injecting cookies.

### 8.3. CORS preflight when sending the CSRF header

A cross-origin frontend sending `X-XSRF-TOKEN` and `Content-Type: application/json` usually triggers a preflight:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-xsrf-token
```

The CORS source must permit the **exact frontend origin**, POST method, and matching headers. With cross-origin session cookies, you need `Access-Control-Allow-Credentials: true` alongside a concrete `Access-Control-Allow-Origin`, never a wildcard. The frontend must pass `credentials: "include"` on cross-origin requests.

For Servlet:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(
        List.of("Content-Type", "X-XSRF-TOKEN", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", cors);
    return source;
}
```

Add `http.cors(Customizer.withDefaults())` if the chain needs CORS from this source. With multiple sources, pass `cors.configurationSource(source)` explicitly per chain. **WebFlux must use `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`**, not the Servlet class.

Browsers can still send certain cross-origin requests even when blocked from reading responses; CORS **does not replace CSRF**. Verify unknown origins are denied read access, and verify POSTs missing tokens are rejected by CSRF.

### 8.4. Cookie security and SPA CSRF

- `Secure`: auth/CSRF cookies travel over HTTPS per policy; test local HTTP and TLS proxies separately.
- `HttpOnly`: keep enabled on **authentication session cookies**; only the separate XSRF cookie uses `withHttpOnlyFalse()` for JS reads when the architecture truly needs it.
- `SameSite`: controls whether browsers attach cookies on cross-site requests; **cross-origin differs from same-site**.
- `Domain`/`Path`: cookies must match the page's host/path when JS reads them, and match the API URL when browsers send them.
- Logout/session rotation: old tokens may be cleared and must be re-issued per lifecycle.
- Reverse proxy/CDN config: never cache one user's `Set-Cookie`/token and serve it to another user.

`spa()` does not eliminate **XSS** risk: if an attacker runs JavaScript inside a trusted origin, that script can read non-HttpOnly XSRF cookies. Continue enforcing proper CSP, output encoding, validation, and dependency hygiene. Never advertise CSRF tokens as an XSS defense.

## 9. Multiple security chains: SPA CSRF applies only in the selected chain

Suppose a system separates a Bearer-only API from a cookie-based UI:

```text
@Order(1) API chain: securityMatcher("/machine/**")
          - OAuth2 Resource Server / Bearer JWT
          - No browser auto-sent credentials
          - Can disable CSRF after threat-model review

@Order(2) Browser/SPA chain: remaining matcher
          - Form login / session cookie
          - csrf(csrf -> csrf.spa())
          - CORS, CSP, HTTPS headers, and session policy
          - GET /csrf, POST /api/orders, POST /logout
```

Servlet skeleton:

```java
@Bean
@Order(1)
SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/machine/**")
        .authorizeHttpRequests(a -> a
            .anyRequest().authenticated()
        )
        .csrf(csrf -> csrf.disable()) // Only under Bearer-only threat model
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults())
        );
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/", "/csrf").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .csrf(csrf -> csrf.spa())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults());
    return http.build();
}
```

This is a **chain-splitting skeleton**, omitting production CORS/CSP/cookie settings. Do not use `csrf.spa()` on a machine-to-machine Bearer API where clients never use CSRF cookies; do not disable CSRF on the browser chain simply because another API is stateless.

**Chain level vs. CSRF request matcher level:**

- `securityMatcher` picks the filter chain and decides whether that chain's CSRF filter runs.
- `csrf.ignoringRequestMatchers(...)` (Servlet) exempts a request from CSRF **inside the chain**; it does not authenticate or authorize the request.
- `authorizeHttpRequests(...permitAll())` only decides authorization; `POST /public/feedback` still needs CSRF when inside a protected SPA chain.
- Without a **fallback chain**, URLs outside narrow matchers may enter no Spring Security chain at all. Do not expect Spring Boot to generate a default fallback chain once custom chains exist.

In Servlet Spring Security 7, string URL matchers use `PathPatternRequestMatcher`; when upgrading from 6.x, verify context paths, servlet paths, trailing slashes, and proxy rewrites so `/csrf`, `/login`, and `/logout` hit the intended chain. In Reactive apps, use `ServerWebExchangeMatcher`, never Servlet matchers, to select WebFlux chains.

## 10. Login and logout: when must tokens be re-issued?

### 10.1. Typical token lifecycle

```text
1. Unauthenticated
   GET /csrf -> receives XSRF-TOKEN=T1

2. Submit POST /login
   Session cookie / token T1 + X-XSRF-TOKEN:T1
   -> server authenticates -> CsrfAuthenticationStrategy clears old token

3. After successful login
   SPA fetches GET /csrf -> receives new token T2

4. POST /api/orders
   Authenticated session cookie + X-XSRF-TOKEN:T2
   -> validated before business logic runs

5. POST /logout with valid token
   -> CsrfLogoutHandler clears token, logout handler clears/rotates session

6. SPA calls GET /csrf before next unsafe request
   -> may receive token T3
```

This is an **expected model**, not a guarantee of identical `Set-Cookie` ordering in every app. Security 7 `spa()` re-issues the cookie appropriately when the token loads; depending on redirects, responses, and proxies, the client should still ensure a fresh cookie is visible before POSTing.

### 10.2. When the frontend must refresh

- After initial load if `XSRF-TOKEN` is not yet present.
- After successful login, session fixation protection, or authentication context changes.
- After successful logout, before any subsequent POST/PUT/PATCH/DELETE.
- After session expiration or renewal that invalidates the old token.
- When switching users or tenants/namespaces if token repositories are context-scoped.

If `POST` returns 403, distinguish three failures: **`MissingCsrfTokenException`**, **`InvalidCsrfTokenException`**, and **`AccessDeniedException` from authorization**. Never automatically retry state-changing POSTs blindly without knowing how far the server processed the request; for payments/orders, use idempotency keys and explicit retry policies.

### 10.3. Login endpoints must live in the right security chain

When a chain matches only `/secured/**` while `formLogin` uses the default `/login` endpoint outside that matcher, the login filter does not create a global endpoint. Place login URLs inside the chain's scope or use a fallback protecting `/login` and `/logout`. With a custom login page, the application must serve the real GET page.

**Never convert login/logout to side-effecting GETs** to avoid CSRF. GET logouts can be triggered cross-site. Keep unsafe methods and attach CSRF tokens.

## 11. Testing Servlet with MockMvc: from policy to real cookies

A test suite needs at least two layers:

1. **Spring Security unit/integration:** `spring-security-test` supplies mock users and CSRF tokens to verify the filter chain.
2. **HTTP cookie round-trip:** actually obtain `XSRF-TOKEN` via `GET /csrf`, send both cookie and header, and verify missing/invalid/valid tokens. This is the test specific to the `spa()` flow.

### 11.1. Verify default CSRF remains active

Assuming the app has `POST /api/orders` returning 200 for authorized user `alice` with valid payload, and `MockMvc mvc` includes the filter chain:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void spaPostStillNeedsCsrfToken() throws Exception {
    mvc.perform(post("/api/orders").with(user("alice")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .with(csrf()))
        .andExpect(status().isOk());
}
```

The snippet above assumes controllers/fixtures exist and does not yet prove the `XSRF-TOKEN` cookie works. `with(csrf())` from `spring-security-test` injects a test token directly; it does not test whether JavaScript can read the raw cookie or whether CORS works.

### 11.2. Round-trip cookie/header test for `spa()`

Servlet test reading the cookie from the real repository and sending the raw token in the header:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void spaCookieTokenCanBeSentInRequestHeader() throws Exception {
    MvcResult bootstrap = mvc.perform(get("/csrf"))
        .andExpect(status().isNoContent())
        .andReturn();

    Cookie xsrf = bootstrap.getResponse().getCookie("XSRF-TOKEN");
    assertNotNull(xsrf, "GET /csrf must initialize XSRF-TOKEN");

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .cookie(xsrf))
        .andExpect(status().isForbidden());

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .cookie(xsrf)
            .header("X-XSRF-TOKEN", "intentionally-wrong"))
        .andExpect(status().isForbidden());

    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .cookie(xsrf)
            .header("X-XSRF-TOKEN", xsrf.getValue()))
        .andExpect(status().isOk());
}
```

Because `CookieCsrfTokenRepository` reads the expected token from the cookie, the negative test sending the cookie **without the header** must fail. The positive test sends the **same token** in both cookie and header, unlike server-rendered forms using masked tokens.

If the business endpoint returns 201 or 204, change `isOk()` to match the contract. Tests without an `/api/orders` handler or without `springSecurity()` produce false results. Depending on cookie lifecycle per Spring Security version, tests involving dedicated sessions, custom cookie paths, or proxies need matching fixtures; never conclude production browsers will see the cookie solely from `getCookie` on a mock response.

### 11.3. Testing login/logout and token rotation with a real flow

`with(user("alice"))` only mocks the user; it does **not** trigger real authentication success handlers and session strategies. To verify token clearing/re-issuance:

1. `GET /csrf`, recording token `T1` and the test client's cookie/session.
2. Log in via a **real POST to the login endpoint** (with a valid CSRF token) using test credentials.
3. Verify `T1` is no longer accepted after the authentication strategy invalidates it.
4. `GET /csrf` again to obtain fresh cookie `T2` (if re-issued by the repository).
5. Send the business POST with `T2` in the authenticated session and confirm CSRF passes.
6. POST logout with a valid token and verify the old session is invalidated.
7. `GET /csrf` in the new state and verify the next token before running an unsafe method.

Run this in a cookie-aware client/jar or E2E browser test. Do not hardcode an assumption that tokens rotate on every GET; **what matters is that the old token becomes invalid after token-clearing/rotation events**.

## 12. Testing Reactive with WebTestClient

WebFlux lacks `csrf.spa()`, so tests verify that the **WebSession + `GET /csrf`** choice works properly.

With `WebTestClient client` bound to `ApplicationContext` and `springSecurity()` applied, assuming `POST /api/orders` returns 200 when valid:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void webFluxPostMustHaveCsrfToken() {
    client.mutateWith(mockUser("alice"))
        .post().uri("/api/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/api/orders")
        .exchange()
        .expectStatus().isOk();
}

@Test
void csrfBootstrapEndpointReturnsTokenEnvelope() {
    client.get().uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Cache-Control", "no-store"
        )
        .expectBody()
        .jsonPath("$.token").isNotEmpty()
        .jsonPath("$.headerName").isNotEmpty();
}
```

If infrastructure adds extra `Cache-Control` directives, assert that `no-store` is present rather than comparing the full string verbatim. By default, context-bound `WebTestClient` does not traverse the network, unlike public HTTPS tests. `mockUser()` does not log into a remote server. Real tests must carry the `WebSession` cookie between `GET /csrf` and the subsequent POST, sending the **token returned by the endpoint** in the designated header.

Client setup example:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`csrf()` from `spring-security-test` verifies the server accepts a valid token; separate endpoint and HTTP round-trip tests are needed to prove the SPA actually receives the right token.

## 13. HTTP testing behind a proxy: CORS, cookies, CSP, and HSTS

The commands below are **samples** with illustrative hostnames; run them only against systems you own and are authorized to test:

```bash
# Step 1: bootstrap token, saving cookies to a local cookie jar.
curl -i -c csrf-cookie-jar.txt -b csrf-cookie-jar.txt \
  "https://app.example.com/csrf"

# Step 2: test preflight from an allowed SPA origin.
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-xsrf-token"

# Step 3: preflight from a disallowed origin.
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://untrusted.example" \
  -H "Access-Control-Request-Method: POST"

# Step 4: inspect security headers over public HTTPS.
curl -i "https://app.example.com/"
```

In step 1, the cookie jar holds sensitive tokens/credentials: never commit it to Git, never paste its contents into logs, and delete it per security procedures. `curl` does not enforce CORS policies like a browser, so preflight checks observe HTTP headers rather than replacing real browser tests.

### What to observe

| Observation | When right | When wrong, check |
| --- | --- | --- |
| `XSRF-TOKEN` cookie after bootstrap | Readable by JS on same host, not HttpOnly | Cookie Domain/Path, handler, cache, proxy `Set-Cookie` |
| Auth session cookie | `HttpOnly`/`Secure` per policy | Reverse proxy TLS, container, session flags |
| POST without token | Blocked by CSRF | Was CSRF disabled? Did request hit right chain? |
| POST with raw cookie token in `X-XSRF-TOKEN` | Passes CSRF, proceeds to authorization | XOR/plain handler, expired token, wrong cookie scope |
| OPTIONS valid origin | Valid allow-origin/headers/methods/credentials | CORS source, OPTIONS before auth, ingress |
| OPTIONS unknown origin | Origin not granted access | Overly broad allowlist, proxy reflecting origin |
| HTML response | CSP allows right script/connect sources | CSP served by CDN rather than API |
| HTTPS response | HSTS present when configured | Proxy scheme, forwarded headers, chain header writers |

**A single successful CSRF check does not make the whole app secure:** you still need authorization, validation, XSS prevention, clickjacking defenses, HTTPS, session fixation/timeout controls, and the HTTP firewall.

## 14. Troubleshooting errors when adopting `csrf.spa()`

### Case A — `Cannot resolve method 'spa'`

**Symptom:** Java compiler/IDE cannot find `spa()` inside the `csrf` lambda.

**Likely causes:**

- The project still resolves `spring-security-config` 6.x.
- Using Reactive `ServerHttpSecurity` instead of Servlet `HttpSecurity`.
- Classpath mixes incompatible Spring Security module versions.

**Resolution:** inspect the dependency graph. On Security 7 Servlet, use `http.csrf(csrf -> csrf.spa())`. On Servlet 6.5, use the manual handler or token endpoint pattern for that version. On WebFlux, use `ServerHttpSecurity.CsrfSpec` with a Reactive-specific design; never add Servlet dependencies just to get the method.

### Case B — `XSRF-TOKEN` cookie exists, yet POST still returns 403

**Symptom:** response has `Set-Cookie: XSRF-TOKEN=...`, yet SPA API calls get 403.

**Possible causes:**

1. The SPA **forgot to attach the `X-XSRF-TOKEN` header** and sent only the automatic cookie.
2. The header carries a stale token while the cookie rotated after login/logout.
3. JavaScript read the wrong cookie from a different origin/path.
4. A custom handler/repository overrides `spa()` defaults.
5. Raw vs. masked token format mismatches the server's active XOR/plain handler.
6. The request entered a different security chain or hit a customized CSRF matcher.
7. The `403` is actually an authorization denial, not CSRF.

**How to investigate:** inspect the request in browser DevTools Network tab (Cookie, `X-XSRF-TOKEN`, URL, method, status) and check server logs for `MissingCsrfTokenException`/`InvalidCsrfTokenException`/AccessDenied. Never disable CSRF app-wide to work around it.

### Case C — Works after first login, fails after logout/re-login

**Likely cause:** `CsrfAuthenticationStrategy`/`CsrfLogoutHandler` cleared the token while the SPA kept the old token in memory without re-bootstrapping. Or a redirect issued a new cookie mishandled by proxy/CORS.

**Resolution:** after auth state transitions, fetch a fresh token and replace any cached value; test browser cookie jars, session rotation, load balancers, and HTTP redirects. Never auto-retry side-effecting requests blindly without idempotency controls.

### Case D — No `XSRF-TOKEN` observed after GET despite `spa()`

**Likely causes:** request skipped the `spa()` chain, `/csrf` was served by a CDN, cookie Path/Domain hid it from the page, a custom filter/cache suppressed `Set-Cookie`, or the client handles cookies differently.

**Resolution:** test Servlet `GET /csrf` in `MockMvc` first; then inspect public HTTP at the proxy, cookie jar, and selected chain. In Security 7, the SPA handler loads tokens and writes cookies when needed; do not treat "every GET must emit Set-Cookie" as an invariant, since an existing token may not need re-writing.

### Case E — SPA on `app.example.com` cannot read `api.example.com`'s CSRF cookie

**Cause:** JavaScript on the app host cannot read host-only cookies of the API host. That is a browser origin/cookie-Domain boundary, not a Spring Security handler bug.

**Resolution:** prefer a same-origin proxy/BFF or a JSON token endpoint with controlled CORS and credentials. Broaden cookie `Domain` only after assessing subdomain trust and cookie injection; never disable `HttpOnly` on the auth session cookie.

### Case F — CORS preflight returns 401/403, blocking the real POST

**Likely causes:** `OPTIONS` preflight lacks session cookies; missing/mismatched CORS source, `X-XSRF-TOKEN` missing from `allowedHeaders`, wrong origin/method, or ingress blocking `OPTIONS` before auth.

**Resolution:** send a full preflight test with `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`; ensure the CORS filter runs before authentication. `permitAll()` on OPTIONS does not replace a CORS source.

### Case G — `with(csrf())` tests pass, yet production SPA still hits 403

**Cause:** `spring-security-test` injects a valid token directly in tests; it does not simulate raw cookie lifecycles, JavaScript cookie reads, CORS, or proxies.

**Resolution:** add `GET /csrf` → `XSRF-TOKEN` → `X-XSRF-TOKEN` → POST cookie round-trip tests and E2E browser tests over public HTTPS. Include tests for invalid tokens and stale tokens after login/logout.

### Case H — Spring WebFlux rejects raw cookie tokens despite `CookieServerCsrfTokenRepository`

**Cause:** WebFlux lacks `csrf.spa()` and defaults to `XorServerCsrfTokenRequestAttributeHandler`. Swapping the repository alone does not resolve raw headers vs. masked tokens.

**Resolution:** adopt an explicit pattern such as `GET /csrf` returning the token exposed by the default Reactive handler so the SPA echoes it unmodified, or design a verified custom Reactive handler. Do not silently drop BREACH protection.

### Case I — CSRF works, yet the browser reports CSP/CORS errors

**Cause:** `csrf.spa()` configures only CSRF; it does not grant `Access-Control-Allow-Origin`, `connect-src`, or `script-src`.

**Resolution:** check **who serves the frontend HTML** and its CSP; for cross-origin APIs, update CSP `connect-src` deliberately and configure the API CORS allowlist separately. Never put CSP on API responses expecting it to govern CDN-served HTML.

### Case J — Session cookie expires or differs between token GET and POST

**Likely causes:** bootstrap and business requests hit different session contexts; cookies lack `Secure`/`SameSite`/`Domain`/`Path`; session stores are not shared across replicas; or the session timed out.

**Resolution:** test cookie jar persistence over HTTPS, session persistence/rotation, shared session stores, or appropriate load-balancer topology. Never treat a CSRF token as identity proof; a valid CSRF token does not replace an active authenticated session.

### Case K — `XSRF-TOKEN` exists, yet requests succeed even without the header

**This is an immediate security red flag.** Possible causes: `csrf.disable()` on the active chain, a CSRF matcher excluding the endpoint, method is GET/HEAD/OPTIONS, or requests bypass the Spring Security filter chain.

Identify the `SecurityFilterChain` matching the URL (including `@Order`), HTTP method, and CSRF matcher. Write an authenticated state-changing POST test **with no header and no parameter**; if it succeeds, investigate the exemption before go-live.

## 15. Upgrading an SPA from 6.5 to 7.x

A migration can follow this sequence:

1. **Capture the baseline:** resolved Spring Boot/Framework/Security/JDK, Servlet vs. Reactive, chain matchers, cookie Domain/Path/flags, raw XSRF header, and login/logout flows.
2. **Test before upgrading:** POST missing/invalid/valid tokens; fresh tokens after login/logout; allowed/disallowed preflight origins; CSP, HSTS, and proxy paths.
3. **Verify target APIs:** `CsrfConfigurer.spa()` exists only from Spring Security 7.0 Servlet onward. If staying on 6.5 or running Reactive, use the version/stack-appropriate design.
4. **Simplify Servlet 7:** replace manual SPA handlers and `CookieCsrfTokenRepository.withHttpOnlyFalse()` with `csrf(csrf -> csrf.spa())` once any custom cookie settings are accounted for.
5. **Preserve non-CSRF protections:** authorization, session/authentication, CORS allowlists, CSP, HSTS, cookie security, and header writers; `spa()` does not replace them.
6. **Verify token presentation:** same-origin frontends read the raw token from `XSRF-TOKEN` and send the `X-XSRF-TOKEN` header. Do not confuse it with masked `_csrf` form tokens.
7. **Verify token lifecycle:** test login/logout, ensuring stale tokens are rejected and fresh tokens can be retrieved before the next POST.
8. **Verify multi-chain setup:** SPA requests hit the chain with `spa()`; Bearer-only APIs disable CSRF only with an approved threat model; a fallback chain exists.
9. **Separate Reactive verification:** WebFlux uses its own `ServerCsrfTokenRepository`/`ServerCsrfTokenRequestHandler`; test token endpoints/headers without `spa()`.
10. **Deploy to production-like staging:** TLS proxy, cookie/session store, CORS, CSP/CDN, HSTS, real browsers, and multiple instances.
11. **Monitor post-deploy:** track `MissingCsrfTokenException`/`InvalidCsrfTokenException`, 401/403 rates, and preflight failures without logging tokens/cookies.
12. **Prepare rollback:** cover code plus cookie/session/CORS config; never rely on removing a single dependency while using the Boot BOM.

### Before/after comparison table

| Scenario | Before migration on 6.5 | After migration on Servlet 7+ | Meaning |
| --- | --- | --- | --- |
| Bootstrap GET from same-origin SPA | Creates/reads XSRF cookie via legacy handler | SPA cookie initialized via dedicated config | Client has a token source |
| POST missing `X-XSRF-TOKEN` | 403 | 403 | CSRF protection stays active |
| POST invalid token | 403 | 403 | Token validation remains effective |
| POST valid raw token | Passes CSRF | Passes CSRF | Reads token from SPA header |
| Form using masked token | Works if legacy handler supported XOR | Test both form and header flows | BREACH handling preserved |
| Old token after login/logout | Rejected | Rejected | Rotation/invalidation works |
| Fresh token after login/logout | Works | Works | SPA retains ability to POST |
| Disallowed CORS origin | Denied access | Denied access | CSRF does not replace CORS |
| WebFlux compiling `csrf.spa()` | Unsupported | Still unsupported for this Servlet API | Prevents cross-stack misuse |

This is a **contract expectation table**, not a report from a live project run. Turn each row into an automated test in your own application.

## 16. Practice exercises

### Exercise 1 — Distinguishing CSRF cookie, session cookie, and masked token

An SPA uses `CookieCsrfTokenRepository`, receives `XSRF-TOKEN`, and sends `X-XSRF-TOKEN`. Explain:

- Why automatically sending `JSESSIONID` is not enough to stop CSRF.
- Why `XSRF-TOKEN` is readable by JavaScript while `JSESSIONID` should stay HttpOnly.
- Why a JSP `_csrf` token can differ from the raw string in the cookie.
- What role `CsrfTokenRequestHandler` plays.

### Exercise 2 — Migrating a Servlet 6.5 app to 7

Given a configuration using `CookieCsrfTokenRepository.withHttpOnlyFalse()` and `LegacySpaCsrfTokenRequestHandler`, write the streamlined version using `csrf(csrf -> csrf.spa())`. Add tests verifying `GET /csrf` issues the cookie, POST without the header returns 403, POST with the valid raw header succeeds, and stale tokens are rejected after logout.

### Exercise 3 — Frontend on a different subdomain

The SPA is on `https://app.example.com` and the API is on `https://api.example.com`. The backend issues a host-only `XSRF-TOKEN` cookie for `api.example.com`, and CORS allows `app.example.com`. Why can JavaScript on the app domain still not see the cookie via `document.cookie`? Propose at least two secure architectures (same-origin/BFF, JSON token endpoint with CORS credentials, or risk-assessed `Domain` policy).

### Exercise 4 — WebFlux without `spa()`

Create a WebFlux app with `SecurityWebFilterChain`, `WebSessionServerCsrfTokenRepository`, and a `GET /csrf` endpoint returning the token from the exchange attribute. Have a client POST with the received header/token. Add tests for missing, invalid, and valid tokens. Explain why `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` alone is not equivalent to Servlet SPA configuration.

### Exercise 5 — CORS, CSP, and CSRF in an SPA

A cross-origin frontend sends JSON POSTs with `X-XSRF-TOKEN` and a session cookie. Configure the exact preflight allowlist, `Access-Control-Allow-Credentials`, `SameSite`/`Secure` cookies where needed, and CSP `connect-src` on the **frontend HTML**. Prove disallowed origins receive no CORS grant and requests missing a CSRF token are rejected even when logged in.

### Exercise 6 — Security chains and login/logout

An application has an `@Order(1)` Bearer API chain `/machine/**` (CSRF disabled per threat model) and a browser fallback chain with `csrf.spa()`. Test `POST /api/orders`, `POST /machine/jobs`, `POST /logout`, `GET /csrf`, and `GET /admin/report`. Determine the chain, CSRF, and authorization rules for each URL. Add a test preventing a `/**` API matcher from shadowing the browser chain.

### Exercise 7 — Diagnosing 403 after logout/login

After logout, the SPA retains `T1` in memory; the user logs back in, the backend uses `T2`, yet the frontend sends `X-XSRF-TOKEN: T1`. Design a timely token-refresh flow, distinguish CSRF 403 from authorization 403, and ensure retries cannot create duplicate transactions.

## 17. Checklist before using `csrf.spa()` in production

- [ ] Confirmed **Servlet Spring Security 7.0+**; not calling `spa()` on Reactive `ServerHttpSecurity` or Security 6.5.
- [ ] No single Security module overridden in a way that breaks Spring Boot/Framework/BOM compatibility.
- [ ] Browsers use automatic credentials (cookies/sessions), so **CSRF remains enabled**.
- [ ] `csrf(csrf -> csrf.spa())` resides in the right `SecurityFilterChain` handling SPA URLs.
- [ ] JavaScript reads `XSRF-TOKEN` on the page's hostname/path and sends `X-XSRF-TOKEN`.
- [ ] Auth session cookies remain `HttpOnly`/`Secure`/`SameSite` per policy; only the separate XSRF cookie opens `HttpOnly` when JS truly must read it.
- [ ] Verified BREACH masking on forms/request attributes and raw tokens on SPA headers; BREACH is not disabled globally to "fix 403."
- [ ] Token bootstrap before POST and refresh after auth success/logout success are implemented.
- [ ] Tests cover missing tokens, invalid tokens, valid tokens, stale tokens after login/logout, and real cookie round-trips.
- [ ] For cross-origin SPA/API setups, a BFF/same-origin proxy or risk-assessed token endpoint/`Domain` policy is in place.
- [ ] Exact CORS allowlist, credentials/preflights work, and unknown origins are rejected.
- [ ] Frontend CSP `connect-src`/`script-src`, output escaping, and XSS defenses remain enforced.
- [ ] HSTS and `Secure` cookies are verified over public HTTPS behind reverse proxies.
- [ ] `/csrf`, `/login`, `/logout`, and API URLs hit the right chains with a fallback covering remaining URLs.
- [ ] Servlet and WebFlux use their own repositories/handlers/test stacks; never share one token repository bean across stacks.
- [ ] Never log tokens, session cookies, or JWTs, and never store cookie jars in Git/CI artifacts.
- [ ] Verified with both `MockMvc`/`WebTestClient` **and** real browser/HTTP requests through ingress/CDN.

## Official references

1. [Spring Security 7.0 — What's New](https://docs.spring.io/spring-security/reference/7.0/whats-new.html) — announces the new SPA-based CSRF configuration feature in 7.0.
2. [Spring Security 7.0 — Servlet CSRF](https://docs.spring.io/spring-security/reference/7.0/servlet/exploits/csrf.html) — `csrf(csrf -> csrf.spa())`, token lifecycle, BREACH, deferred tokens, and SPA/HTML form guidance.
3. [Spring Security 7.0 API — CsrfConfigurer](https://docs.spring.io/spring-security/site/docs/7.0.x/api/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html) — `spa()`, `Since: 7.0`, and cookie repository + request handler behavior.
4. [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html) — manual SPA handler example, resolving raw headers vs. masked form tokens, and eager loading prior to the new API.
5. [Spring Security 7.0 — Reactive CSRF](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html) — `WebSessionServerCsrfTokenRepository`, `CookieServerCsrfTokenRepository`, `CsrfWebFilter`, and Reactive request handlers.
6. [Spring Security 7.0 API — ServerHttpSecurity.CsrfSpec](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/web/server/ServerHttpSecurity.CsrfSpec.html) — Reactive CSRF API and how it differs from Servlet `CsrfConfigurer.spa()`.
7. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — preflights, allowed origins, and credentials.
8. [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) and [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — CSP, HSTS, and browser defense layers.
9. [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html) and [Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — validating token enforcement on the right HTTP stack.

**Self-assessment:** Why is `csrf.spa()` not equivalent to `csrf.disable()`? Why do raw cookie tokens need a dedicated request handler when BREACH masking is active? What happens to old tokens after login/logout? Can an SPA on `app.example.com` read a host-only cookie of `api.example.com` solely via CORS? Why can WebFlux not call `ServerHttpSecurity.csrf(csrf -> csrf.spa())`? And which test proves an SPA can actually read the cookie and send back the token, rather than merely proving `spring-security-test.with(csrf())` works?
