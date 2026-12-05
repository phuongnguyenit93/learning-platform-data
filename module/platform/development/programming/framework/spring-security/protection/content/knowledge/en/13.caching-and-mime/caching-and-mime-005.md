# Static Resources Cached with Dedicated Policies

## Context and Goals

A Spring Security application can return two completely different kinds of content:

- `GET /api/account/me` returns the name, address, and account status of the currently logged-in user.
- `GET /assets/app.7a42c1.js` returns a public JavaScript file whose filename contains a fingerprint of its content.

Both are HTTP responses, yet **they should not share the same cache policy**. For account data, the priority is preventing unintended storage and replay; for public JavaScript/CSS/images with verifiable versions, long-term caching reduces latency, saves bandwidth, and lowers server load.

Spring Security has default mechanisms to prevent caching sensitive responses. At the same time, Spring Framework lets applications **set a dedicated `Cache-Control` for static resources**, in both Spring MVC (Servlet) and Spring WebFlux (Reactive). Combining these two features properly is the topic of this lesson.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module examines HTTP and browser defense layers in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management. Here, the focus is **caching public static resources while still protecting user-specific data**, testing via browser/CDN, and ensuring accurate MIME types so defense layers work properly.

After this lesson, you will be able to:

1. Distinguish **public, immutable** static resources from resources with stable URLs whose content changes, and from private content.
2. Design two strategies: **content-hashed filenames + long-term caching** and **unchanging URLs + short-term caching or revalidation**.
3. Configure resource handlers for Spring MVC/WebFlux while keeping Spring Security's default security headers.
4. Understand URL versioning, `ETag`, `Last-Modified`, `304`, CDN impact, and the safety conditions for `public`.
5. Test headers, status codes, MIME types, and the risk of misapplying policies to endpoints requiring authentication.

## 1. "Static Resource" Does Not Automatically Mean "Publicly Cacheable"

In web applications, static resources are typically files served directly rather than computed per request: JavaScript, CSS, fonts, icons, logos, design images, public documents, or files in `classpath:/static`. However, the word *static* only describes how a file is stored and served, **not its security classification**.

For example:

| URL | Nature | Can it be shared-cached? |
| --- | --- | --- |
| `/assets/app.a4b91e.js` | Public JS bundle; changes name whenever bytes change | **Yes**, long-term caching once release process is verified |
| `/assets/theme.8cfe92.css` | Public and hashed CSS | **Yes**, long-term caching |
| `/assets/logo.svg` | Public logo, fixed path | Yes, but needs an appropriate lifetime since the URL may remain the same when the logo updates |
| `/public/help.html` | Public guide, updated at an existing URL | Yes, typically short cache or revalidation required |
| `/private/customer/42/report.pdf` | Pre-generated file that only one customer may view | **Should not** be publicly cached; typically `no-store` |
| `/avatars/me.jpg` | Image at a shared URL, depends on logged-in identity | Do not shared-cache by URL; consider `no-store` or `private` per risk |
| `/dashboard` | Logged-in HTML page | Usually `no-store`, even if rendered from templates |
| `/index.html` | Public SPA HTML entry point | Cacheable, but usually revalidated or short TTL to pick up new manifests/assets |

**Decision rule:** Before using `Cache-Control: public`, you must be able to answer: "If an unauthenticated user, or a completely different user, receives these exact bytes, is that safe?" If not, do not classify the response as a public asset.

Even files inside a `static` directory can leak data if packaged accidentally: for instance, config files containing secrets, user JSON dumps, or internal documents. Cache policy **cannot fix data publishing mistakes**; sensitive files must be excluded from release artifacts.

## 2. Reading `Cache-Control` Directives for Assets Properly

`Cache-Control` is the primary header for controlling HTTP caching. Private caches usually live in the browser; shared caches are reverse proxies, CDNs, or multi-user proxies.

