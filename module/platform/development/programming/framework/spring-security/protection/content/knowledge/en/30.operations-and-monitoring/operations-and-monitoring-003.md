# Moving CSP from Report-Only to Controlled Enforcement

## Objectives and Scope

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, **Content Security Policy (CSP)** is a browser-side defense layer that restricts the resource origins and script behaviors a document may use. Spring Security can emit CSP headers, yet **choosing policies, investigating violations, and switching to active blocking** require joint effort across frontend, backend, security, and operations.

A web page may work fine under **Content-Security-Policy-Report-Only**, yet render blank or lose functionality when switched to **Content-Security-Policy** enforcement (*Enforce*). Conversely, leaving Report-Only on indefinitely means the policy only generates reports without blocking unauthorized resources under reporting-capable directives. You therefore need a structured path — **observe → remediate → test → canary → Enforce → monitor** — with concrete gates.

This lesson aligns with the **SPRING_SECURITY_HTTP_PROTECTION** scope: security headers, CSP, CSRF, CORS, HSTS, HTTP firewall, and session protection. The focus is on **controlled CSP transition** in **Servlet and Reactive/WebFlux** applications, where frontend HTML may be served by Spring, a CDN, or a separate gateway.

After completing this lesson, you will be able to:

1. Distinguish **CSP Report-Only** from **CSP Enforce**, including when both headers appear together.
2. Build an inventory of scripts, styles, images, fonts, connections, iframes, and endpoints per user flow before authoring a policy.
3. Design a **stricter candidate policy** and violation reporting with strict data controls that avoid logging tokens/sessions.
4. Migrate from inline scripts/styles and arbitrary origins to **nonces, hashes, code refactoring**, and reviewed host allowlists.
5. Configure CSP on **`HttpSecurity` (Servlet)** and **`ServerHttpSecurity` (WebFlux)** at the exact point serving the HTML document.
6. Run an **existing Enforce policy** in parallel with a **candidate Report-Only policy** when needed.
7. Set up **CI gates, browser E2E tests, CSP violation metrics, canary thresholds, and rollback runbooks**.
8. Explain CSP's limits: it does not replace input validation, output encoding, CSRF, authentication, authorization, or TLS.

## 1. How Do Report-Only and Enforce Differ?

These two headers are **not equivalent**:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'
~~~

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'
~~~

- **Report-Only:** The browser evaluates the candidate policy and may log warnings or send violation reports, yet **does not block loads/execution solely due to that experimental policy**. Report delivery depends on browser support, sampling, and the collection path.
- **Enforce:** The browser **enforces restrictions** per supported directive; non-compliant resources or behaviors can be blocked. An enforced policy can also emit reports when reporting directives are configured.
- **Simultaneously:** You can emit **an approved active Enforce policy** alongside **a stricter candidate Report-Only policy**. The browser continues blocking per Enforce while the candidate yields signal on expected impact if enabled. Report-Only **does not weaken** an active Enforce policy.
- **Multiple Enforce policies:** Browsers apply each delivered policy; in practice an action must satisfy **all active policies**, rather than picking the most permissive one. Accidentally duplicated headers can unexpectedly break resources.
- **CSP in `<meta>` tags:** Has limitations compared to HTTP headers — for example, lacking a full equivalent for Report-Only and certain directives; prefer **HTTP response headers on the HTML document**.

### 1.1. Transition Diagram

~~~mermaid
flowchart LR
    A["Inventory resources and user flows"] --> B["Define CSP candidate"]
    B --> C["Report-Only and collect reports"]
    C --> D["Triage violations, fix app"]
    D --> E["E2E/CI regression + baseline"]
    E --> F["Canary: enable Enforce for cohort"]
    F --> G{"Errors/violations and SLOs met?"}
    G -->|Yes| H["Expand Enforce"]
    G -->|No| I["Halt canary, rollback matching policy"]
    I --> D
    H --> J["Monitor CSP/drift post-release"]
~~~

**Never rename the header from Report-Only to Enforce first and hunt for bugs afterward.** Functional breakage will hit users faster than you can triage and commonly triggers a dangerous knee-jerk reaction: opening `script-src *` or `unsafe-inline` just to bring the page back.

### 1.2. What Risks Does CSP Mitigate, and What Does It Not Solve?

CSP helps **restrict loading and execution of scripts, styles, and other resources from unauthorized origins**, depending on directives and browser support. A solid CSP can reduce the blast radius of certain XSS vulnerabilities; `frame-ancestors` helps defend against clickjacking, and `object-src` restricts plugins/objects.

However, CSP **does not guarantee prevention of all XSS**; an already-authorized script can still manipulate the DOM and send requests with the page's privileges. CSP does not replace:

- **Output encoding, template escaping, DOM sanitization, and Trusted Types** where appropriate.
- **`CsrfFilter`/`CsrfWebFilter`** for state-mutating cookie-authenticated requests.
- **CORS allowlists** to restrict which JavaScript origins can read credentialed API responses.
- **Authentication, authorization, rate limiting, and business input validation**.
- **TLS/HSTS** against transport tampering or protocol downgrades.
- **HTTP firewall and URL normalization** on Servlet/gateway.
- **`Secure`/`HttpOnly`/`SameSite`** on session cookies and session lifecycle management.

CSP is **defense in depth**, never a reason to remove other HTTP protection layers.

## 2. Picking the Right Response: Which Origin's HTML Document Does CSP Protect?

A typical SPA architecture looks like:

~~~text
Browser
  https://app.example.com/            <- HTML document, JS bundles
  https://static.example.com/app.js    <- static asset/CDN
  https://api.example.com/api/orders   <- JSON API + cookie/auth
~~~

**The CSP protecting the document must be sent on the HTML response from `app.example.com`.** A CSP header on a JSON response from `api.example.com` **does not propagate** to the document loaded from `app.example.com`.

If Spring MVC or WebFlux serves the HTML, configure CSP on the Spring Security chain serving that HTML. If a CDN/static host serves the HTML, the policy must live at the **frontend origin/CDN**. If a gateway modifies responses, verify at the **public HTTPS edge** after all hops.

### 2.1. Inventory All Entrypoints Instead of Checking Only the Home Page

| Page / Surface | Resources and Behaviors Typically Requiring Inspection |
| --- | --- |
| Login and MFA | Forms, CSS, JS, captcha providers, redirects/SSO |
| SPA shell | Main bundle, chunk loading, CSS, icons, manifest |
| Profile/settings | Upload previews, avatar images, API calls, validation |
| Checkout/payment | Third-party scripts, iframes, redirects, `postMessage` |
| Documentation/docs | Syntax highlighters, inline snippets, iframe demos |
| Admin console | Widgets, charts, exports, embedded dashboards |
| Error pages | HTML generated by Spring, gateway, CDN, or WAF |
| Legacy SSR/templates | Inline scripts, inline event handlers, style attributes |
| Service worker/PWA | Workers, manifests, offline assets, caching |
| Reports/analytics | Beacons, image pixels, third-party scripts |

**Do not open the home page once and declare CSP ready.** Low-traffic flows such as logout, password reset, OAuth callbacks, 403/500 error pages, invoice printing, or popups often rely on distinct scripts or iframes.

### 2.2. Defining Ownership of HTML and Intermediate Responses

- **Spring app:** Does `SecurityFilterChain` or `SecurityWebFilterChain` match the HTML route?
- **Static CDN:** Are headers configured on the host/CDN, and do they vary across paths/regions?
- **Ingress/WAF:** Does it strip, duplicate, or overwrite CSP on 200/3xx/4xx/5xx?
- **Browser:** Is it Enforce or Report-Only, which directives are supported, and are resources blocked?
- **CSP reporter:** Which browser, policy revision, and source sent the report, and was it scrubbed before storage?

A release should tie together **artifact digest, config revision, CDN policy revision, and CSP policy revision** for drift detection and consistent rollbacks.

## 3. Inventorying Resource Sources and Building a CSP Baseline

Before enabling Report-Only, start with an **asset/source inventory**. The inventory should distinguish required sources, legacy sources, untrusted sources, and unverified sources.

