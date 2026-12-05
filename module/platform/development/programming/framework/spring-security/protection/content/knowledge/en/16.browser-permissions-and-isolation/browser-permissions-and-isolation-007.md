# Coordinating COOP, COEP, CORP, and CORS

## 1. Why Coordinate Four Mechanisms Instead of Enabling Just One Header?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection in both **Servlet** and **Reactive/WebFlux**. The **Browser Permissions and Isolation** topic centers on one key question: *how can a web page be isolated from external environments while still loading legitimate resources and calling valid APIs?*

Suppose `https://learn.example.com` has a graphics simulation page `/isolated/simulator`. This page needs to:

- Use high-performance APIs for which browsers may require **cross-origin isolation**, such as `SharedArrayBuffer`.
- Load public logos and libraries from `https://cdn.partner.example`.
- Call a JSON API at `https://api.partner.example` via `fetch`.
- Prevent cross-origin popups from retaining unintended window relationships.
- Still keep an OAuth popup login flow working **on a separate page** where needed.

The development team adds two headers:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Immediately, several CDN images/scripts stop appearing, the API still reports CORS errors, and the OAuth popup callback cannot reach the main tab. The browser is not "blocking by mistake": these defenses **address distinct questions**. We need to know which policy belongs on which response and which mode each request uses.

**Four core concepts** of this lesson:

1. **COOP (Cross-Origin-Opener-Policy):** relationships between top-level windows/tabs and *browsing context groups*.
2. **COEP (Cross-Origin-Embedder-Policy):** conditions a document places on resources/contexts embedded or loaded into it.
3. **CORP (Cross-Origin-Resource-Policy):** permission to consume a **resource response** on `no-cors` requests from other origins/sites.
4. **CORS (Cross-Origin Resource Sharing):** the mechanism for a destination server to allow browser CORS-mode requests, especially when JavaScript needs to read cross-origin responses.

### Objectives After This Lesson

You will be able to diagram resource loading flows and distinguish the page side from the resource side; predict which `no-cors`/`cors` cases succeed; configure Spring Security Servlet and WebFlux per route; test using MockMvc, WebTestClient, and browsers; and diagnose conflicts between OAuth popups, CDNs, cookies, proxies, and isolation policies.

## 2. Overview Map: Where Does Each Policy Reside?

```mermaid
flowchart LR
    subgraph APP["Main page: learn.example.com"]
      A["HTML /isolated/simulator<br/>COOP: same-origin<br/>COEP: require-corp<br/>CSP: script-src, img-src, connect-src"]
    end
    subgraph CDN["Resources: cdn.partner.example"]
      B["Public images/scripts<br/>CORP: cross-origin<br/>or CORS if using cors mode"]
    end
    subgraph API["Service: api.partner.example"]
      C["JSON API<br/>Access-Control-Allow-Origin<br/>and authorization"]
    end
    subgraph POPUP["Login page: idp.partner.example"]
      D["OAuth popup<br/>own COOP + callback flow"]
    end
    A -- "no-cors img/script: needs matching CORP" --> B
    A -- "cors fetch: needs valid CORS" --> C
    A -. "window.open: COOP governs opener" .-> D
```

| Mechanism | Typical header | Response containing header | Primary decision |
| --- | --- | --- | --- |
| **COOP** | `Cross-Origin-Opener-Policy: same-origin` | Top-level document | Isolate or retain window relationships with other top-level documents. |
| **COEP** | `Cross-Origin-Embedder-Policy: require-corp` | Document loading/embedding content | Under what conditions cross-origin resources may participate in the document. |
| **CORP** | `Cross-Origin-Resource-Policy: cross-origin` | **The resource response itself** (image, script, etc.) | Whether the resource permits cross-origin/same-site contexts to use it when CORP is checked. |
| **CORS** | `Access-Control-Allow-Origin: https://learn.example.com` | **Destination** API/resource response | Whether the `cors` request's origin is approved by the server. |

Do not treat the four headers as four ways to write a single "origin allowlist". **An image response with CORP does not give the main page COEP**, and **successful CORS does not create a `window.opener` relationship**. Each mechanism applies concurrently according to its own order and context.

## 3. Distinguishing Origin, Site, and Request Mode

### 3.1. Origin Is Scheme + Host + Port

Relative to `https://learn.example.com/course/42`:

| Compared URL | Same origin? | Explanation |
| --- | --- | --- |
| `https://learn.example.com/assets/a.png` | Yes | Same scheme, host, and default HTTPS port. |
| `https://learn.example.com:8443/a.png` | No | Different port. |
| `http://learn.example.com/a.png` | No | Different scheme. |
| `https://static.example.com/a.png` | No | Different hostname. |
| `https://cdn.partner.example/a.png` | No | Different host. |

**Site** is a broader concept evaluated by browsers under the *schemeful site* model using registrable domains or special-host rules. Two subdomains such as `https://learn.example.com` and `https://static.example.com` are usually **cross-origin yet same-site**. However, a same-site subdomain can still serve untrusted content; `same-site` is not a "safe" badge.

In a lab, `http://localhost:8080` and `http://localhost:9090` are **cross-origin** due to port, yet may be **same-site**. Therefore, different-port tests suit proving `same-origin`, but cannot substitute for a **truly cross-site** test for `CORP: same-site`.

### 3.2. `no-cors` Is Not Like `cors`

Certain HTML elements fetch cross-origin resources in `no-cors` mode, such as images or classic scripts lacking `crossorigin`. The response may render/execute under specific rules, yet JavaScript cannot automatically read cross-origin response contents.