| Directive in **response** | Meaning | Use case |
| --- | --- | --- |
| `public` | Allows shared caches to store the response if other conditions are satisfied | Public JS/CSS/images |
| `max-age=31536000` | Response stays fresh for up to one year in seconds, accounting for response age | Assets with content-stable versioned URLs |
| `immutable` | Indicates the representation will not change during its freshness lifetime; supporting clients may skip unnecessary revalidation | Assets published with content-hashed URLs |
| `max-age=300` | Fresh for up to about five minutes | Public files updated at a fixed URL |
| `no-cache` | May be stored but must successfully revalidate before reusing the stored copy | Public HTML or manifests needing frequent checks |
| `private` | Only private caches may store; shared caches must not | Certain **low-sensitivity** per-user preferences |
| `no-store` | Compliant HTTP caches must not store the response | Account data, tokens, invoices, and private content |
| `s-maxage=600` | Overrides freshness lifetime in shared caches | Consider only for genuinely public responses with explicit edge rules |

Two representative policies:

```http
# Bundle whose URL is bound to content:
Cache-Control: public, max-age=31536000, immutable
```

```http
# Public file whose content may change at the same URL:
Cache-Control: public, max-age=300
```

`immutable` **does not** mean cached immutably forever. It is valid only when the server guarantees **the same URL always returns the same content** during the cacheable lifetime; when content changes, a different URL must be published.

Conversely:

```http
# Account-specific data:
Cache-Control: no-store
```

Do not use `public` or `s-maxage` for responses containing profiles, tokens, or data other users must not see. `no-cache` does not mean "do not store"; for sensitive data, prefer `no-store`.

## 3. Why Include a Hash in the Filename?

Suppose the application publishes an asset at a fixed path:

```text
/assets/app.js
```

If the response has `Cache-Control: public, max-age=31536000`, clients can keep the old JavaScript for a very long time. When deploying a new release **without changing the URL**, users may still run old code, causing mismatches with new backends or APIs.

The standard solution is **content fingerprinting**: generating a new URL whenever content changes.

```text
Release A:
  /assets/app.7a42c1.js
  /assets/styles.19f0c2.css

Release B (JS content changed):
  /assets/app.e8b930.js
  /assets/styles.19f0c2.css
```

The `7a42c1`/`e8b930` fragments are illustrative. In practice, build systems (such as bundlers) generate sufficiently long hashes, manifests mapping logical names to filenames, or versioned URLs via Spring's `VersionResourceResolver`.

When the JS file changes, the new URL makes the browser download the new version; the old URL can still stay validly cached because it points to the old bytes. The unchanged CSS file continues reusing the same URL and cached copy.

### 3.1. Correct Release Flow

```mermaid
flowchart TD
    A["Build JS/CSS/font"] --> B["Compute fingerprint from content"]
    B --> C["Emit file with new name"]
    C --> D["Deploy new asset to origin/CDN"]
    D --> E["Deploy HTML/manifest pointing to new URL"]
    E --> F["Browser fetches new HTML"]
    F --> G{"Asset URL already in cache?"}
    G -- "Yes and fresh" --> H["Use stored copy for that exact URL"]
    G -- "No" --> I["GET new asset from origin/CDN"]
```

Deployment order matters:

- **Upload new assets first**, then update the HTML/manifest pointing to those assets. Avoid letting new HTML reference files that do not exist yet.
- Retain previous asset versions for a period matching still-open pages and HTML copies that may still be in use. Deleting old files immediately after deploy can cause `404` errors in tabs that have not reloaded.
- Never reuse a hashed name for different bytes. If content changes while keeping the same hash/URL, the `immutable` promise breaks.
- HTML/manifest pages used to **select new asset URLs** should not stay fresh for too long if users need to pick up new releases promptly.
- If handling a security incident in already-published JS, cache busting alone for the new version may not be enough: you must account for old HTML, CDN caches, service workers, open tabs, and asset revocation plans.

