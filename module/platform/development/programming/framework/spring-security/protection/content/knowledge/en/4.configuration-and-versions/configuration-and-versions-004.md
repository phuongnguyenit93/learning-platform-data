# Verifying CSRF and Header Defaults on Your Active Version

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Verifying which CSRF policy and HTTP security response headers actually take effect in Spring Security for **Servlet (Spring MVC)** and **Reactive (WebFlux)**; combined with testing browser scenarios, sessions, proxies, and related HTTP firewall/CORS issues.  
> **Documentation benchmark:** 2026-11-26. Examples use the Lambda DSL common in Spring Security 6.5/7.x; always check the documentation for the **exact resolved line** instead of assuming defaults are identical across every version.

## 1. The problem: Which "Spring Security default" are we talking about?

A team upgrades Spring Boot, runs tests, and observes:

- `POST /orders` returns **403** even though the user is logged in.
- The SPA frontend can no longer send the CSRF token after login/logout.
- `GET /public/logo.svg` is missing `X-Content-Type-Options`.
- The HTTPS system behind a reverse proxy does not show `Strict-Transport-Security`.
- A security scan flags a missing `Content-Security-Policy`, though the team thought Spring Security would emit it automatically.

These symptoms cannot be explained simply by saying "Spring Security turns on protection by default." The final outcome depends simultaneously on:

1. **Resolved versions:** Spring Security, Spring Framework, Spring Boot, Security modules, and patches actually running.
2. **Web stack:** Servlet uses `HttpSecurity`/`SecurityFilterChain`; Reactive uses `ServerHttpSecurity`/`SecurityWebFilterChain`.
3. **Application configuration:** how many filter chains exist, which chain matches the URL, and whether `csrf.disable()`, `headers.disable()`, custom request matchers, or `web.ignoring()` are present.
4. **Nature of the HTTP request:** method, origin, cookie/session, HTTPS, proxy, path, authentication, and authorization.
5. **Who writes the final headers:** Spring Security, controller, Servlet container, reverse proxy, CDN, or hosting platform.

Therefore, **documented defaults** are a starting hypothesis; **dependency graph + chain config + integration tests + real public responses** are what prove what the application actually protects.

### Learning objectives

After this lesson, you can determine the actual resolved version, list CSRF and header expectations by stack, run tests with and without tokens across HTTP methods, measure response headers under HTTP/HTTPS, compare pre- and post-upgrade behavior, and diagnose cases where defaults are altered by configuration or proxies.

## 2. First step: determine the exact version and request path

When using **Spring Boot**, the Spring Security version is usually managed by the **BOM** matching the Boot line. However, a property override, direct dependency, Gradle resolution rule, or another BOM can make the actual runtime version differ from the expected Boot version.

**Maven:**

```bash
# Run in a project with Maven Wrapper
./mvnw dependency:tree -Dincludes=org.springframework.security
./mvnw dependency:tree -Dincludes=org.springframework
./mvnw help:effective-pom
```

**Gradle:**

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-security-config --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath
```

On Windows, use `mvnw.cmd`/`gradlew.bat`. In Maven, `-Dincludes` filters by groupId, so you can narrow down to specific artifacts when output is large. In WebFlux, still verify `spring-security-web`/`spring-security-config` and related modules; the Reactor/WebFlux versions must belong to the same Framework generation managed by Boot.

**Record into a verification sheet before changing any configuration:**

| Item | Value to record |
| --- | --- |
| JDK, Spring Boot | Java runtime, Boot/BOM version, Spring Framework |
| Spring Security | `spring-security-core`, `-web`, `-config`, `-test`, and OAuth2 modules if used |
| App type | Servlet / MVC / WAR or Reactive / WebFlux |
| Chains | List of `SecurityFilterChain` or `SecurityWebFilterChain`, `@Order`, and matchers |
| CSRF | Enabled/disabled, repository, handler, ignoring matchers, how client receives/sends tokens |
| Headers | Headers managed by Spring Security, custom writers, headers from proxy/CDN |
| Protocol | HTTP or HTTPS access; where TLS terminates; forwarded header handling |
| Client | Browser form, cookie-based SPA, bearer-token API, mobile, or webhook |

To find the exact documentation, use **versioned URLs** in the [Spring Security Reference](https://docs.spring.io/spring-security/reference/index.html), such as branch `6.5` or `7.2`. The unversioned `/reference/` page is not pinned to a release number, so its content may change after your application was released.

### Verify which filter chain is actually running

```text
Browser / API client
       |
       v
