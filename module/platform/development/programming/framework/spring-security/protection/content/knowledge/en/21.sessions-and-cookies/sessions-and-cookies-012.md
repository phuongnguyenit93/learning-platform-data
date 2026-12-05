# Session timeout and coordinating with CSRF token lifecycles

## 1. When a user clicks "Save" on a form left open too long

An employee logs into a Spring Security application, opens an edit page, and leaves the browser tab idle. After 20 minutes, the user clicks **Save**. The browser may still hold the session cookie and the CSRF token rendered in the form, yet the server session has expired.

The outcome may be **403 Forbidden**, **401 Unauthorized**, a redirect to the login page, or a "session expired" message, depending on security processing order and API contract. This differs from an authorization error on a resource the user lacks permission to access.

If the development team fixes it by disabling CSRF, inadvertently reissuing a session merely because an old token arrived, or automatically replaying the POST request, they can introduce security vulnerabilities or duplicate transactions.

This lesson belongs to the **Sessions and cookies** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module teaches configuring and testing HTTP/browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection on both Servlet and Reactive. This lesson explains **session timeout and coordinating CSRF token lifecycles**, covering token storage, token issuance/refresh, login/logout, multi-tab apps, multi-instance systems, UX, and real tests.

### Learning objectives

After this lesson, you can:

1. Distinguish session ID, session data, session cookie, CSRF token, and the token presented to the client.
2. Explain why idle session timeout, cookie expiration, and token invalidation are distinct mechanisms.
3. Identify why a CSRF token inside an old `HttpSession`/`WebSession` becomes invalid once the server session expires.
4. Diagram the lifecycle: fetch token → send POST → login/logout → session timeout → fetch fresh token.
5. Configure timeouts and cookies for both Spring MVC/Servlet and WebFlux/Reactive in Spring Boot 3.5.
6. Use `HttpSessionCsrfTokenRepository` and `WebSessionServerCsrfTokenRepository` on the right stacks; evaluate when to use cookie repositories.
7. Design a secure CSRF token endpoint without caching or leaking raw session IDs or tokens through logs.
8. Distinguish 401/302 due to authentication, 403 due to CSRF or authorization, and custom application code 419.
9. Test with MockMvc, WebTestClient, real HTTP servers, session stores, and multi-tab/post-logout scenarios.
10. Propose UX that never silently replays sensitive actions after session expiration.

## 2. Definitions: five commonly confused concepts

| Concept | Where does it usually live? | Purpose | Is it authentication? |
| --- | --- | --- | --- |
| **Session ID** | Browser cookie, e.g., `JSESSIONID`/`SESSION` | References session state on the server/store | A session secret that must be protected; proves no privileges once the session expires |
| **Session data** | Container session, Spring Session Redis/JDBC, or `WebSession` store | Stores security context and per-session data | May contain authentication |
| **Session cookie** | Browser cookie jar | Transports session ID per Domain/Path/Secure/SameSite | Merely the transport for the ID |
| **Expected CSRF token** | `HttpSession`/`WebSession` or cookie repo per config | Compared against the token the client sends on unsafe requests | **Does not** grant identity/privileges |
| **Submitted CSRF token** | Hidden form field or `X-CSRF-TOKEN`/`X-XSRF-TOKEN` | Proves the client holds a token issued for the right context | Does not replace session cookies, authn, or authz |

Two lifecycles must be separated:

- **Session lifecycle** determines whether the user is still considered authenticated.
- **CSRF token lifecycle** determines whether a state-changing request carries a valid token against cross-site request forgery.

They are related yet **not identical**. A valid CSRF token is not a license to automatically restore login after timeout.

### 2.1. What scenario does CSRF protect against?

A browser can automatically send session cookies to a website when a page from another origin initiates a request. CSRF protection requires an extra value **not automatically attached by the browser** on unsafe requests (such as a hidden form field or custom HTTP header), reducing the ability of malicious websites to force the browser to act on the user's behalf.

CSRF is especially critical with **cookie-based authentication**. If an API genuinely has no ambient credentials (e.g., bearer tokens explicitly attached by the client and never auto-sent by browsers), the threat model differs; never enable/disable CSRF merely based on the label "REST API."

### 2.2. Safe methods must truly be read-only

Per HTTP and Spring Security principles, `GET`, `HEAD`, `OPTIONS`, and `TRACE` are considered safe methods for default CSRF checks (though an HTTP firewall may reject `TRACE`). Never place deletions, funds transfers, state updates, or logouts on `GET` to "avoid CSRF."

Methods such as `POST`, `PUT`, `PATCH`, and `DELETE` normally require CSRF checks when using browser credentials susceptible to CSRF.

## 3. Three clocks: idle timeout, cookie lifetime, and token lifecycle

```mermaid
flowchart TD
    A["Browser holds session cookie"] --> B["Server looks up session ID"]
    B --> C{"Session still in store?"}
    C -- "Yes" --> D["SecurityContext and CSRF token repository"]
    C -- "No / expired" --> E["No authn/old token left"]
    D --> F{"Unsafe request has right CSRF token?"}
    F -- "Yes" --> G["Proceed to authorization and business logic"]
    F -- "No" --> H["CSRF 403 or app-specific policy"]
    E --> I["Require login + issue fresh CSRF"]
    I --> J["Do not replay sensitive operations automatically"]
```

### 3.1. Idle session timeout

Server session timeout is typically an **inactivity** window: if the session is not validly accessed within that interval, it expires. Exact rules depend on the container/`WebSession`/Spring Session store and how last-accessed time updates.

**This is not by default an absolute lifetime from login.** If the browser sends periodic requests, the idle timer can keep resetting. A policy requiring "re-login at most every 8 hours" needs an **absolute session lifetime** or separate authentication expiry; setting `timeout=30m` alone does not guarantee logout at 8 hours.

### 3.2. Cookie Max-Age/Expires

A session cookie may be kept by the browser **longer** than the server session. When the user sends the old cookie, the server finds no matching session. Conversely, the browser may clear a cookie before the server store evicts the data.

Example:

```text
Server session idle timeout: 20 minutes
Browser session cookie: no Expires/Max-Age set (session cookie)
User leaves tab open for 25 minutes
Browser still holds cookie while open
Server no longer has session -> user no longer has authn/old CSRF token
```

**A browser session cookie does not mean the server session lives until the browser closes.**

### 3.3. CSRF token lifetime

When the repository stores the expected CSRF token in the session, the token lives **with that session** (unless the framework/app invalidates or rotates it earlier). With a cookie repository, the token may have a different cookie lifetime than the session; that **does not restore authentication**.

