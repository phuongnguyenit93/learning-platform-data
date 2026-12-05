# default-src and Per-Resource-Group Policies

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Why Does CSP Need Resource Classification?

A web page rarely contains only HTML. The browser also loads JavaScript, CSS, images, fonts, video, API connections, WebSockets, Web Workers, and sometimes iframes. Those resource types have different access needs: product images might live on a CDN, yet JavaScript does not necessarily need to execute from that CDN; APIs might sit on a separate origin, while the login form should only submit back to the application itself.

**Content Security Policy (CSP)** lets an application define rules per resource type. CSP is a defense layer enforced by the browser upon receiving the `Content-Security-Policy` HTTP header from the server. Within the CSP directive set, **`default-src` provides a fallback source for many resource types when the application has not declared a specialized directive**.

Starting example:

~~~http
Content-Security-Policy: default-src 'self'
~~~

This policy requires many resource groups by default to load only from the **same origin** as the page. However, it does not guarantee every behavior is restricted: for example, `form-action`, `base-uri`, and `frame-ancestors` **do not inherit** `default-src`. A complete policy needs additional directives aligned with actual functionality and risks.

After this lesson, you will be able to:

1. State the meaning of `default-src` and how a specialized directive overrides the fallback.
2. Distinguish sources for scripts, styles, images, fonts, media, APIs, workers, and iframes.
3. Predict allow or block outcomes for concrete CSP examples.
4. Write policies for Spring Security Servlet and WebFlux applications.
5. Test in the browser, explain violation messages, and avoid overly permissive configurations.

## 2. Reading a CSP Header

Suppose the server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.net; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

This is **a single policy string** consisting of multiple directives separated by semicolons `;`. For each resource load or behavior within CSP's scope, the browser looks up the applicable directive to decide whether the source is allowed.

| Component | Interpretation |
|---|---|
| `default-src 'none'` | By default, disallows any sources for fallback-enabled resource groups unless a specialized directive permits them |
| `script-src 'self'` | Allows loading same-origin scripts; does not automatically grant permission to run inline scripts or event handlers |
| `style-src 'self'` | Allows same-origin stylesheets; does not implicitly allow inline styles |
| `img-src 'self' https://images.example.net` | Allows images from the same origin and the exact declared image origin |
| `connect-src 'self' https://api.example.net` | Allows JavaScript connections to the listed origins |
| `object-src 'none'` | Disallows `object`/`embed` content |
| `base-uri 'self'` | Restricts the `<base>` tag URL |
| `form-action 'self'` | Allows forms to submit only to the same origin |
| `frame-ancestors 'none'` | Disallows other pages from embedding the current page in a frame |

Inside a source list:

- `'self'` means **same origin** (scheme, hostname, and port per browser rules) and does not automatically include all subdomains.
- `'none'` means no sources are permitted. Use `'none'` alone for that source list; do not mix it with sources like `'self'` expecting them to add permissions together.
- `https://images.example.net` allows one specific source; it differs from `https:`, which is far broader.
- `*` is a broad wildcard, usually inappropriate for scripts. Special values like `'unsafe-inline'` and `'unsafe-eval'` require understanding their impact before use.
- CSP keywords like `'self'` and `'none'` must be enclosed in single quotes; directive names and hosts are not quoted.

**Key point:** CSP does not treat `default-src` as a rule that always merges additively with every specific directive. When a specialized directive is declared, it is used according to CSP's fallback rules for the corresponding behavior.

## 3. The Fallback Mechanism of default-src

Suppose an application sends only:

~~~http
Content-Security-Policy: default-src 'self'
~~~

The browser can use `default-src 'self'` as the fallback source for scripts, styles, images, fonts, media, connections, and several other fetch groups when no more specific directive is present. However, when the application adds:

~~~http
Content-Security-Policy: default-src 'self'; img-src https://images.example.net
~~~

the rule for **images** is now `img-src https://images.example.net`. The `'self'` entry in `default-src` **is not automatically appended** to `img-src`: same-origin images can be blocked if they do not match `img-src`'s source list.

If the application wants to allow both sources, it must write explicitly:

~~~http
Content-Security-Policy: default-src 'self'; img-src 'self' https://images.example.net
~~~

