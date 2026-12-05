# X-Content-Type-Options and nosniff

## 1. Context: The Browser Can Interpret the Same Response in Multiple Ways

A Spring Security web application serves many content types: HTML, JavaScript, CSS, JSON, images, fonts, and downloadable documents. The server uses the **`Content-Type`** header to indicate the response's data type (MIME type). For example:

```http
HTTP/1.1 200 OK
Content-Type: text/css

body { color: #16324f; }
```

If `Content-Type` is missing or wrong, some browsers may try to **guess the content type from the bytes** (*MIME sniffing*). For executable resources, guessing wrong can open unintended code execution paths. To reduce that risk, Spring Security emits by default:

```http
X-Content-Type-Options: nosniff
```

This header instructs the browser to honor the declared MIME type in situations specified by the standard, rather than reinterpreting mismatched content as a script or stylesheet.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's scope is configuring HTTP and browser defense layers in Spring Security—from CSRF, CORS, security headers, CSP, HSTS, and HTTP firewalls to session protection—for both **Servlet** and **Reactive**. The focus here is `X-Content-Type-Options`, MIME sniffing risks, interactions with cached resources, Spring MVC/WebFlux configuration, and diagnosing when browsers block scripts/CSS in deployment.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of `Content-Type`, MIME types, MIME sniffing, and `X-Content-Type-Options: nosniff`.
2. Predict how browsers react when a **script** or **stylesheet** is returned with an incorrect MIME type.
3. Distinguish `nosniff`'s protection mechanism from CSP, CORS, CORP, upload validation, and access control.
4. Keep or configure Spring Security's default headers on Servlet/WebFlux while serving accurate MIME types for content.
5. Test with MockMvc, WebTestClient, `curl`, and real browsers; pinpoint issues when reverse proxies/CDNs alter headers or cache stale responses.
6. Define policies for public scripts/CSS, private JSON, and user-uploaded files without relying on a single header alone.

## 2. What Is a MIME Type?

A MIME type describes the media format of an HTTP representation. The `Content-Type` header typically follows this syntax:

```http
Content-Type: type/subtype
Content-Type: type/subtype; charset=UTF-8
```

A few examples:

| Content | Common MIME type | Notes |
| --- | --- | --- |
| HTML | `text/html; charset=UTF-8` | HTML navigated as a page can contain scripts, forms, and embedded resources |
| CSS | `text/css` | Stylesheets must be served with this exact type |
| JavaScript | `text/javascript` | Standard JavaScript MIME type recommended for modern browsers |
| JSON | `application/json` | Data, not a JavaScript module or stylesheet |
| Plain text | `text/plain; charset=UTF-8` | Should not automatically be executed as script |
| SVG | `image/svg+xml` | SVG carries active content capabilities in certain contexts; treat untrusted SVGs cautiously |
| PNG | `image/png` | Cannot rely on `.png` filename if bytes are not actually PNG |
| JPEG | `image/jpeg` | Use accurate MIME type for images |
| WOFF2 font | `font/woff2` | Fonts are a distinct resource type from scripts and stylesheets |
| PDF | `application/pdf` | For private documents, add access control and proper cache policy |
| Unknown binary download | `application/octet-stream` | Can be paired with `Content-Disposition: attachment` to encourage downloading |

**Filenames are not the sole source of truth.** The path `/assets/app.js` could return login HTML due to a gateway misconfiguration; conversely, `/uploads/payload.txt` could contain JavaScript bytes. Browsers inspect the **actual received response**, especially `Content-Type` and the resource loading context, not merely the URL extension.

`Content-Type` on a request also matters—for instance, a JSON body sent to an API should carry `Content-Type: application/json`. However, `nosniff` is a **response header guiding resource handling in the browser**, and does not replace server-side request content-type checking or input validation.

## 3. MIME Sniffing and Security Risks

*MIME sniffing* is the process where a user agent guesses the content type by inspecting bytes or applying detection algorithms rather than trusting only the declared MIME type. Guessing can improve compatibility with legacy sites, yet when untrusted user-controlled content is involved, it can also lead to unintended execution.

### 3.1. Scenario: Uploaded File Used as Script

Suppose a website lets customers upload `notes.txt`, stored on the same origin as the application:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

console.log("Illustrative data loaded as code");
```

If an HTML page or attack path can embed this URL as a script and a browser interprets `text/plain` as JavaScript, untrusted content risks executing in the website's origin context. With:

```http
X-Content-Type-Options: nosniff
```

a compliant browser must refuse to use a `text/plain` response as a **script** because its MIME type is not a valid JavaScript MIME type.

This is a simple example to grasp the **defense goal**, not a claim that every modern browser executes mismatched JavaScript when `nosniff` is absent. Many modern MIME checks are already stricter, especially for JavaScript modules. `nosniff` remains valuable as an additional defense layer and an explicit declaration of server intent.

### 3.2. Scenario: JSON API Requested as Script

Response from an API:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff

{"name":"Alice","orders":3}
```