| Directive | Behavior Group | Practical Inventory |
| --- | --- | --- |
| **default-src** | Fallback for certain directives when unspecified | Restrictive baseline; never default to wildcard out of habit |
| **script-src** | Script execution and related script behaviors | Bundles, dynamic imports, third-party JS, inline code |
| **script-src-elem / script-src-attr** | Script elements and inline attributes in supporting browsers | Script tags, inline event handlers |
| **style-src** | Stylesheets and inline styles per supported semantics | CSS bundles, critical CSS, style attributes |
| **img-src** | Images and image URL sources | Image CDNs, avatars, `blob:`/`data:` only if truly needed |
| **font-src** | Font downloads | Self-hosted fonts/font CDNs |
| **connect-src** | `fetch`, XHR, WebSocket, EventSource, and other JS connections | APIs, realtime, analytics, reporting SDKs |
| **frame-src** | Embedded frames loaded by the document | Payment/SSO iframes, video |
| **frame-ancestors** | Origins allowed to embed the document | Per-page clickjacking policy |
| **object-src** | `<object>`/`<embed>` and plugin content | Usually set to `'none'` |
| **base-uri** | Document `<base>` value | Usually `'self'` or `'none'` |
| **form-action** | Form submission targets | Login, checkout, SSO submit endpoints |
| **worker-src** | Workers/service workers | PWA workers or valid fallback |
| **manifest-src** | Web app manifest | Manifest URL |
| **report-uri / report-to** | CSP violation reporting target | Secure collector, bounded data |

**Pay attention to differing fallback rules**: do not assume every directive falls back to `default-src` (for instance, `frame-ancestors`, `form-action`, and `base-uri` must be declared explicitly if required for protection). Also, `connect-src` can affect WebSockets; test in real browsers.

### 3.1. A Candidate Policy Does Not Allowlist Everything Seen in Reports

Example **initial Report-Only** policy for an SPA with a separate-origin API:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.com; font-src 'self'; connect-src 'self' https://api.example.com; form-action 'self'; report-uri /__csp/report
~~~

This is an **intentionally restrictive example**. Apps using inline scripts, analytics, payment iframes, or runtime styles will emit violations — those are signals to analyze, not proof that every observed domain should be added.

**Never automatically add unknown origins to CSP just because a violation appeared**: a violation could stem from adware/browser extensions, script injection, an XSS attempt, or extension bugs rather than legitimate app functionality.

### 3.2. Keep Clickjacking and Plugin-Abuse Baselines Early

Even while `script-src` is still being tuned, consider including these directives early in applicable policies:

~~~text
object-src 'none';
base-uri 'self';
frame-ancestors 'none';
form-action 'self';
~~~

However, **`frame-ancestors 'none'` blocks your page from being embedded in any iframe**, so products needing legitimate embedding must list specific allowed ancestors. `form-action 'self'` can block form submissions to off-origin payment/SSO providers. Never copy all of them blindly without inventorying business flows.

### 3.3. Why Policy Versioning Matters

Record a revision identifier such as `csp-policy-v4` in **the release manifest or monitoring labels**, rather than stuffing a meaningless directive into CSP. When violations arrive, you must know the candidate policy version, frontend version, hostname, route group, and browser family; otherwise reports from two releases mix together and lead operations to fix the wrong thing.

## 4. Report-Only Needs Reliable Telemetry Without Leaking Secrets

Sending browser CSP reports to the backend does not mean logging raw JSON. Reports can contain **document URLs, blocked URLs, source files, line/column numbers, script samples**, and untrusted fields. A URL can hold **tokens, emails, or personal data in query strings** if a system has unsafe URL designs.

### 4.1. Two Reporting Mechanisms to Know

For supporting browsers, a configuration may include:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-to csp-endpoint; report-uri /__csp/report
~~~

- **`report-to csp-endpoint`** uses the Reporting API/`Reporting-Endpoints` in supporting browsers.
- **`report-uri /__csp/report`** is the legacy mechanism useful as a fallback for some browsers; its delivery and body format differ from `report-to`.
- Some browsers prefer `report-to` when supported and ignore `report-uri` in the corresponding policy. **Do not expect both endpoints to always receive the same violation.**
- A report-only policy may log warnings in DevTools yet **send no network report** if the endpoint is blocked, the browser lacks support, privacy settings block it, or sampling drops it.
- **`report-sample`** can include a snippet of inline script/style content in reports; assess data-leakage risk before enabling it.

**Do not treat zero reports as proof of zero violations.** Combine real browser tests, intentional synthetic violations in staging, and availability checks on the report collector.

### 4.2. Report Formats Are Not Uniform

Some browsers send the legacy payload format:

~~~http
POST /__csp/report HTTP/1.1
Content-Type: application/csp-report

{"csp-report":{"document-uri":"https://app.example.com/profile","violated-directive":"script-src-elem","blocked-uri":"https://cdn.example.net/a.js","disposition":"report"}}
~~~

The Reporting API may send an array of JSON objects with `Content-Type: application/reports+json` and different fields. Payloads are **untrusted input**; never treat `blocked-uri`, `source-file`, or any URL as trustworthy or safe to store verbatim.

### 4.3. Security Rules for the Report Collector

1. The endpoint only ingests **report data** and never mutates session or business state.
2. **Do not require user login** to record a report. Browsers may send reports without the credentials you expect.
3. Enforce **body size limits, rate limits, content-type validation**, and retention limits.
4. **Normalize** `document-uri` and `source-file` into route templates/host groups; strip query strings, fragments, and secrets.
5. Never store raw `Cookie`/`Authorization`, request headers, or script samples that might contain user data.
6. Restrict reporting origins and defend against spam per your threat model; never trust internet payloads as genuine browser reports.
7. Classify `disposition` (`report`/`enforce` when present), directive type, route group, and policy revision.
8. Never open wildcard credentialed CORS just so reports reach the collector; the reporting mechanism is not JavaScript `fetch`.
9. If the collector lives on another origin, verify browser compatibility and real network paths via tests rather than relying on a server 200.
10. A report endpoint hosted inside a Spring Security app needs a **separate, tightly scoped CSRF rule** if POSTs carry no CSRF token; never disable CSRF for `/api/**` or browser sessions.

### 4.4. Do Not Treat Every Violation as an Attack

| Report Group | Example | Remediation Direction |
| --- | --- | --- |
| **Legitimate app resource blocked** | Checkout script from approved payment domain | Review dependency, then allowlist exact origin/path or refactor |
| **Legacy inline script** | HTML template embedding script without nonce/hash | Move to external file, or use controlled nonce or hash |
| **Browser extension** | Extension-injected URLs | Classify and avoid loosening server policy just for extensions |
| **Library using `eval`** | Bundle triggering `unsafe-eval` violations | Identify dependency/build mode; change build config or library |
| **CSP reporting noise** | Older browsers, duplicate reports, parser quirks | Normalize and group |
| **Suspected XSS/probing** | Unexpected inline handler/script, unknown source | Investigate alongside scrubbed app logs; never auto-allowlist |
| **False positive from outdated origin policy** | API hostname changed while `connect-src` lagged | Update contract per deploy revision, run E2E tests |

Watch **volume, frequency, business paths, browser types, and rollout timing**. High traffic from an unknown domain still does not make it a valid dependency.

## 5. Phases for Moving from Report-Only to Enforce

### 5.1. Phase 0 — Declare Policy, Owners, and Boundaries

First, define:

- **HTML origins and routes in scope**, e.g., `app.example.com/` and `/checkout`, without conflating them with a separate JSON API host.
- **CSP revision** and corresponding frontend build/artifact, e.g., `policy-v4` with frontend `r42`.
- **Required directives** per threat model: `script-src`, `object-src`, `base-uri`, `frame-ancestors`, `form-action`, `connect-src`, etc.
- **Actually approved sources**; every external script needs an owner, justification, scope, and removal plan if unnecessary.
- **Critical workflows** and browser matrix to test: login/MFA, signup, password reset, checkout, admin, offline/PWA.
- **SLOs/SLAs and severity**: a broken checkout differs from a missing marketing font.
- **Rollback criteria** and who has authority to halt canary/revert CDN policy.
- **Privacy policy for CSP reports**; the report endpoint must never capture raw URLs, Cookies, sessions, or script snippets containing personal data.

Commit the policy in Git/Infrastructure as Code rather than keeping the final copy only in DevTools screenshots.

### 5.2. Phase 1 — Report-Only on Identified Documents

Emit **Content-Security-Policy-Report-Only** with the candidate CSP. Browsers continue operating under the existing policy while engineers inspect console warnings and normalized collector data.

The goal of this phase is not **zero reports at any cost**. The goal is to understand **which reports come from legitimate behavior, can be fixed, or merit investigation**.

Example aggregated report after scrubbing:

