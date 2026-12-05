# Designing CSP for Pages Using Internal Scripts and External Services

## 1. Objectives and Practice Context

Within the **SPRING_SECURITY_HTTP_PROTECTION** module, Content Security Policy (CSP) is a browser defense layer that reduces the impact of malicious content injection, especially XSS. This practice integrates CSP policy design, HTTP response header configuration in Spring Security, browser verification, and troubleshooting third-party service integrations.

After this lesson, learners will be able to:

1. Inventory scripts, APIs, images, and external resources actually used by a page.
2. Choose a `script-src` policy matching how the page loads scripts, distinguishing origin allowlists from nonce/hash-based CSP.
3. Configure CSP for **Spring Security Servlet** and identify the equivalent configuration in **Reactive/WebFlux**.
4. Test allowed cases, blocked cases, violation reports, and third-party SDK risks.
5. Roll out gradually via `Content-Security-Policy-Report-Only` before enabling enforcement.

**Scenario:** An admin portal served at `https://portal.example` needs to run:

- `/js/app.js` and `/js/dashboard.js`: JavaScript managed by the development team, served from the same origin as the page.
- `https://cdn.metrics.example/sdk.js`: a measurement SDK explicitly embedded by the page.
- `https://api.metrics.example/v1/events`: an ingestion API called by the SDK via `fetch`.
- `https://img.metrics.example/pixel.gif`: a tracking image that the SDK may load.
- `/css/app.css` and `/images/logo.svg`: internal CSS and images.

`*.example` domains are illustrative only. In real deployments, replace them with verified origins confirmed from vendor documentation and live traffic. Initial assumption: the page **does not need** inline JavaScript in HTML, `eval()`, iframes, or arbitrary resource origins.

### 1.1. Resource Flow Diagram

~~~mermaid
flowchart LR
    Browser["Browser: portal.example"]
    App["/js/app.js, /js/dashboard.js"]
    SDK["cdn.metrics.example/sdk.js"]
    API["api.metrics.example"]
    Pixel["img.metrics.example"]
    Other["Unapproved source"]

    Browser -->|"script-src 'self'"| App
    Browser -->|"script-src: SDK origin"| SDK
    Browser -->|"connect-src"| API
    Browser -->|"img-src"| Pixel
    Browser -. "CSP blocks" .-> Other
~~~

CSP is delivered on the HTTP response carrying the HTML document and enforced by the browser as the page loads, executes scripts, or connects to resources. Allowing a script file from a CDN also means trusting the JavaScript inside that file: CSP **does not isolate** the SDK's privileges from the DOM, non-`HttpOnly` cookies, or page data readable by JavaScript.

## 2. Inventory Resources Before Writing the Policy

Build an inventory from source code plus the browser DevTools **Network** and **Console** tabs. Classify every URL by the action the browser performs; do not lump every domain into `script-src`.

| Page Activity | Example | Controlling Directive | Decision |
|---|---|---|---|
| Loading same-origin script | `/js/app.js` | `script-src` (or `script-src-elem` if configured) | Allow |
| Loading approved CDN SDK | `https://cdn.metrics.example/sdk.js` | `script-src` | Conditionally allow |
| Sending events via `fetch()` | `https://api.metrics.example/v1/events` | `connect-src` | Allow |
| Loading tracking pixel | `https://img.metrics.example/pixel.gif` | `img-src` | Allow if required by feature |
| Loading internal CSS | `/css/app.css` | `style-src` | Allow |
| Running injected `<script>alert(1)</script>` in HTML | Inline script | `script-src` | Block |
| Running injected `onclick="..."` on an element | Inline event handler | `script-src` | Block |
| Calling `eval()` or `new Function()` | String-to-code execution | `script-src` | Block |
| Loading script from unknown domain | `https://unexpected.example/x.js` | `script-src` | Block |
| Embedding document via iframe | Payment/partner page | `frame-src` | Add only if actually required |

