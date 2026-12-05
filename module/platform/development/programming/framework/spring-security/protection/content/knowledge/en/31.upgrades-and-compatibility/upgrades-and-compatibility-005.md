# Upgrading SPA Configuration to Match APIs Available in the Target Version

## 1. Problem Statement and Lesson Objectives

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply HTTP and browser defenses with Spring Security: **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**, across both **Servlet/Spring MVC** and **Reactive/WebFlux**. This lesson in the **Upgrades and Compatibility** chapter addresses an essential principle: **select Single-Page Application (SPA) configurations based on the APIs actually supported by your target Spring Security version**, without copying incompatible DSLs or disabling defenses merely to fix compile errors or HTTP 403s.

An SPA can use several authentication models:
- Backend uses session cookies; JavaScript frontend sends requests with `fetch`.
- Frontend/backend are cross-origin, still relying on session cookies and CORS.
- BFF (Backend-for-Frontend) holds OAuth tokens server-side; the browser holds only a session.
- Bearer-only API receives `Authorization: Bearer ...` explicitly attached by the client, rejecting session/Basic/ambient credentials.
- Hybrid app combining server-rendered forms, SPA views, OAuth2 Login, and public APIs.

**SPA is a UI architecture, not a guarantee of statelessness or a default excuse for `csrf.disable()`.** Specifically, whenever the browser automatically sends cookies, unsafe requests must still be protected against CSRF per threat model.

After this lesson, learners will be able to:

1. Lock exact Spring Security/Boot/Framework versions and identify available SPA/CSRF APIs.
2. Distinguish deferred CSRF loading, raw tokens, XOR masked tokens, repositories, and request handlers.
3. Configure session-based SPAs in Servlet using a mixed raw-cookie header/XOR-form handler or built-in helpers when supported by the version.
4. Design a token bootstrap flow that preserves deferred loading and stays safe across login/logout.
5. Configure WebFlux using the right Reactive SPI and lifecycle rather than porting Servlet code.
6. Integrate CORS, cookie attributes, CSP/HSTS/COOP, and the HTTP firewall without leaking data.
7. Test real SPA behavior before and after upgrading, covering both positive and negative cases.

## 2. SPA Architecture Determines CSRF Policy

CSRF occurs when an attacker causes a victim's browser to send a state-changing request carrying **credentials automatically attached by the browser**, such as a session cookie. Even if CORS/SOP prevents the attacker from reading the response, the server may still have executed the command.

| Architecture | Credentials | How is CSRF decided? |
| --- | --- | --- |
| SPA + session cookie | Session cookie sent automatically by browser | Keep CSRF on POST/PUT/PATCH/DELETE per threat model. |
| Cross-origin SPA + session cookie | Cookies governed by SameSite/Secure/credentials | CSRF + exact CORS origins + cookie policy + authorization. |
| BFF with OAuth2 Login | Server-side OAuth tokens; browser uses BFF cookie | Protect CSRF on BFF endpoints and protect OAuth state/PKCE. |
| Bearer-only resource server | JS explicitly attaches `Authorization`, no ambient credentials | May split into its own chain and evaluate omitting CSRF once verified. |
| Server-rendered forms + SPA in one app | Cookie + hidden form token + SPA header | Needs a protocol supporting both masked forms and raw headers, or one unified format. |
| Public GET catalog | No state mutation | GET must not mutate state; still needs proper CORS/headers. |

**Never skip CSRF based on the path `/api/**` or the word “REST”.** Verify whether endpoints still accept session cookies, HTTP Basic, remember-me, or fallback authentication.

Nor is a CSRF token **authorization**: user A with a valid token must never be allowed to update user B's account when the backend properly enforces owner/tenant checks.

## 3. Lock the Target Version Before Selecting Code Snippets

Spring Boot typically manages Spring Security versions via dependency management. Looking only at the starter name in a build file can miss the actually resolved version or inconsistent manual overrides.

A minimal upgrade profile must record:

| Item | What to record |
| --- | --- |
| Spring Security | Exact versions of `spring-security-web`, `spring-security-config`, and `spring-security-test`. |
| Spring Boot/Framework | Exact versions compatible with Security. |
| Java and container | Java runtime, Servlet API/container or Reactor Netty/WebFlux. |
| Stack | Servlet/Spring MVC or Reactive/WebFlux. |
| CSRF repository | Session, cookie, `WebSession`, or custom repository. |
| CSRF request handler | Plain, XOR, built-in SPA, or custom handler. |
| Authentication | Form session, BFF, OAuth2 Login, bearer-only, or hybrid. |
| Chains | Matchers, `@Order`, CSRF/CORS/headers/session settings per chain. |

Example commands **for learners to run in their own projects**:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.security

./gradlew dependencyInsight \
  --dependency spring-security-config \
  --configuration runtimeClasspath
```

Do not treat example commands as executed output of this article. In multi-module projects, check the `runtimeClasspath` of the module actually deployed.

### Upgrade Direction Matrix

| Target | Notable capabilities | Configuration direction |
| --- | --- | --- |
| 5.x prior to 5.8 | Many systems rely on older token flows lacking full modern APIs. | Baseline; prepare migration per official guide. |
| 5.8 | Transition stage introducing deferred/XOR APIs ahead of 6.x. | Test opt-in per version docs; verify token wire format. |
| **6.x** | Deferred CSRF loading and XOR request handler are defaults in Servlet per docs. | Mixed `SpaCsrfTokenRequestHandler` for raw cookies or masked token bootstrap. |
| **7.x with `CsrfConfigurer.spa()`** | Servlet API includes SPA helper; Javadoc notes `spa()` from 7.0. | Use built-in helper if it fits the contract; never copy into 6.x. |
| WebFlux on any target | `ServerHttpSecurity`, `Mono<CsrfToken>`, and Reactive CSRF SPI. | Inspect the **actual** `CsrfSpec` API; do not assume parity with Servlet `CsrfConfigurer`. |

**If your IDE does not recognize `csrf.spa()`, that is a signal to check dependencies and APIs—not a cue to disable CSRF.** Never force a newer Security module into an older Spring Boot line without verifying compatibility.

## 4. What Do CSRF Repository, Deferred Token, and Request Handler Do?

```mermaid
flowchart TD
  A["Browser request"] --> B["Matching Spring Security chain"]
  B --> C["CSRF token repository"]
  C --> D["Deferred token (loaded when needed)"]
  D --> E["Request handler: raw or XOR masked"]
  E --> F{"Unsafe method?"}
  F -- "No" --> G["Continue; render token if view needs it"]
  F -- "Yes" --> H["Resolve header/parameter"]
  H --> I["Compare against expected raw token"]
  I --> J{"Matches?"}
  J -- "Yes" --> K["Proceed to authz and business logic"]
  J -- "No" --> L["Reject; no side effects"]
