# img-src, font-src, and Third-Party Resources

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Problem: Images and Fonts Often Live Separately from HTML

An order management application runs at `https://app.example.com`. HTML and JavaScript are served by the application itself, while product images live at `https://images.example.net`, brand fonts live at `https://fonts.example.net`, and a UI library's stylesheet loads from `https://styles.example.net`.

The team enables CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'
~~~

After deployment, internal scripts still run, yet product images disappear, font icons turn into boxes, and some UI components fall back to system fonts. This is not necessarily a server, URL, or network failure: the browser may be enforcing **Content Security Policy (CSP)** and blocking unauthorized sources.

Two core directives here are:

- **`img-src`:** restricts image resource sources in CSP image-checking contexts, such as `<img>` elements or CSS background images.
- **`font-src`:** restricts font file sources loaded by the browser, typically via `@font-face` in CSS.

For third-party resources, a page also needs to permit **each loading step**: external stylesheets are governed by `style-src`, fonts referenced by those stylesheets by `font-src`, and images in CSS by `img-src`. Allowing only the CSS domain does not mean every font or image it pulls in is allowed.

**Expected outcomes:** learners can design image/font allowlists based on real sources; explain `default-src` fallback; handle `data:`/`blob:` images and cross-origin fonts; distinguish CSP from CORS; configure Spring Security Servlet/WebFlux; and test and diagnose frontend issues with CDNs.

## 2. Reading a Policy with img-src and font-src

Suppose a document receives the following header:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' https://styles.example.net; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

Let's break down each group:

| Directive | Primary Scope in Example | Allowed Sources |
|---|---|---|
| `default-src 'none'` | Fallback value for fetch directives lacking specialized directives | No sources |
| `script-src 'self'` | JavaScript within script directive scope | Same origin |
| `style-src 'self' https://styles.example.net` | CSS/stylesheets | Same origin and stylesheet CDN |
| `img-src 'self' https://images.example.net` | Images loaded within CSP scope | Same origin and image CDN |
| `font-src 'self' https://fonts.example.net` | Webfonts loaded | Same origin and font CDN |
| `connect-src 'self' https://api.example.net` | JS connections such as fetch/XHR | Same origin and API |
| `object-src 'none'` | Object/embed | No sources |
| `base-uri 'self'` | Base URL declared by `<base>` tags | Same origin |
| `form-action 'self'` | Form submission targets | Same origin |
| `frame-ancestors 'none'` | Origins allowed to embed the current page | No origins |

`'self'` essentially refers to the document's origin (scheme, host, and port per CSP source-matching rules), **not all subdomains**. For instance, `https://images.example.net` is not automatically part of `'self'` for `https://app.example.com`.

This is an illustrative policy: systems with video, iframes, workers, manifests, inline scripts/styles, analytics, or other sources must inventory them and add matching directives. Do not copy a policy verbatim into production without verifying application requirements.

## 3. Fallback of img-src and font-src to default-src

Both `img-src` and `font-src` are **fetch directives** that fall back to `default-src` when omitted. However, once an explicit directive is declared, `default-src`'s sources **are not automatically appended** to that list.

### 3.1. Omitting img-src

~~~http
Content-Security-Policy: default-src 'self'
~~~

In this policy, same-origin images are allowed via fallback; images at `https://images.example.net` can be blocked.

If you change it to:

~~~http
Content-Security-Policy: default-src 'self'; img-src https://images.example.net
~~~

then same-origin images **can be blocked**, because `img-src` now lists only the image CDN. To allow both:

~~~http
Content-Security-Policy: default-src 'self'; img-src 'self' https://images.example.net
~~~

### 3.2. Omitting font-src

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'
~~~

Here, same-origin CSS can load, yet external font files are not permitted merely because `style-src 'self'` is present. `font-src` is absent, so font sources fall back to `default-src 'none'`.

If you add:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'; font-src 'self' https://fonts.example.net
~~~

then fonts at the same origin or the font CDN are permitted under CSP. Naturally, the browser still must fetch real assets and may also apply CORS for cross-origin webfonts.

### 3.3. Prediction Matrix

Assuming page `https://app.example.com`:

| CSP | `/images/logo.png` | `https://images.example.net/p.png` | `/fonts/site.woff2` | `https://fonts.example.net/site.woff2` |
|---|---|---|---|---|
| `default-src 'self'` | Allowed | Blocked | Allowed | Blocked |
| `default-src 'none'` | Blocked | Blocked | Blocked | Blocked |
| `default-src 'none'; img-src 'self' https://images.example.net` | Allowed | Allowed | Blocked | Blocked |
| `default-src 'none'; font-src 'self' https://fonts.example.net` | Blocked | Blocked | Allowed | Allowed |
| `default-src 'none'; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net` | Allowed | Allowed | Allowed | Allowed |

"Allowed" means **not refused by that CSP policy**—it does not mean the resource exists, the file is valid, or all browser checks succeed. If the response also carries an enforcing CSP from a proxy/CDN, **every** relevant policy must be satisfied.

## 4. Where Does img-src Control Images?

Common scenarios:

~~~html
<!-- Content images -->
<img src="/images/logo.png" alt="Logo">
<img src="https://images.example.net/products/42.webp" alt="Product">

<!-- Responsive image: browser selects one candidate -->
<picture>
  <source media="(min-width: 800px)"
          srcset="https://images.example.net/hero-large.webp">
  <img src="/images/hero-small.webp" alt="Introduction">
</picture>

<!-- Some cases also have icons in head -->
<link rel="icon" href="/images/favicon.png">
~~~

In image contexts governed by CSP, `img-src` controls which image sources the browser may load. With `srcset` or `<picture>`, the browser can pick a different URL depending on viewport width, pixel density, and supported formats. Test **all candidates that may actually be selected**, rather than reading just one `src` attribute in HTML.

### 4.1. Background Images in CSS

~~~css
.product-card {
  background-image: url("https://images.example.net/patterns/bg.webp");
}
~~~

If the stylesheet containing this rule loads successfully, the browser also initiates an image request. That image request must be allowed by `img-src`. Thus:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'; img-src 'self' https://images.example.net
~~~

permits same-origin CSS and CDN background images under CSP. With only `style-src 'self'` and an unsuitable `img-src`, the background may still fail to appear.

**Distinction:** `style-src` governs stylesheets and style content; `img-src` governs image requests initiated by stylesheets or HTML. Never broaden `style-src` to fix a block occurring in `img-src`.

### 4.2. SVG, Icons, and Animated Images

An SVG file loaded via `<img src="/icons/mark.svg">` typically goes through the browser's image-handling pipeline, so its source is governed by `img-src`. However, SVG can also be used as a standalone document or embedded via `<object>` or `<iframe>`, where applied policies differ from SVG used as an image.

Do not claim "every SVG is harmless" merely because `img-src` allows it. Examine how files are served, content types, policies, and whether users can upload SVGs. CSP does not replace MIME type checking, safe upload handling, or defenses against active content.

For favicons and icons fetched automatically by the browser or manifests, CSP enforcement can vary across contexts and browsers. Test on target browsers; never rely on `img-src` as the sole defense for every icon-loading path.

## 5. data: and blob: in img-src

Not every image comes from an `https://...` URL. Applications can construct images in the browser:

~~~html
<!-- data URL: example illustrating format -->
<img alt="Color dot"
     src="data:image/png;base64,BASE64_PNG_PLACEHOLDER">
~~~

Or use `Blob` and object URLs:

~~~javascript
const bytes = new Uint8Array([/* valid image bytes */]);
const blob = new Blob([bytes], { type: "image/png" });
const url = URL.createObjectURL(blob);

const image = document.getElementById("preview");
image.src = url;

// Only revoke the object URL once it is definitely no longer needed.
image.addEventListener("load", () => {
  URL.revokeObjectURL(url);
}, { once: true });
~~~

These two schemes differ:

- `data:` embeds the data directly inside the URL rather than making a request to a standard HTTPS origin.
- `blob:` references a Blob resource via a browser-generated object URL; it has its own origin and lifecycle mechanics.

With CSP:

~~~http
Content-Security-Policy: img-src 'self' https://images.example.net
~~~

`data:` or `blob:` URLs are not automatically allowed just because `'self'` is listed. If the application has a genuine need:

~~~http
Content-Security-Policy: img-src 'self' https://images.example.net data: blob:
~~~