**Key boundary:** `'self'` means the exact same origin (scheme, host, and port), not all subdomains. Listing an origin in `script-src` does not automatically permit `fetch` requests or images to the same vendor; those require `connect-src` and `img-src` separately.

## 3. Option A: External-Script Page with a Narrow Allowlist Policy

For pages where all JavaScript can live in external files and the SDK does not require complex dynamic script loading, start with the following policy:

~~~http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'self' https://cdn.metrics.example; connect-src 'self' https://api.metrics.example; img-src 'self' https://img.metrics.example; style-src 'self'; font-src 'self'; form-action 'self'; frame-ancestors 'none'
~~~

Explanation of each directive:

| Directive | Effect in This Lesson |
|---|---|
| `default-src 'none'` | Blocks fallback resource types lacking an explicit directive; prevents implicit over-permissiveness. |
| `script-src 'self' https://cdn.metrics.example` | Allows internal scripts and scripts from the exact chosen CDN origin. Inline scripts and `eval()` remain blocked without special sources. |
| `connect-src 'self' https://api.metrics.example` | Permits JavaScript connections to the inventoried API. |
| `img-src 'self' https://img.metrics.example` | Permits internal images and the service's tracking pixel. |
| `style-src 'self'` / `font-src 'self'` | Loads stylesheets and fonts strictly from the current origin. |
| `object-src 'none'` | Blocks embedded plugin resources like `object`, `embed`, and `applet`. |
| `base-uri 'none'` | Prevents `<base>` elements from altering the base URL for relative links. |
| `form-action 'self'` | Restricts form submission targets; does not inherit from `default-src`. |
| `frame-ancestors 'none'` | Prevents the page from being embedded in external frames; also does not inherit from `default-src`. |

This example policy disallows `data:` for scripts and avoids `*`, broad `https:`, or `'unsafe-inline'`. If a real feature requires data-URI images or WebSockets, grant permission on the **exact directive** (such as `img-src 'self' data:` or `connect-src 'self' wss://realtime.example`) after verifying the need. Never open `data:` globally across all resource types.

### 3.1. Servlet Configuration with Spring Security

Spring Security does not automatically generate a tailored CSP for every application. Declare the policy on the `SecurityFilterChain` serving the page:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    private static final String CSP = String.join("; ",
        "default-src 'none'",
        "base-uri 'none'",
        "object-src 'none'",
        "script-src 'self' https://cdn.metrics.example",
        "connect-src 'self' https://api.metrics.example",
        "img-src 'self' https://img.metrics.example",
        "style-src 'self'",
        "font-src 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'"
    );

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(CSP))
        );

        // Combine the config above with the application's existing authentication,
        // authorization, CSRF, CORS, and session management.
        return http.build();
    }
}
~~~

A matching HTML document:

~~~html
<link rel="stylesheet" href="/css/app.css">

<script src="/js/app.js" defer></script>
<script src="/js/dashboard.js" defer></script>
<script src="https://cdn.metrics.example/sdk.js" defer></script>
~~~

With this option, inline scripts like `<script>initDashboard()</script>` are blocked. Move initialization into `/js/dashboard.js`, and replace `onclick="save()"` with `addEventListener("click", save)` in external JavaScript.

**Limitation of allowlists:** If an allowed origin can serve arbitrary script content (such as a legacy JSONP endpoint or user-controlled upload path), an attacker can leverage that origin to run code. Thus listing reputable hosts still does not match the XSS resistance of strict nonce/hash-based CSP. Self-hosting and auditing a pinned copy of the SDK can reduce external-change risk, though security updates must still be maintained.

### 3.2. When Using Spring WebFlux

The syntax for a static policy on Reactive is similar, using `SecurityWebFilterChain` and `ServerHttpSecurity`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
    http.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp.policyDirectives(CSP))
    );
    return http.build();
}
~~~

