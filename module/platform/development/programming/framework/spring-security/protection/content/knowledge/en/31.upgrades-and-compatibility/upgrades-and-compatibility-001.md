# Comparing Protection Defaults Across Spring Security Versions

## 1. Why Must a Spring Security Upgrade Re-verify *Protection Defaults*?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement HTTP and browser protection layers such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The lesson **“Comparing Protection Defaults Across Spring Security Versions”** in the **Upgrades and Compatibility** chapter focuses on a critical issue when migrating across Spring Security 4.x/5.x/6.x and newer versions: **the application code may still run, yet the HTTP protection guarantees have changed**.

Suppose a Spring MVC application that used `WebSecurityConfigurerAdapter` is migrated to `SecurityFilterChain`. After upgrading:

- Login responses or static resources return a different set of security headers than in the old environment.
- Form POSTs without a CSRF token are still blocked, but the SPA frontend can no longer obtain the token the old way.
- An iframe page that previously worked because `X-Frame-Options` had been relaxed no longer renders because the chain configuration changed.
- A custom login filter authenticates successfully, but fails to persist the state in the session as expected.
- An API rejects preflight `OPTIONS` requests because CORS processing runs after authentication.
- The code builds successfully, but `/assets/**` is excluded from the security chain and therefore **receives no headers**.

The most dangerous issue is not an obvious compile error, but **silent changes in security behavior**. For example, the same `headers(...)` block may not be equivalent when the chain matcher, default writer, TLS termination, or dependency version differs.

**Goal:** establish an evidence-based comparison method instead of memorizing “Spring Security version N always sends header X”.

After this lesson, learners will be able to:

1. Separate **Spring Security defaults**, **Spring Boot defaults**, and **browser/container/proxy defaults**.
2. Build a comparison matrix across version lines for CSRF, security headers, session, HTTP firewall, authentication, and CORS.
3. Identify configuration changes when moving from `WebSecurityConfigurerAdapter` to a `SecurityFilterChain` bean, as well as Servlet/Reactive differences.
4. Create a **pre-upgrade test baseline** and re-run it after upgrading: MockMvc, WebTestClient, real HTTP, and browser tests.
5. Fix discrepancies in a controlled manner **without disabling protection mechanisms wholesale**.

## 2. Defining “Defaults”: There Is More Than One Source

Before comparing versions, you must identify the **actual execution path**. The same Spring Boot application can receive security configuration from multiple layers:

```mermaid
flowchart TD
    A["Actual dependencies:<br/>Boot + Spring Security + modules"] --> B["Application's SecurityFilterChain /<br/>SecurityWebFilterChain"]
    C["Boot auto-configuration<br/>when still applicable"] --> B
    B --> D["Authentication / authorization /<br/>CSRF / headers / session"]
    D --> E["Controller, resource handler,<br/>error response"]
    E --> F["Servlet container / WebFlux runtime"]
    F --> G["Proxy / ingress / CDN / WAF"]
    G --> H["Browser, cookie policy,<br/>CSP/CORS/COOP/COEP enforcement"]
```

An HTTP value observed in DevTools is **not necessarily emitted by Spring Security**. For example:

- Session cookie `SameSite` may be emitted by the **container or Spring Boot configuration**.
- `Strict-Transport-Security` may be emitted by **Spring Security, a reverse proxy, or a CDN**.
- `Access-Control-Allow-Origin` may be handled by Spring MVC/WebFlux CORS, a gateway, or another endpoint.
- `X-Frame-Options` may come from default security headers, a custom writer, or a proxy.
- The browser selects its own default `Referer` policy when the server does **not** emit `Referrer-Policy`; that is not a Spring Security default header.

Therefore, when stating “version X defaults”, you must specify:

| Question | Examples of details to record |
| --- | --- |
| Which framework line? | **Resolved** Spring Security version, Spring Boot version, Spring Framework version. |
| Which stack? | Servlet/Spring MVC or Reactive/WebFlux. |
| Who defines the chain? | Boot fallback chain, an application-declared `SecurityFilterChain`, or multiple `@Order` chains. |
| Which request? | HTML GET, form POST, JSON API, static file, redirect, error, HTTPS or HTTP. |
| Are there layers behind/in front of the app? | Nginx/ingress/CDN modifying or adding headers, TLS termination, path rewriting. |
| Which browser? | Engine and version, iframe/popup requirements, and header support level. |

**Golden rule:** never compare two configuration files without comparing the **responses received from the same scenario**.

## 3. Overview of Spring Security Version Lines

A single summary table cannot state with certainty which *individual* header writer was added or had its default changed in *every* patch release. The matrix below helps identify **structural transition points**; final values must be verified against the documentation/Javadoc and a baseline on the **actual version**.

| Version group | Common configuration model | Upgrade points to watch |
| --- | --- | --- |
| **4.x and older legacy systems** | XML config, legacy Java config, adapters, or custom filters. | Many defaults and token/header algorithms differ from newer lines; perform a full inventory before migration. |
| **5.0–5.6** | Commonly `WebSecurityConfigurerAdapter`, `authorizeRequests`, legacy matchers; varying levels of component-based configuration support. | Security headers/CSRF have historical behaviors; do not copy 6.x config verbatim into 5.x. |
| **5.7–5.8** | Transition phase toward **`SecurityFilterChain` beans**; adapter deprecated since 5.7, with transition APIs available. | Prepare matchers, authorization, CSRF token handling, and security context persistence before 6.x. |
| **6.x** | Component-based configuration, lambda DSL, and the corresponding Jakarta ecosystem. `WebSecurityConfigurerAdapter` was removed. | Chain declarations, matchers, security context, and token handling may differ from 5.x systems; verify auth/CSRF/headers after conversion. |
| **7.x and later lines** | Continues the trend toward consistent APIs and removal of previously deprecated APIs according to the versioning policy. | **Check the migration guide for the exact minor/patch release**: do not infer whether a method/DSL or default remains or was removed solely from this table. |

### 3.1. Do Not Confuse Boot Version with Security Version

`spring-boot-starter-security` is not the `spring-security-web`/`spring-security-config` library itself. Boot manages a compatible dependency set; if a project individually overrides a Security module, it can produce an inconsistent version mix.

To inspect the actual dependencies **in a project you are authorized to check**, you can run:

```bash
# Maven
./mvnw dependency:tree -Dincludes=org.springframework.security

# Gradle: choose the configuration matching the project
./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath
```