**Never assume the CSRF token has its own separate 20-minute clock** without a verified independent TTL implementation.

### 3.4. TTL in Redis/JDBC and clusters

When using Spring Session, server sessions may live in Redis/JDBC. TTL/cleanup and session lookup semantics depend on the repository. Test whether sessions are expired **from the application's perspective**, not just seconds remaining on a Redis key.

With distributed sessions, never accidentally let a token repository use per-instance in-memory sessions; confirm all requests use the same session store and consistent token storage.

## 4. CSRF token lifecycle when using a session repository

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant R as Session + CSRF repository
    B->>S: GET /form or GET /csrf
    S->>R: Load/generate expected CSRF token as needed
    R-->>S: Token bound to session A
    S-->>B: Form field/JSON token + session cookie A
    B->>S: POST /settings + cookie A + token A
    S->>R: Load expected token in A
    R-->>S: Token A
    S-->>B: 200/204 if authn/authz/CSRF valid
    Note over B,R: Session A hits idle timeout on server
    B->>S: POST /settings + cookie A + old token A
    S->>R: Session A not found
    R-->>S: Expected token A no longer exists
    S-->>B: 403 or authn response per config
    B->>S: GET /login or GET /csrf to establish new context
    S-->>B: New session/token; re-login if needed
```

**Key point:** a post-timeout failure is not "the token randomly mutated," but rather **the old expected token is no longer stored in an active session**. If the framework generates a new expected token in a fresh session, the old submitted token fails to match.

### 4.1. Session timeout sends no realtime event to open tabs

In ordinary HTTP request/response flows, when a server-side session expires, an open tab **is not proactively notified by the server**. Only a new request, a purpose-built heartbeat/WebSocket message, or a client-side UX timer detects the change.

A UI countdown saying "1 minute remaining" is only an **estimate**: requests from other tabs, store TTLs, clocks, and network latency can cause the server to expire the session at a different moment.

### 4.2. CSRF does not turn an expired session into an active one

Never handle `403` by simply fetching a new token and continuing with the old identity. Once the session expires, **re-authentication** is required before performing privileged actions. After logging in, fetch a fresh CSRF token if the lifecycle invalidated the previous one.

## 5. When does Spring create and read the CSRF token?

In modern Spring Security Servlet, `CsrfFilter` uses `CsrfTokenRepository` alongside `CsrfTokenRequestHandler`. By default, loading the expected token can be **deferred/lazy**, avoiding reading or creating a session on every GET.

| Request | Must the token be materialized? | Reason |
| --- | --- | --- |
| GET public page using no token | Usually no | Deferred loading avoids unnecessary session IO |
| GET rendering a POST form | **Yes** | Form needs the token |
| GET `/csrf` endpoint | **Yes** | Client explicitly requests the token |
| POST requiring CSRF | **Yes** | Must compare submitted vs. expected token |
| Read-only HTML GET rendering no token | Not necessarily | Avoid creating sessions on every request |
| POST after timeout with old token | Checked; may create a new token/session per config | Does not restore authn; old token is invalid |

### 5.1. Deferred does not mean infinite or self-rotating tokens

Deferred tokens are a **timing strategy for reading/generating**, not a token TTL definition. If an SPA should receive a token after login/logout, the application may need to **proactively read/issue a fresh token** rather than waiting for a GET that never touches the CSRF token.

### 5.2. BREACH masking does not mean the repository token rotates on every request

Spring Security Servlet 6+ includes BREACH mitigation by default via `XorCsrfTokenRequestAttributeHandler`. The token value **presented** in responses can vary due to randomness even while the expected token **stored** in the repository remains unchanged.

Never compare two token strings across two pages to conclude whether the session rotated. Inspect the token in the **repository** and request-handler verification behavior for your stack/version.

Spring Security WebFlux 6+ provides `XorServerCsrfTokenRequestAttributeHandler` for the same role. For SPAs reading raw tokens from cookies, use a compatible request handler rather than blindly copying the cookie value into a header assuming it works with XOR masking.

## 6. Special milestones: login success and logout

In Spring Security Servlet, `CsrfAuthenticationStrategy` clears the previous token on authentication success, while `CsrfLogoutHandler` clears it on logout. Because of deferred loading, a new token **is not necessarily emitted immediately in the login/logout response** unless something proactively materializes it.

```mermaid
sequenceDiagram
    participant B as Browser / SPA
    participant S as Servlet Security
    participant R as CSRF TokenRepository
    B->>S: GET /csrf
    S->>R: Generate/load token A
    S-->>B: token A
    B->>S: POST /login + token A
    S->>R: CsrfAuthenticationStrategy clears token A
    S-->>B: Authentication success / session strategy
    B->>S: GET /csrf
    S->>R: Generate/load token B
    S-->>B: token B
    B->>S: POST /settings + token B
    S-->>B: Success if authorized
    B->>S: POST /logout + token B
    S->>R: CsrfLogoutHandler clears token B
    S-->>B: Session/logout complete
```

**The session ID before and after login need not be the same:** Spring Security enforces session fixation protection and can rotate the ID or create a new session per authentication strategy. Clients must honor the new `Set-Cookie` and fetch the currently valid token.

### 6.1. After login, what does an SPA do?

- Receive login success.
- Update session/authentication state from the server.
- Fetch a fresh CSRF token if the lifecycle cleared the prior token.
- Update the token **in client memory** or via the designed cookie-reading mechanism.
- Only then send unsafe requests needing a token.
- Never keep a pre-login token permanently.

### 6.2. After logout, what does an SPA do?

- Clear sensitive data from tab memory.
- Stop using the cleared token.
- If displaying a login form needing CSRF, fetch a fresh token in the anonymous/new session context.
- Never auto-re-login or restore identity using a CSRF token.
- Test that logout itself can be CSRF-protected (`POST /logout` usually requires a token) and that session cookies are properly invalidated/deleted.

### 6.3. Servlet and Reactive share the concept but differ in implementation

On Servlet, the strategies/handlers named above are explicitly documented components. On WebFlux, `CsrfWebFilter`/`ServerCsrfTokenRepository` run inside the Reactor chain with lifecycle behavior tied to authentication, logout, and session configuration. **Do not copy Servlet's `CsrfAuthenticationStrategy` name as an equivalent WebFlux bean**; instead test token/`WebSession` behavior on your exact version.

## 7. Configuring timeouts in Spring Boot 3.5: Servlet, Reactive, and Spring Session

These three property groups **must not be mixed or treated as unconditionally synonymous**.

### 7.1. Servlet sessions

Example `application.properties` for Spring Boot **3.5.x Servlet**:

```properties
# Server-side idle timeout for HttpSession.
server.servlet.session.timeout=20m