Here `CSP` is the static policy constant as in the Servlet example; WebFlux authentication and CSRF settings belong in the same chain. Never use a Servlet `Filter` in a pure WebFlux app; if per-response nonces are required, implement a `WebFilter` and propagate the nonce via reactive context or view model.

## 4. Option B: Nonce-Based Strict CSP for Dynamic Scripts

When the page needs server-generated inline bootstrap code or the SDK dynamically loads additional scripts via `document.createElement("script")`, a stronger approach issues a **fresh random nonce per HTTP response** and attaches it to server-approved script tags.

Conceptual example:

~~~http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'nonce-RANDOM_VALUE' 'strict-dynamic' 'self' https://cdn.metrics.example; connect-src 'self' https://api.metrics.example; img-src 'self' https://img.metrics.example; style-src 'self'; font-src 'self'; form-action 'self'; frame-ancestors 'none'
~~~

In CSP Level 3, `'strict-dynamic'` permits root scripts carrying a valid nonce/hash to load child scripts dynamically. At the same time, CSP3-capable browsers **ignore** `'self'` and host allowlists inside `script-src` in this example. Consequently, any script tag parsed directly from HTML still **requires the nonce**, even for `/js/app.js` or the listed CDN URL. The trailing hosts serve solely as backward compatibility for older CSP implementations.

Do not add `'strict-dynamic'` unless dynamic script delegation is actually needed: it grants script-loading capability to trusted SDKs, increasing risk if an SDK constructs script URLs from attacker-controlled data. If every static script tag can carry a nonce and no dynamic loader exists, `script-src 'nonce-{NONCE}'` is simpler.

### 4.1. Generating a Nonce and Setting the CSP Header on Servlet

The snippet below illustrates a `OncePerRequestFilter` generating 16 bytes (128 bits) via `SecureRandom`, Base64-encoding them, storing the nonce as a request attribute, and writing the header **before** the view renders:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonceFilter extends OncePerRequestFilter {
    private final SecureRandom secureRandom = new SecureRandom();

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        byte[] randomBytes = new byte[16];
        secureRandom.nextBytes(randomBytes);
        String nonce = Base64.getEncoder().encodeToString(randomBytes);

        request.setAttribute("cspNonce", nonce);

        String policy = String.join("; ",
            "default-src 'none'",
            "base-uri 'none'",
            "object-src 'none'",
            "script-src 'nonce-" + nonce
                + "' 'strict-dynamic' 'self' https://cdn.metrics.example",
            "connect-src 'self' https://api.metrics.example",
            "img-src 'self' https://img.metrics.example",
            "style-src 'self'",
            "font-src 'self'",
            "form-action 'self'",
            "frame-ancestors 'none'"
        );

        response.setHeader("Content-Security-Policy", policy);
        chain.doFilter(request, response);
    }
}
~~~

Register the filter inside the Security filter chain so it runs before the request reaches MVC controllers and views:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.HeaderWriterFilter;

@Configuration
public class NonceSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.addFilterBefore(new CspNonceFilter(), HeaderWriterFilter.class);

        // Keep the application's authentication, CSRF, authorization, and other
        // header configurations in this SecurityFilterChain.
        return http.build();
    }
}
~~~

This is an **alternative** to the static `contentSecurityPolicy(...CSP)` configuration in Section 3—do not emit two conflicting CSP writers on the same response. Where a proxy/CDN also attaches CSP, designate one header owner or deliberately coordinate multiple policies: when multiple CSP headers are present, browsers enforce **all** of them, so one policy can never re-open what another blocks.

In Spring Boot applications, avoid registering `CspNonceFilter` as both a global Servlet filter and inside the Spring Security chain; the example instantiates it solely within the chain. With multiple `SecurityFilterChain` beans, ensure the chain serving HTML pages includes this filter.

### 4.2. Passing the Nonce to Templates in a Controlled Way

With Spring MVC and Thymeleaf, the controller exposes the request attribute to the model:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class DashboardController {
    @GetMapping("/dashboard")
    public String dashboard(HttpServletRequest request, Model model) {
        model.addAttribute("cspNonce", request.getAttribute("cspNonce"));
        return "dashboard";
    }
}
~~~

