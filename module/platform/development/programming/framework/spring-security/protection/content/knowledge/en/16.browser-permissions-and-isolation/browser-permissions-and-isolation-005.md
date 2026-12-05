# Cross-Origin-Embedder-Policy and Resource Loading Conditions

## 1. When a Page Loads HTTP 200 Yet Resources Fail to Render

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection for both **Servlet** and **Reactive/WebFlux**. In the **Browser Permissions and Isolation** chapter, **Cross-Origin-Embedder-Policy (COEP)** solves a different problem from anti-framing policies or policies allowing JavaScript API calls: *is a document allowed to load and embed resources from other origins under specific request modes?*

Suppose an online learning platform at `https://learn.example.com` needs to run a high-performance simulation tool. This tool:

- Loads scripts and images from `https://assets.partner.example`.
- Calls a data API at `https://api.partner.example`.
- Loads several same-origin resources from `https://learn.example.com`.
- Wants to use `SharedArrayBuffer` in browsers requiring **cross-origin isolation**.

The development team adds:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Then scripts or images from the CDN stop working even though the Network tab sometimes shows requests receiving successful HTTP responses. The reason may be: **COEP `require-corp` requires cross-origin resources to be loaded in a manner explicitly permitted by those resources, via CORS or Cross-Origin-Resource-Policy (CORP) where applicable**.

This is not a reason to disable all security headers. You need to understand which resources are restricted, **who owns each response**, whether the request uses `cors` or `no-cors` mode, and where to make changes so only trusted resources are loaded.

### Learning Objectives

After this lesson, you will be able to:

1. Explain COEP and distinguish it from **COOP, CORP, CORS, CSP**, and data access permissions.
2. Analyze `require-corp`, `credentialless`, and `unsafe-none` along with resource loading requirements by **request mode**.
3. Diagnose why images, scripts, fonts, workers, or iframes stop working after enabling COEP.
4. Configure COEP per route on **Spring Security Servlet** and **Reactive/WebFlux** without disabling other headers.
5. Test response headers with **MockMvc/WebTestClient**, while verifying browser enforcement in a two-origin lab.

## 2. COEP Is a Policy of the Document *Embedding/Loading* Resources

**`Cross-Origin-Embedder-Policy`** is an HTTP response header applied to a document (and related contexts) to enforce conditions on how resources from other origins are brought into that document. The policy affects **cross-origin loading/embedding capability**, especially requests performed in `no-cors` mode.

Main page example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cross-Origin-Embedder-Policy: require-corp
```

In the page's HTML:

```html
<img
  src="https://assets.partner.example/diagrams/security.png"
  alt="Security diagram">
```

If the image is fetched cross-origin with a `no-cors` request and the response does not permit sharing via CORP as required, a COEP-supporting browser can **refuse to use the image**. This differs from JavaScript needing to read image pixels: even **merely displaying the image** can be affected.

### COEP Does Not Decide Who May Embed This Page Itself

A document with COEP does not automatically become "un-embeddable in an iframe". To control which websites may place the current document inside a frame, look at **CSP `frame-ancestors`** and **`X-Frame-Options`** on the embedded document's response.

Similarly:

- **CSP `frame-src`** on a parent page restricts which iframe sources the parent page may load.
- **CORS** governs how cross-origin requests in CORS mode are permitted by the server, especially script access to read responses.
- **CORP** resides on the **resource's response**, indicating whether the resource allows cross-origin loading in non-CORS contexts.
- **COEP** resides on the **document requesting/embedding resources**, setting conditions that loaded resources must satisfy.

Thus, COEP's question is not "which websites are allowed to embed me?" but rather **"under which permitted sharing mechanisms is my document allowed to load cross-origin resources?"**

## 3. Origin, Site, and Request Mode: Three Foundational Concepts

### 3.1. Origin and Site Are Not the Same

An HTTP(S) origin is typically defined by **scheme, host, and port**.

| URL | Relationship to `https://learn.example.com` |
| --- | --- |
| `https://learn.example.com/courses/42` | Same origin |
| `https://learn.example.com:443/assets/app.js` | Same origin via default HTTPS port |
| `https://learn.example.com:8443/assets/app.js` | Cross-origin due to port |
| `http://learn.example.com/assets/app.js` | Cross-origin due to scheme |
| `https://static.learn.example.com/app.js` | Cross-origin; may be same-site depending on context |
| `https://assets.partner.example/app.js` | Cross-origin and typically cross-site |

**Same-site** is a distinct concept, generally evaluated by scheme and registrable domain according to browser rules. It matters for **`Cross-Origin-Resource-Policy: same-site`** and certain cookie mechanisms, but is not synonymous with `same-origin`.

### 3.2. `cors` and `no-cors` Requests

