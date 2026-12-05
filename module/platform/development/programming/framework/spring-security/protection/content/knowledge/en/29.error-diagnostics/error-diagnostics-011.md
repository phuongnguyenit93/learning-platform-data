# CSP Breaking Functionality or Nonce Mismatching Template

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Common Incident: Page Loads, Yet Functionality Suddenly Stops Working

A Spring Boot app serves a checkout page over HTTPS. After the security team rolls out Content Security Policy (CSP), HTML still returns HTTP 200, yet the order confirmation button stops responding. In the DevTools Console, a message like this appears:

~~~text
Refused to execute inline script because it violates the following
Content Security Policy directive: "script-src 'self' 'nonce-M2F...='".
~~~

Another inspection reveals the response header:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-abc123'; object-src 'none'; base-uri 'self'
~~~

While the rendered HTML contains:

~~~html
<script nonce="xyz789">
  initializeCheckout();
</script>
~~~

This is a **nonce mismatch**: the nonce in the CSP response header does not match the nonce on the script tag expected to execute. The browser blocks the script **even though the HTML is valid, the server returned 200, and the user is logged in**.

However, not every functional failure after deploying CSP is caused by a nonce. An app can break because:

- `connect-src` disallows the API/WebSocket;
- `script-src` disallows a CDN-loaded library;
- `style-src` blocks inline styles;
- `img-src` disallows external images;
- `frame-src` blocks a payment iframe;
- `form-action` blocks form submission to an identity provider;
- a proxy injects a second stricter CSP or serves cached HTML carrying an old nonce;
- frontend code uses `onclick=`, `eval`, or dynamic script strings disallowed by CSP.

**Diagnostic objective:** pinpoint **the exact directive** blocking **which exact resource/behavior**, and when using nonces, prove that **the CSP header nonce and the HTML nonce belong to the exact same HTTP document response**.

### After This Lesson, You Will Be Able To

1. Use browser Console, Network, `SecurityPolicyViolationEvent`, and Report-Only to classify CSP violations.
2. Distinguish CSP blocking from CORS, CSRF, HSTS, authentication, firewall, network, or JavaScript runtime errors.
3. Generate cryptographically strong, per-**document-response** random nonces, sharing one single value from header to template.
4. Integrate CSP nonces in Spring Security Servlet/MVC/Thymeleaf and Reactive/WebFlux without emitting conflicting CSP policies.
5. Investigate CDNs, gateways, ESI/fragment caching, SSR hydration, proxy/security header rewrites, and HTTP caching.
6. Write positive and negative tests with MockMvc, WebTestClient, Playwright, and an incident runbook.

## 2. CSP Is a Browser-Enforced Policy, Not an HTTP Status Code

CSP is typically sent in the response header of an **HTML document**:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

This policy allows loading JavaScript from the same origin while blocking most inline scripts because `script-src 'self'` **does not automatically allow inline scripts**.

~~~html
<!-- Allowed under script-src 'self' -->
<script src="/assets/app.js"></script>

<!-- Blocked without a matching nonce/hash/exception -->
<script>startApp();</script>
~~~

The browser enforces CSP over actions within policy scope even when the server returns 200, a full response body, and valid cookies/session. It does not mutate the DOM, send CSRF tokens for the frontend, or decide whether the user is authorized to call an API.

~~~mermaid
flowchart TD
    A[Spring or gateway returns HTML and CSP] --> B[Browser parses CSP]
    B --> C{Load script, style, connect, frame, form...?}
    C --> D{Effective directive for action?}
    D -- Allow --> E[Browser proceeds]
    D -- Block --> F[Console/CSP violation and feature may break]
    F --> G[Identify directive, blockedURI, policy, and response owner]
    G --> H[Fix policy or frontend design without disabling protection]
~~~

### Do Not Confuse "Request Blocked" with "Server Already Processed"

- When CSP `connect-src` blocks a `fetch` pre-network, **the request may never have reached Spring**.
- When CORS blocks reading a response, the actual request may **have already reached the server and mutated data**.
- When CSRF returns 403, Spring Security received the request and refused the operation.

These three failures have different consequences and fixes. Never unconditionally retry a payment POST merely because `fetch` threw an error.

## 3. CSP Enforcement vs. Report-Only: Same Syntax, Different Impact

Enforcing mode:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-r4nd0m...'; object-src 'none'
~~~

Observation mode:

~~~http
Content-Security-Policy-Report-Only: script-src 'self' 'nonce-r4nd0m...'; object-src 'none'
~~~

| Observation | Enforce CSP | CSP Report-Only |
|---|---|---|
| Policy violation | Browser can **block** the action | Browser **does not block solely from the report-only policy** |
| Console | Refusal/blocked message | Typically "would be blocked" wording |
| `SecurityPolicyViolationEvent.disposition` | `enforce` | `report` |
| Report endpoint | Configurable | Configurable |
| Impact on features | Can break features if policy is incompatible | Does not block on its own |

**A single response can carry both enforce and report-only headers simultaneously.** If a script is blocked, do not blame Report-Only when another enforce policy is also active. To know which policy blocked, inspect **all CSP headers received by the browser**.

### Safe Rollout Process

1. Draft a candidate policy with explicit resource scopes.
2. Run Report-Only across browser routes and inspect real violation reports.
3. Fix frontend code where feasible; allowlist only trusted sources.
4. Test critical workflows: login, logout, upload, checkout, forms, embeds, APIs, WebSockets.
5. Roll out enforcement via canary/per-route; retain positive and negative security tests.
6. Monitor post-deploy; do not treat every report as a reason to widen CSP.

## 4. Reading a CSP Violation: What Was Blocked, and Under Which Directive?

The browser Console might report:

~~~text
Refused to connect to 'wss://events.example.net/socket'
because it violates "connect-src 'self' https://api.example.com".
~~~

Do not look at `script-src` here. The blocked action is a WebSocket connection, and the relevant directive is `connect-src`.

| Data | Role |
|---|---|
| `effectiveDirective` | Directive the browser actually enforced for the violation, e.g. `script-src-elem` or `connect-src` |
| `violatedDirective` | Directive reported per spec/browser formatting |
| `blockedURI` | Blocked source; may be truncated by the browser for privacy |
| `sourceFile`/`lineNumber` | Relevant location; does not always point to the root cause |
| `originalPolicy` | Policy that triggered the violation |
| `disposition` | `enforce` or `report` |
| Console message | Quick hint, though wording varies by browser |

**Do not merely read "Refused to…" and widen `default-src *`.** Determine the effective directive and fallback chain: e.g. `script-src-elem` can fall back to `script-src`, and `connect-src` falls back to `default-src` when omitted.

### Diagnosing Directly from Network

In DevTools:

1. Select the **HTML document response** to read CSP headers, not an API/JS response.
2. Check whether the response carries **one or multiple CSP headers** from Spring/proxy/CDN.
3. Check whether the script/style/API resource shows a network request. An absent request may have been blocked pre-network by CSP.
4. Inspect the actual URL/Origin/Content-Type/redirect chain and matching Console error.
5. If the browser still errors after a fix, check HTML/CDN caching and service workers.

## 5. Matching the Broken Behavior to the Right Directive

| Feature | Commonly Involved Directive | Signals / What to Check |
|---|---|---|
| Inline JavaScript in HTML | `script-src`/`script-src-elem` | Nonce/hash, inline script, CSP violation |
| `onclick="..."` or script attributes | `script-src-attr` (fallback) | Nonce on `<script>` **does not allow** inline handlers |
| CDN script | `script-src-elem`/`script-src` | Exact script origin, integrity, redirects |
| `eval()`, `new Function()` | `script-src` | Eliminate `eval` instead of enabling `'unsafe-eval'` |
| Inline `<style>` | `style-src-elem`/`style-src` | Style-tag nonce if policy permits |
| `style="..."` | `style-src-attr` | Nonce on `<style>` does not cover style attributes |
| CDN CSS | `style-src-elem`/`style-src` | Stylesheet origin/CORS if relevant |
| `fetch`, XHR, EventSource | `connect-src` | HTTPS API origin; CORS still checked separately |
| WebSocket | `connect-src` | `wss:` endpoint and browser support |
| Images, data URLs | `img-src` | Whether host or `data:` is genuinely needed |
| Fonts | `font-src` | Font host and CORS requirements per browser |
| Payment/SSO iframe | `frame-src` | Whether parent page permits embedding the iframe |
| Page embedded inside an iframe | `frame-ancestors` | Policy on the **child page's response** |
| Form submission to IdP | `form-action` | Actual form destination and redirects |
| Document base URL | `base-uri` | Whether `<base>` is allowed |
| Worker/script worker | `worker-src` (matching fallback) | Worker URL, blob worker |

**No single directive fixes every feature.** If `script-src` is valid while WebSocket fails, adjust `connect-src`. If the parent page's CSP allows `frame-src` while the child returns `frame-ancestors 'none'`, the parent still cannot embed it.

## 6. Where Does a CSP Nonce Actually Apply?

Example CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-kTnS7VbYz80yA3m93E1Jqw=='; object-src 'none'
~~~

HTML:

~~~html
<script nonce="kTnS7VbYz80yA3m93E1Jqw==">
  window.appStarted = true;
</script>
~~~

When the nonce matches the policy and the script element carries that matching nonce, the browser lets that inline script execute. A nonce is **a value matched by the browser between the document's policy and a script/style element**; it is not an authentication token and **is unrelated to CSRF tokens**.

### What a Nonce Does NOT Do

- It does not automatically permit inline event handlers like `onclick=` or `javascript:` URLs.
- It does not allow inline `style=` attributes without an appropriate `style-src-attr` policy.
- It does not let `fetch` bypass `connect-src` to arbitrary domains.
- It does not replace server authorization, CSRF, cookie protections, CORS, or input sanitization.
- It does not let a script bypass a **second enforced CSP policy** that forbids it.
- It must never be used as a login secret or anti-CSRF code.