This is JSON data, not a JavaScript resource. When this URL is embedded as a normal **script**, `nosniff` causes the browser to enforce script MIME checks and refuse executing an `application/json` response as JavaScript.

Still, `nosniff` **is not a standalone way to keep JSON secret**. If the API carries personal data, you must still enforce authentication/authorization, apply proper caching policies (`no-store`), configure CORS, and handle cookies/tokens safely. For an authorized `fetch()`, `nosniff` does not forbid JavaScript from reading JSON just because the resource is not a script: **same-origin policy/CORS, server permissions, and fetch rules** govern that.

### 3.3. Scenario: Stylesheet Returned with Wrong MIME

A CSS file served as plain text:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Content-Type-Options: nosniff

main { display: grid; }
```

When linked via `<link rel="stylesheet" ...>`, the browser refuses to apply that response as a stylesheet where `text/css` is required. The visible result can be an **unstyled site**. This is often mistaken for "Spring Security broke CSS"; the real cause is an **incorrect MIME type**, and `nosniff` is doing its job.

### 3.4. Browser Decision Diagram

```mermaid
flowchart TD
    A["Browser requests a resource"] --> B["Receives Content-Type and X-Content-Type-Options"]
    B --> C{"Resource used as script or stylesheet?"}
    C -- "Yes" --> D{"Has nosniff?"}
    D -- "Yes" --> E{"MIME type matches destination?"}
    E -- "Yes" --> F["Continue other security checks"]
    E -- "No" --> G["Block resource for that destination"]
    D -- "No" --> H["Follow browser/script-type MIME rules"]
    C -- "No" --> I["Apply MIME and security rules for corresponding request type"]
    H --> F
    I --> F
```

The diagram is simplified to highlight **script/style** contexts. MIME checks also depend on script type (classic/module), mode, CORS, CSP, and other spec rules; `nosniff` does not turn every request into "must match a single fixed MIME type."

## 4. What Exactly Does `X-Content-Type-Options: nosniff` Do?

The standard syntax used in practice:

```http
X-Content-Type-Options: nosniff
```

The header name carries a historical `X-` prefix, while `nosniff` is the specified and implemented value. Do not write `X-Content-Type-Options: no-sniff` or `X-Content-Type-Options: true` expecting browsers to treat them identically.

### 4.1. For Scripts and Stylesheets

Under modern browser Fetch/MIME models, `nosniff` has a clear effect when the request destination is:

- **`script`:** Blocks responses whose MIME type is not among recognized JavaScript MIME types.
- **`style`:** Blocks responses whose MIME type is not `text/css`.

Comparison examples:

| Resource loaded | Response `Content-Type` | Has `nosniff` | Expected outcome in proper context |
| --- | --- | --- | --- |
| `<script src="/app.js">` | `text/javascript` | Yes | Valid MIME for script execution consideration; CSP and other checks still apply |
| `<script src="/app.js">` | `text/plain` | Yes | **Blocked** due to wrong MIME |
| `<script src="/data.json">` | `application/json` | Yes | **Blocked** when loaded as a script |
| `<link rel="stylesheet" href="/app.css">` | `text/css` | Yes | Valid MIME for stylesheet application |
| `<link rel="stylesheet" href="/app.css">` | `text/html` | Yes | **Blocked**; often caused by a route fallback returning HTML |
| Request `fetch("/api/data")` | `application/json` | Yes | Not blocked merely because JSON is not a script; readability depends on SOP/CORS |
| Navigating to `/help.html` | `text/html` | Yes | `nosniff` does not block HTML rendered in navigation context |

Do not conclude "`nosniff` blocks every response lacking `Content-Type`" regardless of context. Missing valid MIME on scripts/styles can block loading, while other fetch destinations follow their own rules.

### 4.2. Effects Beyond Script/Style: Mitigating Certain Cross-Origin Reads

Beyond script/style checks, some browsers apply or have applied **Cross-Origin Read Blocking (CORB)** and successor mechanisms like **Opaque Response Blocking (ORB)** to reduce cross-origin leaks of sensitive content in `no-cors` requests. `nosniff` combined with `Content-Type` such as HTML, JSON, or XML can influence how responses are classified or blocked in some implementations.

**Do not treat this as a uniform rule across all browsers and all fetch types.** Controlling cross-origin read access remains the job of same-origin policy, CORS, CORP/COEP if required by architecture, and origin authorization. `nosniff` does not itself grant or deny cross-origin access at the app's discretion.

### 4.3. What `nosniff` **Does Not** Do

- **Does not fix a wrong `Content-Type`.** It tends to surface MIME errors visibly instead of masking them via sniffing.
- **Does not turn malicious HTML into safe text.** If the server intentionally returns `Content-Type: text/html` and lets browsers navigate to it, `nosniff` does not neutralize scripts inside that HTML.
- **Does not enforce access control** for APIs or files; the server still needs authentication/authorization.
- **Does not stop all XSS.** Valid-MIME scripts containing flaws can still execute; output encoding, validation, CSP, and safe DOM design are required.
- **Is not an antivirus** or upload inspection tool.
- **Does not guarantee download instead of inline display.** Also use `Content-Disposition: attachment` and safe file delivery policies.
- **Is not a cache policy.** It does not stop browsers/CDNs from storing data; `Cache-Control` handles that.
- **Does not replace HTTPS/HSTS, CSRF, CORS, or HTTP firewalls.** Those defense layers address different threats.

## 5. Common MIME Errors in Real-World Applications

### 5.1. JS URL Receives Login Page HTML

An SPA loads:

```html
<script src="/assets/app.8a71c4.js" defer></script>
```

However, a misrouted proxy, Spring Security redirect to login, or overly broad SPA fallback returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html
X-Content-Type-Options: nosniff

<!doctype html><html>...Login...</html>
```

