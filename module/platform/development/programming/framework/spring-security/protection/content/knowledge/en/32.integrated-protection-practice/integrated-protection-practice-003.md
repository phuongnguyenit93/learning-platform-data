# Separating Bearer-Token API Zones from Cookie-Session Zones

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — protecting HTTP and browser traffic in Spring Security across CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions, configured and tested on both Servlet and Reactive stacks.  
> **Practice Task:** Design two security zones in **the same Spring Boot application**: a **machine-to-machine zone accepting only Bearer tokens**, and a **browser/SPA zone using session cookies and CSRF**. The core goal is not just writing two configs, but **proving there is no authentication fallback between the two zones**.

## 1. Problem to Solve

An order management system serves two types of clients:

1. **Browser/SPA:** Users open `https://portal.example.test`, log in via a form, receive a session cookie, and call `/api/web/orders` and `/api/web/profile`. The browser automatically sends cookies according to its policy.
2. **Partner servers or batch jobs:** Call `/api/m2m/reports` and `/api/m2m/jobs`, attaching `Authorization: Bearer <access-token>` issued by an identity provider. The machine API **must not accept session cookies**.
3. **Shared resources:** `GET /`, `GET /login`, `GET /assets/**`, and `GET /csrf` to support the browser.
4. **Administration:** `/admin/**` is restricted to administrators in a browser session; it should not become a machine API by accident.
5. **Undeclared paths:** Must never become accessible by default simply because a request is authenticated via any mechanism.

Common pitfall: an engineer writes `http.csrf(csrf -> csrf.disable())` because "endpoints under `/api` are REST," and adds `oauth2ResourceServer().jwt()` alongside `formLogin()` in the same filter chain. The result is either **CSRF disabled for the browser**, or machine endpoints accidentally accepting browser session cookies.

### 1.1. Learning Outcomes

Learners will be able to:

- Diagram the two trust boundaries, two credential contracts, and request/response flows.
- Write **multiple Servlet `SecurityFilterChain` beans** with accurate `@Order` and `securityMatcher`.
- Write the equivalent **`SecurityWebFilterChain` Reactive** configuration without mixing Servlet and WebFlux APIs.
- Keep **CSRF enabled** for cookie sessions and exempt CSRF only for a machine chain that truly never uses browser auto-credentials.
- Enforce Bearer headers on the machine API with no cookie fallback, Basic auth, form login, or remember-me.
- Distinguish **stateless** in the machine chain from session lifecycles in the browser chain.
- Validate JWT issuer/audience/expiry/signature and map scopes to authorities (or use opaque token introspection where appropriate).
- Design proper HTTP 401/403 and `WWW-Authenticate` responses instead of login redirects on the machine API.
- Ensure CORS, CSRF, session cookies, headers, HTTPS, proxies, and CDNs introduce no bypasses.
- Write tests proving **cookie-only is rejected**, invalid bearer + cookie does not fall back, valid token lacking scope gets 403, and web POST missing CSRF is blocked.
- Establish regression gates so route, chain, or framework changes never silently erode the boundary.

## 2. Two Credential Types and One Critical Boundary

**Cookie sessions** and **Bearer tokens** differ in how credentials are transmitted, not in whether responses are JSON or whether a JWT is used.

| Property | Browser Cookie Zone | Machine Bearer Zone |
|---|---|---|
| URLs | `/api/web/**`, form login/logout | `/api/m2m/**` |
| Primary Client | Browser, SPA, or BFF | Batch job, service, partner |
| Credential | Session cookie auto-sent by browser | `Authorization: Bearer ...` explicitly added |
| Server Authentication | `HttpSession`/`WebSession` + security context | Resource Server JWT or opaque access token |
| CSRF | **Keep enabled** on unsafe requests | Can be **narrowly exempted** if strictly no cookie fallback |
| Cookie-only | Allowed if session is valid | **Must be rejected** |
| Bearer-only | Does not grant a browser session | Allowed if token is valid and scope suffices |
| Unauthenticated Response | Login redirect for HTML; 401 if AJAX contract requires | **401**, never login redirect |
| Insufficient Permissions | 403 | 403, often with insufficient-scope challenge if supported |
| Server State | Session and CSRF repository | Independent of browser sessions |
| Private Caching | `no-store` + CDN bypass | `no-store` + CDN bypass |
| Logout | Invalidates session, CSRF lifecycle | No session `/logout`; IdP token expiry/revocation |
| Key Tests | Missing/valid CSRF on form POST, session rotation | Valid/invalid/missing bearer, **cookie-only** |

**Critical failure criterion:** A `GET /api/m2m/reports` request carrying only a logged-in user's `JSESSIONID` returns 200. That proves the machine zone accepted an out-of-contract credential.

### 2.1. Why Do Cookies Trigger CSRF Risk?

Browsers attach cookies automatically whenever host/path/SameSite rules match, including requests initiated by external sites in certain contexts. Thus any endpoint relying on cookies to authenticate state-changing requests needs CSRF defense.

An explicit Bearer header is not automatically included by cross-site HTML forms. Therefore a **bearer-only API with no cookie fallback** can normally be exempted from CSRF, while still enforcing token validation, scope/authorization checks, CORS, XSS defenses, and auditing.

**If an access JWT is stored in a cookie** instead of the Authorization header, the request falls under the **auto-sent credential model** and CSRF risk returns. Naming a token "JWT" does not make a cookie behave like a bearer-only header API.

### 2.2. Golden Rule

> Base CSRF decisions on **how the browser transmits credentials**, not on whether a path contains `api`, returns JSON, or uses JWTs.

## 3. Target Architecture

```mermaid
flowchart TD
    B["Browser SPA\nSESSION cookie + CSRF"] --> E["HTTPS edge / CDN / ingress\nstrip spoofed forwarded headers"]
    M["Batch / Partner\nAuthorization: Bearer"] --> E
    E --> F{"Servlet FilterChainProxy\nselects first matching chain"}
    F -->|"/api/m2m/**"| R["Chain #1: Resource Server\nstateless + JWT/opaque\nnarrow CSRF exemption"]
    F -->|"remaining routes"| W["Chain #2: Browser\nform login + cookie session\nCSRF enabled"]
    R --> A["Scope + domain authorization"]
    W --> C["Role + owner authorization"]
    A --> D[("Services / DB")]
    C --> D
```

In WebFlux, the selector evaluates `SecurityWebFilterChain` beans using `securityMatcher` and `@Order`; the **first matching chain** semantics are equivalent, though filter and HTTP APIs differ.

### 3.1. A Request Never "Runs Through Both Chains"

Once `/api/m2m/reports` matches Chain #1:

- Chain #2 does not run to add form login.
- It must not "fall back to cookies" when the Bearer token is missing or invalid.
- Chain #1's authentication filters, CSRF rules, and authorization rules govern the request.
- If Chain #1 fails to match due to a path rewrite or ordering error, the request can fall into the browser chain—**tests must catch this**, rather than relying on comments in code.

**Assigning the chain's `securityMatcher`** is distinct from placing rules in `authorizeHttpRequests`. `securityMatcher` chooses which chain handles the request; `authorizeHttpRequests.requestMatchers` enforces rules **inside the chosen chain**.

## 4. Threat Model and Assets

| Risk | Scenario | Defense |
|---|---|---|
| Cookie fallback | Valid browser cookie calls machine endpoint | Machine chain never reads cookies/sessions |
| Invalid bearer fallback | Bad bearer alongside valid cookie | Never falls back to form/session auth |
| Site-wide CSRF disabled | Cross-site POST to `/api/web/orders` | CSRF disabled only inside the machine chain |
| Chain shadowing | Browser matcher/`@Order` catches `/api/m2m/**` first | Specialized chain ordered first, verified by regression tests |
| Scope confusion | Token with `reports.read` creates jobs | Require `SCOPE_jobs.write` on POST jobs |
| Role/scope confusion | `ROLE_ADMIN` treated like `SCOPE_admin` | Use exact authority namespaces |
| Forged or expired JWT | Attacker self-signs token or picks `alg` | Verify issuer, signature, `alg`, expiry, audience |
| Token from query/cookie | Resource server accepts tokens elsewhere | Strict Bearer header-only resolver contract |
| Host/forward spoofing | Client sends `X-Forwarded-Proto/Host` | Edge strips/overwrites; origin kept private |
| Session hijacking | Leaked or non-Secure cookie | TLS, cookie flags, fixation protection |
| Browser XSS | Malicious script steals CSRF or reads data | CSP, output encoding, HttpOnly session cookie |
| Cache data leak | CDN caches private response, serves HIT across users | `no-store` + route cache bypass |
| URL normalization | Encoded path routes into wrong chain | Firewall, ingress normalization, path tests |
| CORS wildcard | Cross-origin SPA reads credentialed response | Exact allowlist, Vary/cache variants |
| Excessive privileges | Authenticated token lacks ownership | Service/domain authorization |