### Nonces Can Cover Style Elements, But Need a Style Policy

~~~http
Content-Security-Policy: script-src 'self' 'nonce-N'; style-src 'self' 'nonce-N'
~~~

~~~html
<script nonce="N">startApp();</script>
<style nonce="N">.dialog{display:block}</style>
~~~

This is a conceptual syntax example; production requires an unpredictable random nonce. If you declare the nonce only in `script-src`, putting that same nonce on `<style>` **does not permit inline CSS**.

## 7. Why Nonces Must Be Fresh and Unpredictable per HTML Response

A CSP nonce needs high entropy, generated with a cryptographically secure RNG so an attacker cannot predict it when attempting script injection. A standard approach is **at least 128 random bits** per document response, Base64-encoded.

~~~java
import java.security.SecureRandom;
import java.util.Base64;

final class CspNonceFactory {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String newNonce() {
        byte[] bytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
~~~

**Wrong:**

~~~java
// Never use a fixed value across responses.
private static final String CSP_NONCE = "fixed-nonce";

// Never use session ID / CSRF token as a nonce.
String cspNonce = session.getId();

// Never use Math.random() / weak random UUIDs lacking
// required entropy as a CSP nonce shortcut.
~~~

The nonce must be generated fresh per **document-bearing response**, not once at startup or once per login session. Never put long-lived nonces in publicly cached HTML.

### Why "Secret Nonce" Does Not Mean Hidden from the Page Itself

A valid nonce must appear in the HTML so the browser can compare it. The goal is **preventing attackers from predicting or injecting the right nonce before the response is built**, and stopping malicious markup from getting a nonce via user-controlled inputs. It is not a secret key persisted across requests. Avoid logging nonces/headers or exposing nonces to APIs/URLs unnecessarily, without treating the nonce like a password.

### CSP Nonces Do Not Compensate for XSS Rendering Bugs

If the app lets untrusted data control HTML attributes, inject valid script tags, or tamper with DOM nodes carrying an allowed script's nonce, CSP may not prevent all XSS. Continue escaping templates, sanitizing permitted HTML, avoiding DOM injection, and reviewing script loaders/trusted code.

## 8. Four Common Causes of Nonce Mismatch

~~~mermaid
flowchart TD
    A[Header nonce mismatches script nonce] --> B{Where was nonce generated?}
    B --> C[Header writer generates A, template generates B]
    B --> D[HTML rendered in an earlier/different request context]
    B --> E[CDN/SSR fragment caches HTML with old nonce]
    B --> F[Proxy adds a second CSP or edits header]
    C --> G[Use a single nonce source per document response]
    D --> G
    E --> H[Never cache mismatched nonce HTML; align fragments]
    F --> I[Designate one CSP owner; inspect all policies]
~~~

### 8.1. Header and Template Call Generators Independently

~~~java
// Anti-pattern: generates two different values.
String headerNonce = CspNonceFactory.newNonce();
String templateNonce = CspNonceFactory.newNonce();
~~~

If CSP has A while HTML has B, script B is blocked. Generate A **once per response**, store A in request/exchange attributes, and use A for **both the CSP header and the template**.

### 8.2. Storing the Nonce in the Session

Reusing a session-scoped nonce across multiple pages violates per-response freshness. Session cookies and CSP nonces have different lifecycles and purposes.

### 8.3. HTML and Header Cached Independently

A CDN might cache HTML with nonce A while Spring/edge emits a fresh CSP header with nonce B. Or an ESI/SSR fragment holding an old script nonce gets composed into a new HTML document. These cases **must not be fixed by making the nonce static**.

### 8.4. Multiple Enforced Policies

Spring returns a policy with nonce A; a gateway appends a policy with nonce B. The browser enforces **each enforce policy**, so scripts with nonce A can still be blocked by policy B. Never compare the nonce only against the first policy.

## 9. Which Response's CSP Actually Controls a Page?

Normally, the CSP header on the **HTML document response** constrains resources loaded/executed by that document. A CSP header on `/assets/app.js` alone does not replace the policy of the HTML document loading it.

| Response | Purpose of Inspection |
|---|---|
| `GET /dashboard` returning HTML | **CSP actually governing the document** |
| `GET /assets/app.js` returning JavaScript | MIME type, `nosniff`, cache, CORS/cross-origin resource behavior |
| `GET /api/data` returning JSON | HTTP status, CORS if cross-origin, cache/CSRF/auth |
| `GET /payment/iframe` returning HTML | CSP of the iframe document, including the iframe's own `frame-ancestors` |
| `GET /error` returning HTML | CSP may differ if rendered by an error handler/proxy |

If a scanner flags only "missing CSP" on JS files while HTML has a valid policy, that may be a context-free check. Conversely, if the HTML response carries a CSP nonce yet the template renders a different value, the bug is real.

### Separate Header CSP from Meta CSP

An HTML document might include:

~~~html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; script-src 'self'">
~~~

However, meta CSP is more limited than an HTTP response header, lacking support for directives like framing or reporting. If the server also emits a CSP header, both restrictions apply together. **Prefer managing CSP via HTTP headers**, and check for leftover meta tags if migrating CSP from frontend to backend.

## 10. Servlet: One Nonce per Response Stored in a Request Attribute

For Spring Security Servlet, you can use a dedicated filter:

1. Generate a nonce with `SecureRandom` once per document response.
2. Store the nonce in an `HttpServletRequest` attribute.
3. Emit **one** CSP header using that exact nonce.
4. Controller reads the request attribute and passes it to the template.
5. Template merely **reuses** the received nonce without generating another.

### Illustrative Scoped Filter

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.web.filter.OncePerRequestFilter;

public final class CspNonceServletFilter extends OncePerRequestFilter {

    public static final String NONCE_ATTRIBUTE = "cspNonce";
    private static final SecureRandom RANDOM = new SecureRandom();

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        // Illustrates a single lab HTML document route only.
        return !"/csp-lab".equals(request.getServletPath());
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        String nonce = Base64.getEncoder().encodeToString(bytes);

        request.setAttribute(NONCE_ATTRIBUTE, nonce);
        response.setHeader(
            "Content-Security-Policy",
            "default-src 'self'; " +
            "script-src 'self' 'nonce-" + nonce + "'; " +
            "script-src-attr 'none'; " +
            "style-src 'self'; " +
            "connect-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "frame-ancestors 'none'"
        );