This allows those two image source types under CSP, yet **should not be added by default if unused**. In particular, never loosen `script-src` with `data:` or `'unsafe-inline'` just because a tiny icon needed `data:`. Resource groups are configured independently and carry distinct risks.

### When to Consider data:/blob:?

| Need | Preferred Approach |
|---|---|
| Static logos, avatars, icons | Same-origin files or controlled image CDN |
| Image preview freshly selected by user | `blob:` can work; manage object URLs and validate file types |
| Tiny images inlined into HTML/CSS by build tools | May need `data:` in `img-src` after auditing |
| Image data entered from arbitrary user-supplied URLs | Never auto-add arbitrary hosts to CSP; handle image URLs/sources with dedicated controls |

An illustrative empty `Blob` or one lacking valid PNG bytes will **not** render an image even if CSP allows `blob:`. CSP is only one check—it does not turn arbitrary bytes into a valid image file.

## 6. font-src and @font-face: CSS Loads, Yet Fonts Can Be Blocked

Webfonts declared in CSS:

~~~css
@font-face {
  font-family: "Company Sans";
  src: url("https://fonts.example.net/company-sans.woff2") format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}

body {
  font-family: "Company Sans", system-ui, sans-serif;
}
~~~

For the browser to use the webfont:

1. The document must load or receive CSS per `style-src`/applicable style directives.
2. The browser parses `@font-face` and initiates a request to the font URL.
3. The font request must satisfy `font-src` or fallback `default-src`.
4. For **cross-origin** fonts, browsers typically enforce CORS; the font server must return valid CORS headers.
5. The font file must exist, have a valid format, and contain usable data.

A policy covering both groups:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self' https://styles.example.net; font-src 'self' https://fonts.example.net
~~~

If you add the CDN only to `style-src` and omit `font-src`, the browser can still reject the `.woff2` file. If stylesheets reside at `styles.example.net` while fonts reside at `fonts.example.net`, those are **two distinct source expressions** and cannot be inferred from each other.

### 6.1. HTML Example Using a CDN Stylesheet

~~~html
<head>
  <link rel="stylesheet"
        href="https://styles.example.net/brand.css">
</head>
<body>
  <h1>Order Management</h1>
</body>
~~~

Suppose `brand.css` contains `@font-face` pointing to `fonts.example.net`. The browser needs both allowed:

~~~http
style-src 'self' https://styles.example.net
font-src 'self' https://fonts.example.net
~~~

These two lines are **illustrative directive fragments**, not two separate HTTP headers. In real configuration, combine them into one CSP value separated by `;`.

### 6.2. Local Fonts and Fallback Fonts

A file at `/fonts/company.woff2` is same-origin if the application actually serves that file:

~~~css
@font-face {
  font-family: "Company Sans";
  src: url("/fonts/company.woff2") format("woff2");
  font-display: swap;
}
~~~

With `font-src 'self'`, the same-origin font source is permitted under CSP. Yet failure to load the font can still cause the browser to use a fallback font. Learners must distinguish **rejected by CSP** from **blocked by CORS**, HTTP 404, mismatched MIME types, corrupted files, or fonts lacking needed glyphs.

`font-display: swap` is a CSS display setting to avoid hiding text too long—it is **not a CSP directive** and grants no network permissions.

## 7. Font CDNs and CORS: Two Independent Checks

A common misconception: adding the font domain to `font-src` guarantees all cross-origin webfont errors disappear.

Example:

~~~http
Content-Security-Policy: font-src 'self' https://fonts.example.net
~~~

This header only states that **the document permits the font source** under CSP. When a font at `https://fonts.example.net` is loaded by a document at `https://app.example.com`, the browser also enforces **CORS** for cross-origin fonts. The font server must satisfy CORS; a simple example allowing one specific frontend:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

Depending on whether the request carries credentials and how the CDN is configured, the CORS response must match the request mode. For public fonts without credentials, providers may send `Access-Control-Allow-Origin: *`; that is the **font server's** CORS configuration, and does not mean the page's CSP should open `font-src *`.

| Status | Page's `font-src` | Font Server's CORS | Possible Outcome |
|---|---|---|---|
| CDN not allowed | Blocks | Any | Font refused by CSP |
| CDN allowed, CORS mismatch | Allows | Blocks | Browser cannot use cross-origin font |
| CDN allowed, CORS valid | Allows | Allows | Font loads and renders if file is valid |
| CDN allowed, CDN returns 404 | Allows | May match | Font still missing |