These commands are **examples for learners**, not test results from this article. When there are multiple modules, check the **exact production module** and the right classpath configuration.

### 3.2. Do Not Write “Spring Security X Defaults To...” Without Conditions

A good statement:

> “In the Servlet test configuration using the locked Spring Security version, an HTTPS request passing through chain A receives `X-Frame-Options: DENY` and `Strict-Transport-Security`; verified with MockMvc and the response through the gateway.”

An under-specified statement:

> “Every Spring Security application always sends HSTS.”

HSTS depends on the HTTPS/secure request context, whether the headers writer remains enabled, whether the request passes through the chain, and the proxy infrastructure. **Always state the conditions.**

## 4. Quick Matrix: Which Mechanisms Are Default, Which Require Opt-In?

The table below describes **common security configuration trends** across modern lines; it **does not replace** version-specific documentation or an HTTP snapshot. “Default when a chain applies” means the **standard security headers configuration remains enabled and the request passes through that chain**.

| Mechanism | Common default trend | What to check during an upgrade? |
| --- | --- | --- |
| **CSRF** | CSRF protection is enabled in typical web security configurations. | Token repository, how tokens are obtained, unsafe requests, ignored matchers, SPA/token masking/deferred loading. |
| **X-Content-Type-Options** | Usually sends `nosniff`. | Are headers disabled or altered by a proxy? |
| **X-Frame-Options** | Usually sends `DENY`. | Do same-origin iframes need `SAMEORIGIN`? Is CSP `frame-ancestors` configured separately? |
| **Cache-Control/Pragma/Expires** | Usually includes a writer that prevents default caching for applicable responses, unless the app specifies otherwise. | Did the handler already set its own cache headers? Are public assets being restricted from caching unintentionally? |
| **HSTS** | Usually includes a writer with protective defaults on **secure requests**. | TLS termination, `isSecure`, proxy forwarding, subdomains, preload, duplicate headers. |
| **X-XSS-Protection** | **Has historical changes** in value/default; documentation for older and newer versions may differ. | Verify the response on the exact version; do not revive legacy XSS filters based on outdated checklists. |
| **CSP** | **Does not auto-generate** a CSP suitable for every application. | You must choose `script-src`, `img-src`, `frame-ancestors`, and `connect-src` based on business needs. |
| **Referrer-Policy** | Should not be assumed to be emitted by default. | Actively choose a value and measure browser `Referer`. |
| **Permissions-Policy** | Should not be assumed to be emitted by default. | Choose features/origins, iframe `allow`, and check browser support. |
| **COOP/COEP/CORP** | Should not be assumed to have suitable isolation policies by default. | Choose per HTML/resource/route; test popups/CDN/iframes. |
| **CORS** | Does not allow all origins by default; requires proper integration configuration. | Preflight `OPTIONS`, credentials, allowlist, `Vary: Origin`, Spring MVC/WebFlux CORS. |
| **Authorization** | Depends on the declared chain and whether auto-configuration is still active. | Do not equate `permitAll`, `authenticated`, and having no matching chain. |
| **Session/security context** | Has state persistence mechanisms depending on stack and config; does not automatically mean stateless. | Context saving, session fixation, remember-me, cookies, logout, and custom authentication. |
| **HTTP firewall** | Has a request protection layer in Servlet filter infrastructure. | RequestTarget/matcher, URL encoding, semicolons, canonicalized paths. |

**Important:** the table above does not claim “all 5.x releases” are identical or “all 6.x releases” are identical. When comparing exact values between two versions, **measure in practice and record the versions**, especially for `X-XSS-Protection`, CSRF token handling, HSTS, and authentication flows.

## 5. Default Security Headers: Establish a Baseline Before Touching Configuration

A modern Spring Security application with standard headers configuration typically produces responses similar to:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

On an appropriate HTTPS response, you may also see:

```http
Strict-Transport-Security: max-age=31536000 ; includeSubDomains
```

Note that ordering, whitespace, and HSTS directives may vary by writer; **the line above illustrates intent**, not a single literal string for exact string comparison. Tests should assert requirements on `max-age`/`includeSubDomains` rather than relying on arbitrary ordering.

### 5.1. `X-Content-Type-Options: nosniff`

The `nosniff` header restricts MIME sniffing where applicable. If a CDN script fails to execute due to an incorrect `Content-Type`, **fix the MIME type** at the server/CDN instead of disabling `nosniff` application-wide.

Test cases should cover:

- Scripts are served with a browser-accepted MIME type.
- Responses within the chain include `nosniff`.
- Static files served directly from a CDN have an appropriate policy, if the CDN is the actual resource source.

### 5.2. `X-Frame-Options`

```http
X-Frame-Options: DENY
```

This is a common baseline. If a legacy application embeds UI from the same origin:

```http
X-Frame-Options: SAMEORIGIN
```

may fit approved endpoints, but `SAMEORIGIN` does not allow a **cross-origin** portal to embed the page. In modern browsers, CSP `frame-ancestors` expresses origin scopes more flexibly. Do not rely on `ALLOW-FROM` as a general solution because browser support is very limited/obsolete.

**Distinguish the target:** `X-Frame-Options`/`frame-ancestors` prevent clickjacking for **embedded documents**; `CORP` governs **resource response** usage in `no-cors` contexts. They are not interchangeable.

### 5.3. Cache Headers

Default security headers may restrict caching for responses where the application has not specified a cache policy. If a controller or resource handler already sets its own `Cache-Control`, measure how the active writer behaves instead of guessing whether the default will overwrite it.

A public font/logo might need:

```http
Cache-Control: public, max-age=3600
```

Whereas user-specific data might need:

```http
Cache-Control: private, no-store
```

**Do not enable public caching for personalized responses** just to improve performance after an upgrade. For responses involving cookies/sessions or per-tenant authorization, analyze the CDN cache key as well.

## 6. HSTS: Differences Usually Come from HTTPS/Proxy, Not the Version

HTTP Strict Transport Security instructs browsers to prefer HTTPS according to the server-provided policy:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Spring Security provides an HSTS writer mechanism in modern versions, but **browsers only accept HSTS over valid HTTPS connections**. When testing locally over HTTP and not seeing HSTS, do not conclude “Spring Security 6 removed HSTS”.

### 6.1. Scenarios to Distinguish