~~~text
policy_revision = csp-v4
route_group     = /checkout
directive       = script-src-elem
source_category = approved-payment-provider
browser_family  = chromium
disposition     = report
count           = 231
~~~

You do not need to store full document URIs, blocked URLs with tokens, or raw request bodies to classify issues. Metric labels must stay low cardinality.

**Report-Only limitations:** Not all CSP directives report identically under Report-Only vs Enforce; certain mechanisms like frame embedding have observation limits in report-only mode. **Enforce verification in staging/canary** is mandatory, especially for `frame-ancestors`, `sandbox`, and special navigation cases.

### 5.3. Phase 2 — Triage and Fix Root Causes Instead of Loosening CSP

Use this checklist for each violation cluster:

1. Which route and browser emitted it?
2. Is it reproducible in staging with the matching frontend version?
3. Is the source an approved dependency, app content, an extension, or an unknown script?
4. Can we **self-host, remove the dependency, or replace the inline script with an external module**?
5. If access must be granted: which origin, which directive, which route, and who approves?
6. Does changing script sources or `connect-src` affect CORS/cookies/CSRF/auth?
7. After fixing, is there a regression test, and does the report rate drop without unintended policy loosening?

For dependencies using `eval`, the fix is often switching production build configuration or upgrading/replacing the library. **Do not add `unsafe-eval` just to silence reports** without evaluating the impact.

### 5.4. Phase 3 — Full Testing in a Production-Like Environment

Once violations from legitimate functionality are resolved:

- Enable **Enforce in staging** with production-like TLS, hostnames, CDN, cookies, and CSP.
- Run browser E2E across primary supported desktop/mobile browsers; test login, OAuth popups, payment iframes, and error pages.
- Test an **unauthorized script scenario** using a harmless fixture: Enforce must block it per the expected directive.
- Verify allowed scripts still run and required third-party resources are unblocked.
- Verify UI, functionality, accessibility, client-side routing, dynamic chunks, service workers, and monitoring.
- Verify CSP at the public HTTPS edge, not only in Spring app unit tests.

**Never claim a policy works just because GET HTML returns 200.** Browsers can load 200 HTML while blocking every script required by the UI.

### 5.5. Phase 4 — Production Enforce Canary

Apply Enforce to **a subset of documents/hosts/routes or a consistently routed cohort**, avoiding random policy flipping across page loads within the same session if that pollutes measurements.

Example:

~~~text
0% Enforce  -> Report-Only across all documents in scope
5% Enforce  -> stable canary cohort, compared against control
25% Enforce -> if error/violation gates pass
50% Enforce -> continue verifying critical workflows
100% Enforce -> after approval and stability window
~~~

Percentages are **illustrative**, not mandatory formulas. Canarying by hostname, region, or route may be easier to control than user cohorts depending on infrastructure.

During transition you can emit:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /__csp/report
~~~

The **existing Enforce header** keeps blocking per baseline; the **candidate Report-Only header** measures the impact of a tighter `script-src`. When canary turns on candidate Enforce, replace the active policy and keep appropriate reporting to see what is blocked.

### 5.6. Phase 5 — 100% Enforce and Ongoing Maintenance

Once rollout completes:

- **The Enforce policy is the standard state** recorded in Git/manifests.
- You may keep **Report-Only for the next stricter candidate**, yet avoid leaving an unmonitored report-only policy running indefinitely.
- Monitor reports, browser UX/SLOs, policy drift, and new third-party asset changes.
- Every frontend release changing script/style sources must include CSP compatibility tests.
- Retire temporary exceptions by deadline/owner rather than turning them into permanent wildcards.
- During an incident, roll back the matching **policy + frontend artifact + CDN config**; rolling back a header does not immediately clear browser caches or user state.

## 6. Addressing Inline Scripts, Styles, and eval Before Active Blocking

Legacy apps often contain inline scripts, inline event handlers, style attributes, and runtime bundlers needing `eval`. This is the primary reason Enforce rollouts fail despite pages running smoothly under Report-Only.

### 6.1. Anti-Pattern: Allowing All Inline Scripts

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; object-src *
~~~

This policy keeps things running yet **severely undermines XSS reduction** and should be treated as a high-risk exception, not the end goal of migration.

Prefer:

1. **Move inline JavaScript into static files** on the same origin, managed through the build pipeline.
2. For SSR requiring inline scripts, use a **freshly generated random nonce per HTML response**, passing the exact nonce in both the CSP header and the script element.
3. For immutable inline snippets with fixed content, use **script source hashes** computed at build/release time.
4. Replace **inline `onclick`/`onload` handlers** with `addEventListener` inside allowed scripts; a nonce on a `<script>` tag does not automatically authorize inline event attributes.
5. For styles, prefer external stylesheets/classes, or choose hashes/nonces appropriate to your goals and browser support.
6. Eliminate **`eval`/`new Function`**, review production bundler devtool settings; never copy dev build settings into production.

### 6.2. Nonces on HTML Documents

An HTML response can use:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'nonce-BASE64_RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Cache-Control: no-store
~~~

~~~html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <script nonce="BASE64_RANDOM_PER_RESPONSE">
      window.initialFlags = { featureA: true };
    </script>
  </head>
  <body>
    <div id="app"></div>
  </body>
</html>
~~~

**`BASE64_RANDOM_PER_RESPONSE` is only a placeholder.** In real implementations, the nonce must come from a CSPRNG, be unpredictable, be **fresh on every HTML response**, and match verbatim between the CSP header and the authorized element's `nonce` attribute.

**Never use** a fixed nonce in `application.yaml`, build artifacts, shared-cached CDN templates, cookies, or URLs. When HTML contains per-response nonces, enforce an appropriate cache policy so a generated HTML response is never shared across users or reused long-term.

A nonce alone does not make unescaped data embedded inside a script safe. **Proper output encoding/JSON serialization is still required** to avoid turning user data into JavaScript.

### 6.3. Generating Nonces Safely in Java