**Distinction:** A hash used for *versioning/cache busting* does not automatically authenticate origin or prevent tampering. If you need to detect modified CDN files, consider **Subresource Integrity (SRI)** alongside CSP and appropriate delivery rules.

### 3.2. URL Versioning in Spring and Bundlers

Two common approaches exist:

1. **Build generates hashed filenames:** the bundler outputs `app.7a42c1.js` and a manifest. Spring simply serves those files via a resource handler. This is the most direct choice when frontend builds are separate.
2. **Spring `VersionResourceResolver`:** resources exist under original names, and Spring computes and resolves content-versioned URLs. For server-rendered HTML, **`ResourceUrlProvider` or template integration** is needed to emit versioned links.

Do not enable both mechanisms just thinking "more hashes are better." Choose one source of truth for URL generation and verify the actual URLs the browser requests.

## 4. Grouping Resources and Practical Policies

An application usually needs at least three groups:

| Group | Example | Recommended policy | Why |
| --- | --- | --- | --- |
| Public hashed assets | `/assets/main.7a42c1.js`, `/assets/fonts.1b9b.woff2` | `public, max-age=31536000, immutable` | New URL when bytes change; long-term cache does not delay new releases |
| Fixed-URL public assets | `/images/logo.png`, `/public/catalog.json` | `public, max-age=300` or `public, no-cache` | Updates can appear at the same URL, so staleness must be bounded |
| Public SPA HTML entry | `/index.html`, `/` | `no-cache` or short TTL | HTML must discover new asset names after deployment |
| Post-login personal HTML | `/dashboard` | `no-store` | Prevent browser/shared caches from keeping per-user bodies |
| Personal JSON, private documents | `/api/me`, `/invoices/2026-11.pdf` | `no-store` | Do not store/replay sensitive bodies |
| Low-sensitivity personal preferences | `/api/ui/preferences` | `private, no-cache` if storage acceptable | Browser may store but must revalidate; CDN must not store |

Numbers like 300 seconds or 365 days are **operational examples**, not mandatory Spring rules. What matters is matching the policy to how URLs change and the impact if users see stale copies.

For **unhashed** URLs, if you need to check for updates almost every time while avoiding resending the body when unchanged, use:

```http
Cache-Control: no-cache
ETag: "public-catalog-rev-17"
```

Clients can store it and send `If-None-Match`; the origin returns `304 Not Modified` if unchanged. If you want to forbid caches from keeping any stored copy, use `no-store` instead of `no-cache`.

## 5. Spring Security Defaults and Asset Overrides

When default HTTP security headers are enabled, Spring Security sends:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

This header set protects user content, yet if applied to public JS/CSS, browsers frequently re-download them or fail to cache effectively.

Spring Security **allows the application to set its own cache policy for specific responses**. Once the application attaches a cache header to a response, Spring Security does not force-overwrite it with defaults. In Spring MVC, the common approach is configuring `WebMvcConfigurer.addResourceHandlers`; in WebFlux, `WebFluxConfigurer.addResourceHandlers`. This is the official guidance for CSS, JS, and images.

Key points to understand:

- **Keep default security headers** for the application; carve out exceptions in resource handlers for public URLs.
- Specify `Cache-Control` only for **assets**. Never disable `http.headers()` application-wide just to speed up JS/CSS.
- `Cache-Control` does not decide who is authorized to view a file. For public assets, security rules can use `permitAll()`. For private documents, security rules must still authenticate and authorize while applying an appropriate cache policy.
- Other security headers such as `X-Content-Type-Options: nosniff`, CSP, or HSTS remain valuable for cached assets.

Under the hood, Servlet's `CacheControlHeadersWriter` checks for the presence of `Cache-Control`, `Pragma`, or `Expires` (and status `304`) before adding default cache headers. Therefore, **do not set only `Pragma` or `Expires` expecting the writer to fill in the missing `Cache-Control`**. In WebFlux, inspect the **final response** for your exact library version rather than assuming Servlet-specific details verbatim.