Browsers do not fetch every resource using the same mode. Certain traditional HTML tags can load cross-origin resources using **`no-cors`**; as a result, JavaScript cannot read response contents as a normal CORS response. Other requests run in **`cors`** mode, requiring the destination server to satisfy CORS rules.

Typical practical examples:

```html
<!-- Cross-origin image is typically loaded in no-cors mode. -->
<img src="https://assets.partner.example/chart.png" alt="Chart">

<!-- Adding crossorigin requests CORS for the image. -->
<img
  src="https://assets.partner.example/chart.png"
  crossorigin="anonymous"
  alt="Chart loaded via CORS">

<!-- Classic cross-origin script without crossorigin declared. -->
<script src="https://assets.partner.example/widget.js"></script>

<!-- Classic script with crossorigin: requires a matching CORS response. -->
<script
  src="https://assets.partner.example/widget.js"
  crossorigin="anonymous"></script>
```

Different resource types have different defaults. **Module scripts, fonts, `fetch`, workers, stylesheets, or iframes** may use distinct rules and loading modes; inspect the specific request rather than assuming "every cross-origin request is `no-cors`".

### 3.3. Why Does Distinguishing the Mode Matter?

COEP `require-corp` specifically scrutinizes cross-origin resources loaded via `no-cors`:

- **`no-cors`:** the resource must **opt in via CORP** appropriately to be usable inside a document with `COEP: require-corp`.
- **`cors`:** can be satisfied by **successful CORS** on the response; do not assume every CORS-enabled response must also emit `CORP: cross-origin`.

With `credentialless`, the condition differs: certain cross-origin `no-cors` requests are sent **without credentials** so they do not need resource opt-in via CORP in the way `require-corp` requires. The next section details this.

## 4. Three Key Values of Cross-Origin-Embedder-Policy

### 4.1. `unsafe-none` — Does Not Enforce an Additional COEP Layer

```http
Cross-Origin-Embedder-Policy: unsafe-none
```

This value does not require the document to satisfy `require-corp`-style COEP restrictions. When no COEP header is enforced, the default state generally corresponds to `unsafe-none`.

**Do not interpret `unsafe-none` as disabling Same-Origin Policy, CORS, or CSP.** Those mechanisms remain active. `unsafe-none` simply adds no extra COEP restrictions like `require-corp` or `credentialless`.

### 4.2. `require-corp` — Requires Cross-Origin Sources to Actively Opt In

```http
Cross-Origin-Embedder-Policy: require-corp
```

In a document with `require-corp`, a cross-origin resource loaded with `no-cors` typically needs an appropriate sharing declaration via `Cross-Origin-Resource-Policy` from the **resource server**, or switching the request to `cors` with successful CORS if the resource type supports it.

A public resource intended for use from any origin can return:

```http
Cross-Origin-Resource-Policy: cross-origin
```

However, **only the server owning the resource** should decide to emit this header. Never add `CORP: cross-origin` across all APIs holding private data just to make one widget work.

### 4.3. `credentialless` — Loading Certain Resources Without Credentials

```http
Cross-Origin-Embedder-Policy: credentialless
```

In supporting browsers, `credentialless` allows certain **cross-origin resources loaded in `no-cors` mode** to load without requiring CORP opt-in, by issuing requests **without credentials** such as cookies or corresponding auth info; responses are also handled under related restrictions.

This helps when an application must load public assets from CDNs that do not emit CORP while still pursuing cross-origin isolation. However:

- `credentialless` is **not** a way to bypass CORS for `cors` requests. In CORS mode, the server must still satisfy CORS.
- Resources depending on sessions/cookies (private images, per-user scripts, session-authenticated APIs) may **break** because requests no longer carry credentials.
- Behavior depends on browser/version and request context. Do not switch the whole site to `credentialless` just because one image was blocked.
- This policy does not grant JavaScript permission to read cross-origin responses disallowed by SOP/CORS.

### Selection Table

| Value | Primary effect | When to consider |
| --- | --- | --- |
| `unsafe-none` | Adds no COEP requirement on cross-origin resources | Ordinary pages not yet needing cross-origin isolation, or legacy flows not ready |
| `require-corp` | Cross-origin `no-cors` needs proper resource opt-in; `cors` needs valid CORS | Pages needing strong isolation with clear control over resource servers |
| `credentialless` | Certain cross-origin `no-cors` requests load without credentials; avoids needing CORP there | Pages needing isolation that rely on public CDNs without CORP control, after browser/cookie assessment |

**Rule of thumb:** choose policies based on **which documents need isolation** and which resource types they load, not a desire for "the strictest header possible" without measuring impact.

## 5. CORP Belongs on the Resource Side, Not the Embedding Document Side