Ingress, CDN, TLS proxy
       |
       v
Spring Security picks the first chain matching the request
       |
       +---- Servlet: FilterChainProxy -> SecurityFilterChain
       |
       +---- Reactive: WebFilterChainProxy -> SecurityWebFilterChain
       |
       v
CSRF / authentication / authorization / headers / ...
       |
       v
Handler / controller
       |
       v
Response may still be modified by proxy/CDN
```

A chain bean with `securityMatcher("/api/**")` does not protect `/admin/**`; `anyRequest()` applies **only inside the matched chain**. If no chain matches a URL, Spring Security filters do not process that URL. If Servlet uses `web.ignoring()`, requests also bypass the Spring Security filter chain; this differs from `permitAll()` (where requests still pass through the chain and are permitted access).

## 3. Default CSRF: which requests does Spring Security protect?

**Cross-Site Request Forgery (CSRF)** occurs when an unintended website causes a browser to send a state-changing request to a system where the user is logged in, abusing automatically attached credentials such as session cookies. A CSRF token is extra proof distinguishing an intentional, legitimate request from one triggered in another context.

In standard web configurations, **CSRF is enabled by default** in both Servlet and WebFlux. By default, Spring Security checks HTTP methods that are not considered safe.

| HTTP method | Default CSRF evaluation | Reason |
| --- | --- | --- |
| `GET` | Usually does not require token | GET by design must be read-only |
| `HEAD` | Usually does not require token | Similar to GET without a body |
| `OPTIONS` | Usually does not require token | Used for capability queries / preflight |
| `TRACE` | Usually does not require token | Included in the safe methods of the default CSRF matcher; evaluate policy for TRACE separately |
| `POST` | **Requires token** | Can mutate state |
| `PUT` | **Requires token** | Can modify/replace resources |
| `PATCH` | **Requires token** | Can partially update resources |
| `DELETE` | **Requires token** | Can delete resources |

Other methods may also be checked because they are outside the safe set. This default assumes the application respects **proper HTTP method semantics**. If `GET /transfer?amount=...` mutates data, "GET doesn't need a token" does not make the endpoint safe: fix the endpoint to use a state-changing method and add proper controls.

### 3.1. Distinguishing CSRF from other mechanisms

- **Authentication** verifies who is sending the request.
- **Authorization** verifies what the user is permitted to do.
- **CSRF** defends against requests triggered externally that still carry the user's valid credentials.
- **CORS** instructs the browser when another origin may read/send requests under cross-origin rules; CORS does not replace CSRF.
- **HTTP firewall** screens requests with abnormal structures/paths before or around request matching.
- **Security headers** instruct the browser how to protect response resources; they do not replace CSRF token validation.

Consequently, a POST request with a valid user can still receive `403 Forbidden` if the token is missing. A POST with a valid CSRF token can still receive 403 because the user lacks permissions. Read the **cause from logs/tests** before modifying configuration.

### 3.2. Default repository does not mean a default `XSRF-TOKEN` cookie

| Component | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Processing filter | `CsrfFilter` | `CsrfWebFilter` |
| Default repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Expected token storage | `HttpSession` | `WebSession` |
| Optional cookie repository | `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| Typical token header | `X-CSRF-TOKEN`, or `X-XSRF-TOKEN` when using cookie repository | Similar, depending on repository/handler |
| Common form parameter | `_csrf` | `_csrf` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |

**Common misconception:** Spring Security does not automatically return `X-CSRF-TOKEN` in **response headers** on every GET. It is normally a **request header** the client must send on POST/PUT/PATCH/DELETE. If JavaScript needs the token, the application must integrate via forms/templates, a cookie repository, or an appropriate token endpoint.

With the default session-based repository, not seeing an `XSRF-TOKEN` cookie is **normal**. Conversely, seeing an `XSRF-TOKEN` cookie does not prove the endpoint enforces token validation; actually test requests with missing/invalid tokens.

### 3.3. Key differences when moving from Security 5 → 6+

According to the Spring Security 6 migration guide for **Servlet**:

1. **Deferred CSRF token:** tokens are loaded only when actually needed rather than forcing session reads on every request.
2. **BREACH protection:** presented token values include per-request randomness; by default `XorCsrfTokenRequestAttributeHandler` processes tokens.
3. **Note for SPAs:** JavaScript reads the raw token from the cookie, whereas the default handler may expect the XOR-masked form; configure SPA integration according to your exact version.
4. **Login/logout:** old tokens may be rotated/cleared; the SPA must obtain the new token before the next state-changing request.

In **Reactive**, `XorServerCsrfTokenRequestAttributeHandler` became the default in Security 6.0, replacing 5.8's `ServerCsrfTokenRequestAttributeHandler`. WebFlux uses `WebSession`, so do not copy Servlet repositories/handlers directly into Reactive.

**Do not directly compare token strings across two renders** and conclude the session changed: randomized masking produces different strings on each request even though the underlying token still matches. Test whether the token **sent by the client** is accepted by the server.

### 3.4. Login/logout and sessions

CSRF also applies to **login** and **logout** in standard Spring Security flows. With CSRF enabled by default, logging out via POST is the safer pattern: forcing a user to log out via a GET from an external website can become a logout CSRF issue. Also check expired session cookies, session fixation, and old vs. new tokens after login/logout.

For apps using bearer tokens in an `Authorization` header explicitly attached by JavaScript/native clients, the team may adjust CSRF per threat model. However, if the same API also accepts cookies automatically sent by browsers, calling it "REST" or "stateless" does not make CSRF vanish. HTTP Basic in some browsers also behaves as a credential that may be re-sent automatically and must be evaluated accordingly.

## 4. Default headers: reference table and what is NOT automatic

For a response that actually traverses a Spring Security chain, modern documentation lists the following **reference values**:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
Strict-Transport-Security: max-age=31536000 ; includeSubDomains
```

**The HSTS line above only applies when the request is recognized as HTTPS.** This is a **documentation baseline** for comparison, not a guarantee that every response in the system literally contains every single line identically: controllers, Spring MVC/WebFlux, resource handlers, proxies, custom header writers, or chain selection can change the output. Header ordering, whitespace, and casing may vary without changing semantics.

| Header | Reference default through chain | Meaning and how to verify |
| --- | --- | --- |
| `Cache-Control` | `no-cache, no-store, max-age=0, must-revalidate` | Reduces caching of sensitive content; may be intentionally overridden by the app for static assets |
| `Pragma`, `Expires` | `no-cache` and `0` | Legacy cache-control compatibility for older clients |
| `X-Content-Type-Options` | `nosniff` | Tells browsers not to MIME-sniff content types; still set an accurate `Content-Type` |
| `X-Frame-Options` | `DENY` | Mitigates clickjacking via iframes; `SAMEORIGIN` is an intentional customization |
| `X-XSS-Protection` | `0` in modern lines | Disables legacy XSS auditor; **does not** disable XSS defenses. Legacy 5.x lines used `1; mode=block` |
| `Strict-Transport-Security` | Typically `max-age=31536000; includeSubDomains` **HTTPS only** | Instructs browsers to remember HTTPS-only policy; verify HTTPS and reverse proxies |
| `Content-Security-Policy` | **Not added by default** | Must design a CSP tailored to the app, optionally starting with Report-Only |
| `Content-Security-Policy-Report-Only` | **Not default** | Must be enabled deliberately |
| `Permissions-Policy` | **Not default** | Explicitly declare allowed browser features |
| `Clear-Site-Data` | **Not default** | Add deliberately when needed, e.g., on logout |
| `Access-Control-Allow-Origin` | **Not an unconditional header** | Appears only from CORS handling / requests with `Origin` matching an allowlist |
| `Set-Cookie` | **Not fully determined by default header writers** | Controlled by session/container/framework/app; check `Secure`, `HttpOnly`, `SameSite` separately |

**Note when comparing Servlet and Reactive:** the detailed reference pages for `Referrer-Policy` differ in description: the Servlet page states it is not added by default, whereas the current Reactive page describes a default of `Referrer-Policy: no-referrer`. Therefore, do not apply a single rigid table across both stacks. Check the corresponding versioned documentation and live responses; if a referrer policy is mandatory, configure it explicitly in the target stack.

### 4.1. Why is there no CSP by default?

A safe CSP must know exactly where pages load scripts, styles, images, and fonts from, whether iframes are used, and whether nonces/hashes or inline scripts are needed. A framework cannot pick a universal policy without risking breaking legitimate functionality.

Example policy for a simple application:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'
```

The policy must be evaluated against real assets. `frame-ancestors 'none'` restricts framing; you can deploy `Content-Security-Policy-Report-Only` to observe reports before enforcing. CSP **does not replace** output escaping, validation, authentication, or CSRF.

### 4.2. Why can HSTS "disappear" behind a proxy?

HSTS is only accepted by browsers over **valid HTTPS**. If clients connect to `https://app.example.com` at a reverse proxy, and the proxy forwards plain HTTP to the backend, the application may see the scheme as HTTP if forwarded headers are not safely handled. In that case, the backend may omit HSTS.

Inspect three surfaces:

1. Public HTTPS from the browser side: `https://app.example.com/...`.
2. Internal backend HTTP: for diagnostics only, never to conclude production HSTS behavior.
3. Proxy / trusted forwarded headers config: determine who is trusted to supply `Forwarded` or `X-Forwarded-Proto`.

If adding `preload` or `includeSubDomains`, verify all subdomains support HTTPS before committing long term. Do not enable preload solely because a scanner recommends it, since removing a domain from preload lists takes time.

### 4.3. Which headers can the application override?

Spring Security normally adds safe cache-control headers, while documentation permits applications to supply custom cache headers for static resources. Reverse proxies/CDNs may also strip, add, or merge response headers. Therefore:

- `Cache-Control: public, max-age=...` on a CSS file **may** be a reasonable caching choice.
- The same header on a response carrying sensitive account data must be reviewed.
- A header present on the public path but absent in MockMvc/WebTestClient may come from the proxy.
- A header present in mock tests but missing publicly may be stripped by a CDN or by deployment routing bypassing Spring Security.

Do not treat every textual difference as a vulnerability; compare against the **protection goal** and header origin.

## 5. Servlet baseline configuration for verification

The example below runs in a **Spring MVC/Servlet** application that already has an authentication source and test endpoints. The public rule opens only `/probe`; everything else requires login. CSRF and security headers use defaults, **without adding CSP** so we can verify CSP does not appear until configured.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletBaselineSecurity {

    @Bean
    SecurityFilterChain baseline(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/probe").permitAll()
                .anyRequest().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .headers(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

This explicit configuration helps learners pinpoint which features are enabled. A standard Spring Security app normally already enables CSRF and default headers even without calling `csrf(...)` and `headers(...)`, but writing them explicitly makes verification clearer. **You do not necessarily want to add a separate baseline bean in production** if production already has multiple chains: adding another bean can alter chain selection order. Edit the configuration that owns the URL and test it.

### 5.1. Customizing after recording the baseline

Example adding CSP after establishing a verification sheet:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

This snippet **replaces** `.headers(Customizer.withDefaults())` above; you do not need both calls. Other default headers remain intact when customizing only CSP like this.

Example changing `X-Frame-Options: DENY` to `SAMEORIGIN` for an app needing same-origin framing:

```java
http.headers(headers -> headers
    .frameOptions(frame -> frame.sameOrigin())
);
```

Only use `SAMEORIGIN` when there is a clear requirement; if the app allows framing across multiple origins, evaluate CSP `frame-ancestors` separately. Never use `headers(headers -> headers.disable())` just to change one header.

### 5.2. Need a cookie-based CSRF token for an SPA?

In Servlet, you can configure `CookieCsrfTokenRepository`, though **this is a customization, not the default**:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// For versions supporting this API:
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
);
```

`withHttpOnlyFalse()` lets JavaScript read the XSRF cookie, so use it only when the client architecture actually requires it. In Spring Security 6+, masked tokens (BREACH) and deferred loading mean **configuring the cookie repository alone is often insufficient for SPAs**. Consult the SPA guide for your **exact version line**, configure the appropriate handler, and verify new tokens after login/logout. Spring Security 7.2 documentation provides a `csrf(csrf -> csrf.spa())` helper; do not copy that API into 6.5 without verifying it exists in your version.

## 6. Reactive baseline configuration for WebFlux

In WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveBaselineSecurity {

    @Bean
    SecurityWebFilterChain baseline(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/probe").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .headers(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Comparing with Servlet:

- `authorizeExchange`/`pathMatchers` replaces `authorizeHttpRequests`/`requestMatchers`.
- `CsrfWebFilter` uses `WebSessionServerCsrfTokenRepository` by default, not `HttpSessionCsrfTokenRepository`.
- `SecurityWebFilterChain` replaces `SecurityFilterChain`.
- `ServerHttpSecurity.headers(...)` has its own configurer; some header writer method names differ between Servlet and Reactive **as well as across versions**.
- WebFlux responds asynchronously; use `WebTestClient` for verification rather than MockMvc.

Adding CSP in WebFlux uses a similar style:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(policy -> policy
        .policyDirectives(
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
        )
    )
);
```

If an application has both Spring MVC and WebFlux dependencies, verify which web application type Spring Boot selects. Do not declare both baseline beans assuming requests pass through two security stacks in parallel.

## 7. Testing CSRF: comparing missing, invalid, and valid tokens

A meaningful test needs **at least three distinct requests**:

1. **Authenticated POST, no token:** expected to be rejected by CSRF.
2. **Authenticated POST, invalid token:** still rejected.
3. **Authenticated POST, valid token:** passes CSRF to proceed with the rest of handling (may still be rejected by authorization or validation).

Complement with GET/HEAD and appropriate state-changing methods. **Do not use an anonymous POST** to conclude whether CSRF is enabled, because the app may return 401/redirect at the authentication layer before the intended CSRF check is clear.

### 7.1. Servlet: `MockMvc` + `spring-security-test`

Assuming the app has a `POST /orders` endpoint returning 200 for user `alice` on valid requests, and the test is wired with the Spring Security filter chain (e.g., via `@SpringBootTest` with `@AutoConfigureMockMvc`):

```java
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
class ServletCsrfBaselineTest {

    @Autowired MockMvc mvc;

    @Test
    void unsafeRequestRequiresValidToken() throws Exception {
        mvc.perform(post("/orders").with(user("alice")))
           .andExpect(status().isForbidden());

        mvc.perform(post("/orders")
                .with(user("alice"))
                .with(csrf().useInvalidToken()))
           .andExpect(status().isForbidden());

        mvc.perform(post("/orders")
                .with(user("alice"))
                .with(csrf()))
           .andExpect(status().isOk());
    }
}
```

This snippet assumes the project already has a controller, HTTP contract, and appropriate permissions. In Spring Boot 4, test starter names/auto-configuration imports may differ according to Boot's module layout; if annotation imports differ, select the dependency/testing annotations matching your project's version. If the endpoint returns 201 or 204, adjust the status expectation to match the contract—**do not alter the CSRF policy** just to match the example. When building mock tests manually, apply `springSecurity()` so the filter chain runs.

### 7.2. Reactive: `WebTestClient` + `spring-security-test`

Assuming `client` is a `WebTestClient` bound to the `ApplicationContext` with `springSecurity()` applied, and `POST /orders` returns 200:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveUnsafeRequestRequiresCsrf() {
    client.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

Example integration test client setup:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

In WebFlux tests, `mockUser()` and `csrf()` from `spring-security-test` act on the test context; they do not establish an authentication session on a remote HTTP server. To test from a browser or through a proxy, use real credentials and tokens issued by the application.

### 7.3. Scenarios that uncover default drift

| Test | Typical expected outcome | If different, investigate |
| --- | --- | --- |
| Public GET | Does not require token | Custom CSRF filter/config? Does endpoint have side effects? |
| POST with session, missing token | 403 if user is authenticated and CSRF applies | Did chain match? Is CSRF disabled? Is endpoint excluded? |
| POST with invalid token | 403 | Is the repository/handler actually validating? |
| POST with valid token | Passes CSRF; status depends on business logic | Session expired? BREACH handling? Authorization? |
| POST login without token | Blocked if login goes through default CSRF | Does the login URL belong to the chain? |
| GET logout | Does not log out in default flow with CSRF | Did a custom logout matcher open GET? |
| SPA after login/logout | Mechanism retrieves fresh token; subsequent POST works | Old token cookie cleared, deferred loading |
| OPTIONS preflight | Not blocked for CSRF under default matcher | CORS source, authorization, proxy blocking OPTIONS |

If the product uses session cookies, also inspect `SameSite`, `Secure`, `HttpOnly`, session timeouts, and session fixation. Cookie attributes cannot be inferred from `CsrfFilter` alone.

## 8. Testing response headers across multiple layers

### 8.1. Servlet: checking headers with MockMvc

Assuming `GET /probe` is permitted and the chain runs with default headers:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void baselineResponseHeaders() throws Exception {
    mvc.perform(get("/probe"))
       .andExpect(status().isOk())
       .andExpect(header().string("X-Content-Type-Options", "nosniff"))
       .andExpect(header().string("X-Frame-Options", "DENY"))
       .andExpect(header().doesNotExist("Content-Security-Policy"));
}

@Test
void hstsRequiresSecureRequest() throws Exception {
    mvc.perform(get("/probe").secure(true))
       .andExpect(status().isOk())
       .andExpect(header().exists("Strict-Transport-Security"));
}
```

In this baseline test, CSP is intentionally **not** configured. If CSP is already added by a controller, proxy, or test customization, `doesNotExist` no longer fits; that signals a need to identify the **header source**, not a surprise framework default bug. `.secure(true)` simulates an HTTPS request for Servlet; it does not replace testing HTTPS from a browser through a reverse proxy.

Do not assert the exact HSTS string via whitespace matching: split `max-age`, `includeSubDomains`, and `preload` as semantic properties to verify, and pin the exact policy if your product mandates specific values.

### 8.2. Reactive: checking headers with WebTestClient

With a WebFlux client configured with `springSecurity()` and a `GET /probe` handler:

```java
@Test
void reactiveDefaultHeaders() {
    client.get().uri("/probe")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals("X-Content-Type-Options", "nosniff")
        .expectHeader().valueEquals("X-Frame-Options", "DENY")
        .expectHeader().doesNotExist("Content-Security-Policy");
}
```

For HSTS, ensure the exchange properly simulates a secure scheme/SSL or send a real HTTPS request through the server; a test hitting an internal HTTP URL cannot conclude that HSTS defaults are turned off.

### 8.3. Comparing public HTTPS vs. internal HTTP

On an endpoint you control, inspect using `curl`:

```bash
# Observe public headers over HTTPS; do not add -k to bypass TLS verification.
curl -i "https://app.example.com/probe"

# Observe origin/backend only when authorized to access the internal environment.
curl -i "http://localhost:8080/probe"

# Valid and invalid-origin CORS preflights must be tested separately.
curl -i -X OPTIONS "https://app.example.com/api/orders" \
  -H "Origin: https://frontend.example.com" \
  -H "Access-Control-Request-Method: POST"
```

The commands above use illustrative domains; substitute your real intended endpoints. In PowerShell, `curl` is often an alias for `Invoke-WebRequest`; to use cURL syntax, invoke `curl.exe`. When testing with cookies/sessions, use test accounts only and avoid pasting session/token values into shared logs.

**A useful measurement sheet** includes these columns:

| Channel | URL/method | Auth/cookie | Scheme | Response headers | CSRF status | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| MockMvc | GET `/probe` | Anonymous | Mock HTTP | Default header baseline | N/A | Server-side security chain |
| MockMvc | GET `/probe` | Anonymous | Mock HTTPS | HSTS present if default | N/A | Simulates `secure(true)` |
| WebTestClient | GET `/probe` | Anonymous | Test exchange | Headers per reactive config | N/A | Reactive filter chain |
| Browser | GET HTML | With session | Public HTTPS | Headers after CDN/proxy | N/A | From Network inspector |
| Browser | POST `/orders` | With session | Public HTTPS | Headers + status | Missing/valid token | Real CSRF test |
| API test | OPTIONS preflight | No cookie | Public HTTPS | CORS allowlist | Not required by default | Distinguish CORS/CSRF |

## 9. Diagnostic scenarios when docs and runtime diverge

### Scenario A — Browser POST returns 403 after upgrading Security 5 to 6

**Symptoms:** app uses session cookies; GET works, POST fails. Java code does not call `csrf.disable()`.

**Hypothesis:** CSRF is still enabled, but the SPA is not handling deferred tokens / the BREACH handler, or tokens are cleared on login/logout.

**Check:** test POST with `with(csrf())` or `mutateWith(csrf())`; verify repository, handler, token header, session cookie, and when fresh tokens are returned. Check the migration guide for your exact version. **Do not fix by disabling CSRF across the entire chain.**

### Scenario B — Static assets are missing `X-Frame-Options`/CSP/HSTS

**Symptoms:** HTML pages have headers, public CSS/JS files do not.

**Hypothesis:** Servlet has `web.ignoring()` for `/assets/**`, or assets are served directly by CDN/nginx.

**Check:** determine whether assets pass through the security chain; compare `permitAll()` vs. ignore; inspect responses directly from the CDN origin. When Spring Security headers are desired, let requests pass through the chain and use `permitAll()` per policy.

### Scenario C — No HSTS even though controller tests pass

**Symptoms:** backend HTTP omits HSTS; public HTTPS browser traffic may or may not have it.

**Hypothesis:** backend receives plain HTTP, TLS terminates at the proxy, forwarded headers are not processed, or the proxy strips the header.

**Check:** `curl -i https://...` at the public port; verify trusted proxies / forwarded scheme; check proxy policy if the proxy writes HSTS. Do not judge based on localhost HTTP alone.

### Scenario D — Scanner reports missing CSP

**Symptoms:** `X-Frame-Options: DENY` is present, but `Content-Security-Policy` is absent.

**Cause:** Spring Security **does not add CSP by default**. This is not a regression from an upgrade.

**Solution:** design a CSP for the application; optionally enable `reportOnly()` before enforcing; then test HTML, scripts, iframes, CDNs, and real routes.

### Scenario E — HTTP 403 on OPTIONS preflight

**Symptoms:** browser shows "CORS preflight failed", easily mistaken for CSRF.

**Hypothesis:** preflight omits session cookies, and CORS/authorization policy or a proxy blocks it before reaching the handler. Default CSRF normally **does not** require a token for OPTIONS.

**Check:** send full `Origin` and `Access-Control-Request-Method`; verify `CorsConfigurationSource` uses the right Servlet/Reactive package and runs before authentication; verify allowed origins/methods/headers. CORS headers do not appear unconditionally on every response.

### Scenario F — Some URLs are properly protected while others lack headers

**Symptoms:** `/api/**` has headers, `/admin/**` does not.

**Hypothesis:** the API chain has `securityMatcher("/api/**")` without a fallback chain, or a filter chain has `headers.disable()`.

**Check:** list all chain beans and `@Order`; confirm requests are handled by the first matching chain; add boundary URL tests, check path rewrites and HTTP firewall behavior for encoded paths. If no chain matches, Spring Security cannot write headers for that request.

### Scenario G — `X-XSS-Protection` differs from older documentation tables

**Symptoms:** Spring Security 5.x docs list `X-XSS-Protection: 1; mode=block`, while modern versions emit `0`.

**Explanation:** this is an intentional change aligned with modern browser security practice; legacy XSS auditors are obsolete. `0` does not mean Spring Security disabled CSRF, CSP, or XSS protections overall. Apply proper CSP, output encoding, and validation instead of re-enabling the old XSS auditor just to satisfy a scanner.

### Scenario H — `Referrer-Policy` differs between Servlet and Reactive

**Symptoms:** the team's reference sheet claims no stack sets `Referrer-Policy`, yet a WebFlux service emits `no-referrer`.

**Explanation:** detailed documentation for the two stacks describes different behavior. Record runtime conditions, versions, and configuration; if a uniform policy is required, declare it explicitly for each stack and add tests. Do not patch production from an unverified version-agnostic table.

## 10. Pre- and post-upgrade verification workflow

Use the workflow below for pull requests upgrading Spring Security or Spring Boot:

1. **Lock the baseline:** record resolved JDK/Boot/Framework/Security versions; record URLs, stack, chains, and proxy configuration. Do not infer versions solely from `pom.xml`.
2. **Pick representative requests:** public/private GETs, POSTs with/without tokens, login/logout, OPTIONS preflight, abnormal URLs, HTTPS HTML, and static resources.
3. **Capture pre-upgrade results:** save HTTP statuses, response headers, token lifecycle, and session behavior; separate backend responses from public responses.
4. **Read versioned docs:** compare CSRF defaults, repositories, handlers (especially 5→6), headers, deprecated APIs, and migration guides.
5. **Upgrade dependencies and configuration:** prefer the Boot BOM, update beans/filter chains to the Lambda DSL and Servlet/Reactive compatibility.
6. **Re-run the exact same request set:** separate expected changes (such as `X-XSS-Protection: 0`) from regressions (dropped CSRF, HSTS, or authorization).
7. **Investigate differences layer by layer:** dependencies → chain match → CSRF handler/repository → custom headers → reverse proxy/CDN.
8. **Pin explicit policies where critical:** CSP, Referrer-Policy, HSTS, CORS allowlist, CSRF exceptions, and cookie/session targets.

### Example diff table for an upgrade

| Item | Before upgrade | After upgrade | Conclusion |
| --- | --- | --- | --- |
| POST with invalid token | 403 | 403 | Meets CSRF requirement |
| POST with valid token | 200 | 403 | Investigate token masking/deferred loading and sessions |
| `X-Content-Type-Options` | `nosniff` | `nosniff` | Preserved |
| `X-XSS-Protection` | `1; mode=block` | `0` | Likely intentional version default change |
| Public HTTPS HSTS | Present | Missing | Investigate proxy/scheme/header writer |
| Custom CSP | Present | Missing | Investigate chain selection/header config |
| OPTIONS from unknown origin | Origin denied | Allows `*` | CORS policy bug to fix |

The entries in the table are **illustrative scenarios**, not actual test output from a learner's system.

## 11. Practice exercises

**Exercise 1 — Read versioned defaults.** One service runs Spring Security 6.5 and another runs 7.2. Build a table recording CSRF enabled state, token repository, request handler, and default headers for each service from **versioned** documentation. Mark which policies must be verified at runtime rather than inferred from docs.

**Exercise 2 — Servlet CSRF.** Create a POST endpoint restricted to authenticated users. Use MockMvc to test POST without token, with an invalid token, and with a valid token; add GET/POST login/logout tests. Explain why `with(user(...))` must appear in the test before concluding anything about CSRF failures.

**Exercise 3 — Reactive CSRF.** With WebFlux, create a `SecurityWebFilterChain` and an equivalent POST endpoint. Use `WebTestClient`/`spring-security-test` to compare tokens and inspect `WebSessionServerCsrfTokenRepository`. Explain why `HttpSessionCsrfTokenRepository` is not used.

**Exercise 4 — Headers behind a proxy.** Request `GET /probe` over localhost HTTP and public HTTPS. Tabulate `X-Content-Type-Options`, `X-Frame-Options`, HSTS, CSP, Referrer-Policy, and cache headers. Identify which headers are added by Spring Security, the application, or the proxy; do not require every header to match across both channels.

**Exercise 5 — Diagnosing an SPA.** After upgrading Security 5→6, an SPA receives an `XSRF-TOKEN` cookie, yet POST requests after logout/login return 403. Explain the roles of deferred tokens, masking/BREACH, token rotation, and how to cross-check against the SPA guide for the exact version.

## 12. Lesson completion checklist

- [ ] Know the exact resolved versions and consult versioned Spring Security documentation.
- [ ] Confirm Servlet/Reactive stack, chain URL matching, and that all public paths traverse the expected chain.
- [ ] Distinguish CSRF **request** tokens from security response headers; do not expect `X-CSRF-TOKEN` to appear automatically in responses.
- [ ] Understand methods checked by CSRF by default and have tests for missing/invalid/valid tokens.
- [ ] Recognize default repositories/handlers, deferred loading, and BREACH when upgrading from 5 to 6+.
- [ ] Verify token lifecycle across login/logout and browser cookies/sessions.
- [ ] Verify `Cache-Control`, `Pragma`, `Expires`, `nosniff`, `X-Frame-Options`, `X-XSS-Protection`, and HSTS.
- [ ] Know that CSP/Permissions-Policy/Clear-Site-Data are not default, and CORS headers appear only per policy/request.
- [ ] Verify HSTS on public HTTPS and check proxy/trusted forwarded headers.
- [ ] Test Servlet with MockMvc and Reactive with WebTestClient when the product supports both.
- [ ] Document all version/runtime discrepancies in a verification sheet before changing production policies.

## Official references

1. [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — default matcher, `HttpSessionCsrfTokenRepository`, BREACH, deferred tokens, SPA, login/logout, and testing.
2. [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — `CsrfWebFilter`, `WebSessionServerCsrfTokenRepository`, token handlers, and WebFlux logout.
3. [Spring Security Reference — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html) — reference default headers table and HTTPS-only HSTS.
4. [Spring Security Reference — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — CSP, cache control, frame options, HSTS, referrer, permissions, and custom headers.
5. [Spring Security Reference — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — WebFlux header support and differences from Servlet.
6. [Spring Security Reference 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html) — example of pinning documentation to a specific version when still on Security 6.5.
7. [Spring Security Reference 7.2 — Servlet CSRF](https://docs.spring.io/spring-security/reference/7.2/servlet/exploits/csrf.html) — example of pinning documentation to a specific version when using Security 7.2.
8. [Spring Security — Servlet MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html) and [Reactive WebTestClient CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — testing CSRF protection effectiveness.

**Self-assessment:** Why can a `POST` with a valid user still return 403? Why does the absence of an `XSRF-TOKEN` cookie not prove CSRF is disabled? Why is a missing CSP the default state while missing HSTS on public HTTPS requires investigation? And how do you prove a live response actually traversed the intended security chain?