# Secure cookie transport; deploy over real HTTPS.
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
```

`same-site=lax` is only an **example**; if the app needs valid cross-site SSO flows, evaluate `SameSite=None; Secure` alongside CSRF/CORS/threat modeling. Never switch to `None` to fix an error you haven't diagnosed.

### 7.2. Reactive WebSession

Example `application.properties` for Spring Boot **3.5.x Reactive**:

```properties
# Timeout for WebSession in the reactive stack.
server.reactive.session.timeout=20m

server.reactive.session.cookie.secure=true
server.reactive.session.cookie.http-only=true
server.reactive.session.cookie.same-site=lax
```

**Never set `server.servlet.session.timeout` expecting WebFlux to pick it up automatically.** Confirm the runtime is actually Reactive. Boot may select Servlet if both MVC and WebFlux starters are on the classpath.

### 7.3. Spring Session with Redis/JDBC

When using Spring Session auto-configuration to share sessions across multiple instances:

```properties
# Session timeout managed by Spring Session auto-configuration.
spring.session.timeout=20m
```

In Spring Boot 3.5, Spring Session auto-configuration for Servlet can fall back to `server.servlet.session.timeout` if `spring.session.timeout` is unset; with Reactive Redis, verify the store/auto-config and actual values. If a project explicitly enables `@EnableRedisHttpSession`/`@EnableRedisWebSession`, Boot auto-config may back off so certain properties do not apply as expected.

**Verification workflow:** inspect resolved configuration, `maxInactiveInterval`/`maxIdleTime`, and real session storage TTLs in a test environment rather than inferring from properties lines alone.

### 7.4. Quick comparison

| Architecture | Primary timeout to check | Session object | Notes |
| --- | --- | --- | --- |
| MVC/Servlet without Spring Session | `server.servlet.session.timeout` | `HttpSession` | Container/server handling |
| WebFlux without Spring Session | `server.reactive.session.timeout` | `WebSession` | Reactive session store |
| Spring Session auto-config | `spring.session.timeout` | Distributed session repository | Store semantics and TTL |
| Custom session repository | Implementation-specific config | Custom session | Boot properties may not suffice |
| OAuth2/JWT outside sessions | Separate token expiry/refresh policy | Access/refresh tokens | Not synonymous with CSRF/session timeout |

## 8. Servlet: illustrative `HttpSessionCsrfTokenRepository` config

In Spring Security 6.5 Servlet, `HttpSessionCsrfTokenRepository` is the default when using session CSRF. Writing it explicitly clarifies the relationship:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
@EnableWebSecurity
class ServletSessionCsrfSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf", "/login").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(
                new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
```

**This is a single security chain example**, not a complete production config. `/csrf` is open to anonymous users because form login needs a token pre-login; CORS, HTTPS, cookie attributes, response headers, resource authorization, and controller endpoints must still be designed for your app. `permitAll` never means token responses can be cached or shared across arbitrary origins.

### 8.1. Where the expected token is stored

`HttpSessionCsrfTokenRepository` stores the token inside `HttpSession`. When the session disappears, the expected token disappears too. No separate CSRF token database table is needed under this model.

Never write raw session IDs or raw CSRF tokens to logs to "trace rotation"; use repository/metadata tests or standardized event codes instead.

## 9. Servlet: an on-demand token endpoint

For SPAs/APIs needing to fetch tokens actively, Spring Security documents `GET /csrf` with `CsrfTokenArgumentResolver`:

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfEndpoint {

    @GetMapping("/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken()));
    }
}
```

Meaning:

- Reading the token materializes deferred tokens and can create a session when needed.
- The client uses the exact `headerName` returned by the server rather than guessing between `X-CSRF-TOKEN` and `X-XSRF-TOKEN`.
- With XOR/BREACH, the presented value may be masked; send **that exact client-received value** back per the active request handler.
- `Cache-Control: no-store` prevents storing token responses in browser/shared caches; CDNs must still be configured not to cache it.
- The endpoint returns no session IDs, usernames, roles, or other private info.
- Never embed CSRF tokens in URLs/queries to avoid exposure via access logs, `Referer`, and browser history.

**Be careful with CORS:** if this endpoint serves a cross-origin frontend, allow only exact trusted origins/credentials — never add `Access-Control-Allow-Origin: *` with cookie credentials. CSRF tokens must never be handed out as a "public credential" to arbitrary websites.

### 9.1. When should the client call `GET /csrf`?

A sound flow:

1. When loading a page/form requiring unsafe requests.
2. After authentication success.
3. After logout if preparing the login form again.
4. After the server signals an invalid token **and** the client confirms authentication state is valid.
5. When opening a new tab/form after an idle timeout, before user submission.

Do not call `GET /csrf` continuously on every request just to refresh tokens; that adds session-store load and can unintentionally extend idle sessions.

## 10. WebFlux: `WebSessionServerCsrfTokenRepository` and API differences

In Spring Security WebFlux 6.5, `CsrfWebFilter` defaults to storing expected tokens in `WebSession` via `WebSessionServerCsrfTokenRepository`.

| Item | Servlet | Reactive |
| --- | --- | --- |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Session object | `HttpSession` | `WebSession` |
| Repository interface | `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| Load token | `CsrfToken loadToken(HttpServletRequest)` | `Mono<CsrfToken> loadToken(ServerWebExchange)` |
| Save token | `void saveToken(...)` | `Mono<Void> saveToken(...)` |
| Token attribute | Servlet request attribute | `Mono<CsrfToken>` in `ServerWebExchange` |
| Testing | `MockMvc`, `csrf()` request processor | `WebTestClient`, Reactive `csrf()` configurer |
| Session timeout | Servlet/container store | `WebSession`/Spring Session store |

**Never mix Servlet `HttpSessionCsrfTokenRepository` into WebFlux**, and never try to use Servlet `InvalidSessionStrategy` to handle session timeouts in Reactive.

### 10.1. Configuring WebFlux with the `WebSession` repo

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionCsrfSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/csrf", "/login").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(
                new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
