# object-src, base-uri, and form-action

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Three Small Directives with Distinct Roles

When discussing **Content Security Policy (CSP)**, developers immediately think of `script-src` to reduce the risk of executing injected JavaScript. However, a page can also be affected via embedded elements, the document's base URL, and form submission targets. Three directives address different risks:

- **`object-src`** restricts resources that can be loaded by `<object>`, `<embed>`, and related embedding elements.
- **`base-uri`** restricts the URL that the document is allowed to place in `<base href="...">`, thereby controlling changes to how relative paths are resolved.
- **`form-action`** restricts target URLs for HTML form submissions.

Suppose a checkout page accidentally renders a user comment as HTML. An attacker could try injecting:

~~~html
<!-- Three different manipulation paths; for illustration in a test environment only -->
<object data="https://untrusted.example/embedded-content"></object>
<base href="https://untrusted.example/">
<form action="https://untrusted.example/collect" method="post">
    <input name="note" value="example">
    <button type="submit">Submit</button>
</form>
~~~

A properly designed CSP can reduce the impact of these elements. For instance:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

This policy disallows object-style embedded content, forbids setting `<base>` tags, and restricts form targets to the same origin.

After this lesson, you should understand:

1. Which elements or behaviors each directive applies to and what it does not cover.
2. The critical distinction: `object-src` can fall back to `default-src`, whereas `base-uri` and `form-action` **do not**.
3. How to design policies for applications with forms, PDF documents, login, SSO, and embedded pages.
4. How to configure them in Spring Security Servlet and Reactive/WebFlux.
5. How to test in browsers and identify conflicts when deploying across multiple security chains or proxies.

## 2. Placing the Three Directives in the Right Spot in CSP

A CSP is a string of directives sent by the server in the HTTP response of an HTML document:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

The browser interprets this policy in the context of **the document receiving the response**. Spring Security helps emit the header, yet the application itself must choose directives suited to its real architecture and functionality.

| Directive | Question It Answers | Falls Back from `default-src`? |
|---|---|---|
| `object-src` | Which sources may the document load via object/embed? | **Yes**, if `object-src` is omitted |
| `base-uri` | Which URLs may the document use as its base URL? | **No** |
| `form-action` | To which URLs may HTML forms submit? | **No** |
| `script-src` | Which JavaScript sources and execution methods are accepted? | Yes, along the script type's fallback chain |
| `frame-src` | Which iframes may the current page load? | Yes, along the frame fallback chain |
| `frame-ancestors` | Which origins are allowed to embed the current page? | No |
| `connect-src` | Where may JavaScript initiate connections? | Yes |

**Boundary to remember:** `default-src 'none'` is not a command that "forbids every browser behavior." It is the fallback source for *fetch directives* that define fallback rules. Thus, even when setting `default-src 'none'`, you still must evaluate `base-uri`, `form-action`, and `frame-ancestors` separately.

In a source list:

- `'self'` means the same origin as the document, evaluated by scheme, host, and port per browser rules; it does not implicitly include all subdomains.
- `'none'` indicates no sources are allowed; it should be used alone in that source list.
- `https://partner.example` is a specifically named source; it differs from broad sources like `https:` or `*`.
- Keywords `'self'` and `'none'` must be enclosed in single quotes in CSP syntax.

## 3. object-src: Restricting object and embed Elements

HTML supports embedded content forms such as:

~~~html
<object data="/documents/manual.pdf" type="application/pdf"></object>
<embed src="/documents/guide.pdf" type="application/pdf">
~~~

`<object>`/`<embed>` elements were once widely used to embed active content or plugins. Many legacy plugins are no longer supported by modern browsers, yet configuring `object-src` remains a way to reduce unwanted embedding surfaces.

An application that does not need these elements can use:

~~~http
Content-Security-Policy: object-src 'none'
~~~

When the browser enforces the policy, loads falling under `object-src` are denied. That can block even objects embedded **from the same origin**. Therefore, if the system currently displays PDFs via `<object>`, verify that feature before applying it.

### Why Still Declare object-src 'none' When default-src Exists?

Compare:

~~~http
Content-Security-Policy: default-src 'none'
~~~

with:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

In the first policy, when `object-src` is absent, the browser can use `default-src 'none'` as fallback. In the second policy, the application allows various same-origin resources by default while **explicitly forbidding object/embed**.