The browser **refuses** to treat that HTML as a script. The console typically reports an execution refusal due to an invalid MIME type.

Investigate **why the asset path received HTML** instead of turning off `nosniff`. Typical causes:

1. Security rules forbid unauthenticated access to public assets, redirecting/forwarding to the login page.
2. The resource handler cannot find the file, so a global fallback serves `index.html`.
3. A CDN cached an HTML response for a URL that should serve JavaScript.
4. Proxy rewrites, context path, or cache keys are misconfigured.
5. The hashed filename changed, yet stale HTML still references a removed file.

### 5.2. CSS Served as `application/octet-stream`

CSS carrying `application/octet-stream` can be blocked by browsers when loaded as a stylesheet, especially with `nosniff`. Fix the file delivery to return `text/css`. Never default to `application/octet-stream` for **all** assets just to avoid configuring MIME mappings.

### 5.3. JavaScript Served Wrongly from Object Storage/CDN

An upload pipeline to object storage might upload `app.js` with metadata:

```http
Content-Type: application/octet-stream
```

The CDN preserves that metadata in a long-lived cache. In production, JS is blocked despite valid file bytes. Fix the `Content-Type` metadata at the source, purge or version the CDN entry, and verify the final response. Changing `X-Content-Type-Options` to something else is not a valid security fix.

### 5.4. Uploaded Files Served Publicly as Active Content

A user-uploaded file may contain HTML, SVG, JavaScript, or unexpected bytes despite a `.txt`/`.png` extension. If served from the same origin as the application and allowed to render as HTML, that content can run with the application's origin privileges or cause related risks.

Defense in depth:

- Verify ownership and authorization for private files.
- Validate file types against an allowlist, size limits, and file signatures as required; never trust only the filename or upload request's `Content-Type`.
- Store files outside the public web root unless direct serving is permitted.
- Return a safe fixed MIME type for untrusted files and use `Content-Disposition: attachment` where appropriate.
- Consider serving user content from a **separate origin that shares no auth cookies** with the main app.
- For SVG/HTML that must render inline, enforce dedicated sanitization/sandboxing/CSP; `nosniff` does not sanitize content.
- Set `Cache-Control: no-store` for private documents and bypass shared caches per policy.

## 6. Spring Security's Default Header

When default HTTP security headers are enabled, Spring Security emits:

```http
X-Content-Type-Options: nosniff
```

Spring Security also includes writers for `X-Frame-Options`, cache security headers, HSTS, and others depending on rules and environment. **Not every protective header appears on every response**: for example, HSTS depends on HTTPS context and app config. Still, `nosniff` is a valuable default to retain.

### 6.1. Both Servlet and Reactive Support It

- In **Servlet**, `HttpSecurity.headers(...)` configures HTTP response header writers. The relevant component is `ContentTypeOptionsHeaderWriter`.
- In **Reactive**, `ServerHttpSecurity.headers(...)` configures header writers for `ServerWebExchange`. The relevant component is `ContentTypeOptionsServerHttpHeadersWriter`.

