# Static Resource Paths and Defense Layers That Still Apply

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions; Servlet and Reactive WebFlux configuration, web attack testing, and deployment conflict diagnostics.  
> **Scenario:** Unauthenticated users still need to load CSS, JavaScript, fonts, images, and the login page. You need to allow anonymous access at authorization without inadvertently stripping HTTP defenses or breaking caching/CDN strategies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **public URL paths**, **classpath/filesystem file locations**, **resource handlers**, **security matchers**, and **post-reverse-proxy-rewrite paths**.
2. Explain why static resources normally use **`permitAll()` inside a security chain** instead of Servlet `web.ignoring()` or leaving requests unmatched by any chain.
3. Analyze which layers still matter for static responses: HTTP firewall, security headers, CSP, HSTS, CORS when needed, authentication/CSRF per request type, and session policy.
4. Design distinct cache policies for fingerprinted/versioned assets, HTML, and user-specific data; understand how they interact with Spring Security's default cache headers.
5. Contrast the effect of CSP on **HTML documents** with CSP on standalone CSS/JS/JSON files, and troubleshoot `nosniff` when MIME types are wrong.
6. Design safely for images, SVGs, HTML, or user-uploaded files; prevent a "public static" area from becoming an active-content execution vector or leaking internal files.
7. Configure Spring MVC/Servlet and Spring WebFlux/Reactive for static resource handlers, security chains, and cache headers.
8. Write MockMvc, WebTestClient, and end-to-end HTTP checks over HTTPS/CDNs to verify policies actually apply.

## 2. A "Static" Resource Is Still an HTTP Response

Static resources are contents typically served verbatim or changing infrequently across requests: `.css`, `.js`, `.woff2` fonts, `.png` images, `favicon.ico`, source maps, downloadable files, or an SPA's HTML shell. "Static" describes **how content is served**, not that the resource is inherently safe.

For example, a browser at `https://app.example.com/login` fetches:

```http
GET /assets/app.2c9a51.css HTTP/1.1
Host: app.example.com
Accept: text/css,*/*
```

Hypothetical response:

```http
HTTP/1.1 200 OK
Content-Type: text/css
X-Content-Type-Options: nosniff
Cache-Control: public, max-age=31536000, immutable
Strict-Transport-Security: max-age=31536000

:root { color-scheme: light; }
```

This request needs no session to identify a user, yet security questions still arise:

- Does the URL match only the **static zone**, or could an overly broad pattern capture `/admin/**`?
- Could the resource handler accidentally read files outside permitted directories?
- Does the browser receive the right MIME type, `nosniff`, document CSP, and proper TLS/HSTS?
- Is the asset genuinely **immutable** enough for long-term caching?
- Might a reverse proxy/CDN alter headers or cache private content?
- Does the resource contain malicious scripts, credentials, debug builds, or sensitive source maps?

**Conclusion:** Allowing anonymous access to CSS/JS is an **authorization** requirement, not a reason to discard the entire HTTP security pipeline.

## 3. Three Path Layers to Identify Before Configuring

In Spring Boot, you cannot infer security policy solely from the `static` folder on disk. Distinguish these three layers clearly:

| Layer | Example | Who decides |
|---|---|---|
| **URL requested by browser** | `/assets/app.2c9a51.css` | HTML/CSS/JS, CDN URL, gateway prefix |
| **Resource handler mapping** | `/assets/**` → `classpath:/static/assets/` | Spring MVC `ResourceHttpRequestHandler` or WebFlux resource handler |
| **Security chain and matchers** | `securityMatcher("/api/**")`, browser fallback, `requestMatchers("/assets/**").permitAll()` | `FilterChainProxy` / `WebFilterChainProxy` and authorization policy |

Example flow:

```mermaid
flowchart TD
    A["Browser GET https://app.example.com/assets/app.css"] --> B["Reverse proxy / HTTPS"]
    B --> C["Spring HTTP security proxy"]
    C --> D{"Security chain matches?"}
    D -- "Browser fallback" --> E["CORS / headers / CSRF / auth / authorization"]
    E --> F{"GET /assets/** permitAll?"}
    F -- "Yes" --> G["MVC / WebFlux resource handler"]
    G --> H["classpath:/static/assets/app.css"]
    H --> I["200 + Content-Type + cache headers + security headers"]
    D -- "No chain" --> J["Resource handler without chain security filters"]
```

The resource handler path determines **which file is served**; security chain matchers determine **whether the request passes through security filters**. The fact that a handler finds a file does not prove authentication/authorization ran.

### 3.1. Common Static Locations in Spring Boot

In standard Spring Boot default configurations, apps can serve static resources from classpath locations such as:

```text
classpath:/static/
classpath:/public/
classpath:/resources/
classpath:/META-INF/resources/
```

Example:

```text
src/main/resources/static/
    index.html
    favicon.ico
    assets/
        app.2c9a51.css
        app.64b32f.js
        logo.svg
```

When the default static path mapping is `/**`, `classpath:/static/assets/app.2c9a51.css` is accessible via `GET /assets/app.2c9a51.css`. The URL **does not include** `/static/` simply because the file sits inside `static`.

However, actual mapping depends on Boot/Spring settings such as `spring.mvc.static-path-pattern`, `spring.webflux.static-path-pattern`, `spring.web.resources.static-locations`, custom resource handlers, and framework version.

**Do not treat the classpath list above as a guarantee every app exposes them.** When auditing security, inspect the actual HTTP URLs and registered resource handlers.

### 3.2. A Resource Handler Does Not Mean Public Authorization

A `/assets/**` handler may let the server locate CSS/JS while Spring Security still blocks anonymous requests before the handler. Conversely, authorization may `permitAll("/assets/**")` while the handler finds no file and returns 404.

Consequently:

- **403/302/401** can come from security filters before the handler.
- **404** can come from the resource handler even after authorization permitted access.
- **200** can come from a resource handler inside a chain—or from a resource outside any chain.
- **Present security headers** can come from the chain **or** a proxy/CDN, which alone does not prove which chain ran.

To diagnose accurately, inspect the security chain, handler mapping, and final response together.

## 4. Servlet: Path to Static Resources Through `FilterChainProxy`

In Spring MVC on the Servlet stack, `DelegatingFilterProxy` typically connects the Servlet filter chain to Spring Security's `FilterChainProxy` bean. The proxy picks the first matching `SecurityFilterChain`.