```html
<!-- Cross-origin image typically loads via no-cors. -->
<img src="https://cdn.partner.example/logo.png" alt="Logo">

<!-- crossorigin attribute switches image request to CORS mode. -->
<img
  src="https://cdn.partner.example/logo.png"
  crossorigin="anonymous"
  alt="Logo via CORS">

<!-- Classic script: typically no-cors if crossorigin is omitted. -->
<script src="https://cdn.partner.example/widget.js"></script>

<!-- Classic script with crossorigin: requires valid CORS. -->
<script
  src="https://cdn.partner.example/widget.js"
  crossorigin="anonymous"></script>
```

Each resource type has its own rules: **module scripts, fonts, `fetch`, stylesheets, workers, and iframes** must not be guessed from `<img>` defaults. Observe actual requests in DevTools and consult the target specification/browser.

A cross-origin `fetch` defaults to `cors`:

```javascript
fetch("https://api.partner.example/catalog")
  .then(response => response.json())
  .then(data => console.log(data))
  .catch(error => console.error(error));
```

**Switching `fetch` to `mode: "no-cors"` does not fix CORS errors.** A cross-origin `no-cors` response typically becomes **opaque** to JavaScript: JSON/body/headers cannot be read as desired.

## 4. COOP: Isolates Window Relationships, Does Not Control Images or `fetch`

**`Cross-Origin-Opener-Policy`** is evaluated by browsers in relationships between **top-level browsing contexts**. Common values:

| COOP value | Usage meaning |
| --- | --- |
| `unsafe-none` | Requests no additional COOP separation like `same-origin`. |
| `same-origin` | Isolates top-level documents from incompatible origins/COOP; typically severs cross-origin popup openers. |
| `same-origin-allow-popups` | Exception that may maintain relationships with certain popups carrying COOP `unsafe-none`; verify real flows. |

A response for a simulation page not needing external popups can send:

```http
Cross-Origin-Opener-Policy: same-origin
```

When this page opens a cross-origin window, a COOP-supporting browser can place them into separate **browsing context groups**. `window.opener` inside the popup may be `null`; a `WindowProxy` on the opener side may reflect separation (for example via its `closed` property) even while the popup remains open.

**Do not confuse with SOP:** Same-Origin Policy already restricts cross-origin DOM reading. COOP adds a window-relationship boundary; it neither grants nor revokes `fetch` JSON reading rights.

### OAuth Popups Are an Exception Requiring Dedicated Design

If `/auth/popup-launcher` truly relies on the callback calling `window.opener.postMessage(...)`, `COOP: same-origin` on **the page opening the popup** can sever that communication channel. When needed, evaluate `same-origin-allow-popups` on the exact opener page, and check the IdP's COOP and post-redirect responses.

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

This exception does **not** mean every popup keeps an opener or shares an origin. A popup that emits `COOP: same-origin` itself can still split. If the simulation page needs cross-origin isolation, **separate the simulation route from the OAuth launcher page** rather than loosening COOP site-wide.

When opening an external link purely for viewing, use:

```html
<a href="https://docs.partner.example"
   target="_blank"
   rel="noopener noreferrer">
  Partner documentation
</a>
```

`noopener` avoids passing an unnecessary opener relationship; `noreferrer` also reduces referrer information. This is a complementary measure, not a replacement for COOP on sensitive documents.

## 5. COEP: Policy of the Document Loading/Embedding Content

**`Cross-Origin-Embedder-Policy`** applies to the document requesting resources to dictate conditions for using cross-origin resources.

| COEP value | Primary impact |
| --- | --- |
| `unsafe-none` | Adds no enforced `require-corp`-style COEP restrictions. |
| `require-corp` | Cross-origin `no-cors` resources generally must opt in via suitable **CORP**; `cors` requests must have **valid CORS**. |
| `credentialless` | In supporting browsers, certain cross-origin `no-cors` resources load **without credentials**, potentially avoiding `require-corp`-style CORP opt-in; does not replace CORS for `cors` requests. |

Simulation page example:

```http
Cross-Origin-Embedder-Policy: require-corp
```

If the page loads an image from a cross-origin CDN lacking CORP, the browser may refuse to use the `no-cors` image even if the server returned `200`.

### COEP and `credentialless` Are Not Authorization Bypasses

`COEP: credentialless` can allow loading certain public `no-cors` resources without sending cookies/credentials. **It does not allow JavaScript to read rejected CORS responses**, does not make session-gated resources public, and must not be treated as a mechanism to ignore explicit restrictive CORP headers on resources.

Cookie-personalized images may fail or return different content when credentials are omitted. Evaluate browser compatibility and business impact before choosing `credentialless`.

### Iframe Documents Are Not Simply Images

For cross-origin iframes, beyond embedder policy requirements and browser conditions, check:

- **CSP `frame-src`** on the parent page: is the iframe source permitted?
- **CSP `frame-ancestors` / X-Frame-Options** on the child page: does the child allow being embedded?
- **COEP** on the documents/frames: is it compatible with the embedder's requirements?
- `SameSite` cookies, login permissions, `sandbox`, and redirects.

Merely adding `CORP: cross-origin` to an image inside an iframe does not allow the whole iframe document to be embedded. Nor should an HTML iframe and a `no-cors` image be assumed to follow identical loading algorithms.

## 6. CORP: Opt-In Residing on the Resource Response Itself