Example Spring Security Servlet configuration preserving defaults:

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
            .requestMatchers("/assets/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().permitAll());

        // Do not disable http.headers(): keep X-Content-Type-Options and defaults.
        return http.build();
    }
}
```

Equivalent example in WebFlux:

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
                .pathMatchers("/assets/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .build();
    }
}
```

These two configurations are **two separate implementation choices**; do not register overlapping filter chains and controllers on the same routes to illustrate a single app. Policies for CSRF, sessions, resource server, CORS, and method security must be configured additionally for real apps.

### 6.2. Do Not Disable All Security Headers to Fix a MIME Error

You may encounter the following when a developer tries to make CSS/JS "work again":

```java
// Servlet: configuration example to avoid just to work around a MIME error.
http.headers(headers -> headers.disable());
```

This disables Spring Security's **security headers mechanism** through that DSL, removing multiple defenses rather than just `nosniff`. It also fails to fix why `Content-Type` was wrong.

If a specialized app genuinely needs to modify the `contentTypeOptions` writer, review the security impact for your Spring Security version and test thoroughly. For normal websites, **keeping `nosniff` and fixing `Content-Type`/routing** is the proper approach.

### 6.3. Cache Policies and MIME Work Independently

Spring Security usually emits the anti-cache group:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

This group is **not** `X-Content-Type-Options`. When an application sets a custom `Cache-Control` for public assets such as `public, max-age=31536000`, there is no reason to remove `nosniff`.

A response can carry both at once:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000
X-Content-Type-Options: nosniff
```

This configuration suits a **public** JS bundle with a content-fingerprinted URL. For personal data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

The two headers govern **two different concerns**: MIME interpretation and HTTP caching. A cache policy does not protect JS against MIME sniffing, and `nosniff` does not protect JSON against wrong CDN caching.

## 7. Configuring Accurate MIME for Static Resources in Spring MVC (Servlet)

Spring MVC serves static resources via `ResourceHandlerRegistry` and `WebMvcConfigurer`. The resource handler selects MIME types using Spring/container media-type resolution and metadata; applications must verify **actual returned headers** in the deployment environment.

### 7.1. Public Resources Cached Under Control

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class PublicResourcesMvcConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());
    }
}
```

The example assumes `/assets/app.a8c21f.js` and `/assets/site.16bdeb.css` are public files built with content-hashed filenames. When files change, URLs must change; only then is long-term caching appropriate.

**Note:** `setCacheControl(...)` configures **Cache-Control**, not MIME type. Never assume having `max-age` makes browsers skip `Content-Type` checks. JS needs `text/javascript` (or a browser-accepted JavaScript MIME), and CSS needs `text/css`. `X-Content-Type-Options: nosniff` should still be present.

In Spring Boot, implementing `WebMvcConfigurer` is typically enough to register resource handlers; `@EnableWebMvc` is unnecessary here and can alter auto-configuration.

### 7.2. JSON APIs: Declaring the Right Representation

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountServletController {

    @GetMapping(value = "/api/account/me",
                produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

Under the security configuration in Section 6, `/api/**` requires authentication. This snippet returns only the username for illustration; a real API must check data permissions, limit DTO fields, and avoid exposing unnecessary secrets in responses.

Key headers include:

```http
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

`produces` and `ResponseEntity.contentType` establish the representation type; `nosniff` guards against browser misinterpretation in checked contexts; `no-store` protects HTTP caching. None of these three replaces the others.

### 7.3. Private File Downloads: Attachment Instead of Inline

For user-uploaded files or personal PDFs, a safe approach is **forcing download** rather than letting browsers render untrusted content directly under the main application origin.

Structural handler example:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrivateDocumentController {

    private final AuthorizedDocumentService documents;

    PrivateDocumentController(AuthorizedDocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/api/documents/{id}/download")
    ResponseEntity<Resource> download(
            @PathVariable UUID id, Authentication authentication) {

        var file = documents.loadAuthorized(id, authentication.getName());
        var disposition = ContentDisposition.attachment()
            .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
            .build();

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
            .cacheControl(CacheControl.noStore())
            .body(file.resource());
    }
}
```

**This is structural sample code, not a standalone runnable class**: `AuthorizedDocumentService` and the `file` metadata must be defined by the application and perform **ownership/tenant authorization checks** before loading the file, while also sanitizing the download filename. `application/octet-stream` paired with `Content-Disposition: attachment` fits when the intent is downloading untrusted files instead of inline rendering. CSP/sandbox policies or origin isolation may also be required in document-serving architectures.

Never use `nosniff` as a substitute for upload validation or trust the `Content-Type` declared by the uploader. For documents holding personal data, retain `Cache-Control: no-store` and prevent shared caches from storing the file.

## 8. Corresponding Configuration in Spring WebFlux (Reactive)

### 8.1. Reactive Resource Handler

WebFlux provides a similar resource handler API in a different package:

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.reactive.config.ResourceHandlerRegistry;
import org.springframework.web.reactive.config.WebFluxConfigurer;

@Configuration
class PublicResourcesWebFluxConfig implements WebFluxConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());
    }
}
```

Note that `ResourceHandlerRegistry` here comes from `org.springframework.web.reactive.config`, not `web.servlet.config`.

Just like Servlet, this sets the **cache** policy for public assets, not MIME settings. Verify that accurate MIME types appear on responses after passing through WebFlux, gateway, and CDN. Spring Security Reactive includes `X-Content-Type-Options: nosniff` by default unless the corresponding header writer is disabled.

### 8.2. Reactive API Returning JSON with Accurate MIME

```java
import java.security.Principal;
import java.util.Map;