### 7.1. Font Preloading and crossorigin

An application can preload font files to improve performance:

~~~html
<link rel="preload"
      href="https://fonts.example.net/company-sans.woff2"
      as="font"
      type="font/woff2"
      crossorigin>
~~~

For preloading cross-origin fonts, `crossorigin` sets the matching request mode; omitting or misconfiguring it can trigger duplicate downloads, CORS errors, or failure to reuse the preloaded asset. Even with preload, the browser still checks CSP `font-src` and other conditions. Preload only fonts actually used; avoid preloading an entire font family unnecessarily.

### 7.2. Never Fix CORS Errors by Turning Off CSP

If Console reports `Refused to load the font ... because it violates ... font-src`, update the **HTML page's** CSP policy after verifying the font source.

If Console reports the font was blocked by **CORS policy**, check CORS headers on the CDN's font response, request origin, credentials, and caching. Adding `font-src *` cannot make a font server emit valid CORS headers.

## 8. Cross-Origin Images, CORS, and Canvas: Displaying Does Not Mean Reading Pixels

An image from a CDN can display:

~~~html
<img id="productImage"
     src="https://images.example.net/products/42.png"
     alt="Product">
~~~

If `img-src` permits the CDN, the browser can display the image **without requiring CORS for basic image rendering**. However, if JavaScript tries drawing that image onto a canvas and reading pixels:

~~~javascript
const image = document.getElementById("productImage");
const canvas = document.createElement("canvas");
const context = canvas.getContext("2d");

context.drawImage(image, 0, 0);
const pixels = context.getImageData(0, 0, 1, 1);
console.log(pixels.data);
~~~

the canvas can be marked *tainted* because the cross-origin image was not loaded using CORS. Then `getImageData(...)`, `toDataURL()`, or pixel exports can throw `SecurityError`, **even though the image rendered visibly**. This is a canvas origin restriction, not an `img-src` failure.

If pixel processing from a cross-origin CDN is genuinely required, load the image with CORS:

~~~javascript
const image = new Image();
image.crossOrigin = "anonymous"; // Set BEFORE starting to load src.
image.src = "https://images.example.net/products/42.png";

image.addEventListener("load", () => {
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const context = canvas.getContext("2d");
  context.drawImage(image, 0, 0);

  // Pixel reads succeed only if CORS and other conditions permit.
  console.log(context.getImageData(0, 0, 1, 1).data);
});
~~~

The image CDN must return an `Access-Control-Allow-Origin` header matching the page. Setting `crossOrigin` on the client when the server does not allow CORS can cause **the CORS image load itself to fail** rather than fixing the issue. CSP `img-src` must still allow the image source.

**Do not confuse `connect-src` with `img-src`:** images loaded via `new Image()` or `<img>` remain in the image group; by contrast, if the app fetches an image via `fetch(...)` and converts it to a Blob, the `fetch` request falls under `connect-src`, and assigning the Blob URL to an image may require `blob:` in `img-src`.

## 9. Third-Party Service Resources: Inventory by Loading Chain

A single CDN may serve multiple resource types, yet CSP distinguishes by **request type**, not simply by provider name. Hypothetical example:

| UI Requirement | Actual Endpoint | Directive to Check |
|---|---|---|
| UI library CSS | `https://styles.example.net/ui.css` | `style-src` |
| Webfont used by UI CSS | `https://fonts.example.net/ui.woff2` | `font-src` |
| Product images | `https://images.example.net/p/42.webp` | `img-src` |
| CSS background images | `https://images.example.net/bg.webp` | `img-src` |
| Widget JavaScript | `https://scripts.example.net/widget.js` | `script-src` |
| Product data API | `https://api.example.net/products` | `connect-src` |
| Support iframe | `https://help.example.net/embed` | `frame-src` |
| Data submitted via HTML form | `https://pay.example.net/checkout` | `form-action` |

To design an accurate policy, **follow the actual resource-loading chain**: HTML → CSS → `@font-face`/`url(...)`; HTML → JS → fetch/WebSocket; HTML → picture/srcset. Allowing an initial resource does not automatically authorize sub-requests it initiates.

### 9.1. Do Not Allow Entire CDNs Out of Habit