In `dashboard.html`, attach the nonce only to trusted scripts declared by the template:

~~~html
<script th:src="@{/js/app.js}" th:attr="nonce=${cspNonce}" defer></script>
<script src="https://cdn.metrics.example/sdk.js"
        th:attr="nonce=${cspNonce}" defer></script>
~~~

If an internal script genuinely needs inline bootstrapping, attach the nonce strictly to that server-declared `<script>` element. Still, prefer external files whenever possible for easier maintenance, testing, and asset caching.

Invariants to guarantee:

- The nonce uses the exact same value in **the header and the permitted script tags of a single response**; subsequent responses generate fresh values—never constants, timestamps, or predictable values.
- Never inject nonces via post-render string replacement across every `<script>` occurrence in HTML; doing so could accidentally bless attacker-injected tags.
- Never place nonces into public data, shared caches, or HTML fragments reused across users. HTML responses with dynamic nonces must be configured so shared CDNs do not cache them across users.
- When rendering error pages, redirects, or HTML through another chain, inspect actual headers and nonces on every path.
- A script nonce does not authorize `fetch`, images, fonts, or iframes; those remain governed by their own directives.

### 4.3. Choosing Between Hashes, Nonces, and Subresource Integrity

| Mechanism | When Appropriate | Caveats |
|---|---|---|
| `'self'` + host allowlist | Page loads scripts solely from controlled origins | Allowed origins may host unexpected endpoints; weaker against bypasses via dangerous endpoints on trusted hosts. |
| `'nonce-...'` | Dynamically generated HTML where the server selects executable scripts | Nonce must be fresh per response and match consistently between header and markup. |
| `'sha256-...'` in CSP | Static inline script snippet where dynamic nonces are impractical | Hash depends on exact script bytes including whitespace; editing the script requires updating the hash. |
| `'strict-dynamic'` | Trusted scripts must dynamically create and load child scripts | Delegates script-loading trust to allowed code; evaluate risks carefully with external SDKs. |
| `integrity` attribute (SRI) | Loading a CDN file with fixed content and pinned version | Detects file tampering against expected hash; does not replace CSP and requires proper CORS on cross-origin fetches. |

SRI and CSP solve different problems: SRI verifies that a CDN resource matches an expected content hash, while CSP governs whether the browser may load or execute that resource type from that source. For vendor SDKs updated frequently under a single URL, assess content-change risk, version pinning, and fallback behavior before adopting SRI.

## 5. Testing the Policy in the Browser and with Spring Security Tests

A CSP task is complete only when both allowed scenarios and simulated attacks behave as designed. Test against a production-like staging environment, inspecting **Network → Headers** for the HTML response and **Console** for CSP errors.

| Test Case | Action | Expected Result |
|---|---|---|
| T1 | Load `/js/app.js` | Runs normally. Under strict CSP, script tag carries the nonce. |
| T2 | Load `https://cdn.metrics.example/sdk.js` | Runs if the script tag complies with policy. |
| T3 | SDK calls `https://api.metrics.example/v1/events` | Permitted by `connect-src`; API server must still satisfy CORS if cross-origin. |
| T4 | SDK loads `https://img.metrics.example/pixel.gif` | Permitted by `img-src`. |
| T5 | Inject `<script>alert(1)</script>` into untrusted data | Does not execute; logs a `script-src` violation. |
| T6 | Add `onclick="alert(1)"` to an element | Does not execute when inline handlers are disallowed. |
| T7 | Load `https://unexpected.example/x.js` from HTML | Blocked, even if the external CDN returns HTTP 200. |
| T8 | Call `fetch("https://unexpected.example/data")` | Blocked by `connect-src`. |
| T9 | Execute `eval("2 + 2")` from an allowed script | Blocked by CSP because `'unsafe-eval'` is absent. |
| T10 | Embed the admin page in an iframe on another origin | Blocked by `frame-ancestors 'none'`. |
| T11 | Load HTML twice under the nonce strategy | Two responses have distinct nonces; each matches its own script tags. |
| T12 | Nonced script dynamically adds a child script under `'strict-dynamic'` | Child script runs if created cleanly by the trusted loader; audit what sources the SDK loads next. |