```

| Servlet component | Responsibility |
| --- | --- |
| `CsrfTokenRepository` | Generates, stores, and loads the **expected raw token**. |
| `HttpSessionCsrfTokenRepository` | Stores token in `HttpSession`; common default. |
| `CookieCsrfTokenRepository` | Stores raw token in a cookie, typically `XSRF-TOKEN`. |
| `DeferredCsrfToken` | Creates a lazy reference without forcing loads on every GET. |
| `CsrfTokenRequestHandler` | Exposes the token to views and resolves client-submitted tokens. |
| `XorCsrfTokenRequestAttributeHandler` | Masks tokens for views and resolves masked tokens. |
| `CsrfTokenRequestAttributeHandler` | Plain handler without XOR masking. |
| `CsrfFilter` | Validates unsafe requests and handles CSRF errors. |

Reactive equivalents use `CsrfWebFilter`, `ServerCsrfTokenRepository`, `ServerCsrfTokenRequestHandler`, and `Mono<CsrfToken>`.

### Deferred Token Does Not Guarantee No Session

A GET that does not render a token may avoid creating the token, yet `SecurityContext`, saved requests, controllers, or other filters may still create a session. Never infer from the presence or absence of `Set-Cookie` that CSRF is enabled or disabled.

## 5. XOR Masking and Raw Cookies Have Different Representations

In modern Spring Security configs, the XOR handler mitigates **BREACH-style compression side channels** when a raw CSRF token would otherwise repeat across compressed responses.

```text
Repository holds expected raw token R.

GET form #1:
  random M1 → maskedA = encode(M1 || (M1 XOR R))

GET form #2:
  random M2 → maskedB = encode(M2 || (M2 XOR R))

maskedA differs from maskedB
decode(maskedA) = decode(maskedB) = R
```

This illustrates the concept, **not an exact wire/byte encoding specification**.

**Distinguish three events**:
- Repository keeps raw token R.
- Views render different masked tokens per request.
- Authentication/logout may clear R and issue a new token R2.

XOR **does not** automatically rotate the raw token and is not encryption against XSS. If malicious script runs on the same origin, it can read tokens exposed to scripts or non-`HttpOnly` cookies.

### Client Protocol Matrix

| Token source | Value | Client submits back | Appropriate resolver |
| --- | --- | --- | --- |
| Server-rendered form | Masked | `_csrf` parameter | XOR handler. |
| Meta tag from XOR view | Masked | Header per masked protocol | XOR handler. |
| `XSRF-TOKEN` cookie from cookie repo | Raw | `X-XSRF-TOKEN` | Plain header handler. |
| `GET /csrf` returning masked token | Masked | Header per masked protocol | XOR handler. |

**Never use a mixed handler assuming “headers are always raw” and then send a masked endpoint token in that same header.** Pick one consistent protocol or a handler with an explicit contract supporting both.

## 6. Deferred Loading: Why Does an SPA GET Create No Token?

From Spring Security 6.x onward, CSRF token loading is deferred in common configs:
- GET `/api/public/catalog` never touches the token → may skip repository loading.
- GET `/account/edit` renders `_csrf.token` → token is loaded.
- GET `/csrf` returns the token → token is loaded.
- POST `/account/email` → must load expected token to validate.

Therefore, **a 200 on the SPA shell GET does not guarantee `XSRF-TOKEN` already exists**. If the frontend expects the cookie immediately, design an explicit bootstrap or pick a handler that triggers loading.

| Option | Pros | Cons |
| --- | --- | --- |
| Built-in SPA config on supported target | Less custom code; framework-aligned. | Still requires understanding defaults and refresh lifecycle. |
| Mixed handler calling `deferredToken.get()` | Raw cookie is emitted/updated as needed by flow. | May forfeit lazy benefits across many GETs. |
| Bootstrap `GET /csrf` | Explicit on demand; keeps deferred loading on public GETs. | Frontend needs its own bootstrap request and protocol. |
| Disable deferred globally | Resembles some legacy flows. | Higher repository/session load; does not fix raw/masked mismatches. |

**Do not treat forcing token loads on every request as free.** Under high GET traffic, measure repository calls and session accesses before deciding.

## 7. Servlet 6.x Configuration: Mixed Raw Header and XOR Form

A session-based SPA reading raw cookies and sending a header can use a **custom request handler** in 6.x, keeping XOR for HTML forms while resolving raw headers via the plain handler.

### 7.1. Full Request Handler

```java
import java.util.function.Supplier;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> deferredToken) {

        // Mask the token when exposing it to views/forms.
        xor.handle(request, response, deferredToken);

        // Ensure the token loads so the cookie repository can emit the cookie.
        deferredToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken expectedToken) {

        String suppliedHeader =
            request.getHeader(expectedToken.getHeaderName());

        // Non-empty header: raw cookie token.
        // No header: masked form parameter.
        CsrfTokenRequestHandler resolver =
            StringUtils.hasText(suppliedHeader) ? plain : xor;

        return resolver.resolveCsrfTokenValue(
            request, expectedToken);
    }
}
```

**Engineering trade-off:** calling `deferredToken.get()` on every request hitting the handler reduces deferred-loading savings. Do not use this when the app only serves server-rendered forms; those forms can use default XOR without a mixed handler.

### 7.2. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
@EnableWebSecurity
public class SpaSessionSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/app", "/login",
                                 "/assets/public/**").permitAll()
                .requestMatchers("/account/**").authenticated()
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    CookieCsrfTokenRepository.withHttpOnlyFalse())
                .csrfTokenRequestHandler(
                    new SpaCsrfTokenRequestHandler()))
            .formLogin(form -> form.permitAll())
            .build();
    }
}
```

Notes:
- `/app` and `/login` must have valid pages/handlers or use appropriate default login handling.
- The example omits user database, `PasswordEncoder`, tenant ACLs, and production cookie/CORS/CSP policies.
- `withHttpOnlyFalse()` lets JavaScript read the **CSRF cookie**, not the session cookie.
- Verify cookie `Path`/`Domain`, `Secure`/`SameSite`, and login/logout token lifecycle.
- This code is for **Servlet**, not WebFlux.
- Never register two fallback `SecurityFilterChain` beans simultaneously without clear matchers and `@Order`.

## 8. Choosing the Built-In SPA API When Supported by Target

In Spring Security Servlet versions featuring `CsrfConfigurer.spa()`, Javadoc notes the API was introduced in **7.0**. On 7.x versions that include this method, you can use:

```java
@Bean
SecurityFilterChain spaWeb(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/app", "/login",
                             "/assets/public/**").permitAll()
            .anyRequest().authenticated())
        .csrf(csrf -> csrf.spa())
        .build();
}
```