Writing `object-src 'none'` pays off when policies evolve later: the team can open `default-src` for a legitimate need without accidentally opening embedded object elements too. It is also a standard ingredient in tight CSPs alongside `base-uri` and script restrictions.

### If the Application Genuinely Needs to Embed PDFs

Do not automatically drop protection just because a document page exists. First determine how it is presented:

| Document Presentation | Commonly Involved Directive |
|---|---|
| Regular PDF download link | Not an `object-src` request merely because the URL is a PDF |
| PDF embedded via `<object>` or `<embed>` | `object-src` |
| PDF or document embedded via `<iframe>` | Parent page's `frame-src` and other applicable restrictions |
| Using JavaScript `fetch` to retrieve PDF and render it manually | `connect-src` for fetch; auxiliary resources may involve other directives |

For example, if the product has a valid reason to keep same-origin objects:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'self'
~~~

This policy re-opens all object sources matching `'self'`, not just one specific PDF. Assess upload capabilities and content served from the same origin before choosing this. When there is no real requirement, `object-src 'none'` is an easier-to-control starting point.

### object-src Does Not Replace frame-src and frame-ancestors

These three names address different directions:

- `object-src`: sources loaded via object/embed.
- `frame-src`: iframe document sources loaded by the current page.
- `frame-ancestors`: which websites may embed **the current page** in an iframe or similar frame.

For instance, `object-src 'none'` does not equate to blocking all iframes. To restrict iframes, choose `frame-src`/`frame-ancestors` according to your actual needs.

## 4. base-uri: Protecting How the Browser Resolves Relative URLs

HTML allows declaring a base URL:

~~~html
<head>
    <base href="https://static.example.com/assets/">
</head>
<body>
    <script src="js/app.js"></script>
    <a href="help">Help</a>
</body>
~~~

In this example, relative URLs such as `js/app.js` or `help` can resolve against `https://static.example.com/assets/` instead of the document's original path. `<base>` can alter the behavior of **many relative paths**, not just scripts.

This becomes a risk when an attacker manages to inject HTML into a region of the document and influences `<base href>`. For example:

~~~html
<!-- Injected snippet in a controlled test environment -->
<base href="https://untrusted.example/">

<!-- Legitimate page elements with relative paths -->
<script src="js/app.js"></script>
<a href="account">Account</a>
~~~

If an injected `<base>` tag is accepted by the browser and takes effect, relative URLs can point elsewhere:

~~~text
js/app.js  →  https://untrusted.example/js/app.js
account    →  https://untrusted.example/account
~~~

This is *base-tag injection*: an HTML snippet that appears to contain no JavaScript can still redirect resource targets and links. Directives like `script-src` may continue blocking an unlisted script, yet altering links and relative paths can still cause errors or unintended navigation.

### base-uri 'none' and base-uri 'self'

If the application does not need `<base>` tags, the tightest setting is:

~~~http
Content-Security-Policy: base-uri 'none'
~~~

When the policy is enforced, the browser refuses to apply base URLs set by `<base>` tags. The page still keeps its default base URL from the document URL; `base-uri 'none'` does **not** mean relative URLs on the page stop working.

If the application genuinely needs a `<base href>` tag pointing to the same origin:

~~~http
Content-Security-Policy: base-uri 'self'
~~~

This policy allows base URLs matching the same origin and rejects cross-origin base URLs. However, even a base URL on **the same origin with a different path** can alter the meaning of relative links. Hence `base-uri 'none'` is usually preferable when `<base>` is not required.

| Scenario | `base-uri 'none'` | `base-uri 'self'` |
|---|---|---|
| No `<base>` in HTML | Does not affect the document's inherent relative paths | Same |
| `<base href="https://app.example.com/assets/">` when page shares same origin | Rejects the declared base | Can allow |
| `<base href="https://untrusted.example/">` | Rejects | Rejects |
| App needs base tag to serve SPA under a sub-path | Must change design or policy | Can satisfy if base URL is same-origin |

### default-src Does Not Protect base-uri

This is a **common reasoning mistake**:

~~~http
Content-Security-Policy: default-src 'none'
~~~

This policy does not create a `base-uri 'none'` rule on its own. If the application wants to block base URL changes, it must declare `base-uri` separately:

~~~http
Content-Security-Policy: default-src 'none'; base-uri 'none'
~~~

**Limitations of base-uri:** it does not create an allowlist for all links users click, does not block all outbound navigation, does not control `fetch`, and does not replace `form-action`. It only governs the document's base URL within CSP's scope.

## 5. form-action: Restricting HTML Form Submission Targets

A form can cause the browser to send data via GET or POST to a URL:

~~~html
<form method="post" action="/profile/update">
    <label>
        Display name
        <input name="displayName">
    </label>
    <button type="submit">Save</button>
</form>
~~~

For an application served at `https://app.example.com`, the target `/profile/update` is same-origin. If the application wants to keep all forms on its own origin:

~~~http
Content-Security-Policy: form-action 'self'
~~~

With this enforcing policy, a form attempting to submit to `https://untrusted.example/collect` will be blocked by CSP in supporting browsers.

### Example of Injecting a Form with an External Target

~~~html
<!-- For testing only in an environment you control -->
<form action="https://untrusted.example/collect" method="post">
    <input name="demoValue" value="sample">
    <button type="submit">Test submit</button>
</form>
~~~

With `form-action 'self'`, the browser is prohibited by policy from submitting the form to that external source. This helps when an HTML injection bug introduces a spoofed form or accidentally redirects data elsewhere.

**However, `form-action` does not remove the injected form from the UI.** The spoofed form can still render; users can still be misled by page content. Moreover, if an attacker finds a same-origin endpoint that accepts and forwards data unexpectedly, `form-action 'self'` cannot validate that endpoint's business logic.

### form-action Also Evaluates Targets from the formaction Attribute

Not only the `action` attribute on `<form>` determines the submission target. A submit button can declare an alternate target:

~~~html
<form method="post" action="/orders/confirm">
    <input name="orderId" value="123">
    <button type="submit">Confirm</button>
    <button
        type="submit"
        formaction="https://untrusted.example/collect">
        Send elsewhere
    </button>
</form>
~~~

When a user clicks the second button, the submission uses the button's `formaction` URL rather than the form's default `action`. CSP `form-action` governs the **actual submission target**, so test UI branches using `formaction` as well.

### form-action 'none', 'self', and Source Lists

| Policy | Meaning | When Appropriate |
|---|---|---|
| `form-action 'none'` | Forbids all form submission targets under CSP | Page uses no forms at all |
| `form-action 'self'` | Only allows same-origin submissions | Login, profile updates, internal forms |
| `form-action 'self' https://payments.example.net` | Allows same origin and specific payment source | Payment-integrated forms with vetted targets |
| `form-action` omitted | No form target restriction imposed by this directive | Assess risk; do not infer from `default-src` |

Avoid overly broad rules like:

~~~http
Content-Security-Policy: form-action https:
~~~

It can accept far more HTTPS targets than actually needed. Using HTTPS is a necessary condition for secure transport, not proof that every HTTPS host is a trusted submission target.

### Login, Payment, and Redirect Flows

If the application has a form that POSTs directly to an SSO or payment provider on another origin, `form-action 'self'` can block that form submission. Identify the **actual POST target**, then open only the exact needed origin after review.

An OAuth/OIDC flow using only browser redirects does not necessarily require adding the provider to `form-action`, since `form-action` governs **form submissions**, not every page redirect. Conversely, a SAML POST binding using an auto-submitting form to an identity provider may require a cross-origin form target.

**Note on redirects after submission:** how browsers check `form-action` across steps in a redirect chain varies in compatibility details across browsers/versions. Do not treat `form-action` as an absolute anti-leak mechanism across all redirect chains. The application must still validate redirect endpoints and destination URLs server-side.

## 6. Distinguishing form-action from connect-src, CORS, and CSRF

The following mechanisms all relate to HTTP, yet control different things:

| Mechanism | Primary Restriction | Example |
|---|---|---|
| CSP `form-action` | Target of the document's **HTML form** submissions | `<form action="...">` and `formaction` |
| CSP `connect-src` | Script-initiated connections like `fetch`, XHR, WebSocket | `fetch("https://api.example.com")` |
| CORS | Whether JavaScript on origin A can read cross-origin responses from server B | API returns `Access-Control-Allow-Origin` |
| CSRF protection | Whether the server ensures state-changing operations come from valid requests | CSRF tokens, server-side request validation |
| `SameSite` cookie | When cookies are sent in cross-site contexts | User session cookie |