        // For HTML documents with per-response nonces: avoid shared caching.
        response.setHeader("Cache-Control", "no-store");
        chain.doFilter(request, response);
    }
}
~~~

**This is a teaching fixture**, not a universal CSP library for all routes. Review configuration against your actual frontend and rendering pipeline:

- `/csp-lab` is just the lab HTML route. Production must cover every dynamic HTML document containing inline scripts that need nonces.
- `getServletPath()` can differ from the public path when using servlet context paths, forwarded prefixes, or reverse proxies. Test **the path the servlet receives**, not only the browser URL.
- Never automatically emit nonce CSPs on JS files, JSON, or long-cached CDN assets.
- This filter is the **sole** CSP header owner for the route; do **not** also attach another nonce CSP via `ContentSecurityPolicyHeaderWriter` or a gateway on the same response.
- If a downstream filter/handler overwrites CSP, it can wipe out the generated nonce. Test the final response header, not just filter logs.

### Why Never Store the Nonce in a Static Field?

Because a static field persists across requests. Only `SecureRandom` should be a shared static generator; **the emitted nonce value must be freshly created** for each document response.

## 11. Servlet: Registering the Filter in the Right SecurityFilterChain

With a single Servlet chain for the lab:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.HeaderWriterFilter;

@Configuration
public class CspLabSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/csp-lab", "/assets/**").permitAll()
            .anyRequest().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());

        http.addFilterBefore(
            new CspNonceServletFilter(),
            HeaderWriterFilter.class
        );

        // HSTS, nosniff, framing, and other default headers stay enabled.
        // Do not configure a second CSP writer for /csp-lab.
        return http.build();
    }
}
~~~

**Why register it this way?** The filter lives inside the security chain, generating the nonce before downstream filters and handlers/templates need it. `HeaderWriterFilter` runs at its own position for default security headers; the illustrative filter writes CSP once for the lab route. You do not need to disable default security headers merely because the app emits its own CSP.

### Avoiding Double Registration of Servlet Filters

If you declare `@Bean CspNonceServletFilter` (letting the servlet container auto-register it) AND also call `http.addFilterBefore(filter, ...)` on the Spring Security chain, the filter can run twice along two paths. In this example, the filter **is instantiated with `new` and registered solely in the security chain**. If your architecture needs bean injection, control container registration or disable auto-registration per your Spring Boot version.

### Note on Multiple Chains

If an API chain at `@Order(1)` matches `/api/**` and a web chain at `@Order(2)` matches HTML, register the filter on the **web chain that actually handles `/csp-lab`**. Calling `permitAll()` inside an unmatched chain will never deliver the nonce to the template.

### Never Use web.ignoring for Document Routes Needing CSP

If `/csp-lab` is excluded via `web.ignoring()`, filters wired inside Spring Security will not run and templates may receive a null nonce. Prefer `permitAll()` for public documents needing security headers rather than bypassing the chain just to render HTML.

## 12. Servlet MVC: Passing the Exact Request Nonce into Thymeleaf

The lab controller reads the attribute placed earlier:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class CspLabController {

    @GetMapping("/csp-lab")
    public String page(HttpServletRequest request, Model model) {
        Object nonce = request.getAttribute(
            CspNonceServletFilter.NONCE_ATTRIBUTE
        );

        if (!(nonce instanceof String)) {
            throw new IllegalStateException(
                "CSP nonce filter did not run for this document"
            );
        }

        model.addAttribute("cspNonce", nonce);
        return "csp-lab";
    }
}
~~~

The lab deliberately **fails closed** if the nonce is missing: never render an inline script lacking a nonce while pretending the page is properly protected. In production, design clean error handling without leaking stack traces or nonces in error responses.

### Thymeleaf Template: Using the Supplied Value

In `csp-lab.html` (illustrative content only; this lesson does not create the file):

~~~html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>CSP lab</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <button id="confirm" type="button">Confirm</button>

  <script th:attr="nonce=${cspNonce}" data-lab="allowed">
    window.__allowedInlineExecuted = true;
    document.getElementById("confirm").addEventListener(
      "click", () => console.log("Action received")
    );
  </script>

  <!-- No nonce: acts as the blocked control in the lab -->
  <script data-lab="blocked">
    window.__blockedInlineExecuted = true;
  </script>
</body>
</html>
~~~

When Thymeleaf renders, the expected output is:

~~~html
<script nonce="nA1b2C3..."> ... </script>
~~~

The nonce must **match the exact nonce in that HTML response's CSP header**. `th:attr` copies the Model value into the attribute; it never generates a new nonce.

### Common Template Mistakes

~~~html
<!-- Wrong: literal string instead of Model value -->
<script nonce="cspNonce">startApp();</script>

<!-- Wrong: fixed nonce across all responses -->
<script nonce="fixed-nonce">startApp();</script>

<!-- Wrong: placing nonce on a non-script/style element expecting script execution -->
<div nonce="abc">Content</div>
<script>startApp();</script>

<!-- Wrong: inline event handler not permitted by script-tag nonces -->
<button onclick="startApp()">Confirm</button>
~~~

For `onclick`, use `addEventListener` inside an authorized script or external JS file. If a template fragment is pulled from cache, it must render with the current document's nonce rather than carrying a stale nonce.

## 13. Static CSP Header Writers Do Not Solve Dynamic Nonces Automatically

Spring Security Servlet supports static CSP declarations:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; script-src 'self'; object-src 'none'"
        )
    )
);
~~~

This works well for policies **that do not need per-response nonces**. However, writing:

~~~java
String nonce = CspNonceFactory.newNonce();
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("script-src 'self' 'nonce-" + nonce + "'")
    )
);
~~~

while building `SecurityFilterChain` generates the nonce **only once at configuration startup**, and templates will not share a per-response nonce. That is an **anti-pattern**, not how dynamic CSP is configured.

### Choose One CSP Ownership Mechanism

You can use a request-aware custom `HeaderWriter` or a safe filter as in section 10; the key requirement is **generating the nonce once per response and reusing it in templates**, never splitting generators between the header writer and controller.

If the deployment already adds CSP at Nginx/CDN, or adds another CSP via `headers().contentSecurityPolicy(...)`, pick one clear owner/contract. **Two enforce policies do not union into a permissive list**; the browser requires each policy to pass.

## 14. Nonces for Inline Styles, Style Attributes, and CSS-in-JS

Suppose a UI library emits:

~~~html
<style>.modal{opacity:1}</style>
~~~

CSP:

~~~http
Content-Security-Policy: style-src 'self'
~~~

forbids that inline style tag. You can move CSS into `/assets/style.css` or, when clearly justified, use a style-tag nonce:

~~~http
Content-Security-Policy: style-src 'self' 'nonce-S4...'
~~~

~~~html
<style nonce="S4...">.modal{opacity:1}</style>
~~~

**Nonces apply strictly per directive:** a nonce in `script-src` does not unlock `style-src`; if both need nonces, CSP must declare nonces for both directives.

### Style Attributes Differ from Style Tags

~~~html
<div style="display:none">Content</div>
~~~

A nonce on `<style>` or `<script>` does not permit `style=` attributes. Prefer CSS classes defined in stylesheets, or evaluate a controlled `style-src-attr` policy. **Never enable `'unsafe-inline'` globally simply because a legacy widget emits style attributes.**

### CSS-in-JS Requires an Explicit Nonce Contract

Some CSS-in-JS libraries inject `<style>` elements at runtime. They may need **the current nonce** to attach to generated style tags. If the library grabs a build-time, session, or fragment-cached value, intermittent CSP mismatches occur.

Check how the library reads the nonce from **the same document response**, rather than baking a fixed nonce into bundler config. If injecting nonces into dynamic style tags is undesirable, prefer stylesheet/class-based CSS per frontend architecture.

## 15. Nonces Cannot Fix Inline Event Handlers or eval

A page with:

~~~html
<button onclick="submitOrder()">Pay</button>
<script nonce="VALID_NONCE">
  function submitOrder() { /* ... */ }
</script>
~~~

can still fail to run `onclick` under strict CSP. Replace with:

~~~html
<button id="pay" type="button">Pay</button>
<script nonce="VALID_NONCE">
  document.getElementById("pay").addEventListener(
    "click", submitOrder
  );
  function submitOrder() { /* ... */ }
</script>
~~~

### Avoid `'unsafe-inline'` and `'unsafe-eval'` Workarounds

- `'unsafe-inline'` weakens inline execution restrictions, undermining a primary benefit of CSP.
- `'unsafe-eval'` enables dynamic code evaluation that most production apps do not need.
- Some dev tools/HMR setups use `eval`; **separate development and production policies** when necessary rather than shipping dangerous flags to production.
- Nonces do not grant `eval` permission; if a dependency requires `new Function()`, look for an alternative build/dependency first.

### Hashes for Fixed Inline Scripts Are Another Option

For small, immutable inline scripts, a CSP hash like `'sha256-...'` can work cleanly. Hashes are computed over the **exact inline script body**—changing a single character or whitespace breaks the hash. When scripts carry dynamic data or template interpolation, per-response nonces are usually easier to maintain.

## 16. Why External Scripts Fail Even When script-src Has a Nonce

Example:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-N'
~~~

~~~html
<script src="https://cdn.example.net/widget.js"></script>
~~~

This CDN script can still be blocked because:

- The URL is not `'self'` and the element lacks a matching nonce/hash.
- Another enforce policy blocked the CDN origin.
- A loader dynamically injected the script and `strict-dynamic`/trust propagation behaved differently than expected.
- CSP allowed it, yet SRI, CORS, MIME `nosniff`, TLS, or networking blocked it.

**Never allow `https:` or `*` across all script sources just to make one widget load.** When a CDN is required, review the specific source, supply-chain risk, versioning/SRI, and policy.

### About `'strict-dynamic'`

In a carefully engineered CSP, `'strict-dynamic'` lets nonce/hash-trusted scripts load additional scripts, with behavior and fallbacks depending on browser support. It is **not** a fix for nonce mismatches; if the bootstrap script itself is blocked by a mismatched nonce, downstream loaders never run either.

Adopt it only after modeling how your bundler/runtime loads scripts, verifying browser compatibility, and completing a security review.

## 17. Reactive/WebFlux: Nonces Belong to ServerWebExchange, Not HttpServletRequest

In WebFlux, do not use Servlet's `OncePerRequestFilter` or `HttpServletRequest`. Requests flow through `ServerWebExchange` and `WebFilter`s. The **one nonce per document response** principle matches Servlet, while the carrier differs:

~~~text
HTTPS HTML request
  -> WebFilter generates nonce
  -> Stores exchange attribute + sets CSP response header
  -> Reactive security / WebFlux handler
  -> Controller passes attribute into Model
  -> Thymeleaf renders script nonce with matching value
  -> Browser compares CSP against HTML in that same response
~~~

### WebFilter Generating a Nonce for the Right HTML Route

~~~java
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class CspNonceReactiveFilter implements WebFilter {

    public static final String NONCE_ATTRIBUTE = "cspNonce";
    private static final SecureRandom RANDOM = new SecureRandom();

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String path = exchange.getRequest()
            .getPath()
            .pathWithinApplication()
            .value();

        if (!"/csp-lab".equals(path)) {
            return chain.filter(exchange);
        }

        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        String nonce = Base64.getEncoder().encodeToString(bytes);

        exchange.getAttributes().put(NONCE_ATTRIBUTE, nonce);
        exchange.getResponse().getHeaders().set(
            "Content-Security-Policy",
            "default-src 'self'; " +
            "script-src 'self' 'nonce-" + nonce + "'; " +
            "script-src-attr 'none'; " +
            "style-src 'self'; " +
            "connect-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "frame-ancestors 'none'"
        );
        exchange.getResponse().getHeaders()
            .set("Cache-Control", "no-store");
        return chain.filter(exchange);
    }
}
~~~

This snippet illustrates writing headers **before the response commits**. In a reactive pipeline, response headers cannot be modified after being sent; if a downstream filter or proxy overwrites CSP, test the final response.

### Registering the WebFilter Ahead of Security WebFilters

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.server.WebFilter;

@Configuration
public class ReactiveCspNonceRegistration {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE + 10)
    WebFilter cspNonceWebFilter() {
        return new CspNonceReactiveFilter();
    }
}
~~~

This ordering expresses early nonce creation; applications with other custom `WebFilter`s must verify effective ordering. **Never register the same filter twice** via both a global `WebFilter` and another mechanism unintentionally.