### 4.1. Do Not Confuse "Stateless" with "Secure"

`SessionCreationPolicy.STATELESS` mainly stops Spring Security from storing/reading `SecurityContext` via `HttpSession` through standard mechanisms. By itself it **does not prove**:

- Custom filters are not reading cookies.
- Handlers are not reading sessions directly.
- A gateway is not injecting an `X-User` header trusted by the app.
- Requests are not passing tokens in query parameters.
- JWTs are properly verified.
- Scope/owner authorization is enforced.

Verify with real requests—especially **cookie-only with a valid session**.

## 5. Route and Permission Contract

| Method/Path | Expected Chain | Credential | Permission | CSRF |
|---|---|---|---|---|
| `GET /` | Browser | Public | Public | No token needed |
| `GET /login` | Browser | Public | Public | Not for GET |
| `POST /login` | Browser | Anonymous + session CSRF | Authentication | **Enabled** |
| `POST /logout` | Browser | Session + token | Logout | **Enabled** |
| `GET /csrf` | Browser | Anonymous or session | Token bootstrap | Not for GET |
| `GET /api/web/profile` | Browser | Session cookie | Authenticated + owner | Not for GET |
| `PATCH /api/web/profile` | Browser | Session cookie | Owner | **Enabled** |
| `POST /api/web/orders` | Browser | Session cookie | Business authorization | **Enabled** |
| `GET /admin/reports` | Browser | Session cookie | `ROLE_ADMIN` | Not for GET |
| `GET /api/m2m/reports` | Machine | Bearer header | `SCOPE_reports.read` | Narrowly exempted |
| `POST /api/m2m/jobs` | Machine | Bearer header | `SCOPE_jobs.write` | Narrowly exempted |
| Undeclared `GET /api/m2m/**` | Machine | Bearer | **Deny by default** | Per chain |
| `GET /assets/**` | Browser | Public | Public | No |
| Any other route | Browser fallback | Not public by default | **Deny by default** | Per method |

**Proactively handle** `/api/m2m`, `/api/m2m/`, case variants, encoded slashes, proxy prefixes, and method overrides. Path matcher semantics depend on Servlet/WebFlux/Framework versions and configuration, so never assume `"/api/m2m/**"` alone covers every variant as expected.

## 6. Preparing Lab Dependencies

Maven example with versions managed by Spring Boot BOM:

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
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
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

If the app renders HTML forms via Thymeleaf, add `spring-boot-starter-thymeleaf`. If choosing WebFlux, replace `spring-boot-starter-web` with `spring-boot-starter-webflux` (and do not copy Servlet `Filter` APIs).

**Example scope:** Spring Boot 3.x + Spring Security 6.x + Java 17+ for Servlet; APIs and properties may change in Spring Boot 4.x/Spring Security 7.x. Verify compilation and runtime against your project's version. Snippets illustrate design patterns, not a full repository.

## 7. Servlet: SecurityFilterChain #1 — Bearer-Only API

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.savedrequest.NullRequestCache;