```

Some applications use OAuth2 resource servers, Basic auth, or different cookie-based form logins. Authentication configuration must match the architecture. CSRF is retained in the example to protect browser session flows.

### 10.2. Do not block `Mono`

`ServerCsrfTokenRepository.loadToken(...)` and `saveToken(...)` return publishers. Never call `.block()` on the Netty event loop or call `subscribe()` manually. Return/compose publishers so the framework manages the lifecycle.

## 11. WebFlux: safe token endpoint with `Mono<CsrfToken>`

Spring Security WebFlux exposes a `Mono<CsrfToken>` under the `CsrfToken.class.getName()` attribute. In a Reactive controller:

```java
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
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenPublisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            // Misconfiguration: CSRF filter/chain did not expose token.
            return Mono.error(new IllegalStateException(
                "CSRF token publisher is unavailable"));
        }

        return tokenPublisher.map(token ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                    "headerName", token.getHeaderName(),
                    "token", token.getToken())));
    }
}
```

Takeaways:

- Access the publisher and **return the `Mono`** so WebFlux subscribes.
- `GET /csrf` materializes the token when needed without reading sessions on pointless GETs.
- `Cache-Control: no-store` is mandatory in this example's contract and must be tested through proxies.
- If `CsrfWebFilter` is absent from the matched chain, the attribute may be missing. Never synthesize an "unchecked" token to hide misconfiguration.
- `/csrf` is not an endpoint that "extends a session despite logout." It only gives the client a token for the current context; authentication must still be checked separately.

**Do not assume WebFlux has the exact same automatic cookie/token refresh behavior as Servlet.** Verify login/logout and CSRF publisher behavior on your exact Spring Security version.

## 12. When considering storing CSRF tokens in cookies

Sometimes an SPA framework wants to read an `XSRF-TOKEN` cookie and send `X-XSRF-TOKEN`. Spring Security provides two implementations:

| Stack | Cookie CSRF repository | JS-readable config |
| --- | --- | --- |
| Servlet | `CookieCsrfTokenRepository` | `CookieCsrfTokenRepository.withHttpOnlyFalse()` |
| Reactive | `CookieServerCsrfTokenRepository` | `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` |

**Never use a cookie repo solely to paper over session timeouts while ignoring authentication.** A CSRF token in a cookie can outlive the session. After timeout, requests still require authentication and valid permissions.

### 12.1. Servlet cookie repo example

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Snippet placed inside HttpSecurity.csrf(...):
.csrf(csrf -> csrf.csrfTokenRepository(
    CookieCsrfTokenRepository.withHttpOnlyFalse()))
```

### 12.2. Reactive cookie repo example

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Snippet placed inside ServerHttpSecurity.csrf(...):
.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()))
```

**These two snippets replace the default session repo**; do not mix both simultaneously at runtime. Choose the right version and right request handler.

### 12.3. Consequences of `HttpOnly=false`

`withHttpOnlyFalse()` lets JavaScript read the CSRF token cookie. Use this only when the application truly needs JS to read the cookie to populate custom headers. Otherwise, keep `HttpOnly` to protect cookies where possible.

A CSRF token is an **anti-forgery secret**, yet **does not replace session cookies**. When using JS-readable tokens, maintain CSP/XSS defenses because XSS can read the token and perform same-origin actions.

### 12.4. BREACH and SPAs on Spring Security 6+

Servlet 6+ uses XOR masking by default. The `XSRF-TOKEN` cookie usually holds the raw token, whereas values rendered for HTML may be masked. If an SPA reads the raw cookie and sends it in a header while the request handler is not configured to accept it, requests can fail with 403 even when cookie/token haven't expired.

Spring Security docs stress that **SPAs need an appropriate request handler and token refresh after login/logout**. Newer branches provide convenience SPA helpers in some versions; on 6.5 there is a custom handler pattern. Check your API version before copying `csrf.spa()` from newer docs.

**Never disable BREACH protection wholesale** just to make tokens match; understand the raw/masked flow and apply your version's official SPA solution.

### 12.5. CSRF cookies do not guarantee token-session binding

Cookie-based double-submit CSRF requires threat modeling around domains/subdomains, cookie injection/fixation, and comparison semantics. Never trust client-sent cookies as immutable truth. When using a cookie repository in multi-tenant/subdomain apps, evaluate host-only cookies, `Domain`, `Path`, `Secure`, `SameSite`, and subdomain-takeover protection.

## 13. Distinguishing expired sessions, invalid tokens, and insufficient permissions

An unsafe request can be rejected at several layers:

| Symptom | Typical source | Common HTTP status | How to check |
| --- | --- | --- | --- |
| Session gone and request requires login | Authentication entry point | `401` or `302` redirect | Inspect server identity/session |
| Token missing | CSRF validation | `403` | Inspect request header/form field |
| Token differs from session's expected token | CSRF validation | `403` | Compare repository expected in tests; never log raw tokens |
| Token from old tab after login/logout | Token rotation/clear | `403` | Fetch fresh token then retry safely |
| Session expired and old token submitted | CSRF + authn filter order | `403`, `401`, or login redirect | Trace security filters/responses |
| User lacks role | Authorization | `403` | Inspect authorities |
| User does not own record | Service/object authorization | `403` or `404` per policy | Test Alice vs. Bob across tenants |
| Malformed HTTP request shape | Firewall/parser | `400`/other | Distinguish `RequestRejectedException` / server rejection |
| App defines custom code `419` | Custom session-expired API contract | `419` (non-standard) | Do not treat as a Spring Security default |
| Server session store outage | Redis/JDBC outage | `5xx` depending on failure | Store health/metrics; never treat as ordinary logout |

**Do not assume every 403 is a CSRF timeout.** A 403 can also mean insufficient authority; handling it with "auto-refresh and retry" can mask errors and cause unsafe behavior.

### 13.1. `MissingCsrfTokenException` and `InvalidCsrfTokenException`

In Servlet, Spring Security distinguishes missing vs. invalid tokens via their respective exceptions. When custom UX is needed, configure an `AccessDeniedHandler` per docs to return a **stable** error code.

However, never place raw tokens, session IDs, exception messages, or stack traces in the response. A safe body looks like:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{"code":"csrf_invalid","message":"Request must be refreshed before resubmitting"}
```

If the system needs to separate session timeouts from invalid CSRF, inspect **server-side authentication/session state**; never rely solely on exception type as proof the session expired.

### 13.2. Why not automatically replay POSTs?

Suppose an order-creation request already hit the server, yet the client lost the response due to a network timeout. If the frontend gets a 403 on another request, auto-refreshes, and replays all queued POSTs, it can create duplicate transactions.

You should:

- Never auto-replay sensitive operations after session expiry.
- Keep user input client-side only under safe policies and ask confirmation before resubmitting.
- Use idempotency keys/server-side deduplication on payment/order APIs when needed.
- If only the token expired while the session stays valid, refresh the token and **prompt the user to resubmit** rather than bypassing checks.