**Testing limitation:** MockMvc/WebTestClient verify that the header is emitted; they do not enforce browser policies. Verifying script, iframe, and resource blocking requires a real browser or browser automation tool.

MockMvc example to catch accidental loss of CSP during chain edits:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@SpringBootTest
@AutoConfigureMockMvc
class CspHeaderTest {
    @Autowired MockMvc mvc;

    @Test
    void htmlResponseHasCsp() throws Exception {
        mvc.perform(get("/dashboard"))
            .andExpect(header().string("Content-Security-Policy",
                containsString("object-src 'none'")));
    }
}
~~~

Replace `/dashboard` with a real HTML endpoint handled by the target chain, providing authentication/test users if the route requires login. For the nonce strategy, assert that the header contains `'nonce-` and compare two consecutive responses to prove nonces do not repeat. Never assert a fixed nonce value since it must be random.

## 6. Safe Rollout Using Report-Only

Before switching CSP to enforcement mode, deploy the candidate policy under `Content-Security-Policy-Report-Only`. Spring Security supports this directly:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(CSP + "; report-uri /csp-report; report-to csp-endpoint")
        .reportOnly()
    )
);
~~~

Configure the matching HTTP reporting endpoint (when using `report-to`):

~~~http
Reporting-Endpoints: csp-endpoint="https://portal.example/csp-report"
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self' https://cdn.metrics.example; object-src 'none'; base-uri 'none'; report-uri /csp-report; report-to csp-endpoint
~~~

This illustrates a **static policy**. Deploy the `/csp-report` endpoint before enabling collection: accept valid `application/csp-report` (legacy) and `application/reports+json` (Reporting API) POSTs, enforce size/rate limits, scrub sensitive fields from logs, and never blindly trust client-sent report payloads. If Spring Security CSRF is active, handle tokenless POST reports deliberately—consider CSRF exemption strictly for that stateless report-collection route with abuse controls. `report-uri` is being superseded by `report-to`, though both are commonly configured together for browser compatibility.

Rollout sequence:

1. **Inventory:** catalog every script, network request, image, style, and iframe actually used by the page; remove unused scripts.
2. **Report-Only:** deploy the candidate policy to staging and aggregate reports by page, browser, `effective-directive`, and `blocked-uri`.
3. **Triage:** separate legitimate blocked assets from user browser extensions, misconfigurations, and anomalous scripts. Add an origin only with verified usage evidence and a clear owner.
4. **Enforce:** switch to `Content-Security-Policy` once core flows work and reports stabilize; continue watching Console errors, reports, and login/checkout flows.
5. **Regression:** re-run the suite whenever adding an SDK, changing CDNs, updating bundles, upgrading Spring Security, or modifying page rendering.

You can run an enforced baseline policy **simultaneously** with a stricter proposed policy in Report-Only to evaluate upcoming tightening. When testing nonces under Report-Only, use the same nonce-generation logic for markup; mismatched nonces trigger false violation reports even for valid scripts.

## 7. Diagnosing Common Integration Failures