Compare two ways of sending data:

~~~html
<form action="https://payments.example.net/submit" method="post">
    <button type="submit">Pay</button>
</form>
~~~

~~~javascript
fetch("https://api.example.net/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ orderId: 123 })
});
~~~

HTML forms are governed by `form-action`; `fetch` requests are governed by `connect-src`. A source list in one directive **does not automatically open** the source list of the other. If the backend API grants CORS successfully yet CSP `connect-src` blocks the connection, JavaScript still cannot establish the desired connection under the page's policy.

**Crucially:** `form-action 'self'` is not a server-side CSRF defense. Another malicious site can attempt to submit a form to your server from its own origin; CSP on **your page** does not apply to the attacker's page. The server still needs CSRF protection, proper cookies, and business-logic checks for state-changing operations.

## 7. Why Should These Three Directives Be Used Together?

Consider an application with an HTML injection flaw in a comment area:

~~~mermaid
flowchart TD
    A[Untrusted data rendered as HTML] --> B{Injected content}
    B --> C[object or embed]
    B --> D[cross-origin base href]
    B --> E[cross-origin form action]
    C --> F[object-src none blocks embedded loads]
    D --> G[base-uri none blocks base URL]
    E --> H[form-action self blocks cross-origin submit]
    F --> I[Additional defense layers]
    G --> I
    H --> I
    I --> J[Escaping/Sanitization, URL control, CSRF, session, CORS]
~~~

Each directive narrows a different surface:

- `object-src 'none'`: prevents object-style embedded content from running.
- `base-uri 'none'`: prevents a `<base>` element from changing the document's base URL.
- `form-action 'self'`: prevents forms from submitting directly to targets outside the source list.

However, none of these directives guarantees injected HTML will not appear. Nor do they automatically govern every navigation, image load, script-initiated data transfer, or server behavior. An authorized script can still call APIs allowed by `connect-src`; a same-origin form can still submit to an endpoint with buggy logic. **CSP is a supplementary defense layer, not an HTML filter or business-logic control.**

### Simultaneous Base and Form Injection Scenario

Suppose a page has a form using a relative URL:

~~~html
<form action="submit" method="post">
    <input name="memo">
    <button type="submit">Submit</button>
</form>
~~~

An active `<base>` tag can affect how the relative URL resolves, so `base-uri` and `form-action` reinforce each other:

1. `base-uri 'none'` prevents a base tag from altering resolution.
2. `form-action 'self'` restricts form submission targets even if a URL changes via another path.
3. Server protection verifies CSRF tokens, user permissions, form field values, and any redirect URLs.

Do not rely on just one step while skipping the rest.

## 8. Designing Policies Around Real Requirements

Suppose dashboard `https://app.example.com` has:

- Scripts/CSS/images/fonts served from the same origin.
- Login and account update forms submitting to the same origin.
- No need for `<base>`.
- No object/embed elements for embedding files.
- One API `https://api.example.net` called via `fetch`.
- No other pages allowed to frame the dashboard.

Reference policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

This is an **illustrative policy**, not a fixed answer for every application. It assumes the frontend needs no inline JavaScript/CSS and uses no external frames or media. If real needs exist, inventory and add sources to the appropriate directives.

| Product Change | Which Directive to Review? | What Not to Do |
|---|---|---|
| Add PDF viewer via `<object>` | `object-src` or switch presentation method | Open `object-src *` across the whole site |
| Change asset paths with `<base>` | `base-uri` and relative URLs | Remove `base-uri` completely without risk assessment |
| SAML form POST to identity provider | `form-action` for the exact IdP origin | Open `form-action https:` |
| Call another API with `fetch` | `connect-src` and API CORS | Edit `form-action` to fix fetch errors |
| Add help iframe | `frame-src`; may also need to check the framed page's policy | Assume `object-src` authorizes iframes |
| Let partner embed dashboard | `frame-ancestors` | Assume `frame-src` controls who embeds you |

### Choosing base-uri 'self' Instead of 'none'

Some frontends use:

~~~html
<base href="/portal/">
~~~