**`Cross-Origin-Resource-Policy`** is emitted by the **server owning the resource**, not by default by the parent page:

```http
Cross-Origin-Resource-Policy: same-origin
```

```http
Cross-Origin-Resource-Policy: same-site
```

```http
Cross-Origin-Resource-Policy: cross-origin
```

| CORP value | Intent | Examples to consider |
| --- | --- | --- |
| `same-origin` | Restricts resource usage in applicable CORP cases to same-origin. | Avatars, private charts, personalized responses. |
| `same-site` | Permits use within same-site scope, broader than origin. | Assets shared across vetted subdomains. |
| `cross-origin` | Permits cross-origin use under CORP in applicable contexts. | Public images/scripts designed to be embedded by other websites. |

Key points:

- **CORP operates independently of COEP** for `no-cors` requests in its scope. The parent page does not need `COEP: require-corp` for `CORP: same-origin` to matter.
- `CORP: cross-origin` **does not grant response readability to cross-origin `fetch`**. JavaScript still needs CORS when making `cors` requests.
- `CORP: same-origin` does not replace authentication/authorization. Unauthorized callers must still be rejected by the backend; direct HTTP clients will not receive `403` from this header alone.
- With `COEP: require-corp`, a cross-origin `no-cors` resource needs CORP permitting the appropriate origin/site; adding CORP only on the **parent page's** HTML response does not fix a CDN image response missing CORP.

Public CDN image example:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: cross-origin
```

Private account image example:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
Cache-Control: private, no-store
```

`private, no-store` is an example cache protection; choose according to actual sensitivity. **Never apply `cross-origin` indiscriminately to user/tenant data resources** merely to fix a UI error.

## 7. CORS: The Choice for Requests Needing to Read Cross-Origin Data

When JavaScript at `https://learn.example.com` calls:

```javascript
fetch("https://api.partner.example/catalog");
```

the browser enforces CORS for applicable cross-origin requests. The API server must permit the origin via response headers:

```http
Access-Control-Allow-Origin: https://learn.example.com
Vary: Origin
```

For responses varying by origin, `Vary: Origin` helps caches distinguish responses sent for different requesting origins; proxies must be configured accurately.

### When Requests Carry Cookies or Credentials

Example of a flow genuinely needing cross-origin sessions:

```javascript
fetch("https://api.partner.example/account", {
  credentials: "include"
});
```

A matching CORS response may require:

```http
Access-Control-Allow-Origin: https://learn.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Never use `Access-Control-Allow-Origin: *` when permitting credentials under CORS rules.** Moreover, valid CORS **does not guarantee cookies are sent**: `SameSite`, `Secure`, browser privacy settings, and third-party cookie policies also apply. The server must still validate CSRF and authorization for the operation.

Do not turn on `allowCredentials(true)` for a public API needing no cookies just because an older app happened to configure it that way.

### Preflight and OPTIONS Errors

A request whose method/headers require preflight can trigger the browser to send:

```http
OPTIONS /api/public/catalog HTTP/1.1
Origin: https://learn.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-client-version
```

The server must respond to the preflight under CORS before handling the actual request appropriately. In Spring Security, place CORS handling properly so preflight requests are not misclassified as unauthenticated or rejected by CSRF.

**CORP does not replace preflight responses.** Similarly, `COEP: require-corp` on the source page does not turn an API response lacking CORS into one JavaScript can read.

## 8. Decision Matrix for Cross-Origin Resources

Suppose page A has `COEP: require-corp`. Server B serves a **valid public PNG image**. Page A tests two loading methods:

```html
<img id="plain" src="https://cdn.partner.example/logo.png">

<img id="cors"
     src="https://cdn.partner.example/logo.png"
     crossorigin="anonymous">
```

| Headers on image B's response | `plain` (no-cors) | `cors` (CORS mode) | Why |
| --- | --- | --- | --- |
| No CORP, no CORS | **Blocked** | **Blocked** | `require-corp` lacks opt-in for `no-cors`; CORS mode fails. |
| `CORP: cross-origin`, no CORS | **Can load** | **Blocked** | CORP allows `no-cors`, does not grant CORS permission. |
| Valid ACAO for origin A, no CORP | **Blocked** | **Can load** | ACAO does not convert `no-cors` into `cors`. |
| CORP for A and valid CORS | **Can load** | **Can load** | Both verification paths are satisfied independently. |
| `CORP: same-origin`, A cross-origin, valid CORS | **Blocked** | **Can load** | CORP restricts `no-cors`; valid `cors` request follows CORS rules. |

"Can load" means **passing the mechanism under evaluation**; CSP `img-src`, MIME type, mixed content, 404 errors, or access permissions may still block it.

With `COEP: credentialless`, certain cross-origin `no-cors` requests **without CORP** can load **without credentials** in supporting browsers; CORS requests still need valid CORS. If the resource emits **restrictive CORP** (e.g., `same-origin`), do not assume `credentialless` disables that restriction.

### Quick Matrix by Header Role

| Scenario | First headers/configs to check |
| --- | --- |
| OAuth popup loses `window.opener` | **COOP of opener and popup**, redirects, `noopener`. |
| `no-cors` CDN image blocked under `require-corp` | **Page's COEP**, **image response's CORP**, CSP `img-src`. |
| Cross-origin `fetch` cannot read JSON | **API's CORS**, request `Origin`, credentials/preflight, CSP `connect-src`. |
| Public resource needed by any website | **Resource's CORP** if loaded `no-cors`; add CORS when `cors` requests must read it. |
| Need `crossOriginIsolated` for sensitive APIs | **Document's COOP + COEP**, HTTPS, context/frames, and browser support. |
| Partner iframe fails to render | **CSP `frame-src` / `frame-ancestors` / XFO**, COEP compatibility, authentication. |

## 9. Inspection Flowchart: Which Layer Did the Browser Block At?

```mermaid
flowchart TD
    A["Page requests cross-origin resource"] --> B{"Does page CSP<br/>allow URL?"}
    B -- "No" --> X["Blocked by CSP"]
    B -- "Yes" --> C{"Request mode?"}
    C -- "cors" --> D{"Does CORS succeed?"}
    D -- "No" --> Y["CORS block"]
    D -- "Yes" --> G["Continue checking<br/>resource type and other rules"]
    C -- "no-cors" --> E{"Does response CORP<br/>permit context?"}
    E -- "No" --> Z["Blocked by CORP"]
    E -- "Yes or no CORP" --> F{"Does page have<br/>COEP require-corp?"}
    F -- "Yes, missing CORP opt-in" --> W["Blocked by COEP"]
    F -- "No or condition met" --> G
    G --> H["Can render/consume resource<br/>unless blocked by another layer"]