Similarly:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'
~~~

Here, JavaScript from the same origin is allowed to load under `script-src`, while fetch groups without a corresponding directive still fall back to `default-src 'none'` and are denied.

### Simple Decision Tree

~~~mermaid
flowchart TD
    A[Browser needs to process a resource] --> B[Identify resource type and corresponding directive]
    B --> C{Is a matching specialized directive present?}
    C -- Yes --> D[Evaluate against the specialized directive]
    C -- No --> E{Does the directive type support fallback?}
    E -- Yes --> F[Apply fallback directive per CSP rules]
    E -- No --> G[Do not infer restriction from default-src]
    D --> H{Is source or behavior allowed?}
    F --> H
    H -- Yes --> I[Continue standard checks]
    H -- No --> J[Block if policy is enforcing]
~~~

Do not interpret this diagram as meaning "every resource type falls straight back to `default-src`." Certain types have a **multi-level fallback chain**, such as script elements, style attributes, workers, and iframes. The next section distinguishes them specifically.

## 4. Resource Groups and Fallback Chains

In CSP, some directives govern **fetch requests**, while others govern other behaviors such as form submission targets or framing permissions. The table below focuses on sources commonly encountered when developing Spring applications.

| Group | Priority Directive | Fallback Chain When Omitted |
|---|---|---|
| `<script src=...>` tag | `script-src-elem` | `script-src` → `default-src` |
| Inline `onclick`/`onerror` handler | `script-src-attr` | `script-src` → `default-src` |
| Other JavaScript rules within script scope | `script-src` | `default-src` |
| `<link rel="stylesheet">` or `<style>` tag | `style-src-elem` | `style-src` → `default-src` |
| `style="..."` attribute | `style-src-attr` | `style-src` → `default-src` |
| CSS in general | `style-src` | `default-src` |
| Images | `img-src` | `default-src` |
| Fonts | `font-src` | `default-src` |
| API/fetch/XHR/WebSocket | `connect-src` | `default-src` |
| Audio/video | `media-src` | `default-src` |
| Plugins/embedded objects | `object-src` | `default-src` |
| Web Worker | `worker-src` | `child-src` → `script-src` → `default-src` |
| Iframe content loaded by the page | `frame-src` | `child-src` → `default-src` |
| Web app manifest | `manifest-src` | `default-src` |

The `script-src-elem`, `script-src-attr`, `style-src-elem`, and `style-src-attr` branches are granular CSP Level 3 directives; test them on the browsers supported by your product. `child-src` still plays a fallback role in some groups, especially workers/frames, though when explicit rules are needed for new applications, prefer declaring `worker-src` or `frame-src`.

### Directives That Do **Not** Inherit default-src

| Directive | Controls | Consequence if Forgotten |
|---|---|---|
| `form-action` | Form submission target | `default-src 'none'` does not automatically restrict where forms submit |
| `frame-ancestors` | Origins allowed to embed **the current page** | `default-src` or `frame-src` does not replace declaring this |
| `base-uri` | URL of the `<base>` tag | Not locked down by `default-src` |
| `sandbox` | Applies sandbox restrictions to the document when present in the CSP header | No fallback from `default-src` |
| `upgrade-insecure-requests` | Instructs upgrading upgradeable insecure load URLs | Takes no source list and does not inherit `default-src` |
| `report-to`/`report-uri` | Endpoint receiving violation reports per supported mechanism | Does not decide where scripts, images, or APIs may load |

**Easily confused pair:** `frame-src` restricts iframes that **your page loads**, whereas `frame-ancestors` restricts websites **allowed to embed your page**. Neither directive replaces the other.

## 5. Scripts: The Resource Group Requiring Tightest Control

JavaScript has permission to manipulate the DOM, call allowed APIs, and interact with browser-side state. Therefore, `script-src` is one of the most critical directives for reducing the impact of injected content.

Suppose a page contains:

~~~html
<script src="/js/app.js"></script>
<script src="https://cdn.example.net/widgets.js"></script>
<script>alert("inline")</script>
<button onclick="alert('clicked')">Click</button>
~~~

With:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'
~~~

then:

| Script Snippet | Outcome Under CSP | Why |
|---|---|---|
| `/js/app.js` | Allowed to load | Script source is same-origin |
| `https://cdn.example.net/widgets.js` | Blocked | CDN is not in `script-src` |
| `<script>alert(...)</script>` | Blocked | `'self'` does not permit inline scripts |
| `onclick="..."` | Blocked | Inline event handlers are not authorized |

**Distinction:** if the website itself serves a JavaScript file containing malicious code on the same origin, `script-src 'self'` may still permit that file. CSP cannot replace file upload controls, safe data handling, escaping/sanitization, or script source governance.

### script-src-elem and script-src-attr

When you want to separate policies for script tags and execution attributes, you can use:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-attr 'none'; object-src 'none'
~~~

`script-src-attr 'none'` mandates blocking handler attributes like `onclick`/`onerror`; `script-src 'self'` continues governing remaining script behaviors. When using `script-src-elem`, note that it takes precedence for **script elements** in supporting browsers:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-elem https://assets.example.net; script-src-attr 'none'
~~~

Under the fallback rules for these directives, `<script src="/js/app.js">` may **not be allowed** because `script-src-elem` explicitly chose `https://assets.example.net` without automatically inheriting `'self'` from `script-src`. If you genuinely want both sources, write `script-src-elem 'self' https://assets.example.net`.

When legitimate inline scripts exist, move them to external script files, or consider **nonces/hashes** under your script protection policy. Nonces must be randomly generated, unpredictable, and fresh for **each HTTP response**, then matched consistently in the CSP header and trusted scripts. Never hard-code nonces. Avoid adding `'unsafe-inline'` to `script-src` as a quick fix for a feature because it weakens protection against many XSS vectors.

## 6. Styles, Images, and Fonts: Serving the UI Without Over-Opening

### 6.1. style-src, style-src-elem, and style-src-attr

Example:

~~~html
<link rel="stylesheet" href="/css/app.css">
<link rel="stylesheet" href="https://cdn.example.net/theme.css">
<style>.banner { display: block }</style>
<div style="color: red">Notice</div>
~~~

With:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'
~~~

the browser can load `/css/app.css`, rejects CSS from the external CDN, and blocks inline `<style>` tags and `style` attributes if no suitable inline allowance mechanism exists. In browsers supporting CSP Level 3, `style-src-elem` and `style-src-attr` can set separate rules for stylesheet/style elements and style attributes.

This often triggers errors with certain UI frameworks and CSS-in-JS libraries that inject `<style>` tags or mutate `style` attributes. When a conflict occurs, identify which mechanism the library uses and choose an appropriate stylesheet delivery method, nonce/hash, or design adjustment; do not automatically permit all inline styles.

### 6.2. img-src

With:

~~~http
Content-Security-Policy: default-src 'none'; img-src 'self' https://images.example.net
~~~

`/images/logo.png` and `https://images.example.net/product.png` are allowed by CSP, whereas images from unlisted origins are blocked.

Some systems embed images directly in HTML using `data:` URLs, yet `img-src 'self'` does not automatically allow `data:`. Consider `img-src 'self' data:` only if the application has a valid need, understands how those images are generated, and controls the corresponding data surface. Never infer from needing `data:` for images that `data:` should be allowed in `script-src`.

### 6.3. font-src

When CSS uses `@font-face`, the browser also downloads font files. If CSS is same-origin yet fonts come from `https://fonts.example.net`, `style-src 'self'` **does not automatically grant permission for fonts**. Declare the exact source in `font-src`, for example:

~~~http
Content-Security-Policy: default-src 'none'; style-src 'self'; font-src 'self' https://fonts.example.net
~~~

A frontend issue can involve **multiple directives together**: the stylesheet must be permitted to load under `style-src`, and then fonts referenced inside the stylesheet must be permitted under `font-src`. Each request is checked under its own category.

## 7. API and WebSocket Connections: connect-src Differs from CORS

An SPA at `https://app.example.com` calls an API at `https://api.example.com` and receives events via `wss://events.example.com`. Configuration:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com
~~~

allows connections in `connect-src`'s list according to CSP rules. This applies to mechanisms such as `fetch`, XHR, and WebSocket.