Example of an overly broad configuration:

~~~http
Content-Security-Policy: default-src https:; img-src https: data:; font-src https:
~~~

In many systems, `https:` grants loading permission from most HTTPS hosts, weakening restriction of untrusted sources. If injected content creates an image URL pointing to an external host, `img-src https:` may fail to block that request. Use **exact hosts** and only add `data:`/`blob:` when truly needed.

### 9.2. Paths, Image Variants, and CDN Redirects

Many image services use:

~~~text
https://images.example.net/products/42.webp?w=400
https://images.example.net/products/42.webp?w=800
https://images.example.net/avatars/u123.png
~~~

A host allowlist can cover multiple size variants on the same host. However, if a CDN returns a redirect to another hostname, or staging uses a separate subdomain, source matching may fail and the browser may reject it. CSP has specific URL-matching rules across redirects; never assume every redirected URL is allowed merely because the initial target was valid.

When providers rotate hosts frequently, avoid opening `*`. You may consider proxying images/fonts through an application-controlled origin or contracting stable endpoints, though any proxy must defend against SSRF, restrict target domains, size, file types, caching, and sensitive data.

### 9.3. Privacy When Loading External Resources

An image or font request can reveal details such as IP address, access timing, and HTTP metadata to the provider. Image URLs with query strings containing identifying data can also leak information. Allowing a host in CSP **does not mean** the organization approved sending arbitrary data to that host.

For third-party images, evaluate `Referrer-Policy`, secret-free URL design, and real necessity before allowing a service. For fonts, self-hosting properly licensed files from the application's origin sometimes reduces dependencies and privacy exposure; comply with font licensing/distribution terms.

## 10. CSP Policy Strategy for a Spring Application

An illustrative dashboard policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' https://styles.example.net; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

**Source selection workflow:**

1. Identify the **origin serving HTML** and which assets are served same-origin.
2. Inventory all image sources, including `srcset`, CSS backgrounds, user-uploaded content, `blob:` previews, data URLs, and UI library images.
3. Inventory CSS sources and font sources **separately**, including URLs inside `@font-face`, font-weight variants, and icon fonts.
4. Check font CDN CORS, image CORS if the app reads pixels on canvas, and TLS/redirects.
5. Allow specific hosts per directive; avoid loosening `default-src` or unrelated directives.
6. Test with Report-Only on live pages before enforcing if there is risk of breaking the frontend.
7. Verify actual HTML responses behind reverse proxies/CDNs; maintain tests for critical assets.

### Other Defense Layers Not to Skip

`img-src` and `font-src` do not replace XSS prevention via output encoding/HTML sanitization. They do not generate CSRF tokens, configure API CORS, enforce TLS like HSTS, or secure cookies/sessions. `SPRING_SECURITY_HTTP_PROTECTION` treats these HTTP and browser mechanisms as **multiple independent, complementary layers**.

## 11. Configuration in Spring Security Servlet

With Spring MVC/Servlet, use `SecurityFilterChain` and `HttpSecurity`'s CSP configuration API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    private static final String CSP_POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "style-src 'self' https://styles.example.net; " +
        "img-src 'self' https://images.example.net; " +
        "font-src 'self' https://fonts.example.net; " +
        "connect-src 'self' https://api.example.net; " +
        "object-src 'none'; " +
        "base-uri 'self'; " +
        "form-action 'self'; " +
        "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );
        return http.build();
    }
}
~~~

Spring Security emits the header according to the application-supplied string; it **does not scan templates, CSS, or CDNs** to infer `img-src`/`font-src`. Only responses passing through this chain receive the header from this config. Check login pages, dashboards, error pages, and HTML sources if the application uses multiple `SecurityFilterChain` beans.

### 11.1. Direct HeaderWriter

If the Servlet stack already uses custom header writers:

~~~java
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

ContentSecurityPolicyHeaderWriter writer =
    new ContentSecurityPolicyHeaderWriter(
        "default-src 'none'; " +
        "style-src 'self' https://styles.example.net; " +
        "img-src 'self' https://images.example.net; " +
        "font-src 'self' https://fonts.example.net; " +
        "object-src 'none'"
    );

http.headers(headers -> headers.addHeaderWriter(writer));
~~~