```

**Diagram scope:** this is an explanatory model for **typical image/script subresources**, not the full Fetch Standard algorithm. For `COEP: credentialless`, iframes, modules, workers, service workers, redirects, and sandboxed environments, separate rules must be analyzed. In particular, browsers can reject a response **after HTTP returned `200 OK`**; status codes do not prove a resource was integrated into the page.

## 10. COOP + COEP and Cross-Origin Isolation State

A common configuration for **top-level documents requiring isolation**:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In compatible browsers, after meeting **secure context** and related requirements, the document can become *cross-origin isolated*. Verify via:

```javascript
console.table({
  secureContext: window.isSecureContext,
  isolated: window.crossOriginIsolated
});
```

**Do not conclude solely from the presence of these two headers that `crossOriginIsolated` is guaranteed to be `true`.** Verify the top-level document's policy, browser support, relevant Permissions-Policy, embedding context, and other conditions.

**COOP and COEP enforce two distinct boundaries:**

- COOP reduces unwanted interactions between **top-level windows**.
- COEP requires loaded resources to meet corresponding **sharing/embedding rules**.

**CORP and CORS are how the resource side participates in loading conditions.** Enabling `COOP: same-origin` does not make a CDN emit CORP; enabling `COEP: require-corp` does not automatically configure CORS on an API.

### Why Not Enable Site-Wide Hastily?

`COOP: same-origin` can break OAuth popups or payment SDKs relying on `window.opener`; `COEP: require-corp` can block cross-origin images, scripts, workers, or widgets that have not opted in. Therefore, **isolate only the routes/apps genuinely needing isolation-gated APIs**, keep login/payment pages separate, and run regression tests behind proxies.

## 11. Designing a Consistent Example System

Suppose a Spring Boot application primarily at `https://learn.example.com` has these response groups:

| URL | Role | Recommended policy in this lesson |
| --- | --- | --- |
| `/isolated/**` | Simulation HTML pages needing isolation | `COOP: same-origin` + `COEP: require-corp`. |
| `/assets/public/**` | **Genuinely public** images and scripts used `no-cors` by external websites | `CORP: cross-origin`. |
| `/assets/private/**` | User-authenticated resources | `CORP: same-origin` + authorization + private caching. |
| `/api/public/**` | Public JSON API for an identified cross-origin frontend | Specific CORS allowlist, e.g., `https://dashboard.partner.example`. |
| `/auth/popup-launcher` | Page opening OAuth popup needing verified opener relationship | May need `COOP: same-origin-allow-popups`, **without** applying `COEP: require-corp` unless needed. |
| Remaining pages | No special isolation needs | Keep other security headers and authorization; do not apply COEP just because one route needs it. |

To clarify:

- CORP on `/assets/public/**` **does not guarantee** `/api/public/**` has CORS.
- Public APIs do not necessarily need `CORP: cross-origin`: if called via `cors` `fetch`, CORS is the critical check.
- Private `/assets/private/**` resources need server-side permission checks; CORP is defense in depth.
- On `/isolated/**`, CSP `img-src`, `script-src`, and `connect-src` must still allow the actually used sources.
- The security examples below **focus on the relevant headers**; production also requires compatible authentication, authorization, CSRF, sessions, and CSP.

## 12. Spring Security Servlet: Coordinating Chains and CORS Configuration

Servlet applications use `HttpSecurity` and `SecurityFilterChain`. The following example applies policies **to the exact URL groups**, avoiding putting `COEP: require-corp` across the whole website.