## 14. UX for long-lived forms and multiple tabs

### 14.1. Forms left open for a long time

An HTML form rendered a token while the session was valid. Once the server session expires, the form still holds the old token. Safe handling:

1. User clicks Save.
2. Server rejects it without applying changes.
3. UI reads authn/CSRF status per API contract.
4. If the session expired, display a re-login prompt (never put credentials in redirect queries).
5. After logging in and obtaining a fresh CSRF token, let the user review form contents and resubmit.
6. Never assume the old session revives; never automatically reuse the old CSRF token.

**Never store all sensitive form data in `LocalStorage` long-term** just for post-timeout recovery. If draft recovery is needed, design encrypted, authorized draft storage or bound data and lifetime per threat model.

### 14.2. Multiple tabs sharing one session cookie

Tab A logs in/out or changes the token; Tab B may still hold an open form with the old token. When B submits, it may hit 403.

Best practices:

- Detect authentication state changes and notify other tabs when appropriate.
- Fetch a fresh token when a tab regains focus/prepares to submit, if the session is still valid.
- Never keep one immutable global token in local storage across multiple login sessions.
- Never let an error in one tab trigger resending POSTs across all tabs.
- Protect every endpoint with authz even when tokens match within the same session.

### 14.3. Polling can extend idle timeouts unexpectedly

An SPA polling `/csrf` or `/notifications` every 30 seconds can keep the session marked active depending on store/filter behavior. Thus the UI advertises "logs out after 20 minutes of inactivity" while the session actually stays alive indefinitely.

If the business needs timeout tied to **real user interaction**, use intentional activity tracking and/or absolute lifetimes; never rely on "periodic token fetches" as a security control.

## 15. Frontend state machine when session/CSRF becomes invalid

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> TokenReady: GET /csrf
    TokenReady --> Authenticating: POST /login + CSRF
    Authenticating --> Authenticated: Login success
    Authenticated --> RefreshToken: Reacquire token
    RefreshToken --> Ready: Token for current context
    Ready --> Ready: GET / Read-only
    Ready --> Ready: Valid unsafe request
    Ready --> NeedsAttention: CSRF invalid response
    Ready --> Expired: Authn/session expired
    NeedsAttention --> RefreshToken: Session still valid
    NeedsAttention --> Expired: Session invalid
    Expired --> Anonymous: User reauthenticates
    Ready --> LoggedOut: POST /logout + token
    LoggedOut --> Anonymous: Clear state, optionally fetch login token
```

### 15.1. Client handling rules

- **401 or login redirect**: handle authentication; never use a CSRF token to bypass it.
- **403 + server-defined CSRF error code**: consider fetching a fresh token **only after confirming session/authentication is valid**; ask the user to resubmit.
- **403 authorization**: display insufficient permissions; do not infinitely refresh tokens.
- **Connection drop/5xx**: never guess whether the request succeeded or failed; rely on idempotency/server-side status.
- **Logout**: clear old tokens and auth state; never replay.
- **CSRF refresh**: never automatically trigger user JWT/refresh-token rotation unless specified by the auth flow.

A `403` response that the client labels "session expired" is **insufficient evidence** by itself to mutate session/authentication state.

## 16. Spring Session and multi-instance systems

In a load-balanced system:

```text
Browser
  ├─ request #1 → instance A
  ├─ request #2 → instance B
  └─ request #3 → instance C
           \       |       /
            Redis / Spring Session
```

With a properly configured distributed session repository, both the authentication context and session-stored CSRF tokens must be visible consistently.

### 16.1. What causes hard-to-reproduce bugs?

| Bug | Symptom |
| --- | --- |
| One instance uses local sessions while another uses Redis | Tokens/logins intermittently work and fail under load balancing |
| Redis session TTL out of sync with app timeout | Sessions expire earlier/later than policy |
| User login rotates session ID while another tab keeps old cookie | Stale form/old token |
| Proxy caches `/csrf` responses | Tokens leaked/shared across users |
| Misconfigured clocks/TTLs/cleanup | Session expiration behaves differently from tests |
| Session store failover or network partition | `5xx`, session read failures, or forced re-login per policy |
| Cookie `Domain`/`Path` mismatches app routes | Requests lack the right session cookie |
| Wrong `SameSite`/`Secure` when TLS terminates at proxy | Cookies withheld on valid flows |
| Custom repositories separate CSRF and session stores inconsistently | Tokens survive past auth sessions or become orphaned |

### 16.2. A test that must cross both instances

In staging with a shared session store and two instances:

1. `GET /csrf` through instance A; receive cookie and token.
2. Using **that exact cookie**, send a valid POST through instance B (in the same authenticated session).
3. Confirm token verification and authorization succeed without relying on sticky sessions.
4. Let the session expire on the server, then verify requests to both A and B are rejected under the same policy.
5. Re-login, fetch a new token, and verify old tokens/cookies grant no privileges.
6. Never store raw tokens in logs or test reports.

Even if a project uses sticky sessions as an optimization, understand failover and cleanup; never treat sticky routing as a complete fix for missing session consistency.

## 17. Cookie policies, HTTPS, and HSTS

CSRF tokens and session timeouts cannot be separated from cookie protection:

| Flag/control | Goal | Notes |
| --- | --- | --- |
| `Secure` | Browser never sends cookies over plain HTTP | End-to-end HTTPS or TLS edge with accurate scheme |
| `HttpOnly` | Limits JS reading of session cookies | Not absolute XSS protection |
| `SameSite=Lax/Strict` | Reduces cross-site cookie sends | Does not replace CSRF tokens |
| `SameSite=None; Secure` | Fits intentional cross-site flows | Requires CORS/CSRF/credential threat model |
| Host-only cookie | Constrains cookie scope | Avoid unnecessary broad `Domain` |
| `Path` | Scopes cookie by route | Not an independent security boundary |
| `Max-Age`/`Expires` | Controls browser cookie lifetime | Not synonymous with server session timeout |
| HSTS | Browser prefers HTTPS after learning policy | Does not encrypt internal backend hops or grant auth |
| `Cache-Control: no-store` | Prevents caching sensitive tokens/forms/bodies | Verify CDN/proxy policies |

**Never set `HttpOnly=false` on the session cookie just because a CSRF cookie must be JS-readable.** The two cookies serve different purposes: JS may need to read `XSRF-TOKEN` in some models, yet never needs to read the session cookie.

### 17.1. TLS termination and forwarded headers

If HTTPS terminates at a reverse proxy, the origin may see plain HTTP. Test `Secure` cookies and absolute redirects **through the public HTTPS domain**. If a proxy allows clients to spoof `X-Forwarded-Proto` or `Host`, the origin can emit wrong cookies/redirects. Trust forwarded metadata only across controlled trust boundaries.

### 17.2. Logout and stale cookies

Servlet session invalidation does not guarantee browsers immediately delete cookies in every container. Spring Security offers `logout().deleteCookies("JSESSIONID")` or `Clear-Site-Data` where appropriate; verify cookie names/session repositories and the real `Set-Cookie` received by browsers.

An old cookie lingering after logout **does not mean** the old session is restored; however, it can trigger spurious invalid-session messages if the app uses an invalid-cookie redirect strategy.

## 18. Server timeout vs. absolute lifetime: never treat them as interchangeable

A banking app requires:

- 15 minutes of inactivity: require re-login.
- Maximum total login duration of 8 hours even during continuous activity.
- Before transferring money: require step-up authentication when needed.

Setting only `server.servlet.session.timeout=15m` or `server.reactive.session.timeout=15m` satisfies the **idle timeout**, not the 8-hour absolute lifetime or step-up.

A complete policy requires a server-managed authentication timestamp checked on ongoing requests, session invalidation, re-auth flows, and resource authorization. Never treat an 8-hour CSRF token lifetime as an absolute session timeout.

### 18.1. Syncing UI timers and server policy

You may expose an **estimated expiration timestamp** to the UI via a protected endpoint, yet the server remains the final authority. Offline clients, multiple tabs, or network latency can make client clocks inaccurate.

Never return raw session IDs or entire session state just to build a countdown timer.

## 19. Testing Servlet with MockMvc: missing, invalid, and valid CSRF

Spring Security Test provides `csrf()` to generate requests with valid CSRF tokens in **mock integration tests**. This is great for proving the CSRF filter applies, yet **does not prove real-time session expiration**.

Fixture endpoint:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SettingsController {

    @PostMapping("/api/settings")
    ResponseEntity<Void> save() {
        // Fixture only; production must validate user/tenant.
        return ResponseEntity.noContent().build();
    }
}
```