The **`Cross-Origin-Resource-Policy` (CORP)** header is sent by the server **serving the resource**. Three common values:

| CORP on resource response | Primary meaning |
| --- | --- |
| `same-origin` | Restricts resource loading to applicable CORP contexts on the same origin. |
| `same-site` | Allows same-site relationships per browser rules; distinct from `same-origin`. |
| `cross-origin` | Permits resource loading in applicable CORP contexts from other origins. |

Example of a page at `https://learn.example.com` loading a public image:

```http
GET /diagrams/flow.png HTTP/1.1
Host: assets.partner.example
```

From the resource server:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: cross-origin
```

For a `no-cors` image, `CORP: cross-origin` is an opt-in permitting cross-origin use under applicable mechanisms, including inside a `COEP: require-corp` page.

### When Should `CORP: cross-origin` Not Be Used?

An endpoint returning private account data or cookie-scoped content **should not receive `CORP: cross-origin` merely because a frontend needs an image**. CORP does not replace authentication or authorization, yet `cross-origin` permits broader embedding than `same-origin`/`same-site`.

If a resource is meant only for your own application, consider:

1. Serving from the **same origin**, reducing cross-origin requirements.
2. If the request type supports `cors`, using CORS with an explicit origin allowlist and appropriate `crossorigin`/request mode.
3. If broadly sharing a genuinely **public** resource, applying `CORP: cross-origin` strictly to that resource or verified public asset group.

### CORP and CORS Do Not Replace Each Other

A response with:

```http
Access-Control-Allow-Origin: https://learn.example.com
```

only applies to requests actually using **CORS mode** and satisfying full CORS rules. If a cross-origin `<img>` or `<script>` still uses `no-cors`, adding ACAO alone **does not switch that request to `cors`**; you may need `crossorigin="anonymous"` on the element or CORP on the resource.

Conversely, `CORP: cross-origin` on a resource **does not** let a CORS-mode `fetch` read the response if CORS fails.

## 6. Resource Loading Flow Under COEP

```mermaid
flowchart TD
    A["Running document<br/>COEP: require-corp"] --> B["Requests a resource"]
    B --> C{"Is resource same-origin?"}
    C -- "Yes" --> D["Proceed under normal<br/>browser rules"]
    C -- "No" --> E{"Is request mode cors?"}
    E -- "Yes" --> F{"Does CORS succeed?"}
    F -- "Yes" --> G["Usable if other<br/>controls permit"]
    F -- "No" --> H["Blocked"]
    E -- "No, no-cors" --> I{"Does response have CORP<br/>allowing this context?"}
    I -- "Yes" --> G
    I -- "No" --> H
```

This diagram **simplifies typical subresource loading under `require-corp`**. Browsers also enforce CSP, mixed content, iframe policies, MIME rules, module/worker rules, sandboxing, and more. For cross-origin iframes or workers, also inspect constraints on the **target document/frame/worker itself**; do not extrapolate from the image-loading branch in the diagram to assume every iframe behaves like `<img>`.

### An HTTP 200 Request Does Not Mean the Resource Was Used

In DevTools Network, a request may receive HTTP `200 OK` while the browser still refuses to integrate the content into the document because policy disallows it. The Console may log messages referencing `Cross-Origin-Embedder-Policy` or `Cross-Origin-Resource-Policy`.

Distinguish:

- **HTTP status:** whether the server returned a response.
- **Network/policy blocking:** whether the browser allows using that response in the current context.
- **DOM/rendering:** whether the image, script, or frame displays/executes properly.

A resource failing to appear can result from 404, CSP, CORS, CORP, COEP, MIME errors, redirects, or application bugs. **Never look only at a blank image box and conclude COEP is working.**

## 7. COEP, COOP, and Conditions for Cross-Origin Isolation

Some web capabilities have strict safety requirements, such as using `SharedArrayBuffer` on browsers enforcing cross-origin isolation rules. A common top-level document configuration is:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Or, where supported by browsers and compatible with requirements:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
```

**COOP and COEP address two distinct dimensions:**

- **COOP (Cross-Origin-Opener-Policy)** governs relationships between top-level windows, browsing context groups, and `window.opener`.
- **COEP (Cross-Origin-Embedder-Policy)** governs loading/embedding conditions for resources from other origins.

For a document to become cross-origin isolated, it also requires a **secure context** and conditions involving browser support, embedding hierarchy, and potentially Permissions-Policy. Therefore:

```javascript
console.log("Secure context:", window.isSecureContext);
console.log("Cross-origin isolated:", window.crossOriginIsolated);
```

Observing `crossOriginIsolated === true` in an appropriate context is a useful signal; `false` **does not automatically prove** the COEP header is missing. Inspect COOP, COEP, ancestors/frames, browser support, and environment conditions.