~~~javascript
// Legitimate JS loaded from the page's own origin
const response = await fetch("https://api.example.com/profile");
const socket = new WebSocket("wss://events.example.com/feed");
~~~

Those requests still depend on other browser and server conditions. For instance, when JavaScript reads a **cross-origin** API response, the API server must also grant appropriate **CORS** headers. `connect-src` and CORS address two distinct questions:

| Mechanism | Primary Question |
|---|---|
| CSP `connect-src` | Is the current document allowed to initiate a connection to this source? |
| CORS | Is JavaScript on the current origin allowed to read the cross-origin response per the target server's policy? |
| CSRF protection | Does the server protect state-changing operations against forged requests? |

If Console logs `Refused to connect ... because it violates ... connect-src`, fix **the page's CSP**. If the request passes the CSP step yet Console logs a missing `Access-Control-Allow-Origin`, inspect **the API's CORS configuration**. Opening `connect-src` alone does not resolve CORS errors.

**WebSocket:** do not assume `'self'` always matches `ws:`/`wss:` identically across all browsers. When an application uses WebSockets, explicitly declare the required endpoint/protocol in `connect-src` and test on target browsers.

## 8. Media, Object, Iframe, and Worker: Commonly Overlooked Sources

### media-src: Audio and Video

If a page loads a video at `https://media.example.net/training.mp4`:

~~~html
<video controls src="https://media.example.net/training.mp4"></video>
~~~

then `default-src 'none'` will block it without a matching `media-src`. Example configuration:

~~~http
Content-Security-Policy: default-src 'none'; media-src 'self' https://media.example.net
~~~

Note that video embedded via an external platform's iframe is **a different case** from video loaded via `<video>`: the iframe is governed by the page's `frame-src`, whereas resources inside the iframe are governed by the iframe document's own policy and origin.

### object-src: Narrowing Legacy Embedded Content

`object-src` controls `<object>`/`<embed>` and certain plugin content. When no special requirement exists, configuring:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

helps reduce unnecessary embedding surface. Although `default-src 'none'` already causes fallback sources to be denied when `object-src` is absent, declaring `object-src 'none'` explicitly makes the policy easier to audit and prevents regressions if `default-src` changes later.

### frame-src and frame-ancestors: Two Directions of Iframes

Suppose a website contains:

~~~html
<iframe src="https://docs.example.net/help"></iframe>
~~~

For **the current page to load the iframe**, allow the target in `frame-src`:

~~~http
Content-Security-Policy: default-src 'none'; frame-src https://docs.example.net
~~~

For **other pages to embed your website**, the rule belongs in `frame-ancestors`. For example, `frame-ancestors 'none'` forbids any page from embedding the current document. `frame-ancestors` does not fall back to `default-src` and must be sent via an HTTP header—it cannot be applied solely through a `<meta http-equiv="Content-Security-Policy">` tag.

### worker-src: Web Workers and Service Workers

An SPA might create a worker for background data processing:

~~~javascript
const worker = new Worker("/js/worker.js");
~~~

To restrict worker sources:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; worker-src 'self'
~~~

When **`worker-src` is not declared**, the browser applies the fallback chain: `child-src`, then `script-src`, and finally `default-src`. Because rules can become hard to read when many directives are configured, declare `worker-src` explicitly if the application uses workers. **Note:** the CSP of the document creating the worker and the CSP governing resources inside the worker are not strictly identical; the worker script itself may need to be served with an appropriate policy.

## 9. Practical Scenario: Building CSP Around Application Architecture

Suppose a dashboard is deployed as follows:

| Component | Source |
|---|---|
| Application HTML, JavaScript, and CSS | `https://app.example.com` |
| Product images | `https://images.example.net` and same-origin images |
| Fonts | Same origin |
| API | `https://api.example.net` |
| WebSocket | `wss://events.example.net` |
| Training video | `https://media.example.net` |
| Help iframe | `https://docs.example.net` |
| Form submission target | Same origin |
| Websites allowed to embed dashboard | None |

An intentional policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.net; font-src 'self'; connect-src 'self' https://api.example.net wss://events.example.net; media-src 'self' https://media.example.net; frame-src https://docs.example.net; worker-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