| Scenario | Why might the result differ? | Check |
| --- | --- | --- |
| Local HTTP `http://localhost` | The connection is not HTTPS. | Do not use an HTTP response as evidence that production HSTS is off. |
| Direct HTTPS to the app | The request is usually recognized as secure. | Verify the writer, `max-age`, `includeSubDomains`, and certificate. |
| HTTPS at ingress, HTTP between ingress and app | The app may see an insecure request unless trusted forwarded headers are configured. | Inspect gateway config, forwarded headers, and final response. |
| CDN also emits HSTS | Duplicate headers or differing values across hosts may occur. | Assign a single owner for HSTS and test against the real hostname. |
| Enabling `includeSubDomains`/preload | Affects all subdomains and makes rollback harder. | Inventory all subdomains/HTTPS readiness before approval. |

### 6.2. Do Not “Fix” It with Static HSTS on Every HTTP Response

A `StaticHeadersWriter` that unconditionally writes HSTS can make tests pass in the wrong context. Prefer the HSTS DSL/writer appropriate for your version and verify **real HTTPS** through the proxy. Only enable preload when deployment and operational readiness are satisfied for every affected host.

## 7. `X-XSS-Protection`: A Classic Case of Historical Defaults

Older documentation used to recommend:

```http
X-XSS-Protection: 1; mode=block
```

In modern configurations, you may encounter:

```http
X-XSS-Protection: 0
```

The key reason: **the legacy XSS auditor in certain browsers is obsolete**, is not a reliable modern XSS defense, and in some cases introduced unintended behavior.

### Comparison Principles

- Do not assert an exact patch release milestone from memory; consult the documentation/Javadoc for the **exact version** and measure the response.
- Do not treat changing from `1; mode=block` to `0` as “Spring Security dropped XSS protection”: primary XSS defenses remain **context-aware output encoding**, safe input handling, template rendering, and a designed and tested CSP.
- If a security scanner demands “re-enabling” `X-XSS-Protection: 1`, evaluate target browsers and risks before following an outdated checklist.
- Do not use this header as a substitute for `Content-Security-Policy` or proper handling of untrusted data.

This is why you must **compare the protection goal**, not merely compare old and new header string values.

## 8. CSP, Referrer, Permissions, and COOP/COEP/CORP Cannot Use a One-Size-Fits-All Default

Spring Security can provide header writers or DSLs, but **policy values must follow application requirements**.

### 8.1. CSP Has No Single Safe Allowlist for Every App

For example:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

This can be a starting point for a suitable page, but an application using OAuth popups, inline scripts, workers, CDNs, or third-party iframes must also analyze `script-src`, `connect-src`, `img-src`, `frame-src`, and related directives.

**Do not assume that merely upgrading Spring Security generates a CSP for your application.**

### 8.2. Referrer-Policy

```http
Referrer-Policy: strict-origin-when-cross-origin
```

This limits how much URL information is sent in `Referer` depending on context. The fact that a browser has its own default referrer policy does not mean Spring Security emitted the header. If URLs contain tokens or secrets, **fix the URL design** first rather than placing the entire burden on the header.

### 8.3. Permissions-Policy

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Suitable for pages that do not need those three capabilities, but **it breaks video classroom features** if applied to an ancestor that needs to embed an iframe using the camera/microphone. For permitted iframes, evaluate the origin allowlist, `allow` attribute, HTTPS, and user consent.

### 8.4. COOP, COEP, CORP

A page requiring cross-origin isolation may use:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

CDN resources used with cross-origin `no-cors` may require **on the resource response**:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Do not enable `require-corp` site-wide just because one simulation route needs `SharedArrayBuffer`: legacy SDKs, images, scripts, workers, and iframes may break. `COOP: same-origin` can also break OAuth popup callbacks that depend on `window.opener`. Therefore, **these headers are per-page and per-resource decisions**, not “more protection defaults are always better”.

## 9. CSRF Across Releases: Being Enabled Does Not Mean the Token Flow Is Unchanged

In typical web security configurations, Spring Security **enables CSRF protection** for state-changing HTTP methods. Learners commonly observe:

| HTTP method | Expected safety semantics | Is CSRF usually checked? |
| --- | --- | --- |
| `GET`, `HEAD`, `OPTIONS`, `TRACE` | Considered safe under HTTP semantics; **must not mutate state** | Typically does not require a CSRF token. |
| `POST`, `PUT`, `PATCH`, `DELETE` | Can mutate state | Typically requires a CSRF token when CSRF is enabled. |

**A state-mutating GET is a design flaw**; the fact that the default CSRF matcher skips GET does not make such an endpoint safe.

### 9.1. Things That May Change During Migration

1. **Where tokens are stored:** Servlet has `CsrfTokenRepository` implementations such as session or cookie; Reactive has equivalent token repositories for `WebSession`/cookie.
2. **When tokens are created/read:** some modern releases use **deferred CSRF token loading**, changing when the token is materialized in the session.
3. **Token masking / BREACH mitigation:** newer releases may use a request handler that masks tokens when rendered to HTML, requiring SPA token submission to remain compatible.
4. **Logout:** with CSRF enabled, logout typically requires an appropriate request (for example, POST with a token); do not assume a legacy GET logout still works.
5. **Ignored matchers:** `ignoringRequestMatchers` or equivalent config must be audited to avoid accidentally exempting all of `/api/**`.
6. **Multiple security chains:** CSRF must be checked on the chain matching the actual request; a separate API chain may have different settings.

### 9.2. Form and SPA Examples

A server-rendered form may include a token:

```html
<form action="/profile/email" method="post">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_SERVER">
  <input name="email" type="email">
  <button type="submit">Save</button>
</form>
```

`TOKEN_FROM_SERVER` is only a placeholder, **not a usable real token**. The application must obtain the token via the CSRF repository/request handler and render it safely.

SPAs using cookie-backed tokens typically send a header, but must account for **cases where the cookie holds the raw token while the request handler expects a masked value**, refreshing after login/logout, and how the cookie is read. When upgrading to modern lines, check the **official SPA CSRF guide for the exact version**, rather than just renaming classes and declaring migration complete.

### 9.3. When Can CSRF Be Omitted?

Do not decide based on “this is a REST API”. Evaluate:

- Does the browser automatically attach credentials/cookies/Basic Auth/session to the request?
- Does the API accept only bearer tokens in `Authorization` explicitly attached by JavaScript, or are there other ambient credentials?
- Can endpoints be called from forms or cross-site requests?
- Is there an impact on login/logout/token refresh?

If the authentication architecture truly **does not rely on browser-sent ambient credentials**, you may evaluate exempting CSRF for the appropriate requests/chains. However, that is a **threat-model decision**, not a safe default merely because the API returns JSON.