to anchor relative URLs in an application served under `/portal/`. In this case, `base-uri 'none'` can break intended URL resolution. `base-uri 'self'` is an option if the base URL only points to the same origin and the application has assessed its effect on links.

Better yet, if the base tag is not needed, use root-relative path URLs (e.g., `/portal/js/app.js`) or URLs generated cleanly by the template framework, and keep `base-uri 'none'`.

## 9. Configuration with Spring Security Servlet

In Spring MVC/Servlet, use `SecurityFilterChain` and `HttpSecurity.headers(...).contentSecurityPolicy(...)`. The directive string below is chosen by the application:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    private static final String CSP_POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "style-src 'self'; " +
        "img-src 'self'; " +
        "font-src 'self'; " +
        "connect-src 'self' https://api.example.net; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'; " +
        "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );

        // Configure authorization, CSRF, CORS, session, etc. per application
        // needs. CSP does not automatically replace these mechanisms.
        return http.build();
    }
}
~~~

After an HTML page request traverses this chain, the response is expected to carry `Content-Security-Policy`. Spring Security does not infer valid URLs from templates or choose a complete CSP on the application's behalf.

### Alternative Configuration with ContentSecurityPolicyHeaderWriter

In the Servlet stack, a project can register the writer directly:

~~~java
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

ContentSecurityPolicyHeaderWriter writer =
    new ContentSecurityPolicyHeaderWriter(
        "default-src 'self'; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'"
    );

http.headers(headers -> headers.addHeaderWriter(writer));
~~~

This is an **alternative approach** to the CSP DSL config within the same chain. Do not attach the same CSP twice. If a proxy or another config returns an additional enforcing CSP, the browser can apply multiple policies simultaneously; resources must satisfy the relevant restrictions in all policies.

### Note on Multiple SecurityFilterChain Beans and Error Pages

In an application with multiple `SecurityFilterChain` beans, verify which chain actually handles `/login`, `/account/**`, and important HTML pages. A CSP header attached on the `/api/**` chain **does not automatically apply** to HTML served by another frontend server.

If error pages are returned by a reverse proxy, container, or another service, inspect the final HTML response. Looking only at headers from a JSON API or a redirect response is insufficient to confirm the policy protecting the document users see.

## 10. Configuration with Spring Security Reactive/WebFlux

With WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`:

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
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.net; " +
            "object-src 'none'; " +
            "base-uri 'none'; " +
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

Configuration APIs differ between Servlet and Reactive, yet the meaning of the three directives is **identical on the browser side**. In WebFlux as well, identify which service returns HTML; if the frontend is served from a CDN while Spring only provides JSON, the HTML document's CSP must be emitted where HTML is served.

## 11. Report-Only: Observing Conflicts Before Blocking

In a live application, immediately turning on `base-uri 'none'` or `form-action 'self'` might break pages using `<base>` or a valid SSO form. You can test the policy using:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

However, distinguish **Report-Only support across directives and browsers**. Certain navigation checks or non-fetch directives differ in reporting support compared to scripts/styles. For instance, `frame-ancestors` does not take effect in Report-Only the same way as an enforced policy in many cases. Do not treat "seeing no reports" as proof that `base-uri` or `form-action` has been exhaustively tested.

Report-Only mode does not block violating behavior by itself; actual blocking enforcement must be verified with the `Content-Security-Policy` header in a controlled environment. To receive reports over HTTP, design an endpoint and `report-uri`/`report-to` matching browser support. DevTools Console/Issues can assist manual observation.

Recommended workflow:

1. Inventory pages containing `<base>`, `<object>`/`<embed>`, and cross-origin form submissions.
2. Put the candidate policy into Report-Only to collect signals, testing target browsers and real business flows.
3. Update templates or open exact legitimate sources; avoid broad sources like `*` or `https:`.
4. Enable enforced CSP in a test environment; confirm forms, embedded documents, and relative URLs still work properly.
5. Roll out in a controlled manner and continue checking actual HTML responses.

## 12. Server-Side Testing: Verifying HTTP Headers Are Returned Correctly

Before testing in the browser, you can verify Spring Security emits the expected policy.

### Servlet with MockMvc

Assuming the application has the `/dashboard` HTML route and Spring Security filters enabled in test config:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("object-src 'none'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("base-uri 'none'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("form-action 'self'")
    ));
~~~

### Reactive with WebTestClient

~~~java
// Inside a WebFlux test class with WebTestClient and HTML route /dashboard.
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*object-src 'none'; base-uri 'none'; form-action 'self'.*"
    );
~~~

Checking with `valueMatches` here assumes the directive order matches the sample config. If the policy is built differently, assert individual substrings or parse the header to avoid unnecessary order coupling. Server tests only prove the header is emitted; **they do not prove the browser blocked any behavior**.

## 13. Browser Testing per Directive

To verify, create a demo page in an environment you control; never send real sensitive data to test domains. With the policy:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

test these behaviors:

| Test | Expected Outcome Under CSP | Where to Inspect |
|---|---|---|
| `<object data="/documents/demo.pdf">` | Blocked by `object-src 'none'` even if same-origin | Console/Network |
| `<embed src="/documents/demo.pdf">` | Blocked by `object-src 'none'` | Console/Network |
| `<base href="https://untrusted.example/">` | That base URL is not applied | Console and how relative URLs resolve |
| `<base href="/portal/">` | Not applied due to `base-uri 'none'` | Inspect base URL |
| Form POST to `/profile/update` | Allowed by CSP | Network and server |
| Form POST to `https://untrusted.example/collect` | Blocked by `form-action 'self'` | Console/Network |
| Button with `formaction="https://untrusted.example/collect"` | Blocked upon submission | Console/Network |
| `fetch("https://untrusted.example/api")` | Governed by `connect-src`/CORS, not decided by `form-action` | Console/Network |
| Cross-origin iframe | Decided by `frame-src` or corresponding fallback; not `object-src` | Console/Network |