This policy uses `default-src 'none'` as a **closed default**, then opens each group intentionally. It assumes the frontend does not need inline JavaScript or inline CSS, uses no external manifest, and uses no blob URLs for workers; if the application has such needs, evaluate each case individually.

### Testing a Requirement Change

After a release, the dashboard wants to pull images from a new CDN `https://new-images.example.net`. The right update is modifying **`img-src`**:

~~~http
img-src 'self' https://images.example.net https://new-images.example.net
~~~

There is no need to loosen `script-src` or `default-src` for an image CDN. When retiring the old CDN, remove the old source after confirming images no longer reference it.

If the frontend wants to execute scripts from a new CDN, that is a **different** risk decision: evaluate trust in the script source, self-hosting options, subresource integrity controls, and an appropriate CSP policy. Never assume that because a CDN is allowed in `img-src`, it is safe to run JavaScript from it.

### Why Cannot default-src Replace Detailed Source Lists?

The following example is overly broad for an application needing only one API origin and internal scripts:

~~~http
Content-Security-Policy: default-src https:; script-src https:
~~~

The `https:` source matches vast numbers of HTTPS hosts. If injected data causes the page to create a script tag pointing to an arbitrary HTTPS host, the policy may fail to stop loading that script. Declaring exact hosts per group keeps policies easier to control and verify.

## 10. Configuration in Spring Security Servlet

In a Spring MVC/Servlet application, use `SecurityFilterChain` and the CSP header DSL. The example below applies the dashboard policy from Section 9:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    static final String CSP_POLICY =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "img-src 'self' https://images.example.net; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.net " +
                "wss://events.example.net; " +
            "media-src 'self' https://media.example.net; " +
            "frame-src https://docs.example.net; " +
            "worker-src 'self'; " +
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

Here `policyDirectives(CSP_POLICY)` is the **CSP value chosen by the application**. Spring Security emits the header as configured; the browser parses and enforces the directives. There is no automatic frontend scanning to discover which APIs or CDNs are in use.

In the Servlet stack, you can also use `ContentSecurityPolicyHeaderWriter` and register it via `addHeaderWriter(...)` if the project already manages header writers directly. For a static policy, the DSL above is usually clear enough.

**Multiple security chains:** if the project has one chain for `/api/**` and one chain for HTML pages, ensure CSP is attached to **actual HTML responses**. Putting CSP solely on JSON API responses does not protect an HTML page served from a different CDN/origin.

## 11. Configuration in Spring Security Reactive/WebFlux

In WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`. The directive string stays the same because CSP is a browser-side standard:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String policy =
                "default-src 'none'; " +
                "script-src 'self'; " +
                "style-src 'self'; " +
                "img-src 'self' https://images.example.net; " +
                "font-src 'self'; " +
                "connect-src 'self' https://api.example.net " +
                    "wss://events.example.net; " +
                "media-src 'self' https://media.example.net; " +
                "frame-src https://docs.example.net; " +
                "worker-src 'self'; " +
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

Servlet and Reactive differ in server APIs, not in the meaning of `default-src`, `script-src`, `img-src`, or `connect-src`. A WebFlux page likewise requires checking the returned header on the **final HTML response**, not only on API routes.

### Defense in Depth

CSP reduces opportunities to execute code and load unauthorized sources when content is injected, yet it does not sanitize data already rendered into HTML. The application still needs context-aware output encoding, restrictions on user-supplied HTML, file upload controls, and CSRF, session cookie, HSTS, CORS, and HTTP firewall protections according to each mechanism's role in `SPRING_SECURITY_HTTP_PROTECTION`.

## 12. Testing Fallback and Individual Resource Groups

### 12.1. Server-Side Test: Is the Header Emitted Correctly?

In Spring MVC/Servlet with `MockMvc` and a `/dashboard` route configured in the test environment:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("default-src 'none'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("img-src 'self' https://images.example.net")
    ));
~~~

With WebFlux, you can verify using `WebTestClient`:

~~~java
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*default-src 'none'.*"
    );
~~~

These tests confirm the server emits the header; they **do not prove** the browser blocked a specific image, script, or API call. Verifying CSP enforcement requires testing in a browser.

### 12.2. Browser Test Matrix

In a controlled demo environment, serve a page with the policy from Section 9 and test:

| Action | Expectation Under CSP | Directive to Observe |
|---|---|---|
| Load `/js/app.js` | Allowed by CSP | `script-src 'self'` |
| Inject `<script src="https://other.example.net/x.js">` | Blocked | `script-src` |
| Inject `<img src="https://images.example.net/a.png">` | Allowed by CSP | `img-src` |
| Inject `<img src="https://other.example.net/a.png">` | Blocked | `img-src` |
| Load `/css/app.css` | Allowed | `style-src 'self'` |
| Use `<div style="color:red">` | Blocked without suitable inline permission | `style-src` or `style-src-attr` |
| `fetch("https://api.example.net/data")` | Allowed at CSP step; still requires CORS for cross-origin reads | `connect-src` |
| Open WebSocket to an unlisted origin | Blocked | `connect-src` |
| Load `https://media.example.net/demo.mp4` via `<video>` | Allowed by CSP | `media-src` |
| Embed iframe from `https://other.example.net` | Blocked | `frame-src` |
| External page attempts to embed dashboard | Blocked | `frame-ancestors 'none'` |
| Submit form to an external origin | Blocked | `form-action 'self'` |