Spring Boot 3.5 / Spring Security 6.5 Servlet test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "alice")
class ServletCsrfIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/settings"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/settings")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenCanReachController() throws Exception {
        mvc.perform(post("/api/settings")
                .with(csrf().asHeader()))
            .andExpect(status().isNoContent());
    }
}
```

**Conditions:** the endpoint and security chain from earlier sections are loaded, MockMvc has Spring Security filters wired, and the mock user has route access; `@WithMockUser` only supplies mock test authentication and does not replace a real HTTP login session. If another authz service requires authorities, adjust the test accordingly.

### 19.1. Do not use `csrf()` to "prove tokens do not expire"

`csrf()` generates/injects tokens for test requests via `spring-security-test`. It does not simulate a browser holding a token from a session evicted by the server after 20 minutes.

To test timeout, simulate a repository losing the session or run integration tests against a session store with a short TTL or controllable clock.

## 20. Directly testing the repository when the old session is gone

To prove the link between expected CSRF tokens and Servlet sessions without waiting 20 minutes, test across distinct mock requests:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

class ServletCsrfRepositoryLifecycleTest {

    @Test
    void tokenStoredInOneSessionIsAbsentInFreshRequest() {
        var repo = new HttpSessionCsrfTokenRepository();

        var first = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        CsrfToken token = repo.generateToken(first);
        repo.saveToken(token, first, response);

        assertNotNull(repo.loadToken(first));

        // Simulate a fresh request WITHOUT the old session:
        // represents the server no longer finding the expired session.
        var withoutOldSession = new MockHttpServletRequest();

        assertNull(repo.loadToken(withoutOldSession));
    }
}
```

This is a **repository boundary test**; it runs neither a session clock nor Spring Security filters. It proves a token stored in an old session does not appear on requests lacking that session; it does not by itself prove a POST with a stale token returns 403 in the live application.

To test the full flow, integrate the security chain, session invalidation, and an HTTP client with a cookie jar.

## 21. Reactive WebTestClient: CSRF protection and mock limitations

Spring Security Test for WebFlux provides `SecurityMockServerConfigurers.csrf()`. When requests need an authenticated user, use `mockUser(...)` in tests.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest(properties =
    "spring.main.web-application-type=reactive")
@AutoConfigureWebTestClient
class ReactiveCsrfIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void missingCsrfTokenIsForbidden() {
        client.mutateWith(mockUser("alice"))
            .post().uri("/api/settings")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validCsrfTokenCanReachController() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/api/settings")
            .exchange()
            .expectStatus().isNoContent();
    }
}
```

Requires a matching `POST /api/settings` endpoint in the WebFlux context and active Spring Security WebFilters. `mockUser`/`csrf()` are test configurers **for mock WebFlux integration**, not proof of socket-level cookie/session expiration. Adjust fixture authorities if the app enforces other authorization rules.

### 21.1. Testing the `WebSession` repo must follow Reactor publishers

To test `WebSessionServerCsrfTokenRepository` directly, use `MockServerWebExchange` and `StepVerifier`, verifying `saveToken(...)` completes and `loadToken(...)` returns the expected token in the same `WebSession`. When simulating a fresh session lacking old data, `loadToken` must not find the old expected token.

Never try to `try/catch` synchronous errors out of a `Mono` and never call `.block()` on the event loop.

## 22. Testing real session timeouts over HTTP with a cookie jar

Direct tests through an HTTP server and proxy must use **a dedicated test cookie jar**, never real user cookies.

### 22.1. Manual procedure with a short session timeout on staging

1. Set a small timeout strictly in the test profile, e.g., `server.servlet.session.timeout=30s` or `server.reactive.session.timeout=30s` (depending on stack).
2. Start the real HTTP server, ensuring the right runtime version.
3. Log in a test user or use the anonymous `GET /csrf` flow.
4. Keep the session cookie in the cookie jar and the server-returned CSRF token; never print tokens to logs/public docs.
5. Send one valid authorized POST with the CSRF token and verify the endpoint executes once.
6. Leave **no requests** touching the session for longer than the test store timeout.
7. Resend the stale token/cookie in a separate request with dummy data; confirm **zero state changes occurred**.
8. Distinguish 401/302/403 responses per application contract and backend trace.
9. Re-authenticate, fetch a fresh token, and test a new user-confirmed POST.
10. Verify logout and that old cookies/tokens cannot restore privileges.

Do not call heartbeat APIs while waiting for timeout; that can reset the idle timer and make tests "never expire."

### 22.2. `curl` example for GET token and cookie jar

```bash
# Staging only with dummy data and trusted HTTPS.
# Cookie jar and responses may hold secrets; protect test files.
curl --silent --show-error \
  --cookie-jar ./session-test.cookies \
  --cookie ./session-test.cookies \
  --header 'Cache-Control: no-store' \
  'https://staging.example.test/csrf'