This is an **alternative way** to emit CSP in Servlet, not an extra step required after the DSL above. If multiple enforcing CSPs exist, the browser applies all of them; a second policy can block images/fonts allowed by the first.

### 11.2. Projects Using Spring Only as an API

When frontend HTML/JavaScript is served from a CDN at `https://app.example.com` while Spring MVC returns only JSON at `https://api.example.net`, putting CSP on JSON responses **does not apply** that policy to the frontend's HTML document. CSP must be configured on the **HTML-serving server**. If the app also serves HTML for an admin console, CSP may need deployment on both origins as needed.

## 12. Spring Security Reactive/WebFlux Configuration

With WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`; CSP browser semantics remain unchanged:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String policy =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "style-src 'self' https://styles.example.net; " +
            "img-src 'self' https://images.example.net; " +
            "font-src 'self' https://fonts.example.net; " +
            "connect-src 'self' https://api.example.net; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(policy)
            )
        );
        return http.build();
    }
}
~~~

For WebFlux serving HTML or SSR templates, the policy belongs on actual HTML responses. For WebFlux serving only APIs, coordinate with the frontend system to configure CSP in the right place.

### 12.1. Do Not Use CSP to Fix Backend Font-Serving Errors

If the font server (Spring MVC static resources, WebFlux static resources, or CDN) returns 404, wrong MIME type, or missing CORS, loosening `font-src` will not fix it. Inspect each layer: **page CSP → font request → HTTP status/MIME → font server CORS → valid font**.

Similarly, if an image sits behind authorization or an expired signed URL, `img-src` may permit the request while the response is still 401/403 or a broken file. Distinguish those cases when debugging.

## 13. Report-Only When Tightening Image and Font Sources

An application currently pulling images/fonts from various CDNs can test a new policy safely:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; report-uri /_csp/report
~~~

This is a **candidate policy**, used to observe image/font sources outside the allowlist. Report-Only **does not block solely due to that experimental policy**. If the response simultaneously carries an enforcing CSP, the enforcing CSP still retains blocking authority.

An `img-src` or `font-src` violation can appear in DevTools Console/Issues and, if the browser supports reporting and an endpoint is configured, be sent to the collector. Not every violation is an attack: it could be UI library assets, rarely used font variants, extensions, or CDN host migrations.

### Safe Rollout Workflow

| Step | Action | Evidence to Collect |
|---|---|---|
| 1. Inventory | Document image/font sources and CSS → font, HTML/CSS → image chains | List of origins and features using them |
| 2. Candidate CSP | Enable Report-Only on HTML in an appropriate environment | `img-src`/`font-src` violations by route/browser |
| 3. Triage | Confirm valid sources, drop legacy CDNs, or fix paths | Origins approved by product owners |
| 4. Check CORS | For cross-origin fonts and images needing canvas pixel reads | CORS responses and browser tests |
| 5. Enforcement | Promote candidate to `Content-Security-Policy` in controlled stages | Legitimate images/fonts render; unlisted sources remain blocked |
| 6. Monitor | Watch Console/reports post-rollout; inspect proxies/CDNs | No major regressions; policy stays tight |

**You do not need zero reports**: extensions, untrusted sources, and blocked requests can keep generating violations. What matters is that **legitimate features are not broken** and any opened sources have clear justification.

A report-receiving collector must enforce body size limits, rate limits, and sensitive-data minimization; never trust URL or policy fields sent by clients. CSP reporting aids observation, yet does not replace standard asset-loading error monitoring.

## 14. Testing with MockMvc and WebTestClient

Server-side tests verify **the CSP header is emitted properly**; they do not fully simulate browser image/font loading.

### 14.1. Servlet with MockMvc

Assuming the app has the `/dashboard` HTML route and security filters enabled in tests:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("img-src 'self' https://images.example.net")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("font-src 'self' https://fonts.example.net")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("style-src 'self' https://styles.example.net")
    ));
~~~

If the route requires login, set up authentication in the test to inspect the intended HTML response. Avoid concluding CSP is broken when a request simply receives a 302 redirect or 401/403 response.

### 14.2. Reactive with WebTestClient

~~~java
// Inside a WebFlux test class with WebTestClient and the /dashboard HTML route.
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*img-src 'self' https://images.example.net.*"
    );
~~~

To verify fonts as well, add a separate assertion for `font-src`. If the system applies multiple policies or a proxy modifies headers, test at the layer returning final HTML to the browser.

## 15. Direct Browser Verification Matrix

With the demo app at `https://app.example.com`, given CSP:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' https://styles.example.net; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; object-src 'none'; base-uri 'self'
~~~