```mermaid
flowchart TD
    R["GET /assets/app.css"] --> P["Servlet container"]
    P --> D["DelegatingFilterProxy / FilterChainProxy"]
    D --> F{"Permitted by HttpFirewall?"}
    F -- "No" --> X["Rejected response before security filters"]
    F -- "Yes" --> M{"Which chain matches?"}
    M -- "Browser fallback" --> H["HeaderWriterFilter and other filters"]
    H --> A{"Authorization: GET /assets/** ?"}
    A -- "permitAll" --> RH["ResourceHttpRequestHandler"]
    RH --> FILE["Read file from classpath/resource location"]
    FILE --> RESP["HTTP response headers and body"]
    M -- "No chain" --> GAP["Handler runs without selected security filters"]
```

Key takeaways:

- `HttpSecurity.securityMatcher(...)` defines a chain's scope; a chain matching only `/api/**` **does not protect** `/assets/**`.
- `authorizeHttpRequests(...requestMatchers("/assets/**").permitAll())` is evaluated **only after the request enters that chain**.
- `HeaderWriterFilter` inside the chain adds security headers to both static responses and early rejections.
- `CsrfFilter` by default does not require a token on GET/HEAD; **that is no reason to drop the filter** on static requests.
- `StrictHttpFirewall` can reject abnormal URLs before the handler searches for files. Never relax the firewall just to accommodate bizarre URL encodings.

### 4.1. Do Not Place Static Rules in the Wrong Chain

Broken configuration example:

```java
@Bean
@Order(1)
SecurityFilterChain apiOnly(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/assets/**").permitAll()
            .anyRequest().authenticated())
        .build();
}
```

The `/assets/**` rule **will never make assets public** inside a chain matching only `/api/**`. Without a browser/fallback chain, asset requests sit outside Spring Security HTTP protection. With a fallback requiring authentication, assets return 302/401.

The right approach is to identify **which chain actually receives `/assets/**`** and put the authorization rule inside that chain.

### 4.2. Convenient Spring Boot Matchers Do Not Replace URL Auditing

Some Spring Boot lines include the Servlet helper `PathRequest.toStaticResources().atCommonLocations()` for standard static locations. It is a **convention-based** helper that may miss custom `/assets/**` folders, management paths, or custom resource mappings.

Example in Servlet environments where supported:

```java
import org.springframework.boot.autoconfigure.security.servlet.PathRequest;

// Inside authorizeHttpRequests of the appropriate chain:
.requestMatchers(PathRequest.toStaticResources().atCommonLocations())
    .permitAll()
```

Never copy this Servlet matcher into WebFlux configurations, and never assume it covers every custom static path automatically. For explicit URL zones, `requestMatchers(HttpMethod.GET, "/assets/**")` paired with real mapping tests is easier to control.

## 5. `permitAll()` vs. `web.ignoring()`: A Critical Distinction for Assets

| Design approach | Can anonymous users load assets? | Do chain security filters run? | Notable consequences |
|---|---|---|---|
| `/assets/**` set to `permitAll()` in matching chain | Yes, if handler exists and no earlier filter blocks | **Yes** | Header writer, CORS/CSRF policies, firewall, and other filters still run |
| Servlet `web.ignoring().requestMatchers("/assets/**")` | Possibly | **No** chain security filters run for ignored matchers | Chain header writer is skipped; proxy/container/gateway layers may remain |
| No `SecurityFilterChain` matches asset | Possibly | **No** security chain applies | Authentication/headers/CSRF gaps unless covered by another layer |
| Asset served directly by CDN, never hitting app | Yes | No Spring Security application chain involved | Enforce headers/cache/TLS at the CDN, not only backend |

**Practical recommendation:** When assets are served **by the Spring application**, use `permitAll()` inside an appropriate security chain unless there is an explicitly evaluated reason to skip security filters. Bypassing the chain is not a default optimization.

### 5.1. Why Can `web.ignoring` Strip Headers?

Servlet `web.ignoring()` skips security filters for requests matching the ignore rule. Consequently, `HeaderWriterFilter` in the chain does not write Spring Security's `X-Content-Type-Options`, CSP, HSTS, or cache-control headers on that response.

Two critical caveats:

1. A reverse proxy/CDN or another Servlet filter might still add those headers. **Seeing a header present does not prove Spring Security ran.**
2. Skipping security filters **does not necessarily bypass all `FilterChainProxy`/HTTP firewall checks**, depending on integration. Do not interpret ignoring as bypassing containers or proxies altogether.

### 5.2. Should Static Paths Restrict HTTP Methods?

Normally CSS/JS/fonts/images are read via GET or HEAD. If `/assets/**` ever overlaps an endpoint handling POST/DELETE, `requestMatchers("/assets/**").permitAll()` for **every method** can be overly permissive.