## 10. Security Context and Session: Important but Easy-to-Miss Changes

Spring Security binds authentication to a `SecurityContext`. However, how the context is saved and restored across requests **depends on the stack, version, and configuration**.

### 10.1. Servlet: Migration Must Verify Context Saving

Some older Spring Security applications relied on base filters **automatically saving the security context** after authentication. In newer releases, `SecurityContextHolderFilter` and **explicit save** semantics may require custom authentication code to **explicitly persist the context via `SecurityContextRepository`**.

Practical impact:

- A custom login filter/endpoint authenticates successfully **within the current request**.
- The next request reverts to anonymous because the context was not saved under the new contract.
- The UI looks as if cookies or CSRF are broken, when the root cause is **security context persistence**.

**Do not copy a 5.x guide on `SecurityContextPersistenceFilter` verbatim into 6.x/7.x without reading the exact migration guide.**

If the project uses standard `formLogin`/`oauth2Login`, Spring Security can handle the required steps; for custom authentication, verify the context save point, session creation policy, and chosen repository.

### 10.2. Session Fixation and Session Concurrency

**Session fixation** protection can be supported by Spring Security using defaults appropriate for Servlet/runtime. However, controls for **concurrent session limits**, session lifetime, cookie flags, remember-me, or invalid-session redirects **should not be assumed to already meet enterprise requirements**.

Verification checklist:

- After login, is the session ID handled against fixation as designed?
- Does logout clear the security context and invalidate the appropriate session/cookies?
- Are concurrent sessions capped according to policy?
- Is `SessionCreationPolicy.STATELESS` applied on the API-token chain while another chain still uses sessions?
- Which layer sets `Secure`, `HttpOnly`, and `SameSite` cookie attributes?
- Are the CSRF token and session updated properly after login/logout?

**`SessionCreationPolicy.STATELESS` is not the default for every Spring Security API.** Neither CORS nor CORP makes a session-backed API stateless.

### 10.3. WebFlux: WebSession and Reactive Security Context

Reactive uses `SecurityWebFilterChain` and components tailored to `ServerWebExchange`/`WebSession`, rather than `HttpServletRequest` or `HttpSession`. If you configure statelessness or a custom `ServerSecurityContextRepository`, verify how authentication is restored across requests and where session state is stored.

Do not port Servlet context-saving instructions to Reactive by merely renaming beans. The two stacks have **different lifecycles, API types, and context storage mechanisms**.

## 11. Authorization Defaults and Differences Between Boot Fallback and Custom Chains

A common point of confusion:

> “I added a `SecurityFilterChain` bean just to configure one header—why did the URLs previously protected by Boot change?”

In typical Spring Boot setups, Boot provides a fallback web security configuration when **no suitable application-defined configuration exists**. Once a developer declares a `SecurityFilterChain` bean, the corresponding auto-configuration can **back off**; authorization responsibility then belongs to the application-defined chain.

### 11.1. Pattern Flawed in Intent

```java
@Bean
SecurityFilterChain headersOnly(HttpSecurity http) throws Exception {
    return http
        .headers(headers -> headers
            .addHeaderWriter(new StaticHeadersWriter(
                "Referrer-Policy", "no-referrer")))
        .build();
}
```

This snippet illustrates a **missing explicit authorization rule**. Do not assume Boot automatically merges the old fallback `anyRequest().authenticated()` rules with your custom bean.

### 11.2. Pattern Explicitly Declaring Authorization

```java
@Bean
SecurityFilterChain appSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/assets/public/**", "/health").permitAll()
            .anyRequest().authenticated())
        .headers(headers -> headers
            .addHeaderWriter(new StaticHeadersWriter(
                "Referrer-Policy", "strict-origin-when-cross-origin")))
        .build();
}
```

This is a Servlet configuration for a sample application; it does not yet define full login/role/CORS/CSRF or business rules. If custom authentication is used, add the corresponding configuration. Always test:

- Anonymous access to `/account` is denied.
- Valid users can access routes matching their roles.
- Public resources are readable while still passing through the security chain to receive headers.
- Requests without a **matching chain** do not accidentally bypass security.

### 11.3. `permitAll` Is Not the Same as `web.ignoring`

In Servlet, `permitAll()` allows a URL within the chain while security filters (including headers, depending on configuration) can still execute. Bypassing paths with `web.ignoring()` typically causes requests **to skip the Spring Security filter chain**, losing header writers and other protections.

Therefore, for public static assets, it is usually better to **use `permitAll` through the chain** rather than excluding them from the security infrastructure entirely, unless there is a clear reason and a verified alternative protection layer.

## 12. HTTP Firewall and Matchers: Changes Can Accidentally Open or Lock URLs

`StrictHttpFirewall` is a key component in Servlet Spring Security infrastructure. It guards against request targets that may be dangerous or interpreted inconsistently across proxies, containers, and frameworks.

Items commonly checked during upgrades:

- URLs with **semicolons/matrix variables**.
- Encoded slashes/backslashes, double slashes, path traversal encoding.
- Unusual or unsupported HTTP methods.
- Header names/values or hostnames disallowed under current rules.
- Path normalization at the proxy versus matchers in Spring Security.
- URL canonicalization before selecting authorization rules.

**Do not disable `StrictHttpFirewall` or widen allowlists broadly just to make legacy routes work again.** First inspect:

1. Is the client generating non-standard URLs?
2. Is a proxy/gateway rewriting paths in a way that changes meaning?
3. Can the route be safely normalized by design?
4. Do the firewall and matchers interpret the protected path identically?

### Matcher Transition During Migration

In legacy code:

```java
// Historical style example; do not use verbatim for 6+/7+ codebases.
.antMatchers("/admin/**").hasRole("ADMIN")
```