test in an environment you control:

| Behavior | Expectation Under CSP | Additional Checks |
|---|---|---|
| `<img src="/images/logo.png">` | Allowed | 200 status and valid MIME/file |
| `<img src="https://images.example.net/p.png">` | Allowed | CDN availability, CORS if canvas needed |
| `<img src="https://untrusted.example/p.png">` | Blocked | Console/Network reports `img-src` |
| CSS background from `images.example.net` | Allowed | CSS must also load per `style-src` |
| CSS `@font-face` pointing to `fonts.example.net` | Allowed under CSP | Font CORS, font file, glyphs |
| CSS font at `https://other-fonts.example.net` | Blocked | Console indicates `font-src` |
| `data:image/png;base64,...` | Blocked unless `data:` is allowed | Distinguish malformed data from CSP |
| Preview image using `blob:` | Blocked unless `blob:` is opened | Check object URL and revocation |
| CSS at `styles.example.net`, font at `fonts.example.net` | Requires both matching `style-src` and `font-src` | Inspect two separate requests |
| `fetch("https://images.example.net/p.png")` from JS | Not governed by `img-src` at fetch step | Fetch's `connect-src`/CORS |

### Repeatable Testing Workflow

1. Open DevTools → Network; select the **HTML document** request to read the CSP value. Do not confuse CSP on an image or font response with the document's CSP.
2. In Network, filter by **Img**, **Font**, and **CSS**; inspect URL, status, redirects, and response headers for each request.
3. Open Console/Issues and look for `Refused to load the image` or `Refused to load the font` plus the blocking directive.
4. Test `srcset`/`picture` across viewport widths; the browser may fetch different image candidates.
5. For font CDNs, open the font request to inspect CORS headers. For canvas images, verify `crossOrigin` is set before `src` and pixel reads work.
6. Test an image outside the allowlist to verify the enforcing policy still rejects unauthorized sources.
7. Repeat on target browsers and through staging/production reverse proxies/CDNs, since asset origins and browser handling may differ.

Note: an image failing to render can stem from a wrong path, 403/404 response, MIME mismatch, or corrupt file. Not every broken image box means `img-src` is blocking it.

## 16. Diagnosing Common Conflicts

| Symptom | How to Diagnose | Resolution |
|---|---|---|
| CDN images blocked while internal images show | CSP has `img-src 'self'` missing the CDN | Add the **exact image origin** if approved |
| Internal images blocked after adding CDN | `img-src https://images.example.net` replaced `default-src 'self'` fallback | Add `'self'` directly into `img-src` |
| Text falls back to system font | Font blocked by CSP/CORS/404 or invalid file | Inspect Network Font, Console, `font-src`, and CORS |
| Stylesheet loads yet fonts fail to load | CSS and fonts use two different origins and directives | Declare matching `font-src`; check font CORS |
| CSS backgrounds missing even though stylesheet loads | Background images fall under `img-src` | Check image URL, `img-src`/fallback |
| `srcset` shows intermittently | Browser picks images from a different host by screen size | Inventory all candidates; test responsively |
| User-selected upload preview missing | Blob URL needs `blob:` or invalid data | Evaluate `img-src blob:` and object URL lifecycle |
| Base64 icon missing | CSP disallows `data:` or invalid data URL | Add `data:` to `img-src` only if needed and verify payload |
| Image displays yet canvas cannot read pixels | Canvas tainted by non-CORS cross-origin image | Use `crossOrigin` and proper CORS from image CDN |
| Cross-origin font reports CORS despite CSP allowing it | Font CDN lacks matching `Access-Control-Allow-Origin` | Fix CORS on the **font server/CDN** |
| CDN redirects to unfamiliar host | CSP URL matching or target origin mismatch | Verify redirect chain and approved hosts |
| Works locally, fails in production | Origin, port, path, TLS, or CDN differs | Inspect production HTML response and actual asset URLs |
| Error appears only on login/error pages | Page served by another security chain/container/proxy | Identify where HTML is served and its policy |
| One CSP allows it yet browser still blocks | Another enforcing CSP is present | Inspect all `Content-Security-Policy` headers |
| Report-Only logs violation yet images still show | Report-Only does not block | Switch to enforced CSP after testing |
| JSON API has CSP yet HTML lacks it | CSP placed on backend API not serving HTML | Configure on HTML server/CDN |