A tighter design:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/assets/**").permitAll()
    .requestMatchers(HttpMethod.HEAD, "/assets/**").permitAll()
    .requestMatchers("/assets/**").denyAll()
    .anyRequest().authenticated())
```

This is an **authorization policy** and does not replace resource handler configuration. For cross-origin asset CORS preflights, configure the CORS filter so OPTIONS runs **before authorization** when cross-origin GET is intended.

### 5.3. Do Not Force One Policy Onto Every Public Response

A public asset may not need a session yet still needs nosniff and HSTS. A public HTML document needs an appropriate CSP. A font loaded from a CDN may need CORS headers. These responses **do not necessarily share identical header sets**, even though all use `permitAll()`.

Choose policies by **resource type + origin + client usage**, never by a blanket label like "static = one protection level."

## 6. Which Defense Layers Still Add Value on Static Responses?

| Layer | Worth evaluating for static? | Specific significance |
|---|---|---|
| **HTTP firewall / URL normalization** | Yes | Blocks encoded or unnormalized paths that matchers and resource handlers could interpret differently |
| **HTTPS/TLS** | Yes | Protects data integrity and confidentiality in transit—especially vital for JavaScript/CSS |
| **HSTS** | Yes on valid HTTPS origins | Instructs browsers to enforce HTTPS on future visits; `includeSubDomains` requires evaluating every subdomain |
| **`X-Content-Type-Options: nosniff`** | Yes | Prevents browsers from sniffing wrong MIME types; requires accurate server `Content-Type` |
| **CSP** | Especially on HTML documents | Restricts script/style/font/iframe and active content sources per document policy |
| **Frame protection** | Especially on documents | `frame-ancestors`/frame headers prevent unauthorized framing |
| **CORS** | When resources load cross-origin under CORS rules | Origin/method/header allowlists; fonts and module scripts have specific rules |
| **CSRF** | Per method and credentials | Normal static GETs do not mutate state; POST endpoints sharing a namespace require proper checks |
| **Authentication/authorization** | May be needed for private assets | Not every "static" file is public; private documents and sensitive avatars require authorization |
| **Caching** | Very important | Fingerprinted assets cache long-term; HTML and user-specific content require different rules |
| **Session/cookie scope** | Needs review | Public assets need not create sessions; same-origin cookies may still be attached by browsers |
| **Observability and rate limiting** | Per infrastructure | Detects anomalous traffic without logging sensitive credentials |
| **`Content-Disposition`** | For untrusted file downloads | Forces download rather than inline active HTML/SVG rendering where appropriate |
| **Resource isolation** | For user-uploaded files | Avoids serving active content on the app's authenticated origin and prevents out-of-root file access |

A security chain with `permitAll()` **does not automatically enable all these layers**. It simply keeps configured filters active. For example, CSP must be configured explicitly, CORS needs a matching source, and user uploads need dedicated handling beyond HTTP matchers.

## 7. CSP for HTML Pages and Assets: Avoiding Scope Misconceptions

CSP is typically delivered on the **HTML document** rendered by the browser, for example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

When the `/login` document includes:

```html
<link rel="stylesheet" href="/assets/app.2c9a51.css">
<script defer src="/assets/app.64b32f.js"></script>
```

the browser uses the **CSP of the `/login` document** to govern loading and executing those assets. A CSP header on the CSS/JS asset itself **does not control** the CSP of the document embedding it.

Conversely, if `GET /login` sits outside any chain and receives no CSP from the edge, the document lacks browser CSP protection even if every CSS/JS asset returns 200.

### 7.1. Choosing Directives Matching the Real Frontend

An illustrative baseline:

```text
default-src 'self';
script-src 'self';
style-src 'self';
img-src 'self' data:;
font-src 'self';
connect-src 'self';
object-src 'none';
base-uri 'self';
frame-ancestors 'none'
```

These illustrative directives **block inline scripts/styles** as well as cross-origin CDNs, fonts, or APIs. Before enforcing:

1. Inventory all script, style, font, image, worker, API, and WebSocket origins actually required.
2. Author appropriate policies; prefer nonces/hashes for legitimate inline scripts over broad `unsafe-inline`.
3. Use `Content-Security-Policy-Report-Only` to observe violations where helpful.
4. Check console/network behavior on the login page, SPA shell, and error pages.
5. Keep generated headers and HTML synchronized; script tag `nonce` attributes must match the response header nonce.

**Never use CSP as a substitute for file access control.** If a source map or secret file is publicly exposed, another page's CSP does not make that file confidential.

### 7.2. Subresource Integrity (SRI) Is a Separate Layer from CSP

When loading JavaScript/CSS from an external CDN, you can attach an integrity hash:

```html
<script
  src="https://cdn.example.com/lib-v1.min.js"
  integrity="sha384-ACTUAL_COMPUTED_HASH_VALUE"
  crossorigin="anonymous"></script>
```

This is a **structural template**: the placeholder hash is invalid for deployment. Compute the integrity value from the exact authorized file bytes and update it whenever the file changes.

SRI lets browsers verify fetched subresource bytes match the expected hash; CSP restricts allowed origins; HTTPS protects transit. All three complement each other without replacing authentication/authorization or build-pipeline integrity.

### 7.3. Error Pages Need Security Headers Too

`/error` or HTML `404` pages are rendered as documents by browsers. Passing them through the browser security chain lets headers attach to error responses too. If errors are synthesized by a gateway/CDN ahead of the backend, the app's Spring Security cannot add headers to those responses.

When deploying an SPA with an `index.html` fallback, check the CSP and cache policy on the **HTML shell** served for deep links like `/dashboard/settings`. A fallback URL returning HTML may not match `/assets/**`, so simply "permitting assets" is not enough.

## 8. HSTS, `nosniff`, and MIME Types: Configuring Each Purpose Properly

### 8.1. HSTS Works Only Over Valid HTTPS

Header:

```http
Strict-Transport-Security: max-age=31536000
```

Browsers accept HSTS only over valid HTTPS, applying it to the origin/host per HSTS semantics. When TLS terminates at a reverse proxy and the backend sees plain HTTP, Spring Security's header writer may not see the request as secure by default.

Choose the solution matching your topology:

- Manage HSTS at the TLS-terminating edge, or
- Forward the scheme via forwarded headers **strictly from trusted proxies** so the backend recognizes HTTPS accurately.

Never add `includeSubDomains` casually if legacy subdomains still serve HTTP only; that policy can lock browsers out of systems not yet supporting HTTPS.

### 8.2. `nosniff` Requires an Accurate `Content-Type`

For a CSS asset:

```http
Content-Type: text/css
X-Content-Type-Options: nosniff
```

For JavaScript, `Content-Type` must be a browser-supported JavaScript MIME type. If a CDN serves CSS as `text/plain` or JavaScript as `application/octet-stream`, browsers refuse to execute/apply them when `nosniff` is active. **Never disable `nosniff` to "fix broken assets"**; fix MIME mappings on the server/CDN.

Verify in DevTools Network:

- Response status and `Content-Type`.
- `X-Content-Type-Options`.
- Whether the URL accidentally returned an HTML error page instead of CSS/JS.
- Whether the CDN assigns `Content-Type` accurately by extension/content.

A misconfigured SPA fallback can return `index.html` (HTML) for a missing `/assets/app.js`; the browser blocks the script due to MIME mismatch. That signals fixing the URL or resource fallback, not removing security headers.

## 9. CORS for Static Resources: Configure Only When Cross-Origin

Most static assets are loaded **same-origin** with HTML and need no dedicated CORS policy. Certain cases do require CORS:

- Fonts loaded from `https://static.example.com` inside CSS served by `https://app.example.com`.
- Cross-origin JavaScript ES modules.
- JavaScript `fetch()` retrieving JSON, icons, or fonts from a separate host.
- Pages using `crossorigin` and SRI with CDN resources.
- Images drawn onto a `<canvas>` where client code reads pixel data.

Example request:

```http
GET /fonts/app.woff2 HTTP/1.1
Host: static.example.com
Origin: https://app.example.com
```

CORS response:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Cross-origin policies should use an explicit allowlist; **avoid enabling `allowCredentials(true)` for public fonts/assets when cookies/credentials are unneeded**, and avoid sending cookies to static domains. If a static host serves public content to all origins without credentials, a wildcard may fit the threat model—still verify caching, browser behavior, and data exposure goals.

### 9.1. CORS Does Not Protect Private Static Files

A public URL can still be fetched via non-browser clients even when CORS blocks browser JavaScript from reading the response. **CORS is not authentication.** If a file is meant only for logged-in users, enforce server-side authorization, short-lived signed URLs, or private asset delivery.

### 9.2. Do Not Bypass Preflight to "Fix CORS Errors"

Browsers may send an OPTIONS preflight when custom headers or methods are used:

```http
OPTIONS /assets/data.json HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

If served through Spring Security, preflights should traverse a chain with the right CORS filter/source. Excluding `OPTIONS /assets/**` from the security chain prevents the CORS filter from handling the request.

Cross-origin font GETs usually do not trigger a preflight yet still require valid CORS response headers. Verify both actual GET responses and preflights whenever clients trigger them.

### 9.3. CORS, CORP, and COEP Are Not Synonyms

Headers such as `Cross-Origin-Resource-Policy` (CORP), `Cross-Origin-Embedder-Policy` (COEP), and `Cross-Origin-Opener-Policy` (COOP) address isolation concerns distinct from CORS. When cross-origin isolation is enabled, a CDN asset can be blocked **even if `curl` downloads it fine**.

Confirm the exact requirement (such as enabling cross-origin isolation) and configure document headers and resource responses together. Never sprinkle these headers blindly without testing their impact on frontend images, fonts, scripts, and CORS.

## 10. Cache Policy: Fingerprinted Static Files Differ from Private HTML

Assets with content-hashed filenames:

```text
/assets/app.2c9a51.css
/assets/app.64b32f.js
```

are normally safe to cache long-term **if filenames change whenever content changes**. Responses can use:

```http
Cache-Control: public, max-age=31536000, immutable
```

By contrast, an HTML shell `/index.html` or `/login` can change content or point to new asset hashes. Caching HTML too long leaves clients requesting deleted old JS files. Private documents and user-specific HTML need stricter policies, such as `no-store` where appropriate.

| Resource type | Typical caching strategy | What to avoid |
|---|---|---|
| Content-hashed CSS/JS | Public, long max-age, immutable | Reusing filenames when content changes |
| Versioned fonts/images | Long cache if immutable and public | CDN serving mutated content at the same URL |
| `index.html` / SPA shell | Frequent revalidation or short max-age | Long HTML caching pointing to stale deployed assets |
| Login page with CSRF token | Usually not publicly cached | Caching token- or session-specific HTML |
| Account/user data pages | `private`/`no-store` per sensitivity | CDN caching private content and serving across users |
| User-specific downloads | Authorized, restricted cache, signed URLs if needed | Guessable public URLs or shared caches holding private files |
| Production source maps | Deliberate decision whether to publish | Exposing internals, secrets, or unintended source |

### 10.1. Spring Security Default Cache Headers Can Affect Static Files

Spring Security can add cache-control headers to avoid caching sensitive responses. For static assets requiring long-term caching, configure **the resource handler or proxy/CDN** to emit the right policy and verify final responses.

Several Spring Security cache-control writers avoid overwriting when cache headers are already present, yet never rely blindly on that assumption across all versions, chains, and proxies. Test against your actual Spring Security version and live responses.

Never disable cache-control header writing **app-wide** just to cache CSS, as that risks exposing private pages to caching. Separate policies by resource path or at the static serving layer and test against leakage.

### 10.2. CDNs Can Serve Assets Before Requests Reach Spring Security

```mermaid
flowchart LR
    B["Browser"] --> E{"Edge/CDN cache"}
    E -- "Hit" --> R["Response from CDN with edge/cache headers"]
    E -- "Miss" --> A["Spring Boot static resource handler + security chain"]
    A --> E
```

On a cache hit, Spring Security **does not execute for that request**. That is fine if the CDN serves legitimate public assets with proper TLS and security headers. However, if a CDN accidentally caches a private response or strips required headers, backend configuration cannot fix cached hits.

Distinguish **origin behavior** from **edge behavior** in tests. CDN cache keys must account for path, version, `Vary`, and related factors; avoid caching responses varying by `Cookie`/`Authorization` without an explicit, verified design.

## 11. Spring MVC: Explicit Resource Handler Configuration

If the app serves `src/main/resources/static/assets/`, you can configure handler mappings and caching:

```java
package example.web;

import java.time.Duration;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ServletStaticResourceConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            // Use long caching only when files are truly
            // fingerprinted/hashed and immutable by URL.
            .setCacheControl(CacheControl.maxAge(Duration.ofDays(365))
                .cachePublic()
                .immutable());
    }
}
```

**Caching caveat:** This applies long-term caching to **all of `/assets/**`**; use it only if your build guarantees every file under that prefix is versioned/immutable. If `/assets/runtime-config.json` changes without changing its filename, it **must not** be cached for 365 days. Split URL prefixes/cache policies or use shorter lifetimes for non-fingerprinted files.

### 11.1. Remember That Handlers and Security Chains Are Two Separate Places

`addResourceHandlers("/assets/**")` tells MVC to serve files from `classpath:/static/assets/`. It **does not** automatically add `permitAll` in Spring Security. Both must be configured coherently.

A resource handler returning 404 when a file is absent is distinct from Spring Security returning 401/302 before the handler executes.

### 11.2. Do Not Let Asset Paths Collide with Business Routes

Avoid overly broad static handlers or `/**` mappings without understanding handler mapping order, SPA fallbacks, and other controllers. A fallback serving `index.html` for every unknown URL can mask 404s on static assets, causing browsers to receive HTML at a `*.js` URL.

You can partition cleanly:

```text
/assets/**          Build-generated CSS, JS, fonts, images
/index.html         SPA shell
/api/**             Business API
/uploads/**         User-uploaded content (separate policy)
```

This layout is illustrative, not mandatory. What matters is partitioning **trust level, cache policy, authorization, and content type** consistently.

## 12. Spring MVC: Configuring Security Chains for Public Assets

Example app serving Bearer JWT APIs under `/api/**` alongside browser pages and static resources elsewhere:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ServletStaticSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // No securityMatcher: fallback.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/assets/**", "/webjars/**",
                    "/favicon.ico", "/robots.txt").permitAll()
                .requestMatchers(HttpMethod.HEAD,
                    "/assets/**", "/webjars/**",
                    "/favicon.ico", "/robots.txt").permitAll()
                .requestMatchers(
                    "/assets/**", "/webjars/**").denyAll()
                .requestMatchers(
                    "/login", "/index.html").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "style-src 'self'; img-src 'self' data:; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }
}
```

**Key points:**

- The API chain comes first, handling only `/api/**`. Disabling CSRF here makes sense only when the API **does not** accept browser auto-sent credentials; requires valid JWT decoder/dependencies.
- The browser chain acts as fallback, holding security header writers and CSRF for forms/sessions.
- Anonymous GET/HEAD to static resources pass authorization, while the filter chain **still runs**.
- Other HTTP methods on `/assets/**` or `/webjars/**` are denied at authorization; the CSRF filter may reject unsafe methods **before** authorization, so a 403 alone does not prove `denyAll` ran.
- `/login` and `/index.html` are public so the login page and SPA shell receive proper CSP.
- If the app has favicons outside `/favicon.ico` or static assets under another prefix, update matchers and test real URLs; never assume `/assets/**` covers everything.

**Prerequisites:** Requires Spring Security, OAuth2 Resource Server/JWT dependencies, JWT decoder, user store, handlers, and actual static files. This is an architectural template; DSL APIs and default headers may vary across Spring Security versions.

### 12.1. Why Not Use `web.ignoring()` for CSS?

If you configure:

```java
@Bean
WebSecurityCustomizer ignoreStatic() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**", "/webjars/**");
}
```

then chain security filters do not run for those resources. If you want Spring Security's CSP/HSTS/nosniff/cache policies, this behaves completely differently from `permitAll()`. Headers might still arrive from a CDN, proxy, or another Servlet filter, yet you should never assume so without checking.

**Never combine ignore and `permitAll` on the same URL expecting `permitAll` to restore filter coverage**: ignored requests are excluded from security filters before authorization.

### 12.2. When a CDN Owns All Static Assets

If CSS/JS are served directly from `https://static.example.com/assets/...` by a CDN, those requests **never hit `app.example.com`'s Servlet filter chain**. Security policies at the CDN, TLS, response headers, and cache keys become the primary scope to audit. There is no need to add `web.ignoring` in a backend for URLs the backend never receives.

Conversely, when a CDN cache miss reaches the backend, the origin response must still deliver accurate `Content-Type`, CORS, cache-control, and security headers for its role.

## 13. WebFlux: ResourceHandler and SecurityWebFilterChain

WebFlux does not use Servlet `HttpSecurity` or `SecurityFilterChain`. Static files are served by WebFlux's resource handler, and Spring Security enforces `SecurityWebFilterChain` selected by `WebFilterChainProxy`.

### 13.1. Reactive Resource Handler

```java
package example.web;

import java.time.Duration;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.reactive.config.ResourceHandlerRegistry;
import org.springframework.web.reactive.config.WebFluxConfigurer;

@Configuration
public class ReactiveStaticResourceConfig implements WebFluxConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(CacheControl.maxAge(Duration.ofDays(365))
                .cachePublic()
                .immutable());
    }
}
```

Here `ResourceHandlerRegistry` belongs to **`org.springframework.web.reactive.config`**, distinct from Spring MVC's identically named class. The handler still applies long caching across all of `/assets/**`; ensure every file under that prefix is truly immutable.

### 13.2. Reactive Security Chain

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
public class ReactiveStaticSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET,
                    "/assets/**", "/webjars/**",
                    "/favicon.ico", "/robots.txt").permitAll()
                .pathMatchers(HttpMethod.HEAD,
                    "/assets/**", "/webjars/**",
                    "/favicon.ico", "/robots.txt").permitAll()
                .pathMatchers("/assets/**", "/webjars/**").denyAll()
                .pathMatchers("/login", "/index.html").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "style-src 'self'; img-src 'self' data:; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }
}
```

**Differences from Servlet:**

- `ServerHttpSecurity` builds `SecurityWebFilterChain`; `ServerWebExchangeMatcher` selects chains by exchange.
- `HttpHeaderWriterWebFilter` writes headers following the reactive response lifecycle, completing before HTTP commit.
- `ReactiveSecurityContextHolder` propagates authentication in Reactor Context; never read ThreadLocal `SecurityContextHolder` as in default Servlet code.
- `NoOpServerSecurityContextRepository` on the API chain stops Spring Security from reading/saving context in `WebSession` via that repository; it does not prevent other components from creating a `WebSession`.
- Both WebFlux functional routers and annotated controllers sit behind the security WebFilter chain, so a new dynamic route placed under `/assets/**` would still hit static policy. Avoid URL namespace collisions.

**Caution:** If an API chain declares `securityMatcher("/api/**")` without a browser fallback, `/assets/**` receives no security WebFilters from the API chain. `anyExchange().permitAll()` inside the **API chain** cannot open scope for `/assets/**`.

## 14. CORS for a Dedicated Static Host: Scoped Configuration Example

If an app loads fonts from a separate-origin Spring WebFlux static server, you can provide a CORS source scoped to the font path.

Example Spring WebFlux config when WebFlux serves the fonts directly:

```java
@Bean
CorsConfigurationSource fontCorsSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "HEAD"));
    cors.setAllowedHeaders(List.of("*"));
    cors.setAllowCredentials(false);
    cors.setMaxAge(1800L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/fonts/**", cors);
    return source;
}
```

Imports:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;
```

For this source to take effect in Spring Security WebFlux, attach it to **the chain handling `/fonts/**`** via `cors(cors -> cors.configurationSource(fontCorsSource()))`, or use a controlled global reactive CORS filter. Ensure a chain/fallback covers the font path.

**Adjust to real needs:** Public fonts rarely need arbitrary custom request headers. `setAllowedHeaders(List.of("*"))` illustrates the API here, though narrowing allowed headers when clients send known headers is safer. Static hosts needing no cookies should not enable credentials.

Servlet has the matching setup with `org.springframework.web.cors.CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` (**without `.reactive`** in the package), wired into `HttpSecurity.cors(...)` on the appropriate chain.

### 14.1. Difference Between CORS and Public Paths

A public file `/fonts/app.woff2` can be downloaded via curl from anywhere. CORS governs **browser JavaScript/subresource access** per policy; it does not make a file private.

If a font is licensed strictly to paying customers or a download contains private data, never rely on CORS to block access. Implement proper access control, signed URLs, or private resource authorization.

## 15. Uploaded Files Should Never Share the Public Static Zone by Default

A dangerous vulnerability arises when uploads are written straight to the same origin and directory served by the static resource handler:

```text
POST /upload               (user uploads file)
          ↓
/static/assets/user.svg     (published as a trusted asset)
          ↓
GET /assets/user.svg        (browser loads from app origin)
```

Even when users upload "only images," files such as HTML, SVG, PDF, or other active types can execute scripts or dangerous behaviors depending on browser rendering, viewers, and `Content-Type`. Serving attacker-controlled content **from the same origin as the authenticated app** amplifies XSS and content-injection risk.

### 15.1. Controls at the Upload and Serving Layers

1. Separate **trusted build assets** from **untrusted user content**; never share `/assets/**`.
2. Restrict accepted file types to business requirements; inspect actual content rather than trusting client-supplied extensions or MIME headers.
3. Store files in locations the server cannot accidentally execute or expose outside allowed paths.
4. Generate safe server-controlled filenames/paths; guard against path traversal, overwrites, and collisions.
5. Set accurate `Content-Type`, enforce `nosniff`, and consider `Content-Disposition: attachment` for active or untrusted files.
6. If untrusted content must render inline, consider **a separate cookieless origin**, CSP sandboxing, or sandboxed iframes where appropriate.
7. Enforce upload/download size, count, and rate limits; add malware scanning when the threat model demands it.
8. Define explicit authorization: public avatars differ from private invoices/documents. Never apply `permitAll("/uploads/**")` if the namespace holds private files.

**Important:** Setting `X-Content-Type-Options` or CSP on responses does not replace file-type validation, storage isolation, and authorization. Never use "it's static" as an excuse to make all uploads public.

### 15.2. Public Paths Can Unintentionally Leak Sensitive Files

Files to watch for during build/packaging:

```text
/assets/app.js.map
/assets/debug.html
/assets/runtime-config.json
/assets/.env
/assets/private-key.pem
/assets/backup.zip
```

These are **risk-inventory examples**, not a claim that Spring Boot exposes these filenames automatically. Risk arises whenever files are deployed into static directories and served by a resource handler or public web server.

Source maps can expose source code, endpoint names, or internal logic; build pipelines must never bundle tokens or secrets into frontend artifacts. Config files, backups, and private keys must never sit under the web root, even with `nosniff` or CSP enabled.

## 16. Testing Servlet with MockMvc

These tests assume the Servlet config from sections 11–12 and fixtures:

- `src/main/resources/static/assets/app.2c9a51.css` with CSS MIME type.
- `src/main/resources/static/assets/app.64b32f.js` with JavaScript MIME type.
- `GET /login` or `GET /index.html` returning HTML successfully.
- `GET /api/orders` as a private API requiring JWT.
- `GET /profile` as a login-protected page.

These are **illustrative tests** and will not pass without creating the fixtures/controllers and a compatible JWT decoder bean. Requires `spring-security-test`, MVC Test, and app dependencies.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletStaticProtectionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCanGetCssButStillGetsNosniff()
            throws Exception {
        mvc.perform(get("/assets/app.2c9a51.css"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "Content-Type", "text/css"));
    }

    @Test
    void publicLoginDocumentGetsCsp() throws Exception {
        mvc.perform(get("/login"))
            .andExpect(status().isOk())
            .andExpect(header().exists(
                "Content-Security-Policy"));
    }

    @Test
    void staticResourceCanHaveExplicitCachePolicy()
            throws Exception {
        mvc.perform(get("/assets/app.2c9a51.css"))
            .andExpect(status().isOk())
            .andExpect(header().exists("Cache-Control"));
    }

    @Test
    void assetPostIsNotAFreeStateChangingOperation()
            throws Exception {
        mvc.perform(post("/assets/app.2c9a51.css")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingStaticFileIsNotAnAuthRedirect()
            throws Exception {
        mvc.perform(get("/assets/missing.999.css"))
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void browserPrivateStillNeedsLogin()
            throws Exception {
        mvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void apiPrivateStillNeedsBearer()
            throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void secureRequestCanReceiveHsts()
            throws Exception {
        mvc.perform(get("/assets/app.2c9a51.css")
                .secure(true))
            .andExpect(status().isOk())
            .andExpect(header().exists(
                "Strict-Transport-Security"));
    }
}
```

Sample imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

**Test notes:**

- `post("/assets/...").with(csrf())` supplies a valid CSRF token so 403 does not come merely from CSRF before authorization. The goal is verifying `denyAll` for disallowed methods. If custom filters/handlers behave differently, check response sources and logs.
- The cache test currently checks only header **presence**. To assert `max-age`/`immutable` policy, assert the exact **value** observed from your app/proxy; never treat mere header presence as proof of optimal caching.
- `.secure(true)` only simulates HTTPS in MockMvc; it does not prove TLS/forwarded-headers/HSTS work on your public domain.
- A 404 on a `permitAll` static file still receives security headers. If an SPA fallback returns HTML instead of 404, fix the route or test so missing assets aren't masked.

### 16.1. Testing `permitAll` vs. `web.ignoring` in an Isolated Context

In a **separate** test application context where `web.ignoring("/assets/**")` is active and no other filter/proxy emits `nosniff`:

```java
@Test
void ignoredAssetDoesNotGetSpringSecurityNosniff()
        throws Exception {
    mvc.perform(get("/assets/app.2c9a51.css"))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist("X-Content-Type-Options"));
}
```

**Do not run this test inside the `permitAll` config in section 12**; it compares two distinct configurations. In real deployments, a CDN or global Servlet filter may emit `nosniff` itself. The goal is proving **Spring Security's header writer skipped the ignored resource**, not claiming the header is absent at every layer.

### 16.2. Testing That Static Asset Paths Do Not Expose APIs

Add a test:

```java
@Test
void nearPathDoesNotBecomeStaticPublic() throws Exception {
    mvc.perform(get("/assets2/private"))
        .andExpect(status().is3xxRedirection());
}
```

Under the form-login fallback, `/assets2/private` is outside `/assets/**`, so anonymous callers normally receive a redirect before any handler returns 404. If your app intentionally uses another fallback, adjust the expectation to match policy. What matters is **never using naive `startsWith("/assets")` prefix checks** that accidentally make `/assets2/**` public.

## 17. Testing WebFlux with WebTestClient

The WebFlux tests require the resource handler and security chains from section 13 with fixtures under `classpath:/static/assets/`. Use `WebTestClient` bound to the application context with Spring Security test support.

```java
@SpringBootTest
class ReactiveStaticProtectionTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicCssIsAccessibleAndHasNosniff() {
        client.get().uri("/assets/app.2c9a51.css")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void loginDocumentHasCsp() {
        client.get().uri("/login")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().exists(
                "Content-Security-Policy");
    }

    @Test
    void browserPrivateRequiresLogin() {
        client.get().uri("/profile")
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void apiPrivateStillReturns401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void unexpectedStaticPrefixIsNotPublic() {
        client.get().uri("/assets2/private")
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void staticPostIsNotPermitted() {
        client.mutateWith(csrf())
            .post().uri("/assets/app.2c9a51.css")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

Sample imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

Requires WebFlux Test, Spring Security Test, a matching `ReactiveJwtDecoder`, and resource fixtures. This does not test real JWT signature validation; verify real JWTs with decoder/issuer integration tests.

### 17.1. Watch Out for Header Assertions on 404/403 Responses

WebFilters and exception handlers can produce responses before or after certain header writers. If a 404 static file test lacks an expected header, check which chain matched and whether the header writer ran rather than altering authorization just to force the header to appear.

If `POST /assets/**` returns 403, confirm it wasn't stopped purely by CSRF ahead of `denyAll`. The example includes `csrf()` to isolate the cause, though still verify runtime behavior if other filters intercept first.

## 18. End-to-End Verification: Final Responses Through CDN, Gateway, and HTTPS

Context-bound MockMvc and WebTestClient do not fully simulate cache hits, CDN MIME mappings, TLS termination, or browser CSP enforcement. In staging, verify live resources with an HTTP client and DevTools.

Examples:

```bash
# Check full GET response without printing body to console:
curl -sS -D - -o /dev/null \
  https://app.example.com/assets/app.2c9a51.css

# Check HTML document serving SPA/login:
curl -sS -D - -o /dev/null \
  https://app.example.com/login

# Check non-existent resource:
curl -sS -D - -o /dev/null \
  https://app.example.com/assets/missing.css

# Check cross-origin font:
curl -i 'https://static.example.com/fonts/app.woff2' \
  -H 'Origin: https://app.example.com' \
  -o /dev/null
```

Domains and filenames here are placeholders only. Do not treat commands as passing tests unless the target host/asset actually exists.

**Caution:** `curl -I` sends HEAD, which can have a different mapping or policy than GET. To check security policy on actual asset loads, use GET with `-D - -o /dev/null`. On CDN responses, record cache status/age to compare cache hits vs. misses; always inspect headers on the **final response**.

### 18.1. Browser Checklist

In browser DevTools Network:

1. Select a **document** response such as `/login` or `/index.html`; check CSP, `Referrer-Policy`, and frame protection.
2. Select **CSS/JS** responses; check status, `Content-Type`, `nosniff`, `Cache-Control`, and `ETag`/version.
3. Select **font** responses; check Origin/CORS and console errors if cross-origin.
4. Inspect HTTPS/HSTS on the public domain, not only internal HTTP.
5. Verify newly versioned assets after deploy and ensure old assets remain available long enough for clients holding cached HTML.
6. Test CDN cache hits/misses and 404/403 responses; never assume proxies preserve every upstream header.
7. Confirm `Set-Cookie` does not appear needlessly on public static requests if minimizing session/cookie usage.

### 18.2. Commonly Confused CORS, CSP, and MIME Errors

A JS asset failing to run can stem from:

- 404: wrong build path or unrefreshed CDN.
- 200 with HTML body: misrouted SPA fallback.
- `nosniff` rejection: wrong `Content-Type`.
- CSP: document disallows that script/font source.
- CORS: cross-origin module script or font lacks permission.
- SRI: downloaded bytes do not match integrity hash.
- Cache: HTML references an old asset version that was deleted.

Each root cause has its own fix. **Never disable CSP/nosniff/CORS or bypass the security chain wholesale** to cover up path, build, or deployment bugs.

## 19. Diagnosis by Symptom and Owning Layer

| Symptom | First hypothesis | How to differentiate |
|---|---|---|
| `GET /assets/app.css` returns 302 login | Static rule placed in wrong chain or fallback doesn't permit | Check `@Order`, `securityMatcher`, `requestMatchers` |
| Static asset returns 200 yet lacks nosniff | `web.ignoring`/unmatched chain or edge stripped header | Compare backend vs. edge response and filter logs |
| Browser rejects CSS due to MIME | Wrong `Content-Type` or body returned HTML error | Inspect Network tab, body, and resource handler mapping |
| Login HTML has CSP yet scripts fail | CSP blocks inline or CDN source | Inspect browser console, policy, and nonces/hashes |
| JS/CSS points to old path after deploy | Long HTML cache or old assets deleted | Inspect `Cache-Control`/`ETag` and asset release strategy |
| Cross-origin font blocked | Static host lacks/mismatches CORS policy | Inspect Origin request, allow-origin response, credentials |
| Font request gets CORS 403 | CORS filter ran and rejected | Check allowlist and selected chain |
| HSTS missing via HTTPS proxy | Wrong backend scheme/edge policy or URL ignored | Check trusted forwarded headers and edge HTTPS response |
| Public CSS creates session cookie | Other handler/middleware or stateful chain config | Check `Set-Cookie` and session creation logs |
| Source maps publicly downloadable | Files deployed inside static root | Review build packaging, publishing policy, and artifacts |
| `/uploads/file.svg` can execute active content | User file served on same origin with unsafe `Content-Type` | Isolate origin, scan/serve with safe headers |
| `/assets2/private` unexpectedly permitted | Overly broad manual prefix matcher | Test `/assets/**` vs. `/assets2/**` |
| Encoded path blocked with 400 before handler | HTTP firewall/container/gateway | Inspect raw path, normalization, logs; avoid loosening firewall blindly |
| CDN 404 response lacks CSP | CDN generated error; backend never called | Check cache status and access logs |
| Static policy caches private HTML by mistake | Cache policy too broad or shared header | Separate immutable static assets from HTML/user data |
| OPTIONS preflight returns 401 | CORS not handled before authentication | Check CORS source, chain matcher, and proxy |

### 19.1. Investigation Logging

In a controlled dev or staging environment:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.server=TRACE
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.web=INFO
```

Exact loggers depend on framework version. Do not leave TRACE enabled long-term in production; logs must never capture secrets, JWTs, cookies, or CSRF tokens. You may also need logs from the resource handler, gateway, CDN, and HTTP server to pinpoint where requests stop or headers change.

**Note:** Enable verbose logs only in an appropriate diagnostic environment, and dial logging back down once the issue is identified.

### 19.2. Six Steps to Find the True Root Cause

1. Identify the URL **requested by the browser** and the URL **received by the backend**, along with method, Origin, and credentials.
2. Check which resource handler serves the URL, which classpath/filesystem location holds the file, and whether an SPA fallback interferes.
3. Check security proxy/chain matching: `permitAll`, ignored, unmatched, or stopped by auth/CSRF/CORS.
4. Inspect `Content-Type`, cache headers, and security headers **before the CDN**.
5. Inspect the response **after CDN/HTTPS** alongside browser CSP/CORS/SRI enforcement.
6. Add one positive test and one negative test for the path/role/cache/header in question—never assert only HTTP 200.

## 20. Practice Exercises

### Exercise A — Find the Real Static Path

Place files in `classpath:/static/assets/` and configure a `/assets/**` resource handler. Use MockMvc or WebTestClient to GET `/assets/demo.css`, checking `Content-Type`, `nosniff`, and response body. Then request `/static/assets/demo.css` and explain why URLs do not automatically include the `static` directory name.

### Exercise B — Compare `permitAll` and `web.ignoring`

On Servlet, run two separate test application contexts: one with `permitAll("/assets/**")` in the browser chain, and one with `web.ignoring("/assets/**")`. Compare Spring Security response headers, CSP on HTML documents, filter invocation logs, and the effect of CDN/global filters. Explain why 200 in both does not mean equivalent coverage.

### Exercise C — Test Path Boundaries

Write tests for:

```text
GET  /assets/app.css
HEAD /assets/app.css
POST /assets/app.css
GET  /assets2/private
GET  /api/orders
GET  /login
```

Record the chain, authorization rule, and expected status for each. Test POST with a valid CSRF token to isolate `denyAll` from CSRF; test GET `/assets2/private` to catch overly broad prefix matchers.

### Exercise D — Fingerprinted Asset and HTML Caching

Create a content-hashed `app.abc123.js` and apply long caching only to versioned assets. Keep `index.html`/`login` revalidating or on short cache lifetimes. Simulate deploying a new release, verifying new HTML references the new asset while avoiding immediate deletion of old assets needed by clients holding cached HTML.

### Exercise E — Font CDN and CORS

Host `/fonts/app.woff2` on a separate static host and load it from the app origin. Verify the Origin request header, `Access-Control-Allow-Origin` response, and appropriate `Vary`. Keep credentials off if unnecessary. If the app document enforces CSP `font-src 'self'`, update CSP to permit the font CDN per policy; explain why CORS and CSP must align yet do not replace each other.

### Exercise F — MIME and `nosniff`

Deliberately configure the server to return `text/html` for a non-existent `*.js` URL to reproduce an SPA fallback bug. Observe the browser blocking the script or reporting a MIME error. Fix routing/file URLs and `Content-Type` properly—**never** disable `nosniff`.

### Exercise G — Untrusted File Uploads

Design two namespaces:

```text
/assets/**    → trusted build assets, public, fingerprint-cached
/uploads/**   → user-uploaded files, separate content type + permissions + storage
```

Write a checklist covering path traversal, HTML/SVG XSS, content sniffing, file sizes, virus scanning if required, signed downloads, and a separate cookieless origin. Explain why everything must not be lumped under `permitAll("/assets/**")`.

### Exercise H — Verify CDN Cache Hits and Misses

In staging, inspect an asset on both a cache miss and a cache hit. Compare `Content-Type`, `Cache-Control`, `nosniff`, HSTS, CORS if applicable, and CSP on the HTML document. Identify the "owner" of each header and what evidence shows Spring Security did not run when the CDN served the hit directly.

## 21. Self-Check Questions

**1. Does putting files in `src/main/resources/static/assets/` force URLs to start with `/static/assets/`?**  
No. URLs are determined by the resource handler/static path pattern; typically files under `static/assets` are served at `/assets/...`.

**2. Does `permitAll("/assets/**")` disable security headers?**  
No. It permits access at authorization; the chain's header writer can still run.

**3. Why does `web.ignoring("/assets/**")` differ from `permitAll`?**  
Because ignoring excludes requests from the chain's security filters, losing CSP/HSTS/nosniff written by that chain's writers.

**4. Does CSP on a CSS file control which scripts can run in an HTML page?**  
Normally the **HTML document's** CSP governs the document's subresources. A CSP header on a standalone CSS response does not replace the document's policy.

**5. What should you do when `nosniff` blocks JavaScript due to a wrong MIME type?**  
Fix the `Content-Type` or URL/resource routing to serve valid JS rather than turning off `nosniff`.

**6. Should content-hashed static CSS/JS use the same caching rules as login HTML?**  
No. Fingerprinted immutable assets can be cached long-term; HTML often needs revalidation, and private documents require stricter policies.

**7. Does CORS protect access to private documents on a static CDN?**  
No. CORS is a browser cross-origin policy; private documents require authentication/authorization or signed URLs.

**8. Does backend HSTS always appear when TLS terminates at a proxy?**  
No. It depends on trusted scheme forwarding and backend/edge configuration; browsers honor HSTS only over valid HTTPS.

**9. Is it safe to serve user-uploaded SVG/HTML files on the same origin as a logged-in application?**  
Often not. You need file validation, content isolation, safe headers, origin/cookie separation, and authorization; active files must not be published like build assets by default.

**10. Why can a 404 static file response still carry security headers?**  
Because the request traversed the chain and passed `permitAll` before the resource handler returned 404. Headers and status do not guarantee the file exists.

## 22. Architectural Takeaways

- **Static resources are HTTP endpoints**, not security-exempt zones. URLs, resource handlers, security matchers, and CDNs each have distinct scopes.
- **For anonymous public access, prefer `permitAll()` inside an appropriate chain** rather than `web.ignoring()` or leaving URLs unmatched whenever Spring Security headers/CORS/CSRF/firewall semantics matter.
- **Verify CSP primarily on HTML documents; `nosniff` requires accurate MIME types; HSTS requires valid HTTPS.** Do not conflate these headers or treat their presence as proof of authorization.
- **Long-term caching belongs only on immutable/versioned content**, never mechanically applied to token/session HTML, private data, or mutable runtime configs.
- **Static CORS must match real origins and resource types**, especially for fonts, module scripts, and CDNs; CORS never turns public resources into private ones.
- **Separate user-uploaded files from trusted build assets** with proper storage, content-type, authorization, and origin isolation—never rely on `permitAll`.
- **Servlet and WebFlux use different resource-handler and security-chain APIs**, yet both require verifying chain selection, response headers, and gateway/CDN paths.
- **Evaluate with real HTTP and negative tests**: 200/404, GET/HEAD/POST, `/assets/**` vs. `/assets2/**`, HTTPS, CSP/CORS/MIME, cache hits/misses, and untrusted files.