"Allowed" in the table only means **not blocked by this specific CSP**. The request can still fail due to a missing resource, CORS, another policy, network errors, or other browser security checks.

### 12.3. Changing Fallbacks to Observe the Difference

**Experiment A:**

~~~http
Content-Security-Policy: default-src 'self'
~~~

Same-origin images can be allowed via fallback.

**Experiment B:**

~~~http
Content-Security-Policy: default-src 'self'; img-src https://images.example.net
~~~

Same-origin images can be blocked because `img-src` replaced `default-src`'s fallback for images.

**Experiment C:**

~~~http
Content-Security-Policy: default-src 'self'; img-src 'self' https://images.example.net
~~~

Same-origin images are allowed again; the application declared `'self'` **directly** inside `img-src`.

When testing on a live product without wanting to break resources yet, use `Content-Security-Policy-Report-Only` to observe warnings first. That mode **does not block solely because of the experimental policy**; only when moved to `Content-Security-Policy` does the browser enforce blocking. If a response has multiple enforcing CSPs, all take effect, so inspect every header.

### 12.4. Using DevTools to Explain Errors

1. Open Network, select the **HTML document** request, and check whether the `Content-Security-Policy` header matches the configured string.
2. Open Console/Issues to read violation messages, including the blocked source and effective directive. Some browsers also explicitly mention which directive served as fallback.
3. Compare the resource being loaded against the specialized directive's source list; if absent, check the corresponding fallback chain.
4. Confirm whether the error belongs to CSP: distinguish it from CORS, TLS errors, HTTP 404/500, blocked mixed content, or JavaScript code bugs.
5. When fixing, open only the exact directive and origin needed. Reload the page, test both legitimate functionality and an unauthorized source.

In environments with a reverse proxy/CDN, inspect the response arriving at the browser because intermediary layers may add, alter, or emit additional headers. With multiple enforcing CSPs, a resource must satisfy **every relevant policy**—it is not permitted merely because one header allows it.

## 13. Common Reasoning Mistakes and How to Fix Them

| Misconception or Symptom | Accurate Explanation | Fix |
|---|---|---|
| "`default-src 'self'` allows every behavior on the page" | Only serves as fallback for related fetch groups; `form-action`, `base-uri`, and `frame-ancestors` do not inherit | Add separate directives for behaviors needing protection |
| "`default-src 'self'; img-src https://cdn.example` still allows same-origin images" | `img-src` replaces the `default-src` fallback for images | Write `img-src 'self' https://cdn.example` if both are needed |
| "Having `script-src 'self'` lets inline handlers run" | `'self'` refers to origin, not inline scripts/handlers | Move handlers to static JS or use proper nonces/hashes |
| "Opening `img-src` for a CDN also lets CDN scripts run" | Each group has its own directive | Open only the directive matching the need |
| "Page allowed to iframe others means others can iframe the page" | `frame-src` and `frame-ancestors` control opposite directions | Declare each according to need |
| "CSP for API is enough; CORS is unnecessary" | `connect-src` and CORS control different steps | Configure each mechanism for its own role |
| "Worker will be allowed by `default-src` even with `script-src 'none'`" | `worker-src`'s fallback chain passes through `script-src` before `default-src` | Declare `worker-src` explicitly if workers exist |
| "Only one CSP header is used by the browser" | Coexisting enforcing CSPs all take effect | Inspect the full response; avoid unintended overlapping policies |
| "Turning off CSP or adding `*` solves errors" | That removes critical restriction layers | Pinpoint the exact source, directive, and feature causing the issue |

