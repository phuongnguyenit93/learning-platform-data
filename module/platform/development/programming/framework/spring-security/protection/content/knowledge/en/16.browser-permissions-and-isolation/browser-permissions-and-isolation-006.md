# Cross-Origin-Resource-Policy and Resource Usage Scope

## 1. The Problem: Which Websites May Display an Application's Resources?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement multiple HTTP and browser defense layers with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection, for both **Servlet** and **Reactive/WebFlux**. In the **Browser Permissions and Isolation** chapter, **Cross-Origin-Resource-Policy (CORP)** is a mechanism enabling the server hosting a resource to restrict where that resource may be loaded in **`no-cors` mode**.

Suppose a learning platform at `https://learn.example.com` has three types of resources:

- A learner's avatar at `/account/avatar.png`, viewable only by authorized users.
- A public brand logo at `/assets/public/logo.png`, needing to appear across multiple websites.
- A shared chart across applications under the organization's subdomains at `/assets/team/chart.png`.

The development team must answer different questions: which resources are genuinely public, which belong strictly to the same origin, and are there resources permitted to be embedded from another origin that is still same-site? Applying the same CORP value to all three groups can cause **broken functionality or broader embedding than intended**.

Example response for a private image:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

In supporting browsers, this header instructs the browser to **block usage of the image response by `no-cors` requests coming from other origins**. It does not authenticate users on its own, does not turn the image into a secret resource, and does not block every way of fetching via HTTP.

**Primary goal:** choose `same-origin`, `same-site`, or `cross-origin` according to **each resource's actual usage scope**, combine with other access controls, and test in browsers.

After this lesson, you will be able to:

1. Correctly identify that **CORP belongs on the resource response**, not as an arbitrary policy placed on a parent page.
2. Distinguish the three CORP values, **origin/site** relationships, and `no-cors` request requirements.
3. Explain how **COEP `require-corp`** cooperates with CORP or CORS to load resources.
4. Configure CORP per URL in **Spring Security Servlet** and **Reactive/WebFlux**.
5. Design positive/negative tests and diagnose issues involving CDNs, caches, CSP, CORS, or reverse proxies.

## 2. Which Resource Responses Does CORP Protect?

**`Cross-Origin-Resource-Policy`** is an **HTTP response header** sent by a server serving a resource such as an image, script, stylesheet, media, or an embeddable response in applicable contexts.

For example, a document on `https://app.example.net` contains:

```html
<img
  src="https://learn.example.com/account/avatar.png"
  alt="Profile avatar">
```

The image request in the typical example may use `no-cors` mode. If the **image response** emits:

```http
Cross-Origin-Resource-Policy: same-origin
```

the browser may refuse to provide that response to the embedding context on `app.example.net`, because the requesting source is not same-origin with the image.

If you place this header **only on `app.example.net`'s HTML response** without CORP on the image response, you cannot consider the image protected by CORP. What matters is **which response the browser uses as a subresource**.

### Which Risks Are Mitigated?

A malicious page might attempt to embed resources to which the user has an active logged-in session, such as private images or responses carrying personalized state. Although Same-Origin Policy prevents the attacker's script from directly reading bytes of a cross-origin `no-cors` response, a resource loading successfully can still leave **observable signals**: load timing, `load`/`error` events, image dimensions, or rendering differences. Such inference techniques fall under **cross-site leaks (XS-Leaks)**.

CORP helps narrow one class of such surfaces by instructing browsers **not to deliver `no-cors` resources to disallowed origins**. However, it is **not a defense against all XS-Leaks**: applications must still manage authorization, cookies, CORS, caching, CSP, and response design.

### What Can CORP Not Do?

- Does not reject direct HTTP requests from `curl` or tools that do not enforce CORP.
- Does not replace **authentication or authorization** in controllers/services.
- Does not grant JavaScript permission to read cross-origin responses like CORS does.
- Does not control which websites may embed **HTML documents** via `frame-ancestors`/XFO.
- Does not limit which script/image sources a document **is allowed to request** like CSP `script-src`/`img-src`.
- Does not guarantee every browser and every request type enforces CORP identically.

CORP is a **rule on how browsers consume resource responses**, not an access control system replacing the backend.

## 3. The Three Values of Cross-Origin-Resource-Policy

CORP uses three primary values:

```http
Cross-Origin-Resource-Policy: same-origin
```

```http
Cross-Origin-Resource-Policy: same-site
```

```http
Cross-Origin-Resource-Policy: cross-origin
```

| Value | Scope the resource actively permits for applicable CORP checks | Typical use case |
| --- | --- | --- |
| `same-origin` | Only matching requests **same-origin** with the resource | Responses needing to restrict external-origin embedding; defensive choice for internal resources |
| `same-site` | Requests belonging to the **same site** under browser rules, possibly across subdomains/origins | Resources shared across subdomains of one site where all participating origins are trusted |
| `cross-origin` | Allows cross-origin contexts to use the resource in applicable CORP cases | **Genuinely public** images, scripts, or assets intended for embedding on external websites |

**There is no `none` or `*` value in standard CORP syntax.** To select "same origin only", use `same-origin`; to permit cross-origin under CORP, use `cross-origin`. `cross-origin` is not synonymous with `Access-Control-Allow-Origin: *`.

### 3.1. What Is `same-origin`?