In modern style:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated())
```

`requestMatchers` may select implementations depending on stack, version, classpath, and configuration. **Do not assume every pattern has identical semantics to legacy Ant matchers**, especially regarding URL-encoded characters, servlet paths, trailing slashes, and framework path-matching changes.

Include both **positive and negative** tests:

| Request | Expectation |
| --- | --- |
| `GET /admin/users` with ADMIN role | Permitted by authorization if the resource exists. |
| `GET /admin/users` with regular user | Denied. |
| `GET /administrator` with regular user | Does not accidentally match a broad public rule. |
| Unusual URL-encoded/semicolon paths | Blocked by firewall or handled explicitly by policy. |
| Path rewritten by gateway | Matcher aligns with the actual route Spring receives. |

## 13. CORS: There Is No “Open All Origins Default” to Restore After Upgrade

**CORS is a browser control for cross-origin requests**, not a feature automatically enabled under the label “REST API”. Spring Security integrates CORS with MVC/WebFlux configurations or a designated source, and should never be assumed to allow all origins.

Example preflight request:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://dashboard.partner.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

A valid response, depending on policy, permits that origin and method/header. If `OPTIONS` triggers an authentication challenge before CORS runs, the browser may block the actual request.

### 13.1. CORS Configuration Must Match the Stack

**Servlet** typically uses:

```java
org.springframework.web.cors.UrlBasedCorsConfigurationSource
org.springframework.web.cors.CorsConfigurationSource
```

**Reactive/WebFlux** uses:

```java
org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
org.springframework.web.cors.reactive.CorsConfigurationSource
```

Do not move a Servlet CORS source bean into reactive code expecting identical behavior.

### 13.2. Do Not Fix Session-Backed APIs with Wildcard ACAO

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

This is not an acceptable response for credentialed CORS requests under browser rules. If a workflow uses cross-origin credentials, configure an explicit origin allowlist, appropriate `Access-Control-Allow-Credentials`, `SameSite`/`Secure` cookies, CSRF, and authorization.

**CORS does not replace authentication**: a direct HTTP client can still send requests outside browser CORS restrictions. Data protection must be enforced on the server.

### 13.3. Also Test the Absence of ACAO

Sometimes the correct baseline is that `Access-Control-Allow-Origin` is **absent** for unlisted origins. Do not assert only that allowed origins succeed; assert that disallowed origins **receive no CORS grant** from the processor.

## 14. Distinguishing Servlet and Reactive Defaults

Both stacks belong to Spring Security, yet do not share the same configuration code or runtime classes:

| Aspect | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Header writer | `HeaderWriter`, `StaticHeadersWriter` | `ServerHttpHeadersWriter`, `StaticServerHttpHeadersWriter` |
| CSRF repository | `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| Authentication/security context | Servlet filters, configured `SecurityContextRepository` | Reactive security web filters, `ServerSecurityContextRepository` |
| Underlying session | `HttpSession` if the app uses sessions | `WebSession` and corresponding reactive mechanisms |
| CORS source | Servlet/MVC package | Reactive/WebFlux package |
| HTTP testing | `MockMvc` | `WebTestClient` |

**Do not assume that because Servlet has a particular DSL or header writer, WebFlux shares the exact same name and constructor in the corresponding version.** When encountering a compile error, read the version-specific Javadoc and select the appropriate API or general writer.

### Reactive Does Not Automatically Mean Stateless

WebFlux can use `WebSession` to persist the security context. A truly stateless API requires explicitly designing the authentication/security context repository, session behavior, and CSRF threat model. Do not slap on the “Reactive” label and assume cookies/sessions no longer exist.

## 15. Building a “Security Baseline Snapshot” Before Migration

A reliable migration requires **pre-change evidence**. Consider capturing a baseline on a fixed staging/test environment using real requests:

| ID | Scenario | Response data to save | Protection requirement |
| --- | --- | --- | --- |
| H-01 | GET `/login` HTTP | Status/redirect and headers | Do not infer HSTS from HTTP. |
| H-02 | GET `/login` HTTPS | Header list and cookies | `nosniff`, XFO, HSTS per policy. |
| H-03 | GET `/account` anonymous | Status + headers | Receives no private data. |
| H-04 | GET `/account` authenticated | Headers + cache | Correct role, private caching. |
| C-01 | POST `/profile/email` without CSRF | Status, body, side effect | Denied, no state mutation. |
| C-02 | POST `/profile/email` with CSRF | Status, side effect | Succeeds for authorized user. |
| O-01 | OPTIONS `/api/public/catalog` from allowed origin | ACAO/preflight | Correct CORS for origin. |
| O-02 | OPTIONS from non-allowlisted origin | Status/ACAO | No CORS grant issued. |
| S-01 | Login → GET private route | Session/context | Auth persists properly; no fixation. |
| S-02 | Logout → GET private route | Session/context | No longer authorized after logout. |
| F-01 | Suspicious URL-encoded/semicolon path | Firewall response | Does not bypass matchers. |
| B-01 | Same/cross-origin iframe | Browser XFO/CSP | Embeds only when policy permits. |
| B-02 | OAuth popup | Browser COOP/opener | Callback completes or falls back safely. |
| B-03 | CDN resource under COEP | Browser CORP/CORS | Only explicitly shared resources load. |

Beyond HTTP status, record the **exact resolved dependency versions**, stack type, active profile, security chain, real URL, TLS/proxy path, and browser engine/version. Never store real sessions, tokens, or passwords in baseline artifacts.

### Snapshot Data Template

```yaml
environment: staging
stack: servlet
springSecurityVersion: "<actual-resolved-version>"
springBootVersion: "<actual-resolved-version>"
request:
  method: GET
  path: /account
  scheme: https
  authenticated: true
response:
  status: 200
  xContentTypeOptions: nosniff
  xFrameOptions: DENY
  strictTransportSecurity: "<captured-from-response>"
  contentSecurityPolicy: "<captured-or-absent>"
notes:
  - "Verify final response through proxy"
  - "Do not store real cookies/Authorization/tokens"
```

**This template is a suggested structure**, not measurements from a live system. Fields must be populated from an actual environment.

## 16. Servlet: Intentional Protection Config Instead of Guessing