| Symptom | Most Likely Cause | Resolution |
|---|---|---|
| Internal scripts blocked after enabling `'strict-dynamic'` | HTML `<script>` tags lack the nonce; CSP3 browsers ignore `'self'` in `script-src` | Attach the response's nonce to root script tags or adjust the CSP strategy. |
| SDK loads, but `fetch` triggers a CSP violation | `connect-src` omits the API origin | Add the verified API origin to `connect-src`; then check CORS separately. |
| `fetch` passes CSP, yet browser reports a CORS error | API server does not allow the origin, method, or header via CORS | Configure CORS on the API server; CSP does not grant cross-origin read access. |
| SDK UI fails to render | SDK requires inline CSS, an iframe, worker, image, or child script missed in inventory | Inspect violation reports by directive; request vendor domain/technical specs; open only required permissions. |
| Page works on staging, breaks behind CDN/proxy | Proxy overwrites CSP, multiple CSP headers apply together, or nonced HTML is cached | Inspect raw headers on the final response, proxy rules, and HTML caching. |
| `nonce` appears in header, yet scripts remain blocked | Header and HTML use different nonces, tag lacks nonce, or nonce was generated after rendering | Read the nonce from a single per-response request attribute/model. |
| Inline `onclick` or `eval` blocked | Code still relies on CSP-restricted execution patterns | Move event handlers to external JS and eliminate `eval`; never enable `'unsafe-inline'` or `'unsafe-eval'` as a quick fix. |
| Flood of reports from individual browsers | Extensions, ad blockers, or varied browser environments | Correlate user agents, document URLs, and actual routes; never blindly allowlist unknown hosts. |

Spring Security deployment reminders:

- **Multiple SecurityFilterChains:** each request runs only the first chain matching its matcher. Verify the chains serving HTML, logout, error pages, and other CSP-requiring routes rather than configuring only API chains.
- **Reverse proxies:** the final response headers determine browser behavior. Two enforced CSP headers on the same response are intersected by the browser—a later header cannot re-grant what an earlier header forbade.
- **CSP vs. CSRF/CORS:** CSP restricts which resources and actions a page may use. CSRF protects state-changing requests against forgery; CORS governs whether cross-origin scripts may read responses. All three complement each other.
- **CSP vs. XSS:** continue context-aware output encoding, input controls, and avoiding dangerous DOM APIs like assigning untrusted HTML to `innerHTML`. CSP is a damage-mitigation layer, not a substitute for fixing XSS sources.
- **Third-party SDKs:** review version updates, data processing agreements, DOM access, and CDN compromise blast radius. Remove unneeded SDKs from sensitive pages.

## 8. Practice Exercises and Acceptance Criteria

**Exercise 1 — Policy Design:** Given a page using `/js/app.js`, an SDK at `https://cdn.metrics.example`, an API at `https://api.metrics.example`, and images at `https://img.metrics.example`, write a CSP blocking inline JS, `eval`, and scripts from unknown origins. Compare with Section 3 and explain why `connect-src` must be declared separately.

**Exercise 2 — Upgrading to Nonces:** Suppose the SDK dynamically creates additional script elements via JavaScript. Migrate to a nonce-based policy, identify where the nonce is generated and attached in the template, and evaluate whether `'strict-dynamic'` is truly necessary. Inspect two consecutive responses and prove the nonce changes.

**Exercise 3 — Failure Investigation:** After deployment, `/js/app.js` is blocked despite `'self'`, and the metrics API call also fails. For each error, inspect `effective-directive` and `blocked-uri`, explain the root cause involving `'strict-dynamic'` or `connect-src`, and propose the minimal fix.

**Acceptance criteria:**

- Final HTML responses carry the exact CSP header for the target environment, with no unintended duplicate CSP headers.
- Approved internal scripts and SDK run cleanly; real `fetch` and image requests map to the right directives.
- Nonce-less/hash-less inline scripts, inline event handlers, `eval`, and unknown-origin scripts are blocked in Enforce mode.
- When using nonces, values are cryptographically random, change per response, and match allowed script tags.
- Report-Only was observed prior to enforcement; exceptions are justified by functional need and technical evidence.
- Integrating CSP does not drop Spring Security authentication, CSRF, CORS, or other security headers.

## 9. References

- [Spring Security — Security HTTP Response Headers (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Security HTTP Response Headers (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — script-src and strict-dynamic](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src)
- [OWASP Cheat Sheet — Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
