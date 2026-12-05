# Corresponding HeaderWriters and Version Support Differences

## 1. Why Can't One Security Header Configuration Be Copied to Every Project?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser defense layers, from **CSRF, CORS, security headers, CSP, and HSTS** to **HTTP firewall and session protection** for both **Servlet** and **Reactive/WebFlux**. In the **Browser Permissions and Isolation** chapter, several important headers are interrelated yet are not configured identically across all Spring Security versions.

Suppose a system has:

- A Servlet application serving the UI at `https://learn.example.com`.
- A Reactive/WebFlux API at `https://api.example.com`.
- A simulation page `/isolated/**` needing coordinated COOP and COEP.
- Some `/assets/public/**` resources needing cross-origin embedding, while account documents require stricter protection.
- A legacy OAuth popup needing to retain `window.opener` under verified conditions.

The development team wants to add the following response headers:

```http
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Cross-Origin-Resource-Policy: same-origin
```

Yet when comparing two codebases on different versions, one has a dedicated DSL while the other does not recognize the method name; or a Servlet example uses `HttpSecurity` while a Reactive project only has `ServerHttpSecurity`. Some headers are written by Spring Security **by default**, some require **explicit activation**, and some must be **chosen per response** rather than applied site-wide.

**This lesson addresses choosing the right API/header writer, not merely memorizing header names.**

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish Servlet's `HeaderWriter` from WebFlux's `ServerHttpHeadersWriter` and where each attaches to the security chain.
2. Identify which headers have dedicated DSLs and which should be emitted using a **static writer** when the API is absent or incompatible across versions.
3. Read compatibility expectations **against actual resolved library versions**, rather than guessing from a blog post or Spring Boot name.
4. Preserve default security headers, avoid duplicate/conflicting headers, and choose **per-URL scoping**.
5. Write tests with `MockMvc`, `WebTestClient`, and browsers to verify **both response headers and real-world behavior**.

## 2. What Is a HeaderWriter and Where Does It Run?

A **header writer** is a Spring Security component used to **write one or more HTTP response headers** during request processing. It does not modify JavaScript, access hardware on the browser's behalf, add CORS permissions to other requests, or act as an authorization engine.

In Servlet, configuration primarily flows through:

```text
HTTP request
    │
    ▼
Spring Security filter chain
    │  authentication / authorization / CSRF / ...
    │  HeaderWriterFilter and configured HeaderWriters
    ▼
Servlet controller / resource handler / error handler
    │
    ▼
HTTP response + security headers
    │
    ▼
Browser enforces CSP / COOP / COEP / CORP / ...
```

This is a **conceptual** diagram, not the exact invocation schedule of every filter or response commit point. A header writer can register write operations along the response lifecycle so headers are present when the response is sent; exact timing depends on the framework, response type, and version.

In Reactive/WebFlux, the equivalent component is a **reactive header writer** invoked by the security web filter infrastructure on a `ServerWebExchange`. It is **not** a Servlet filter running on `HttpServletRequest`.

| Surface | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Registered chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Writer interface | `HeaderWriter` | `ServerHttpHeadersWriter` |
| Common static writer | `StaticHeadersWriter` | `StaticServerHttpHeadersWriter` |
| Adding a writer | `headers(h -> h.addHeaderWriter(...))` | `headers(h -> h.addWriter(...))` |
| Selecting chain by URL | `securityMatcher(...)` | `securityMatcher(ServerWebExchangeMatcher)` |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Authorization mechanism | `authorizeHttpRequests(...)` | `authorizeExchange(...)` |

**Key point:** Servlet and Reactive DSLs are not completely uniform. Seeing a `crossOriginOpenerPolicy()` or `permissionsPolicy()` method in one example does not mean it exists in **both APIs**, in **every version**, or accepts the same enum/configuration types.

## 3. Two Header-Emission Strategies: Dedicated DSL and Generic Writer

### 3.1. Dedicated DSL: When Supported by the Version

Certain headers have dedicated configuration methods in Spring Security. A familiar Servlet example is:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame.deny())
    .referrerPolicy(referrer -> referrer
        .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy
            .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
```

This is an **excerpt inside `HttpSecurity`**, not a standalone Java class. Imports/packages and signatures must be checked against your project's version. The advantage of a dedicated DSL is clear policy-naming APIs that can support enums, validators, HTTPS conditions, and common secure values.

However, there are limitations:

- Methods or enums may **not exist** in the dependency currently in use.
- A newer DSL may have been added in a later release branch, or appear in Servlet vs. Reactive at different times.
- Browser policies continue evolving; syntax supported by the library can differ across releases.
- Having a dedicated DSL for a header **does not mean** that header is enabled automatically by default.

### 3.2. Static Writer: Explicit Fallback for Fixed Header Values

When emitting a response header with a fixed value, you can add a writer:

**Servlet:**

```java
.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "Cross-Origin-Opener-Policy", "same-origin")))
```

**Reactive:**

```java
.headers(headers -> headers
    .addWriter(new StaticServerHttpHeadersWriter(
        "Cross-Origin-Opener-Policy", "same-origin")))