### Why Not Enable COOP/COEP System-Wide Immediately?

COOP `same-origin` can affect OAuth/payment popups relying on `window.opener`. COEP `require-corp` can break analytics scripts, CDN images, stylesheets, or cross-origin widgets. Enabling both site-wide at once can disrupt features unrelated to high-performance simulations.

**Scoped design:** prefer using a dedicated route or sub-application for features requiring isolation, expanding only after inventorying resources and popup flows.

## 8. Relationship with CSP, CORS, and Iframe Policies

| Mechanism | Whose response carries it? | Core question |
| --- | --- | --- |
| `Cross-Origin-Embedder-Policy` | Page/document requesting resources | Under what conditions may this page embed cross-origin resources? |
| `Cross-Origin-Resource-Policy` | Server serving subresources | Does this resource permit cross-origin use in applicable CORP contexts? |
| `Cross-Origin-Opener-Policy` | Top-level document | Does the document share window/opener relationships with other top-level documents? |
| `Access-Control-Allow-Origin` | Resource/API response in CORS scenarios | Is the `cors` request's origin allowed to access the response? |
| CSP `script-src`/`img-src`/`connect-src` | Page initiating resource loads | Which script/image/connection sources are permitted? |
| CSP `frame-src` | Parent page creating iframes | Which sources may the parent load iframes from? |
| CSP `frame-ancestors` and XFO | Embedded child page | Who is allowed to embed this document? |
| `Permissions-Policy` | Document and inherited policy | Which browser features may the document/frame use? |

**Policies apply cumulatively without canceling each other out.** For example:

```http
Content-Security-Policy: img-src 'self' https://assets.partner.example
Cross-Origin-Embedder-Policy: require-corp
```

`img-src` allows image sources from the CDN, yet COEP can still block a `no-cors` image if that resource lacks CORP opt-in. Conversely, a CDN emitting `CORP: cross-origin` cannot force a page with `img-src 'self'` to allow loading images from that CDN.

Similarly, `fetch("https://api.partner.example/data")` may need **CSP `connect-src`**, **CORS**, and **authorization**. COEP neither grants response readability nor bypasses CSRF.

## 9. Choosing Configuration by Resource Type

Before setting COEP `require-corp`, inventory **all resources loaded by the feature** and record how each request is made.

| Resource | Example request | When page enables `require-corp` |
| --- | --- | --- |
| Same-origin image | `<img src="/assets/a.png">` | Needs no cross-origin CORP opt-in since it is same-origin; CSP must still permit it. |
| Cross-origin public CDN image | `<img src="https://cdn.example.net/a.png">` | Typically needs matching CORP from CDN or switching to CORS mode with valid CORS. |
| Cross-origin classic script | `<script src="https://cdn.example.net/app.js">` | Check default `no-cors` and CORP; or `crossorigin` + valid CORS. |
| Cross-origin module script | `<script type="module" src="...">` | Typically follows module CORS rules; check `Access-Control-Allow-Origin` and import graph. |
| Cross-origin web font | `@font-face` from CDN | Fonts typically use CORS; inspect stylesheets, CORS, and font assets. |
| API via `fetch` | `fetch("https://api.example.net/data")` | Check CSP `connect-src` and CORS; CORP cannot replace CORS. |
| Worker | `new Worker("/worker.js")` | Check script, CSP `worker-src`, applicable COEP/COOP constraints, and browser environment. |
| External service iframe | `<iframe src="https://widget.example.net">` | Beyond COEP, check parent's CSP `frame-src`, child's CSP `frame-ancestors`/XFO, and child's embedder policy rules. |

**The table is an analytical guide, not a blanket rule that "every resource just needs CORP".** Request types with distinct semantics must be tested in target browsers. A dependency may fetch additional URLs after the main script runs; observe the **entire Network log**, not just initial HTML.

### Why Classify Public vs. Private Assets?

If `assets.partner.example` serves public images, `Cross-Origin-Resource-Policy: cross-origin` may fit. But if the same host also serves session-cookie-authenticated documents, applying that header globally across all responses exceeds what a public image needs.

Separate public and private paths, apply headers according to asset tier, maintain backend authorization, and analyze cache/CDN effects.

## 10. Spring Security Servlet: Setting COEP on a Specific URL Group

Spring Security Servlet uses `HttpSecurity` and `SecurityFilterChain`. To keep examples clear across versions that may vary in dedicated DSL methods, we use `StaticHeadersWriter` to emit fixed HTTP headers.

### 10.1. Configuring a Chain for the Area Needing Isolation