## 6. Spring MVC (Servlet) Configuration

### 6.1. Explicitly Separating Public and Protected Paths

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/assets/**", "/public-docs/**").permitAll()
            .requestMatchers("/api/account/**").authenticated()
            .anyRequest().authenticated());
        // Keep default security headers configuration.
        return http.build();
    }
}
```

`/assets/**` and `/public-docs/**` **must use `permitAll` only when they genuinely contain public content**. Never place arbitrary user-uploaded files in the same public location just because they are images or PDFs. Remaining routes in the example require authentication; real applications add form login, session policies, CSRF, and granular rules.

### 6.2. Resource Handler with Two Distinct Policies

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StaticResourcesMvcConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        // Contains only public assets with content-hashed filenames.
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());

        // Public docs at URLs that may stay the same when content changes.
        registry.addResourceHandler("/public-docs/**")
            .addResourceLocations("classpath:/static/public-docs/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofMinutes(5)).cachePublic());
    }
}
```

This snippet uses **Servlet's** `ResourceHandlerRegistry` (`org.springframework.web.servlet.config`). The expected header for a JS file in the first group is `Cache-Control` containing `public` and `max-age=31536000`, while the second group receives `max-age=300`.

**Two important notes:**

1. `CacheControl.maxAge(...).cachePublic()` **does not automatically generate `immutable`** in this example. If you want the `immutable` directive, configure it additionally at response/resource delivery or CDN once verified against your Spring version; do not assume the header is already present.
2. Files must exist at the matching location: `/assets/app.7a42c1.js` maps to `classpath:/static/assets/app.7a42c1.js`. If your build outputs files elsewhere, adjust the resource location or packaging step.

In Spring Boot, implementing `WebMvcConfigurer` alone is enough; adding `@EnableWebMvc` can alter default MVC auto-configuration. Do not add `@EnableWebMvc` if your only goal is registering resource handlers.

### 6.3. Letting Spring Generate Content-Versioned URLs

Instead of a bundler emitting `app.<hash>.js` on disk, you can use `VersionResourceResolver` in the resource chain:

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import org.springframework.web.servlet.resource.VersionResourceResolver;

@Configuration
class VersionedResourcesMvcConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/versioned/**")
            .addResourceLocations("classpath:/static/versioned/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic())
            .resourceChain(true)
            .addResolver(new VersionResourceResolver()
                .addContentVersionStrategy("/**"));
    }
}
```

This is an **alternative** to using bundler-hashed filenames; avoid registering two handlers on the same URL to prevent conflicts. Spring's `VersionResourceResolver` applies content-based versioning according to the configured strategy, with special cases for JavaScript module loaders that require testing.

**Configuring the resolver alone does not make HTML emit the new links.** For server-rendered pages, use `ResourceUrlProvider` or matching view/template integration to output versioned URLs. An unversioned URL cached for one year would be unsafe for content updates.

### 6.4. Never Apply Public Caching to Account Responses

Controllers returning user-specific data should set an explicit policy:

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/account/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

The security rule in Section 6.1 forces this endpoint to be authenticated. A real application also checks data-level authorization, restricts returned fields, and handles session/logout properly. `no-store` does not replace authorization.

## 7. Spring WebFlux (Reactive) Configuration

WebFlux offers an equivalent resource handler API in a different package. **This is an alternative to Servlet**; do not register both stacks on overlapping paths in the same example.

### 7.1. SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/public-docs/**").permitAll()
                .pathMatchers("/api/account/**").authenticated()
                .anyExchange().authenticated())
            .build();
    }
}
```

In Reactive, `ServerHttpSecurity` also supplies default security headers. There is no need to disable all headers just to cache assets.

### 7.2. WebFluxConfigurer.addResourceHandlers

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.reactive.config.ResourceHandlerRegistry;
import org.springframework.web.reactive.config.WebFluxConfigurer;

@Configuration
class StaticResourcesReactiveConfig implements WebFluxConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());

        registry.addResourceHandler("/public-docs/**")
            .addResourceLocations("classpath:/static/public-docs/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofMinutes(5)).cachePublic());
    }
}
```

This is the **WebFlux** API (`org.springframework.web.reactive.config`); be careful not to import from `web.servlet` by mistake. Spring Framework supports `Last-Modified` and conditional requests for static resources when resource metadata permits.

When using Spring Boot WebFlux, implementing `WebFluxConfigurer` alone is usually sufficient for this customization; do not add `@EnableWebFlux` when you want to preserve Boot's auto-configuration.

### 7.3. Private Responses in Reactive

```java
import java.security.Principal;
import java.util.Map;

import reactor.core.publisher.Mono;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReactiveAccountController {

    @GetMapping("/api/account/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

`Mono` does not change HTTP caching principles. Headers must be set **before the response commits**; with functional endpoints, you can use `ServerResponse` accordingly. The method to disable only the cache writer in Reactive, if you truly must manage all policies yourself, is `headers(headers -> headers.cache(cache -> cache.disable()))`; in Servlet it is `headers(headers -> headers.cacheControl(cache -> cache.disable()))`. For static resources, **prefer per-resource-handler configuration and keep defaults**.

## 8. Conditional GET: Revalidation for Fixed-URL Files

Long-term caching with hashed filenames reduces request counts. For public files with fixed URLs, another option is **revalidation** so the body is not re-downloaded when unchanged.

First request example:

```http
GET /public-docs/help.html HTTP/1.1
Host: app.example.com
```

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "help-rev-12"
Content-Type: text/html

<!doctype html><title>Help</title>
```

Next time, the browser may still retain the body, but must check with the origin before using it:

```http
GET /public-docs/help.html HTTP/1.1
Host: app.example.com
If-None-Match: "help-rev-12"
```

If the representation has not changed, the server can return:

```http
HTTP/1.1 304 Not Modified
Cache-Control: public, no-cache
ETag: "help-rev-12"
```

`304` has no body; compliant caches can reuse the stored body. If modified, the origin returns `200` with the new body/version.

`Last-Modified` and `If-Modified-Since` are another validator pair commonly used for static resources. Spring Framework supports conditional requests with `Last-Modified` based on file metadata. **Do not assume every resource handler automatically generates `ETag`**: ETags require an application/proxy generation mechanism or explicit configuration. If a response has `max-age=300` and is still fresh, caches can reuse it **without sending a revalidation request** until freshness expires.

Again, `304` for **private** content may only be emitted after the server authenticates and authorizes the current caller; never use validators as a way to bypass security filters.

## 9. Combining Static Caching with MIME and Browser Protections

In the **Caching and MIME** chapter, performance cannot be the sole concern. If JS/CSS is served with the wrong content type, or infrastructure allows arbitrary uploads to act as public scripts, caching can prolong the mistake across many clients.

A response set for a public JS asset should look like:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000
X-Content-Type-Options: nosniff
```

For CSS:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000
X-Content-Type-Options: nosniff
```

`X-Content-Type-Options: nosniff` is a standard default protective header in Spring Security. It instructs browsers to block scripts/stylesheets when `Content-Type` does not match the intended use. Accordingly:

- Keep `nosniff` while configuring public caching for CSS/JS.
- Ensure the server returns accurate MIME types: JS typically uses `text/javascript`, CSS uses `text/css`, WOFF2 fonts use `font/woff2`, and images use their respective formats.
- Never serve user-uploaded files under public script or CSS paths with user-controlled MIME types.
- Never put secrets into JS bundles: "publicly cached file" means **anyone can fetch and store those bytes**.
- If embedding scripts from a cross-origin CDN, consider CSP, required CORS, and **SRI**. SRI protects content integrity against a published hash; a cache hash in the filename does not replace SRI.
- If a resource depends on a `Vary` response header, such as `Accept-Encoding` when serving compressed variants, the CDN must select the right variant. `Vary` is not an authorization mechanism for account-bound data.

**Failure scenario:** A CDN caches a JS file served with the wrong `Content-Type: text/plain` for a long time, and browsers with `nosniff` block execution. The fix is correcting the MIME type at origin/gateway, publishing a new asset URL, or invalidating the bad cache entry—never disabling `nosniff` to hide the error.

## 10. Multiple Cache Layers: Browser, CDN, and Resource Chain

A URL can traverse several layers:

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN / reverse proxy
    participant S as Spring MVC / WebFlux
    B->>C: GET /assets/app.7a42c1.js
    C->>S: MISS - request asset
    S-->>C: 200 + public, max-age=31536000
    C-->>B: 200 + asset
    Note over B,C: Caches may store per policy
    B->>B: Next load: browser cache HIT if fresh
    Note over C: Other users may use shared cache
```

### 10.1. HTTP Cache vs. Resource Chain Cache

`ResourceHandlerRegistry.resourceChain(true)` can configure resolvers/transformers and cache resource lookup steps inside the application. This is **different** from browser caches or CDN caches governed by `Cache-Control`. Caching resource resolution results on the server does not automatically make responses public and does not replace URL versioning.

### 10.2. Proper CDN Configuration

For public resources:

- Allow shared caches to store responses with `public` and appropriate lifetimes.
- Use content hashes in URLs to avoid purging every JS/CSS file on deployment.
- If the CDN compresses with gzip/br, verify variants and `Vary: Accept-Encoding` as supported by your infrastructure.
- Monitor `Age` and headers like `X-Cache`, `CF-Cache-Status`, or equivalents if provided by your vendor.
- Avoid forcing `public` across all `GET /**`, since **GET requests can carry private data**.

For secured endpoints:

- Keep `no-store` for sensitive data; configure edge bypass if necessary.
- Verify the CDN does not strip `Cookie`/`Authorization` or replay one user's response to another.
- Never rely on `Vary: Cookie` as the sole safeguard for account-specific data.

### 10.3. Deployment and Rollback Readiness

Long-term caching imposes operational requirements:

- On rollback, HTML/manifests must point to asset versions **that still exist**.
- Prune old assets only after confirming they are no longer referenced by active pages; the retention window may exceed browser cache lifetimes.
- CDNs may also cache `404` responses by policy; deploying HTML pointing to un-uploaded assets can prolong failures.
- During critical incidents, coordinate publishing new filenames, updating HTML/manifests, and invalidating CDN caches if needed. Do not treat `immutable` as a remote revocation mechanism.

## 11. Testing with Spring MVC and WebFlux

### 11.1. Inspecting HTTP Responses in a Live Environment

Test an actual GET on an asset:

```bash
curl -sS -D - -o /dev/null \
  'https://app.example.com/assets/app.7a42c1.js'
```

For a hashed asset, expect `Cache-Control` containing `public` and `max-age=31536000` if configured like the example. If using `immutable` per operational policy, verify that directive appears **on the final response**. Check accurate `Content-Type` and `X-Content-Type-Options: nosniff` when covered by the security filter chain.

Test a sensitive endpoint with **test credentials**:

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer <test-token>' \
  'https://app.example.com/api/account/me'
```

Expect `no-store` and no unintended `public`/`s-maxage`. Never use real credentials or include tokens in shared documentation.

To observe `304` on a fixed-URL file, record `Last-Modified` from the initial GET, then send it back:

```bash
curl -sS -D - -o /dev/null \
  -H 'If-Modified-Since: Thu, 26 Nov 2026 04:00:00 GMT' \
  'https://app.example.com/public-docs/help.html'
```

Replace the date with the **actual received value**. If the resource is unchanged and the validator is valid, you should receive `304`; otherwise `200` or an appropriate response. `curl` does not maintain a browser cache itself; sending conditional headers only tests origin/edge handling.

### 11.2. MockMvc Testing Assets and Personal Endpoints

Use Spring Boot Test and `spring-security-test` for Servlet apps. The example below assumes fixture `classpath:/static/assets/app.7a42c1.js` exists in the test runtime:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class StaticResourceMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void publicHashedJsCanBeCached() throws Exception {
        mvc.perform(get("/assets/app.7a42c1.js"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("public")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("max-age=31536000")))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

This test ensures **application-level headers** are right for the asset. Add checks verifying valid MIME types for each file kind and ensuring no personal data resides under public paths.

To test `/api/account/me`, issue a request with an authenticated mock user:

```java
// Snippet used in test with MockMvc and spring-security-test:
mvc.perform(get("/api/account/me").with(user("alice")))
   .andExpect(status().isOk())
   .andExpect(header().string(
       HttpHeaders.CACHE_CONTROL, containsString("no-store")))
   .andExpect(jsonPath("$.user").value("alice"));
```

`user` here is a static import from `SecurityMockMvcRequestPostProcessors.user`; the test must run with the Spring Security filter chain. This header assertion does not directly test a CDN.

### 11.3. WebTestClient on WebFlux

With WebFlux, use a test client bound to the application context with security filters attached:

```java
// With WebTestClient bound to WebFlux ApplicationContext
// and apply(springSecurity()) from spring-security-test:
client.get().uri("/assets/app.7a42c1.js")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Cache-Control", ".*public.*")
    .expectHeader().valueMatches(
        "Cache-Control", ".*max-age=31536000.*")
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");
```

This is a snippet requiring corresponding fixtures and test setup; the `Cache-Control` policy must be verified on a URL actually served by the resource handler. You can use `mockUser("alice")` to test authenticated endpoints once test support is properly configured.

### 11.4. End-to-End Verification Scenario Matrix

| Scenario | Action | Result to verify |
| --- | --- | --- |
| Versioned asset | GET same URL multiple times | Response has long-term cache policy; browser/CDN reuses exact bytes |
| Deploying a new release | Deploy JS with different content | New HTML points to new URL; no unintended references to old bundle |
| SPA HTML entry point | Update link to new JS | Clients can fetch new HTML/manifest per chosen policy |
| Fixed-URL file | Send valid `If-Modified-Since` or `If-None-Match` | `304` when unchanged; `200`/new body when modified |
| JS with wrong MIME | Serve JS as `text/plain` with `nosniff` | MIME mismatch detected; browser blocks script execution |
| Account API | Alice/Bob call same URL via edge | Per-user body, `no-store` present, no cross-user cached replay |
| Logout and Back/Forward | Reopen personal page | Sensitive data inaccessible outside current permissions; verify client state too |
| CDN override | Compare origin and edge responses | No `public` on personal endpoints; appropriate asset TTLs |
| Old asset post-deploy | Keep un-reloaded tab and refresh | Old files remain reachable long enough; new files appear in place |

## 12. Diagnosing Common Failures

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| JS/CSS reloads every time despite Spring Security setup | Default anti-cache headers still apply to static handler or response lacks dedicated policy | Check resource mapping, set explicit `Cache-Control` for public assets |
| Set `max-age=31536000`, yet users run old JS | Reused same URL when bytes changed | Use true content hashes, update HTML/manifest, and never reuse URLs |
| After deploy, HTML loads but JS 404s | HTML points to un-uploaded file or old version deleted too soon | Upload assets before HTML, keep old files long enough, check CDN 404 caching |
| JS blocked by browser | Wrong `Content-Type` with `nosniff` | Fix MIME mapping and publish new URL or purge bad cache entry |
| File cached long-term in browser but not CDN | `private`, CDN misses `public`, cache key/edge rules, or asset bypass | Inspect origin/edge headers and per-resource-group cache policies |
| Private API cached by CDN | Edge forces public policy for all GETs, wrong bypass or cache key | Exclude personal APIs from shared cache, test with two accounts |
| Configured handler, yet final policy is still `no-store` | Request misses intended handler, another filter overrides, or CDN rewrites header | Measure each layer and verify actual mapping/routing path |
| Got `304` when expecting `200` | Resource still matches and client sent conditional header | Inspect `If-Modified-Since`/`If-None-Match`, validators, status, and response policy |
| Configured `immutable`, yet file must update at same URL | Policy conflicts with versioning workflow | Change URL when content changes or use short TTL/revalidation |
| Added `@EnableWebMvc`/`@EnableWebFlux` and static assets broke | Altered Spring Boot auto-configuration | Use only `WebMvcConfigurer`/`WebFluxConfigurer` for targeted customization |

When diagnosing, collect the actual `URL`, status, `Cache-Control`, `ETag`, `Last-Modified`, `Age`, `Vary`, `Content-Type`, `X-Content-Type-Options`, and edge headers if available. Compare the same URL at **Spring origin**, **CDN**, and **browser**. Use test accounts/tokens only in test environments; keep credentials out of logs and docs.

## 13. Comprehensive Hands-on Exercise

An order management application has:

- `GET /assets/main.js`: frontend JS deployed with the backend, currently keeping the same filename when code changes.
- `GET /assets/logo.svg`: public logo, updated infrequently.
- `GET /api/orders/me`: personal order history.
- `GET /dashboard`: post-login HTML page.
- A CDN currently configured by default with `public, max-age=86400` for **every GET**.

**Tasks:**

1. Redesign URLs and `Cache-Control` for all four endpoints. Identify which groups allow shared caching.
2. Configure Servlet `ResourceHandlerRegistry` or Reactive `ResourceHandlerRegistry` so hashed JS is cached for 365 days. Keep Spring Security's security headers.
3. Propose a policy for `logo.svg` if the logo is updated at a fixed URL. Explain the consequence of caching it for one year.
4. Point out the security flaw in the CDN rule caching all GETs and write a test plan with Alice/Bob.
5. Use `curl` and Developer Tools to verify cache headers, payloads, MIME types, `nosniff`, and post-deploy behavior.
6. Describe rollback handling when HTML already references a new JS bundle but the application must revert to the previous version.

**Solution hints:** Rename `main.js` to `main.<hash>.js` and use `public, max-age=31536000` (adding `immutable` once URL immutability is guaranteed); fixed-URL `logo.svg` uses a short TTL or `no-cache` with a validator if prompt updates are needed. `/api/orders/me` and `/dashboard` contain user-specific content, suited for `no-store` and authorization checks. The CDN must bypass both personal routes and shared-cache only public assets. During deployment/rollback, update HTML/manifests in proper order and retain still-referenced asset versions.

## References

- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default cache headers and mechanism allowing applications to set custom policies.
- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): dedicated caching for CSS/JavaScript/images and `HttpSecurity`.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): dedicated caching for static resources in WebFlux.
- [Spring Framework — Spring MVC Static Resources](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/static-resources.html): `ResourceHandlerRegistry`, `CacheControl`, `VersionResourceResolver`, and `ResourceUrlProvider`.
- [Spring Framework — WebFlux Config, Static Resources](https://docs.spring.io/spring-framework/reference/web/webflux/config.html): configuring resource handlers and conditional requests.
- [Spring Framework — WebFlux HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webflux/caching.html): `CacheControl`, `ETag`, and `Last-Modified`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, `public`, `private`, `no-cache`, `no-store`, and shared caches.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246.html): semantics of `immutable` for response freshness.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): verifying integrity of externally embedded files.