For `base-uri`, a useful check is inspecting the base URL applied by the browser to the document after testing a base tag:

~~~javascript
// Only for use in a controlled demo page:
console.log(document.baseURI);
~~~

If `base-uri 'none'` is active, a policy-violating `<base href>` must not change the base URL. Note that browsers can handle `<base>` tag ordering in HTML specifically; for consistent testing, build separate demo pages with/without a base tag from initial load rather than only injecting multiple base tags after page load.

### Repeatable Testing Steps

1. Open DevTools → Network, select the **HTML document** request, and inspect the complete `Content-Security-Policy` header actually received.
2. Isolate each object/embed, base tag, and form submission scenario to avoid overlapping effects.
3. Watch Console/Issues and Network; record the directive causing the block and the request status.
4. Compare against a valid same-origin case. A CSP-permitted action can still fail due to HTTP 404/500, CSRF tokens, authorization, or server logic.
5. Test on the browsers the application supports, especially form submission flows leading to redirects or SSO/payment integrations.
6. Behind a proxy/CDN, inspect the final response: another CSP might be enforced simultaneously.

A demo page using `form-action 'none'` will fail to submit any form under CSP, including a same-origin login form. So do not switch to `'none'` on a page containing forms merely to be "strictest."

## 14. Common Operational Conflicts

| Symptom | Cause to Check | Resolution |
|---|---|---|
| PDF viewer via `<object>` is blank | `object-src 'none'` blocks object | Switch presentation method or evaluate minimal source opening |
| SPA loads wrong assets after enabling CSP | Legitimate `<base href>` rejected by `base-uri 'none'` | Use root-relative URLs or consider `base-uri 'self'` |
| Relative links point to an unfamiliar domain | Injected base tag or wrong URL logic | Check `base-uri`, HTML escaping, and DOM/templates |
| Internal login form fails to submit | `form-action 'none'` or another policy blocks it | Set `form-action 'self'` if architecture matches |
| SAML/SSO POST or payment form fails | `form-action 'self'` disallows external target | Allow exact IdP/payment origin after verification |
| External form blocked yet `fetch` still runs | `form-action` does not govern fetch | Check `connect-src` and CORS |
| Same-origin form submits yet server returns 403 | CSRF token, authorization, or server logic | Check CSRF/permissions; do not loosen CSP arbitrarily |
| `default-src 'none'` set yet forms submit externally | `form-action` does not inherit `default-src` | Declare `form-action` explicitly |
| CSP present on JSON API, yet HTML is unconstrained | CSP placed on wrong origin/response scope | Place policy where HTML is served |
| Form blocked even though one policy allows it | Multiple enforcing CSPs on the same response | Inspect all headers from Spring and proxy |
| Only warnings appear while behavior still happens | Likely using Report-Only | Distinguish headers and test with enforcement in test env |
| Form redirects to unexpected URL | Backend redirect or URL manipulation outside CSP scope | Audit redirects, server allowlists, and browser behavior |