Suppose only `/isolated/**` requires COEP; the rest has its own popup/CDN needs and does not yet enable COEP.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class IsolationSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain isolatedPages(HttpSecurity http) throws Exception {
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
    SecurityFilterChain remainingPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }
}
```

In this example:

1. `securityMatcher("/isolated/**")` **selects the chain emitting COOP/COEP**; `@Order(1)` ensures this chain is evaluated before the remaining chain.
2. `remainingPages` does not emit COEP `require-corp`, while still preserving Spring Security's default HTTP security headers when enabled.
3. `authenticated()` only illustrates access control. Real projects require proper login, authorization, tenant data controls, and CSRF.
4. **Do not set `headers(headers -> headers.disable())` to fix image/script errors**: that disables other security headers on the chain.
5. If COOP, COEP, or CSP is already added at a gateway, standardize on **one responsible layer**; never emit multiple conflicting policies expecting the browser to merge them permissively.

### 10.2. Do Not Confuse Headers on the Document with Headers on the Resource Server

Suppose `/isolated/demo` loads `https://assets.partner.example/chart.png`. Configuring COEP on the **document application** may not be enough:

```http
Cross-Origin-Embedder-Policy: require-corp
```

The server **serving the image** is the one that must emit the following if the image is loaded cross-origin via `no-cors`:

```http
Cross-Origin-Resource-Policy: cross-origin
```

**Do not add the CDN's CORP header to `/isolated/demo`'s response thinking the external image has opted in.** The CORP header must appear on the **image response**, not merely the HTML response requesting the image.

If you do not control the CDN, consider `crossorigin="anonymous"` on supporting assets and asking the provider to enable CORS, or hosting the assets same-origin after reviewing licensing, security, caching, and operations.

### 10.3. If `credentialless` Is Truly Needed

Change the value **only on the designated chain**:

```java
.addHeaderWriter(new StaticHeadersWriter(
    "Cross-Origin-Embedder-Policy", "credentialless"))
```

This is an excerpt inside `headers(...)`, not a standalone Java program. When using `credentialless`, check whether cross-origin `no-cors` requests depend on cookies, authorization, or personalized content. Test on the supported browser matrix; if a browser does not support this value, do not claim the document achieves isolation.

## 11. Spring Security Reactive / WebFlux