An HTTP(S) **origin** is defined by **scheme, host, and port**. For example, resource `https://learn.example.com/assets/private.png`:

| Page requesting resource | Same origin? |
| --- | --- |
| `https://learn.example.com/course/42` | Yes |
| `https://learn.example.com:443/course/42` | Yes (default HTTPS port) |
| `https://learn.example.com:8443/course/42` | No (different port) |
| `http://learn.example.com/course/42` | No (different scheme) |
| `https://portal.example.com/course/42` | No (different hostname) |

With `same-origin`, cross-origin `no-cors` requests subject to CORP checks can be blocked. **Belonging to the same organization or domain family does not make two URLs same-origin.**

### 3.2. `same-site` Is Broader Than `same-origin`

**Site** is typically defined as *schemeful site*: scheme plus the registrable domain, based on rules such as the Public Suffix List; for special hostnames or IP addresses, browsers apply corresponding rules.

Consider two pages:

```text
https://learn.example.com
https://static.example.com
```

They are **cross-origin** due to differing hostnames, yet usually **same-site** when sharing scheme and registrable domain `example.com`. When `static.example.com` serves a resource with `CORP: same-site`, a document at `learn.example.com` can embed the `no-cors` resource under this policy.

However, `https://learn.example.com` and `http://static.example.com` may be **cross-site** under the schemeful site model because their schemes differ. `same-site` does not mean "same company" or "same IP range".

**Risk:** if an application has subdomains serving user-generated content, untrusted subdomains, or poorly maintained systems, `same-site` may be broader than necessary. Use it only after inventorying all same-site origins and their trust levels.

### 3.3. `cross-origin` Is an Opt-In for Resource Embedding

A public logo image can be served as:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cache-Control: public, max-age=3600
Cross-Origin-Resource-Policy: cross-origin
```

This allows the image to be used cross-origin in applicable CORP scenarios, such as an external-origin document with `COEP: require-corp` loading the image via `no-cors`.

**`cross-origin` does not automatically allow JavaScript to read bytes via CORS-mode `fetch`.** A script wanting to read data from a cross-origin response still needs valid CORS or another appropriate mechanism. Meanwhile, the server must still distinguish public vs. private resources at the business layer.

## 4. Distinguishing CORP from CORS at the Request-Mode Level

The easiest mistake is thinking `Cross-Origin-Resource-Policy` and `Access-Control-Allow-Origin` are interchangeable. In fact, they serve different verification paths.

### 4.1. An Ordinary Image May Use `no-cors`

```html
<img
  src="https://assets.partner.example/images/guide.png"
  alt="Illustration">
```

For cross-origin images loaded normally, browsers can use `no-cors`. Even when the image renders, JavaScript in the parent page cannot read pixels via canvas unless required safety conditions are satisfied.

If the **image response** has `CORP: same-origin` while the parent page is cross-origin, a CORP-enforcing browser can **block use of the image altogether**, not merely restrict canvas pixel reads.

### 4.2. Switching an Image to CORS Mode with `crossorigin`

```html
<img
  src="https://assets.partner.example/images/guide.png"
  crossorigin="anonymous"
  alt="Image loaded via CORS">
```

When a request uses `cors`, the image server must return a valid CORS response:

```http
Access-Control-Allow-Origin: https://learn.example.com
```

When **CORS succeeds**, the request can be used under CORS rules; **it is not strictly required to also send `CORP: cross-origin`** solely to satisfy `COEP: require-corp` for that request.

Conversely, if the image remains in `no-cors`, adding `Access-Control-Allow-Origin` on the server **does not switch the request's mode** from `no-cors` to `cors`.

### 4.3. `fetch` Does Not Gain Read Permission Through CORP Alone

```javascript
// Cross-origin request using default CORS mode.
fetch("https://api.partner.example/data")
  .then(response => response.json())
  .then(data => console.log(data))
  .catch(error => console.error("Request failed:", error));
```

If the API does not return valid CORS headers, JavaScript cannot read the response merely because the API emits:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Trying:

```javascript
fetch("https://api.partner.example/data", { mode: "no-cors" })
  .then(response => console.log(response.type));
```

is not a way to bypass CORS. A cross-origin `no-cors` response is normally **opaque**: JavaScript cannot read its body or headers like a CORS response. CORP can further restrict `no-cors` requests; never use `mode: "no-cors"` as a "CORS fix".

### Comparison Table

| Mechanism | Emitted where | Core question |
| --- | --- | --- |
| `Cross-Origin-Resource-Policy` | **Resource response** | Can the browser use the resource for `no-cors` requests from cross-origin/cross-site contexts? |
| `Access-Control-Allow-Origin` | Resource/API response | Is a **CORS** request from that origin permitted to receive/read the response? |
| CSP `img-src`/`script-src` | Response of the **document requesting the resource** | Which sources may the document request images/scripts from? |
| `Cross-Origin-Embedder-Policy` | Response of the **document embedding/requesting the resource** | Which cross-origin opt-in or special loading rules does the document enforce on resources? |
| CSP `frame-ancestors` / XFO | Response of the **embedded document** | Who is allowed to display that document inside an iframe? |
| `Permissions-Policy` | Document and inherited policies | Which browser APIs may the document/frame use? |

These controls **stack**, rather than canceling each other out. An image with `CORP: cross-origin` is still blocked if the parent page sends `Content-Security-Policy: img-src 'self'`.

## 5. CORP Operating Independently vs. Combined with COEP

Do not assume CORP only takes effect when the application enables `Cross-Origin-Embedder-Policy`. CORP can prevent resource usage on `no-cors` requests **even when the requesting page sends no COEP**.

### 5.1. When the Requesting Page Does Not Enable Strict COEP

Page at `https://portal.other.example`:

```html
<img src="https://learn.example.com/account/avatar.png" alt="Avatar">
```

Avatar response:

```http
Cross-Origin-Resource-Policy: same-origin
```

If the image request is cross-origin `no-cors`, a CORP-enforcing browser can refuse to use the response. This does not depend on whether the portal sets `COEP: require-corp`.

### 5.2. When the Requesting Page Has `COEP: require-corp`

A document needing **cross-origin isolation** might emit:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Inside that document, certain cross-origin resources loaded via `no-cors` need **the resource server to opt in via appropriate CORP**. For example:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Without suitable CORP, the browser may block the resource. Alternatively, for resource types supporting `cors`, the request can be switched to CORS mode with valid CORS configured on the resource server.

**Remember:** COEP sits on the **page doing the embedding**, while CORP sits on the **embedded resource**. Putting COEP on the image does not substitute for putting CORP on the image; putting CORP on the parent HTML does not make a cross-origin CDN image shared.

### 5.3. When the Requesting Page Has `COEP: credentialless`

```http
Cross-Origin-Embedder-Policy: credentialless
```

In supporting browsers, certain cross-origin `no-cors` requests are fetched **without credentials** and may not require resource CORP opt-in like under `require-corp` if the response has no other restrictions.

However, **`credentialless` does not erase an explicit CORP restriction emitted on a resource response**. If a resource emits `CORP: same-origin`, do not assume `credentialless` will allow a cross-origin page to embed it.

Note: `credentialless` can cause cookie-personalized images, media, or assets to fail or return altered content. Never use `credentialless` to "circumvent" a private resource's policy.

### 5.4. Why Consider COOP and Isolation Conditions?

Features such as `SharedArrayBuffer` may require **cross-origin isolation** in modern browsers. To reach that state, a common configuration is:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In addition, a secure context, browser support, and related conditions are required. CORP on subresources is only **one piece** of the picture: it does not replace COOP or make `window.crossOriginIsolated` become `true` on its own.

```javascript
console.table({
  secureContext: window.isSecureContext,
  isolated: window.crossOriginIsolated
});
```

If `isolated` is `false`, you cannot conclude from that alone that CORP is wrong. Inspect the document's response, COOP/COEP, iframes/ancestors, secure context, and loaded resources.

## 6. Decision Diagram for Cross-Origin Image Resources

```mermaid
flowchart TD
    A["Page requests cross-origin<br/>image"] --> B{"Request mode?"}
    B -- "cors" --> C{"Valid CORS?"}
    C -- "No" --> X["Browser does not use response"]
    C -- "Yes" --> D["Continue checking CSP,<br/>MIME, and other conditions"]
    B -- "no-cors" --> E{"Response has CORP?"}
    E -- "Yes" --> F{"Is origin/site within<br/>CORP scope?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Does page enable<br/>COEP require-corp?"}
    E -- "No" --> G
    G -- "Yes, missing CORP opt-in" --> X
    G -- "No or satisfied" --> D
    D --> Y["Image usable if not<br/>blocked by another layer"]
```

The diagram intentionally simplifies **image** cases under `COEP: require-corp` or without strict COEP. `COEP: credentialless` adds credential-omitted handling for `no-cors` requests and must be analyzed separately. Resource types such as **module scripts, fonts, workers, and iframes** have distinct loading rules; do not apply this diagram as a universal algorithm for every request.

### Why Can an HTTP 200 Still Fail to Display?

The server may complete the response:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

yet the browser **refuses to use that response** inside a cross-origin document loading via `no-cors`. DevTools may show the request sent and response received while reporting it was blocked by policy. **HTTP status is not proof that CORP allowed the resource to be used.**

## 7. Choosing CORP by Resource Type and Sensitivity Level

A sound policy must flow from **data classification**, not "give every URL the same value for convenience".

| Resource group | Example URL | Initial recommended level | Explanation |
| --- | --- | --- | --- |
| Account-scoped images | `/account/avatar.png` | `same-origin` | Restricts external-origin embedding under `no-cors`; **authorization checks remain mandatory**. |
| Tenant-specific reports or files | `/reports/tenant-42/chart.png` | `same-origin` | Prevents cross-origin embedding under applicable mechanisms; never treat resource URLs as credentials. |
| Public logos / product branding | `/assets/public/logo.png` | `cross-origin` if external sites truly must embed it | Permits public asset usage from multiple origins. |
| Shared assets across audited same-site subdomains | `/assets/team/chart.png` | `same-site` once conditions are proven | Broader than same-origin; requires inventorying trusted subdomains. |
| Public CDN JavaScript files | `/assets/public/widget.js` | `cross-origin` if designed for embedding | Verify source integrity, CSP/SRI as appropriate; CORP does not guarantee script safety. |
| JSON APIs containing user data | `/api/me` | `same-origin` can serve as defense in depth; authorization/CORS matter most | CORP does not stop direct HTTP calls or permitted `cors` requests. |
| Static HTML login pages | `/login` | Do not use CORP instead of CSP `frame-ancestors`/XFO | Clickjacking defense is an independent decision. |