### WebFlux Security Chain Preserves Other Defense Layers

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveCspLabSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/csp-lab", "/assets/**").permitAll()
            .anyExchange().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());

        // Keep default security headers; lab CSP is owned by the WebFilter.
        return http.build();
    }
}
~~~

Do not add a static `http.headers(...contentSecurityPolicy(...))` that could conflict with the WebFilter's nonce policy on `/csp-lab`. With multiple `SecurityWebFilterChain` beans, verify which route matches; global `WebFilter`s may run on routes outside a chain, so maintain clear policy ownership.

## 18. Reactive Controller and Thymeleaf Using Exchange Attributes

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;

@Controller
public class ReactiveCspLabController {

    @GetMapping("/csp-lab")
    public String page(ServerWebExchange exchange, Model model) {
        String nonce = exchange.getAttribute(
            CspNonceReactiveFilter.NONCE_ATTRIBUTE
        );

        if (nonce == null) {
            throw new IllegalStateException(
                "Missing CSP nonce for reactive document"
            );
        }

        model.addAttribute("cspNonce", nonce);
        return "csp-lab";
    }
}
~~~

The Thymeleaf template uses the same structure:

~~~html
<script th:attr="nonce=${cspNonce}">
  window.__allowedInlineExecuted = true;
</script>
~~~

Thymeleaf reads the Model value of **the current request**, never pulling another nonce from a static field or global reactive variable.

### Reactive Context Does Not Mean Thread-Local Request

In asynchronous execution, never store a request nonce in a static field, mutable singleton, or `ThreadLocal` expecting it to follow one flow. Use `ServerWebExchange` attributes or context propagation scoped explicitly to the request lifecycle.

### Reactive Rendering and Caching

If pages or HTML fragments are cached in templates/CDN/edge, the HTML nonce can still diverge from the response CSP. Never solve this by reusing long-lived nonces in Reactor context. Keep nonces bound to each document response and align caching properly.

## 19. Proper Debugging Flow for Header and Template Nonces

Suppose the browser receives:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-HEADER_A'
~~~

HTML:

~~~html
<script nonce="TEMPLATE_B">startApp();</script>
~~~

Diagnose sequentially:

1. Record the document's **response ID** and policy identifier; never log production nonce values to shared logging systems.
2. In a controlled test, capture both CSP header and body from **the exact same HTTP response**.
3. Compare the `script-src` nonce against each legitimate inline script/style tag's `nonce`.
4. Locate where nonces are created: filter, `HeaderWriter`, controller, template helper, SSR renderer, or frontend bootstrap.
5. Check whether a proxy overrides/appends headers or a CDN caches independently.
6. After fixing, verify two consecutive document responses **do not share the same nonce**.
7. Include a negative test: inline scripts without a nonce remain blocked.

### Never Compare Nonces Across Two Separate HTTP Requests

Wrong:

~~~text
1st GET /csp-lab -> read CSP header nonce A
2nd GET /csp-lab -> read HTML nonce B
Compare A vs B and conclude mismatch
~~~

Nonces **must differ across responses**, so comparing across two requests creates false positives. Always read header and body from **one single response**, using a second request solely to verify freshness.

## 20. Multiple Enforced CSP Headers: Why Even a Matching Nonce Gets Blocked

Spring emits:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-ABC'; object-src 'none'
~~~

Proxy adds:

~~~http
Content-Security-Policy: script-src 'self'; object-src 'none'
~~~

An inline script with `nonce="ABC"` satisfies the first policy, yet the second policy **forbids inline scripts**. The browser enforces each policy separately, so the combined result still blocks it.

### Fix at the Right Layer

- Clarify who owns CSP: Spring, ingress, CDN, or BFF.
- With dynamic Spring-rendered nonces, **a proxy cannot emit another static-nonce CSP** expecting the browser to "merge and allow".
- If the edge adds baseline policies, align contracts so they neither block legitimate scripts nor bypass dynamic document nonces.
- Inspect raw headers, including headers merged onto one line by certain tools.
- Distinguish two enforce policies from one enforce plus one Report-Only.

**Never drop Spring's CSP header and add `'unsafe-inline'` at the proxy as a shortcut.** Fix policy ownership and test both functionality and protection.

## 21. Caching: Dynamic Nonces and Long-Lived HTML Caches Easily Clash

A CSP nonce is freshly generated per document response. If HTML body and headers are cached/replayed **out of sync**, a nonce mismatch quickly follows.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN
    participant S as Spring SSR
    B->>C: GET /checkout
    C->>S: Cache MISS, fetch document
    S-->>C: HTML nonce A + CSP nonce A
    C-->>B: HTML A + CSP A
    Note over C: HTML A body cached
    B->>C: Next GET /checkout
    C->>S: Fetch fresh CSP/header or edge handling
    S-->>C: CSP nonce B
    C-->>B: Stale HTML A + CSP B
    Note over B: Inline scripts A blocked
~~~

### Caching Controls

- Dynamic HTML carrying nonces: normally use `Cache-Control: no-store` and configure the CDN to bypass cache for HTML/authenticated routes where appropriate.
- Fingerprinted static assets (JS/CSS/images) can still be cached long-term; **no need to embed nonces inside JS files**.
- If SSR/ESI fragments are cached, any fragment holding a nonced inline script must render with **the current document's nonce** or move to an external script needing no per-request nonce.
- For HTTP 304/revalidation, inspect the browser's final representation; never pair new headers holding nonce B with cached HTML holding nonce A.
- With service workers, verify whether HTML comes from an older cache or has rewritten headers.

### Nonce and Cache Policy Are Not Only a Browser Concern

Do not assume CDN caching is right just because origin returns HTTP 200. Compare **public responses** across cache hit/miss, request IDs, and policy versions.

## 22. SSR Hydration and Framework-Injected Inline Scripts

Frontend frameworks may render:

~~~html
<script id="__BOOTSTRAP_DATA__" type="application/json">...</script>
<script>window.hydrateApp();</script>
~~~

Non-executable JSON data scripts may be handled differently depending on `type`, while the executable hydration script must be allowed by CSP rules. **Do not assume every `<script>` tag needs a nonce merely because the tag name matches**; verify browser behavior and content type.

### Common Renderer Pitfalls

1. Server framework auto-injects bootstrap scripts after template code finished rendering.
2. App scripts receive the nonce while SSR-framework-injected scripts omit it.
3. Client hydration creates runtime inline scripts or style tags without forwarding the nonce.
4. Template engine mis-escapes or mutates the attribute, e.g. rendering literal `"${nonce}"`.
5. A script loader adds new scripts without compatible `script-src`/`strict-dynamic` config.

### How to Handle It

Trace the real pipeline: layout → SSR renderer → fragments → HTML response → browser. Verify the nonce on **every executable script** alongside that response's CSP header. Pass the nonce into your framework's CSP API if supported; never add runtime JavaScript to patch DOM nonces **after the browser has already blocked the bootstrap script**.

### Minimizing Inline Scripts Is a Strong Option

If you can move bootstrap logic into same-origin external JS and eliminate inline event handlers and inline style attributes, CSP becomes simpler with fewer places needing nonces. Dynamic SSR data still requires safe bootstrapping, proper escaping, and a dedicated threat model.

## 23. DevTools Console: Confirming It Is CSP Rather Than a JS Runtime Error

A broken button on a page might show:

~~~text
TypeError: Cannot read properties of null
~~~

or:

~~~text
Refused to execute inline script because it violates CSP
~~~

These two errors are not equivalent. When CSP blocks a script, its functions and event listeners never initialize, triggering cascading secondary errors like `ReferenceError`. Fix the **root CSP violation** first instead of patching `ReferenceError`s with dummy globals.

### Console/Network Checklist

| Observation | Initial Conclusion to Verify |
|---|---|
| "Refused to execute inline script" | Nonce/hash/inline script directive |
| "Refused to connect to …" | `connect-src`; request may never have been sent |
| "Refused to load the stylesheet" | `style-src-elem`/`style-src` |
| "Refused to frame …" | `frame-src` on parent or `frame-ancestors` on child |
| 403 POST in Network | CSRF/authorization/auth; not solely CSP |
| CORS preflight 401/403 | Authentication/CORS pipeline; distinct from CSP |
| MIME type mismatch + `nosniff` | `Content-Type`/asset pipeline; not solely CSP |
| DNS/TLS/network failure | Do not relax CSP before checking networking |
| Report-Only warning | Non-blocking if only report-only policy applies |

**Follow this inspection order:** what CSP is on the HTML response → which resource did the browser load or block → was the real API request sent → authentication/CSRF/authorization of that real request.

## 24. SecurityPolicyViolationEvent: Reading Violations as Structured Data

On pages you control, you can capture violation events during testing:

~~~javascript
document.addEventListener("securitypolicyviolation", (event) => {
  const record = {
    directive: event.effectiveDirective,
    blockedURI: event.blockedURI,
    disposition: event.disposition,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber
  };

  // Helpful to observe in lab; restrict/redact data in production.
  console.debug("CSP violation", record);
});
~~~

`SecurityPolicyViolationEvent` provides `effectiveDirective` and `disposition`, separating enforced blocks from Report-Only warnings.

### Limitations to Understand

- The listener must attach **early enough** to catch bootstrap violations. If the script attaching the listener is itself blocked by CSP, the listener never runs.
- Browsers may redact `blockedURI` or path details for privacy and cross-origin protections.
- Absence of an event in one run does not prove every policy is valid; failures may happen before the listener, inside cross-origin iframes, or vary by browser support.
- Never treat client-submitted event payloads as automatic instructions to update allowlists. Violation reports are **untrusted telemetry**.

### Protecting Data When Collecting Reports

When shipping events/reports to a server, avoid storing URLs containing tokens, personal data, sensitive queries, code snippets, or user-controlled content. Retain only fields needed for diagnostics under a defined retention policy.

## 25. CSP Violation Reporting: Collect Useful Data Without Blind Trust

A policy can declare a reporting endpoint, e.g. using the Reporting API where supported by browsers:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; report-to csp-endpoint
~~~

Some environments also use `report-uri` for browser/deployment compatibility:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; report-uri /csp-report
~~~

**Do not treat both reporting mechanisms as identical across all browsers.** Support, payload schemas, and delivery behavior vary by browser version and implementation. Verify Network/collector logs in your target browsers.

### Report Endpoints Also Have a Security Boundary

- Enforce anti-spam/rate limiting and payload size/schema validation on reports.
- Do not require session credentials just to submit browser reports if incompatible with the reporting mechanism.
- Never disable CSRF across the entire API for one report endpoint; if a dedicated report receiver needs special rules, review its threat model separately.
- Keep sensitive data out of tickets/analytics derived from reports.
- Include version/build identifiers to separate canary and production policies.

The goal is discovering **which legitimate assets a new policy broke**, not creating a channel that leaks user data or internal details.

## 26. MockMvc: Proving CSP and HTML Nonces Match Within the Same Response

Assume the Servlet app has:

- `CspNonceServletFilter` attached to the right `SecurityFilterChain`;
- Controller `GET /csp-lab` returning a Thymeleaf view;
- Template containing `<script th:attr="nonce=${cspNonce}">`;
- Document route returning 200 with a single CSP as in section 10.

Test using the full Spring Boot context:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCspNonceTest {

    @Autowired MockMvc mockMvc;

    private static String nonceFromPolicy(String csp) {
        assertNotNull(csp);
        Matcher matcher = Pattern.compile(
            "script-src[^;]*'nonce-([^']+)'"
        ).matcher(csp);
        assertTrue(matcher.find(), "Missing script nonce in CSP");
        return matcher.group(1);
    }

    @Test
    void headerAndTemplateUseSameNonce() throws Exception {
        MvcResult result = mockMvc.perform(get("/csp-lab"))
            .andExpect(status().isOk())
            .andReturn();

        String csp = result.getResponse()
            .getHeader("Content-Security-Policy");
        String html = result.getResponse().getContentAsString();
        String nonce = nonceFromPolicy(csp);

        assertTrue(html.contains("nonce=\"" + nonce + "\""));
        assertEquals(1, result.getResponse()
            .getHeaders("Content-Security-Policy").size());
        assertEquals("no-store", result.getResponse()
            .getHeader("Cache-Control"));
    }

    @Test
    void separateResponsesUseDifferentNonces() throws Exception {
        MvcResult first = mockMvc.perform(get("/csp-lab"))
            .andExpect(status().isOk()).andReturn();
        MvcResult second = mockMvc.perform(get("/csp-lab"))
            .andExpect(status().isOk()).andReturn();

        String a = nonceFromPolicy(first.getResponse()
            .getHeader("Content-Security-Policy"));
        String b = nonceFromPolicy(second.getResponse()
            .getHeader("Content-Security-Policy"));
        assertNotEquals(a, b, "Nonce should be fresh per response");
    }
}
~~~

**Scope note:** this test assumes a real Thymeleaf template renders through MockMvc. Using `MockMvcBuilders.standaloneSetup(...)` on a single controller may **skip Spring Security filters** altogether; that is a different test setup. Also, if a gateway emits CSP, MockMvc will not detect gateway overwrites or duplicate headers.

### Never Print Nonces to Test Logs

Compare nonces in memory and emit generic PASS/FAIL messages only. Do not print response bodies or CSP headers containing nonces to CI logs unnecessarily.

### Another Useful Test Case

Add a test checking an API 401/403 request does not inadvertently receive the dynamic HTML nonce policy. Avoid a global CSP nonce filter that slaps nonces onto every JSON response, unintentionally blocking caching or emitting an inappropriate policy.

## 27. MockMvc: Failures You Must Not Hide with permitAll or CSRF Disable

When CSP blocks a form-initializing script, POST may never fire or may lack a CSRF token. That is an **indirect consequence**, distinct from POST reaching Spring and getting CSRF 403.

In a Servlet lab with a CSRF-protected form:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/api/profile")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/profile")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());
~~~

This snippet sits inside a test method with imports/assertions and a controller fixture returning 204. `with(csrf())` only simulates a valid token for the server; it **does not prove browser JavaScript can fetch a CSRF token and submit POST** while CSP is blocking the bootstrap script.

**Solution:** fix CSP/nonces so frontend bootstrap runs, then use browser E2E tests to verify `GET CSRF token → POST` in the same session. Never disable CSRF or authentication just to turn a POST green.

## 28. WebTestClient: Confirming Reactive Nonce and HTML Share the Same Response

Assume WebFlux has `CspNonceReactiveFilter` and the controller/Thymeleaf from sections 17–18, with WebTestClient bound to the full application context:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCspNonceTest {

    @Autowired WebTestClient webTestClient;

    private static String extractNonce(String csp) {
        assertNotNull(csp);
        Matcher m = Pattern.compile(
            "script-src[^;]*'nonce-([^']+)'"
        ).matcher(csp);
        assertTrue(m.find());
        return m.group(1);
    }

    @Test
    void renderedNonceMatchesCsp() {
        EntityExchangeResult<String> result = webTestClient.get()
            .uri("/csp-lab")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .returnResult();

        String policy = result.getResponseHeaders()
            .getFirst("Content-Security-Policy");
        String html = result.getResponseBody();
        String nonce = extractNonce(policy);

        assertNotNull(html);
        assertTrue(html.contains("nonce=\"" + nonce + "\""));
        assertEquals(1, result.getResponseHeaders()
            .getOrEmpty("Content-Security-Policy").size());
    }

    @Test
    void nonceIsNotReusedAcrossResponses() {
        EntityExchangeResult<String> first = webTestClient.get()
            .uri("/csp-lab").exchange()
            .expectBody(String.class).returnResult();
        EntityExchangeResult<String> second = webTestClient.get()
            .uri("/csp-lab").exchange()
            .expectBody(String.class).returnResult();

        assertNotEquals(
            extractNonce(first.getResponseHeaders()
                .getFirst("Content-Security-Policy")),
            extractNonce(second.getResponseHeaders()
                .getFirst("Content-Security-Policy"))
        );
    }
}
~~~

This test requires a WebFlux app with a real template engine, the `WebFilter` registered, and matching `/csp-lab`. Binding WebTestClient directly to a handler without `WebFilter`s skips the CSP middleware. Verify test bootstrapping in your project's framework version.

### Public Response Headers Still Need Integration Tests

WebTestClient against a mock application context cannot catch CSP headers added by a CDN/WAF/proxy on public responses. When local tests pass yet production browsers fail, compare **the exact same request at origin vs. public edge** and inspect HTML caching.

## 29. Playwright: Proving Nonced Scripts Run While Unnonced Scripts Are Blocked

In a team-owned HTTPS staging environment (e.g. `https://app.example.test`), the lab page contains two inline scripts:

~~~html
<script nonce="VALID" data-lab="allowed">
  window.__allowedInlineExecuted = true;
</script>
<script data-lab="blocked">
  window.__blockedInlineExecuted = true;
</script>
~~~

The HTML above is **illustrative output**. In the real app, `VALID` is replaced by the request nonce matching the CSP header.

### Browser Behavior Test

~~~javascript
import { test, expect } from "@playwright/test";

test("CSP nonce lets valid script run and blocks unnonced script",
  async ({ page }) => {
    const response = await page.goto(
      "https://app.example.test/csp-lab"
    );
    if (!response) throw new Error("No document response");
    expect(response.status()).toBe(200);

    const result = await page.evaluate(() => ({
      allowed: window.__allowedInlineExecuted === true,
      blocked: window.__blockedInlineExecuted === true,
      nonce: document.querySelector(
        'script[data-lab="allowed"]'
      )?.nonce ?? null
    }));

    const headers = await response.allHeaders();
    const policy = headers["content-security-policy"] ?? "";
    const headerNonce = policy.match(
      /script-src[^;]*'nonce-([^']+)'/
    )?.[1] ?? null;

    expect(result.allowed).toBe(true);
    expect(result.blocked).toBe(false);
    expect(result.nonce).toBe(headerNonce);
});
~~~

**Keep in mind:**

- The test uses a real browser engine with default CSP enforcement; never disable web security.
- When JavaScript reads a script's nonce, use the `element.nonce` IDL property. Due to *nonce hiding*, browsers return an empty string from `getAttribute("nonce")` to mitigate CSS-selector exfiltration; that **does not mean the nonce is missing**.
- Evaluating purely via `page.evaluate` right after load can miss async/hydration timing; wait for a proper readiness signal in complex apps.
- Negative tests must verify the browser actually blocked the inline script, not merely that a CSP string appeared in headers.

### Capturing Violation Events from Page Start When Needed

~~~javascript
test("records CSP violation in lab", async ({ page }) => {
  await page.addInitScript(() => {
    window.__cspViolations = [];
    document.addEventListener("securitypolicyviolation", (event) => {
      window.__cspViolations.push({
        directive: event.effectiveDirective,
        disposition: event.disposition
      });
    });
  });

  await page.goto("https://app.example.test/csp-lab");
  const violations = await page.evaluate(
    () => window.__cspViolations ?? []
  );

  expect(violations.some(v =>
    v.disposition === "enforce" &&
    v.directive.startsWith("script-src")
  )).toBe(true);
});
~~~

Event capture depends on browser test harness timing and listener attachment. Use browser Console and Network alongside it, rather than treating an empty event array in a test as proof the policy did not block.

## 30. Testing a Real API Feature: connect-src and CORS Are Two Separate Gates

Suppose from `https://app.example.com`, the frontend calls:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  credentials: "include",
  headers: { "X-CSRF-TOKEN": csrfToken }
});
~~~

Yet the document CSP is:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-N'; connect-src 'self'
~~~

`connect-src 'self'` may **forbid** connecting to `https://api.example.com` because it is a different origin. When CSP blocks it, no request appears in Network or Spring access logs.

### Fix with a Narrow Allowlist

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-N'; connect-src 'self' https://api.example.com
~~~

The request must then still clear:

1. Browser CORS when cross-origin and CORS applies.
2. Cookie `Secure`/`SameSite`/`Domain`/`Path` and `credentials` mode if using sessions.
3. CSRF protection when mutating state and the flow requires tokens.
4. Server-side authentication/authorization/business validation.

**CSP does not replace CORS**, and a request allowed by `connect-src` can still return server 401/403. Never disable CORS or CSRF to "fix CSP".

### WebSockets and EventSource

If the app connects to `wss://events.example.com/socket` or server-sent events, verify the matching endpoint origin in `connect-src`. Do not assume `'self'` covers every `wss:` WebSocket across all browsers and topologies; explicitly declare trusted WSS origins when needed.

## 31. Browser Automation Must Test Real Functionality, Not Just Headers

A test checking only:

~~~javascript
expect(headers["content-security-policy"]).toContain("script-src");
~~~

does not prove checkout/login/upload actually works. Browser tests should verify **targeted behavior**:

- Scripts with matching nonces execute.
- Scripts without nonces are blocked.
- Form submits include CSRF and real POSTs follow policy.
- Fetch calls pass `connect-src` for allowed origins.
- Server approves CORS when the frontend is cross-origin.
- Required WebSockets or iframes work without widening the policy out of scope.
- Network hits no broken redirects, mixed content, TLS errors, or CSP blocks.

### Avoid Real Side Effects in Tests

For checkout/upload/payment, use fixtures or sandbox endpoints rather than live transactions. If the browser reports a fetch failure, confirm whether the server already processed the request before retrying POST. Pre-network CSP blocks behave differently from post-request CORS rejections.

### Negative Tests Are Essential

A single positive "button click worked" test is not enough. Loosening CSP to `script-src 'unsafe-inline'` makes features work while stripping critical XSS protection. Keep a negative test proving unnonced scripts remain blocked on the test document.

## 32. CSP and Other Spring Security Layers: Do Not Misdiagnose

| Symptom | First Layer to Check | Confirming Evidence |
|---|---|---|
| Inline script does not run; Console cites CSP | CSP nonce/`script-src` | HTML document CSP + nonce on script |
| Script runs, yet no API request leaves browser | `connect-src` or network/CSP | Browser violation, absence of Network request |
| OPTIONS preflight 401/403 | CORS before auth, chain order, gateway | OPTIONS request/response |
| Real POST returns 403 + CSRF failure | CSRF token/session | Spring Security CSRF logs |
| Real POST returns 403 due to missing role | Authorization | `AccessDenied`/security matcher |
| API GET returns 401 | Authentication/cookies/session | Request Cookies, challenge, server logs |
| UI breaks after CDN deploy; nonce works intermittently | HTML/header cache mismatch | Same-response header/body, cache HIT/MISS |
| Resource rejected by MIME with `nosniff` | `Content-Type`/MIME handling | JS/CSS response headers |
| No CSP violation, yet `fetch` throws `TypeError` | CORS, DNS/TLS, mixed content, runtime | Browser Console and Network |
| HTTP/HTTPS redirect loop | HSTS/TLS proxy forwarding | `Location`, scheme, forwarded headers |
| Request rejected by HTTP firewall | URL normalization, firewall | `RequestRejectedException`/HTTP parser |
| Cookies omitted cross-site | `SameSite`/`credentials`/browser policy | Actual Request Cookies, blocked reasons |

**Separate HTML responses from API responses.** CSP usually comes from the document; CORS/CSRF/auth govern API requests. If CSP blocks the bootstrap script, POST may never be sent—leaving no POST CSRF bug to fix.

## 33. Which Layer Writes CSP: Spring, Ingress, CDN, or Frontend App?

A production path may look like:

~~~mermaid
flowchart LR
    B[Browser] --> C[CDN/cache]
    C --> G[Ingress/gateway]
    G --> S[Spring Security]
    S --> T[SSR Template]
    T --> S
    S --> G
    G --> C
    C --> B
~~~

CSP sources can include:

1. Spring Security `ContentSecurityPolicyHeaderWriter` (static policy).
2. Custom Servlet `Filter`/reactive `WebFilter` (dynamic per-nonce policy).
3. Controller/header builder or exception handler.
4. Nginx/Ingress/API Gateway `add_header`/rewrite rules.
5. CDN rules, edge middleware, workers, cache policies.
6. Meta CSP in HTML templates.

### Comparing Origin Against Public

| Spring Origin Response | Public Response | Hypothesis |
|---|---|---|
| Header nonce A, body nonce A | Header A, body A | Basic CSP path aligns |
| Header A, body A | Header B, body A | Proxy/edge modified CSP header |
| Header A, body A | Header A and policy B, body A | Gateway added a second enforce policy |
| Header A, body A | Header A, body B | Cached/rewritten body or template from another layer |
| Header A, body B | Same A/B | Mismatch originated inside Spring/template |
| Header/body match, yet browser blocks external API | Matching | Another directive (`connect-src`, `frame-src`...) |

Comparisons must hold **the same request, same Origin, same path, and same cache state**; never compare nonces from two different document responses and blame the edge for rewriting headers.

### One Owner Does Not Mean Every Header Comes from One Layer

HSTS may be emitted by the HTTPS edge, while dynamic CSP nonces tightly coupled to SSR templates belong naturally in **the application rendering CSP and HTML together**. Maintain an explicit contract between owners; never expect a CDN to emit a dynamic CSP nonce when it has no access to the HTML's nonce.

## 34. Scenario A — Nonce Generated Twice in One Servlet Request

**Symptom:** every load of `/checkout` triggers an inline script CSP violation. Header:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-HEADER_A'
~~~

HTML:

~~~html
<script nonce="TEMPLATE_B">startCheckout();</script>
~~~

**Root cause:** `HeaderWriter`/controller/template helper each call the generator independently.

### Diagnose and Fix

1. Capture header and body from **the same** MockMvc request in a test.
2. Locate every call site invoking `SecureRandom`/the nonce helper.
3. Keep exactly one nonce generation per document response.
4. Store the nonce in a request attribute and pass it into Model/Thymeleaf.
5. Remove any separate static CSP writer using an independent nonce.
6. Assert two consecutive document responses carry distinct nonces.
7. Test in the browser that allowed scripts run and unnonced scripts stay blocked.

**Do not fix** by hard-coding one fixed nonce in both header and template. That passes equality checks while destroying CSP nonce freshness.

## 35. Scenario B — Fails Only on CDN Cache Hits or After Deploy

**Symptom:** initial page load works, then refreshing a few times causes CSP to block scripts; deployment uses multiple nodes or a CDN.

~~~text
Fresh origin response:
  CSP nonce B
  HTML body nonce B

Failing CDN HIT:
  CSP nonce B
  Cached HTML nonce A
~~~

### Diagnosis

- Inspect `Age`/cache status, response source, and build version.
- Compare **header and HTML of the same public response**.
- Compare cache MISS vs. HIT, ETag/304, and service workers if any.
- Check whether dynamic HTML carries `Cache-Control: no-store` and whether the edge honors it.
- Check SSR/ESI fragments for inline scripts with stale nonces.

### Fix

Never cache dynamic nonce-bearing bodies and headers independently. Separate static assets for long-term caching while keeping dynamic documents per-response. If fragments must be cached, move inline scripts out of fragments or inject the current document's nonce at assembly time.

**Never** switch nonces to session-level/static just to make HTML cacheable.

## 36. Scenario C — Spring Nonces Match, Yet Gateway Appends Static CSP

**Symptom:** local MockMvc passes; production browsers still report inline script violations.

~~~text
Spring:
  CSP: script-src 'self' 'nonce-A'
  HTML: <script nonce="A">

Public gateway:
  CSP policy 1: script-src 'self' 'nonce-A'
  CSP policy 2: script-src 'self'
~~~

Policy 2 forbids inline scripts, so the browser blocks execution.

### How to Handle It

1. Inspect **all** `Content-Security-Policy` headers on the public document.
2. Compare Spring origin vs. public response.
3. Locate the gateway/edge rule appending the second CSP.
4. Pick one policy owner or align enforced policies so legitimate scripts are not blocked.
5. Test HTML 200 as well as error/redirect responses if gateway rules vary by status.

**Do not add `'unsafe-inline'` to Spring's policy**: if the gateway still blocks it, features remain broken; if enforcement loosens, security degrades.

## 37. Scenario D — Script Runs, Then Fetch/WebSocket Is Blocked

**Symptom:** header/template nonces match and bootstrap scripts run, yet the page fails to load data or real-time updates.

Browser reports:

~~~text
Refused to connect to 'https://api.example.com/data'
because it violates "connect-src 'self'".
~~~

### Workflow

1. Confirm bootstrap scripts actually ran with zero nonce violations.
2. Check `effectiveDirective=connect-src` and the target endpoint.
3. Allow **the exact reviewed API/WSS origin** in `connect-src`.
4. Separately test CORS for cross-origin APIs and cookie credentials if used.
5. Confirm CSRF/auth/authorization on the actual API request still work.
6. Never add `connect-src *` reflexively.

If the request appears in Spring logs and receives CSRF 403, CSP is no longer blocking `connect-src` for that request.

## 38. Scenario E — Modal/Checkout Breaks Due to Inline Handlers or CSS-in-JS

**Symptom:** script nonces match, yet buttons using `onclick="pay()"` fail to fire, or modals render HTML without styling.

### Checks

| Context | Common Cause | Sensible Fix |
|---|---|---|
| `onclick="..."` | `script-src-attr` blocks inline handlers | Use `addEventListener` |
| `javascript:...` URLs | Policy blocks inline script execution | Use proper URLs/event handlers |
| SSR `<style>` | Missing nonce or matching `style-src` | External CSS file or style-tag nonce |
| `style="..."` | Style attributes not unlocked by `<style>` nonces | CSS classes or reviewed policy |
| Runtime CSS-in-JS | Library creates style tags without nonce | Wire request nonce into library |
| Stale template fragment | Style/script nonce from another response | Disable fragment nonce caching or re-render |

**Never enable `'unsafe-inline'` across the entire policy** just because one UI widget was blocked. Refactor frontend markup or apply narrow policy updates after identifying the exact directive.

## 39. Scenario F — Payment Iframe and SSO Redirect Fail

**Symptom:** checkout loads yet the payment provider iframe stays blank; or login form submission to an identity provider is blocked by CSP.

### Three Directives Not to Confuse

- `frame-src` on the **parent page** controls which origins the parent may embed in iframes.
- `frame-ancestors` on the **child page** controls which origins may embed the child (cannot be replaced by `frame-src` on the child).
- `form-action` on the **page containing a form** restricts form submission destinations.

Example parent policy:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://checkout.partner.example; form-action 'self' https://login.idp.example
~~~

If the child payment page emits:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

the parent still cannot embed it merely by opening `frame-src`. That is the child's security decision; never try to bypass it by disabling CSP on the parent.

**Proper fix:** review the integration contract with the IdP/partner, exact URLs and redirect behavior, both sides' framing policies, HTTPS/TLS, and cookies/`SameSite` inside iframes. Never add wildcards or disable CSP globally for one provider widget.

## 40. Scenario G — Header Nonce Exists, Yet Error/Login Pages Skip That Template

**Symptom:** `GET /dashboard` works normally; login pages, redirect targets, or 500 error pages hit CSP violations, or template code cannot find `cspNonce`.

Possible causes:

- The nonce filter runs only on `/dashboard`, while error HTML renders under `/error`.
- Filter sits in a security chain not matching login or 404 routes.
- `web.ignoring()` excludes certain public HTML routes from the chain.
- Error dispatch uses different filter registrations/dispatcher types.
- CDN/WAF returns an HTML error page with its own CSP lacking matching nonces.
- Template layout pulls fragments from another pipeline lacking the Model nonce.

### How to Handle It

1. Inspect the **final HTML response**: status, CSP, and all script/style elements.
2. Identify who rendered the HTML: Spring MVC/Thymeleaf, WebFlux, default login page, proxy error template, or CDN.
3. Check path/dispatcher types and chain matchers, not solely controller mappings.
4. For every HTML document type using inline scripts, ensure one CSP owner and same-response nonces.
5. If error pages need no inline scripts, use a strict policy and a simple static template instead of reusing the full SPA bootstrap.

Not all HTML pages must share **the same nonce**: rather, each document response gets its own fresh nonce matching its template. Error HTML never automatically inherits the nonce from the preceding request.

## 41. Scenario H — Only Dev/Hot-Reload Fails on eval, Production Differs

**Symptom:** frontend uses a dev server, devtools/hot-reload/source-map runtime and throws:

~~~text
Refused to evaluate a string as JavaScript because 'unsafe-eval'
is not an allowed source of script...
~~~

A dependency or dev tool is calling `eval`, `new Function`, or dynamic code generation. Adding a nonce to the bootstrap `<script>` **does not permit `eval`** inside scripts.

### Workflow

1. Check the stacktrace/runtime chunk invoking `eval`.
2. Determine whether it exists only in dev/HMR or also in production bundles.
3. Prefer build settings avoiding `eval`, or replace the dependency.
4. Use a separate dev-only policy if strictly required for tooling; ensure dangerous flags never deploy to production.
5. Test production artifacts under real enforced CSP.

Never ship `'unsafe-eval'` or `'unsafe-inline'` to production merely because dev-mode console logs complained.

## 42. Symptom-Based Quick Diagnostic Matrix

| Observation | Primary Hypothesis | Decisive Evidence | Remediation Direction |
|---|---|---|---|
| Inline script has nonce yet gets rejected | Header/template mismatch | Header and script nonce in **same response** | One generator per document |
| Script A runs, Script B does not | Script B lacks nonce/hash or another policy applies | Check each script element and `effectiveDirective` | Attach right nonce or move external |
| Nonce matches, browser still blocks | Multiple enforced CSP policies | Raw header list / meta CSP | One CSP owner / compatible policies |
| Local passes, CDN HIT fails | Mismatched body/header or fragment cache | Compare HIT/MISS on same public response | Bypass cache for dynamic HTML |
| CSS-in-JS fails to render | `style-src`/`style-src-elem` | Violation event / inline style tag | CSS file or style-tag nonce |
| `onclick` does not fire | `script-src-attr` | Element attributes and Console | `addEventListener` |
| Script runs, `fetch` never fires | `connect-src` | `connect-src` violation and Network | Exact API allowlist |
| `fetch` fires, browser shows CORS error | CORS response | Actual/preflight response headers | Fix CORS separately |
| POST fires, Spring returns 403 | CSRF/authorization | Spring logs/status | Fix token/roles; keep CSP |
| API returns 401 | Auth/session/cookie | Real request Cookies/`Authorization` | Fix session/auth separately |
| External JS fails to load | `script-src(-elem)` or SRI/MIME/TLS | Console, Network, response | Source policy and asset pipeline |
| `eval` blocked | Missing `'unsafe-eval'` | Eval violation/stacktrace | Eliminate `eval` from production |
| Payment iframe blocked | `frame-src` or child `frame-ancestors` | Policies on parent and child | Align integration contract |
| SSO form refuses to submit | `form-action` | Actual destination, violation | Allow specific trusted IdP |
| WebSocket fails to connect | `connect-src`/WSS/CORS/network | Browser and server WS logs | Exact WSS endpoint |
| Report-Only warns, features still work | Observation policy | `disposition=report` | Refine candidate policy |
| Fresh HTML yet stale nonce after navigation | SPA/fragment/service-worker cache | Response header/body and cache | Fresh document nonce |
| CSP missing only on error HTML | Different error route/proxy chain | Status, response source, matcher | Assign CSP owner for error pages |
| CSP lets every Origin through after fix | Overly broad allowlist/wildcard | Negative tests with untrusted sources | Tighten policy |
| Valid CSP headers, yet HTML/JS fails on MIME | `nosniff`/`Content-Type` | Script response MIME and Console | Fix MIME/asset routing |

**The same "Failed to fetch" or "button does nothing" symptom can arise at multiple layers.** Never remove CSP without violation evidence on the right document; never touch CSRF when POST never even left the browser.

## 43. Eight-Step Diagnostic Runbook

~~~mermaid
flowchart TD
    A[Feature breaks after CSP deployment] --> B{Browser reports enforced CSP violation?}
    B -- No --> C[CORS, CSRF, auth, MIME, TLS, runtime, and network]
    B -- Yes --> D[Read effectiveDirective and blockedURI]
    D --> E{Nonce-related inline script/style?}
    E -- Yes --> F[Compare CSP header and HTML nonces in same response]
    F --> G{Match yet still blocked?}
    G -- Yes --> H[Multiple CSP headers, meta, cache, other policy]
    G -- No --> I[Single nonce generator, template binding, SSR/cache]
    E -- No --> J[Source lists for connect/style/frame/form/script]
    H --> K[Test real browser behavior]
    I --> K
    J --> K
    C --> K
    K --> L[Positive/negative + Servlet/Reactive regressions]
~~~

### Step 1 — Pick One Document Request and Failing Feature

Record browser, URL, method, build, user flow, status, response source, and deployment time. For iframe failures, identify the exact parent vs. child document. Never read CSP headers from a JSON API instead of the HTML page.

### Step 2 — Inspect Enforced CSP, Report-Only, and Console

Read all `Content-Security-Policy`, `Content-Security-Policy-Report-Only`, and meta CSP tags. Record `effectiveDirective`, `disposition`, `blockedURI`, and resource status. If only Report-Only fired, do not conclude that policy blocked the feature.

### Step 3 — Identify the Blocked Behavior

Inline script, CDN script, styles, fetch/WebSocket, iframe, form, or worker? Pick the matching directive; never loosen `script-src` to fix a `connect-src` violation.

### Step 4 — If Using Nonces, Compare Within **One Single Document Response**

Fetch header and body from the exact same request. Compare every inline script/style nonce against the effective policy. Verify the nonce is generated once per request and bound properly by the template. Never compare nonces across two separate requests.

### Step 5 — Identify CSP Ownership and Caching

Compare Spring origin against public CDN/proxy; check for appended/rewritten CSP headers, HTML cache hits, SSR/ESI fragments, service workers, and error responses. When multiple enforced policies exist, find which one actually blocked.

### Step 6 — Apply the Minimal Fix

Prefer refactoring inline handlers/`eval` to clean frontend patterns, binding nonces accurately in templates, or allowlisting **reviewed required sources** under the exact directive. Never disable CSP globally or use `'unsafe-inline'`/`'unsafe-eval'`/wildcards to mask errors.

### Step 7 — Test Browser Behavior and Related Spring Security Layers

Use Playwright to prove valid scripts execute and unnonced scripts are blocked; test login/logout/CSRF/POST, CORS preflight, sessions, and CSP `connect-src`/`frame-src`. For side-effecting APIs, verify whether the server received the request before retrying.

### Step 8 — Regression-Test Deployment, Canary, and Caching

Test Servlet MockMvc or Reactive WebTestClient nonce freshness, public HTTPS headers/body, CDN cache hit/miss, error responses, and multi-node behavior. Monitor Report-Only/violation reports per privacy policy. Promote to broad enforcement only after critical flows and negative controls pass.

## 44. Wrong Fixes That Strip Defenses

| Anti-Pattern | Why It Is Wrong | Better Alternative |
|---|---|---|
| Turning off CSP when one button breaks | Eliminates XSS/third-party script mitigation | Locate exact directive and fix properly |
| Adding `'unsafe-inline'` so all inline scripts run | Defeats inline script injection defense | Nonces/hashes or external scripts |
| Adding `'unsafe-eval'` for dev-tool errors | Permits broad dynamic code evaluation | Use eval-free production builds/dependencies |
| Hard-coding a fixed nonce in `application.yml` | No freshness; attackers can predict it | `SecureRandom` per document response |
| Reusing session ID or CSRF token as a nonce | Mixes security boundaries; risks leaking credentials | Independent nonce never used as a credential |
| Generating separate nonces in header and template | Mismatch even when both are random | One shared nonce attribute |
| Generating new nonces when static bundles load | Does not fix HTML document nonces | Generate nonce on HTML responses, not per asset |
| Long-caching dynamic HTML containing nonces | Nonce reuse or header/body mismatch | Bypass cache on dynamic HTML; cache static assets |
| Letting CDN inject static CSP alongside nonce CSP | Multiple policies can block valid scripts | One CSP owner / clear contract |
| Reading only the first header | Misses other enforced policies or meta tags | Inspect all enforced/report policies |
| Widening `default-src *` after a CSP violation | Opens too many resource categories | Fix the exact directive |
| Adding nonce to `onclick=` expecting it to run | Script-tag nonces do not permit event attributes | `addEventListener` |
| Using script nonce on `<style>` without style policy | Not accepted by `style-src` | Configure `style-src` or external CSS |
| Switching APIs to `permitAll()` when frontend breaks | Removes authentication/authorization | Fix CSP/CORS; keep API auth |
| Disabling CSRF to stop POST 403s | Removes CSRF defense for browser credentials | Fix token/session; keep CSRF |
| Enabling wildcard CORS to address `connect-src` | CORS does not replace HTML CSP | Tighten `connect-src` and fix CORS separately |
| Retrying POST on browser CORS/CSP errors | Risks duplicate server side effects | Check server state / idempotency |
| Putting nonces or URL tokens into analytics logs | Leaks data and harms privacy compliance | Log sanitized metadata only |
| Asserting only that a CSP header exists | Does not prove nonce match or browser enforcement | Check same response + positive/negative browser tests |
| Disabling web security in Playwright | Invalidates the browser security test | Default browser with valid HTTPS/certs |

**There is no "open everything safely" CSP policy.** Restoring functionality must go hand in hand with preserving XSS defenses and keeping application trust boundaries intact.

## 45. Comprehensive Practice Lab: Diagnosing CSP Nonce Mismatches Across Spring and Proxies

**Environment:** a safe lab with both Servlet/MVC/Thymeleaf and Reactive/WebFlux/Thymeleaf variants; HTML route `GET /csp-lab`, a properly nonced inline script, an unnonced inline script, a same-origin CSS file, a protected demo API, a mock HTTPS reverse proxy/CDN, and Playwright.

### Tasks

1. **Baseline:** emit one nonce per document and enforce CSP `script-src 'self' 'nonce-N'`; capture header and HTML from **the same response**.
2. **Servlet:** implement `CspNonceServletFilter`, attach it to the right `SecurityFilterChain`, read the request attribute in the controller, and render with Thymeleaf `th:attr`.
3. Write MockMvc tests: CSP nonce equals HTML script nonce, different responses use different nonces, single CSP header present, dynamic HTML avoids shared caching.
4. **Reactive:** implement `CspNonceReactiveFilter` registered as a global `WebFilter` with proper order, read the exchange attribute in the controller, and assert header/body nonces in WebTestClient.
5. **Browser:** run Playwright over HTTPS staging; nonced script executes, unnonced script does not, without disabling web security/TLS.
6. **Intentional mismatch:** make the controller generate nonce B differing from filter nonce A; MockMvc/WebTestClient tests must fail; fix using a single source.
7. **Static CSP writer:** intentionally add a static CSP in the security/gateway lab; verify the browser blocks via the extra policy even though nonce A matches the first policy.
8. **Broken cache:** simulate caching HTML body with nonce A paired with CSP header nonce B; verify mismatch; fix caching policy for documents and fragments.
9. **Report-Only:** move a candidate policy to `Content-Security-Policy-Report-Only` and distinguish warnings from enforcement.
10. **connect-src:** have frontend call an unallowlisted demo API/WSS; verify CSP blocks pre-request; allowlist the exact reviewed origin and test CORS/auth separately.
11. **Inline handlers:** put `onclick=` on a button; confirm script nonces do not permit inline handlers; switch to `addEventListener`.
12. **style-src:** test an unnonced inline style tag, then switch to an external CSS file or same-response style nonce per policy.
13. **iframe/form:** use cross-origin lab endpoints to distinguish `frame-src`, `frame-ancestors`, and `form-action`.
14. **CSRF:** once frontend scripts run, test POST with and without tokens; confirm real 403s come from CSRF rather than CSP.
15. **Infrastructure:** compare raw Spring origin CSP headers/body against public HTTPS through proxy/cache across 200/302/401/403/error pages.
16. **Regression:** keep a negative test ensuring unnonced scripts stay blocked with a single CSP owner and no `unsafe-inline`/`unsafe-eval`/wildcards.

### Illustrative Results Table

| Test Case | CSP Header Nonce | HTML Nonce | Expected Browser Outcome |
|---|---|---|---|
| Valid same-response | A | A | Nonced inline script permitted |
| Nonce generated twice | A | B | Script B blocked |
| Two consecutive document responses | A then B | A then B respectively | Both valid, fresh nonces |
| Stale cached HTML body | B | A | Script A blocked |
| Second gateway CSP forbids inline | A and another policy | A | Still blocked |
| Script missing nonce | A | Absent | Blocked under enforce |
| Report-Only alone, script missing nonce | Report policy | Absent | Not blocked by report policy alone |
| CSP `connect-src` disallows API | A | A | Bootstrap runs, `fetch` blocked by CSP |
| Valid CSP, POST lacks CSRF | A | A | POST returns CSRF 403 |
| Valid CSP, API CORS wrong | A | A | `fetch` blocked from reading response by CORS |

### Technical Report Template

| Field | Recorded Value |
|---|---|
| Document/request ID | Secret-free ID |
| URL + `Content-Type` | Actual HTML document URL |
| CSP owner | Spring filter or edge per design |
| Response status | HTTP 200/30x/40x... |
| Enforced CSP count | Number of active enforce policies |
| Effective directive | `script-src-elem`/`connect-src`... |
| Report/enforce | Browser disposition |
| Header/body nonce match | YES/NO (no need to store raw nonce) |
| Nonce freshness | Differs across documents? |
| Cache source | Origin/CDN HIT/MISS/service worker |
| Actual API request sent | YES/NO |
| Root cause | Policy mismatch, template, cache, gateway, runtime... |
| Minimal fix + negative test | Which defenses remain intact? |

Never attach bodies with user data or `Authorization`/Cookie/CSRF tokens to reports. For nonces, **match/mismatch** status is usually enough for triage without sharing production nonces.

## 46. Self-Assessment Questions

1. Why can an HTML page returning HTTP 200 still fail to run JavaScript?
2. How do `Content-Security-Policy` and `Content-Security-Policy-Report-Only` differ?
3. How do you recognize that a Report-Only policy is not the direct cause of a blocked action?
4. Why must you compare the CSP header nonce with the HTML nonce **from the exact same response**?
5. Why are nonces regenerated per document response instead of keeping one value in the session?
6. Why is `SecureRandom` preferred over static values or weak generators?
7. Which request data carries the nonce from a Servlet filter to Thymeleaf?
8. In WebFlux, which object stores the per-request nonce instead of `HttpServletRequest`?
9. Why must you never store nonces in static mutable fields or `ThreadLocal`?
10. Do `HeaderWriterFilter`/`ContentSecurityPolicyHeaderWriter` automatically generate dynamic per-template nonces?
11. Why can adding a second enforced CSP header block a script that already has a valid nonce?
12. What failure occurs if a CDN caches the HTML body while updating CSP headers separately?
13. Should `Cache-Control: no-store` target dynamic HTML or hashed JS bundles?
14. Is `onclick=` permitted merely because another `<script>` tag has a valid nonce?
15. Which directives govern script nonces vs. style nonces?
16. Does a nonce permit `style="..."` attributes?
17. Why is enabling `'unsafe-inline'` to fix a broken UI risky?
18. Why must `'unsafe-eval'` for dev tooling be separated from production?
19. If `connect-src` blocks an API call, will the request necessarily appear in Spring logs?
20. How do CORS and `connect-src` differ, and how do CSRF and CSP differ in purpose?
21. When `frame-src` permits an iframe yet the child's `frame-ancestors 'none'` blocks it, who must adjust policy?
22. What behavior does `form-action` control during login/SSO?
23. Why does a passing WebTestClient/MockMvc test not prove CDN public CSP is valid?
24. What can cause an error page to lack a nonce even when the dashboard works fine?
25. Why must you check both SSR bootstrap scripts and runtime library-injected scripts?
26. How can browser nonce hiding cause `getAttribute("nonce")` to mislead debugging?
27. In Playwright, what positive/negative assertions prove CSP allows valid scripts while blocking injections?
28. If the browser reports a fetch failure after POST, should you retry immediately? Why or why not?
29. Why must a CSP reporting endpoint avoid logging raw URLs/tokens?
30. Which criteria must pass before promoting a candidate CSP from Report-Only to Enforce?

## 47. Key Takeaways

**CSP breaks functionality** when the browser enforces a policy disallowing behavior used by the frontend; failures can stem from scripts, styles, connections, iframes, forms, workers, or a second enforced CSP policy. **Nonce mismatch** is a specific failure: the nonce rendered on a script/style element does not match the nonce permitted by **that same document response's** CSP.

In **Servlet**, generate nonces with `SecureRandom` in a request-aware filter, store the value in an `HttpServletRequest` attribute, emit one CSP header, and pass that same value via Model/Thymeleaf. In **Reactive/WebFlux**, use a `WebFilter` and `ServerWebExchange` attributes, rendering templates by the same principle. **Never bake a static nonce when building `SecurityFilterChain`, never generate separately in header and template, and never cache HTML/fragments holding stale nonces under fresh headers.**

Diagnose in order: **HTML document response → all enforced/report-only CSP policies → `effectiveDirective` → same-response nonce/header/body → source/caching/proxy → browser behavior → API CORS/CSRF/auth if the real request fired**. Use MockMvc/WebTestClient to verify nonces and app configuration, paired with Playwright/DevTools to prove browser enforcement and confirm proxies/CDNs do not alter the policy.

In `SPRING_SECURITY_HTTP_PROTECTION`, the objective is **restoring legitimate functionality without needlessly relaxing protections**: preserve CSRF, CORS, HTTPS/HSTS, security headers, the HTTP firewall, cookies/sessions, and authentication/authorization. A proper CSP fix both enables valid scripts/connections and **continues blocking unnonced/unhashed scripts and untrusted sources**.