### Things Not to Do

- Do not open `img-src *` or `font-src https:` merely to clear Console messages.
- Do not let arbitrary user-entered image domains automatically become source expressions. If an app displays external images, use URL controls, a proxy, or an appropriate image pipeline.
- Do not relax `script-src`/`default-src` merely because one font or image was blocked.
- Do not disable CORS/CSRF/session protection to fix CSP errors: they are separate mechanisms.
- Do not treat `img-src` as a complete anti-exfiltration safeguard if `connect-src`, `form-action`, or other channels remain overly open.
- Do not treat fonts/images permitted by CSP as unconditionally trustworthy content; govern sources, payloads, and privacy implications.

## 17. Capstone Practice Exercise

**Context:** A Spring Boot dashboard uses same-origin HTML and JavaScript, product images from `images.example.net`, CSS from `styles.example.net`, and fonts from `fonts.example.net`. The UI also supports local image preview before upload.

1. Configure `default-src 'none'`; add `script-src 'self'`, `style-src 'self' https://styles.example.net`, `img-src 'self' https://images.example.net`, and `font-src 'self' https://fonts.example.net`.
2. Use MockMvc or WebTestClient to verify the exact CSP header on the HTML route.
3. Build a page displaying a same-origin image, a CDN image, and an unauthorized-host image. Record outcomes via Console/Network.
4. Put a background image inside the CDN stylesheet. Explain why `img-src` is still required in addition to `style-src`.
5. Add CSS `@font-face` pointing to the font CDN. If the font is blocked, distinguish `font-src`, CORS, and HTTP status errors.
6. For a CDN image used in canvas, try reading pixels without CORS configuration, then test `crossOrigin="anonymous"` and CDN CORS headers.
7. Create a preview with `URL.createObjectURL(file)` from a valid user-selected file; first observe CSP when `img-src` lacks `blob:`, then open `blob:` for images only if needed.
8. Change the policy to `default-src 'self'; img-src https://images.example.net` to verify whether same-origin images get blocked; restore by adding `'self'` directly.
9. Test across viewport sizes with `srcset`/`picture` to spot image URLs outside the allowlist.
10. Enable Report-Only in a test environment; triage legitimate violations before enabling enforcing `Content-Security-Policy`.
11. Compare Servlet and Reactive/WebFlux configurations, explaining why CSP must reside on HTML responses when frontend and API have separate origins.

**Self-assessment questions:**

1. When `img-src`/`font-src` are omitted, what happens if `default-src 'none'` is set?
2. Why can `default-src 'self'; img-src https://images.example.net` block same-origin images?
3. Does a stylesheet allowed by `style-src` automatically authorize fonts and images referenced by that CSS?
4. Why can a cross-origin font be rejected even when `font-src` allows the CDN?
5. Why can a CDN image display visibly while canvas still fails to read pixels?
6. When should `data:`/`blob:` be added to `img-src`, and why should they not be added automatically to `script-src`?
7. How do `srcset` or CSS backgrounds affect image source inventorying?
8. When a CDN returns a redirect to another hostname, what must you check?
9. What differs between CSP on a JSON API and CSP on an HTML document?
10. Why can overly broad `img-src` increase tracking or data exfiltration risk via image URLs?

## 18. Key Takeaways

**`img-src` controls image sources; `font-src` controls webfont sources.** Both fall back to `default-src` when omitted, yet once present, their source lists **do not automatically inherit** from `default-src`. In systems with external assets, CSS, images, and fonts may reside on separate origins, so permissions must match **actual request types**.

For font CDNs, also check CORS from the font server; for cross-origin images drawn on canvas, displaying an image and reading its pixels are separate concerns. Only add `data:`/`blob:` when the product genuinely needs them. In Spring Security Servlet/WebFlux, place CSP on the HTML responses consumed by browsers, test both server and browser, and combine CSP with safe HTML handling, CORS, CSRF, HSTS, HTTP firewall, and session protection.