### Maintainable Design Principles

- Choose `default-src 'none'` when you can enumerate the resource groups your application uses. For live applications, start with an inventory and Report-Only to avoid widespread breakage.
- Keep script sources tighter than image sources; avoid wildcards and broad schemes in `script-src`.
- Declare `object-src 'none'`, `base-uri`, `form-action`, and `frame-ancestors` intentionally.
- Evaluate new libraries by **resource type**: a single CDN may serve CSS, fonts, JavaScript, and API endpoints from different origins.
- Store the policy alongside reviewed code/config; avoid concatenating user-controlled values directly into CSP headers.
- Verify where HTML pages are actually served. If the frontend and Spring Security backend have separate origins, CSP must be emitted by the system serving the HTML pages.

## 14. Capstone Practice Exercise

**Context:** a dashboard uses same-origin JavaScript and CSS, images from a CDN, external APIs and WebSockets, plus help documentation via an iframe. The development team wants to restrict injected content from loading malicious scripts without breaking features.

**Tasks:**

1. Write a policy starting with `default-src 'none'`. Add `script-src`, `style-src`, `img-src`, `font-src`, `connect-src`, `frame-src`, `object-src`, `base-uri`, `form-action`, and `frame-ancestors` matching the architecture in Section 9.
2. Configure the policy in Spring Security Servlet using `HttpSecurity.headers(...).contentSecurityPolicy(...)`; read the header on an HTML request.
3. Create a WebFlux version using `ServerHttpSecurity` and compare the received CSP headers.
4. Using DevTools, test a valid CDN image, an unlisted image, an unlisted script, and a `fetch` request to the API. Document the directive deciding each scenario.
5. Remove `img-src` to observe images falling back to `default-src 'none'`; then add `img-src https://images.example.net` and check whether same-origin images are denied.
6. Test an allowed `<iframe>` loading content at `docs.example.net` and an external page trying to embed the dashboard; explain the difference between `frame-src` and `frame-ancestors`.
7. For a violation that breaks a legitimate feature, fix **the exact directive**, avoiding switching the entire policy to `default-src *`.

**Self-assessment questions:**

1. When `img-src` is already present, is the value in `default-src` automatically added to the image source list?
2. Why can `script-src 'self'` block inline JavaScript?
3. Is an SPA with `connect-src 'self' https://api.example.com` guaranteed to be able to read every response from that cross-origin API?
4. If `worker-src` is omitted, what is the fallback chain?
5. Why must `form-action`, `base-uri`, and `frame-ancestors` be considered separately even when `default-src 'none'` is set?
6. How do you distinguish `style-src`, `font-src`, and `img-src` errors when the UI loses CSS or icons?
7. When a response contains two enforcing CSPs, does one policy allowing a CDN guarantee that CDN will load?

## 15. Key Takeaways

`default-src` is the **fallback source** for many resource-loading groups in CSP, **not an additive rule** merged into specialized directives. To design policies around real needs, identify the request or behavior type, use the right directive (`script-src`, `style-src`, `img-src`, `font-src`, `connect-src`, `media-src`, `worker-src`, `frame-src`, etc.), and understand the fallback chain when a directive is absent.

Directives such as `form-action`, `base-uri`, and `frame-ancestors` do not inherit `default-src`. An effective policy combines a tight default, intentionally opened sources, configuration on HTML responses, browser testing, and complementary defense layers like data escaping, CSRF, CORS, HSTS, and session protection. In Spring Security, Servlet and Reactive differ in server APIs, while the meaning and browser enforcement of CSP directives remain the same.