import reactor.core.publisher.Mono;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountReactiveController {

    @GetMapping(value = "/api/account/me",
                produces = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

This is an **alternative** to the Servlet controller in Section 7. Spring WebFlux's reactive model does not change the HTTP meaning of `Content-Type`, `Cache-Control`, or `X-Content-Type-Options`. If code explicitly modifies headers on `ServerHttpResponse`, it must do so before the response commits.

### 8.3. Reactive-Specific Considerations

- Static resource mappings and security route matchers must match real paths; never let JS requests fall into login redirects or HTML fallbacks.
- Streaming responses (`Flux`, SSE, file streaming) have distinct commit timing and MIME behavior; configure the right content type before writing the body.
- Personalized JSON still requires authentication/authorization and `no-store`, regardless of `Mono`/`Flux`.
- If an upstream gateway rewrites `Content-Type`, both WebFlux and Servlet are affected alike.
- When configuring CORS for a cross-origin frontend, verify CORS/credential policies independently. `nosniff` does not grant cross-origin JavaScript permission to read responses outside CORS policy.

## 9. Interactions with CDN, Reverse Proxy, and Browser Caches

In the **Caching and MIME** chapter, a MIME bug can **linger due to caching**. For example, the origin fixes `Content-Type` from `text/plain` to `text/javascript`, yet a CDN still holds an old cached copy of `/assets/app.js` with a one-day TTL. Browsers keep receiving the old header and blocking the script.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN cache
    participant S as Spring origin
    B->>C: GET /assets/app.1234.js
    C->>S: Cache MISS
    S-->>C: 200 + text/plain (wrong MIME) + nosniff
    C-->>B: 200 + text/plain
    Note over B: Script blocked due to nosniff
    Note over S: Origin fixes to text/javascript
    B->>C: GET same URL
    C-->>B: Cache HIT + old text/plain
    Note over B: Remains blocked until cache updates/expires
```

### 9.1. Resolving Cached Assets with Wrong MIME

1. Confirm the response at the **direct origin** has the right `Content-Type` and `nosniff` remains enabled.
2. Compare against responses from CDN/reverse proxy; inspect `Age`, `X-Cache`, or other cache status headers if available.
3. Fix MIME metadata in object storage, static server, or application.
4. **Purge/invalidate the faulty CDN entry** if operational policy permits; or publish a new asset with a **new hashed URL** and update HTML/manifests.
5. Check private browser caches and service worker `CacheStorage` if a PWA cached the broken copy.
6. Re-test directly against the live public URL after fixing.

**Never disable `nosniff` just to make a wrong-MIME file load.** When the body is genuinely JavaScript, fix its type; when the body is HTML/an error page, fix routing/status; when the resource is untrusted, never try to force browsers to interpret it as code.

### 9.2. Dedicated Cache-Control for Public Resources

Immutable, content-hashed JavaScript file:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
X-Content-Type-Options: nosniff
```

Corresponding CSS file:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
X-Content-Type-Options: nosniff
```

These are policies you **can** use when URLs change whenever files change. `CacheControl.maxAge(...).cachePublic()` in Spring does not automatically guarantee emitting `immutable`; inspect the final response if that directive is required.

Private JSON/HTML:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

Prohibit shared caches from storing personalized responses using appropriate policies and CDN bypass configs. `nosniff` does not prevent CDNs from caching responses or replaying them across accounts.

### 9.3. Never Rely on Cache Keys or `Vary` Alone for Private Data

`Vary: Accept-Encoding`, `Vary: Accept-Language`, or related headers help select **variants** in a cache; they do not enforce authorization. For user data, if a CDN forces caching by URL and ignores cookies/sessions, another user can receive someone else's body without the request reaching Spring Security. Sensitive APIs require `no-store` and shared-cache bypass, even when `Content-Type` and `nosniff` are both accurate.

## 10. Testing with HTTP Clients and Browsers

### 10.1. `curl` Inspects Headers, Not Browser MIME Enforcement

Check JS:

```bash
curl -sS -D - -o /dev/null \
  'https://app.example.com/assets/app.1234.js'
```

Expect `200`, an appropriate JavaScript MIME type in `Content-Type`, `X-Content-Type-Options: nosniff`, and the asset's intended cache policy. Check CSS:

```bash
curl -sS -D - -o /dev/null \
  'https://app.example.com/assets/site.5678.css'
```

Expect `Content-Type: text/css` and `X-Content-Type-Options: nosniff`. Check JSON API with **test environment** credentials:

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer <test-token>' \
  'https://app.example.com/api/account/me'
```

Expect `Content-Type: application/json`, `Cache-Control` containing `no-store`, and `X-Content-Type-Options: nosniff`.

**Limitation:** `curl` only displays status/headers/body; it **does not load scripts like a browser**, execute JavaScript, or apply `nosniff` like Fetch. A wrong-MIME response where `curl` exits 0 can still be blocked by browsers.

### 10.2. Testing with Developer Tools

In Chrome/Edge/Firefox/Safari, open the Network panel:

1. Load a page with `<script src="...">` and `<link rel="stylesheet" href="...">`.
2. Locate resource requests and inspect **Request URL**, status, redirect chain, `Content-Type`, and `X-Content-Type-Options`.
3. Check the Console for messages refusing execution due to mismatched MIME types.
4. If JS receives `text/html`, inspect the response body to see whether it is a login page, `index.html`, an error page, or a proxy response; fix routing rather than weakening browser headers.
5. If CSS receives `text/plain`, fix server/static resource MIME mappings.
6. Compare origin against CDN; if `Age` or cache status shows a stale entry, verify invalidation and versioned asset paths.

**Do not draw conclusions solely from opening a JS URL directly in a browser tab.** Direct navigation follows different rules from loading that URL via `<script>`. Reproduce the exact **request destination** to confirm `nosniff` blocking behavior.

### 10.3. Negative Testing: Intentionally Returning Wrong MIME in a Test Environment

Create a test page **containing no real data** that embeds a script:

```html
<script src="/test/wrong-type-script.js"></script>
```

Response from the test endpoint:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Content-Type-Options: nosniff

window.__wrongTypeScriptRan = true;
```

Expectation: the browser **does not execute that script**; `window.__wrongTypeScriptRan` is not set by the wrong-MIME resource. For stylesheets, test `Content-Type: text/html` or `text/plain` on a CSS file and confirm the browser refuses to apply the stylesheet.

This is an intentional test **strictly for test environments**; never leave wrong-MIME test endpoints exposed in production. Pair it with positive tests using `Content-Type: text/javascript` and `text/css` to verify valid assets load cleanly.

### 10.4. Test Without Depending on Exact Error Message Text

Console error messages vary across browser versions, script types, loading modes, and CSP. Assert **technical conditions**: resources are served with accurate MIME types, `nosniff` is present, browsers accept or block resources as intended, and no unintended redirects or HTML responses occur on asset URLs.

## 11. Automated Testing in Spring MVC

Use MockMvc with Spring Security filters to verify **application responses** carry expected headers. Spring Boot Test example:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletNosniffTest {

    @Autowired MockMvc mvc;

    @Test
    void accountJsonHasNosniffAndNoStore() throws Exception {
        mvc.perform(get("/api/account/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    void cssIsServedAsCssWithNosniff() throws Exception {
        mvc.perform(get("/assets/site.5678.css"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith("text/css"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

The CSS test requires `classpath:/static/assets/site.5678.css` **to exist in the test fixtures** and the request to traverse the security filter chain. Without that file, it returns `404` and cannot verify MIME behavior. If a test runs a standalone controller without `springSecurity()`, `nosniff` may be absent even when the real app configures Security headers properly.

MockMvc assertions prove **origin headers**; they do not verify whether browsers execute/block scripts or whether gateways/CDNs preserve headers.

## 12. Automated Testing in Spring WebFlux

Example using `WebTestClient` with Spring Boot Test and a WebFlux app:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveNosniffTest {

    @Autowired WebTestClient client;

    @Test
    void accountJsonHasNosniffAndNoStore() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/api/account/me")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON)
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*")
            .expectBody().jsonPath("$.user").isEqualTo("alice");
    }

    @Test
    void cssIsServedAsCssWithNosniff() {
        client.get().uri("/assets/site.5678.css")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.valueOf("text/css"))
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
```

This test assumes Spring Security test support and `WebTestClient` have the filter chain wired; depending on Spring Boot/Spring Security versions and client setup, explicit `springSecurity()` configuration may be required. Just like Servlet, the asset test needs a real fixture file.

For end-to-end testing, call public URLs through the gateway/CDN and open them in a real browser to verify client-side MIME behavior. Never assume origin headers survive every edge layer unchanged.

## 13. Related Defense Layers That Do Not Replace `nosniff`

| Defense layer | Purpose | Relationship to MIME sniffing |
| --- | --- | --- |
| **`X-Content-Type-Options: nosniff`** | Restricts browsers from using mismatched responses as scripts/styles and participates in certain cross-origin read protections | Primary defense covered in this lesson |
| **Accurate `Content-Type`** | Declares the real representation | Prerequisite so valid scripts/styles still work with `nosniff` |
| **CSP** | Governs script/style sources and content execution policies | Mitigates XSS; does not fix wrong MIME |
| **CORS** | Controls response readability from cross-origin JavaScript | Does not replace `nosniff`; not an upload content filter |
| **CORP/COEP** | Controls certain cross-origin embedding/sharing scenarios | Aids resource isolation, distinct from MIME verification |
| **`Content-Disposition`** | Guides browsers to download or display inline | Useful for untrusted files; does not sanitize bytes |
| **`Cache-Control`** | Controls whether HTTP caches may store/reuse responses | Prevents storing sensitive data; does not check MIME |
| **HSTS/HTTPS** | Prevents downgrades and protects transport | Does not distinguish JSON from JavaScript |
| **CSRF** | Mitigates unwanted state-changing requests via ambient credentials | Does not govern how browsers load scripts/styles |
| **HTTP & method authorization** | Determines whether caller may view data | Mandatory for private APIs/files even when `nosniff` is enabled |

For example, an API returning HTML containing Alice's data with `text/html` and `nosniff` **can still leak data if a CDN mis-cached the response**. Conversely, a public JS file with proper `Cache-Control: public` yet served as `text/plain` will be blocked by browsers under `nosniff`. Both content security and caching policies must be handled **independently**.

## 14. Diagnosing Deployment Conflicts

| Symptom | Common causes | Inspection/remediation |
| --- | --- | --- |
| Script blocked due to `text/html` MIME | Login page, SPA fallback, HTML `404`, or proxy error returned on JS URL | Check status/redirects/body of JS request; fix routing/resource mapping |
| Valid JS bytes yet MIME is `text/plain` | Static server/object storage set wrong metadata | Fix `Content-Type: text/javascript`, purge or re-version CDN URL |
| CSS ignored because MIME is `application/octet-stream` | Wrong MIME mapping | Fix `Content-Type: text/css` |
| Fails only in production, works in dev | CDN cached stale headers or proxy overwrote `Content-Type` | Compare origin vs. edge; inspect `Age`/cache status |
| Browser blocks script yet `curl` succeeds | `curl` does not enforce browser script/style loading checks | Use browser DevTools and test with real request destination |
| `nosniff` missing on a response | URL bypasses security filter chain, headers disabled, or gateway strips header | Check `SecurityFilterChain`/`ServerWebFilterChain` mapping, origin/edge |
| Dangerous HTML page still runs JS despite `nosniff` | Response is valid HTML in navigation; `nosniff` does not sanitize HTML | Use output encoding, CSP/sandbox, separate origins, and upload controls |
| JSON API read by same-origin JS despite `nosniff` | `nosniff` does not forbid `fetch()` from reading authorized JSON | Verify API authorization, SOP/CORS, and cache policy |
| Uploaded file has image extension yet contains HTML | Trusted only filename/request `Content-Type` | Validate bytes and file types; use attachment/separate origin |
| Browser still gets wrong MIME after fixing | HTTP cache/CDN/service worker holds stale response | Purge, change URL fingerprint, check `CacheStorage` and final headers |
| CSS/JS caches properly yet security headers disappear | CDN or static host serves directly without Spring Security | Configure headers on the actual asset-serving tier; do not assume Spring filters are always in path |
| Personal JSON API gets `public, max-age` | Wrong cache policy in controller/gateway | Set `no-store`, bypass shared caches, and test with two accounts |
| Issue occurs in only one browser | MIME/module/CORB/ORB and cache rules differ across engines | Check Fetch/MIME specs and test supported browsers |

### Ordered Investigation Checklist

1. **Identify the failing request**: exact URL, method, destination (script/style/fetch/navigation), and status.
2. **Inspect final response**: `Content-Type`, `X-Content-Type-Options`, `Cache-Control`, `Content-Disposition`, redirects, `Age`.
3. **Compare with origin**: does the resource handler or controller return the intended file/representation?
4. **Compare with CDN/proxy**: is it rewriting, hitting cache, altering MIME metadata, or caching error responses?
5. **Check the browser**: DevTools Network + Console, module/classic script, CSP, CORS, service worker.
6. **Fix the root cause**: right resource path, right MIME, keep `nosniff`, protect uploads, purge caches when needed.
7. **Re-run both positive and negative tests**: valid JS/CSS loads; wrong-MIME resources are refused as scripts/styles; private APIs are never shared-cached.

Never place bearer tokens, session cookies, or real customer data into investigation logs or test reports.

## 15. Comprehensive Hands-on Exercise

A Spring Security system exposes these routes:

- `GET /assets/main.32ab6d.js`: public JavaScript; CDN caches for one year.
- `GET /assets/theme.77d2c.css`: public CSS.
- `GET /api/account/me`: JSON containing logged-in profile.
- `GET /api/documents/{id}/download`: private user-uploaded file that may contain HTML or SVG.
- `GET /index.html`: HTML entry point for the SPA.

One deployment day, browsers report scripts refused due to `text/html` MIME. Inspection shows the CDN sometimes serves `index.html` for `main.32ab6d.js`. The dev team proposes **disabling `X-Content-Type-Options`** to keep the site working.

### Requirements

1. Explain why disabling `nosniff` is not the right fix.
2. Specify the expected HTTP status, `Content-Type`, and cache policy for all five URL groups above.
3. State which Spring Security rules permit public assets and which APIs must require authentication.
4. Choose how to serve private uploaded files so untrusted HTML/SVG never becomes active same-origin content.
5. Describe steps to inspect CDN, asset fingerprinting, and SPA fallback to resolve JS receiving HTML.
6. Write a MockMvc or WebTestClient test verifying CSS has `text/css` and the response includes `nosniff`.
7. Outline a negative test proving a `text/plain` script does not execute under `nosniff`.
8. Explain why `Cache-Control: no-store` is necessary for private JSON yet does not replace `nosniff`, and vice versa.

### Solution Hints

- **Public JS:** `200`, `Content-Type: text/javascript`, `Cache-Control: public, max-age=31536000` when the URL is genuinely versioned; `X-Content-Type-Options: nosniff`.
- **Public CSS:** `200`, `Content-Type: text/css`, similar caching if filename includes a hash; keep `nosniff`.
- **Personal JSON:** `200` only when authorized, `Content-Type: application/json`, `Cache-Control: no-store`, and `nosniff`; when unauthenticated, appropriate status (`401` or flow redirect), never letting CDNs cache per-user bodies.
- **Private file downloads:** check permissions before loading file; use `Content-Disposition: attachment` and a safe MIME like `application/octet-stream` when download is intended; `no-store`; validate filenames and stored file types.
- **SPA HTML:** `Content-Type: text/html` is right for real HTML requests, but **never use HTML fallback to answer `/assets/*.js`**. Use a short cache policy or revalidation so new HTML/manifests are picked up.
- **Incident root cause:** CDN/cache key or server rewrite is returning HTML for JS URLs; fix routing and caching, purge bad responses or release new asset URLs, and verify in browser Network and Console.
- **Negative test:** local test endpoint returns a `text/plain` script with `nosniff`; embed via `<script>` in a browser and confirm the script does not run.
- **Do not disable `nosniff`:** it helps detect/block wrong-type response usage; disabling it solves neither access control, MIME mapping, cache bugs, nor untrusted content.

## References

- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default `X-Content-Type-Options: nosniff` and security headers.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring header writers in Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring header writers in WebFlux.
- [Fetch Standard — X-Content-Type-Options](https://fetch.spec.whatwg.org/#x-content-type-options-header): `nosniff` processing when checking responses for specific request destinations.
- [MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/): MIME detection algorithm and browser content interpretation cases.
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options): syntax, examples, and effects on `script`/`style`.
- [MDN — Common MIME types](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types/Common_types): table of common MIME types.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition): browser handling of inline/attachment.
- [Spring Framework — MVC Static Resources](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/static-resources.html): `ResourceHandlerRegistry`, caching, and URL versioning.
- [Spring Framework — WebFlux Configuration](https://docs.spring.io/spring-framework/reference/web/webflux/config.html): resource handlers and reactive web config.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): scope of `Cache-Control` and shared/private caches; differences from MIME protection.