The following example uses the modern `SecurityFilterChain` API. It **explicitly declares access rules** and adds `Referrer-Policy` for the application. Other default headers remain active per version/configuration and are **not** disabled.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class ServletHttpProtectionConfig {

    @Bean
    SecurityFilterChain app(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/assets/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.HEAD, "/assets/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

**Completeness note:** the snippet above is only a *security baseline illustration*; it does not yet implement `formLogin`, `oauth2Login`, API tokens, role/tenant authorization, custom CORS, CSP, or production session settings. When a project declares its own chain, **do not assume Boot still creates a separate fallback authorization rule**.

### 16.1. Do Not Disable Default Headers for One Specific Issue

```java
// Anti-pattern: disabling all header writers just to fix an iframe/CDN issue.
http.headers(headers -> headers.disable());
```

This can strip `nosniff`, XFO, HSTS, and other defenses. Instead:

- Need a same-origin iframe? Adjust **XFO/CSP specifically on the embedded page's response**.
- Need cross-origin CDN assets? Check **CORP/CORS on the asset response itself** and COEP/CSP on the page.
- Need OAuth popups? Adjust **COOP on the opener page** or change the flow.
- Need CORS? Use the **CORS processor**, not just a static ACAO header.

### 16.2. Explicit CSRF Is Not Always Needed Just to “Re-Enable” It

When creating a chain, CSRF protection is typically enabled by default. You do not have to add `.csrf(...)` merely to “turn it back on” in every example. More importantly, **verify the request matchers, token repository, and how the SPA/HTML actually sends the token** after migration.

## 17. Reactive/WebFlux: Equivalent Pattern, Not an API Copy

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHttpProtectionConfig {

    @Bean
    SecurityWebFilterChain app(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/assets/public/**")
                    .permitAll()
                .pathMatchers(HttpMethod.HEAD, "/assets/public/**")
                    .permitAll()
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

Key differences:

1. `HttpSecurity`/`SecurityFilterChain` (Servlet) → `ServerHttpSecurity`/`SecurityWebFilterChain` (Reactive).
2. `StaticHeadersWriter` → `StaticServerHttpHeadersWriter`.
3. `authorizeHttpRequests` → `authorizeExchange`.
4. `requestMatchers` → `pathMatchers` per the appropriate reactive DSL.
5. WebFlux has its own `WebSession` lifecycle and token repositories; custom Servlet filters cannot be ported verbatim.

When using a different Spring Security version, verify **DSL signatures on the resolved version**, especially methods deprecated in previous releases. Do not use this snippet to conclude that WebFlux is stateless by default.

## 18. MockMvc: Verifying Response Headers Before and After Migration

Create tests running against the **same fixture/endpoint** in both old and new versions. For Servlet, `MockMvc` can assert:

```java
mockMvc.perform(get("/account").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"))
    .andExpect(header().string(
        "X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Referrer-Policy",
        "strict-origin-when-cross-origin"));
```

This is an **illustrative test body**. It requires a controller returning `200`, the security test dependency, a `MockMvc` fixture, and static imports `get`, `user`, `status`, and `header`. If a system intentionally uses `SAMEORIGIN` instead of `DENY` on a route, assertions must reflect the **approved policy** rather than forcing a single value across every page.

### 18.1. HSTS on Secure Requests

```java
mockMvc.perform(
        get("/account")
            .secure(true)
            .with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

Testing HSTS on a request marked secure only shows the writer runs in the **MockMvc context**; production must also verify real HTTPS, proxy headers, and the final hostname.

### 18.2. Verifying Intentional Absence

If the application has not enabled COEP site-wide:

```java
mockMvc.perform(get("/account").with(user("learner")))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));
```

This is not a universal security requirement: if a route **genuinely needs isolation**, COEP may have to be present. The goal is to ensure **no strict new header inadvertently appears after migration on routes that should not have it**.

### 18.3. Testing for Duplicate Headers

```java
MvcResult result = mockMvc.perform(
        get("/account").with(user("learner")))
    .andReturn();

List<String> values = result.getResponse()
    .getHeaders("X-Frame-Options");

assertThat(values).containsExactly("DENY");
```

The snippet above requires importing `MvcResult`, `List`, and an assertion library. MockMvc **cannot see ingress/CDN layers**; if a proxy appends another XFO or COOP header, inspect the response through the staging/production domain.

## 19. Test CSRF, Authorization, and Login Instead of Only Headers

A migration can preserve every response header while changing **effective access control**.

### 19.1. Servlet: POST Without a CSRF Token Must Be Rejected

Assume there is a POST endpoint updating email, and the test fixture grants access to `learner`:

```java
mockMvc.perform(post("/profile/email")
        .with(user("learner"))
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());
```

This is the expectation when CSRF is enabled and no token is supplied, assuming the relevant security filters apply and the route/handler matches. Beyond status, assert that **the email data was not modified**.

### 19.2. Servlet: With a Token It Passes CSRF, Still Must Pass Authorization

```java
mockMvc.perform(post("/profile/email")
        .with(user("learner"))
        .with(csrf())
        .param("email", "new@example.test"))
    .andExpect(status().is2xxSuccessful());
```

`csrf()` is a `spring-security-test` helper. A `2xx` result applies only to the illustrative controller fixture; real applications may return `302` or another success status. **Having a CSRF token does not mean a user is authorized to update someone else's account.**

### 19.3. Negative Authorization Testing

```java
mockMvc.perform(get("/admin/users")
        .with(user("learner")))
    .andExpect(status().isForbidden());
```

This assertion is only valid when the security configuration defines admin role/authority rules and the `learner` fixture lacks them. If the application has not defined such a rule, **the test catches a configuration gap that must be fixed**, rather than automatically passing just because the URL contains “admin”.

### 19.4. Why Test Across Login and Logout?

With custom authentication:

- Login succeeds in request A.
- Request B to a private resource must still carry the expected principal per contract.
- After logout, request C must no longer have access.
- Session ID and CSRF tokens change or rotate according to policy instead of retaining stale state indefinitely.

**SecurityContext persistence, session fixation, and CSRF token lifecycle** are areas highly susceptible to framework upgrades even when response headers stay unchanged.

## 20. WebTestClient: Testing Parity for Reactive

With `spring-security-test` and WebFlux:

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff")
    .expectHeader().valueEquals(
        "X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Referrer-Policy",
        "strict-origin-when-cross-origin");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`.

### 20.1. Reactive CSRF

```java
webTestClient.mutateWith(mockUser("learner"))
    .post().uri("/profile/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();
```

When CSRF is enabled, a POST missing a token can be rejected per configuration; the test fixture needs a matching endpoint and active chain.

```java
webTestClient.mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/profile/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` for Reactive tests can be imported from `SecurityMockServerConfigurers`. The fixture handler may accept form data or JSON as defined; in this example **the body and content type must match the handler in the test project**. The goal is to verify the token flow, not define a production email-update API.

### 20.2. Verifying WebSession

After a real login in an integration test, send a second request with the same client's cookies/session. If authentication is lost on the follow-up request, inspect `ServerSecurityContextRepository`, `WebSession`, and custom login web filters before changing CORS or COEP.

## 21. Browser Tests: Differences MockMvc/WebTestClient Cannot Measure

An HTTP test suite can PASS while browsers still fail due to **client-side policies or cross-origin dependencies**:

| Scenario | What HTTP tests tell you | What browser tests must prove |
| --- | --- | --- |
| `X-Frame-Options` and `frame-ancestors` | Header is present on the embedded document response. | Same/cross-origin iframes render or are blocked per policy. |
| CORS API | ACAO/preflight responses from the server. | Can `fetch` read JSON from a valid origin? Are other origins denied? |
| COOP popup | COOP on opener/popup. | Do `window.opener` and OAuth callbacks actually work? |
| COEP/CORP CDN | Headers on HTML and assets. | Do `no-cors` images/scripts load or get blocked for the intended reason? |
| Referrer-Policy | Header in HTML. | Does the `Referer` header on navigations/resource loads obey policy? |
| Session/cookie | `Set-Cookie` and context behavior in the test server. | Do cookies under `SameSite`/`Secure`/tracking rules work across redirects/iframes? |

### 21.1. Do Not Treat HTTP 200 as Proof That a Resource Is Usable

A browser may receive `HTTP 200` for a CDN image yet block using it due to COEP/CORP/CORS/CSP. When writing E2E tests:

1. Confirm the URL returns a **valid PNG/script/MIME type**.
2. Record actual response headers, including after redirects.
3. Check Console/Network to identify the blocking mechanism.
4. Include a positive case: the same resource **loads successfully** when policy permits.
5. Include a negative case: an invalid origin or policy is properly blocked.

If an image fails to display because of `404`, that is not a PASS for CORP.

### 21.2. Do Not Equate Playwright WebKit with Every Safari Version

An appropriate matrix may include Chromium, Firefox, WebKit, and real Safari/device testing if the product commits to supporting it. Record the exact browser binary/version. Differences in credentialless COEP, permissions, and third-party cookies can depend on engine, OS, and context.

### 21.3. Do Not Let the Browser Decide Authorization

`Permissions-Policy`, `COOP`, and `CORP` are defense in depth, not ACLs. For private APIs, even if the browser rejects a cross-origin `fetch`, the backend must still return `401/403` to unauthorized actors and never expose data via direct URLs.

## 22. Phased Upgrade Process

A controlled migration plan includes these steps:

1. **Lock dependencies:** exact Spring Boot/Security/Framework versions, Java, Servlet/Reactive stack, and security module versions.
2. **Capture old baseline:** header sets over HTTP/HTTPS, GET/POST/OPTIONS, anonymous/authenticated, redirects/errors/static assets.
3. **Inventory legacy config:** adapters/XML, matchers, `web.ignoring`, CSRF exclusions, header customizations, session repositories, custom filters, proxies.
4. **Migrate APIs incrementally:** component-based config, Jakarta migration where needed, remove deprecated/removed APIs, preserve **equivalent protection behavior**.
5. **Update token/login flows:** CSRF masking/deferred loading, SPA cookie tokens, explicit `SecurityContext` saving, logout/session handling.
6. **Run unit/integration tests:** authorization, CSRF, CORS, headers, HSTS secure requests, firewall, and persistence.
7. **Run browser regressions:** framing, popups, CDNs, APIs, cookies, sessions, and isolated pages.
8. **Compare snapshots:** which differences are intentional, which are regressions, and who approves?
9. **Verify through proxy/CDN:** TLS forwarding, path rewrites, duplicate headers, caching, status codes/redirects.
10. **Canary/rollout/rollback:** monitor per-route metrics and maintain the ability to roll back to a safe config for the affected functional area.

### Change Map Should Have an Owner

```text
Change ID:
  oldVersion → newVersion:
  stack: Servlet | Reactive
  route/category:
  old behavior + evidence:
  new behavior + evidence:
  threat-model impact:
  reason intentional/regression:
  owner:
  required tests:
  rollback:
```

Do not treat passing compilation and unit compile checks as the sole condition for deploying security-default changes.

## 23. Anti-Patterns When Comparing Defaults

### “Upgrading to a Newer Version Automatically Makes Everything More Secure”

False. Dependencies may be newer while a custom chain dropped authorization, `web.ignoring` stripped headers, or a proxy emitted an unintended policy. **Measure actual behavior** rather than trusting version numbers.

### “To Match the Old Version, Re-Enable `X-XSS-Protection: 1; mode=block`”

Unjustified without evaluating target browsers and current documentation. The legacy XSS auditor does not replace output encoding/CSP and may no longer be helpful.

### “No HSTS in Local HTTP Means Spring Removed It”

Wrong context. Measure HTTPS/secure requests and the final response through the proxy; HSTS cannot be verified via plain HTTP GET.

### “Switching `antMatchers` to `requestMatchers` Is All That Is Needed”

You must test pattern semantics, firewall behavior, servlet paths, and matcher ordering. An unintentionally `permitAll` route is a far more severe regression than a compile error.

### “The API Is REST So Disable All CSRF”

The label REST says nothing about credentials. If the browser automatically sends session cookies or Basic Auth, CSRF may still apply. Disable only according to an explicit threat model and tests.

### “Enable Wildcard CORS to Clear Preflight Errors”

Unsuitable for private/credentialed APIs. CORS requires an origin allowlist, proper preflight, credentials/`Vary`, and authorization.

### “Keep Static Assets Outside Spring Security for Performance”

`web.ignoring` can also drop header writers for static content. If the CDN/proxy does not supply equivalent headers, resources lack expected protections. Prefer `permitAll` through the chain where appropriate.

### “Custom Login Reported Success So the Session Must Be Saved”

Not necessarily in versions using explicit security context saving. Always test the subsequent request and logout, not just the initial authentication request.

### “Enable COEP/CORP on Every Response for a High Security Score”

This can break iframes/OAuth/CDNs or expose private data to embedding. Choose COEP for documents needing isolation, CORP per public/private resource, and CORS per API request mode.

## 24. Case-Study Exercises

**Case A — Comparing default headers.** A 5.x application returns `X-Frame-Options: DENY`, `X-XSS-Protection: 1; mode=block`, and `nosniff`; after upgrading to 6.x/7.x the XSS header has a different value. How do you prove whether this is an intentional default change or a regression?

**Case B — HTTPS/HSTS.** In MockMvc, `GET /account` over HTTP shows no HSTS. The production gateway terminates TLS before Spring. Describe the secure-request test and forwarded-headers/proxy checks.

**Case C — CSRF and SPA.** Form POSTs in the old version read the token from a cookie and now return `403` after migration. List the changes in deferred token loading, masking, request handlers, and token lifecycle to check before relaxing CSRF.

**Case D — Boot fallback.** Previously, the Boot app protected every request without any declared chain. A developer adds a `SecurityFilterChain` just to set `Referrer-Policy`. Why must authorization be revisited, and which routes should be tested?

**Case E — Custom login.** Users log in successfully, yet refreshing the page turns them anonymous. Distinguish a session cookie bug from a `SecurityContext` persistence bug during migration and propose a two-request test.

**Case F — CORS preflight.** A valid `OPTIONS` request redirects to `/login`. What do you inspect in the CORS processor, matchers, security chain, origin, and cookies? Why not simply add ACAO `*`?

**Case G — Matchers.** An `/admin/**` route previously used `antMatchers`. After upgrading, paths with semicolons or encoded slashes are handled differently by the gateway. State the negative test cases needed and why you must not disable the firewall wholesale.

**Case H — WebFlux.** A team copied `StaticHeadersWriter`, `HttpSecurity`, and `HttpSession` from Servlet to WebFlux. Correct the component mapping and point out the corresponding tests.

**Case I — CDN.** MockMvc passes for `COEP: require-corp` on HTML, yet cross-origin CDN images are still blocked in the browser. Why is this not necessarily a Spring Security default bug? Which layer needs fixing?

**Case J — Accepting changes.** Two snapshots have the exact same response header list, yet after upgrading `/api/me` returns data to an unauthorized user. Assign the priority level and explain why header parity does not prove security parity.

### Solution Hints

- **A:** lock exact patch versions, check docs/default writers, snapshot the same request, treat `X-XSS-Protection` as legacy, and test output encoding/CSP.
- **B:** use `secure(true)` in MockMvc, real HTTPS through the gateway, verify proxy forwarding and final host; do not emit static HSTS over HTTP to make a test pass.
- **C:** inspect how the token is exposed, masked vs. raw, cookie repository, request handler, and post-login/logout behavior; do not disable CSRF arbitrarily.
- **D:** a user-defined chain can cause Boot auto-configuration to back off; declare `anyRequest().authenticated()` and test anonymous/private/public routes.
- **E:** test login → subsequent request → logout, the security context repository, and cookie/session policy; check explicit saving for custom authentication.
- **F:** CORS must handle preflight appropriately before authentication; configure origin/method/header allowlists, `Vary`, credentials, and server authorization.
- **G:** test traversal/semicolons/encoding, matcher semantics, and proxy rewrites; keep `StrictHttpFirewall` enabled unless controlled exceptions are justified.
- **H:** use `ServerHttpSecurity`, `SecurityWebFilterChain`, `ServerHttpHeadersWriter`, `ServerSecurityContextRepository`, and `WebTestClient`.
- **I:** COEP on the **page** differs from CORP/CORS on the **resource response**; check request mode and final CDN responses.
- **J:** this is a critical authorization bug with release-blocker priority; inspect rules/chains/controllers and roll back if needed; headers do not replace ACLs.

## 25. Migration Acceptance Checklist

| Category | PASS Criteria |
| --- | --- |
| **Dependency** | Exact resolved Spring Security version, stack, matching Boot/Framework versions, and appropriate API migration guide are documented. |
| **Authorization** | No unintended `permitAll` routes; every request is protected by the right chain and rules. |
| **CSRF** | Unsafe requests requiring a token are blocked when missing; valid requests succeed; SPA/forms/logout are verified. |
| **Security context** | Login, subsequent requests, session fixation, logout, and custom authentication behave per contract. |
| **Default headers** | `nosniff`, XFO, cache headers, and HSTS under proper conditions; `X-XSS-Protection` evaluated for version/browser. |
| **CSP/COOP/COEP/CORP** | Applied only to routes/resources that need them; iframes, CDNs, and popups are neither over-exposed nor wrongly broken. |
| **CORS** | Valid origins permitted, others rejected; preflight/credentials/caching behave properly. |
| **Firewall & matchers** | Path encoding, semicolons, traversal, HTTP methods, and gateway rewrites cannot bypass authorization. |
| **Servlet/Reactive** | Writers/repositories/tests match the stack; `HttpSession` and `WebSession` are not mixed. |
| **HTTP & browser tests** | Positive/negative cases verified against final responses; `404` is never treated as proof of policy blocking. |
| **Proxy/CDN/TLS** | HTTPS HSTS, duplicate headers, caching, redirects, and static resources are verified. |
| **Operational** | Owner, changelog, canary, regression metrics, and narrow rollback plan are in place. |

## 26. Summary

**Comparing protection defaults across Spring Security versions must rely on verifiable behavior, not just version numbers or class names.** Several mechanisms follow stable default directions—such as CSRF, `nosniff`, XFO, HTTPS-conditioned HSTS, and cache protection—yet **exact values and execution details** vary by release line/patch, stack, and configuration. Policies such as CSP, Permissions-Policy, Referrer-Policy, COOP, COEP, and CORP **require explicit business decisions** and cannot simply be tightened globally by default.

Transitions requiring special attention include **`WebSecurityConfigurerAdapter` to `SecurityFilterChain`**, matchers/authorization, **deferred CSRF tokens and masking** on frontends, **security context persistence** in custom authentication, CORS preflight, and differences between Servlet and WebFlux.

An effective workflow is: **lock actual versions → capture HTTP/browser baseline → separate defaults vs. customizations vs. proxy → migrate APIs while preserving the security contract → test CSRF/authorization/session/headers → verify through gateway/CDN → roll out with controlled rollback**.

Never trade away authentication, authorization, CSRF, or session protection solely to restore legacy UI behavior.

### Version-Accurate Reference Documentation

- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers list, HSTS, and customization.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring security headers in WebFlux.
- [Spring Security — CSRF (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repositories, request handlers, SPA integration, and CSRF protection.
- [Spring Security — CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF for `ServerWebExchange`.
- [Spring Security — Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain, security context, and request processing.
- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): migration guide across Spring Security lines; select your exact target version.
- [Spring Security — CORS (Servlet)](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS integration and preflight handling.
- [Spring Security — CORS (Reactive)](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS integration in WebFlux.
- [Spring Security — API docs](https://docs.spring.io/spring-security/site/docs/current/api/): look up `HeaderWriter`, `SecurityFilterChain`, and DSLs; select Javadoc for your exact version when needed.
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HTTPS requirements and HSTS directives.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): selecting CSP per resource type and context.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser rules, preflight, and credentials.