This is a **helper** for the document rendering layer, not a complete `SecurityFilterChain`:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonceFactory {

    private final SecureRandom random = new SecureRandom();

    public String newNonce() {
        byte[] bytes = new byte[16]; // 128 random bits
        random.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
~~~

Servlet/Reactive SSR integration flow:

1. Generate a nonce **once per HTML response**.
2. Store the nonce in the request/exchange render context before template execution.
3. Render the nonce onto each genuinely authorized script element.
4. Attach that exact nonce to the **`Content-Security-Policy` HTTP response header**.
5. Do not let a second static CSP writer overwrite the dynamic header or inject a conflicting policy.
6. Never log nonces like credentials, put them in URLs, queries, or metric labels; never shared-cache dynamic HTML.
7. Add regression tests confirming header nonce matches HTML nonce while differing across independent responses.

For **static SPAs served by a CDN**, external JS bundles with a host allowlist or build-time hashes for immutable inline snippets are usually simpler than embedding fixed nonces in static HTML files.

### 6.4. Hashes for Immutable Inline Snippets

If an inline JS snippet never varies by user/session, use the digest of its **exact content bytes** (including whitespace/newlines per CSP rules). Policy form:

~~~http
Content-Security-Policy: script-src 'self' 'sha256-<base64-digest>'; object-src 'none'; base-uri 'self'
~~~

The string **`base64-digest` is a placeholder**; compute it via build-pipeline tooling from the actual script content and ship it in the policy alongside the release artifact. Changing a single whitespace character breaks the hash match.

Hashes are **unsuitable for inline scripts containing per-response dynamic user data** if you only hardcode an old digest. For dynamic content, prefer externalization or per-response nonces.

### 6.5. strict-dynamic and Trust Propagation

In browsers supporting CSP Level 3, `script-src` with nonces/hashes and **`strict-dynamic`** can allow trusted scripts to load additional scripts through trust propagation.

Key points:

- Host/scheme allowlists behave differently when combined with `strict-dynamic` in supporting browsers; do not assume every origin list still applies as before.
- A nonced script that fetches code from untrusted URLs remains risky. **Grant nonces only to code you review and trust.**
- Older browsers have varying support, so test and design fallbacks intentionally.
- `strict-dynamic` does not replace **SRI (Subresource Integrity)** for external resources where applicable; nor does SRI replace CSP.
- Never use `strict-dynamic` as a shortcut to skip inventorying third-party scripts.

### 6.6. Styles, Event Handlers, WebAssembly, and Trusted Types

Cases requiring separate attention:

| Case | Risk Under Enforce | Remediation Direction |
| --- | --- | --- |
| Inline style attributes | `style-src` blocks certain style injections | Move to classes/stylesheets; evaluate `style-src-attr` if truly needed |
| Inline event handlers | `onclick`/`onload` may be blocked | Refactor to `addEventListener` instead of opening `unsafe-inline` |
| Runtime CSS-in-JS | Framework injects dynamic `<style>` tags | Use nonces/style policy per framework capability or static CSS builds |
| `eval`/`new Function` | `script-src` disallows `unsafe-eval` | Fix dependency/build mode; evaluate short-term exceptions |
| WebAssembly compilation | Some browsers restrict unless `wasm-unsafe-eval` is allowed | Test workers/Wasm and apply intentional policy |
| Trusted Types | Browser support varies; apps have legacy DOM sinks | Test report-only/compat; refactor DOM sinks before enforcing |
| `blob:`/`data:` URLs | Used for workers/images/previews | Allow only in exact needed directives/places; never open `script-src data:` |
| WebSockets | `connect-src` may need `wss://` endpoints | Test realtime flows, not only fetch/XHR |

For Trusted Types, directives like **`require-trusted-types-for 'script'`** are an additional layer with specific browser support; do not treat them as universal across all CSP versions. Choose a separate adoption path and test thoroughly.

## 7. Third-Party Sources, Login/SSO, Payments, and Related CSP

### 7.1. Classifying Dependencies by Function

- **Payment providers:** May require corresponding `script-src`, `frame-src`, `connect-src`, and `form-action`. Some providers vary hosts by region/country; consult official docs and test in real sandboxes.
- **OIDC/OAuth login:** Browsers may open popups, redirects, form submissions, or silent login iframes. CSP and COOP/COEP can break legacy flows; do not test only the API token endpoint.
- **Analytics/telemetry:** May require `connect-src` or `img-src`. Weigh privacy/security and avoid arbitrarily allowlisting hosts.
- **Captcha/anti-bot:** May require multiple script/frame/connect origins; review vendors and test fallbacks.
- **CDN fonts/images:** Consider self-hosting where feasible to reduce policy complexity.
- **Dynamic imports/module chunks:** New deployments may change chunk origins or asset paths; test lazy routes, not only the landing page.
- **PWA/service workers:** `worker-src`, update lifecycles, and offline HTML caches can cause CSP version mismatches.

### 7.2. CSP Does Not Replace Trust Controls for Third-Party Scripts

Allowing an external script means that script can interact with the DOM under the page's privileges. A broad allowlist for a vendor does not guarantee vendor code cannot change.

Assess dependency integrity, origin ownership, version pinning, SRI where appropriate, and a retirement plan when no longer needed. Never use reports from unknown domains as justification to grant access without an owner.

### 7.3. One CSP Across Every HTML Route May Be Too Rigid or Too Broad

If `/checkout` needs a payment iframe while other pages do not, consider **per-route/document-group policies**:

~~~text
/               -> script-src for SPA; frame-ancestors 'none'
/checkout       -> add approved payment provider frame-src
/admin          -> stricter script-src; form-action 'self'
/legacy/reports -> Report-Only phase with sunset deadline
~~~

However, complex policy routing increases the risk of **matcher/CDN cache mix-ups or bypasses**. Every group must have automated tests, an owner, and accurate URLs after reverse-proxy rewrites.

**Never use `User-Agent`, client name, or a user-supplied query parameter to downgrade CSP.** Rollout cohorts must rely on trustworthy, observable routing mechanisms.

## 8. Servlet: Selecting Report-Only or Enforce CSP via Versioned Policy

Examples use **Spring Boot 3.x, Spring Security 6.x, and Java 17+** on Servlet. With Boot 3, Servlet APIs live under the **`jakarta.servlet`** namespace.

### 8.1. Fail-Fast Validated Configuration

Avoid a global `security.enabled=false` flag or an empty CSP fallback. Declare the mode explicitly in Spring Boot external configuration:

~~~yaml
app:
  security:
    csp:
      mode: report-only
      directives: >-
        default-src 'self';
        script-src 'self';
        object-src 'none';
        base-uri 'self';
        frame-ancestors 'none';
        connect-src 'self' https://api.example.com;
        report-uri /__csp/report
~~~

When approved for Enforce canary, change `mode` to **`enforce`** in the config revision through the pipeline. Never allow production to silently fall back to report-only when config is missing.

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.csp")
public record CspPolicyProperties(String mode, String directives) {

    public CspPolicyProperties {
        if (!"report-only".equals(mode) && !"enforce".equals(mode)) {
            throw new IllegalArgumentException(
                "CSP mode must be report-only or enforce");
        }
        if (directives == null || directives.isBlank()) {
            throw new IllegalArgumentException(
                "CSP directives must not be empty");
        }
    }

    boolean isReportOnly() {
        return "report-only".equals(mode);
    }
}
~~~

The validation above is only a basic guardrail: production should add a policy linter to catch wildcards, unapproved `unsafe-inline`/`eval`, duplicate directives, syntax errors, forbidden hosts, and missing baseline directives.

### 8.2. Servlet SecurityFilterChain Emitting the Right Header Type

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableConfigurationProperties(CspPolicyProperties.class)
class ServletCspConfiguration {

    @Bean
    SecurityFilterChain browserChain(
            HttpSecurity http,
            CspPolicyProperties policy) throws Exception {

        return http
            .csrf(csrf -> csrf.ignoringRequestMatchers(
                (HttpServletRequest request) ->
                    "POST".equalsIgnoreCase(request.getMethod())
                        && "/__csp/report".equals(
                            request.getServletPath())))
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> {
                    csp.policyDirectives(policy.directives());
                    if (policy.isReportOnly()) {
                        csp.reportOnly();
                    }
                }))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/assets/**").permitAll()
                .requestMatchers(
                    HttpMethod.POST, "/__csp/report").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

**Operational explanation:**

- In **`report-only`** mode, Spring Security emits **`Content-Security-Policy-Report-Only`**. In **`enforce`** mode, it emits **`Content-Security-Policy`** for browser enforcement.
- **`CsrfFilter` continues protecting cookie-authenticated browser APIs.** Only collector POSTs at the **exact `servletPath`** skip CSRF validation because CSP report POSTs do not carry the app's CSRF header.
- **Never turn the report endpoint into a business API**: it only ingests sanitized telemetry without reading/mutating sessions or modifying user data.
- **`permitAll` does not mean unlimited spam**: the collector needs body limits, rate limits, schema validation, and log redaction.
- With a servlet context path, gateway rewrites, or custom servlet mappings, **`servletPath` may differ from the public URL**. Test the actual matcher rather than copying verbatim.
- The example shows only a subset of routes. A real app must declare login, logout, callbacks, health, and assets per policy; never flip `anyRequest().denyAll()` to `permitAll()` for convenience.
- Configuring CSP helps only **documents actually served by this Servlet chain**. If SPA HTML comes from a separate CDN, configure CSP on the CDN HTML origin.
- Multiple `SecurityFilterChain`s require matcher-order tests. Spring headers do not automatically appear on gateway-generated error pages.

This targets Spring Security 6.x without claiming every minor version shares identical DSL; build and test against your project's BOM.

### 8.3. Running Enforce Baseline Alongside Report-Only Candidate

If the system already has an Enforce CSP, you do not need to disable it to test a tighter candidate:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /__csp/report
~~~

On Servlet, you can keep one Enforce CSP writer and add a header writer for the candidate:

~~~java
import org.springframework.security.web.header.writers.StaticHeadersWriter;

// Alternative configuration snippet inside the HttpSecurity builder.
.headers(headers -> {
    headers.contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; object-src 'none'; base-uri 'self'"));
    headers.addHeaderWriter(new StaticHeadersWriter(
        "Content-Security-Policy-Report-Only",
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; base-uri 'self'; " +
        "report-uri /__csp/report"));
})
~~~

**This is a separate variant**; do not mix it unchecked into section 8.2's single-mode setup. Once the candidate is approved, promote it to Enforce; if needed, add a Report-Only header for the next candidate.

**Do not confuse two Enforce headers with one Enforce + one Report-Only**: multiple Enforce policies take effect together. If a gateway/CDN emits its own CSP, Spring's policy and the edge policy may both be enforced by the browser; align ownership and test actual responses.

### 8.4. CSP Does Not Replace CSRF, CORS, or Sessions

A strict `script-src` does not replace `CsrfFilter` for cookie-authenticated browser POSTs. A cross-site form can still trigger browser requests carrying cookies in permitted contexts. CSP also does not replace secure output escaping and DOM sanitization.

If an SPA calls a different-origin JSON API, the page's **`connect-src`** must permit that connection, while the API still needs an **exact-origin CORS allowlist**, authentication, authorization, and CSRF. Allowing an origin in `connect-src` does not let browsers bypass CORS; CORS does not allow scripts that violate `script-src` to execute.

Session cookies still need `Secure`, `HttpOnly`, and `SameSite` matching deployment. CSP does not make `HttpOnly` cookies readable by JavaScript.

## 9. WebFlux/Reactive: Same CSP Policy, Different DSL

Reactive apps use **`ServerHttpSecurity`**, **`SecurityWebFilterChain`**, **`ServerWebExchange`**, **`WebSession`**, and **`CsrfWebFilter`**. Do not copy Servlet's `HttpSecurity`/`HttpServletRequest` or `StrictHttpFirewall`.

### 9.1. Mode-Driven SecurityWebFilterChain

~~~java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableConfigurationProperties(CspPolicyProperties.class)
class ReactiveCspConfiguration {

    @Bean
    SecurityWebFilterChain browserReactiveChain(
            ServerHttpSecurity http,
            CspPolicyProperties policy) {

        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> {
                    csp.policyDirectives(policy.directives());
                    if (policy.isReportOnly()) {
                        csp.reportOnly();
                    }
                }))
            .authorizeExchange(auth -> auth
                .pathMatchers("/", "/assets/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

In this example, **the report collector lives outside the browser app**, requiring no CSRF exception in the Reactive chain. If the collector lives inside the WebFlux app, you must:

1. Exempt CSRF only for the **exact POST report endpoint** via a narrow `ServerWebExchangeMatcher` and negative tests.
2. Never disable CSRF across `/api/**` just to accept reports.
3. Limit body size/rate and avoid reading user sessions as a business action.
4. Test the exact request path after proxy rewrites and the WebFilter chain.
5. Verify other GET/POST routes still enforce CSRF per policy.

`ServerHttpSecurity` has version-specific APIs and behavior. Build and run `WebTestClient` against the approved BOM rather than inferring from a passing Servlet build.

### 9.2. Dual Headers on Reactive or CDN

If you need an Enforce baseline and a Report-Only candidate simultaneously, use **two clearly owned header writers** in the Reactive chain or on the HTML CDN/gateway. Never let a custom `WebFilter` and `ServerHttpSecurity` emit unmanaged duplicate headers. The final response could contain multiple conflicting Enforce policies and break resources.

In staging/canary, verify:

- The baseline **`Content-Security-Policy`** Enforce header is present if prior policy requires it.
- The candidate **`Content-Security-Policy-Report-Only`** header is present without accidentally renaming it.
- `WebTestClient` sees app-emitted headers; public HTTPS browsers see final headers after proxy/CDN.
- When promoting the candidate, existing `object-src`/`base-uri`/`frame-ancestors` are preserved.
- Gateway-generated error pages and redirects are tested separately.
- Canary policy versions do not flip unexpectedly across requests within the same user session.

### 9.3. Comparing Servlet and Reactive

| Responsibility | Servlet | WebFlux |
| --- | --- | --- |
| Security DSL | `HttpSecurity` | `ServerHttpSecurity` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| CSP | `HttpSecurity` `headers().contentSecurityPolicy` | `ServerHttpSecurity` `headers().contentSecurityPolicy` |
| Request | `HttpServletRequest` | `ServerWebExchange` |
| Session | `HttpSession` | `WebSession` |
| URL/path protection | `StrictHttpFirewall` and MVC matchers | Reactive parser/WebFilter/gateway |
| HTTP testing | `MockMvc` | `WebTestClient` |
| CSP report collector | Servlet controller/external service | Reactive handler/external service |

The same CSP directive can be emitted across both stacks, yet **actual headers and browser enforcement must be tested separately**.

## 10. CSP Reporting Collector: Preserving the Security Boundary

### 10.1. Browser Report POSTs Are Not Business POSTs

A CSP report may be sent by browsers in formats different from standard API JSON and **must not be assumed to carry an application session cookie or CSRF token**. The collector should only ingest telemetry and never perform business mutations.

Illustrative Servlet endpoint:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CspReportController {

    @PostMapping(
        path = "/__csp/report",
        consumes = {
            "application/csp-report",
            "application/reports+json"
        }
    )
    ResponseEntity<Void> receiveReport(
            @RequestBody(required = false) String rawBody) {

        // DEMO: Intentionally does not write rawBody to logs/storage.
        // A real collector must parse, scrub, and aggregate before storing.
        // Limit request size at ingress/server BEFORE
        // the body is bound to a String.
        return ResponseEntity.status(HttpStatus.NO_CONTENT).build();
    }
}
~~~

**This demo returns 204 and discards input**; it is not a complete collector. Checking body length inside the controller means the body is already bound in memory — too late to defend against huge payloads. Set request size limits at ingress/web server and apply rate limiting ahead of the parser.

### 10.2. CSP Report Processing Pipeline

~~~mermaid
flowchart LR
    A["Browser sends CSP violation"] --> B["Sessionless collector"]
    B --> C["Size/rate/content-type validation"]
    C --> D["Parse + scrub URL/query/body"]
    D --> E["Classify directive/source/route"]
    E --> F["Aggregate low-cardinality metrics"]
    F --> G["Dashboard/SLOs and security review"]
~~~

Metadata permitted after scrubbing:

~~~text
policy_revision=csp-v5
route_group=/checkout
effective_directive=script-src-elem
source_category=reviewed-payment-provider
browser_family=chromium
disposition=report
count=42
~~~

Never store verbatim:

~~~text
document-uri=https://app.example.com/profile?access_token=...
blocked-uri=https://cdn.example.com/js?email=...
script-sample=window.userSecret = ...
Cookie: JSESSIONID=...
Authorization: Bearer ...
~~~

**CSP reports are untrusted internet input**; do not assume they come from legitimate browsers. They can carry spam, log injection, high-cardinality DoS payloads, or personal data. Never use raw report fields as metric labels, and never forward raw JSON to APM/Sentry.

### 10.3. Operational Requirements for the Collector

- **Rate limits, max request bytes, schema/type validation, retention**, and restricted access control.
- Parser accepts only actually supported content types/shapes and never returns 500/stack traces on malformed reports.
- Scrub URL query strings/fragments before storage; map to approved hostnames/route groups.
- Never log `Cookie`/`Authorization` headers or echo raw payloads in error bodies.
- Never create new sessions to record telemetry; never rely on login cookies to authorize reports.
- CSRF exemptions (if needed) apply **only to the report POST**, never to broad route prefixes.
- When routing reports to a third-party service, evaluate data sent to the vendor and privacy policies.
- Maintain a synthetic canary report in staging to prove the pipeline works; zero reports never proves a policy is clean.

## 11. HTML CDN, Reverse Proxies, and Header Delivery Policy

### 11.1. Which Origin Owns SPA HTML?

~~~mermaid
flowchart TD
    A["Browser receives index.html"] --> B["CSP from HTML origin"]
    B --> C["Browser loads scripts/styles/iframes per CSP"]
    C --> D["SPA fetches API per connect-src"]
    D --> E["CORS/CSRF/auth on API backend"]
    F["Spring Security API"] --> E
~~~

If SPA HTML is a static `index.html` long-cached on a CDN, a hardcoded nonce in the file **fails the per-response fresh-nonce requirement**. Prefer external JS bundles, build-time hashes for immutable inline snippets, or true dynamic HTML generation with CSPRNG nonces and proper cache policies.

### 11.2. Avoiding Accidental Duplicate CSP Headers

Inspect each layer:

- Does Spring emit Enforce/Report-Only, and does the HTML route hit that chain?
- Does the gateway/CDN overwrite, append, or strip headers?
- Does the CDN serve cached HTML/CSP from an older policy revision after new frontend assets deploy?
- Do all regions/pods share the same CSP revision?
- Do ingress-generated HTML error pages carry a different policy from the main document?
- Are two Enforce policies being applied concurrently by the browser?
- Does the Report-Only candidate reach real browsers, or is it stripped after TLS termination?

**Never substitute a direct-to-app test for the public HTTPS edge.** If frontend HTML sits on a CDN host separate from the API, measure the frontend CDN separately.

### 11.3. HSTS, Cookies, and Proxies Still Require Independent Protection

CSP does not replace HSTS/TLS; when a proxy terminates HTTPS, verify:

1. Public HTTPS HSTS has the right `max-age` and `includeSubDomains` per domain policy.
2. CSP on the final HTML document is not altered incorrectly by the gateway.
3. Proxies sanitize untrusted client `X-Forwarded-Host`/`Proto` headers before the backend reads them.
4. Redirect `Location` points to the right HTTPS host and never emits session/JWT/CSRF tokens in URLs.
5. Session cookies carry proper `Secure`, `HttpOnly`, `SameSite`/`Domain`/`Path`.
6. APIs still enforce CSRF/CORS/authorization per authentication mechanism.
7. The CSP reporter never logs tokens/cookies into telemetry.

## 12. MockMvc: Verifying Headers, Mode, and Intact CSRF

The following tests assume a Spring Boot 3 / Spring Security 6 Servlet app with `CspPolicyProperties`, HTML `GET /`, `POST /__csp/report`, and `POST /api/orders`. When HTML is served separately by a CDN, add HTTP/browser tests against the real HTML origin.

### 12.1. Testing Report-Only Mode

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
    "app.security.csp.mode=report-only",
    "app.security.csp.directives=" +
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; report-uri /__csp/report"
})
class CspReportOnlyServletTests {

    @Autowired MockMvc mvc;

    @Test
    void candidateIsReportOnly() throws Exception {
        mvc.perform(get("/"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy-Report-Only",
                containsString("script-src 'self'")))
            .andExpect(header().doesNotExist(
                "Content-Security-Policy"));
    }
}
~~~

Expecting the Enforce header to be absent applies only to the **single-mode design** in section 8.2. If the system runs an **Enforce baseline plus Report-Only candidate**, tests must assert both headers match contract.

MockMvc checks only headers produced by the app; it **does not execute browser CSP** and does not verify CDN/gateway header preservation.

### 12.2. Testing Enforce Mode

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
    "app.security.csp.mode=enforce",
    "app.security.csp.directives=" +
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; frame-ancestors 'none'"
})
class CspEnforceServletTests {

    @Autowired MockMvc mvc;

    @Test
    void enforcedPolicyHasRequiredDirectives() throws Exception {
        mvc.perform(get("/"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("script-src 'self'")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().doesNotExist(
                "Content-Security-Policy-Report-Only"));
    }
}
~~~

Expecting no Report-Only header also applies only to **single-mode**. With dual policies, test baseline and candidate independently; prevent a CD pipeline from accidentally renaming both to Enforce.

**Header-existence tests alone are insufficient**: pair them with a policy linter catching `script-src` wildcards, unapproved `unsafe-inline`/`unsafe-eval`, or dropped core directives.

### 12.3. CSP Reporting POST Is a Narrow Exemption, Not a Business CSRF Bypass

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

// Test body snippet in a class with a MockMvc mvc field.
@Test
void cspReportIsAcceptedWithoutCsrfHeader() throws Exception {
    mvc.perform(post("/__csp/report")
            .contentType("application/csp-report")
            .content("{\"csp-report\":{\"violated-directive\":\"script-src\"}}"))
        .andExpect(status().isNoContent());
}

@Test
void businessPostStillRequiresCsrf() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"P100\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
~~~

A 204 test does not prove the collector parses/redacts/rate-limits payloads. Add tests for oversized bodies, malformed JSON, request floods, and zero session side effects inside the collector.

For 403 business POSTs, assert **no data changed**. CSRF remains independent of CSP Enforce.

### 12.4. Fail-Fast on Invalid Mode

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

@Test
void unsupportedCspModeMustFailValidation() {
    assertThrows(IllegalArgumentException.class, () ->
        new CspPolicyProperties("disabled", "default-src *"));
}
~~~

When deploying to production, test **resolved config** so there is no silent fallback to Report-Only caused by missing environment variables or unreviewed overrides.

## 13. WebTestClient: Testing CSP and CsrfWebFilter in WebFlux

### 13.1. Report-Only Mode

~~~java
// Test body snippet for WebTestClient with config mode=report-only.
webTestClient.get().uri("/")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Content-Security-Policy-Report-Only",
        ".*script-src 'self'.*");
~~~

If an Enforce baseline remains active, test both Enforce and Report-Only headers. Do not infer from GET 200 that browsers are not blocked by another Enforce policy.

### 13.2. Enforce Mode

~~~java
// Runs in a separate test context with mode=enforce.
webTestClient.get().uri("/")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Content-Security-Policy",
        ".*script-src 'self'.*")
    .expectHeader().valueMatches(
        "Content-Security-Policy",
        ".*object-src 'none'.*");
~~~

An `ApplicationContext` that already bound `mode` does not update automatically if you merely mutate a variable in test code. Use dedicated test profiles/contexts or `DynamicPropertySource` following the proper Spring Test lifecycle.

### 13.3. CSP Does Not Replace CSRF for WebSession Requests

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test snippet, requires java.util.Map and an actual POST /api/orders endpoint.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

`mockUser`/`csrf` are helpers; they **do not test real login, cookies/WebSession, or raw/XOR JSON token contracts**. Add integration tests running GET CSRF token with a session followed by POST with missing/invalid/valid tokens.

If `WebTestClient` passes while the browser fails, inspect the **HTML origin CDN, proxy CSP overrides, route `securityMatcher`s, and error pages** before loosening the policy.

## 14. Browser E2E: Proving CSP Actually Blocks Unauthorized Scripts

### 14.1. Harmless Fixture in Staging

A staging-only page for verifying enforcement, containing no user data:

~~~html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>CSP fixture</title></head>
<body>
  <div id="csp-fixture">blocked</div>
  <script>
    document.getElementById("csp-fixture").textContent = "executed";
  </script>
</body>
</html>
~~~

If the candidate `script-src 'self'` disallows inline scripts and this script has no nonce/hash:

- **Report-Only alone:** The inline script runs and the text becomes `executed`; a CSP report may be sent.
- **Enforce:** The inline script is blocked and the text stays `blocked`.
- **Dual-policy:** If an existing Enforce baseline already blocks inline scripts, the fixture is blocked even during the candidate's Report-Only stage. Tailor the fixture to the **actual baseline** so you do not mistake baseline blocking for candidate enforcement.

Use this test only in authorized staging/canary environments; do not ship un-nonced inline scripts to real production pages.

### 14.2. Playwright Test for the Fixture

~~~javascript
import { test, expect } from "@playwright/test";

test("CSP fixture obeys active policy", async ({ page }) => {
  await page.goto("https://staging.example.com/csp-fixture");

  const expectEnforce = process.env.CSP_EXPECT_ENFORCE === "true";
  const expected = expectEnforce ? "blocked" : "executed";

  await expect(page.locator("#csp-fixture")).toHaveText(expected);
});
~~~

CI sets `CSP_EXPECT_ENFORCE` according to the **approved stage**, never from a client-controlled query parameter or header in production.

### 14.3. Real User Flows That Must Be Verified

| User Flow | What CSP Can Break | PASS Signal |
| --- | --- | --- |
| SPA shell | Inline runtime, JS chunks, critical CSS | App mounts and routes properly |
| Login/MFA | Captcha, popups, `form-action`, iframes | Login completes, CSRF/session intact |
| API fetch | `connect-src` missing API origin | API succeeds, no CORS/CSRF failure |
| Checkout | Payment script, frames, redirects | Sandbox checkout completes |
| Profile/avatar | `blob:` image preview, workers | Preview/upload works |
| Admin console | Chart libs, CSS-in-JS, realtime | Dashboards and permissions work |
| Lazy routes | Dynamic imports on different CDN path | All critical routes load |
| Error pages | 403/404/500 HTML using separate JS/CSS | Not blank and no stack leaks |
| WebView/mobile browsers | Support differs from desktop | Critical flows succeed |
| Offline/PWA | Cached HTML, service workers | Policies/nonces do not mix across versions |

**GET HTML 200 does not prove a CSP rollout succeeded.** Browsers can receive HTML yet block all scripts that render the UI.

### 14.4. Zero Reports Is Not Proof of Safety

Browsers may lack `report-to`/`report-uri` support, privacy settings may block reports, the collector may be down, sampling/quotas may drop events, scripts may block telemetry, or Report-Only may not reflect full Enforce behavior. Combine:

1. **Staging synthetic violation canary** to verify the pipeline.
2. **Browser execution fixture** for Enforce.
3. **User-flow E2E** on real browsers.
4. **Policy header contract** at the HTTPS edge.
5. **Product outcomes** such as login/checkout completion and JS error rates.

## 15. Deployment Gates, CSP Metrics, and Go/No-Go Decisions

### 15.1. Signals to Monitor

| Signal | How to Measure | Alert |
| --- | --- | --- |
| CSP reports | Count/rate by directive, source class, route group, and disposition | New legitimate violations appear after release |
| Frontend errors | Unhandled errors, blank screens, chunk load failures | Possible CSP script block or CDN mismatch |
| Product flows | Login, MFA, checkout, submit, and navigation completion | Success rate drops vs baseline/control |
| Header contract | Enforce/Report-Only policy revision on HTML HTTPS edge | Missing CSP, wrong mode, or overwritten header |
| Browser block test | Synthetic inline script fixture in staging | Must not execute under expected Enforce |
| Session/CSRF | CSRF 403s, login loops, blocked cookie events | CSP blocking CSRF bootstrap or login JS |
| CORS | Trusted `Origin` OPTIONS and valid CORS responses | Do not confuse `connect-src` with CORS |
| CSP collector | Report ingest success, dropped data, sampling, availability | Never assume safe just because reports are low |
| Revision/drift | Artifact, HTML/CDN CSP revision per pod/region | An instance enforcing a weaker policy |
| Privacy | Synthetic canary and redaction tests | Collector/logs capturing sensitive URLs/tokens |

**CSP reports come from untrusted browsers/the internet.** An attacker can forge reports to spike error counts. Never trigger automated rollbacks solely from raw report counts without product validation and source classification.

### 15.2. Low-Cardinality Metric Examples

These names are **project-defined custom metrics**, not default Spring Security metric names:

~~~text
csp_violation_total{
  environment="prod",
  csp_revision="csp-v5",
  route_group="checkout",
  directive="script-src-elem",
  source_class="approved-payment-provider",
  disposition="report"
}

csp_header_contract_check_total{
  environment="prod",
  csp_revision="csp-v5",
  host_group="frontend-html",
  mode="enforce",
  outcome="pass"
}

csp_collector_ingest_total{
  environment="prod",
  report_format="reporting-api",
  outcome="accepted"
}
~~~

**Never use** CSRF tokens, JWTs, session IDs, emails, raw document URLs/queries, script samples, raw IPs, arbitrary `blocked-uri`s, or correlation IDs as metric labels. Use route templates and known host categories, keeping cardinality and data retention controlled.

### 15.3. Gates Before Enabling Canary Enforce

A sound go/no-go checklist:

1. **CSP linter PASS**: required directives present, risky exceptions reviewed, no unapproved wildcards/`unsafe-inline`.
2. **Asset/source inventory approved** per document group and frontend release.
3. **Report-Only candidate reaches the right HTML HTTPS origin** through CDN/ingress; policy revision matches manifest.
4. **CSP collector is healthy and scrubbing properly**; synthetic canary violations are captured in staging.
5. **Violations from legitimate functionality fixed** or covered by scoped exceptions with owner/expiry.
6. **Browser E2E PASS** for login/MFA/checkout/profile/admin and key routes.
7. **Enforce fixture PASS**: unauthorized scripts blocked, allowed scripts run.
8. **CSRF/CORS/authorization unweakened**: POST missing token still blocked, trusted preflight and cookies work.
9. **Canary routing stable**, metrics comparable against control cohort with sufficient browser coverage.
10. **Rollback prepared** for frontend artifact, Spring config, HTML CDN/edge policy, and user session impacts.

Never use a single absolute report count as the sole threshold. Define **thresholds grounded in baseline, traffic, browser coverage, and SLOs**, such as deltas in login/checkout completion between canary and control cohorts, new JS error rates, and blockages on critical routes.

### 15.4. Decision Matrix While Canary Is Active

| Observation | Suggested Decision |
| --- | --- |
| Script fixture blocked, user flows healthy, known violations addressed | Continue ramping canary as planned |
| Checkout loses payment frame/script | Pause ramp; fix candidate and re-test |
| SSO/login/MFA blocked | Halt or roll back per blast radius |
| One CDN region lacks CSP Enforce | Halt rollout, investigate drift |
| Extension reports rise while clean browser E2E passes | Classify as noise; do not hastily loosen `script-src` |
| Report count is 0 while collector canary is also missing | Insufficient signal to promote |
| CSRF 403s rise because bootstrap script didn't run | Fix script/CSP and re-test; never disable CSRF |
| CSP header present yet unauthorized script still executes | Inspect HTML origin, policy, multiple headers, fixture/browser |
| Two conflicting Enforce headers exist | Halt canary and establish single header owner |
| Reports contain sensitive URLs/queries/tokens | Stop capture/restrict access and handle privacy incident |

### 15.5. Monitoring After 100% Rollout

Once the policy is at 100% Enforce, maintain **synthetic header probes and browser UX metrics** to catch regressions from non-code changes: CDN rules, proxies, third-party scripts, analytics SDKs, CSP reporting providers, or browser updates.

Every temporary exception needs an owner, route scope, deadline, rationale, and test. If keeping Report-Only for the next tighter policy, record a clear **promotion goal** and deadline rather than leaving it unattended without anyone watching dashboards.

## 16. Runbook: Post-Deploy CSP Investigation and Controlled Rollback

### 16.1. Blank Page After Switching to Enforce

**Symptoms:** HTML GET still returns 200, yet the SPA fails to mount/hydrate or the JavaScript console logs CSP-blocked scripts.

**Response:**

1. Identify the **policy revision and frontend artifact** active on affected browsers.
2. Inspect the actual `Content-Security-Policy` on the **public HTTPS HTML document**, not just the JSON API.
3. Locate the blocked directive/source via browser DevTools and scrubbed reports.
4. Check inline script nonces/hashes, static JS origins, lazy chunks, and dynamic imports.
5. Compare canary vs control, browser versions, and source assets.
6. If critical flows are impacted, halt canary and roll back policy or frontend artifact **as a known-good pair**.
7. Never open `script-src` wildcards/`unsafe-inline` in production as an unreviewed patch.
8. Add a regression fixture and re-run E2E before re-promoting.

### 16.2. CSP Has Report-Only Yet No Reports Arrive

1. Verify the browser actually received **`Content-Security-Policy-Report-Only`** on the right HTML origin.
2. Check whether `report-to` groups, the `Reporting-Endpoints` header, and `report-uri` fallbacks point to the right host/path.
3. Inspect collector 204/4xx/429 responses, WAF, ingress, request size limits, content types, and rate limits.
4. Trigger a synthetic violation in staging and verify browser support for the active reporting mechanism.
5. Check ad-blockers/privacy settings, sampling, and browser matrix.
6. Never assume zero reports means zero violations; rely on browser E2E and fixtures.

### 16.3. Reports Spike After Frontend or Framework Upgrade

1. Correlate the spike timestamp with frontend builds, CSP revisions, and third-party script updates.
2. Separate **genuine app violations** from extensions, bot spam, and collector noise.
3. Group by route group, directive, and host category; avoid storing raw URLs with personal data.
4. Compare against the source inventory and affected E2E flows. For dynamic bundles, check if static asset origins changed.
5. Evaluate whether modifying `script-src`, `connect-src`, `frame-src`, or `style-src` is genuinely necessary.
6. Fix code/build or allowlist origins **with review**; never auto-allow every domain appearing in reports.
7. If canary Enforce is impacted, halt rollout until tests pass.

### 16.4. Login, OAuth Popup, or Payment Iframe Blocked

1. Determine whether it is **CSP**, **COOP/COEP**, **CORS**, **SameSite/third-party cookies**, or an authentication failure; they are not interchangeable.
2. Inspect CSP `frame-src`/`frame-ancestors`, `form-action`, `script-src`, `connect-src`, and the flow's redirect chain.
3. Check which document is framed: CSP `frame-ancestors` belongs to the **embedded document**, whereas `frame-src` belongs to the **parent document loading the frame**.
4. Check vendor sandbox endpoints and actual expected host origins.
5. Never disable CSRF or open wildcard credentialed CORS to work around CSP.
6. Re-verify login/logout, session cookies, and CSRF bootstrap after fixing.

### 16.5. CSP Dropped or Duplicated in One CDN Region

1. Compare headers directly from Spring, at ingress, and at the public HTTPS edge from multiple vantage points.
2. Identify header ownership: Spring, CDN/static hosting, WAF, or gateway.
3. Detect **two Enforce policies** or Enforce accidentally downgraded to Report-Only.
4. Reconcile the deployment manifest across artifacts, CSP revisions, and edge policies.
5. Drain traffic from the region/canary with weaker policy; fix via IaC/GitOps instead of untracked manual hotfixes.
6. Purge cached HTML if stale headers are held by cache rules, then re-measure.
7. Add a synthetic probe to catch wrong modes/values.

### 16.6. Tokens or User Data Appear in CSP Reports

1. Stop raw payload ingestion and lock down access to telemetry containing sensitive data.
2. Identify which fields contain query strings/tokens, access scope, and retention.
3. Never paste raw reports into chat or tickets during investigation.
4. Fix scrubbing before data export and replace token-bearing URLs with appropriate endpoints/bodies/headers.
5. If session cookies/JWTs/credentials leaked, evaluate invalidation/rotation per incident response policy.
6. Delete/purge affected data in supported stores according to organizational security procedures and obligations.
7. Run a staging synthetic canary and audit the entire pipeline.

### 16.7. Rollback Does Not Undo Every Effect Instantly

A CSP rollout can span:

- **Frontend HTML artifact** and generated nonces/hashes/CSP headers.
- **Spring Security mode/config revision** when Spring serves HTML.
- **CDN/ingress header rules** and distributed edge caches.
- **Service worker/offline HTML caches** holding prior versions.
- **Already-loaded browser documents** that received the prior policy until page reload.
- **Session/authentication state** that may be disrupted during login/callbacks.
- **CORS/HSTS/preflight caches** from separate policies with their own lifecycles.

Therefore a rollback must **restore a verified pair of artifact + CSP config + edge policy**, then re-run public HTTPS probes and browser E2E. Never declare success just because app pods started.

## 17. Hands-On Exercises

**Exercise A — Distinguish Both Headers:** Use a staging fixture containing an un-nonced inline script. Verify Report-Only only logs/reports while Enforce blocks; explain when an existing Enforce baseline alters expected test behavior.

**Exercise B — Inventory:** List script, style, connect, frame, font, img, worker, and `form-action` sources of an SPA across login/checkout/profile/admin/error flows.

**Exercise C — Classify Reports:** Given mock CSP reports containing extensions, a payment provider, `eval`, and an unknown URL, choose remediation actions without blindly allowlisting every source.

**Exercise D — Telemetry Privacy:** Build a staging CSP collector with body/rate limits, query/fragment scrubbing, and grouping by directive/route group. Prove zero raw tokens/sessions enter logs.

**Exercise E — Dynamic Nonce:** Render HTML with a 128-bit CSPRNG script nonce; verify the CSP header nonce matches the template in the same response yet differs across responses. Ensure nonce-bearing HTML is never shared-cached.

**Exercise F — Fixed Hash:** Pick an immutable inline script, compute its exact SHA-256 CSP hash, and run a regression test when a single character changes.

**Exercise G — Without `unsafe-inline`:** Convert inline `onclick` handlers to `addEventListener`, eliminate `eval` in production bundles, and test Enforce with a strict `script-src`.

**Exercise H — Servlet:** Configure `CspPolicyProperties` in `report-only`/`enforce` modes and write MockMvc tests for right headers; prove report POSTs succeed while business POSTs missing CSRF are rejected.

**Exercise I — Reactive:** Use `ServerHttpSecurity` CSP modes and `WebTestClient` to inspect headers. Contrast an external collector with an in-app WebFlux collector requiring a narrow CSRF exemption.

**Exercise J — Frontend CDN:** Put CSP on the JSON API while omitting it on CDN-hosted SPA HTML, proving the document is unprotected. Move the policy to the true HTML origin and verify in a browser.

**Exercise K — Third-Party Sandbox:** Integrate a test payment iframe, identify blocked `frame-src`/`form-action`/redirects, and fix only the reviewed directives/sources.

**Exercise L — Canary:** Design go/no-go gates, stop thresholds, and rollback criteria for a CSP candidate on a small cohort, comparing login/checkout success against control.

**Exercise M — Drift Drill:** Simulate one CDN region still on Report-Only while other regions enforce. Use multi-region probes and the release manifest to pinpoint the discrepancy.

**Exercise N — Incident Tabletop:** Suppose Enforce triggers a login loop while the CSP collector captures token-bearing URLs. Define triage priority for restoring user flows, protecting data, and post-fix verification.

## 18. Pre-Release Checklist and Summary

### 18.1. Release Readiness Checklist

| Item | PASS Criteria |
| --- | --- |
| **Scope** | Know which HTML origins/routes receive CSP; never conflate with JSON APIs |
| **Policy revision** | Git-reviewed, owned, approved sources, browser support verified |
| **Directives** | `script`/`style`/`connect`/`frame`/`form`/`object`/`base`/`ancestors` match threat model |
| **Reporting** | Report-Only candidate has healthy collector, scrubbed data, understood sampling |
| **Inline scripts** | Externalized or using proper nonces/hashes; avoid unapproved `unsafe-inline`/`unsafe-eval` |
| **Nonce/hash** | CSPRNG nonce per response; exact byte hashes per artifact; no shared-cached dynamic HTML |
| **Third-party** | Payment/SSO/captcha/analytics reviewed and tested in sandbox |
| **Servlet** | `SecurityFilterChain` emits right mode/header without disabling business CSRF |
| **Reactive** | `SecurityWebFilterChain` emits right mode/header; collector handled separately |
| **CSP header contract** | Enforce and Report-Only carry exact names/values, no unintended duplicate Enforce |
| **HTTPS edge** | Browser receives CSP at HTML origin after proxy/CDN, not just direct to Spring |
| **Browser E2E** | Negative fixture test and login/checkout/profile/admin/error flows PASS |
| **CSRF/CORS/session** | Cookies and tokens intact; exact-origin CORS; POST without CSRF still blocked |
| **Canary** | Stable routing; rollout gates/owners/rollback ready |
| **Observability** | Bounded metric labels; CSP reports leak no URL queries/tokens/cookies |
| **Drift** | Artifact/CSP/CDN versions match across pods and regions |
| **Rollback** | Known-good artifact/config/edge policy pair recoverable and re-testable |
| **Post-deploy** | Synthetic probes, collector health, and UX/SLOs monitored continuously |

### 18.2. Twelve Principles to Remember

1. **Report-Only is an observation phase, not enforcement.**
2. **Enforce blocks unauthorized resources**, so test browser behavior rather than header text alone.
3. **You can keep an Enforce baseline while testing a Report-Only candidate**; report-only does not weaken the baseline.
4. **CSP must live on the HTML document origin**, not solely on a differently hosted JSON API backend.
5. **Inventory precedes allowlisting**; a violation is not an instruction to authorize a source.
6. **Nonces must be freshly randomized per HTML response**, while hashes fit immutable inline code; never hardcode nonces in static CDN artifacts.
7. **Inline handlers/`eval` and third-party scripts must be refactored/reviewed** rather than broadly opening `unsafe-inline`/`unsafe-eval`.
8. **CSP report collectors receive untrusted data** and must enforce size/rate limits, scrubbing, and access controls.
9. **Servlet and WebFlux have different DSLs/filters/CSRF mechanics**; test both when used.
10. **CSP does not replace CSRF, CORS, HSTS, HTTP firewalls, cookie protection, or authorization.**
11. **Canaries/rollouts must combine negative security tests with user-flow SLOs**, not just report counts.
12. **Rollbacks must account for HTML artifacts, CSP policies, proxies/CDNs, and browser caches**, then re-verify at the public HTTPS edge.

**Conclusion:** Moving CSP from Report-Only to Enforce is not merely renaming an HTTP header. It is a **versioned policy change backed by observation, code remediation, browser testing, and rollback capability**. Done right, Spring Security and the HTTP infrastructure deliver policies on the exact HTML document, while operations teams use scrubbed reports, canaries, security tests, and UX metrics to block untrusted sources without breaking legitimate user flows.

## Official References and Supplementary Material

- [Spring Security 6.5 — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — Servlet CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — CORS Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — CORS Reactive](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Content-Security-Policy Header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)
- [MDN — Content-Security-Policy-Report-Only Header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only)
- [MDN — CSP Nonces](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP#nonces)
- [MDN — Reporting-Endpoints Header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Reporting-Endpoints)
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