```

Benefits:

1. Header name/value accurately reflects what the browser needs to receive.
2. Reduces dependence on whether a **dedicated DSL for that header** exists in the current version.
3. Easy to verify via HTTP tests because there is a concrete expected value.
4. Works well when only a **fixed policy** per chain is required.

Limitations:

- Static writers **do not understand browser semantics**; mistype `camera=(self)` or an origin, and Java will still emit that exact broken string.
- Does not replace authentication/authorization, CSP, CORS, or user permissions.
- Risks creating **duplicate headers** if the same header is emitted by another writer or proxy.
- Some headers **should not be emitted statically in a naive way**, notably HSTS when HTTPS conditions apply, or CORS when values depend on `Origin` and preflight.

**Do not default to a static writer for every new header.** Prefer dedicated APIs when actually available and suitable; use static writers deliberately when they express the policy cleanly and are backed by tests.

## 4. Tool Selection Matrix for Security Headers

| Header / mechanism | Purpose | API suggestion in Spring Security | What to verify |
| --- | --- | --- | --- |
| `X-Content-Type-Options` | Reduces MIME sniffing where applicable | Default headers or matching DSL | Do not casually disable `nosniff` just to mask bad MIME types on a CDN. |
| `X-Frame-Options` | Iframe protection with `DENY`/`SAMEORIGIN` | `frameOptions` DSL or dedicated writer | Distinguish from CSP `frame-ancestors`; verify on the embedded response. |
| `Strict-Transport-Security` | Enforces HTTPS via HSTS | Dedicated HSTS DSL / header writer | **Only on HTTPS responses** per applicable rules; evaluate `includeSubDomains`/preload. |
| Cache-control security headers | Prevents caching sensitive responses under secure defaults | Default config or cache control DSL | Business response caching needs may vary by route. |
| `Content-Security-Policy` | Restricts script, image, frame, connection sources, etc. | CSP DSL / dedicated writer, or static where suitable | Browsers interpret multiple directives, report-only, and concurrent policies. |
| `Referrer-Policy` | Limits source URL details sent in `Referer` | `referrerPolicy` DSL if present; static writer fallback | Test both same-origin and cross-origin; policy sits on **source page**. |
| `Permissions-Policy` | Restricts APIs like camera/microphone/geolocation | DSL if version supports it; static writer fallback | Allowlist syntax, iframe `allow`, user consent, browser support. |
| `Cross-Origin-Opener-Policy` | Top-level window/opener relationships | Dedicated DSL/writer if present; static writer fallback | `same-origin` can break OAuth popups; check policies on both windows. |
| `Cross-Origin-Embedder-Policy` | Cross-origin resource loading conditions | Dedicated DSL/writer if present; static writer fallback | `require-corp` can block CDNs/iframes; `credentialless` alters credentials on some requests. |
| `Cross-Origin-Resource-Policy` | Resource response usage permission in `no-cors` | Dedicated DSL/writer if present; static writer fallback on **resource** | `same-origin`/`same-site`/`cross-origin` based on public/private assets. |
| `X-Permitted-Cross-Domain-Policies` | Meta-policy for certain legacy Adobe clients | Dedicated writer if present; static writer | Does not replace CORS; does not imply Silverlight `clientaccesspolicy.xml` protection. |
| **CORS** | Permits CORS requests from allowed origins | CORS processor / `CorsConfigurationSource` via `http.cors(...)` | **Never** set only static ACAO; needs preflight, credentials, `Origin`, `Vary`, and right routes. |

**This matrix describes strategy**, not a guarantee that dedicated DSL names appear in every Spring Security release. For `COOP`, `COEP`, `CORP`, and `Permissions-Policy`, a controllable approach across many codebases is **static writer + header tests**, after checking your running version's APIs and default headers.

## 5. Which Headers Are Included by Default?

Spring Security typically configures a default set of HTTP security response headers when headers support is enabled. The exact set **depends on version, Servlet vs. Reactive, and actual configuration**.

Common headers that have appeared in default configurations include:

- `Cache-Control`, `Pragma`, and `Expires` to restrict caching on applicable responses.
- `X-Content-Type-Options: nosniff`.
- `X-Frame-Options`, typically `DENY` in modern default configurations.
- `Strict-Transport-Security` under **HTTPS response conditions** of the HSTS writer when enabled.
- `X-XSS-Protection` in certain release lines, with default values that evolved over time; older browser XSS filters are not a reliable modern XSS defense.

Meanwhile, **do not assume** Spring Security automatically configures an app-appropriate policy for:

```http
Content-Security-Policy
Referrer-Policy
Permissions-Policy
Cross-Origin-Opener-Policy
Cross-Origin-Embedder-Policy
Cross-Origin-Resource-Policy
```

These headers require **business-driven value selection**. For instance, `Cross-Origin-Embedder-Policy: require-corp` affects the entire document's resource graph; a context-free default would easily break functionality.

### Do Not "Restore" Obsolete Headers Just to Boost Scanner Scores

`X-XSS-Protection` is an example of a historical header: modern browsers do not rely on this filter as an XSS defense. Instead of mechanically emitting legacy values, maintain **output encoding**, appropriate CSP, input validation, dependency review, and modern controls. When an audit tool complains, consult **target browsers and current guidance**, rather than treating an old checklist as absolute truth.

### HSTS Has an Important Exception

**Do not emit `Strict-Transport-Security` indiscriminately over plain HTTP.** HSTS headers are only meaningful when accepted by browsers over valid HTTPS connections. Dedicated HSTS writers typically handle this condition. Using a static writer for HSTS without accounting for transport/proxies can produce meaningless headers or misleading tests. Configuring `includeSubDomains`/`preload` also impacts broader infrastructure and must be evaluated beforehand.

## 6. Version Support Differences: Three Layers to Verify

When an example from documentation fails to compile, distinguish **three types of differences**:

1. **Spring Security version:** methods, enums, writers, packages, or configuration styles change.
2. **Application type:** Servlet and Reactive have distinct builders and writers.
3. **Browser version:** a header emitted properly by Spring may still lack full support in a given browser.

### 6.1. Spring Security Release Lines to Note

| Version line | Practical notes |
| --- | --- |
| **Spring Security 5.x** | Many older Servlet apps use `WebSecurityConfigurerAdapter`; DSL style may differ from component-based configs. Some newer header DSLs are absent or have different signatures. |
| **Spring Security 5.7/5.8** | Transition period toward `SecurityFilterChain` beans; `WebSecurityConfigurerAdapter` was deprecated in 5.7. Plan migration. |
| **Spring Security 6.x** | `WebSecurityConfigurerAdapter` was removed; `SecurityFilterChain`/`SecurityWebFilterChain` and lambda DSLs are standard. Custom Servlet code uses `jakarta.servlet` instead of `javax.servlet` in matching ecosystems. |
| **Newer lines (e.g., 7.x if used by the project)** | Read documentation/Javadoc for the **exact version** regarding DSLs, deprecated/removed APIs, and default headers; do not assume 5.x/6.x snippets remain valid unchanged. |

**The table above does not define exact introduction milestones for every specific writer.** Spring Security supporting `HeaderWriter` or a dedicated header does not prove that **DSLs for every new value** existed in the same release; never guess API availability from major version numbers alone.

### 6.2. Process for Confirming the Real Version

Before choosing code, verify:

- The **Spring Security** version actually resolved by dependency management, not just an indirect `spring-boot-starter-security` declaration.
- Whether the app runs **Servlet** (Spring MVC) or **Reactive/WebFlux**.
- In the IDE/Javadoc for that **exact version**, which methods `HeadersConfigurer` or `ServerHttpSecurity.HeaderSpec` exposes.
- Which package the writer imports from, and which enums/constructors remain supported.
- Whether proxy/nginx/gateway configs or custom filters emit the same header.

Example commands to inspect dependencies in an ordinary project (these are **reference commands for learners**, not actions run while authoring):

```bash
# With Maven, depending on pom.xml structure:
./mvnw dependency:tree -Dincludes=org.springframework.security