### Do Not Treat `same-site` as an Absolute Trust List

Suppose the following origins are same-site:

```text
https://learn.example.com
https://wiki.example.com
https://uploads.example.com
```

If `uploads.example.com` can serve arbitrary user-uploaded HTML, sending `CORP: same-site` on a sensitive resource could let an untrusted page on that subdomain load the resource via `no-cors` in applicable CORP contexts. From a browser perspective, **same-site does not mean documents share the same trust level**.

For sensitive resources, prefer **same-origin** paired with strict authentication/authorization; isolate untrusted content away from sensitive origins/sites whenever possible.

### Do Not Treat `cross-origin` as Declaring All Data Public

`CORP: cross-origin` is merely an **opt-in for browser usage of a response in applicable contexts**, not an authorization system. If the server still enforces authentication, unauthorized users do not gain access merely because of CORP.

Nevertheless, **never emit `cross-origin` carelessly on personalized responses**. A response combined with cookies, caching, or flawed access controls can create additional data-inference surfaces. Combine authorization checks, `Cache-Control`, CSP/CORS, and resource audits.

## 8. Separating Embedding Direction from Sharing Direction with Examples

### 8.1. Parent Page Allows Loading Images from One CDN

On the lesson page:

```http
Content-Security-Policy: img-src 'self' https://assets.partner.example
```

On the CDN image:

```http
Cross-Origin-Resource-Policy: cross-origin
```

CSP `img-src` and CORP jointly govern whether the image can be used. **CSP on the parent page** dictates which image sources the page may request; **CORP on the image** dictates whether the image permits use in CORP-governed requests.

### 8.2. Cross-Origin Script for an Isolated Document

```html
<script
  src="https://cdn.partner.example/widget.js"
  crossorigin="anonymous"></script>
```

If the document uses `COEP: require-corp`, switching a classic script to `cors` with `crossorigin` can be an appropriate approach. However, the CDN server must return valid CORS headers, and the document's CSP `script-src` must permit that script source. **CORP does not guarantee JavaScript code is trustworthy or untampered.**

For critical scripts, consider dependency management, CSP restrictions, and Subresource Integrity (SRI) where appropriate.

### 8.3. An Iframe Is Not Like an Image

```html
<iframe
  src="https://partner.example.net/meeting"
  title="Meeting room"></iframe>
```

If the iframe fails to display, do not jump to blaming CORP. Possible causes include:

- The parent's **CSP `frame-src`** disallows the iframe source.
- The iframe document's **CSP `frame-ancestors` or XFO** disallows being embedded.
- **COEP** on the parent or child document imposes additional embedding requirements.
- Login redirects, `SameSite` cookies, third-party cookies, sandboxing, or authorization.

**Setting `CORP: cross-origin` on an image inside an iframe does not authorize the entire iframe to be embedded.** A document/frame has its own policies and must be evaluated as a document, not as a `no-cors` image.

## 9. Spring Security Servlet: Emitting CORP for the Right URL Groups

In Spring Security Servlet, `HttpSecurity` and `SecurityFilterChain` configure HTTP response headers. In standard setups, do not assume Spring Security will automatically pick the right CORP for your application's data. **Actively classify resources and emit the header explicitly.**

Consider a service providing:

1. `/assets/public/**`: public files also used by external websites — `cross-origin`.
2. `/assets/team/**`: non-sensitive resources designed only for same-site applications — `same-site`.
3. Remaining URLs: default to `same-origin` as an added defense layer; **authorization is still checked**.