```

The example shows **only how to persist cookies across requests**, omitting JSON token parsing to avoid printing raw tokens to console/CI logs. In real scripts, parse JSON into a secret variable safely, send it via `X-CSRF-TOKEN` or the header name returned by the endpoint, and delete the cookie file after the test.

On PowerShell, use `curl.exe` and matching file-protection rules. Never pass `--insecure` to bypass TLS certificate errors.

### 22.3. Why are two test layers needed?

| Level | Proves | Does not prove |
| --- | --- | --- |
| MockMvc/`csrf()` | CSRF filter accepts/rejects mock test tokens | Real server session timing |
| WebTestClient mock/`csrf()` | Reactive security filter behavior | HTTP session cookie/browser lifecycle |
| Direct repository unit test | Token saved/loaded within session scope | Final HTTP status/authn flow |
| Real HTTP server with cookie jar | Cookies + session store + security chain + endpoint | CDN/Ingress policies if hitting origin directly |
| E2E through proxy | HTTPS, forwarding, cookie flags, caching, sessions across hops | Some browser-specific `SameSite`/HSTS edge cases |
| Browser integration | `SameSite`/`Secure`, multi-tab/redirect UX | Internal Redis TTL without telemetry |

## 23. Tests with a controllable clock

Never put `Thread.sleep(20 * 60 * 1000)` in CI. Instead:

- For session stores supporting a fake clock, inject a `Clock`/time source where available.
- For Spring Session Redis, use a short test TTL in an isolated container and assert session lookup behavior, **without** depending on exact millisecond cleanup.
- For servlet containers or `WebSession` stores without time travel, use a short-timeout profile at the E2E layer with bounded retries.
- Use fixtures backed by a session repository with controllable expiration behavior to test business responses.
- Verify timeout **at read/lookup time**; an uncollected physical record must never still count as an active session.

### 23.1. Test both before and after the threshold

| Case | Action | Expectation |
| --- | --- | --- |
| X01 | POST before session expiry, valid token | Succeeds when authorized |
| X02 | POST before session expiry, bad token | 403, no state change |
| X03 | POST after expiry, stale cookie/token | No state change; authn/CSRF per contract |
| X04 | GET `/csrf` after expiry | Token for fresh context; does not auto-restore login |
| X05 | Re-login then POST with old token | Fails if token was rotated/cleared per version |
| X06 | Re-login then fetch fresh token and POST | Succeeds when user is authorized |
| X07 | Logout then send old POST | Does not restore privileges |
| X08 | Tab A logs out, Tab B submits old form | No state change |
| X09 | Two instances share session store | Behavior independent of instance |
| X10 | Continuous idle polling | Clarifies whether traffic extends the session |
| X11 | Absolute lifetime policy | Even with heartbeats, demands re-auth on schedule |
| X12 | Cookie survives after server session expiry | Never grants access solely via cookie |
| X13 | Invalid cookie after logout | Clean UX, no redirect loop |
| X14 | Timeout during in-flight POST | No half-baked state or duplicate business retries |

## 24. Safe observability and error diagnosis

Never log:

- Session IDs or `JSESSIONID`/`SESSION` values.
- Raw CSRF tokens, `X-CSRF-TOKEN`, `X-XSRF-TOKEN`.
- `XSRF-TOKEN` cookies or `Authorization` headers.
- Full request queries/bodies containing private data.
- Repeated stack traces for ordinary CSRF 403s.

Do log:

| Field | Example | Purpose |
| --- | --- | --- |
| Event code | `CSRF_MISSING`, `CSRF_INVALID`, `SESSION_EXPIRED` | Categorization |
| Service/instance | `documents-api/instance-2` | Node identification |
| Valid timestamp/trace ID | Infra-controlled `trace-id` | Cross-hop correlation |
| Route category | `/api/settings` template, not raw URL | Feature grouping |
| Status | 401/403/302 | Contract verification |
| Authn presence | Label `anonymous`/`authenticated` | Distinguish authn |
| Store health | Redis read/TTL counters | Detect infra faults |
| Client type | Controlled label `browser`/`SPA`/`mobile` | Compare behavior |

Never put raw session IDs or raw tokens into metric labels — that both leaks secrets and blows up cardinality.

### 24.1. Ordered diagnosis

1. Determine whether the browser sent a session cookie (presence only; never store the value).
2. Check whether the server/store still holds a valid session.
3. If the session exists, check whether the expected CSRF token is in the repository.
4. Check whether the request sent the header/form token under the configured name.
5. Check whether login/logout just occurred and cleared/rotated the token.
6. Check multi-tab interactions and proxy caching of `/csrf`.
7. Distinguish CSRF 403 from authz 403 and session-expired 401/302.
8. Check `Secure`/`SameSite`/CORS/HTTPS if the browser withheld the cookie.
9. In clusters, verify consistent store and routing.
10. Run positive/negative regressions before altering policies.

## 25. "Fixes" to avoid

| Anti-pattern | Why it is dangerous | Solution |
| --- | --- | --- |
| `csrf.disable()` because old forms return 403 | Re-opens cross-site state mutations | Keep CSRF; handle token lifecycle |
| Auto-resubmitting POSTs after 403 | Can cause duplicate transactions or bypass UX confirmation | Re-auth/refresh with confirmation |
| Using old tokens to reconstruct authn | CSRF is not a credential | Re-login via auth mechanism |
| Assigning 419 across all errors by default | 419 is not a standard Spring Security status | If using custom 419, document and test it |
| Increasing timeout to infinity | Widens stolen-session exposure window | Choose TTL via threat modeling |
| Polling `/csrf` continuously to keep sessions alive | Can defeat idle timeouts | Separate idle/absolute lifetimes and UX |
| Storing CSRF tokens in `LocalStorage` long-term | XSS/stale-state risks | Short-lived memory or reviewed cookie strategy |
| Caching `GET /csrf` at the CDN | User A's token can leak to User B | `no-store` and edge cache bypass |
| Making session cookies JS-readable because XSRF cookies need reading | Exposes session IDs to XSS | Keep session cookies `HttpOnly` |
| Trusting CSRF cookies instead of authentication | Token cookies grant no privileges | Authn/authz and service checks |
| Skipping CORS checks with credentials | Improper cross-origin reading of tokens/data | Origin/credentials allowlist |
| Skipping multi-tab tests | Stale forms after logout/login | Multi-tab negative tests |
| Testing `csrf()` and claiming timeout PASS | Test helpers do not run session clocks | E2E session store/clock-controlled tests |
| Using sticky sessions to hide broken stores | Failover will break | Proper shared session repository |
| Printing tokens/IDs to logs for debugging | Leaks session/token secrets | Event codes and safe trace IDs |

## 26. Comprehensive hands-on exercise

A Spring Boot 3.5 application provides:

- Cookie-based session form login.
- `GET /csrf` for SPAs.
- `POST /api/settings` updating user preferences.
- `GET /api/documents/{id}` reading data per owner/tenant.
- `POST /logout` to log out.
- A frontend with multiple tabs occasionally hitting 403 after 20 minutes.
- A two-instance cluster storing sessions in Redis via Spring Session.
- HTTPS terminating at a reverse proxy.
- A CDN currently caching some 200 and 404 responses by URL.

The dev team plans to disable CSRF to avoid post-timeout form errors. Redesign it against the following requirements.

### Tasks

1. Diagram Browser → session cookie → server session store → CSRF repository → security chain.
2. Distinguish the 20-minute idle timeout, cookie `Max-Age`, and CSRF token lifecycle.
3. Write Servlet config with `HttpSessionCsrfTokenRepository` and WebFlux config with `WebSessionServerCsrfTokenRepository`.
4. Choose `server.servlet.session.timeout`/`server.reactive.session.timeout` for the right stack.
5. When using Spring Session, evaluate `spring.session.timeout` and Redis TTL.
6. Write a non-cached `GET /csrf` returning no session ID.
7. Design login-success/logout-success flows that acquire fresh tokens when needed.
8. Explain the difference between raw expected tokens and masked tokens from BREACH protection.
9. If the SPA uses an XSRF cookie, evaluate `withHttpOnlyFalse()`, XSS, and version-appropriate custom request handlers.
10. Distinguish CSRF 403, authorization 403, authentication 401, and store failures.
11. Design UX for long-open tabs without replaying unsafe requests.
12. Write MockMvc tests for missing/invalid/valid CSRF.
13. Write WebTestClient tests for missing/valid CSRF.
14. Write a direct repository test proving tokens from another session cannot be reused.
15. Write an E2E timeout test with a cookie jar and short session timeout.
16. Run negative tests post-login/logout: old tokens cannot re-grant privileges.
17. Test multi-tab: Tab A logs out, Tab B submits.
18. Test shared Redis sessions across two instances and failover.
19. Verify `Secure`/`HttpOnly`/`SameSite` cookies through the HTTPS proxy.
20. Verify the CDN caches neither `/csrf` nor account data.
21. Test owner/tenant authz separately from CSRF.
22. Propose telemetry that never exposes session IDs/tokens, plus rollback criteria.

### Answer hints

- Session timeout removes the expected CSRF token from the server session repo; tabs holding stale tokens/cookies do not revive the session.
- Fetching a new token must accompany authn verification, requiring re-login if the session is gone.
- Login/logout can invalidate CSRF tokens, especially Servlet `CsrfAuthenticationStrategy`/`CsrfLogoutHandler`; SPAs must actively refresh when needed.
- Test framework `csrf()` does not replace time/store-based session timeout tests.
- Cookie repositories change where expected tokens live, without fixing session expiry or user auth.
- Never disable CSRF, never auto-replay POSTs, and never put state changes on GET.
- Private data is protected by authentication, service owner/tenant authorization, and cache policies.
- SLIs should separate invalid/missing CSRF, session expired, authz denied, and Redis errors.

## 27. Acceptance checklist

- [ ] Confirmed whether the app runs Servlet or Reactive.
- [ ] Cross-checked Spring Boot/Security versions and the actual CSRF repository.
- [ ] Configured server timeout in the right namespace.
- [ ] When using Spring Session, verified actual properties and TTLs.
- [ ] Understood idle timeout differs from absolute lifetime and cookie `Max-Age`.
- [ ] Session cookies have `Secure`/`HttpOnly`/`SameSite` matching HTTPS/SSO.
- [ ] Tokens/session IDs are never placed in URLs or logs.
- [ ] `GET /csrf` sets `no-store` and is not cached by CDNs.
- [ ] CSRF tokens load on demand rather than forcing loads on pointless GETs.
- [ ] Checked BREACH masking vs. repository tokens.
- [ ] After login/logout, clients fetch fresh tokens when lifecycle demands it.
- [ ] Old tokens never restore authentication after timeout.
- [ ] Sensitive operations are never auto-replayed after 401/403/network failures.
- [ ] Distinguished CSRF 403 from authorization 403.
- [ ] Verified redirect/login UX for expired sessions and stale cookies.
- [ ] Tested long-open forms and multi-tab logout/login.
- [ ] Tested Servlet with MockMvc and Reactive with WebTestClient.
- [ ] Tested session expiration against a real store/HTTP server, not just mock tokens.
- [ ] Tested multi-instance clusters and shared stores.
- [ ] Verified CORS/cookies/callbacks through reverse proxies.
- [ ] Authn and owner/tenant authorization do not depend on CSRF tokens.
- [ ] `Cache-Control`/CSP/HSTS/HTTP firewall remain enforced per architecture.
- [ ] Metrics/log events omit session IDs, CSRF tokens, and credentials.
- [ ] Rollback tests exist in case timeout/config changes break legitimate clients.

## References

- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html): `HttpSessionCsrfTokenRepository`, deferred tokens, BREACH, SPA, login/logout, and session timeout.
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSessionServerCsrfTokenRepository`, and session timeout.
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html): invalid sessions, timeouts, cookie cleanup.
- [Spring Security — Servlet CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and invalid token tests.
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` `csrf()` configurer.
- [Spring Security — WebSessionServerCsrfTokenRepository Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html): token stored in `WebSession`.
- [Spring Security — ServerCsrfTokenRepository Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html): Reactive generate/load/save token.
- [Spring Security — CookieServerCsrfTokenRepository Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html): CSRF cookies in Reactive.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): session timeouts and cookie settings.
- [Spring Boot — Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html): `spring.session.timeout` and Redis/JDBC sessions.
- [Spring Framework — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html): Reactive session lifecycle.
- [Spring Session — Reference](https://docs.spring.io/spring-session/reference/): distributed session repositories and timeouts.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, cookie patterns, and defense in depth.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): idle/absolute timeouts, cookie protection, and re-auth.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): client-side storage considerations.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie lifetime and attributes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): safe/unsafe methods and statuses.