### 12.1. Servlet Configuration

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class HttpIsolationSecurityConfig {

    @Bean
    CorsConfigurationSource apiCorsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
            "https://dashboard.partner.example"));
        config.setAllowedMethods(List.of("GET", "OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type", "X-Client-Version"));
        config.setAllowCredentials(false);
        config.setMaxAge(3600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/public/**", config);
        return source;
    }

    @Bean
    @Order(1)
    SecurityFilterChain isolatedPages(HttpSecurity http)
            throws Exception {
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
    SecurityFilterChain publicAssets(HttpSecurity http)
            throws Exception {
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
    @Order(3)
    SecurityFilterChain privateAssets(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/assets/private/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-origin")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityFilterChain publicApi(HttpSecurity http,
                                  CorsConfigurationSource apiCorsSource)
            throws Exception {
        return http
            .securityMatcher("/api/public/**")
            .cors(cors -> cors.configurationSource(apiCorsSource))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.OPTIONS, "/api/public/**")
                    .permitAll()
                .anyRequest().denyAll())
            .build();
    }

    @Bean
    @Order(5)
    SecurityFilterChain remainingPages(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }
}
```

**Important scoping notes:**

1. `securityMatcher` decides **which chain processes the request** and which headers are added. `requestMatchers` inside authorization **does not change COEP/CORP/CORS**.
2. `@Order` puts specific matchers ahead of the default chain. If the default chain catches all URLs too early, exceptions are never reached.
3. `permitAll()` on `/assets/public/**` and `/api/public/**` is appropriate only because the example declares them **public content**. Never use it for personalized APIs/resources.
4. The CORS source registers only `/api/public/**`. CORS is not opened site-wide to all origins.
5. `OPTIONS` is handled within the appropriate CORS config; verify live preflights instead of assuming every OPTIONS request passes automatically.
6. CSRF policies, login, fine-grained authorization, and CSP still must be configured for the product; do not treat these five chains as a complete security setup.

### 12.2. Why Not Write COEP Into the Public Assets Chain?

**COEP is a requirement of the document embedding/loading resources.** An image response at `/assets/public/logo.png` needs CORP so other sites with `COEP: require-corp` can use the `no-cors` image. Adding `COEP: require-corp` to the PNG response itself **is not equivalent** to `CORP: cross-origin`.

Similarly, adding `CORP: cross-origin` on `/isolated/simulator` **does not replace** cross-origin CDN resources emitting their own CORP.

### 12.3. Be Careful with Caching and Credentials

If a public API returns CORS responses for a specific origin, ensure caches do not mix ACAO across different origins. For user/tenant-scoped resources, use proper authorization and `Cache-Control`. Never casually combine `allowCredentials(true)` with wildcard origins just because the frontend carries cookies.

## 13. Spring Security Reactive/WebFlux: Same Meaning as Servlet

In WebFlux, the corresponding chains use `ServerHttpSecurity`, `SecurityWebFilterChain`, Reactive matchers, and Reactive-package CORS configuration sources. The snippet below is an **alternative** for Reactive apps; do not register both Servlet and Reactive configs simultaneously in one application.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class ReactiveIsolationSecurityConfig {

    @Bean
    CorsConfigurationSource apiCorsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
            "https://dashboard.partner.example"));
        config.setAllowedMethods(List.of("GET", "OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type", "X-Client-Version"));
        config.setAllowCredentials(false);
        config.setMaxAge(3600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/public/**", config);
        return source;
    }

    @Bean
    @Order(1)
    SecurityWebFilterChain isolatedPages(ServerHttpSecurity http) {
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
    @Order(3)
    SecurityWebFilterChain privateAssets(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/assets/private/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Resource-Policy", "same-origin")))
            .build();
    }

    @Bean
    @Order(4)
    SecurityWebFilterChain publicApi(ServerHttpSecurity http,
                                    CorsConfigurationSource apiCorsSource) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/api/public/**"))
            .cors(cors -> cors.configurationSource(apiCorsSource))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .pathMatchers(HttpMethod.OPTIONS, "/api/public/**")
                    .permitAll()
                .anyExchange().denyAll())
            .build();
    }

    @Bean
    @Order(5)
    SecurityWebFilterChain remainingPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
```

**Compatibility note:** the examples use lambda-style APIs from modern Spring Security. When a project pins a specific version, check that version's `cors`, `addWriter`, and security matchers. If the app has other CORS web filters or gateway CORS, avoid overlapping configurations.

**Static files served by CDN/Nginx do not pass through WebFlux/Servlet chains**: to emit CORP on CDN images, configure the server **actually returning the images**, not only the upstream Java service. Check `Vary: Origin`, error responses, redirects, rewritten routes, and caching at the final layer.

### When Cookies Are Needed for an API

In both Servlet and Reactive examples, `allowCredentials(false)` suits a public API. If an endpoint truly needs cross-origin cookies, isolate that configuration to an explicit route, list only approved origins, enable credentials when required, and review CSRF tokens, `SameSite`/`Secure`, and authorization. **Do not turn a public API config into an account endpoint merely by flipping credentials on.**

## 14. HTTP Testing: Verifying Which Server Emits Each Policy

**MockMvc/WebTestClient verify that Spring Security emits the headers.** They do not construct browser documents and request modes. Therefore, two test layers are needed: HTTP responses and E2E.

### 14.1. Servlet with MockMvc

Assume test controllers/static resources return `200 OK`, and `viewer` has permission to view private resources:

```java
mockMvc.perform(get("/isolated/simulator").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"));

mockMvc.perform(get("/assets/public/logo.png"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "cross-origin"));

mockMvc.perform(get("/assets/private/avatar.png").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Resource-Policy", "same-origin"));

mockMvc.perform(get("/api/public/catalog")
        .header("Origin", "https://dashboard.partner.example"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://dashboard.partner.example"));
```

These are **test bodies**: they require `MockMvc`, controller/asset fixtures, `spring-security-test`, and static imports `get`, `user`, `status`, and `header`.

**Testing CORS preflight** (path and headers matching configuration):

```java
mockMvc.perform(options("/api/public/catalog")
        .header("Origin", "https://dashboard.partner.example")
        .header("Access-Control-Request-Method", "GET")
        .header("Access-Control-Request-Headers", "X-Client-Version"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://dashboard.partner.example"));
```

Remember to test **rejected origins**: for unconfigured `https://untrusted.example.net`, the server must not grant ACAO to that origin. The returned status may depend on the CORS processor/framework, so assert both status and the **absence of the intended CORS permission** according to your fixture.

### 14.2. Reactive with WebTestClient

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/isolated/simulator")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.get().uri("/assets/public/logo.png")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Resource-Policy", "cross-origin");

webTestClient.get().uri("/api/public/catalog")
    .header("Origin", "https://dashboard.partner.example")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Access-Control-Allow-Origin",
        "https://dashboard.partner.example");
```

`mockUser` is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. These HTTP tests **cannot prove** that `no-cors` images load under COEP or that browsers isolate popups via COOP.

### 14.3. Right Response, Right URL, Right Layer

For live assets on a separate CDN host, Spring tests on `learn.example.com` **are not enough**. Inspect **CDN resource responses** in the real environment:

```bash
curl -i https://learn.example.com/isolated/simulator
curl -i https://cdn.partner.example/logo.png
curl -i -H "Origin: https://learn.example.com" \
  https://api.partner.example/catalog
```

These commands inspect headers on servers you are authorized to test; `curl` **does not enforce CORS/COEP/CORP like a browser**. A `200` status does not prove a resource is usable or readable by JavaScript.

## 15. Browser Lab: Two Origins, Three Verification Paths

Use a lab environment you control, without putting real cookies or tokens in dummy data:

- **Origin A:** `http://localhost:8080`, page `/isolated/lab` returning `COOP: same-origin` and `COEP: require-corp`.
- **Origin B:** `http://localhost:9090`, serving image `/public/logo.png` and API `/api/public/catalog`.

Two different ports make them **cross-origin**. `localhost` is typically treated as trustworthy for development, though production should still use HTTPS and real hostnames.

### 15.1. Page A HTML

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>COOP COEP CORP CORS Lab</title>
</head>
<body>
  <h1>Testing Cross-Origin Policies</h1>

  <p>Ordinary image, no-cors:</p>
  <img id="plain"
       src="http://localhost:9090/public/logo.png"
       alt="Logo no-cors" width="240">

  <p>Image using CORS mode:</p>
  <img id="cors"
       src="http://localhost:9090/public/logo.png"
       crossorigin="anonymous"
       alt="Logo CORS" width="240">

  <button id="callApi" type="button">Call cross-origin API</button>
  <pre id="result"></pre>

  <script>
    document.getElementById("callApi").addEventListener("click", async () => {
      const output = document.getElementById("result");
      try {
        const response = await fetch(
          "http://localhost:9090/api/public/catalog");
        if (!response.ok) throw new Error("HTTP " + response.status);
        output.textContent = JSON.stringify(await response.json());
      } catch (error) {
        output.textContent = "API error: " + error.message;
      }
    });
  </script>
</body>
</html>
```

To avoid confusion, ensure server 9090 **actually returns a valid PNG** and `/api/public/catalog` returns valid public JSON. Before enabling policies, open both URLs directly in a tab to confirm there is no `404` or server error.

### 15.2. Scenario A: No CORP/CORS on Server B

Image response returns only:

```http
HTTP/1.1 200 OK
Content-Type: image/png
```

API response returns only JSON, without ACAO.

Expectation: `plain` is blocked by COEP `require-corp`; `cors` fails due to CORS; API `fetch` fails due to CORS. These three negative results stem from **two distinct security mechanisms**; inspect Console/Network to distinguish them.

### 15.3. Scenario B: Add Only CORP to Public Image

Image response:

```http
Cross-Origin-Resource-Policy: cross-origin
```

Expectation: `plain` can render; `cors` still requires ACAO and JSON `fetch` still requires CORS. **CORP does not replace CORS.**

### 15.4. Scenario C: Add Only CORS to Image and API

Image response:

```http
Access-Control-Allow-Origin: http://localhost:8080
```

API response:

```http
Access-Control-Allow-Origin: http://localhost:8080
Vary: Origin
```

Expectation: `cors` and `fetch` can succeed if other conditions hold; `plain` remains blocked by COEP `require-corp` because its request is `no-cors` and the resource lacks CORP opt-in.

### 15.5. Scenario D: Both CORP + CORS Valid

The public image on 9090 can return both:

```http
Cross-Origin-Resource-Policy: cross-origin
Access-Control-Allow-Origin: http://localhost:8080
Vary: Origin
```

The API has matching CORS. Now `plain`, `cors`, and the `fetch` call can all succeed **provided CSP, MIME, access control, and network also allow them**.

### 15.6. Also Testing COEP `credentialless`

On page A's response, replace `require-corp` with:

```http
Cross-Origin-Embedder-Policy: credentialless
```

In supporting browsers, `plain` from B **without CORP and not requiring cookies** can load via credential-less `no-cors`; `cors` and `fetch` still require CORS. Test separately when B sends restrictive CORP and when a resource needs cookies to verify limits. Never use `credentialless` as a way to bypass private resource restrictions.

### 15.7. Checking Isolation

In page A's Console:

```javascript
console.log("isSecureContext:", window.isSecureContext);
console.log("crossOriginIsolated:", window.crossOriginIsolated);
```

Verify page A's own response and browser/iframe conditions before concluding. If A is an iframe inside another document, the result may depend on ancestor policies and related Permissions-Policy.

## 16. Playwright: Both Positive and Negative Need Evidence

HTTP tests do not simulate COEP/CORP enforcement. A browser test can verify that images **render when permitted** and **are blocked for the right reason**. TypeScript example, assuming both lab servers are running and B emits CORP for the public image:

```typescript
import { test, expect } from "@playwright/test";

test("no-cors image loads when CDN permits via CORP", async ({ page }) => {
  await page.goto("http://localhost:8080/isolated/lab");

  const image = page.locator("#plain");
  await expect(image).toBeVisible();

  await expect.poll(async () => image.evaluate(
    element => element instanceof HTMLImageElement &&
               element.complete && element.naturalWidth > 0
  )).toBe(true);
});

test("CORS API is readable for valid origin", async ({ page }) => {
  await page.goto("http://localhost:8080/isolated/lab");
  await page.locator("#callApi").click();
  await expect(page.locator("#result")).not.toContainText("API error");
  await expect(page.locator("#result")).not.toBeEmpty();
});
```

Both tests above should run in **Scenario D** when the PNG and API responses genuinely exist and permit access; extend assertions to check expected JSON fields in the fixture.

For Scenario A or B, you can assert `naturalWidth === 0` and error events, yet **must cross-check image response, HTTP status, and Console**. If the image returns `404`, the server is down, or `img-src` disallows the URL, the image will also fail to appear and a negative test can **pass falsely**.

### Testing COOP with Popups Is a Separate Branch

To test `opener`, create page A `/isolated/opener-lab` with `COOP: same-origin` and a cross-origin popup B. Call `window.open()` from a real click, and inspect `window.opener` inside the popup. **Do not conclude COOP is enforced merely because the popup did not open**, as the browser may block popups by user preference or a broken URL.

For real OAuth pages, also test post-redirect callbacks, `state`/PKCE, and `postMessage` handlers checking `event.origin`. **COOP only protects window boundaries; it does not replace OAuth authentication.**

## 17. Symptom-Based Troubleshooting

| Symptom | Check first | Do not do |
| --- | --- | --- |
| CDN image blocked after enabling `require-corp` | COEP on HTML, request mode, CORP on image, CSP `img-src` | Disable all security headers. |
| `fetch` fails CORS while `no-cors` image displays | API's ACAO, `Origin`, preflight/credentials | Switch to `mode: "no-cors"` to read JSON. |
| CORS-mode image fails despite `CORP: cross-origin` | ACAO on image, credentials, `crossorigin` request | Assume CORP granted CORS permission. |
| `no-cors` image still fails despite ACAO | CORP or `COEP: require-corp`, `no-cors` mode | Simply keep adding ACAO repeatedly. |
| `crossOriginIsolated === false` | Top-level COOP + COEP, secure context, browser/frame/permissions | Blame only the CDN lacking CORP. |
| OAuth popup loses `window.opener` | Opener/popup COOP, `noopener`, redirects | Set `unsafe-none` across the whole system. |
| Partner iframe is blank | CSP `frame-src`/`frame-ancestors`, XFO, COEP, login | Treat iframe like a `no-cors` image. |
| API CORS works locally yet fails in production | HTTPS/port origin, proxies, Vary/credentials, preflight | Use unrestricted wildcards. |
| Spring tests pass, yet CDN still fails | Live asset response via CDN, caches, redirects, final headers | Assume Spring controls external static files. |
| Script loaded yet feature fails to run | CSP, MIME, CORS/CORP/COEP, runtime/import errors | Rely solely on HTTP `200`. |

### 17.1. Post-Redirect Errors

A resource URL may appear same-origin yet return `302` to a cross-origin CDN or login page. Inspect the **final response**, actual origin, policies, and body. A blank image may come from redirecting to login HTML rather than CORP.

### 17.2. Multiple Header Sources

Spring Security might send `COEP: require-corp` while a gateway adds `unsafe-none` or a CDN replaces CORP. Multiple layers emitting duplicate/conflicting headers produce unpredictable behavior. Designate **an owner for each header** and inspect responses reaching the browser instead of reading Java config alone.

### 17.3. CORS Credentials and `SameSite` Cookies

If the frontend uses `credentials: "include"` while the API responds with `Access-Control-Allow-Origin: *`, browsers reject it under CORS rules for credentialed requests. Fix with an explicit origin allowlist when business rules allow and consider `Access-Control-Allow-Credentials: true`; then still verify `SameSite`, `Secure`, CSRF protection, and user permissions.

### 17.4. Do Not Equate Resource Errors with Iframe Errors

COEP can affect cross-origin embedding, yet an iframe is also subject to the parent's CSP `frame-src`, the child's `frame-ancestors`/XFO, sandboxing, and login permissions. **`CORP: cross-origin` on an image response inside an iframe does not grant permission to embed the entire iframe page.**

## 18. Phased Rollout Strategy

1. **Inventory the resource graph:** HTML, scripts, module imports, fonts, images, media, workers, iframes, APIs, OAuth/payment SDKs. Record origin, request mode, and response owner.
2. **Identify features needing isolation:** only routes genuinely needing `SharedArrayBuffer` or equivalent requirements should bear COOP/COEP trade-offs.
3. **Classify resources:** public assets can use `CORP: cross-origin`; private resources keep narrow CORP and authorization; APIs use CORS for valid origins.
4. **Scope COOP/COEP per route:** do not spill `require-corp` onto un-audited login, payment, or dashboard pages.
5. **Verify partner sides:** ask CDNs to emit proper CORP for `no-cors` or proper CORS for `cors`; do not configure only one side.
6. **Monitor before enforcing where supported:** you may evaluate `Cross-Origin-Embedder-Policy-Report-Only` with the Reporting API, though report-only **does not block** and not every browser generates reports.
7. **Run multi-layer regression:** MockMvc/WebTestClient for headers, browsers for asset loading, CORS APIs, OAuth popups, iframes, and `crossOriginIsolated`.
8. **Verify through CDN/proxy:** final responses, redirects, caches, error responses, duplicate headers, `Vary: Origin`, and production hostnames.
9. **Narrow rollback:** if COEP must be relaxed on a route, change only that header on that functional area; preserve CSP, CSRF, HSTS, XFO, and authorization.

### Acceptance Criteria Checklist

| Criterion | Expected evidence |
| --- | --- |
| Headers on right responses | COOP/COEP on appropriate HTML; CORP on images/scripts; ACAO on APIs. |
| API opens CORS only to valid origins | Origins outside allowlist get no access; preflight tested. |
| Public assets load | `no-cors` with valid CORP or `cors` with successful CORS. |
| Private assets stay protected | Authorization, cache-control, narrow CORP; other users cannot read them. |
| Isolation works when needed | Verified `crossOriginIsolated` in compatible context, browser, and policies. |
| Does not break OAuth | Launcher page, popup, and callback tested with live COOP. |
| Iframes work as designed | CSP framing, XFO, COEP, cookies, and sandboxing checked separately. |
| No duplicate proxy configs | Final response reflects a single, consistent policy. |

## 19. Scenario Exercises

**Exercise A — CDN image.** Page `https://learn.example.com/isolated/demo` uses `COEP: require-corp` and loads `https://cdn.partner.example/logo.png` via `<img src="...">`. The CDN returns `Access-Control-Allow-Origin: https://learn.example.com` only, yet the image is blocked. Explain why; propose two controlled fixes.

**Exercise B — JSON API.** API `https://api.partner.example/catalog` returns `CORP: cross-origin`, yet `fetch` from `learn.example.com` is blocked by the browser. Which mechanism is missing? Why is switching `fetch` to `no-cors` unsuitable if you need to parse JSON?

**Exercise C — Private data.** A team wants to add `CORP: cross-origin` to all responses, including cookie-authenticated `/account/avatar.png`. Analyze the risk and redesign resource classification, authorization, and caching.

**Exercise D — OAuth popup and isolation.** After adding `COOP: same-origin` to every page, an OAuth callback cannot message the opener. Propose a function-scoped route design and steps to verify headers/redirects without turning off all COOP.

**Exercise E — CORS credentialed request.** Frontend calls an API with `credentials: "include"`; the API returns `Access-Control-Allow-Origin: *`. Explain the error, propose valid headers, and list cookie/CSRF checks to maintain.

**Exercise F — Cross-origin isolation.** A page sends `COOP: same-origin` and `COEP: require-corp`, yet `crossOriginIsolated` stays `false`. List factors to inspect and why blame cannot immediately fall on CORP alone.

**Exercise G — Layer-by-layer debugging.** MockMvc confirms `COEP: require-corp` on HTML; DevTools reports missing CORP on a CDN image. Present a workflow to find the right server to fix, verify request mode, and write tests avoiding false negatives when URLs are broken.

**Answer hints:** A — plain `<img>` uses `no-cors`, so ACAO is insufficient; add CORP on public images or use `crossorigin="anonymous"` with valid CORS. B — CORS on the API; `no-cors` opaque responses cannot read JSON. C — only public assets need `cross-origin`; private assets keep `same-origin` with proper server permissions and caching. D — isolate the launcher page, consider `same-origin-allow-popups` on the opener if needed, verify popup policies and `state`/PKCE. E — use an explicit origin and `Access-Control-Allow-Credentials: true` when approved, checking `SameSite`/`Secure`/CSRF. F — top-level COOP/COEP responses, secure context, browser support, iframes/ancestors/Permissions-Policy, and resource graph. G — CORP must appear on the **CDN image response**, not just HTML; tests must include a valid image loading successfully.

## 20. Summary

**COOP, COEP, CORP, and CORS form complementary defense layers, not four interchangeable options.**

- **COOP** manages relationships between top-level windows/tabs and `window.opener`.
- **COEP** is a condition on the side of the document embedding/loading resources; `require-corp` requires valid sharing for cross-origin resources.
- **CORP** is a choice by the server **serving resources**, primarily restricting `no-cors` response consumption by origin/site.
- **CORS** is the browser-and-server mechanism for `cors` requests, especially critical when JavaScript must read cross-origin API responses.

With Spring Security **Servlet** and **Reactive/WebFlux**, the safe workflow is **choose the right layer to emit headers → scope to endpoints/origins with real need → keep CSRF, authentication, and authorization independent → verify HTTP responses → test in browsers with real request modes → re-verify through gateways/CDNs**. When cross-origin isolation is needed, coordinate COOP/COEP without accidentally exposing private data or breaking OAuth popups; when images/scripts/APIs are blocked, fix **the right mechanism on the right response** rather than disabling all security headers.

### References for Deployment Verification

- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): popup relationships, browsing context groups, and COOP values.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): `require-corp`, `credentialless`, and cross-origin resource conditions.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): `same-origin`, `same-site`, and `cross-origin` on resource responses.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS rules, preflight, and credentials.
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): observing isolation status.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): request modes, CORS/CORP/COEP checks, and corresponding constraints.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring HTTP headers in `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding configuration in `ServerHttpSecurity`.