### 9.1. Three Ordered SecurityFilterChains

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class ResourcePolicySecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain publicAssets(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/assets/public/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/assets/public/**")
                    .permitAll()
                .anyRequest().denyAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain teamAssets(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/assets/team/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/assets/team/**")
                    .permitAll()
                .anyRequest().denyAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-site")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain remainingRoutes(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-origin")))
            .build();
    }
}
```

Headers produced by the security chains:

| Response | Expected CORP | Illustrated HTTP access |
| --- | --- | --- |
| `GET /assets/public/logo.png` | `cross-origin` | Public asset permitting GET |
| `GET /assets/team/chart.png` | `same-site` | Public asset permitting GET, but restricted for `no-cors` contexts |
| `GET /account/avatar.png` | `same-origin` | Requires authentication; controller must also check viewing rights |
| `GET /admin/users` | `same-origin` | Requires authentication and role-based authorization in real apps |

**Especially important:** `permitAll()` in the two asset chains is only appropriate because the example assumes they are **public resources**. `CORP: same-site` **creates no server-side access protection**: off-site callers can still invoke the URL directly using an HTTP client. Never use `permitAll()` for account-, tenant-, or closed-group-scoped resources just because CORP limits embedding.

### 9.2. Why Must `securityMatcher` Be Used?

`securityMatcher(...)` determines **which chain handles the request**, and thus which headers are written. A `requestMatchers("/assets/public/**").permitAll()` **inside `authorizeHttpRequests`** only affects authorization; it does not switch CORP from `same-origin` to `cross-origin`.

When multiple security chains exist, `@Order` ensures specific chains are evaluated before the default chain. If the default chain runs first, exceptions may never take effect.

### 9.3. Avoiding Overlapping Configurations

Do not use:

```java
// Do not disable all security headers just to fix one CDN image.
http.headers(headers -> headers.disable());
```

That statement can disable `X-Content-Type-Options`, `X-Frame-Options`, HSTS, and other security headers managed by Spring Security. If CORP needs changing, **change only CORP on the relevant response group**.

If the application already uses a dedicated CORP writer, or a proxy/CDN adds `Cross-Origin-Resource-Policy`, **choose one authoritative source**. Never intentionally emit both `same-origin` and `cross-origin` on the same response and rely on how browsers resolve duplicate headers.

## 10. Spring Security Reactive / WebFlux: Same Policy, Different API

Reactive applications use `ServerHttpSecurity` and `SecurityWebFilterChain`. HTTP header semantics do not change between Servlet and WebFlux, though the chain-building API differs.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ReactiveResourcePolicyConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain publicAssets(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/assets/public/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/assets/public/**")
                    .permitAll()
                .anyExchange().denyAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Resource-Policy", "cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain teamAssets(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/assets/team/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/assets/team/**")
                    .permitAll()
                .anyExchange().denyAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-site")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain remainingRoutes(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-origin")))
            .build();
    }
}
```

These examples use static header writers to clearly express **the HTTP values to emit**. When your pinned Spring Security version has a dedicated DSL/header writer, you can use that API; always inspect **live responses** to avoid duplicate headers or unsupported configurations.

### Notes on Static Resources and Reverse Proxies

If `/assets/public/**` is actually served **directly by a CDN/Nginx** without requests reaching the Spring application, neither `SecurityFilterChain` nor `SecurityWebFilterChain` above **has any chance to write headers**. In that case, CORP must be configured at the **layer actually serving the image/script response**.

On the other hand, if files are served by Spring but routes are forwarded or rewritten at a gateway, matchers must match the paths Spring actually sees. Do not rely solely on external browser URLs if the gateway rewrites paths.

### Do Not Bypass Authorization on Private Resources

Suppose `/account/avatar.png` returns an image for the logged-in user. The `remainingRoutes` chain requires authentication, yet the controller must still check permissions so user A cannot read user B's avatar simply by changing an ID in the URL. If the image is sensitive data, also add cache policies like `Cache-Control: private, no-store` as appropriate.

CORP helps reduce off-origin `no-cors` embedding risks; **it does not replace authorization, CSRF, session protection, or private caching**.

## 11. Browser Practice: Same-Origin, Same-Site, and Cross-Origin

To illustrate clearly, use three document/resource sources under your control:

| Role | Test URL | Characteristics |
| --- | --- | --- |
| Parent page A | `http://localhost:8080/lab/corp-parent` | Origin A |
| Resource server B | `http://localhost:9090/assets/demo.png` | Different origin from A due to port |
| Parent page C | `http://127.0.0.1:8080/lab/corp-parent` | Different hostname from B; usable to illustrate cross-site in supporting browsers |

**Important:** `localhost:8080` and `localhost:9090` are **cross-origin yet may be same-site**. Thus, testing `same-site` with only two `localhost` ports does not prove the resource is blocked for a **genuinely cross-site website**. Pages opened from `127.0.0.1` and resources on `localhost` are often treated as different sites, though exact behavior should be confirmed in your target browser; in staging, use clear HTTPS hostnames on two distinct registrable domains.

### 11.1. Create the HTML Test Page at A

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Testing Cross-Origin-Resource-Policy</title>
</head>
<body>
  <h1>Checking CORP for Cross-Origin Images</h1>

  <p>Ordinary no-cors image:</p>
  <img
    id="plainImage"
    src="http://localhost:9090/assets/demo.png"
    alt="no-cors test image"
    width="240">

  <p>Image using CORS:</p>
  <img
    id="corsImage"
    crossorigin="anonymous"
    src="http://localhost:9090/assets/demo.png"
    alt="CORS test image"
    width="240">

  <pre id="result"></pre>

  <script>
    for (const id of ["plainImage", "corsImage"]) {
      const img = document.getElementById(id);
      const result = document.getElementById("result");
      img.addEventListener("load", () => {
        result.textContent += id + ": loaded\n";
      });
      img.addEventListener("error", () => {
        result.textContent += id + ": failed\n";
      });
    }
  </script>
</body>
</html>
```

Server B must serve **a real, valid PNG image**. If the URL returns `404`, an error HTML page, or the wrong MIME type, tests may mistake a resource error for CORP blocking. You can disable cache in DevTools while changing headers to observe fresh requests.

### 11.2. Testing `CORP: same-origin` on Image B

Response B:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

Even though A and B share hostname `localhost`, they are **cross-origin due to port**. For `plainImage` loaded via `no-cors`, `CORP: same-origin` should cause a supporting browser to **refuse using the image response**.

`corsImage` requires successful CORS from B. If B omits CORS headers, that image also fails to display, **but the cause is a CORS failure**, which cannot be used to prove CORP is active.

### 11.3. Testing `CORP: same-site` on Image B

Response B:

```http
Cross-Origin-Resource-Policy: same-site
```

In browsers treating two HTTP `localhost` pages on different ports as **same-site**, `plainImage` can render when loaded from A. This is a key distinction from `same-origin`.

Next, open the parent page at `http://127.0.0.1:8080/lab/corp-parent` while keeping `img.src` at `http://localhost:9090`. If the two URLs are treated as **cross-site**, the `no-cors` image will be blocked by `same-site`. When results independent of local hostname handling are needed, run on two HTTPS sites with distinct registrable domains.

### 11.4. Testing `CORP: cross-origin` on Image B

Response B:

```http
Cross-Origin-Resource-Policy: cross-origin
```

`plainImage` can render from both same-site cross-origin pages and cross-site pages, provided other policies permit it.

**That does not automatically permit `corsImage`.** `corsImage` still requires B to return valid CORS such as:

```http
Access-Control-Allow-Origin: http://localhost:8080
```

If parent page C at `http://127.0.0.1:8080` also needs `corsImage`, server B must evaluate **that origin** separately under CORS; an ACAO value for `localhost:8080` does not automatically authorize `127.0.0.1:8080`.

### 11.5. Prediction Matrix for `no-cors` Images

| Image CORP on B | Parent same-origin with B | Parent A cross-origin yet same-site | Parent C cross-site |
| --- | --- | --- | --- |
| `same-origin` | Allowed by CORP | Blocked | Blocked |
| `same-site` | Allowed by CORP | Allowed by CORP | Blocked |
| `cross-origin` | Allowed by CORP | Allowed by CORP | Allowed by CORP |

In the table, "Allowed by CORP" only means **CORP does not forbid it**; the resource can still be blocked by CSP, COEP, MIME checks, mixed content, or network errors. "Blocked" is the expected behavior in CORP-enforcing browsers for applicable cross-origin `no-cors` requests.

## 12. Adding COEP `require-corp` to the Lab

On **page A**'s response, add:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

On image B's response, test:

| Header on image B | `plainImage` (no-cors) | `corsImage` (cors) |
| --- | --- | --- |
| No CORP, no CORS | COEP may block | CORS fails |
| `CORP: cross-origin` | May display | Still needs valid CORS |
| ACAO for A, no CORP | May still be blocked by `require-corp` | May display if CORS is valid |
| `CORP: same-origin` | Blocked when A is cross-origin | May display if CORS is valid |

Thus, there are **two common valid ways** to satisfy a `COEP: require-corp` document:

1. Public `no-cors` resources emit **suitable CORP**, such as `cross-origin`.
2. Resources are loaded using `cors` and the resource server **validly permits CORS**.

Never put `CORP: cross-origin` across all sensitive APIs just because one CDN image lacked opt-in. Fix the resource side properly or adjust request mode by design.

### Case of `COEP: credentialless`

Change the document's COEP to `credentialless` in supporting browsers; a cross-origin `no-cors` resource **without CORP** can load without sending credentials. However, if image B emits **CORP `same-origin`**, do not assume `credentialless` overrides that restriction.

When comparing, separate scenarios clearly:

- **No CORP on B, public resource:** observe credentialless loading behavior.
- **Restrictive CORP on B:** verify CORP is still respected.
- **Cookie-dependent resource:** verify behavior when credentials are omitted; never use real user data.

## 13. Testing HTTP Headers with MockMvc

MockMvc verifies **the headers Spring Security Servlet writes on endpoint responses**. It **does not simulate browser enforcement of CORP** from a cross-origin parent page.

Assume the test routes have handlers or static resources returning `200 OK`, and `/account/avatar.png` belongs to user `learner` in the test fixture:

```java
mockMvc.perform(get("/assets/public/logo.png"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "cross-origin"));

mockMvc.perform(get("/assets/team/chart.png"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "same-site"));

mockMvc.perform(get("/account/avatar.png").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "same-origin"));
```

These are **illustrative test bodies**, requiring a `MockMvc` fixture, `spring-security-test`, corresponding controllers/resources, and static imports `get`, `user`, `status`, and `header`.

Add negative tests for matcher boundaries. For instance, `/assets/publicity/report.png` does **not** fall under `/assets/public/**`:

```java
mockMvc.perform(
        get("/assets/publicity/report.png").with(user("learner")))
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "same-origin"));
```

The boundary test above assumes the request is handled and the default security chain adds the header, **without** requiring that URL to exist or return `200`. Depending on the app's 404/error handler, verify the final response actually passes through the intended security chain.

### Testing Authorization Separately

Do not assert only CORP while neglecting authorization:

```java
mockMvc.perform(get("/account/avatar.png"))
    .andExpect(status().is3xxRedirection());
```

This assertion only applies if the fixture's authentication config **genuinely redirects unauthenticated users** (e.g., form login). For APIs returning `401`, assert `401`. The goal is proving **unauthorized access remains blocked**, independently of `CORP: same-origin`.

## 14. Testing HTTP Headers with WebTestClient

With WebFlux and `spring-security-test`:

```java
webTestClient.get().uri("/assets/public/logo.png")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Resource-Policy", "cross-origin");

webTestClient.get().uri("/assets/team/chart.png")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Resource-Policy", "same-site");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/account/avatar.png")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Resource-Policy", "same-origin");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. Like MockMvc, `WebTestClient` does not spin up a browser document at origin A to fetch an image from B. After header tests pass, **browser tests are still required** to prove CORP is enforced in the expected contexts.

### Headers May Reside on a Different Resource Server

If the document lives on Spring Boot 8080 while images live on CDN 9090, `MockMvc`/`WebTestClient` tests on **service 8080** do not prove the CDN emits CORP. Inspect the **image response itself** from the CDN:

```bash
curl -i http://localhost:9090/assets/demo.png
curl -i http://localhost:8080/assets/public/logo.png
```

`curl` only observes HTTP; it creates no `Request.mode` and does not enforce CORP like a browser.

## 15. End-to-End Testing with Playwright

With the lab page running on 8080 and the image server on 9090, E2E tests confirm resources are genuinely usable by browsers. The TypeScript sample below assumes `#plainImage` has a valid source and server 9090 emits `CORP: cross-origin`:

```typescript
import { test, expect } from "@playwright/test";

test("cross-origin image renders when CORP allows", async ({ page }) => {
  await page.goto("http://localhost:8080/lab/corp-parent");

  const image = page.locator("#plainImage");
  await expect(image).toBeVisible();
  await expect.poll(async () => image.evaluate(
    element => element instanceof HTMLImageElement &&
               element.complete && element.naturalWidth > 0
  )).toBe(true);
});
```

In a separate run, configure **resource server 9090** to return `CORP: same-origin`, then assert `naturalWidth === 0` when A is cross-origin. Verify that result alongside:

1. The image URL is real and directly loadable.
2. The resource response returns `200` with `Content-Type: image/png`.
3. The `Cross-Origin-Resource-Policy` header is right on the image response.
4. Console/Network show the corresponding block reason, not a `404` or CSP `img-src`.
5. At least one **allowed** case exists using the same image to avoid false negatives.

Never assert solely "the image is not visible" and conclude CORP works: a wrong URL or stopped 9090 server produces the same symptom.

### Real Cross-Site Testing

To prove `same-site` differs from `cross-origin`, test with a **cross-site** parent page, not merely a different port. Use HTTPS staging with two distinct registrable domains or controlled dev domain names matching target browser rules. How a given browser classifies `localhost` vs. `127.0.0.1` as same-site must be verified rather than assumed absolutely.

## 16. Diagnosing Common Errors

### "Same-company image is still blocked"

Check whether the image emits `CORP: same-origin`. Two subdomains `learn.example.com` and `static.example.com` are **cross-origin** even though they are usually same-site. If the image truly must be shared across same-site applications, consider `same-site` after auditing subdomains; if the image holds private data, do not broaden it merely to patch a UI error.

### "Enabled CORS, yet no-cors images remain blocked"

An `<img>` without `crossorigin` typically uses `no-cors`. `Access-Control-Allow-Origin` on the response does not change request mode automatically. Use `crossorigin="anonymous"` with valid CORS, or permit via CORP **if the resource is designed to be shared**.

### "Set `CORP: cross-origin`, yet fetch still fails CORS"

CORP does not grant JavaScript cross-origin response readability. A CORS-mode `fetch` still requires ACAO and other CORS conditions. If the API carries sensitive data, verify credentials, origin allowlists, and server-side authorization.

### "HTML was embedded in an iframe despite using CORP"

Do not use CORP in place of **CSP `frame-ancestors` or `X-Frame-Options`**. Clickjacking protection for HTML documents must be handled by framing policies. COEP and CORP can add resource-loading requirements, but they are not the same decision.

### "Isolated page still cannot load a library from CDN"

Check `COEP: require-corp` on the page, script request mode, CSP `script-src`, CORP or CORS from the CDN, and transitive imports. If the CDN serves public scripts without CORP, request proper CORP or switch to CORS mode if both script and server support it. Never add `CORP: cross-origin` to all private resources just to make one script work.

### "Some avatars do not show even though they look same-origin"

Check for image redirects to a cross-origin CDN, cookies, authorization, caching, or CSP. The initial URL may look same-origin, yet **the final post-redirect response may come from another origin**. The CORP header on the response actually serving the image must be inspected.

### "Fails only in staging, works locally"

Locally, different `localhost` ports may be **same-site**; in staging, the asset host may live on a cross-site domain or different HTTPS scheme. Switch from `same-site` to `cross-origin` only when a public asset genuinely requires broad embedding, and review CSP/CORS/cookies.

### "CDN added CORP, yet the app doesn't see it"

Check final responses through the CDN, cache keys, `304` responses, redirects, error payloads, and per-location header rules. Static files can bypass Spring Security. Never infer final values from Java or Nginx config in isolation.

### "Does enabling `cross-origin` leak personal data?"

`cross-origin` **does not grant backend access on its own**, though it can allow external origins to consume the resource in `no-cors` requests. If data should be private, the fix is **not emitting `cross-origin` indiscriminately**, keeping authentication/authorization, controlling caches and cookies, and assessing embedding-based inference channels.

## 17. Rollout Workflow in Multi-Service Systems

When an application spans Spring Boot + gateway + CDN, a CORP change should follow these steps:

1. **Inventory resources:** images, JS, CSS, fonts, media, APIs, widgets, workers; identify which load via `no-cors` and which use `cors`.
2. **Classify data:** public, same-site shared, private per user/tenant; assign an owner per prefix.
3. **Choose the narrowest policy:** `same-origin` for assets not needed externally; `same-site` only when all expected same-site origins are trusted; `cross-origin` for public assets needing multi-site embedding.
4. **Pick the header emission layer:** Spring Security, resource service, or CDN. Wherever a resource is served, the header must appear **on that resource's final response**.
5. **Keep other layers intact:** authorization, CSRF, CORS, CSP, XFO, COOP/COEP, HSTS, and session management operate independently of CORP.
6. **Test HTTP:** MockMvc/WebTestClient for Spring-routed paths; direct HTTP through gateway/CDN to verify final values.
7. **Test browsers:** same-origin, cross-origin same-site, and cross-site; check both `no-cors` and `cors` with valid resources.
8. **Roll out by scope:** release first for asset groups with clear owners, monitor Console/Network errors, then expand.
9. **Monitor caching and regressions:** ensure private assets are not placed in shared caches; re-run when changing CDNs, paths, proxies, or browser versions.

### Pre-Acceptance Checklist

| Question | Passing criteria |
| --- | --- |
| Which resources truly need cross-origin? | List of URLs/prefixes and owners documented. |
| Is `cross-origin` limited to public assets? | Not applied broadly to user/tenant data endpoints. |
| Could `same-site` expose assets to untrusted subdomains? | Subdomains and user-content hosting inventoried. |
| Is CORP on the resource response? | Verified via DevTools or direct HTTP. |
| Which mode do requests use? | Distinguished `cors` vs. `no-cors` per resource type. |
| Is parent COEP compatible? | Tested `require-corp`/`credentialless` if used, inspecting the resource graph. |
| Are any resources fetched after redirects? | Final URL, headers, and origin verified. |
| Are other access layers intact? | Authorization, CORS, CSP, CSRF, cookies, and caching verified separately. |
| Do browser tests include positive and negative cases? | 404s or network failures are never treated as proof of CORP blocking. |

## 18. Applied Exercises

**Exercise A — Choosing a policy.** A system has `/assets/public/logo.png`, `/account/avatar.png`, and `/assets/team/dashboard.png`. The logo is embedded on external websites, the avatar is account-only, and the dashboard is used across internal subdomains. Propose initial CORP values for each resource, stating assumptions about access control and subdomain trust.

**Exercise B — Same-origin vs. same-site.** An image at `https://static.example.com/chart.png` emits `CORP: same-site`. Parent pages `https://learn.example.com`, `https://other.example.net`, and `http://learn.example.com` attempt to load the image in `no-cors` mode. Predict the CORP outcome under schemeful site rules, noting what must be verified in a real browser.

**Exercise C — CORP does not fix fetch.** An API emits `Cross-Origin-Resource-Policy: cross-origin`, yet a cross-origin SPA still hits a CORS error. Explain why and propose a fix **without losing authorization**.

**Exercise D — COEP require-corp.** A document with `COEP: require-corp` loads a CDN image via `<img src="...">`. The CDN returns `Access-Control-Allow-Origin` without CORP. Analyze why the image can be blocked, and provide two controlled fixes.

**Exercise E — Limits of same-site.** An organization uses `CORP: same-site` for images holding internal data, while subdomain `uploads.example.com` lets users post arbitrary HTML. Identify the risk, why same-site does not equal trusted, and a way to narrow the scope.

**Exercise F — Regression testing.** MockMvc passes with `CORP: cross-origin` on `/assets/public/logo.png`, yet browsers still block loading the image. Outline a diagnostic sequence covering the live image response, request mode, CSP/COEP, CORS, and CDN/redirects, and explain how to avoid false positives when a server returns 404.

**Answer hints:** A — public logo `cross-origin`; avatar `same-origin` + user permissions; team dashboard `same-site` only after approving subdomains, preferring `same-origin` if sensitive. B — `https://learn.example.com` is typically same-site; `other.example.net` is cross-site; `http://learn.example.com` may be cross-site under schemeful site. C — CORP does not replace ACAO for CORS requests; configure a valid allowlist and server authorization. D — emit suitable CORP on public images or load via `cors` with `crossorigin` + CORS. E — isolate untrusted origins and narrow sensitive resources to `same-origin`. F — HTTP header must be on the final resource; verify valid URL and image, request mode, CSP/COEP/CORS, caching, and browser Console.

## 19. Conclusion and Reference Materials

**`Cross-Origin-Resource-Policy` is a resource-server policy restricting how browsers use resources, especially for cross-origin `no-cors` requests.** `same-origin` restricts most tightly by origin; `same-site` allows sharing within the browser-defined site; `cross-origin` explicitly permits use from other origins in applicable CORP contexts.

When a document enables **`Cross-Origin-Embedder-Policy: require-corp`**, cross-origin `no-cors` resources generally need suitable CORP opt-in, whereas `cors` requests need valid CORS. **CORP does not replace CORS, CSP, COEP, XFO, authentication, authorization, or CSRF.** In both **Spring Security Servlet** and **Reactive/WebFlux**, place CORP on the **right resource responses**, scope by sensitivity, verify behavior through gateways/CDNs, and pair HTTP tests with browser tests covering positive and negative cases.

References:

- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): the three CORP values and restrictions on resource responses.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): relationship between COEP, CORP, and CORS.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): requirements for `cors` requests and response readability.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): origin definition and cross-origin restrictions.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): request modes, CORP, and response checks.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring security headers in `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring security headers for `ServerHttpSecurity`.