In **WebFlux**, HTTP response headers carry the same meaning as in Servlet. The difference lies in `ServerHttpSecurity`, `SecurityWebFilterChain`, and Reactive header writers.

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
public class ReactiveIsolationSecurityConfig {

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
    SecurityWebFilterChain remainingPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
```

`PathPatternParserServerWebExchangeMatcher` selects requests belonging to `/isolated/**`; the default chain covers the rest. In real deployments, audit **HTML routes needing isolation**: too broad a matcher can accidentally break unready widgets, while too narrow a matcher leaves target documents unprotected.

The header writer classes illustrate writing headers directly. When your Spring Security version provides a dedicated COOP/COEP DSL, you may use that DSL **if supported by that version**; do not configure multiple parallel writers emitting the same header without verifying the final HTTP response.

### Keep Other Controls Independent

COEP does not:

- Automatically authorize users to load `/isolated/**`.
- Automatically block unauthorized POSTs or replace CSRF tokens.
- Automatically restrict CSP `connect-src` or `script-src`.
- Automatically grant camera/microphone rights from Permissions-Policy.
- Automatically guarantee CDN contents are trustworthy or free of XSS.

Therefore, maintain authentication, authorization, CSRF, session cookies, HTTP firewall, and CSP matching business needs. The chain examples above focus solely on **COEP/COOP** and are not a complete production security configuration.

## 12. Two-Origin Practice: Is the Image Blocked or Loaded?

Practice on servers you control:

- **HTML page** at `http://localhost:8080/isolated/demo`.
- **Public image from cross-origin server** at `http://localhost:9090/public/chart.png`.

Two distinct ports make the two URLs **cross-origin**. Using `localhost` for a lab is convenient, but production should use HTTPS and test with real hostnames.

### 12.1. HTML Page

Demo page from port 8080:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>COEP resource loading lab</title>
</head>
<body>
  <h1>Testing Cross-Origin Images</h1>
  <p>This image uses a typical no-cors request:</p>
  <img
    id="plainImage"
    src="http://localhost:9090/public/chart.png"
    alt="Public chart"
    width="480">

  <p>This image requests CORS:</p>
  <img
    id="corsImage"
    src="http://localhost:9090/public/chart.png"
    crossorigin="anonymous"
    alt="Chart via CORS"
    width="480">

  <script>
    for (const id of ["plainImage", "corsImage"]) {
      const image = document.getElementById(id);
      image.addEventListener("load", () =>
        console.log(id + ": loaded"));
      image.addEventListener("error", () =>
        console.log(id + ": blocked or load error"));
    }
  </script>
</body>
</html>
```

On the **8080 page** response, set:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

On the **9090 image** response, run three independent trials keeping the URL and valid image content unchanged:

**Trial A — return only the image, no CORP/CORS:**

```http
HTTP/1.1 200 OK
Content-Type: image/png
```

Expectation: `plainImage` loaded via `no-cors` is blocked by COEP; `corsImage` also fails to load because the server has not enabled CORS.

**Trial B — add CORP to the image:**

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: cross-origin
```

Expectation: `plainImage` can display thanks to CORP; `corsImage` still requires **successful CORS** because its request was switched to `cors`.

**Trial C — replace with CORS on the image (no CORP):**

```http
HTTP/1.1 200 OK
Content-Type: image/png
Access-Control-Allow-Origin: http://localhost:8080
```

Expectation: `corsImage` can display if CORS matches; `plainImage` can still be blocked when using `no-cors` because ACAO **does not automatically change request mode** and does not replace CORP.

**Note:** if server 9090 emits both valid CORP and CORS, both loading approaches can succeed. Do not conclude from a `200` request alone; verify `load`/`error` events, rendered images, and Console output.

### 12.2. Testing `credentialless`

Change the **8080 page** response to:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
```

In supporting browsers, a public cross-origin `no-cors` image **can load even when server 9090 omits CORP**, because the request sends no credentials. However, `corsImage` must still satisfy CORS rules; if image 9090 requires a session cookie to serve content, the credentialless request may receive an error image or a different response.

### 12.3. Outcome Matrix by Policy

| COEP on 8080 | Image on 9090 | `no-cors` request | `cors` request with `crossorigin` |
| --- | --- | --- | --- |
| `require-corp` | No CORP, no CORS | Blocked | Blocked due to CORS |
| `require-corp` | `CORP: cross-origin` | Can load | Still needs CORS; CORP alone is insufficient |
| `require-corp` | ACAO for 8080, no CORP | Still blocked by COEP | Can load |
| `credentialless` | No CORP, no CORS, public resource | Can load without credentials in supporting browsers | Still needs CORS |
| `unsafe-none` | No CORP, no CORS | Typically loads like a normal image | Still needs CORS |

This is an **expected matrix** for the two described image elements, not an assertion that every resource type or every browser behaves identically. Verify with DevTools in target browser versions.

## 13. Testing HTTP Headers with MockMvc and WebTestClient

Spring Security HTTP tests prove that the application **emits the right headers per endpoint**. These tests **do not simulate browser COEP enforcement**, because they do not evaluate cross-origin image loads or browsing contexts.

### 13.1. Servlet — MockMvc

Assume handlers `/isolated/demo` and `/courses/42` return `200 OK` for user `learner`:

```java
mockMvc.perform(get("/isolated/demo").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"));

mockMvc.perform(get("/courses/42").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));
```

This is an **illustrative test body**; it requires a `MockMvc` fixture, controllers, `spring-security-test`, and static imports `get`, `user`, `status`, and `header`. Asserting the **absence of COEP** on regular routes only holds if the app design itself adds no header elsewhere; if COEP is injected at a gateway, MockMvc tests cannot observe that layer.

### 13.2. Reactive — WebTestClient

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/isolated/demo")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/courses/42")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist(
        "Cross-Origin-Embedder-Policy");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. For public routes, adjust security and fixtures to match real requirements. Tests must assert on the **intended HTML document response**, not confuse a login redirect with the page requiring isolation.

### 13.3. Inspecting the Image Server

For a CDN you own, check CORP/CORS directly on the **image response**:

```bash
curl -i http://localhost:8080/isolated/demo
curl -i http://localhost:9090/public/chart.png
```

`curl` shows headers and status from each server; it **does not simulate browser image loading** or construct `cors`/`no-cors` requests. Never claim a resource passes COEP based solely on `curl` output.

## 14. DevTools and Browser Testing: Finding the Exact Root Cause

During a browser test session with `COEP: require-corp`:

1. **Network → Document:** select `/isolated/demo`'s response; confirm `Cross-Origin-Embedder-Policy` and `Cross-Origin-Opener-Policy`.
2. **Network → Resource:** select the failing image/script/font request; verify the actual URL, status, `Cross-Origin-Resource-Policy`/`Access-Control-Allow-Origin` response headers, and request mode if displayed by DevTools.
3. **Console:** read block messages citing COEP/CORP or CORS. Distinguish CSP `img-src`, `script-src`, `connect-src`, MIME, or mixed-content errors.
4. **Positive check:** a same-origin image or cross-origin image with proper opt-in must succeed, avoiding cases where every resource fails and a block test passes vacuously.
5. **Negative check:** a cross-origin `no-cors` image lacking CORP must not render under `require-corp`.
6. **Test `credentialless` separately:** verify whether requests needing cookies/credentials are affected; do not use real sensitive data.
7. **Through proxy/CDN:** compare live responses after caching, redirects, and added headers; run across browsers within the product's support matrix.

If the goal is cross-origin isolation:

```javascript
console.table({
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated
});
```

**Do not diagnose from a single flag.** COOP might be wrong, the document might be embedded inside an incompatible ancestor page, COEP might be unsupported by the browser, or other conditions might fail. Review all policies and blocked requests together.

### Playwright E2E Testing Suggestion

With both lab servers running and a valid image served, you can verify image loading. The TypeScript sample below focuses on **visual rendering signals** and does not replace HTTP/CORS tests:

```typescript
import { test, expect } from "@playwright/test";

test("COEP allows loading image when CORP is satisfied", async ({ page }) => {
  await page.goto("http://localhost:8080/isolated/demo");

  const image = page.locator("#plainImage");
  await expect(image).toBeVisible();
  await expect.poll(async () => image.evaluate(
    element => element instanceof HTMLImageElement &&
               element.complete && element.naturalWidth > 0
  )).toBe(true);
});
```

The test is valid only when server `9090` actually emits `CORP: cross-origin` in this scenario. For a blocking test, check `naturalWidth === 0` combined with **response header assertions** and Console errors; checking `naturalWidth === 0` alone means a 404 or wrong URL could cause a "block" test to pass falsely.

## 15. Report-Only, Rollout Strategy, and Rollback

For large applications, turning on `require-corp` site-wide immediately can disrupt CDN images, analytics, fonts, SDKs, or workers. Roll out in **phases**.

Some browsers support a header of the form:

```http
Cross-Origin-Embedder-Policy-Report-Only: require-corp
```

This is a **monitoring policy**, not enforced COEP equivalent to `Cross-Origin-Embedder-Policy: require-corp`. **Collecting violation reports** also depends on browser support and Reporting API/endpoint configuration; adding a Report-Only header alone neither creates a dashboard nor guarantees reports arrive.

Recommended process:

1. **Inventory:** list CDN origins, APIs, fonts, workers, iframes, and popups used by the area enabling COEP.
2. **Scope narrowly:** pick routes or sub-apps with a genuine need for cross-origin isolation; avoid impacting unrelated login, payment, or admin pages.
3. **Observe:** test COEP Report-Only and inspect DevTools/appropriate telemetry before enforcing, if supported by browsers.
4. **Normalize resources:** serve same-origin where feasible; add CORP for public no-cors assets you manage; or switch to CORS mode with an origin allowlist.
5. **Enable enforced in staging:** test `require-corp` across user flows and the asset graph, including redirects/404s and target browser versions.
6. **Evaluate `credentialless` separately:** when clearly justified, check impact on cookies, personalized content, and browser support.
7. **Roll out gradually:** monitor resource errors and `SharedArrayBuffer`/isolation-dependent features; prepare to revert to the prior policy **on that specific route** if criteria are missed.
8. **Review continuously:** whenever adding new CDNs/widgets, require re-evaluating COEP/CORP/CORS/CSP in integration reviews.

**Never roll back by disabling all security headers.** If COEP must be paused in a pilot area, adjust only the scoped COEP header while preserving authentication, CSRF, CSP, COOP/XFO, and all other designed protections.

## 16. Diagnosing Common Deployment Errors

### "CDN returns HTTP 200, yet images still fail to appear"

Check `COEP: require-corp` on the page **requesting the image**, the image request's mode, and `Cross-Origin-Resource-Policy` on the **image response**. If the image uses `no-cors` without a permitting CORP, the browser can refuse to use it. Do not add `CORP: cross-origin` to the HTML thinking it fixes the image.

### "Added Access-Control-Allow-Origin, yet the script is still blocked"

For a classic script without `crossorigin`, the browser may load it in `no-cors` mode. ACAO alone does not switch modes; you need matching CORP on the script response **or** switching the script to CORS mode with `crossorigin="anonymous"` and allowing CORS on the target server. Also verify CSP `script-src` and subsequent imports.

### "Switched to credentialless and account-specific images broke"

`credentialless` can strip credentials on cross-origin `no-cors` requests; cookie-authenticated images/APIs may return fallback content, 401 errors, or unexpected images. Avoid `credentialless` without evaluating personalized resources; consider same-origin hosting, controlled CORS, and exact authorization.

### "crossOriginIsolated remains false even after adding COEP"

Cross-origin isolation typically also requires **`COOP: same-origin`**, a secure context, browser support, and related conditions. Verify the top-level document response, frames/ancestors, that COEP is enforced rather than Report-Only, and other interacting policies. A single COEP header does not guarantee `crossOriginIsolated`.

### "Login popup stopped working after enabling isolation"

This may be an **effect of COOP `same-origin`** rather than COEP alone. COOP can sever `window.opener` for cross-origin popups. Inspect the OAuth/SSO flow, `state`/PKCE, and callback channel; consider changing the communication flow or choosing an appropriate COOP/COEP scope instead of opening `unsafe-none` site-wide.

### "Iframe is blocked even though a resource already has CORP"

An iframe is a **document with many policies of its own**, not merely a public image. Check the parent's CSP `frame-src`, the child's CSP `frame-ancestors`/XFO, the child document's COEP header, ancestors, sandboxing, and authentication. CORP on an image inside an iframe does not authorize rendering the iframe itself.

### "Spring Security tests pass, yet production still fails"

A proxy/CDN might inject COEP globally, overwrite COOP, change CORP on static assets, or serve responses outside the security chain. Inspect **final responses of both pages and assets**, including redirects, caches, and per-hostname behavior. Never infer production policy solely from MockMvc/WebTestClient results.

### "Page does not enable COEP, yet scripts are still blocked by CSP"

`COEP: unsafe-none` does not disable `script-src`, CORS, or other controls. Check CSP directives, request mode, MIME types, and response payloads. Fix the actual cause rather than turning off protections wholesale.

## 17. Self-Assessment Exercises

**Exercise A — CORS and CORP.** A page at `https://learn.example.com` enables `COEP: require-corp`. A public image at `https://cdn.example.net/a.png` emits no CORP but includes `Access-Control-Allow-Origin: https://learn.example.com`. Predict the difference between `<img src="...">` and `<img src="..." crossorigin="anonymous">`.

**Exercise B — Avoiding loosening the whole CDN.** A CDN server hosts both public images and private cookie-authenticated documents. Only public images need to render in a COEP-enabled page. Propose how to scope CORP and how to verify private documents are not overexposed.

**Exercise C — Credentialless.** A page enables `COEP: credentialless`; public CDN cross-origin `no-cors` images load, yet the user's profile picture fails. Explain why and propose two ways to avoid relying on credentials in `no-cors`.

**Exercise D — Cross-origin isolation.** A page returns `COEP: require-corp` without COOP, and `window.crossOriginIsolated` is `false`. What conditions should be checked next? Why can't fixing CORS on a single image replace full COOP configuration?

**Exercise E — Spring Security scoping.** Only `/isolated/**` needs COOP/COEP while `/billing/**` uses payment popups. Design two Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain` beans, and describe HTTP and browser tests ensuring billing's policy is not accidentally altered.

**Exercise F — Multiple policy sources.** Spring Security returns `COEP: require-corp` for a document, yet a reverse proxy replaces the header with `unsafe-none`. MockMvc passes while browsers still load every image. Where would you look for the discrepancy and how would you confirm it?

**Answer hints:** A — `no-cors` lacking CORP may be blocked, while `cors` with valid ACAO can load; B — configure only genuinely shared public assets, keeping private resources behind authorization and narrow CORP; C — `credentialless` omits cookies on cross-origin `no-cors` requests, so move same-origin or use controlled CORS where appropriate; D — `COOP: same-origin`, secure context, browser/frame/permissions conditions; E — `/isolated/**` chain with `COOP: same-origin` and `COEP: require-corp`, remaining chain avoiding unintended COEP; F — inspect final responses through gateway/CDN via DevTools and live requests.

## 18. Summary and Reference Materials

**`Cross-Origin-Embedder-Policy` is a policy on the side of the document loading/embedding resources.** With `require-corp`, cross-origin resources loaded via `no-cors` generally need resource-server permission via CORP; resources loaded via `cors` need successful CORS. `credentialless` is an alternative permitting certain `no-cors` cross-origin resources without credentials, though it can break cookie-dependent assets. `unsafe-none` imposes no similar COEP requirement.

To achieve **cross-origin isolation** in supporting browsers, COEP typically must work together with **`Cross-Origin-Opener-Policy: same-origin`**, a secure context, and related requirements. **COEP does not replace CSP, CORS, CORP, XFO, Permissions-Policy, CSRF, or authentication/authorization.** In Spring Security Servlet and Reactive, apply COEP to the **exact group of documents needing the capability**, inventory the full resource graph, verify both **page responses** and **resource responses**, and combine header tests with real browser testing.

References to consult before going to production:

- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): values, cross-origin resources, and isolation purpose.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): CORP on resource responses and sharing scopes.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): window relationships and COOP.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS and request modes.
- [MDN — Cross-origin isolation](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): requirements and observing `crossOriginIsolated`.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring headers in Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding configuration for WebFlux.