This is an **alternative** to the custom configuration in section 7—never combine both overlappingly.

Before adopting it, verify:
1. Does your **exact minor/patch** classpath and Javadoc include `spa()`?
2. Which repository and request handler does that method configure?
3. Does the actual cookie/raw header token behavior match the frontend contract?
4. Do server-rendered forms in the same app still work with valid masked tokens?
5. Are tokens cleared and reissued properly after authentication/logout?
6. Could multiple chains route SPA requests into the wrong chain?
7. Do cookie `Path`/`HttpOnly`/`SameSite`/`Secure` fit the real environment?

**Never copy `csrf.spa()` into 6.x and then disable `csrf` site-wide when the compiler fails.** Use a 6.x handler or token bootstrap on versions without this API.

## 9. Token Bootstrap Endpoint: Preserving Lazy Behavior When Needed

Instead of forcing a raw cookie on every GET, the SPA can call `GET /csrf` explicitly on startup or after login/logout, receiving a token under the **masked protocol**.

### Illustrative Servlet Controller

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public ResponseEntity<CsrfToken> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(token);
    }
}
```

In a properly configured MVC/Security app, reading `CsrfToken` triggers deferred loading. `token` is exposed per the request handler; if XOR is active, the value returned to the frontend can be a **masked representation**.

Illustrative rule:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/csrf").permitAll()
    .requestMatchers("/app", "/login").permitAll()
    .anyRequest().authenticated())
```

**Additional mandatory rules**:
- `Cache-Control: no-store` across proxies/CDNs.
- Never open wildcard CORS to read tokens; keep same-origin or an approved policy.
- If required pre-login, permit **GET /csrf** narrowly—never `permitAll` an entire private API.
- Never return session IDs, OAuth codes, or other private data alongside the token.
- Never log tokens/cookies in reports, gateways, or CI traces.
- The frontend must refresh the token after login/logout.

### Never Mix Masked Bootstrap with a Raw-Header Resolver

The mixed handler in section 7 **treats non-empty headers as raw**; sending a masked token from the bootstrap endpoint in that header breaks the protocol. If you choose masked bootstrap, keep an **XOR resolver** for that header or define a clear mechanism to distinguish both token types. It is best to pick **one end-to-end approach** rather than stitching mismatched snippets.

## 10. Frontend Example: Masked Token Bootstrap

The following JavaScript assumes `GET /csrf` returns JSON `{token, headerName, parameterName}` under the **masked protocol** and the server accepts masked tokens in the header:

```javascript
let csrf = null;

async function refreshCsrf() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) throw new Error("Failed to fetch CSRF token");
  csrf = await response.json();
}

async function changeEmail(email) {
  if (!csrf) await refreshCsrf();

  const response = await fetch("/account/email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ email })
  });

  if (!response.ok) throw new Error("Failed to update email");
}
```

Never hard-code tokens in JS builds. Never auto-retry mutations endlessly on HTTP 403: it could be an **authorization** failure, an expired session, or a stale token. If the previous request already caused side effects, blind retries can cause duplicate mutations.

## 11. Frontend Example: Raw Cookie/Header with Mixed Handler

With the Servlet setup from section 7, the SPA reads the raw `XSRF-TOKEN` cookie and attaches it to `X-XSRF-TOKEN`.

```javascript
function readCookie(name) {
  const key = encodeURIComponent(name) + "=";
  const part = document.cookie
    .split("; ")
    .find(value => value.startsWith(key));
  return part ? decodeURIComponent(part.slice(key.length)) : null;
}

async function saveProfile(profile) {
  const token = readCookie("XSRF-TOKEN");
  if (!token) throw new Error("Missing CSRF cookie; refresh required");

  const response = await fetch("/account/profile", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify(profile)
  });

  if (!response.ok) throw new Error("Failed to save profile");
}
```

**Snippet assumptions**:
- Frontend/backend are same-origin; cross-origin requires `credentials: "include"` and matching CORS/cookie setup.
- The cookie is set with a `Path`/`Domain` readable by JS on the SPA route.
- `CookieCsrfTokenRepository.withHttpOnlyFalse()` was chosen deliberately.
- The session cookie must remain `HttpOnly`; the CSRF cookie does not replace the session cookie.
- The frontend must refresh the token after login/logout and never reuse stale values.
- The cookie parser is illustrative; use a proper utility if the app deals with complex encodings/paths.

## 12. Login/Logout and the CSRF Token Lifecycle

Spring Security components such as `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can **clear old tokens** upon successful authentication and logout. With deferred loading, a new token may **not yet be loaded and emitted** on the response that just cleared the old token.

```mermaid
sequenceDiagram
  participant SPA as Browser SPA
  participant SEC as Spring Security
  participant REPO as CSRF repository
  SPA->>SEC: GET /app or /csrf
  SEC->>REPO: Load token A when needed
  SEC-->>SPA: Raw cookie A or masked A
  SPA->>SEC: POST /login with CSRF per flow
  SEC->>REPO: Clear A after authentication success
  SEC-->>SPA: Login succeeded
  SPA->>SEC: GET /csrf or SPA refresh
  SEC->>REPO: Load/generate token B
  SEC-->>SPA: Token B
  SPA->>SEC: POST /account/email with B
  SEC-->>SPA: CSRF + authorization + business result
  SPA->>SEC: POST /logout with B
  SEC->>REPO: Clear token B
  SEC-->>SPA: Logout complete
```

### Failure Scenario

1. The SPA receives A prior to login.
2. Login succeeds and the repository clears A.
3. The SPA still sends A on the first POST because it did not refresh.
4. The request is rejected; the team blames `csrf.spa()` or XOR.

**Right fix:** refresh after the new authentication state takes effect. For OAuth2/OIDC login, refresh after the actual callback/redirect/success flow completes—not merely after clicking the login button. On logout, a fresh token for anonymous flows may be needed if the UI still shows forms.

**Distinguish session bugs:** if a private GET after login reverts to anonymous, check `SecurityContextRepository`/`WebSession`, session cookies, `STATELESS` chains, and login handlers. Do not blame every 302 login loop on XOR/CSRF.

## 13. Cookie Attributes and Session Security

`CookieCsrfTokenRepository.withHttpOnlyFalse()` is a **trade-off**, not an unconditional safe default. Whenever JavaScript can read the CSRF cookie, same-origin XSS can read it too.

| Attribute | Session cookie | SPA CSRF cookie |
| --- | --- | --- |
| `HttpOnly` | Usually true. | Can be false only when JavaScript needs the raw token. |
| `Secure` | Enabled in HTTPS production. | Same for HTTPS. |
| `SameSite` | Per session/OAuth/cross-site policy. | Must align with API and bootstrap requests. |
| `Path` | Must cover endpoints needing the session. | Must allow the SPA to read the token and cover relevant requests. |
| `Domain` | Restricted to shared hosts/subdomains. | Do not widen beyond necessity. |
| Rotation | Login/logout/session fixation policies. | CSRF clear/new token lifecycle. |

`https://app.example.com` and `https://api.example.com` have **different origins** even when **same-site**; CORS for `fetch` is still needed, and `SameSite` does not replace `Origin` policy. Conversely, `SameSite=None` does not make requests CSRF-safe.