@Configuration
public class HttpSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain machineApi(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/api/m2m/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/m2m/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST,
                    "/api/m2m/jobs")
                    .hasAuthority("SCOPE_jobs.write")
                .anyRequest().denyAll())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache()))
            .csrf(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

### 7.1. Explaining the Boundaries

| DSL | Role |
|---|---|
| `@Order(1)` | Specialized chain executes before browser fallback |
| `securityMatcher("/api/m2m/**")` | Restricts this **chain** to the machine URL family |
| `hasAuthority("SCOPE_reports.read")` | Only tokens carrying this scope may read reports |
| `hasAuthority("SCOPE_jobs.write")` | Only tokens with write scope may create jobs |
| `anyRequest().denyAll()` | Prevents new machine endpoints from opening implicitly |
| `STATELESS` | Does not store/read `SecurityContext` in sessions |
| `NullRequestCache` | Does not save requests for login redirects |
| `csrf.disable` **inside this chain** | Exempts CSRF solely for bearer-header-only clients |
| `formLogin.disable` | Rejects form/session authentication in the machine chain |
| `httpBasic.disable` | Prevents unintended Basic auth acceptance |
| `oauth2ResourceServer.jwt` | Authenticates Bearer JWTs via decoder/validators |

Never rely solely on the assumption that machines send `Authorization`: verify that **a request with no Bearer token and a real cookie** gets 401, and `Authorization: Bearer invalid` + a real cookie also gets 401.

### 7.2. Why Configure the JWT Resource Server?

`oauth2ResourceServer().jwt()` does not turn arbitrary strings into valid access tokens. It requires a `JwtDecoder` enforcing issuer, JWKS, signature, and claim validation. The resource server must confirm tokens were issued by a trusted authority, are unexpired, target the right audience/purpose, and carry required permissions.

In deployment, configure the issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.test/realms/production
```

This is an **illustrative** URL; use your real issuer/metadata endpoint over trusted TLS. Never build a decoder that skips signature checks or allows arbitrary token algorithms. `issuer-uri` validates the issuer; **verify or explicitly configure audience validation per your API contract** rather than assuming every version checks your intended audience automatically.

### 7.3. Scope-Based Authorization

Spring Security OAuth2 Resource Server typically maps the `scope` or `scp` claim into authorities prefixed with `SCOPE_`. For example, a token with `scope="reports.read"` produces `SCOPE_reports.read` by default.

**Do not confuse**:

- `ROLE_ADMIN`: typically used by `hasRole("ADMIN")` for browser users.
- `SCOPE_reports.read`: permission derived from an OAuth2 access token.
- JWT `roles` or nested `realm_access` claims: may require a custom converter and do not always auto-map to `ROLE_*`.
- `aud`: token audience, not a permission.
- `sub`: token subject, does not automatically grant access to all resources.

### 7.4. Business-Layer Protection

A token with `SCOPE_reports.read` does not automatically authorize reading every tenant's reports. If reports carry a tenant ID, the service must check the trusted tenant claim/client identity, policy, and repository query. Never trust a client-supplied `X-Tenant-ID` header as authorization proof.

### 7.5. Header-Only: Which Token Sources Are Accepted?

By default, Servlet Resource Server's `BearerTokenResolver` reads `Authorization: Bearer ...`. Avoid enabling token extraction from query parameters, form fields, or cookies without a formal threat model; URLs leak into logs, referrers, and browser history. If customizing `BearerTokenResolver`, explicitly test that it introduces no cookie fallback.

### 7.6. 401 and 403 Behavior

- Missing/invalid Bearer → **401 Unauthorized**, typically with `WWW-Authenticate: Bearer`.
- Valid Bearer lacking scope → **403 Forbidden**, potentially carrying `insufficient_scope` details per error-handling implementation.
- Never redirect to `/login` and never issue session cookies from the machine chain.
- Never convert auth errors into HTTP 200 JSON `{"success":false}`, which misleads clients, proxies, and monitoring.

**Do not hardcode exact `WWW-Authenticate` header strings across Spring Security versions**; verify status codes, challenge compliance per contract, and ensure no sensitive token internals leak.

## 8. Servlet: SecurityFilterChain #2 — Cookie + CSRF

A second chain covers browser routes and serves as the fallback:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(2)
SecurityFilterChain browserZone(HttpSecurity http)
        throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET,
                "/", "/login", "/csrf", "/assets/**", "/error")
                .permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/web/**", "/account/**")
                .authenticated()
            .anyRequest().denyAll())
        .formLogin(login -> login
            .loginPage("/login")
            .loginProcessingUrl("/login")
            .defaultSuccessUrl("/account", false)
            .permitAll())
        .logout(logout -> logout
            .logoutUrl("/logout")
            .logoutSuccessUrl("/login?logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true))
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()))
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; " +
                "script-src 'self'; " +
                "style-src 'self'; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "frame-ancestors 'none'")))
        .build();
}
```

### 8.1. Why Does the Browser Chain Omit `securityMatcher`?

Chain #2 acts as the **fallback** for all requests not matched by Chain #1. Inside it, `anyRequest().denyAll()` ensures unclassified routes never become public.

**Note:** If Chain #1 fails to match `/api/m2m` due to a path alias or encoding, the request drops into the browser chain. Fallback `denyAll` blocks access if the route is unlisted, yet it may still produce a login redirect or a non-401 response. Therefore regression tests must verify aliases and path variants instead of treating the fallback as a substitute for accurate matchers.

### 8.2. Browser Chain Retains CSRF

`csrf(Customizer.withDefaults())` requires tokens for unsafe methods per Servlet defaults. This covers:

- `POST /login`, even when authorization is `permitAll`.
- `POST /logout`.
- `PATCH /api/web/profile`.
- `POST /api/web/orders`.
- Any unsafe browser routes added in the future.

If a form missing a token gets 403, fix the form, session repository, or forwarding. **Never disable CSRF on the browser chain just to "keep APIs consistent."**

### 8.3. If the Browser API Wants 401 Instead of a Login Redirect

HTML pages may want a 302 to `/login`, while AJAX `/api/web/**` calls expect 401 JSON with no redirect. That is an **entry-point policy inside the browser chain**, not a reason to move the web API into the machine chain.

Configure `exceptionHandling` with `HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)` for a `/api/web/**` matcher while keeping the form-login entry point for HTML pages. Test 401 on unauthenticated API calls and 302 on anonymous HTML pages.

### 8.4. Route Security Is Distinct from Business Authorization

`/api/web/**.authenticated()` only guarantees a valid browser session. When modifying an order, the service must verify the owner or role; a valid CSRF token never grants access to another user's order.

### 8.5. A Security Chain Does Not Cover Every HTTP Policy

Session cookie `Secure`/`HttpOnly`/`SameSite`, HSTS, and proxy forwarded metadata depend on runtime/edge settings; CSP must fit frontend assets. The app must also emit `no-store` on private responses and the CDN must bypass them.

## 9. Relationship Between @Order, securityMatcher, and Authorization Matchers

There are three steps:

1. Servlet `FilterChainProxy` tries `SecurityFilterChain` beans in `@Order` sequence.
2. The **first** chain matching the request handles it; later chains add no filters.
3. Within that chain, `authorizeHttpRequests` evaluates authorization rules/matchers.

### 9.1. Anti-Pattern: Browser Chain Captures Everything First

```java
// ANTI-PATTERN: browser chain at @Order(1) without
// securityMatcher (match-all).
@Bean
@Order(1)
SecurityFilterChain browserFirst(HttpSecurity http) throws Exception {
    // formLogin + session + CSRF...
    return http.build();
}

// @Order(2) bearer chain is never selected
// for requests already matched by browserFirst.
```

Result: machine APIs unexpectedly redirect to login, read sessions, or fail with CSRF 403.

### 9.2. Anti-Pattern: Broad CSRF Exclusion Matcher

```java
// ANTI-PATTERN if /api/web/** still uses cookie sessions.
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/**"));
```

Here every browser JSON POST under `/api/web/**` skips CSRF. Use a narrowly matched **machine chain** instead of broad ignore rules.

### 9.3. Anti-Pattern: Mixing Both Auth Mechanisms in One Chain

```java
// REQUIRES SEPARATE THREAT MODEL; this is not a bearer-only model.
http.formLogin(Customizer.withDefaults())
    .oauth2ResourceServer(oauth ->
        oauth.jwt(Customizer.withDefaults()));
```

If one chain supports both sessions and bearer tokens, you must explicitly specify credential precedence, auth storage, CSRF when cookies are present, and failure modes. If the requirement is **bearer-only**, enabling both in one chain does not create the clean isolation of two separate chains.

### 9.4. Verify URIs Behind Reverse Proxies

Public `/platform/api/m2m/reports` may have `/platform` stripped by the ingress before reaching Spring. Depending on Servlet context path and `X-Forwarded-Prefix` handling per version, matchers may see a different path than expected.

**Test the effective path** against a real web server and public URLs. Do not add `/platform` to the security matcher merely because the public URL has a prefix unless the runtime contract actually passes it through.

## 10. Validating JWTs: A Valid Signature Does Not Mean the Right API

A machine token must be verified for:

| Check | Purpose |
|---|---|
| Signature and allowed algorithms | Prevents forged or tampered tokens |
| Issuer (`iss`) | Confirms token came from a trusted authority |
| Audience (`aud`) | Confirms token was minted for this API, not another service |
| Expiry (`exp`), not-before (`nbf`) | Rejects expired or not-yet-valid tokens |
| Clock skew | Allows small drift without loosening indefinitely |
| Scope/authorities | Authorizes the requested operation |
| Client identity/subject | Auditing and domain authorization |
| Tenant/organization | Prevents cross-tenant privilege escalation |
| Key rotation/JWKS retrieval | Keeps working when the IdP rotates signing keys |
| Token revocation | Consider short JWT TTLs, introspection, or revocation events |

**Never validate access tokens by simply Base64-decoding claims.** The decoder must enforce signature verification and validators.

### 10.1. Audience Validation Must Be Explicitly Designed

Combine Spring Security's `JwtValidators.createDefaultWithIssuer` with a dedicated audience validator. Pseudocode:

```text
JwtDecoder:
    decode + verify signature/JWK
    validate issuer + exp/nbf
    validate expected aud contains api://orders
    map scope -> SCOPE_reports.read / SCOPE_jobs.write
```

Do not treat a token intended for another frontend/client as valid merely because `iss` and the signature pass. Read `expected-audience` from server-managed config, never from a client-supplied request header.

### 10.2. JWT vs. Opaque Access Tokens

- **JWT:** Verified locally via JWKs; watch revocation and expiry windows.
- **Opaque token:** Introspected against the authorization server under a reviewed caching and availability policy.
- Both use `Authorization: Bearer ...`.
- Pick one scheme and configure it cleanly in the machine chain; never route browser session cookies through introspection just to "unify."
- Never rewrite a cookie-stored JWT into a Bearer header at the edge without a reviewed threat model, as it can break the CSRF boundary.

### 10.3. Token Format Is Not Proof in Logs

Never log raw tokens in reverse proxies, app access logs, APM traces, browser HARs, or CI artifacts. For debugging, record redacted request IDs, verified client IDs, issuer, audience, scopes, status, and error category.

## 11. Sessions and Cookies in the Browser Chain

Spring Boot Servlet example for public HTTPS:

```yaml
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

Example cookie header:

```http
Set-Cookie: JSESSIONID=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Cookie auth differs from bearer tokens**:

- `Secure` prevents sending session cookies over plain HTTP; public TLS must be verified.
- `HttpOnly` stops JS from reading the session ID, though the browser still auto-sends it.
- `SameSite` provides CSRF defense-in-depth, not a replacement for tokens.
- `Path`/`Domain` control browser transmission scope, not authorization boundaries.
- Session fixation protection rotates the session ID on login; logout invalidates the server session.
- With Spring Session or custom cookie serializers, inspect actual `Set-Cookie` headers.

Never set `Domain=.example.test` just because multiple company apps share a root domain, and never drop `HttpOnly` so an SPA can read CSRF tokens—CSRF has its own repository/cookie if needed.

### 11.1. Cookie-Only to Machine API

A logged-in browser holds a valid `JSESSIONID`. Sending:

```http
GET /api/m2m/reports HTTP/1.1
Cookie: JSESSIONID=<valid-browser-session>
```

**Expected: 401.** The machine chain does not authenticate via cookies, even though the browser chain recognizes that session. If you get 200, inspect chain selection, session repositories, global filters, and custom authentication.

### 11.2. Invalid Bearer + Valid Cookie

```http
GET /api/m2m/reports HTTP/1.1
Authorization: Bearer <invalid-token>
Cookie: JSESSIONID=<valid-browser-session>
```

**Expected: 401**, with no fallback to the session. Sending two credentials does not let the client "fall back to the easier one" when the token fails.

### 11.3. Valid Bearer + Extra Cookie

Per contract, the machine chain authenticates via **Bearer token**. If an unrelated cookie rides along, it **must never alter the user/role/tenant** or initialize a session. You can optionally reject requests carrying cookies for a stricter client contract, though that requires an explicit policy and is not mandatory for resource server safety.

## 12. CSRF: Browser Zone Needs Positive and Negative Tests

Example browser POST:

```http
POST /api/web/orders HTTP/1.1
Cookie: JSESSIONID=<valid-session>
Content-Type: application/json
X-CSRF-TOKEN: <session-csrf-token>

{"productId":42,"quantity":1}
```

Verify:

1. Valid session, **no** CSRF token → 403, no order created.
2. Valid session, **invalid** CSRF token → 403, no order created.
3. Valid session, valid CSRF token, sufficient permissions → action executes.
4. Valid session, valid token, but user lacks permission on the order → 403/404 per domain authorization.
5. Anonymous request without token → order must not be created, though 401/302 alone does not prove CSRF enforcement.
6. POST login/logout also pass through CSRF when using browser cookies; verify the full session lifecycle.

### 12.1. Obtaining Tokens via MVC Forms or Endpoint

For server-rendered Thymeleaf, `th:action` injects the hidden CSRF field via Spring MVC's `RequestDataValueProcessor`. For SPAs, `GET /csrf` JSON fetches the pre-login token and refreshes after login/logout transitions.

**Never shared-cache** HTML pages containing tokens or `GET /csrf`. Emit `Cache-Control: no-store` and bypass the CDN.

### 12.2. Token Cookies Are Not Session Cookies

If an SPA uses `CookieCsrfTokenRepository`, `XSRF-TOKEN` is JS-readable to send `X-XSRF-TOKEN`, while `JSESSIONID` stays `HttpOnly=true`. Spring Security 6 uses deferred/XOR request handlers; configure a plain-header-compatible handler and refresh tokens across auth/logout. Never disable CSRF to "fix" stale-token 403s.

### 12.3. Bearer-Only Machines Do Not Need CSRF Tokens

Machine clients send `Authorization: Bearer` without session cookies. Requiring CSRF tokens on bearer-only calls burdens clients without mitigating an auto-sent browser credential risk. Still, **scope/authorization, rate limits, and replay/mTLS defenses where needed** remain essential.

## 13. Browser vs. Machine Error Contracts

HTML clients and service clients expect different error handling.

| Scenario | Browser Zone | Machine Zone |
|---|---|---|
| Anonymous GET protected | Typically redirects to `/login` | **401 + Bearer challenge** |
| Unauthenticated AJAX API | May return 401 per config | 401 |
| Missing CSRF on unsafe request | **403**, no side effects | No CSRF in bearer-only contract |
| Invalid CSRF | 403 | Not applicable |
| Wrong password | Form login failure redirect/status per config | No password login |
| Missing bearer | Bearer not expected by default | 401 |
| Invalid bearer | Bearer ignored (if unsupported) | 401, no cookie fallback |
| Valid bearer, missing scope | Token never treated as browser session | 403 |
| Valid credential, wrong tenant | 403/404 domain policy | 403/404 domain policy |
| Unknown route | 404/403 per routing/security | Deny by default |
| Errors cached at CDN | Never share auth-sensitive responses | Never share auth-sensitive responses |

### 13.1. Why Do 401 and 403 Matter?

- 401 tells machine clients the token is missing, expired, or invalid.
- 403 tells them the credential may be valid, but permissions are insufficient.
- A 302 to a login form tricks machine clients into following redirects and trying to parse HTML as JSON.
- A 200 "error object" can be cached by CDNs or misread as success by monitoring.

Also test `WWW-Authenticate` per RFC 6750 when required, without treating exact header formatting across versions as the sole check.

## 14. CORS: Browser and Machine Paths Differ

An SPA at `https://app.example.test` calling `https://api.example.test` is **cross-origin**, even if same-site. Browser cookies are sent only when:

1. Frontend `fetch` sets `credentials: "include"`.
2. The API returns an exact allowed origin and `Access-Control-Allow-Credentials`.
3. Cookie host/path/SameSite/Secure and browser policies permit.
4. `OPTIONS` preflight runs before auth rejections would block it.

### 14.1. Browser CORS Policy

Example Servlet `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cfg = new CorsConfiguration();
    cfg.setAllowedOrigins(List.of("https://app.example.test"));
    cfg.setAllowedMethods(List.of("GET", "POST", "PATCH", "OPTIONS"));
    cfg.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    cfg.setAllowCredentials(true);
    cfg.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/web/**", cfg);
    // If login/logout/CSRF are called cross-origin, exact CORS route contracts
    // must be added for those endpoints as well.
    return source;
}
```

Enable in the browser chain:

```java
// Inside the browser SecurityFilterChain:
http.cors(Customizer.withDefaults());
```

**Do not allowlist only `/api/web/**` if a cross-origin SPA also calls `/login`, `/logout`, or `/csrf`.** Those endpoints need matching CORS rules too, or else serve everything through a same-origin BFF. Match the real URLs.

### 14.2. Does the Machine API Need CORS?

CORS is a **browser-side access control**; service-to-service HTTP clients are not subject to browser CORS. By default, **do not enable CORS on `/api/m2m/**` just because a batch client comes from another domain**. If a browser client truly must call a bearer machine API, that is a distinct use case requiring token-handling, XSS, and origin reviews—never add wildcards blindly.

### 14.3. OPTIONS Preflight and Chains

When a cross-origin SPA sends JSON or CSRF headers, the preflight looks like:

```http
OPTIONS /api/web/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Browser preflights generally omit auth cookies, so CORS must execute **before** auth-dependent rejections. In Servlet, `http.cors(...)` paired with `CorsConfigurationSource` is standard; WebFlux has its own integration. Test preflight through the real proxy/CDN across Origin, method, and header variants.

### 14.4. Never Use CORS to Replace CSRF

Even when cross-origin scripts cannot read API responses, browsers can still dispatch requests via forms or navigations. CSRF tokens remain mandatory on cookie-authenticated `/api/web/**`. `SameSite` adds defense-in-depth, not a token replacement.

### 14.5. `Vary: Origin` and CDNs

When CORS headers vary by `Origin`, emit proper `Vary` headers and verify **actual CDN cache keys** (or bypass cache) so origin A's `Access-Control-Allow-Origin` is never served to origin B. Never enable shared caching on private web APIs merely because CORS headers look "right."

## 15. WebFlux: Two Separate SecurityWebFilterChains

When using **Reactive WebFlux**, replace `HttpSecurity`/`SecurityFilterChain` with `ServerHttpSecurity`/`SecurityWebFilterChain`; sessions use `WebSession` and CSRF uses `CsrfWebFilter`.

### 15.1. Reactive Machine Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain reactiveMachineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET,
                "/api/m2m/reports")
                .hasAuthority("SCOPE_reports.read")
            .pathMatchers(HttpMethod.POST,
                "/api/m2m/jobs")
                .hasAuthority("SCOPE_jobs.write")
            .anyExchange().denyAll())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
        .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .build();
}
```

### 15.2. Reactive Browser Chain

```java
@Bean
@Order(2)
SecurityWebFilterChain reactiveBrowser(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET,
                "/", "/login", "/csrf", "/assets/**")
                .permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .pathMatchers("/api/web/**", "/account/**")
                .authenticated()
            .anyExchange().denyAll())
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
```

**Reactive caveats:**

- WebFlux `securityMatcher` takes a `ServerWebExchangeMatcher`, not a Servlet matcher.
- `NoOpServerSecurityContextRepository` prevents storing/reading `SecurityContext` in `WebSession` on the machine chain; it does not by itself prove custom `WebFilter`s ignore cookies.
- `oauth2ResourceServer.jwt` requires matching decoders/issuers/validators.
- Default browser `formLogin`/`logout` have their own redirect flows; an SPA needing 204/401 JSON must configure reactive authentication success/failure and logout handlers.
- `CsrfWebFilter` maintains protection for unsafe browser methods. Never copy Servlet `CsrfTokenRepository` into a reactive cookie repository.
- Test chain selection with real requests and real `WebSession`s, not only `mockUser()`.
- Reactive CORS uses stack-appropriate APIs/filters; never register a Servlet `CorsFilter` in a WebFlux app.

### 15.3. Reactive Session Cookie

Boot Reactive example (when using the default `WebSession` cookie):

```yaml
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

If using Spring Session or a custom `WebSessionIdResolver`, verify real `Set-Cookie` responses. Do not assume Servlet properties apply to Reactive.

## 16. HTTP Security Headers for Both Chains

Separating chains does not mean turning off security header defaults in the machine zone. Targets vary by content type:

| Header | Browser HTML/API | Machine JSON |
|---|---|---|
| `Cache-Control` | `no-store` on private HTML/API | `no-store` on private machine responses |
| `Strict-Transport-Security` | Public HTTPS, clear owner | HTTPS hosts can also benefit from HSTS |
| `X-Content-Type-Options` | `nosniff` | `nosniff` |
| `Content-Security-Policy` | Critical for HTML/SPA scripts | Minimal effect on JSON bodies, harmless if well-scoped |
| `X-Frame-Options`/`frame-ancestors` | Prevents clickjacking | Rarely relevant to JSON |
| `Referrer-Policy` | Reduces sensitive URL leaks | Per public response policy |
| `WWW-Authenticate` | Not normally used for HTML Bearer challenges | Critical on 401 |
| `Set-Cookie` | Session and optional CSRF cookies | **Never** emit session cookies from resource server |

### 16.1. CSP Does Not Replace XSS Protection

Browser SPAs are still susceptible to XSS, and same-origin XSS can read page data or CSRF tokens and act as the user. Enforce output encoding, strict CSP tailored to assets, and minimize inline scripts; do not assume `HttpOnly` session cookies prevent abuse once XSS exists.

### 16.2. HSTS Owner

If Spring Security emits HSTS when detecting HTTPS requests, the TLS-terminating reverse proxy must supply trusted external HTTPS metadata. Alternatively, the edge/TLS terminator owns HSTS for the entire public host. Avoid conflicting Spring and CDN policies. HSTS does not replace CSRF and does not encrypt internal hops.

### 16.3. Do Not Miscache API Error Bodies

Never cache user- or token-related 401/403/404 responses under a shared CDN key. Apply `Cache-Control: no-store` and CDN bypass for private responses; a CDN HIT bypasses Spring Security completely.

## 17. Cache and Proxy: Separate Routes Without Ignoring the Edge

### 17.1. CDN Configuration by Route

| URL Family | Cache Behavior |
|---|---|
| Hashed `/assets/**` | Public cache per version/TTL |
| `/api/m2m/**` | **Bypass shared cache** by default |
| `/api/web/**` | **Bypass shared cache** for private/session data |
| `/csrf`, `/login`, `/logout` | Bypass |
| `/account/**`, `/admin/**` | Bypass |
| OAuth2 login/callback if any | Bypass |
| Public read-only catalogs | Cache only if truly public with accurate cache keys |

**Never add `Authorization` or `Cookie` to a cache key assuming it enforces authorization on HIT.** Bypassing shared caches for private responses avoids entire classes of cross-user leaks.

### 17.2. Forwarded Trust Boundary

```text
Browser / machine client (untrusted)
    -> CDN / TLS edge (validate hostname, strip spoofed metadata)
    -> LB / ingress (trusted hop normalization)
    -> Spring (selects chain on effective path)
```

CDNs and ingresses may add `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, `X-Forwarded-For`, and `X-Forwarded-Prefix`; Spring must trust these only from trusted hops. Clients can forge them if the edge fails to sanitize.

Never trust client-supplied `X-Forwarded-For` to make user/admin or token-scope decisions. Block direct-origin backend access so clients cannot bypass the edge.

### 17.3. Spring Boot Forwarded Headers by Version

Spring Boot 2.2–4.1 commonly uses:

```yaml
server:
  forward-headers-strategy: framework
```

Spring Boot 4.2 introduces the `server.request.header.forwarded.strategy` namespace with opt-in forwarded-prefix handling. Configure only the property matching your version, and never register two forwarded-header mechanisms that double-interpret metadata. Servlet uses `ForwardedHeaderFilter` under `framework`; WebFlux uses `ForwardedHeaderTransformer`.

### 17.4. Public Prefixes and Machine Paths

If clients call `https://portal.example.test/platform/api/m2m/reports` and the ingress strips `/platform` so the origin sees `/api/m2m/reports`, test chain selection against the **backend effective path**. Do not test only direct `/api/m2m/reports` on localhost and assume the public route is safe.

### 17.5. Negative Proxy-Header Test

Run only on authorized staging environments:

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example;for=127.0.0.1' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test/platform/login'
```

The edge must reject or overwrite spoofed headers; generated `Location`, cookie `Path`, and HSTS must never be controlled by forged headers. Never run this against unauthorized systems.

## 18. HTTP Firewall and Path Normalization

Servlet Spring Security uses `StrictHttpFirewall` in `FilterChainProxy`; WebFlux performs its own routing and validation with different APIs. Reverse proxies may decode, normalize, or rewrite paths differently from the server.

Test on staging:

```text
/api/m2m/reports
/api/m2m/
/api/m2m
/api/m2m//reports
/api/m2m/%2e%2e/web/orders
/api/m2m%2freports
/api/m2m/reports;role=ADMIN
/api/web/../m2m/reports
```

**Criterion:** Requests must be consistently rejected/canonicalized or routed to the right chain—never reaching a protected machine handler via the browser chain (or vice versa). Rejecting ambiguous variants with 400 at the edge or container is valid.

### 18.1. Do Not Relax the Firewall to Fix Broken Paths

If a legitimate route hits 400 due to unexpected proxy encoding or rewrites, fix the normalization contract or route config; never globally allow encoded slashes or semicolons without threat modeling.

### 18.2. Method Overrides and Matching

If using `HiddenHttpMethodFilter` or `X-HTTP-Method-Override`, understand filter ordering, which chain evaluates CSRF/method authorization, and the effective URL and method. On machine APIs, prevent clients from using override headers to turn a GET into a POST that slips past rules. Disable method overrides if unused.

## 19. MockMvc: Testing Chain Selection and Bearer Resource Server

Two test categories are required:

1. **Filter/authorization tests** using `spring-security-test`, mocking tokens with `jwt()` to verify scopes.
2. **Header extraction/decoder/session fallback tests** sending real requests (with `Authorization` and sessions) against a stubbed decoder or staging IdP. `with(jwt())` alone **does not prove** Bearer headers are parsed, signatures/issuers are verified, or cookies are ignored.

### 19.1. JWT Test Helper for Scopes — Necessary but Insufficient

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class MachineAuthorityIT {

    @Autowired MockMvc mvc;

    @Test
    void matchingScopeCanReadReports() throws Exception {
        mvc.perform(get("/api/m2m/reports")
                .with(jwt().authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void wrongScopeCannotReadReports() throws Exception {
        mvc.perform(get("/api/m2m/reports")
                .with(jwt().authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("SCOPE_jobs.write"))))
            .andExpect(status().isForbidden());
    }
}
```

**Fixture:** A `GET /api/m2m/reports` controller must exist and return 200 for authorized requests. `jwt()` bypasses actual JWT decoding; it verifies authority rules but does not test `Authorization` header parsing.

### 19.2. Cookie-Only Test with a Real Login Session

This is the **most important test in this lesson**. Establish a session via real login inside the same test context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void authenticatedBrowserSessionDoesNotAuthenticateMachineApi()
        throws Exception {

    // Test UserDetailsService must provide alice + a proper password hash.
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "fixture-password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);
    assertNotNull(session);

    // Request carrying a valid session but NO Bearer token.
    mvc.perform(get("/api/m2m/reports").session(session))
        .andExpect(status().isUnauthorized());

    // Browser session must also not be allowed to create machine jobs.
    mvc.perform(post("/api/m2m/jobs").session(session))
        .andExpect(status().isUnauthorized());
}
```

**Note:** This fixture uses `with(csrf())` for the positive login step; it is not testing the UI CSRF token. `MockMvc` passes a mock session object rather than a raw `Cookie: JSESSIONID=...` over the wire. This suite proves the selected chain does not read `HttpSession` via Spring Security; add public staging E2E tests to verify real cookies across ingress and custom filters.

### 19.3. Do Not Use `with(user())` to Prove Cookie-Only Denial

This is a subtle testing mistake:

```java
// DOES NOT prove the machine API rejects browser cookies:
mvc.perform(get("/api/m2m/reports")
    .with(user("alice").roles("USER")));
```

`with(user())` injects a principal directly into the **test security context**, bypassing browser cookie resolution via `SecurityContextRepository`. It can push tests through authentication branches that do not represent production. Always use a **real login session** without a Bearer header as shown above.

### 19.4. Testing Bearer Headers with a Decoder Stub

To verify HTTP header extraction in an integration test, mock `JwtDecoder` with `@MockitoBean` (Spring Framework 6.2+) to return a deterministic `Jwt`:

```java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.http.HttpHeaders;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@MockitoBean JwtDecoder jwtDecoder;

@Test
void bearerHeaderValidatesAndNoCookieIsRequired() throws Exception {
    Instant now = Instant.now();
    Jwt token = Jwt.withTokenValue("fixture-valid")
        .header("alg", "RS256")
        .subject("service-client")
        .claim("scope", "reports.read")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .build();

    when(jwtDecoder.decode("fixture-valid")).thenReturn(token);

    mvc.perform(get("/api/m2m/reports")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer fixture-valid"))
        .andExpect(status().isOk());
}

@Test
void invalidBearerIsNotAccepted() throws Exception {
    when(jwtDecoder.decode("fixture-bad"))
        .thenThrow(new BadJwtException("Invalid token"));

    mvc.perform(get("/api/m2m/reports")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer fixture-bad"))
        .andExpect(status().isUnauthorized());
}
```

**This tests header parsing and auth chain behavior with a stubbed decoder.** It does not verify signatures, issuers, or audiences; supplement with real decoder/staging IdP tests. `@MockitoBean` depends on Spring version; older versions use `@MockBean` or equivalent test configs.

### 19.5. Invalid Bearer + Valid Cookie

Combine both fixtures:

```java
mvc.perform(get("/api/m2m/reports")
        .session(authenticatedBrowserSession)
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer fixture-bad"))
    .andExpect(status().isUnauthorized());
```

`authenticatedBrowserSession` comes from the real login in Section 19.2, and the `JwtDecoder` stub must throw for `fixture-bad`. This catches dangerous authentication fallbacks where an invalid Bearer falls back to a valid browser cookie.

### 19.6. Testing Chain Path Normalization

Requests to `/api/m2m/reports` must hit the resource server chain; `/api/web/orders` must hit the browser chain. Add tests for `/api/m2m` (no trailing slash), encoded variants, and reverse proxy prefixes. Framework 400/404 rejections may be valid; the invariant is **no authentication bypass**.

## 20. Browser Web-Zone Tests with MockMvc

### 20.1. POST Missing CSRF

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;

@Test
void browserPostMissingCsrfIsRejected() throws Exception {
    mvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"sku\":\"ABC\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

With a mocked controller/service, verify no order is created. Confirm the 403 came from `CsrfFilter`, not a WAF or authorization rule.

### 20.2. POST with Invalid/Valid Token

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

@Test
void browserPostInvalidCsrfIsRejected() throws Exception {
    mvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"sku\":\"ABC\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostValidCsrfCanReachHandler() throws Exception {
    mvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"sku\":\"ABC\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`201 Created` is an **assumed business contract** for order creation; test fixtures must provide matching handlers, validation, and authorization. `with(user())` tests filter logic rather than real cookies/CSRF passing through a proxy. Add separate session/browser E2E tests.

### 20.3. Login and Logout

- `POST /login` missing CSRF → 403.
- `POST /login` with valid token + credentials → authenticated session; session fixation protection runs.
- `POST /logout` missing CSRF → 403, session stays valid.
- `POST /logout` with valid token → invalidates session; subsequent private requests lose auth.
- Browser API `/api/web/**` must not accept machine Bearer tokens as a "session" unless explicitly designed for it.

## 21. WebFlux WebTestClient: Testing Both Chains

Test reactive `SecurityWebFilterChain`s through an application context containing the security web filters:

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

// The snippets below illustrate inside a test class with webTestClient.
@Test
void reactiveMachineWrongScopeIsForbidden() {
    webTestClient.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_jobs.write")))
        .get().uri("/api/m2m/reports")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBrowserPostWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"ABC\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBrowserPostWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"ABC\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

**Limitation:** `mockJwt()`/`mockUser()` inject test authentication and do not prove HTTP header parsing or `WebSession` isolation. **You must add** a request sending a real `WebSession` cookie with no Bearer token to the machine route and verify 401. Reactive tests do not use Servlet `MockHttpSession` or `MockMvc`.

### 21.1. If WebTestClient Binds Only a Controller

`WebTestClient.bindToController(...)` does not run the full `SecurityWebFilterChain`. To test security chains, bind to the full application context or apply Spring Security test configurers, and test over a random port for runtime pipeline verification when needed.

### 21.2. Missing/Invalid Machine Bearer + WebSession

- Establish an authenticated `WebSession` via real login.
- Call `GET /api/m2m/reports` with only the session cookie → 401.
- Call the same URL with an invalid Bearer + cookie → 401.
- Call with a valid Bearer having sufficient scope → 200 regardless of whether a browser session exists, per contract.
- Verify machine handlers never fall back to `WebSession` for identity.

## 22. End-to-End Across Browser, Proxy, and CDN

### 22.1. Two User Sessions and One Machine Token

Create synthetic test actors:

- Alice: valid browser login; session cookie A.
- Bob: valid browser login; session cookie B.
- Machine client: JWT/opaque token with `reports.read`.
- Second machine client: token with only `jobs.write`.
- Invalid/expired token.
- Service credential lacking the expected audience.

Verify:

```text
Alice -> GET /api/web/profile + cookie A       => Alice data
Bob   -> GET /api/web/profile + cookie B       => Bob data
Alice -> GET /api/m2m/reports + cookie A        => 401
Bob   -> GET /api/m2m/reports + cookie B        => 401
Machine valid reports.read -> GET /api/m2m/reports => 200
Machine jobs.write only -> GET /api/m2m/reports => 403
Machine invalid bearer + Cookie A              => 401
Browser POST /api/web/orders missing CSRF       => 403, no effect
Browser POST /api/web/orders valid CSRF         => business result
```

**Never print raw session cookies or JWTs** into CI logs as test evidence. Use secret stores, redacted traces, and opaque fixture IDs.

### 22.2. Cross-Origin Browser Verification

With SPA `https://app.example.test`:

- CORS preflight on `/api/web/**` enforces the exact allowlist.
- `credentials: include` and `SameSite` policy work together properly.
- CSRF headers are allowed through preflight.
- Unknown origins cannot read credentialed responses or tokens.
- Machine `/api/m2m/**` does not open wildcard credentialed CORS.
- If same-origin, avoid unnecessary CORS configuration.

### 22.3. TLS/HSTS/Cookie Verification

- Public HTTPS certificate is valid (never use `curl -k` as a pass test).
- Session cookie `Secure`/`HttpOnly`/`SameSite` flags match policy.
- Spring or edge emits HSTS per ownership and HTTPS state.
- Redirects never leak `http://internal:8080`.
- External prefix/port are preserved in login/logout/CSRF URLs.

### 22.4. CDN Caching

Test `/api/web/profile` and `/api/m2m/reports` through the CDN to prove **BYPASS**, rather than just checking `Cache-Control: no-store` in the browser. Test HIT/MISS for public assets separately; never cache tokens, sessions, or private 401/403 responses.

### 22.5. Browser Session After Logout

- POST logout with valid CSRF succeeds.
- Session A is invalidated.
- Machine tokens follow their own expiry/revocation policy; **browser logout does not revoke a service account's token**.
- No machine endpoint accepts session A before or after logout.

## 23. Controlled Testing with curl

The examples below apply only to **authorized staging environments**, using placeholders. Never paste real bearer tokens or cookies into shell history or CI logs.

### 23.1. Missing Bearer

```bash
curl -i --max-time 15 \
  'https://api.example.test/api/m2m/reports'
```

Expect 401 and a Bearer challenge; **never** a 302 to a login page.

### 23.2. Bearer Header

```bash
# TOKEN is read by the test harness from a secret store.
# Avoid -v and avoid logging commands containing credentials.
curl -i \
  -H "Authorization: Bearer <access-token>" \
  'https://api.example.test/api/m2m/reports'
```

Illustrative request structure only; never use a literal `<access-token>` in real systems. Sufficient scope yields 200; insufficient scope yields 403; invalid/expired token yields 401.

### 23.3. Cookie-Only

```text
GET /api/m2m/reports
Cookie: JSESSIONID=<valid-session-from-real-login>
(no Authorization header)
Expected: 401, Bearer challenge, no login redirect
```

Use a protected browser/test client cookie jar without printing cookies to chat or logs. This test requires real evidence and cannot be faked with a dummy `JSESSIONID=alice`.

### 23.4. Form POST Missing CSRF

```text
POST /api/web/orders
Cookie: JSESSIONID=<valid-browser-session>
Content-Type: application/json
(no CSRF header/body)
Expected: 403 and no order created
```

A request **missing a cookie** returning 401/redirect does not prove CSRF enforcement. The test must carry a real valid browser session.

## 24. Observability Without Leaking Secrets

| Layer | What to Observe | Strictly Avoid |
|---|---|---|
| Browser | Cookie attributes, status, Origin/CSRF headers present | Raw session IDs or CSRF tokens in screenshots |
| CDN/WAF | Route/cache status, request ID, edge rule | Logging full `Authorization` or `Cookie` headers |
| Ingress | Sanitized host/proto/path, upstream status | JWTs or credentials in access logs |
| Spring Security | Selected chain, auth mechanism, 401/403 reason category | Token strings, user passwords |
| JWT Decoder | Issuer/audience validation failure category | Full token payloads or sensitive claims |
| Service | Owner/tenant authorization outcome | Unnecessary PII |
| CI | Test outcomes and fixture identifiers | Secret store values or HARs containing tokens |

When a request gets 403, distinguish whether it came from WAF, CSRF filter, authorization, or business logic. Never claim "Spring Security blocked it" if the request never reached the backend.

### 24.1. Measuring Chain Selection

In staging/test, add controlled logging or test-only instrumentation for the selected chain alongside a request ID. Avoid enabling production DEBUG/TRACE dumps of credential headers. Behavioral checks by route/method/credential also help verify boundaries when instrumentation is limited.

### 24.2. Token Expiry & Clock Skew

An expired JWT (`exp`) may surface externally as a generic 401. For diagnostics, log an "expired" or "invalid audience" category per observability policy without leaking detailed claims to untrusted clients.

## 25. Mandatory Regression Matrix

| Test Group | Request | Expected Result |
|---|---|---|
| Chain | `GET /api/m2m/reports` no auth | 401 Bearer, no 302 |
| Chain | `GET /api/m2m/reports` + real session cookie | 401 |
| Chain | `GET /api/m2m/reports` + invalid Bearer + cookie | 401 |
| Chain | `GET /api/m2m/reports` + valid Bearer | 200 if scope suffices |
| Scope | `reports.read` on reports | Allowed |
| Scope | `jobs.write` on reports | 403 |
| Scope | `reports.read` calling POST jobs | 403 |
| Scope | `jobs.write` calling POST jobs | Business success if valid |
| JWT | Wrong issuer | 401 |
| JWT | Wrong audience | 401 |
| JWT | Expired / not-yet-valid | 401 |
| JWT | Invalid signature / `alg` | 401 |
| Browser | Anonymous HTML account | Login redirect or 401 per contract |
| Browser | Login POST missing CSRF | 403 |
| Browser | Login POST valid token | Authenticated session |
| Browser | Session fixation | ID rotates per policy |
| Browser | POST logout missing token | 403 |
| Browser | POST logout valid token | Session invalidated |
| Browser | POST web order cookie-only | 403, no side effects |
| Browser | POST web order cookie + valid token | Business result |
| Browser | Valid token but wrong owner | 403/404 per domain rule |
| Border | Cookie + valid Bearer on machine | Permissions from Bearer, not cookie |
| Border | Bearer-only on browser API | Does not create session/browser identity |
| Route | `/api/m2m`/trailing slash/encoded variants | Rejected or matched per contract, no bypass |
| CORS | Valid browser Origin | Exact ACAO, credentials, preflight |
| CORS | Unknown Origin | No credentialed read access |
| CORS | OPTIONS variants | Never cross-polluted by CDN cache |
| Proxy | Header forwarding spoof | Stripped/overwritten/rejected |
| Proxy | Direct backend | Blocked at network layer |
| Proxy | Prefix rewrite | Right chain selected |
| Cache | Private API/headers | `no-store`, CDN bypass |
| Cache | Alice/Bob sessions | No cross-user data leak |
| Cookies | Browser session | Secure/HttpOnly/SameSite valid |
| Headers | HSTS/CSP/nosniff | Per route and browser policy |
| Observability | 401/403/302 | Right layer, no secrets logged |

**Conclusion from the matrix:** Testing only "valid Bearer gets 200" and "browser can log in" is never enough. You must deliberately send **one zone's credentials into the other zone** to expose fallbacks and chain-selection bugs.

## 26. Iterative Implementation Exercises

### Round A — Security Partitioning

1. Enumerate machine, browser, public, and unknown routes.
2. Put `@Order(1)` and `securityMatcher("/api/m2m/**")` on the machine chain.
3. Put `@Order(2)` and `anyRequest().denyAll()` on the browser chain.
4. Verify chain selection across normal URLs and path variants.
5. Test without Bearer: machine returns 401, never a login redirect.

**Output:** Spring Security routing follows credential contracts, with zero machine paths falling into browser sessions.

### Round B — Tokens & Scopes

1. Configure Resource Server decoder with HTTPS issuer/JWKS.
2. Enforce expected audience, signature, expiry, and scopes.
3. Use two token fixtures: `reports.read` and `jobs.write`.
4. Test missing scope, wrong issuer/audience, expired token, and bad Bearer.
5. Test valid Bearer + wrong tenant in service authorization.

**Output:** 401 for missing/invalid tokens; 403 for valid tokens lacking scope; zero privileged reads/writes without scope.

### Round C — Browser Cookies & CSRF

1. Configure form login/logout on the browser chain.
2. Keep CSRF enabled and serve tokens in forms or `GET /csrf`.
3. Enforce session fixation protection, session timeout, and `Secure`/`HttpOnly`/`SameSite` cookies.
4. Test POSTs with a real session but missing/invalid tokens produce zero side effects.
5. Test login/logout lifecycle and object-level permissions.

**Output:** Browsers use valid sessions and cannot bypass CSRF or authorization.

### Round D — Boundary Verification

1. Use a **session from a real login** to call the machine API cookie-only.
2. Send an invalid Bearer + session cookie; expect 401.
3. Send a valid Bearer to the machine API; permissions must follow token scopes.
4. Send a Bearer header to the browser API without a cookie; must not establish a browser session.
5. Run equivalent tests on Servlet or WebFlux as applicable.
6. Verify custom filters or gateway auth do not introduce fallbacks.

**Output:** Negative tests prove **zero credential confusion**.

### Round E — Deployment

1. Run through staging TLS/CDN/LB/ingress and test public prefixes/ports.
2. Edge sanitizes forwarded headers and blocks direct-origin access.
3. CDN bypasses auth/session/private machine and browser routes.
4. Test CORS/preflight for exact origins/headers/methods.
5. Run browser E2E, webhook/m2m client integration, and observability redaction checks.

**Output:** Security invariants hold behind proxies and edges, not just on localhost.

## 27. Common Failures and Troubleshooting

### 27.1. Machine API Returns HTML Login Instead of 401

**Likely cause:** Bearer chain failed to match, browser chain captured the request first, or the authentication entry point is shared.

**Check:** `@Order`, `securityMatcher`, effective backend path after ingress rewrite, and chain-selection logs/tests. Never "fix" clients by following redirects.

### 27.2. Browser POST Gets 403 Even Though Login Succeeded

**Likely cause:** Missing/stale CSRF token, post-login session rotation, wrong cookie `Path`/`SameSite`, CDN caching the CSRF bootstrap, proxy stripping CSRF headers, or a WAF block.

**Check:** Real session cookie + CSRF repository/lifecycle, selected chain, and side effects; never disable CSRF.

### 27.3. Cookie-Only Request to Machine API Returns 200

**Likely cause:** Machine path dropped into the browser chain, a custom session auth filter runs globally, machine chain reads `SecurityContext` from session, or a gateway injects identity from cookies.

**Fix:** Tighten matcher boundaries, context repositories, and filter scopes; add a regression test with a real browser session.

### 27.4. Invalid Bearer Still Returns 200 When Sent with a Cookie

**Likely cause:** Authentication fallback, a custom filter restoring session auth, or faulty token-handling precedence.

**Fix:** The bearer-only chain must use only the resource server; invalid tokens must terminate with 401. Test cookie + invalid header explicitly.

### 27.5. Valid Bearer Receives 403

**Likely cause:** JWT holds scope `reports.read` while the app checks `ROLE_reports.read`, misconfigured `scp`/`scope` mapping, tenant policy, or mismatched expected scope.

**Check:** Verified JWT authorities (without logging raw tokens), `JwtAuthenticationConverter`/granted authorities, and business authorization.

### 27.6. Validly Signed JWT Still Receives 401

**Likely cause:** Wrong issuer, audience, expiry/not-before, JWK rotation, clock skew, IdP metadata connectivity, environment config, or algorithm restrictions.

**Never fix** by disabling issuer, audience, or signature validation.

### 27.7. Browser API Rejects Requests Carrying a Bearer Token

**This may be intended behavior:** The browser zone requires a session cookie. Never add bearer fallback to the browser zone just to simplify Postman testing; expose a dedicated m2m endpoint if business requires it.

### 27.8. OPTIONS Preflight Returns 401/302

**Likely cause:** CORS does not run before auth rejection, policy only covers web APIs while SPA calls `/login`/`/csrf`, or edge strips `Origin`.

**Fix:** Route-level CORS contracts + filter ordering, exact allowed headers/methods/origins. Never enable wildcard credentials.

### 27.9. Machine API Suddenly Emits `Set-Cookie`

**Likely cause:** A custom filter/handler creates an `HttpSession`, global session repository runs, edge injects cookies, or request hit the browser chain.

**Check:** Origin/edge traces, session creation, selected chain, and request-cache behavior. If a machine handler intentionally sets a non-auth cookie, review separately and never allow it as an identity fallback.

### 27.10. Direct Backend Access Bypasses Edge Boundaries

**Cause:** Public origin sits behind a CDN, yet the backend remains directly reachable and trusts client forwarded metadata.

**Fix:** Network controls/mTLS + trusted hop sanitization. Security chains must still hold even if metadata is wrong; never trust raw IP headers to grant admin privileges.

## 28. Capstone Scenario: One "Convenient" Chain Breaks CSRF

A startup builds an app:

```text
Browser:
  GET  /account
  POST /login
  POST /logout
  POST /api/web/orders

Partners:
  GET  /api/m2m/reports
  POST /api/m2m/jobs
```

The team currently has a single chain:

```java
// ANTI-PATTERN: mixing browser sessions and bearer-only,
// then disabling CSRF system-wide.
http
    .csrf(AbstractHttpConfigurer::disable)
    .formLogin(Customizer.withDefaults())
    .oauth2ResourceServer(oauth ->
        oauth.jwt(Customizer.withDefaults()))
    .authorizeHttpRequests(auth ->
        auth.anyRequest().authenticated());
```

After deployment:

1. Browser users can log in, and POST orders without a CSRF token still succeed.
2. Machine GETs without tokens redirect to the login page.
3. Logged-in browser cookies calling `/api/m2m/reports` may still be treated as authenticated depending on rules.
4. An access token with `reports.read` successfully calls POST jobs because only `authenticated()` is checked.
5. A faulty `/platform/api/m2m/**` proxy rewrite routes requests to an unintended chain.
6. The CDN caches GET reports by URL to boost performance.

### 28.1. Questions

- Why does a single chain violate the two credential contracts?
- How should `securityMatcher`, `@Order`, and fallbacks be structured?
- Which zone needs CSRF and why?
- How do you block cookie-only access to the machine API?
- What must a valid token lacking scope return?
- How do you verify chain selection after proxy prefix rewrites?
- Which negative tests are mandatory before production?
- How must CDN/cache rules be updated?

### 28.2. Solution Outline

1. Split out **machine `@Order(1)`** with `securityMatcher("/api/m2m/**")`, stateless mode, JWT resource server, scope checks, no form/session fallback, and narrow CSRF exemption.
2. Create **browser `@Order(2)`** with form login/logout, cookie sessions, CSRF enabled, and default deny.
3. Cookie-only to machine → 401; valid bearer → checked by scope/owner; invalid bearer + cookie → 401; valid token missing scope → 403.
4. Browser POST missing/invalid CSRF → 403 with zero side effects; valid token + permissions → business logic runs.
5. Ingress strips public prefix exactly once; test effective paths and chain selection over the public route.
6. Disable shared caching on private APIs in both zones and on login/logout/CSRF/session; origin emits `no-store` and stale cached objects are purged.
7. Enable CORS only for browser clients that need it with no wildcard credentials; service clients do not need browser CORS.
8. Verify issuer/audience/expiry/signature and scopes; enforce domain owner authorization in services.

**Lesson:** Separating `SecurityFilterChain`s is not merely for "clean code." It ensures **each HTTP zone accepts only the credentials, CSRF policy, and auth error contract belonging to that zone**.

## 29. Grading Rubric

| Category | Weight | Passing Criteria |
|---|---:|---|
| Threat model and route/credential contract | 10% | Distinguishes cookie vs. bearer-only and auto-credentials |
| Servlet/Reactive chain separation | 20% | Accurate `@Order`, `securityMatcher`, default deny |
| CSRF isolation | 15% | Browser CSRF-on; narrow machine exemption |
| JWT auth/scope/tenant | 15% | Token verification, 401/403, and domain authorization |
| No cookie fallback | 15% | Both cookie-only and invalid bearer+cookie rejected |
| CORS/cookies/headers/cache | 10% | Exact CORS, Secure cookies, no-store/bypass |
| Testing/deployment | 15% | MockMvc/WebTestClient, real sessions, proxy E2E, negative tests |
| **Total** | **100%** | Zero critical boundary bugs |

**Failing grade** if any of the following remain: browser CSRF disabled; machine accepts cookie-only; invalid bearer falls back to cookies; machine lacks scope checks; public proxy rewrites silently route machine URLs into the browser chain; private cached HITs leak across users.

## 30. Pre-Merge Checklist

- [ ] Clearly documented browser, machine, and public routes along with their credentials.
- [ ] Machine `@Order(1)` has a tightly scoped `securityMatcher`.
- [ ] Browser `@Order(2)` keeps CSRF enabled and defaults to deny.
- [ ] Browser chain cannot match machine routes first.
- [ ] Machine chain disables form login, Basic auth, and session fallback.
- [ ] Machine chain uses `STATELESS` or `NoOp` security context repository per stack.
- [ ] Does not rely on `STATELESS` alone to prove custom filters ignore cookies.
- [ ] CSRF is not disabled across `/api/**` while web APIs still use cookies.
- [ ] Browser POSTs for login/logout/profile/orders missing CSRF are rejected with zero side effects.
- [ ] Browser POSTs with valid tokens and permissions succeed.
- [ ] Session fixation, logout invalidation, and session timeout are tested with real sessions.
- [ ] Cookies have `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` aligned to browser public URLs.
- [ ] Machine chain accepts only `Authorization: Bearer`, with no out-of-contract query/cookie fallback.
- [ ] Missing Bearer returns 401, never a login redirect.
- [ ] Invalid Bearer returns 401 even when a valid session cookie is present.
- [ ] Cookie-only requests from a **real login** to machine routes return 401.
- [ ] Valid Bearer tokens lacking required scopes return 403.
- [ ] JWT verifies signature, issuer, audience, expiry, not-before, algorithms, and key rotation.
- [ ] Scope mappings (`SCOPE_*`) are not confused with `ROLE_*`.
- [ ] Services enforce tenant/owner checks beyond HTTP matchers.
- [ ] Bearer-only tokens sent to browser APIs do not establish browser sessions without an explicit contract.
- [ ] Cross-origin SPAs use exact CORS allowlists, credentials, and preflight rules.
- [ ] Machine APIs do not enable browser CORS arbitrarily for service-to-service clients.
- [ ] CORS, `SameSite`, and HSTS are not treated as CSRF replacements.
- [ ] CSP, XSS encoding, nosniff, and frame headers are enforced on HTML responses.
- [ ] Private APIs emit `no-store`; CDN bypasses auth/session/private routes in both zones.
- [ ] Proxies sanitize `Forwarded`/`X-Forwarded-*`, Host/port/prefix, and block direct-origin access.
- [ ] Effective path and chain selection verified after ingress rewrites.
- [ ] `StrictHttpFirewall`/URI normalization is not relaxed without review.
- [ ] `GET /api/m2m`, trailing slashes, encoded slashes, and method overrides are classified.
- [ ] MockMvc JWT helpers are treated strictly as authority tests, not HTTP bearer parsing proofs.
- [ ] Header-based JWT decoder integration tests and real decoder/IdP staging tests exist.
- [ ] WebFlux tests run against the full `SecurityWebFilterChain`, not controller-only bindings.
- [ ] Browser E2E tests use real sessions/cookies and real CSRF tokens.
- [ ] Two-user/tenant tests catch private cache or ownership leaks.
- [ ] Logs and telemetry contain no raw session cookies, bearer tokens, CSRF tokens, or passwords.
- [ ] CI triggers regression suites on changes to security chains, routing, Spring Boot/Security, IdP, or CDN/proxy configs.

## 31. References

Verify against your **actual running Spring Boot/Spring Security version** before applying snippets, especially package names, matchers, Resource Server, and reactive DSLs.

1. [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy` and first-match `SecurityFilterChain`.
2. [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matchers, roles/authorities, default deny.
3. [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoding, issuer/JWKS, scope authorities.
4. [Spring Security — Servlet OAuth2 Resource Server Opaque](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection.
5. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): browser cookies, form/token lifecycles.
6. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): preflight and filter ordering.
7. [Spring Security — Servlet Sessions](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, stateless, logout.
8. [Spring Security — Servlet MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `jwt()`, `csrf()`, `user()` test helpers.
9. [Spring Security — WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
10. [Spring Security — WebFlux OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): reactive JWT/authorities.
11. [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`/`WebSession`.
12. [Spring Security — WebFlux Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient`, `mockJwt()`, and `mockUser()`.
13. [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Authorization header, 401/403, and Bearer challenges.
14. [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): JWT claims.
15. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): credential models and token protection.
16. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): object authorization and least privilege.
17. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie/session boundaries.
18. [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): token validation and API authorization.
19. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): no-store/private, shared caches.
20. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) and [Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): browser-enforced behavior.

**Remember:** The **Bearer-only zone** and the **cookie-session zone** must be separated across **URL/chain, credential source, CSRF policy, session state, entry points, and authorization rules**. Use `SecurityFilterChain`/`@Order`/`securityMatcher` for Servlet, and `SecurityWebFilterChain`/`ServerWebExchangeMatcher` for WebFlux. Exempt CSRF **narrowly** on the machine chain because it accepts only Bearer headers, while keeping CSRF enabled on the browser chain. Most importantly, verify that **a real session cookie cannot authenticate a machine endpoint**, even when paired with an invalid Bearer token. Only when positive/negative tests, scope/owner checks, and public edge tests all pass can the protection boundary be considered sound.