# With Gradle:
./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath
```

If the project uses `spring-security-webflux`, `spring-security-config`, or another starter, choose the corresponding module and configuration. **Never verify versions by guessing from an online snippet.**

### 6.3. Safe API Selection Path Before Upgrading

```text
Confirm Spring Security runtime + Servlet/WebFlux
           │
           ▼
Does the desired header have a matching DSL?
      ├── Yes → use dedicated DSL when requirements match;
      │         test emitted value and conditions
      └── Not yet / API differs
               → use static writer if policy is a fixed string
                 with no complex dynamic conditions
           │
           ▼
Check for other writers/defaults/proxies with same header name?
           │
           ▼
Select right chain → test responses → test in real browsers
```

## 7. Servlet: Configuring One Chain with a Clear Header Group

The Servlet example below picks a conservative policy for **regular pages**: keeping default security headers and adding three intentionally chosen headers. COEP `require-corp` is **not applied site-wide yet**.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class HttpHeaderSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin")))
            .build();
    }
}
```

Expected HTML response, if the request traverses this chain:

```http
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cross-Origin-Opener-Policy: same-origin
```

Other default headers remain handled by Spring Security according to version/config, **not turned off**.

**Notes:**

- `authenticated()` only illustrates authorization. Real apps require login/roles/tenants and matching CSRF/session controls.
- `Permissions-Policy: camera=()` can block video classroom features; add per-page exceptions where the product has real use cases.
- `COOP: same-origin` can sever OAuth popup openers; do not set it site-wide without auditing popup flows.
- Static writers emit **fixed headers for responses in the chain**; they neither evaluate request `Origin` nor handle browser compatibility themselves.

### When the Project Supports the `referrerPolicy` DSL

If your version includes the corresponding DSL, you can replace the static `Referrer-Policy` writer with:

```java
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;

// Inside .headers(headers -> ...)
.referrerPolicy(referrer -> referrer
    .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy
        .STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
```

**Choose only one emission mechanism per header.** Do not keep a static `Referrer-Policy` writer alongside the dedicated DSL unless you have explicitly verified their interaction is intentional and produces no conflicting response.

## 8. Reactive/WebFlux: Using the Right `ServerHttpHeadersWriter`

With WebFlux, classes used in Servlet **cannot be passed directly** into `ServerHttpSecurity`. Corresponding example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHeaderSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin")))
            .build();
    }
}
```

From an HTTP/browser standpoint, the header values are identical for Servlet and Reactive. The actual differences are:

1. Reactive builder `ServerHttpSecurity` instead of `HttpSecurity`.
2. Reactive `StaticServerHttpHeadersWriter` instead of Servlet `StaticHeadersWriter`.
3. Reactive chains and matchers operate on `ServerWebExchange`.
4. Reactive tests use `WebTestClient`; Servlet tests typically use `MockMvc`.

**Never copy `javax.servlet` or `jakarta.servlet` imports into Reactive examples.** A custom Servlet writer class does not magically become Reactive just because WebFlux calls it.

## 9. Per-Route Configuration: Document and Resource Policies Differ

A dangerous design error is attaching **COEP `require-corp`** or **CORP `cross-origin`** to every response, even where unnecessary. Assign policies by function:

| Route | Response type | Headers in example |
| --- | --- | --- |
| `/isolated/**` | HTML needing cross-origin isolation | `COOP: same-origin`, `COEP: require-corp`. |
| `/auth/popup-launcher` | HTML opening verified OAuth popup | `COOP: same-origin-allow-popups`. |
| `/assets/public/**` | Genuinely public images/scripts | `CORP: cross-origin` on resource. |
| `/assets/private/**` | User-scoped images/files | `CORP: same-origin` + server permissions + private caching. |
| `/account/**` | Account HTML | `COOP: same-origin`, appropriate `Referrer-Policy`. |
| Other routes | Ordinary HTML/APIs | Emit only explicitly required headers; preserve default security headers. |

### 9.1. Servlet: Three Chains Illustrating Differences

This example focuses on isolated routes, popup routes, and fallback. It is an **alternative** to the single-chain configuration in Section 7; do not register overlapping beans simultaneously.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
public class ScopedServletHeadersConfig {

    @Bean
    @Order(1)
    SecurityFilterChain isolated(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/isolated/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain popup(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/auth/popup-launcher")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain others(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

**Important:** `securityMatcher(...)` decides which chain processes the request and **which header writers execute**; `requestMatchers(...)` inside `authorizeHttpRequests` only controls access permissions. The `@Order(1)` chain must be evaluated before the fallback chain, otherwise isolation policies may never apply.

In this example, `/isolated/**` and `/auth/popup-launcher` **do not automatically receive `Referrer-Policy` from the `others` chain**. If a shared baseline must apply to every route, declare that same baseline in each relevant chain or configure it appropriately at a shared layer, verifying it is not overwritten. **Never assume chains "inherit" headers from one another.**

### 9.2. Reactive: Equivalent Route Scoping

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ScopedReactiveHeadersConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain isolated(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/isolated/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain popup(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/auth/popup-launcher"))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain others(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }
}
```

Reactive applications must integrate chains with the project's authentication/OAuth filters. **Do not treat this demo snippet as a complete OAuth2 login configuration**: callback and authorization endpoints must be handled by the right security infrastructure. When `/admin/**`, `/assets/**`, or other endpoints exist, add explicit matchers and security rules accordingly.

## 10. When a Header Should Not Be Written with `StaticHeadersWriter`

Not every response header suits a fixed site-wide value.

### 10.1. CORS: Values Depend on `Origin` and Preflight

Common mistake:

```java
// Do not treat this as a complete CORS configuration.
.addHeaderWriter(new StaticHeadersWriter(
    "Access-Control-Allow-Origin", "*"))
```

A static ACAO response:

- Does not properly specify allowed methods/headers for **preflight**.
- Does not handle credentialed requests properly.
- Can accidentally expose data if APIs and server permissions are misdesigned.
- Does not replace `CorsFilter`/CORS processors when reading `Origin` and responding to OPTIONS.
- Lacks cache differentiation by `Origin` when responses vary.

In Spring Security Servlet, use `http.cors(...)` with proper CORS configuration; in Reactive, use `ServerHttpSecurity.cors(...)`/reactive CORS infrastructure according to version. Integrate CORS so **preflight requests are not mistakenly blocked by authentication/CSRF**.

Example intended CORS policy:

```http
Access-Control-Allow-Origin: https://dashboard.partner.example
Vary: Origin
```

If credentials are used, configure `Access-Control-Allow-Credentials` and an appropriate origin allowlist; never combine `Access-Control-Allow-Origin: *` with credentialed CORS requests.

### 10.2. HSTS: Emit Only Under the Right Conditions

Browsers process HSTS in valid HTTPS contexts. If a reverse proxy terminates TLS while the application sees internal HTTP, statically attaching HSTS can mask misconfiguration. Prefer controlled HSTS DSLs/writers, configure trusted proxy settings, and test live HTTPS responses; make explicit decisions on `includeSubDomains`, `max-age`, and preload.

### 10.3. Headers Depending on User Input or Host

Do not take unverified `Host`, `Origin`, `Referer`, or query parameters and concatenate them directly into `Permissions-Policy`, CSP `frame-ancestors`, or ACAO. Dynamically built policies require a **controlled list of trusted origins**, approved configuration sources, proper escaping/validation, and tests.

When there are only a few fixed partner origins, **declaring per chain/route** is typically easier to audit than a writer reflecting arbitrary requested origins.

## 11. Duplicate Headers: Causes and Remedies

An application may emit the same header across multiple layers:

```text
Spring Security HeadersConfigurer
    ↓
Custom HeaderWriter
    ↓
Servlet Filter / WebFilter
    ↓
Reverse proxy / Ingress
    ↓
CDN / WAF
    ↓
Browser
```

Undesirable example:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

Do not assume browsers will conveniently pick the "strongest protection" or "last value". **Syntax and duplicate-header handling rules can vary across headers and browser versions**; emitting duplicates also complicates audits and troubleshooting.

Common causes:

1. Using both a **dedicated DSL and a static writer** for the same header name.
2. App writes a header, and a proxy adds or replaces a different value.
3. Two internal components configure the header without a clear owner.
4. A response is generated outside the Spring Security chain, so headers appear only on some routes.
5. CDN caches an old response with headers differing from the new config.

### Debugging Workflow

- Identify **which response** contains the duplicate (HTML, PNG, redirect, error page).
- Use DevTools or an HTTP client to observe **actual received headers**, not just test code.
- Check expected emission layers (Spring Security writer/DSL; reverse proxy/CDN).
- Designate **one owner per header per route** and remove overlapping configurations.
- Re-test across caches, redirects, and relevant status codes.

**Never disable the entire headers section** just to remove one duplicate header:

```java
// Avoid fixing errors by losing all default defense layers.
http.headers(headers -> headers.disable());
```

Instead, fix the **specific writer/header** or proxy emission point.

## 12. Spring Security Default Headers and Chain Ordering Issues

An application with multiple chains can produce:

| Request | Actual chain | Added headers |
| --- | --- | --- |
| `GET /isolated/simulator` | `isolated` | COOP `same-origin` + COEP `require-corp`. |
| `GET /auth/popup-launcher` | `popup` | COOP `same-origin-allow-popups`. |
| `GET /account/security` | `others` | `Referrer-Policy` in fallback example. |
| `GET /assets/logo.png` | `others` if no separate asset chain | Does not get `CORP: cross-origin` just because the file is called an asset. |

**Crucial:** each request is typically handled by the **first matching chain**, rather than "merging headers from all potentially matching chains". Baseline headers needed everywhere must be configured intentionally across the design and tested on every chain.

A sign of a matcher bug: `/isolated/simulator` receives only `Referrer-Policy` from the fallback, without COEP. Before changing writers, verify `securityMatcher` and `@Order`, gateway route rewrites, and the path Spring actually sees.

For **Reactive**, `securityMatcher` takes a `ServerWebExchange` matcher; do not copy Servlet's `HttpSecurity.securityMatcher(String...)` API directly into WebFlux.

### Static Assets Outside Security Chains

If `https://cdn.example.com/logo.png` is returned directly by Nginx or a CDN, Spring never handles that request. **CORP must reside on the image response at the CDN.** MockMvc tests in the HTML app cannot verify CORP on an external resource server.

## 13. HTTP Testing on Servlet with MockMvc

HTTP tests verify **whether the server emits the right header values on responses**. They do not simulate how browsers handle popups, cameras, or `no-cors` resources.

Assume routes exist in the fixture and user `viewer` has access:

```java
mockMvc.perform(get("/isolated/simulator").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"));

mockMvc.perform(get("/auth/popup-launcher"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy",
        "same-origin-allow-popups"))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));

mockMvc.perform(get("/account/security").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Referrer-Policy",
        "strict-origin-when-cross-origin"));
```

These are **illustrative test bodies**; they require `MockMvc`, controller/handler fixtures, `spring-security-test`, and static imports `get`, `user`, `status`, and `header`. If a controller redirects to login or returns `404`, adjust the test to check the intended response. The `doesNotExist` check only holds when no proxy or other writer adds COEP in the test environment.

### Checking That Headers Are Not Duplicated

With `MockMvc`, you can inspect all values of a header in the response:

```java
MvcResult result = mockMvc.perform(
        get("/isolated/simulator").with(user("viewer")))
    .andReturn();

List<String> values = result.getResponse().getHeaders(
    "Cross-Origin-Opener-Policy");

assertThat(values).containsExactly("same-origin");
```

This illustrative snippet requires importing `MvcResult`, `List`, and an assertion library (e.g., AssertJ). If a proxy adds headers **after** the application, `MockMvc` tests will not see that change; inspect final responses in staging.

### Are Default Headers Still Present?

If policy requires `X-Content-Type-Options: nosniff`, add a regression assertion:

```java
mockMvc.perform(get("/account/security").with(user("viewer")))
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"));
```

For HSTS, assert only when testing a real HTTPS response; never run an ordinary HTTP request and conclude the HSTS writer is broken.

## 14. Reactive Testing with WebTestClient

Corresponding example for `SecurityWebFilterChain`:

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/isolated/simulator")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.get().uri("/auth/popup-launcher")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy",
        "same-origin-allow-popups")
    .expectHeader().doesNotExist(
        "Cross-Origin-Embedder-Policy");

webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/account/security")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Referrer-Policy",
        "strict-origin-when-cross-origin");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. Verify **both values and scope**: `/isolated/**` must not accidentally receive the OAuth launcher's COOP, and the launcher page must not receive `COEP: require-corp` unless the app requires it.

### Header Tests Alone Do Not Prove Browser Support

`WebTestClient` and `MockMvc` can pass while target browsers:

- Do not support a given `Permissions-Policy` directive.
- Sever `window.opener` despite the app expecting a popup callback.
- Block CDN images lacking CORP under `COEP: require-corp`.
- Reject CORS responses due to credentials or preflight.

Therefore, combine **HTTP tests** with **browser integration tests** for behavior-affecting policies.

## 15. Browser Tests: Verifying Enforcement, Not Just Header Strings

### 15.1. COOP and OAuth Popups

In a test environment you control:

- Opener `http://localhost:8080/auth/popup-launcher`.
- Popup `http://localhost:9090/popup.html`.

Both URLs are cross-origin due to port, though they may be same-site. Test the opener response with:

```http
Cross-Origin-Opener-Policy: same-origin
```

and:

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

When the 9090 popup uses `unsafe-none`/no COOP, modern browsers can **sever opener** in the first case and **retain opener** in the second. Open the popup from a real click, inspect `window.opener` inside the popup, and check `window.closed`/`WindowProxy.closed` on the opener.

**Never treat a popup failing to open as proof of COOP**: browsers have popup blockers, DNS errors, redirects, or separate CSP rules.

### 15.2. COEP + CORP: `no-cors` Resources

Page A at `http://localhost:8080/isolated/demo` sends:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

and loads an image:

```html
<img
  id="publicImage"
  src="http://localhost:9090/public/logo.png"
  alt="Logo">
```

With a valid public PNG resource on origin 9090:

| 9090 resource header | Expectation in browser with `COEP: require-corp` |
| --- | --- |
| No CORP/CORS | `no-cors` image may be blocked. |
| `Cross-Origin-Resource-Policy: cross-origin` | May render, if CSP/MIME and other conditions permit. |
| Only `Access-Control-Allow-Origin` while image remains `no-cors` | Insufficient to substitute for CORP on `no-cors`. |

With `<img crossorigin="anonymous">`, the request switches to `cors` and requires valid CORS; `CORP: cross-origin` alone grants no CORS permission.

### 15.3. Permissions-Policy for Camera and Microphone

On a page not needing devices:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

In supporting browsers, you can inspect:

```javascript
const policy = document.permissionsPolicy ?? document.featurePolicy;
if (policy && typeof policy.allowsFeature === "function") {
  console.log("camera:", policy.allowsFeature("camera"));
  console.log("microphone:", policy.allowsFeature("microphone"));
}
```

An introspection API returning `true` only indicates **the policy does not block** the feature in that context; it does **not** prove the user granted permission. For meeting iframes, you still need `allow="camera; microphone"`, the parent header, inherited policies, HTTPS/secure context, hardware, and consent.

### 15.4. Cross-Origin Isolation Goal

```javascript
console.table({
  secureContext: window.isSecureContext,
  isolated: window.crossOriginIsolated
});
```

`crossOriginIsolated === true` is a useful signal for APIs requiring isolation, yet do not rely solely on two response headers to guarantee it: browser support, frame/ancestor contexts, and related conditions also matter. A page with proper COOP but missing compatible COEP can still report `false`.

## 16. Mistakes When Migrating from Legacy Codebases

### "Code worked in Spring Security 5.x, but classes are gone in 6.x"

Check whether the code uses `WebSecurityConfigurerAdapter`; this API was deprecated in 5.7 and removed in 6.0. Component-based configuration with `SecurityFilterChain` is the standard path for Servlet; Reactive uses `SecurityWebFilterChain`.

If there are custom Servlet filters/writers, review the `javax.servlet` → `jakarta.servlet` transition in the matching Spring Framework/Security ecosystem. Do not change only imports while overlooking dependency management, tests, and containers.

### "Copied the headers DSL from Servlet to WebFlux and the build failed"

Reactive builders differ from Servlet; use `ServerHttpSecurity`, `ServerHttpHeadersWriter`, and `SecurityWebFilterChain`. A DSL or enum sharing a policy name is **not guaranteed** to exist in both stacks. Choose a Reactive static writer when the policy is fixed and the API fits.

### "Header writer runs fine, yet iframe resources still break"

Verify **which response each header belongs on**. COEP on the parent page differs from CORP on resources; CSP `frame-ancestors`/XFO sit on the iframe response; Permissions-Policy can require conditions on both parent and iframe `allow`. Do not add an image's CORP to HTML expecting iframes/images to be permitted automatically.

### "Added Permissions-Policy, yet camera still opens on an older browser"

Not every browser/version supports every directive. Spring's writer merely sends an HTTP string; it cannot force an unsupported client to enforce the policy. Define supported browser matrices, test them, and add supplementary controls around permissions and device usage.

### "Upgrading Spring version automatically gives stricter CSP and COEP"

Never assume that. Default security headers can evolve across versions, yet **specific CSP/COEP values** usually must be chosen per application. Capture **expected baseline headers** in tests; compare before/after upgrades and make intentional changes.

### "Security chain only has `permitAll`, so HeaderWriter didn't run"

`permitAll()` does not make the security chain disappear; filters and header writers still run for responses belonging to that chain. Conversely, requests bypassing Spring Security (CDN/static proxies) never trigger Spring writers. Check **chain matching and actual request paths**, rather than inferring from `permitAll`.

### "Removed COEP in Java, yet production still returns `require-corp`"

A gateway/CDN may emit the header after Spring, or responses may be cached. Test via DevTools/HTTP responses against the final hostname, inspecting emission layers and cache invalidation before blaming the Java writer.

## 17. Verifiable Upgrade Process

When migrating from one Spring Security version to another, follow a repeatable process:

1. **Record baseline:** list document/asset/API routes and live response headers before upgrading, including errors/redirects.
2. **Confirm dependencies:** record exact resolved versions of Spring Boot, Spring Security, Servlet/Reactive, Java, and related libraries.
3. **Categorize writers:** default headers; dedicated DSLs; static writers; custom/proxy writers.
4. **Check API/Javadoc:** verify signatures, enums, deprecated methods, and differences between Servlet and Reactive.
5. **Do not change policies simultaneously with APIs:** first keep the **same header values** per route; introduce policy changes like `COEP: credentialless` in a separate step for clean diagnostics.
6. **Run HTTP tests:** verify status codes, header names/values, absence of duplicates, accurate route matching, and intact default protections.
7. **Run browser regressions:** COOP popups, COEP/CORP CDNs, CORS APIs, Permissions-Policy iframes, and `Referrer-Policy` navigations.
8. **Verify behind proxy/CDN:** especially HSTS over HTTPS, redirects, caching, CSP, COEP/CORP, and overlapping headers.
9. **Monitor and narrow rollback:** if an SDK breaks, adjust policy on the specific route/asset or grant a time-bound exception; never disable all security headers.

### Minimum Protection Test Matrix

| Scenario | Spring test | Browser / infrastructure test |
| --- | --- | --- |
| Documents needing isolation | `COOP: same-origin`, `COEP: require-corp` | `crossOriginIsolated`, asset graph, target browsers. |
| OAuth popup opener page | `COOP: same-origin-allow-popups` when needed | Popup/callback/redirects and `window.opener`, `state`/PKCE. |
| Public images/scripts | `CORP: cross-origin` on resource response if needed | `no-cors` and `cors` images, CSP, MIME, CDN. |
| Private images | `CORP: same-origin`, auth/authorization | Not rendered unauthorized cross-origin; not leaked via cache. |
| Regular pages | Referrer/Permissions Policy per design | `Referer`, `getUserMedia` in supporting browsers. |
| CORS API | ACAO/preflight for right origin, valid credentials | `fetch` readable only with right origin/permissions. |
| Default headers | `nosniff`, XFO/HSTS per requirements | Production HTTPS and final proxy responses. |

## 18. Applied Exercises

**Exercise A — Choosing a writer.** A Spring Security Servlet app must emit `Permissions-Policy: camera=(), microphone=()`, yet the current version lacks a `permissionsPolicy` DSL. Propose a configuration without upgrading immediately and list two checks to perform.

**Exercise B — Servlet to Reactive.** A developer copied `StaticHeadersWriter` and `HttpSecurity.headers(...addHeaderWriter(...))` into WebFlux. Name the classes/APIs that must change, and why changing `HttpSecurity` to `ServerHttpSecurity` alone is insufficient.

**Exercise C — Duplicate headers.** Production responses contain two `Cross-Origin-Opener-Policy` lines: `same-origin` and `same-origin-allow-popups`. MockMvc sees only `same-origin`. List the layers to inspect and how to establish a single policy owner.

**Exercise D — HSTS.** A team wants to use `StaticHeadersWriter("Strict-Transport-Security", "...")` on every HTTP/HTTPS response. Why does this warrant caution? Describe proper conditions and testing.

**Exercise E — COEP and CDN.** An HTML page sends `COEP: require-corp`, yet a cross-origin `no-cors` CDN image lacks `Cross-Origin-Resource-Policy`. Does adding `CORP: cross-origin` to the HTML response help? Where should it be added, or what alternative loading mode exists?

**Exercise F — Defaults and migration.** A project upgrades from Spring Security 5.x to 6.x, switching to `SecurityFilterChain`. Which tests should be written to prove default headers, custom headers, and route protections did not regress unintentionally?

**Exercise G — CORS.** A team uses a static writer `Access-Control-Allow-Origin: *` to fix an API needing cookies. Explain why this is invalid for credentialed CORS and describe the right configuration.

**Exercise H — Routing.** `COOP: same-origin-allow-popups` is needed only on `/auth/popup-launcher`; `/isolated/**` needs `same-origin` + `require-corp`. Design the chains with `@Order`, and write an assertion proving the launcher **does not unintentionally receive COEP**.

### Answer Hints

- **A:** use Servlet `StaticHeadersWriter` inside `headers(...addHeaderWriter(...))`, test headers and browser support; avoid duplicate writers.
- **B:** use `ServerHttpSecurity`, `SecurityWebFilterChain`, `StaticServerHttpHeadersWriter`, `addWriter`, and Reactive matchers.
- **C:** inspect Java writers/DSLs, filters/web filters, proxies/ingress/CDN, and caches; designate one header emission source.
- **D:** HSTS belongs on valid HTTPS; evaluate TTL/subdomains/preload, reverse proxies, and real HTTPS tests.
- **E:** CORP belongs on the **CDN image response**; optionally switch the image to `cors` with `crossorigin` and valid ACAO if suitable.
- **F:** test default headers, custom headers, specific routes, duplicates, HSTS over HTTPS, auth/CSRF, and browser flows.
- **G:** with credentials, specify explicit allowed origins and `Access-Control-Allow-Credentials: true` when business requires, use CORS infrastructure, and preserve authorization/CSRF/cookies.
- **H:** route `/isolated/**` before launcher, then fallback; MockMvc/WebTestClient assert `Cross-Origin-Embedder-Policy` does not exist on the launcher in app-writer-only environments.

## 19. Pre-Merge Checklist

For every critical header:

1. **Correct HTTP name and value?** `Permissions-Policy` syntax differs from CSP; `CORP` uses `same-origin`/`same-site`/`cross-origin`, never `none`.
2. **Right response?** COOP/COEP usually belong on documents; CORP on resources; CORS on target endpoints/resources.
3. **Right framework?** `HeaderWriter`/`HttpSecurity` for Servlet; `ServerHttpHeadersWriter`/`ServerHttpSecurity` for Reactive.
4. **Right version?** Methods/enums/constructors exist in resolved dependencies; no APIs taken blindly from newer blogs.
5. **Default headers preserved?** Never use `headers(...disable())` to fix a single header.
6. **No duplicates?** Writers, DSLs, filters, gateways/CDNs do not emit conflicting values.
7. **Right chain?** Matchers and `@Order` line up; never expect headers to inherit across chains automatically.
8. **Browser semantics verified?** Passing MockMvc/WebTestClient still requires testing popups, iframes, CDN/CORS, and browser support.
9. **Other defense layers intact?** Authentication, CSRF, server permissions, CSP, cookie sessions, HSTS, and HTTP firewall remain active.
10. **Upgrade/retirement plan?** Every legacy exception has an owner, evidence, and removal roadmap.

## 20. Conclusion

**`HeaderWriter` and `ServerHttpHeadersWriter` are tools for emitting HTTP response headers, while actual security impact is determined by concrete policies and browsers.** Across different Servlet/WebFlux versions, do not force a DSL copied from the internet; verify your dependencies, builder support, and pick the **right dedicated DSL or static writer**.

For the headers in the **Browser Permissions and Isolation** chapter, keep clear distinctions in mind: **COOP protects window relationships**, **COEP enforces embedding/loading requirements**, **CORP lives on resource responses**, **CORS needs proper request/preflight handling**, **Permissions-Policy limits API capabilities**, and **Referrer-Policy limits source URL details**. These policies complement CSRF, CSP, HSTS, and session security rather than replacing them.

The sustainable workflow is **pick the right header → right writer/framework/version → right route/response → HTTP readback/tests → browser verification → proxy/CDN verification**, with controlled exceptions and without weakening default security headers.

### References

- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers, CSP, referrer, and configuring HTTP headers in Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): APIs and configuring response headers in WebFlux.
- [Spring Security — API documentation](https://docs.spring.io/spring-security/site/docs/current/api/): look up `HeaderWriter`, `StaticHeadersWriter`, `ServerHttpHeadersWriter`, and builders per version.
- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy): syntax and compatibility of feature directives.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): opener and top-level window isolation.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): cross-origin resources, `require-corp`, and `credentialless`.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): resource response policy.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and response sharing policy.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): source URL disclosure and policy values.