### Three Mistakes to Avoid

**Mistake 1 — `default-src 'none'` is enough.** This policy can cause object fallbacks to be blocked, yet creates no restriction for `base-uri` and `form-action`. Both directives must be declared explicitly.

**Mistake 2 — `form-action` is CSRF protection.** Your page's CSP can stop *your page* from submitting forms to external targets, yet cannot stop another website from sending forged requests to your server. Server-side CSRF protection and proper cookie/session design are still required.

**Mistake 3 — `object-src` is `frame-src`.** Embedding a PDF via object, loading an iframe, and preventing others from framing the current page are distinct operations. Choose `object-src`, `frame-src`, and `frame-ancestors` matching the resource direction.

## 15. Capstone Practice Exercise

**Context:** Build a Spring Boot dashboard with a same-origin profile update form, a relative help link, and a document download button. Also simulate a page with a form submitting to an SSO provider on a separate origin. The task is to block content injection vectors while keeping legitimate functionality intact.

1. Configure CSP starting with `default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'`. Check the HTTP header on HTML responses with MockMvc or WebTestClient.
2. Test `<object>`/`<embed>` loading a same-origin PDF. Explain why it is still rejected, then compare with a regular PDF download link.
3. On a dedicated test page, inject `<base href="https://untrusted.example/">`, then inspect `document.baseURI` and the relative link's target URL. Compare against a page without CSP or with a test-env policy allowing a specific base.
4. Create two forms: one submitting to `/profile/update`, one submitting to `https://untrusted.example/collect`. Verify via Network and Console rather than guessing outcomes from code.
5. Add a button with `formaction` pointing externally and verify `form-action` governs that submission target too.
6. Test an SSO POST-form flow to a configured IdP in the learning environment; add the exact IdP origin to `form-action` rather than opening `https:`.
7. Test a cross-origin `fetch` request; explain the separate roles of `connect-src` and CORS without altering `form-action` for fetch errors.
8. Submit a valid same-origin form missing a CSRF token in an environment requiring CSRF; explain why CSP permits the request while the server still rejects it.
9. Repeat the configuration in Spring Security Reactive/WebFlux; compare response headers and browser behavior, then identify which layer must emit CSP if HTML is served by a CDN.

**Self-assessment questions:**

1. Why can `object-src 'none'` block a PDF embedded with `<object>` while saying nothing about a PDF fetched via a download link?
2. Does `default-src 'none'` automatically block `<base>` tags and cross-origin form submissions?
3. When should you choose `base-uri 'none'`, and when should `base-uri 'self'` be considered?
4. Which URLs can an accepted `<base>` tag alter resolution for?
5. Does `form-action 'self'` apply when a submit button uses the `formaction` attribute?
6. Why does `form-action` neither replace CSRF tokens nor control `fetch`?
7. Which directive may need updating for a SAML form that POSTs directly to a cross-origin IdP?
8. When using `object-src 'none'`, which additional directive must you check if the product uses iframes?
9. If a page remains blocked even though you see a CSP allowing it, which header sources should you inspect?

## 16. Key Takeaways

**`object-src`, `base-uri`, and `form-action` protect three distinct surfaces**: loading objects/embeds, altering base URLs, and submitting forms. `object-src` can fall back from `default-src`, whereas `base-uri` and `form-action` **do not inherit** `default-src`, so they must be configured directly.

For an application using no objects or base tags and only internal forms, a clear starting point is `object-src 'none'; base-uri 'none'; form-action 'self'`. If cross-origin PDF viewers, SSO, or payment flows exist, open only the exact vetted sources and verify in real browsers. In Spring Security Servlet/WebFlux, the application supplies the policy, Spring Security emits the header on HTML responses, and the browser enforces it. CSP is a supplementary defense layer alongside HTML escaping/sanitization, CSRF, CORS, security headers, HSTS, HTTP firewall, and session protection.