Behind a reverse proxy with prefix `/learning`, inspect the real `Path`/`Domain` in the browser alongside server-side `contextPath`/`servletPath`/`securityMatcher`. Never widen cookie `Domain` recklessly or turn off `HttpOnly` on the session cookie just to fix frontend bugs.

## 14. Splitting Bearer-Only APIs and Session SPAs via Chains

In Servlet, multiple `SecurityFilterChain` beans avoid a global `csrf.disable()`. This illustration is an **alternative** to the single-chain setup in section 7:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SplitApiAndWebConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearer(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/bearer/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain sessionWeb(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/app", "/login").permitAll()
                .requestMatchers("/account/**").authenticated()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

**Conditions:** `/api/bearer/**` strictly accepts client-sent bearer JWTs only, has a configured decoder, and never accepts session cookies, HTTP Basic, or remember-me authentication. If these conditions fail, **do not copy `csrf.disable()`**.

Key notes:
- Narrow matchers precede the fallback because Spring Security picks the **first matching chain** rather than merging policies.
- Root `/api/bearer` may not match `/api/bearer/**` across every parser/version; test explicitly.
- The web chain retains CSRF by default, but must add the appropriate **SPA token protocol** on that web chain.
- Never use `permitAll` in place of CSRF or authorization.
- JWT scope/tenant/object authorization must still run in the API, not merely signature verification.

## 15. CORS: Cross-Origin SPA + Session Credentials

If the frontend lives at `https://app.example.com` and the backend at `https://api.example.com`, JavaScript requests are cross-origin. With cookie sessions, configure **CORS and CSRF independently**.

```http
OPTIONS /account/email HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-xsrf-token
```

Illustrative Servlet config:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource spaCors() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of(
        "GET", "HEAD", "POST", "PATCH", "DELETE", "OPTIONS"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-XSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/account/**", cors);
    return source;
}
```

Wire into the **matching chain**:

```java
.cors(cors -> cors.configurationSource(spaCors()))
```

These are snippets; wire the bean properly and do not let MVC/Security/gateway emit conflicting CORS policies. Preflight normally carries **no session cookie**, so CORS must run before authentication triggers an erroneous `401`/`302`.

**Never return** `Access-Control-Allow-Origin: *` together with `Access-Control-Allow-Credentials: true` on credentialed browser requests. When dynamically echoing origins, verify `Vary: Origin` and cache keys. `Access-Control-Allow-Origin` is not a backend ACL: direct HTTP clients ignore browser CORS.

### Do Not Confuse CORS with CSRF

A cross-origin form can submit a cookie-backed mutation causing side effects **even when the attacker cannot read the response**. Thus a CORS allowlist does not replace CSRF tokens. If the SPA uses `credentials: "include"`, evaluate `SameSite`/`Secure` and real browser behavior, not just HTTP status codes.

## 16. Security Headers and Browser Isolation: Upgrading an SPA Is More Than CSRF

An SPA also depends on:
- `X-Content-Type-Options: nosniff` and correct MIME types for JavaScript/CSS.
- `Content-Security-Policy` controlling scripts, connections, workers, iframes, and inline code.
- `Referrer-Policy` limiting URL data exposed on navigations/requests.
- `X-Frame-Options` or CSP `frame-ancestors` to prevent unwanted framing.
- `Strict-Transport-Security` for HTTPS.
- `Cross-Origin-Opener-Policy`, `Cross-Origin-Embedder-Policy`, and `Cross-Origin-Resource-Policy` when window/resource isolation is needed.

A migration changing `SecurityFilterChain` can route SPA HTML into a **different chain**, dropping headers or applying an overly strict CSP. Never confuse a `fetch` failure caused by CSP `connect-src` with a CSRF token error, or an image error caused by COEP/CORP with API CORS.

### Starting-Point CSP Example, Not a Universal Config

```java
// Servlet HttpSecurity excerpt:
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; " +
            "base-uri 'self'; frame-ancestors 'none'; " +
            "script-src 'self'; connect-src 'self'")))
```

This policy **can break** SPAs using CDNs, WebSockets, inline scripts, workers, OAuth iframes, or cross-origin APIs. When tailoring for production, build a resource inventory and consider nonces/hashes/report-only rollout. Never add `'unsafe-inline'` indefinitely just to unbreak the frontend.

### COOP/COEP and OAuth Popups

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

These may be needed for pages requiring cross-origin isolation, yet applying them across the whole SPA can break `window.opener` in OAuth popups or block CDN assets lacking CORP/CORS. Choose policies per **specific opener/isolated page** and test in browsers. Never assume `fetch` failed due to CORS when Console actually reports COEP or CSP.

### HSTS and Proxies

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS takes effect when browsers receive it over valid HTTPS. If TLS terminates at ingress with internal HTTP to Spring, verify trusted forwarded headers and the **final response through the real hostname**. Never emit static HSTS over plain HTTP just to make tests pass. `includeSubDomains`/preload requires evaluating the entire domain tree.

### Never Disable All Header Writers

```java
// Anti-pattern: disabling all security headers to fix one SDK.
http.headers(headers -> headers.disable());
```

This can drop HSTS, `nosniff`, and XFO. If the issue is CSP/COOP/CORP, fix the specific route or response owner; if the issue is a CSRF raw/masked mismatch, fix the request handler or token protocol.

## 17. BFF/OAuth2 Login: Browser Uses Session, OAuth Tokens Stay Server-Side

The Backend-for-Frontend pattern keeps long-lived OAuth access/refresh tokens out of the browser:

```mermaid
sequenceDiagram
    participant B as Browser SPA
    participant F as Spring BFF
    participant ID as Identity Provider
    participant API as Resource API
    B->>F: GET /oauth2/authorization/...
    F->>ID: Authorization request + state/PKCE
    ID-->>F: Code callback
    F->>ID: Server-side token exchange
    F-->>B: HttpOnly session cookie
    B->>F: POST /account/profile + cookie + CSRF header
    F->>F: Validate session + CSRF + authorization
    F->>API: Server-side authorized request
    API-->>F: Data
    F-->>B: Sanitized response
```

With a BFF:
- OAuth2 state/PKCE protects the **OAuth flow**; it does not replace CSRF on `POST /account/**` after login.
- The browser only needs an `HttpOnly` session cookie; do not put OAuth tokens into `localStorage` for BFF requests.
- The BFF still needs CSRF tokens/protocol, session fixation defense, logout policies, and object/tenant authorization.
- After a successful OAuth2 callback, previous CSRF tokens may be cleared; the SPA must bootstrap/refresh for the new session.
- If using popups, test COOP and `window.opener`/`postMessage` separately. Verify `event.origin`, `event.source`, and state; avoid passing sensitive access tokens over `postMessage` when avoidable.

**BFF does not mean every endpoint is `permitAll`.** Open only login start/callback/public routes as required by the framework, keeping `/account/**` behind authentication and authorization.

### Comparing BFF and Direct Bearer SPA

| Concern | BFF + session | Direct bearer SPA |
| --- | --- | --- |
| Where OAuth tokens live | Server | Client under controlled design. |
| Browser auto-sends credentials to app backend | Yes, session cookie. | Usually no for bearer-only APIs. |
| CSRF for app mutations | Required per session threat model. | Check bearer-only threat model; do not assume blindly. |
| XSS | Can drive same-origin requests even without exposing OAuth tokens. | Can steal tokens stored in JS-accessible storage. |
| CORS | Avoidable when browser → BFF is same-origin. | Often needed toward resource APIs. |
| Logout/token lifecycle | Session & CSRF refresh + OAuth logout if needed. | Access/refresh token revocation/expiry per design. |

Choose the architecture from product goals—not by which Spring Security API looks shorter.

## 18. WebFlux: CSRF Stack and Version-Aware Configuration

Reactive Spring Security does not use `HttpServletRequest` or `HttpSession`. Instead:
- `ServerHttpSecurity` and `SecurityWebFilterChain`.
- `CsrfWebFilter` and `ServerCsrfTokenRepository`.
- Tokens are exposed via `Mono<CsrfToken>` on `ServerWebExchange`.
- `ServerCsrfTokenRequestHandler` and, in modern lines, `XorServerCsrfTokenRequestAttributeHandler`.

### WebFlux Pattern Keeping Default CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSessionSpaConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/app", "/login", "/csrf")
                    .permitAll()
                .anyExchange().authenticated())
            .formLogin(form -> {})
            .build();
    }
}
```

This is an illustrative config lacking a user store or `GET /csrf` handler. It does **not** automatically make responses stateless; `WebSession` may still be used.

### Explicit XOR If Supported by Target

```java
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

// ServerHttpSecurity excerpt:
.csrf(csrf -> csrf
    .csrfTokenRequestHandler(
        new XorServerCsrfTokenRequestAttributeHandler()))
```

Spring Security 6.x WebFlux uses the XOR handler by default per docs; no need to redeclare it just to “enable XOR” unless overriding defaults. For other targets, verify Javadoc.

### Why Not Copy the Servlet Handler?

The Servlet mixed handler uses:

```java
Supplier<CsrfToken>
HttpServletRequest
HttpServletResponse
```

In Reactive, the token is `Mono<CsrfToken>` and the request is `ServerWebExchange`. Copying code while mechanically swapping imports violates reactive lifecycles or risks blocking the event loop.

## 19. WebFlux Token Bootstrap via `Mono`: A Clean Approach

If you want the SPA to send masked tokens from `GET /csrf`, WebFlux can expose `Mono<CsrfToken>` per `CsrfWebFilter`'s contract.

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfController {

    @GetMapping("/csrf")
    public Mono<ResponseEntity<CsrfToken>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        if (token == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter unavailable"));
        }

        return token.map(value ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(value));
    }
}
```

**Conditions**:
- Requests actually pass through the Reactive security chain containing `CsrfWebFilter`.
- The exchange attribute `CsrfToken.class.getName()` is populated by your version.
- The `Mono` is **subscribed** when WebFlux writes the response; never call `block()` on the event loop.
- The handler defines whether returned tokens are masked or plain; the frontend sends the matching representation.
- The endpoint must never be cached or carelessly exposed cross-origin.

### WebFlux Forms

With Thymeleaf/WebFlux forms, ensure the token `Mono` is resolved/exposed properly to the view rather than printing `Mono.toString()` in a hidden input. Depending on template integration, Spring may inject `_csrf` automatically; inspect rendered HTML to avoid duplicate hidden fields.

## 20. WebFlux Raw Cookies and Request Handlers Do Not Auto-Align

A Reactive repository can store raw tokens in a cookie:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Inside ServerHttpSecurity builder:
.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse()))
```

Yet `CookieServerCsrfTokenRepository` **handles storage only**; it does not guarantee the default XOR resolver in every release accepts raw headers from an SPA.

If using a raw-cookie-header protocol in WebFlux, you must:
1. Check `ServerCsrfTokenRequestHandler`/resolver support on your exact version.
2. If both raw headers and masked forms are needed, write and test a **Reactive implementation** using the available SPI—never copy Servlet.
3. Or choose `GET /csrf` returning masked tokens and keep the XOR resolver consistent.
4. Test that `Mono<CsrfToken>` is consumed and tokens refresh after login/logout.
5. Ensure cookie `Path`/`SameSite`/`HttpOnly`/`Secure` and authorization are properly set.

**Do not assume Servlet's `csrf.spa()` has an exact counterpart on WebFlux `CsrfSpec`.** If no built-in API exists, use the Reactive approach documented for your version.

## 21. Servlet Testing: Authorization, CSRF, and Security Headers

With `spring-security-test` and MockMvc, verify unsafe requests are rejected when tokens are missing/invalid and accepted for further checks when present:

```java
mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .with(csrf().useInvalidToken())
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .with(csrf())
        .param("email", "new@example.test"))
    .andExpect(status().is2xxSuccessful());
```

This is a **test body**, needing `MockMvc`, test dependencies, controller/fixtures, and static imports. Success responses may be `200`/`204`/`302` depending on business logic; match expectations to the real contract.

**Never stop at HTTP status**:
- Missing/invalid CSRF token → data remains unchanged.
- Valid token where user A tries to edit user B's account → still rejected.
- Valid token and valid permissions → updates the intended object.
- Anonymous access to private routes → receives no data.

### Testing Headers

```java
mockMvc.perform(get("/account").with(user("learner")))
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"))
    .andExpect(header().string(
        "X-Frame-Options", "DENY"));
```

If the product intentionally uses `SAMEORIGIN` or CSP `frame-ancestors` on a route, tests should reflect the approved policy. A MockMvc response **excludes CDN/gateway headers**.

### HSTS Over HTTPS

```java
mockMvc.perform(get("/account")
        .secure(true)
        .with(user("learner")))
    .andExpect(header().exists("Strict-Transport-Security"));
```

Never conclude production HSTS is right solely because MockMvc `secure(true)` passed; test real HTTPS through the reverse proxy.

## 22. Testing Raw Cookies vs. Masked Tokens in Servlet

`spring-security-test`'s `with(csrf())` verifies CSRF enforcement, yet may **not simulate the exact cookie/header wire format** used by the SPA.

An integration test should run through the real filter chain/templates with a **shared cookie jar**:

1. GET `/account/edit` twice in the same session → extract `maskedA`, `maskedB`.
2. With XOR enabled, masked values may differ even when the expected raw token has not rotated.
3. Submit the form with a valid masked token → passes CSRF check.
4. Read the raw `XSRF-TOKEN` cookie; confirm its **representation differs** from the hidden form token.
5. Send `X-XSRF-TOKEN: raw` with the mixed handler → passes CSRF check.
6. Send a masked token in the header reserved by the handler for raw → verify mismatch test.
7. Send a token from another session → rejected.
8. Login/logout clears the token → old token becomes invalid, fresh token is issued on refresh.

### Results Matrix to Record

| Case | Protocol | Security outcome |
| --- | --- | --- |
| Masked form + XOR | `_csrf` parameter | Valid token resolves; authz still runs. |
| SPA raw cookie + mixed handler | `X-XSRF-TOKEN` header | Valid token resolves. |
| Masked header + raw-only header resolver | Protocol violation | Rejected, or client protocol fixed. |
| Missing header/parameter | No token | Unsafe request rejected. |
| Invalid token | Does not match repo | Rejected, no side effects. |
| Pre-login token after successful login | Stale | Rejected once lifecycle invalidates it. |
| Refreshed token after login | Right session | Proceeds to authentication and authorization. |

Never capture or log real token values in test reports. Record only representation type, presence/absence, status, and side effects.

## 23. Testing Deferred Loading via Repository Instrumentation

When upgrading from eager to deferred loading, test with a **repository spy** or test-only instrumentation counting `loadToken`, `generateToken`, and `saveToken` without recording token values.

```text
Scenario A — GET /api/public/catalog
  Controller never touches CsrfToken.
  Deferred implementation: avoids unnecessary load/generate.

Scenario B — GET /account/edit
  View renders hidden _csrf.
  Token must be loaded/exposed.

Scenario C — GET /csrf
  Bootstrap endpoint returns token.
  Token must be loaded per contract.

Scenario D — POST /account/email
  Unsafe request.
  Expected token must be validated.

Scenario E — Mixed handler calling deferredToken.get()
  Even GETs not using tokens may load the repository.
```

**Never rely on `request.getSession(false) == null` or absence of `Set-Cookie` as sole proof.** Authentication, saved requests, or other controllers may create sessions.

### Real Performance Testing

Measure repository calls, session creations, latency, and GET workloads under the same filter setup rather than comparing a stripped-down local mock against full staging. If forcing loads on every GET increases overhead, consider an on-demand token bootstrap instead.

## 24. WebTestClient: Testing Reactive CSRF and WebSession

Use `spring-security-test` for WebFlux:

```java
webTestClient.mutateWith(mockUser("learner"))
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`mockUser` and `csrf()` are Reactive test configurers, not Servlet helpers. Body/content-type must match the controller fixture, and success status depends on the handler.

Additional checks:
- GET `/csrf` is subscribed and returns a masked token per protocol.
- POST with a valid token in the same `WebSession` → proceeds to authz.
- Tokens from another `WebSession` / invalid / stale → rejected.
- Login → follow-up request → logout sharing cookie context, verifying principal/state.
- Valid/invalid CORS origins and CSRF lifecycle independently.
- No blocking `Mono.block()` inside request filters or controllers.

`WebTestClient.mutateWith(csrf())` remains a helper; add real wire-format tests if the SPA uses raw cookies and a custom resolver.

## 25. Testing CORS Preflight and Cookies

Suppose `https://app.example.com` is permitted to read the session-backed API `https://api.example.com`:

```http
OPTIONS /account/email HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-xsrf-token
```

Tests:
1. Valid origin → preflight returns accurate methods/headers/credentials policy.
2. Unknown origin → receives no `Access-Control-Allow-Origin` grant.
3. Same origin → triggers no unintended CORS challenge.
4. Public `GET` API does not implicitly open CORS across all of `/account/**`.
5. Session cookie has proper `SameSite`/`Secure`/`Path`/`Domain` so the browser sends it when allowed.
6. `OPTIONS` does not redirect to `/login` or return `401` before CORS runs per design.
7. When origins are echoed dynamically, `Vary: Origin` and cache keys are correct.

**CORS responses are not authentication.** Also test an unauthorized direct HTTP client: regardless of `Origin` headers, it must never read private data.

### Cookies Unreadable Across Different Origins

JavaScript on `app.example.com` **cannot by default read host-only cookies set by `api.example.com`**. Sharing a site does not mean `document.cookie` sees the same cookies.

Options to consider:
- Use a same-origin BFF to simplify browser credential handling.
- Design a token bootstrap endpoint with a narrow CORS origin and `no-store` (if approved).
- Consider shared `Domain` cookies only after security review: other subdomains within scope can read or write them.
- Never set broad `Domain` cookies casually or let JavaScript read the session cookie.

## 26. Browser E2E: The Upgraded SPA Must Work End-to-End

An HTTP test suite can pass while real browsers still fail due to CSP, COOP/COEP, SameSite, third-party cookies, redirects, and stale tokens.

### E2E Matrix

| Capability | Browser check |
| --- | --- |
| Load SPA | HTML/CSS/JS load with right MIME types; `nosniff` never blocks valid scripts. |
| Bootstrap token | Token cookie/endpoint present per protocol, never leaked to logs. |
| Login/session | Redirects/iframes/popups succeed; principal persists after login. |
| POST/PATCH | Valid token succeeds; missing token is rejected with no side effects. |
| Logout | Old session/token can no longer mutate data. |
| Reload/multi-tab | Tokens do not go unexpectedly stale; clear prompt/refresh exists. |
| Cross-origin API | Allowed origin runs `fetch` properly; other origins rejected. |
| CSP/connect-src | APIs/workers/WebSockets work only when allowed by policy. |
| COOP/OAuth popup | `window.opener` and callbacks work or fall back safely. |
| COEP/CORP CDN | Cross-origin images/scripts load only per policy. |
| HSTS/cookies | HTTPS and browser cookie flags satisfy contract. |

### Illustrative Playwright Smoke Test

```typescript
import { test, expect } from "@playwright/test";

test("SPA is served with baseline headers", async ({ page }) => {
  // Supply login storage state via a valid fixture beforehand.
  const response = await page.goto(
    "https://learn.example.test/app"
  );

  expect(response).not.toBeNull();
  const headers = response!.headers();
  expect(headers["x-content-type-options"]).toBe("nosniff");
});

test("token bootstrap is not publicly cached", async ({ page }) => {
  const response = await page.request.get(
    "https://learn.example.test/csrf"
  );

  expect(response.ok()).toBeTruthy();
  expect(response.headers()["cache-control"]).toContain("no-store");
  // Never print tokens in CI logs.
});
```

These are smoke tests only; add browser tests for missing tokens, valid tokens, login/logout, cross-origin denials, and side effects. Never use predictable fixture cookies in production. **Playwright WebKit does not replace all real Safari/iOS platforms** when those are supported.

## 27. Common Errors and Layer-by-Layer Diagnosis

| Symptom | Likely cause | Check before editing |
| --- | --- | --- |
| `csrf.spa()` fails to compile | Version/stack lacks the API | Resolved dependencies, version-exact Javadoc, Servlet vs. Reactive. |
| GET `/app` OK, first POST 403 | Deferred token not bootstrapped | Check raw cookie/endpoint and token loading. |
| Hidden `_csrf` changes on every GET | Normal XOR masking | Check expected raw token in repo and real form submit. |
| Raw cookie and raw header match yet 403 | XOR handler expects masked value | Mixed raw-header handler or masked protocol. |
| POST fails right after login | Pre-login token was cleared | Refresh token after auth success. |
| Logout POST returns 403 | Missing token or wrong method | Logout POST with valid token. |
| GET `/csrf` returns missing data | Endpoint in wrong chain/attribute | CSRF filter, handler, Controller/Reactive `Mono`. |
| OPTIONS returns 302/401 | CORS processor missing from chain | Preflight, `CorsConfigurationSource`, filter ordering. |
| SPA cannot read cookie | `HttpOnly`/Path/Domain/origin mismatch | Browser cookie attributes, same-site vs. same-origin. |
| API `fetch` blocked by browser | CSP, CORS, COEP, or network | Console/Network, response/header owner. |
| Login succeeds yet private GET is anonymous | `SecurityContext`/session persistence | Repository, cookies, `STATELESS` matcher. |
| CDN file blocked on isolated page | COEP/CORP/CORS on asset response | Check CDN resource and request mode. |
| Static asset lacks `nosniff` | `web.ignoring` or CDN bypassed chain | Prefer `permitAll` through chain, or headers on CDN. |
| Valid CSRF token still returns 403 | Owner/tenant/role authorization | Separate CSRF exception from business `AccessDenied`. |
| `with(csrf())` passes, browser fails | Mock skips raw/masked wire format | Real HTTP integration, form/SPA cookie jar. |
| Public GET creates too many sessions | Handler forces deferred loads | Count repo calls; optimize bootstrap/chains. |

**Never disable CSRF, CORS, the HTTP firewall, or all security headers to paper over an undiagnosed bug.** Record route, method, matching chain, handler/repository, session state, token representation type, and outcome without leaking tokens.

## 28. Observability and Canary When Adopting New SPA APIs

A safe migration should monitor:
- `403`s due to missing/invalid/stale CSRF tokens (categorized using mechanisms supported by your version).
- `401/302` rates and login redirect loops.
- CORS preflight rejections by route and **normalized** origin without storing sensitive data.
- CSRF bootstrap failures and frontend retry counts.
- Repository calls / session creations on GETs before and after deferred/handler changes.
- Browser Console policy errors (CSP violations, COEP/CORP, mixed content).
- 5xx errors in custom token handlers, authentication filters, and resource servers.

### Logging Boundaries

Safe to log: method, route group, actor category (no PII), chain identifier if properly instrumented, status, CSRF error type, latency.

Never log: raw/masked CSRF tokens, session IDs, `Authorization`, cookies, OAuth authorization codes, PKCE verifiers, passwords, or personal request bodies.

### Canary/Rollback

Roll out incrementally with rollback readiness:
1. Staging using real session/token flows.
2. Small-slice canary monitoring CSRF/login/CORS/cookie errors.
3. Advance rollout only when functional tests and negative security tests pass.
4. On regression, roll back the **specific token handler/protocol/chain**, never dropping CSRF app-wide.

## 29. Phased Migration Playbook

1. **Lock exact versions:** Spring Security/Boot/Framework, Java, stack, and security modules.
2. **Inventory SPA architecture:** same-origin, cross-origin cookies, BFF, bearer-only, hybrid forms.
3. **Inventory CSRF:** repository, request handler, deferred loading, XOR, token transport, cookie attributes.
4. **Capture baseline:** HTTP GET/POST, raw/masked forms, login/logout, CORS, sessions, headers, browsers.
5. **Select target-appropriate API:** custom 6.x handler, built-in `spa()` if supported, or bootstrap endpoint.
6. **Finalize token protocol:** masked forms + raw-header SPA or unified masked bootstrap; never mix ambiguously.
7. **Split chains** if needed: bearer-only vs. session SPA with exact matchers, order, and fallbacks.
8. **Preserve authz and CSRF** for session unsafe methods; never widen `permitAll` recklessly.
9. **Design token refresh** after authentication/logout, session rotation, and multi-tab flows.
10. **Verify cookies/CORS/CSP/HSTS** via proxy/final domain, not just local MockMvc.
11. **Run tests:** MockMvc/WebTestClient, wire-format tokens, deferred checks, browser E2E, cross-origin negatives.
12. **Canary and observe:** 401/403 rates, token failures, cookie availability, performance.
13. **Narrow rollback** on the identified handler/token protocol or chain; never disable protections globally.
14. **Save the change record** with owners and approved deviations.

Sample change record:

```text
Old Security version: <resolved>
Target Security version: <resolved>
Stack: Servlet | Reactive
SPA architecture: session | BFF | bearer-only | hybrid
CSRF repository: session | cookie | WebSession | custom
Loading: deferred | eager
Handler: XOR | plain | mixed | built-in SPA
Token transport: raw cookie header | masked bootstrap | form
Login/logout token refresh: <contract>
CORS origins/credentials: <allowlist and owner>
Security chains: <matchers and order>
Cookie Path/Domain/SameSite/Secure/HttpOnly: <policy>
Regression tests: <IDs + evidence>
Canary/rollback: <team and plan>
```

Never place real tokens or session cookies into the change record.

## 30. Case-Study Exercises

**Case A — Version mismatch.** A Spring Security 6.x project uses `csrf.spa()` from a 7.x example and fails to compile. Which dependencies do you inspect, which replacement API do you pick, and how do you keep CSRF enabled?

**Case B — New cookie-based frontend.** A React SPA reads raw `XSRF-TOKEN` and sends `X-XSRF-TOKEN`, while Servlet's XOR handler expects masked values; POST returns `403`. Write a plain-header/XOR-form contract and real test.

**Case C — Deferred bootstrap.** GET `/app` emits no CSRF cookie, so the first POST fails. Propose `GET /csrf` with `no-store` and an on-demand refresh flow.

**Case D — Login rotation.** Pre-login token A is cleared upon login, leaving the SPA without token B. Specify the refresh order and how to test stale token A.

**Case E — BFF.** The browser uses an `HttpOnly` session cookie while OAuth tokens stay server-side. Why does the BFF still need CSRF? Do OAuth state/PKCE replace CSRF for post-login APIs?

**Case F — Bearer chain.** `/api/bearer/**` disables CSRF yet still accepts session-cookie fallback. Identify the flawed threat model and how to isolate authentication.

**Case G — Cross-origin cookies.** An SPA at `app.example.com` cannot read a host-only CSRF cookie from `api.example.com`. Compare BFF, narrow CORS bootstrap, and reviewed `Domain` cookies.

**Case H — CORS preflight.** `OPTIONS` redirects to login while other origins receive wildcard ACAO. Build the right CORS source and two negative tests.

**Case I — WebFlux.** A team copies Servlet's `SpaCsrfTokenRequestHandler` into WebFlux. Contrast `HttpServletRequest`/`Mono<CsrfToken>` and design a Reactive bootstrap.

**Case J — Token helper false positives.** MockMvc `with(csrf())` passes while the real browser SPA fails. Which tests prove raw/masked protocol and cookie lifecycle?

**Case K — CSP/COEP.** SPA `fetch` is blocked after migration while CSRF tests pass. Explain how to distinguish CSP `connect-src`, CORS, COEP/CORP, and network issues.

**Case L — Multi-tenant.** A user has a valid token yet modifies another tenant's data. Why is CSRF insufficient? Write a negative business-authorization test.

### Solution Hints

- **A:** verify exact `spring-security-config` version; use a 6.x custom handler/endpoint rather than disabling CSRF.
- **B:** plain resolver for raw headers, XOR for masked form parameters; test with a real cookie jar/session.
- **C:** expose tokens only when needed by the SPA, `no-store`, same-origin, refresh after auth/logout.
- **D:** invalidation comes from authentication strategy; reject stale tokens and fetch a fresh one.
- **E:** session cookies are sent automatically by the browser; OAuth state/PKCE protect a separate stage.
- **F:** remove session fallback from the bearer chain or retain CSRF per threat model.
- **G:** same-site differs from same-origin; cookie readability follows Domain/Path; prefer BFF or narrow bootstrap.
- **H:** exact `Origin` allowlist, credentials/cookie policy, CORS before authentication.
- **I:** use `ServerHttpSecurity`, `ServerWebExchange`, `Mono<CsrfToken>`, and `WebTestClient`.
- **J:** test raw/header vs. masked/form, login/logout, token refresh, sessions, and side effects.
- **K:** isolate the failing layer via DevTools/responses; never alter CSRF when CSP/COEP is the culprit.
- **L:** enforce object/tenant ACLs independently of tokens.

## 31. Acceptance Checklist

| Area | Pass Criteria |
| --- | --- |
| **Version/capability** | Exact Security version and `spa()`/handler API availability confirmed for the active stack. |
| **Architecture** | Session/BFF/cross-origin/bearer-only categorized accurately by credentials. |
| **CSRF threat model** | Session mutations keep CSRF active; bearer-only exemptions justified. |
| **Token repository** | Session/Cookie/`WebSession`/custom clearly selected and tested. |
| **Deferred** | Tokenless GETs avoid forced loads; bootstrap works. |
| **XOR** | Masked forms/tokens resolve properly; never compared directly to raw cookies. |
| **SPA protocol** | Raw headers or masked headers match the handler consistently. |
| **Login/logout** | Token refreshes after auth changes, stale tokens rejected, session persists properly. |
| **Cookies** | `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` configured properly; session cookie hidden from JS. |
| **CORS** | Preflight/Origin allowlist/credentials accurate; token endpoint not exposed loosely. |
| **Authorization** | Full positive and negative tests across user/role/object/tenant. |
| **Servlet/Reactive** | No mixed handlers/repositories; stack-matched test library. |
| **Security headers** | `nosniff`, XFO/CSP, HTTPS HSTS, and browser isolation preserved after migration. |
| **Browser E2E** | SPA login, forms, tokens, logout, reloads, iframes/CDNs work properly. |
| **Operations** | No secrets in logs; baseline/canary/rollback have clear owners. |

## 32. Conclusion

**Upgrading SPA configurations to target-version APIs is a security-contract compatibility task, not merely swapping DSL syntax.** In Spring Security 6.x, deferred CSRF loading together with XOR masking means forms receive **masked tokens** while SPAs reading `XSRF-TOKEN` cookies typically read **raw tokens**; the request handler must match the active protocol. On Servlet targets supporting `csrf.spa()` (Javadoc notes since 7.0), the built-in DSL reduces custom code yet still requires testing token lifecycles, cookie flags, and authorization.

At the same time, **WebFlux uses `CsrfWebFilter`, `Mono`, and Reactive handlers**, never copied Servlet Java code. A BFF/session app still needs CSRF; only a genuinely bearer-only API can consider omitting CSRF within a narrow chain justified by its threat model. CORS, CSP, HSTS, COOP/COEP, cookie/session defenses, and the HTTP firewall continue protecting their respective layers.

A solid workflow: **measure current state → lock versions → choose the right SPA CSRF API → align raw/masked protocols → handle login/logout token refresh → test HTTP/Reactive/browsers → verify proxy/CDN → canary and rollback**. Never turn off CSRF or other defenses to mask integration errors.

### Version-Specific Reference Documentation

- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): deferred tokens, XOR, SPAs, and login/logout lifecycle.
- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html): mixed handler example suited for 6.x.
- [Spring Security 7.1 — Servlet CSRF](https://docs.spring.io/spring-security/reference/7.1/servlet/exploits/csrf.html): SPA API on supported versions.
- [Spring Security — CsrfConfigurer Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html): verify signatures and `spa()` availability.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSession`, XOR, and token `Mono`.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): preflight and origin allowlist.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS in WebFlux.
- [Spring Security — Servlet HTTP Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP/XFO/HSTS/header writers.
- [Spring Security — Reactive HTTP Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive response headers.
- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): upgrading across releases and API changes.
- [Spring Security — MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): testing missing/invalid/valid CSRF.
- [Spring Security — Reactive testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient` security test configurers.
- [MDN — Cross-Site Request Forgery](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/CSRF): threat model.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser preflight/credentials.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): CSP and browser enforcement.
