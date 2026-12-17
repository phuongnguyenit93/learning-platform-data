# Clickjacking, Content Security Policy, and Defense Headers

## 1. Why Browser Security Requires Both Configuration and Behavioral Testing

A web application can authenticate properly, use HTTPS, and enforce server-side authorization, yet still face risk when a browser **renders a sensitive page inside another page's frame**. An attacker can arrange UI overlays to trick users into clicking a real control without realizing it. This **UI redressing** attack is commonly known as **clickjacking**.

Defense is not merely adding one header and declaring “secure.” The browser must **receive and enforce the policy**, the application must **block embedding outside intended contexts**, and sensitive actions still need **authorization, confirmations, or CSRF controls**. Pages **intentionally embedded** (such as a dashboard in a partner portal) require different policies than admin pages.

This lesson belongs to the **Browser Security** chapter of the `DEVSECOPS_SAST_DAST` module. It covers selecting and combining **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP), browser testing, and CI/CD config checks. The focus is verifying **Clickjacking, Content Security Policy (CSP)**, and **HTTP security response headers** without equating a configuration warning with an exploited vulnerability.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the prerequisites for clickjacking and distinguish it from XSS, CSRF, and broken authorization.
2. Properly apply `Content-Security-Policy: frame-ancestors` and `X-Frame-Options` to control which origins may embed a page.
3. Distinguish `frame-ancestors` (who may embed the current page) from `frame-src` (where the current page may load framed content from).
4. Design CSP following least privilege for scripts, resources, and navigation; understand rollout, report-only mode, and CSP limits.
5. Evaluate defense headers such as HSTS, `X-Content-Type-Options`, `Referrer-Policy`, and `Permissions-Policy` in their proper roles.
6. Configure and test on Java/Spring Security, verifying at browser/proxy level with ZAP, HTTP tests, and integration tests.
7. Triage false positives/false negatives, document evidence, and integrate checks into CI/CD.

## 2. How Does Clickjacking Work?

### 2.1. A Hypothetical Scenario

Suppose a learning platform has `/teacher/grades/publish`. Once an instructor logs in, the page shows a **Publish Grades** button. Another page could attempt to load that exact page inside an `iframe` and layer misleading UI elements so the user clicks the embedded button.

**Core point:** the user may still be using a **valid authenticated session** on the target app. The flaw lies in the **UI context making their action differ from their intent**. The attacker does not need to read the embedded page's DOM or cookies; Same-Origin Policy blocks reading, yet read restrictions **do not prevent an embedded page from receiving clicks**.

```mermaid
flowchart LR
    U["User logged into<br/>learning app"] --> P["Untrusted external page"]
    P --> F["Attempts to embed sensitive<br/>page in iframe"]
    F --> C{"Browser checks<br/>frame-ancestors / XFO"}
    C -->|"Not permitted"| B["Blocks rendering in frame"]
    C -->|"Permitted"| V["Real content may render<br/>inside external frame"]
    V --> R["Risk of tricked interaction<br/>if UI is unprotected"]
```

**Conditions for a meaningful clickjacking finding:** the browser actually allows an untrusted origin to frame the sensitive page; the user holds relevant permissions; the control can be triggered in that context; and the action produces an unintended consequence against policy. A missing header alone is a **signal to investigate**, not proof the entire chain occurs.

### 2.2. How Clickjacking Differs from Similar Flaws

| Issue | Primary Mechanism | Defended By | What Not to Infer |
| --- | --- | --- | --- |
| **Clickjacking** | Tricks interaction with an embedded page | `frame-ancestors`, `X-Frame-Options`, sensitive action controls | Same-Origin Policy stops clicks across iframes |
| **CSRF** | Browser sends unintended state-changing request with auto-attached credentials | CSRF tokens/origin checks and architecture-matched cookies | Blocking framing automatically solves all CSRF |
| **XSS** | Untrusted code/script runs within app origin | Contextual output encoding, safe DOM APIs, CSP defense-in-depth | CSP replaces fixing XSS code |
| **BOLA/IDOR** | Authenticated user accesses unauthorized objects | Server-side object authorization | Browser headers fix data permissions |
| **Open redirect** | Redirects to unintended URLs | Redirect target validation, strict allowlists | `frame-ancestors` governs redirects |

A page can be protected against clickjacking yet remain vulnerable to XSS, CSRF, or broken authorization. Conversely, a page using CSRF tokens should still restrict framing if its UI does not need external embedding.

## 3. Inventorying Clickjacking Surfaces by Function

Not every response carries equal risk. Start with **HTML pages containing sensitive actions or data**, then determine which pages legitimately require embedding.

| UI Category | Examples | Needs External Embedding? | Priority |
| --- | --- | --- | --- |
| Account management | Change email, password, revoke sessions | Typically no | Very high |
| Instructor actions | Publish grades, approve submissions, export transcripts | Typically no | Very high |
| Payment pages | Confirm tuition/fee charges | Only if intentionally designed | Very high |
| Logged-in dashboard | Profile, submissions, private reports | Per application policy | High |
| Login/MFA | Enter credentials, confirm privilege elevation | Typically no, except controlled SSO/embed models | High |
| Public widgets | Public schedule or notice board embedded in a portal | May need embedding | By data and impact |
| JSON APIs | `GET /api/me` returning JSON | Not a standard rendered UI page | Assess content type and purpose |
| File downloads | PDF/CSV rendered by browser | Depends on viewer and data | Inspect content type, disposition, framing, and authz |

**Do not judge risk by URL alone.** A single path can return real HTML, a redirect, JSON, or an error page depending on state. Identify the **final browser-rendered response**, role/session, and whether sensitive controls exist.

### 3.1. Questions for Testers

- Can the page be framed by **another origin**?
- Should **same-origin** framing be allowed, or must framing be banned completely?
- Does any partner portal, LMS, dashboard, or SSO flow legitimately require embedding?
- Does the page contain impactful controls: form submits, approvals, role grants, deletions, or data exports?
- Do HTML responses from login flows, error pages, SPA fallbacks, and mobile views carry the same headers?
- Are policies attached in Spring, reverse proxy, CDN, or elsewhere? Do staging and production differ?

Test only pages **owned by your team or within authorized scope**. Examples here use hypothetical `example.test` hostnames and team-managed staging environments.

## 4. Two Framing Controls: CSP and `X-Frame-Options`

### 4.1. `Content-Security-Policy: frame-ancestors`

This is the modern mechanism specifying **which origins are permitted as ancestors** of the framed document. For sensitive pages never meant to be embedded:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
```

Common values:

| Policy | Meaning | When Applied |
| --- | --- | --- |
| `frame-ancestors 'none'` | Forbids embedding the current page in any frame | Sensitive pages with no embedding requirement |
| `frame-ancestors 'self'` | Allows only same-**origin** ancestors | Same-origin UI components designed to frame one another |
| `frame-ancestors 'self' https://portal.partner.example.test` | Allows same origin and a specific partner origin | Widgets/apps with explicit integration contracts |

An **origin** is defined by **scheme + host + port**. `https://app.example.test` differs from `https://portal.app.example.test` and from `http://app.example.test`; different ports also create different origins. `'self'` does not automatically allow subdomains.

**Important note on ancestors:** with nested frames, browsers evaluate the **entire ancestor chain**, not just the immediate parent. Allowing a specific portal that itself gets framed by an external site can still cause the document to be blocked. Test the exact nested frame hierarchy used in real integrations.

### 4.2. `X-Frame-Options`

The older header remains useful for supporting legacy browsers/clients:

```http
X-Frame-Options: DENY
```

Common values:

| Value | Meaning | Notes |
| --- | --- | --- |
| `DENY` | Disallows all framing | Simple choice for pages never embedded |
| `SAMEORIGIN` | Permits same-origin framing per browser support | Cannot express partner allowlists |
| `ALLOW-FROM ...` | Legacy mechanism once supported by select browsers | **Deprecated/poor cross-browser support; do not rely on as modern solution** |

**Never set `X-Frame-Options` via an HTML `<meta>` tag** expecting browser enforcement—it is strictly an **HTTP response header**. Likewise, `frame-ancestors` must be delivered via an **HTTP CSP header** to protect framing; `frame-ancestors` inside `<meta http-equiv>` CSP is ignored.

### 4.3. Sending Both Headers Together

Clear config for pages never meant to be embedded:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

In modern browsers, **enforced CSP `frame-ancestors`** takes precedence when both are present; `X-Frame-Options` provides compatibility for older browsers within support scope. **Never emit conflicting policies** hoping browsers agree on which wins.

For example, if a specific partner must embed a page:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example.test
```

If `X-Frame-Options: DENY` is also returned, older or certain browsers may block even the legitimate partner. `X-Frame-Options: SAMEORIGIN` also cannot express cross-origin partner allowlists. **Actively design compatibility, test target browsers, and separate policies by route**, instead of blindly applying `DENY` across pages needing embedding.

### 4.4. `frame-ancestors` Does Not Fall Back to `default-src`

Common misconfiguration:

```http
Content-Security-Policy: default-src 'none'; frame-src 'none'
```

This **does not restrict who may embed the current page**. `frame-src` controls **child frame sources the current document can load**; `frame-ancestors` controls **which ancestors may embed the current document**. `default-src` **never acts as a fallback for `frame-ancestors`**.

```mermaid
flowchart LR
    P["External portal page"] -- "Attempts to embed" --> T["Current account page"]
    A["frame-ancestors on T"] --> P
    T -- "Attempts to embed child document" --> C["Sub-page inside iframe"]
    F["frame-src on T"] --> C
```

Each directive governs a different direction. Enabling `frame-src 'none'` does not defend the framed page against clickjacking.

## 5. Content Security Policy as a Broader Defense Layer

### 5.1. What Does CSP Do?

**Content Security Policy** is a browser mechanism restricting allowed resource origins and behaviors for a document. Beyond `frame-ancestors`, CSP can govern scripts, styles, images, network connections, objects/plugins, form submissions, base URLs, and other behaviors depending on directives.

An **illustrative** starter policy for a simple same-origin HTML page needing no external sources:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

**Never copy verbatim into production**: SPAs using CDNs, cross-origin APIs, WebSockets, framework-generated inline scripts, or legitimate iframes can break. Build a least-privilege policy from a real resource inventory, test on staging, and roll out cleanly.

### 5.2. Common CSP Directives Table

| Directive | What It Governs | Notes |
| --- | --- | --- |
| `default-src` | Fallback for many fetch directives when specific directives are omitted | Does not cover `frame-ancestors`, `form-action`, or `base-uri` |
| `script-src` | Script sources and execution | Avoid `'unsafe-inline'` and `'unsafe-eval'` unless strictly justified |
| `style-src` | Stylesheet sources | Inline styles/frameworks may need dedicated handling |
| `img-src` | Image sources | Review `data:` per app; avoid overly broad wildcards |
| `connect-src` | XHR/`fetch`, WebSockets, and related connections | Cross-origin APIs must be explicitly listed |
| `font-src` | Font sources | Match actual font origins |
| `object-src` | Object/embed/plugin sources | Commonly set to `'none'` in modern apps |
| `base-uri` | Allowed URLs in HTML `<base>` | Reduces relative-URL resolution hijacking |
| `form-action` | Form submission targets | Specify explicitly; `default-src` does not cover it |
| `frame-src` | Child document sources embedded by current page | **Distinct from `frame-ancestors`** |
| `frame-ancestors` | Ancestor origins allowed to embed current page | Clickjacking defense; no `default-src` fallback |
| `upgrade-insecure-requests` | Asks browser to upgrade certain insecure subresource requests to HTTPS | Does not replace HSTS/TLS; test real assets |
| `report-uri` / `report-to` | Violation reporting per browser mechanism and support | Control sensitive data, noise, and receiver endpoints |

### 5.3. CSP Is Not Absolute Proof Against XSS

If app code passes untrusted data into `innerHTML` or uses dangerous DOM patterns, CSP can **reduce script execution likelihood in some cases** yet never replaces:

- Contextual encoding for HTML/attributes/JavaScript/URLs.
- Safe DOM APIs like `textContent` when rendering text.
- Template controls and proper sanitizers when HTML is intentionally permitted.
- Server-side input validation, authorization, and targeted XSS testing.

A CSP containing `'unsafe-inline'`, `'unsafe-eval'`, or overly broad host allowlists severely weakens XSS mitigation. Conversely, a strict policy that breaks functionality risks getting arbitrarily disabled unless tested thoroughly on staging.

### 5.4. Nonces and Hashes for Scripts

When controlled inline scripts are necessary, CSP supports **strong per-response random nonces** or script content hashes. **Syntax example** only, not real values:

```http
Content-Security-Policy: script-src 'self' 'nonce-<unique-random-value-per-response>'; object-src 'none'; base-uri 'self'
```

```html
<script nonce="<same-random-value-for-this-response>">
  window.appBootstrapped = true;
</script>
```

Values above are placeholders. **Never hardcode a static nonce**, never use predictable values, and never expose real request nonces in public reports. The nonce in the CSP header and the `nonce` attribute on legitimate scripts **must match within the same response**; scripts injected from untrusted data must never inherit the nonce.

For complex policies using `'strict-dynamic'`, script trust propagation changes per spec and browser support; understand its mechanics before enabling. For static scripts, hashes offer an alternative where suitable. **Inline-script policies must be evaluated independently of framing policies**; fixing nonces does not replace `frame-ancestors`.

### 5.5. Report-Only: Measuring Impact Without Blocking

Example for testing a resource policy:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

**Report-Only does not block** violations; use it to gather telemetry during tuning, never treating it as an **enforced** CSP. To block framing, an enforced `Content-Security-Policy` is required. Violation reports may also be dropped due to browser/network/privacy settings, so **0 reports** does not prove the policy is error-free.

CSP violation endpoints can receive URLs, paths, and blocked-source details. Control sensitive data, access permissions, retention, and anti-spam throttling; avoid putting tokens in URLs.

### 5.6. Multiple CSP Headers and Intersection Rules

If a CDN adds one CSP and Spring adds another, browsers can enforce **multiple policies simultaneously**, requiring resources to satisfy every active policy. A relaxed header added at one layer will not override a stricter header emitted earlier. Inspect **the final headers reaching the browser** and clarify layer ownership rather than assuming later headers overwrite earlier ones.

## 6. Using Other HTTP Security Headers for Their Intended Purpose

| Header / Mechanism | Primary Purpose | Limits or Caveats |
| --- | --- | --- |
| `Strict-Transport-Security` (HSTS) | Instructs browser to require HTTPS for the origin after receiving a valid policy | Meaningful only over HTTPS; `includeSubDomains`/`preload` carry broad operational impact |
| `X-Content-Type-Options: nosniff` | Prevents dangerous MIME sniffing in browsers | Does not replace accurate `Content-Type` headers |
| `Referrer-Policy` | Limits referrer info sent to other pages | Does not scrub sensitive data already placed in URLs |
| `Permissions-Policy` | Restricts browser features like camera, microphone, geolocation | Does not replace OS/browser prompts or business authorization |
| `Cross-Origin-Opener-Policy` (COOP) | Controls cross-origin browsing context relationships | Can impact popups, logins, and OAuth flows |
| `Cross-Origin-Embedder-Policy` (COEP) | Conditions cross-origin resources for isolation requirements | Can break widgets/CDNs; test assets thoroughly |
| `Cross-Origin-Resource-Policy` (CORP) | Governs cross-origin `no-cors` resource loading | **Differs from CORS**; does not replace `frame-ancestors` |
| `Cache-Control: no-store` | Restricts caching of sensitive responses | Unnecessary for safely cacheable static assets |
| Cookie `Secure`, `HttpOnly`, `SameSite` | Protects cookie transport/script access/cross-site sending in specific contexts | Does not replace session revocation, CSRF tokens, or clickjacking defenses |

### 6.1. Baseline Header Configuration Example

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cache-Control: no-store
```

These headers illustrate a **private HTML page** with same-origin assets. `Cache-Control: no-store` fits sensitive profile/grade pages while avoiding blanket application to static JS/CSS. `Strict-Transport-Security` should be deployed over HTTPS after verifying domain and certificate inventory, e.g.:

```http
Strict-Transport-Security: max-age=31536000
```

Never enable `includeSubDomains` or submit to preload lists until every subdomain supports HTTPS and infrastructure owners approve. HSTS does not block framing; it protects transport protocol integrity.

### 6.2. Legacy Headers and Common Misconceptions

- **`X-XSS-Protection` is not a modern XSS defense.** Legacy browser XSS filters are no longer supported as reliable defenses; in some legacy contexts `X-XSS-Protection: 0` disables filters that caused side effects. Prioritize fixing XSS and deploying proper CSP.
- **`Access-Control-Allow-Origin` (CORS)** governs cross-origin JavaScript access to responses under CORS. It **is not an anti-clickjacking policy**; tight CORS does not stop an HTML page from being framed.
- **`X-Frame-Options` does not replace `frame-src`** and lacks broad cross-browser support for multiple partner origins.
- **`Referrer-Policy` is not a primary CSRF defense.** `Origin`/`Referer` can participate in certain CSRF checks, yet never replace CSRF tokens and architecture-specific controls.
- **CSP `sandbox` is not `frame-ancestors`**; it has different semantics and side effects and can break functionality if enabled blindly.

## 7. Configuring Spring Security for Non-Embeddable Pages

### 7.1. `SecurityFilterChain` Example

In a modern Servlet-based Spring Boot/Spring Security app:

```java
@Configuration
@EnableWebSecurity
class BrowserHeadersConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "style-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "form-action 'self'; " +
                        "frame-ancestors 'none'"
                    )
                )
            );
        return http.build();
    }
}
```

Exact `import`s depend on Spring Boot/Spring Security versions; this snippet is an **illustrative configuration**, not guaranteed to compile/run verbatim across every release. Spring Security emits **default security headers**—typically including `X-Frame-Options: DENY` in standard servlet setups—yet **does not generate a complete app CSP by itself**. Inspect **actual response headers** before relying on defaults.

`authorizeHttpRequests` here is only a minimal auth sketch. Production apps require authorization by role, object, tenant, and state. It also does not handle login CSRF or session security automatically; **never disable CSRF** just to make header tests easier.

### 7.2. Why Must You Test After Adding `script-src 'self'`?

If a page currently contains:

```html
<button onclick="publishGrade()">Publish</button>
```

inline event handlers will be blocked by `script-src 'self'`. Move handlers into allowed JS files or design CSP nonces/hashes. **Never resolve breakage by adding `'unsafe-inline'` unconditionally** if your goal is mitigating script injection.

Likewise, React/Vue/Angular apps, build tools, or server templates may load CDN assets, use inline bootstraps, or open WebSockets. Inventory real resources, deploy CSP per page group, and test functionality before enforcing.

### 7.3. Pages Permitted for Portal Embedding

For a **read-only widget** approved by owners for embedding by `https://portal.partner.example.test`:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self' https://portal.partner.example.test
```

This policy **does not let the portal access arbitrary data**. The widget still needs authentication/authorization, exposes only contract-permitted data, and does not loosen CORS. Sensitive pages for password changes, approvals, or grade publishing should retain `frame-ancestors 'none'`.

When an endpoint intentionally permits cross-origin partner embedding, **avoid conflicting `X-Frame-Options: DENY`/`SAMEORIGIN`** on that response. Define separate route header policies per supported browser and test inside the real partner portal. Never strip framing protections across the whole app just because one widget needs embedding.

### 7.4. Headers Across Spring, Proxies, and CDNs

Headers may be set by Spring Security, reverse proxies, or CDNs; what matters is **clear ownership and the final headers reaching the browser**. Common pitfalls:

- Spring sets headers on main routes while the gateway emits `502` error pages lacking headers.
- Proxies overwrite, append, or duplicate CSP headers unexpectedly.
- Only `/admin/**` carries headers while equally sensitive `/teacher/**` routes lack them.
- Redirects to external apps or origins carry headers on intermediate hops that do not protect the final HTML document.
- Multiple filter chains or bypassed routes yield inconsistent header coverage.

Verify **each critical route along the real deployment path** in staging/production-like environments, rather than relying solely on controller unit tests.

## 8. Verifying Headers via HTTP and Browser

### 8.1. Reading the Final Response

On authorized staging, inspect response headers:

```bash
curl -sS -D - -o /dev/null https://staging.learning.example.test/teacher/grades
```

This prints response headers; supply a valid test session if authentication is required. If you only get a `302` to login, **the login page's headers differ from the sensitive page's headers**—never conclude `/teacher/grades` is protected from that.

`curl -I` checks `HEAD` quickly, yet servers/middleware can treat `HEAD` differently from `GET`. To verify framing on **rendered documents**, inspect real authenticated `GET` responses and confirm in a browser.

### 8.2. Testing Framing with an Authorized Harness Page

Host a test page in a **team-controlled environment** on a different origin from the target app, containing an iframe pointing to the test page:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Authorized frame test</title></head>
<body>
  <p>Test strictly against authorized staging apps within approved scope.</p>
  <iframe
    src="https://staging.learning.example.test/teacher/grades"
    title="Test whether framing is blocked"
    width="800"
    height="400"></iframe>
</body>
</html>
```

This page is **not an exploit**; it tests only whether the browser blocks embedding. Under `frame-ancestors 'none'` or `X-Frame-Options: DENY`, the target document **must not render inside the frame**, and DevTools should show policy enforcement. Test while logged in on staging, **never sharing cookies/tokens** or testing other people's accounts.

For legitimate widgets, test **both allowed and disallowed cases**: the approved partner portal embeds cleanly, while unlisted origins are blocked. For nested iframes, test the full ancestor chain.

### 8.3. What to Inspect in DevTools

1. **Network → Response Headers:** is `Content-Security-Policy` enforced or only `Content-Security-Policy-Report-Only`? Is `X-Frame-Options` present?
2. **Console:** does the browser report blocking via `frame-ancestors` or XFO?
3. **Network/Document:** is the final response the actual HTML page rather than login, a WAF block, or a redirect?
4. **Application/Cookies:** is test auth working without exposing secrets in screenshots?
5. **Page functionality:** does CSP accidentally break legitimate JS/CSS, API calls, or form submissions?
6. **Cross-browser:** if legacy browsers or WebViews are supported, test across the product's browser matrix.

**A browser failing to display a framed page** must be verified as caused by **framing policy**, not login redirects, unrelated CORS errors, CSP script blocks, or 404 routes.

## 9. What Can ZAP Inspect?

### 9.1. Passive Scanning and Header Findings

ZAP inspects response headers and generates alerts for missing framing headers, missing/weak CSP, or other header issues. These are helpful **automated signals** pointing to pages needing review.

| ZAP Observation | Additional Check Needed | Initial Calibrated Conclusion |
|---|---|---|
| Missing `X-Frame-Options` | Does response carry enforced **CSP `frame-ancestors`**? Does browser block framing? | Potentially already protected by CSP |
| Missing `Content-Security-Policy` | Is XFO present? What CSP does org policy require? | Config/CSP gap; does not infer exploitable clickjacking |
| Only CSP Report-Only present | Does browser enforce another policy? | Report-Only does not block |
| `frame-src 'none'` present | Are `frame-ancestors` or XFO present? | Insufficient to stop others from framing the page |
| ZAP shows no alerts | Did scanner reach routes with right role/session? Did it inspect HTML responses? | No alerts within observed scope |
| Response returns `302` to login | What headers are on the post-login target page? | Does not prove sensitive page protection |
| `frame-ancestors 'self'` present | Can any untrusted cross-origin parent embed it? | Needs browser test and policy review |

For pure JSON APIs never rendered as HTML UIs, missing XFO warnings may be low priority or inapplicable per policy. Never extend that exemption to **authenticated HTML pages** or responses renderable by browsers as sensitive content.

### 9.2. DAST Limitations

- Passive scans **read only observed responses**; if the crawler never reached the instructor page, it cannot assess its headers.
- Active scans **do not replace** real-browser iframe tests, nor understand legitimate widgets and portal integrations.
- Valid headers can still fail to reach browsers due to proxy overrides, unguarded routes, or `<meta>`-only policies.
- A “CSP allows `unsafe-inline`” alert requires checking **actual script context**; it does not prove XSS exists.
- DAST cannot pinpoint why headers are missing in Spring/proxies; read configs and source code.

**Never run active scans against production just to check headers.** Use passive/baseline checks on authorized environments, followed by targeted browser and API verification.

## 10. SAST with Semgrep and CodeQL: From Code Signals to Verification

### 10.1. Indicators in Code and Configuration

| Location | What to Inspect | Risks / Limits |
|---|---|---|
| Spring Security `frameOptions(...)` | Is XFO disabled or relaxed? | May be intentional for widgets; require CSP replacement and route separation |
| Spring Security `contentSecurityPolicy(...)` | Are `frame-ancestors` and script sources restricted? | Code config does not guarantee edge headers reach browsers |
| Gateway/nginx/CDN config | Headers added, replaced, or stripped by path | Can conflict with Spring headers |
| Inline HTML scripts / `eval` | Does CSP `script-src` block them? Are there XSS sinks? | CSP never replaces fixing code; add proper dataflow rules |
| Templates or SSR responses | Do any routes bypass security header filters? | Cross-check runtime and fallback routes |
| Widget/frame integrations | Partner origins, cookies/sessions, embedding scope | Never relax `frame-ancestors` globally |
| Header suppression | Proxy rules/comments disabling headers to “fix UI” | Risks security regressions |

### 10.2. Sample Semgrep Rule Locating Disabled XFO

A **review-only** rule (not vulnerability confirmation) for lambda syntax:

```yaml
rules:
  - id: spring.frame-options-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      Review why frame options are disabled and verify that an
      enforced CSP frame-ancestors policy protects relevant pages.
    metadata:
      category: security
      technology: [java, spring-security]
    pattern: $HEADERS.frameOptions($FRAME -> $FRAME.disable())
```

This matches only **one syntax idiom**, potentially missing method references, helpers, multiple `SecurityFilterChain`s, or gateway header configs. It can report **false positives** on widget routes protected by tight `frame-ancestors` allowlists where XFO is intentionally omitted for cross-origin embedding. Validate rules with `ruleid`/`ok` fixtures matching your Semgrep version and review context before gating.

Illustrative command against an authorized repo once saved:

```bash
semgrep scan --config rules/spring-frame-review.yml \
  --json --output semgrep-frame-review.json .
```

This is a **reference command**; the rule file would be created in an actual repo if approved by the organization.

### 10.3. Where Does CodeQL Help?

CodeQL analyzes Java and dataflows to risky APIs, surfacing XSS/DOM issues or configuration patterns via appropriate queries. However, **CodeQL cannot measure HTTP response headers rewritten by CDNs/WAFs**, nor know which partner portals are authorized to embed pages.

When using CodeQL:

1. Verify the database/build includes Java/Spring modules and relevant code.
2. Choose a query suite/pack suited to the **goal**; do not expect a SQL injection query to audit CSP.
3. Use SAST results to locate header configs, template rendering, and risky scripts.
4. Cross-check against staging HTTP responses and browser tests.
5. Document coverage gaps for unmodeled gateway/CDN configs or code outside the database.

**SAST and DAST must evaluate matching versions or builds**; version drift causes misleading conclusions when headers changed in code but have not deployed.

## 11. Automated Testing with Spring MockMvc and HTTP

### 11.1. Testing Headers on Sensitive Pages

Spring Boot + Spring Security Test example (add project imports and test context):

```java
@SpringBootTest
@AutoConfigureMockMvc
class BrowserSecurityHeadersTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacherG1", roles = "TEACHER")
    void gradePageIsProtectedAgainstFraming() throws Exception {
        mockMvc.perform(get("/teacher/grades"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")
            ));
    }
}
```

Assumes `/teacher/grades` returns `200` for that mock user and project fixtures. If policy omits XFO in favor of CSP `frame-ancestors 'none'` for compatibility, adjust the XFO assertion to match the **approved contract**, rather than forcing a different header just to pass tests.

**A header string test checks app logic in a test context only.** It does not prove headers survive reverse proxies/CDNs or that browsers block iframes. Add end-to-end HTTP and framing tests.

### 11.2. Route-Specific Tests

For widgets requiring embedding:

| Case | Route and Embedding Origin | Expected |
|---|---|---|
| **FRAME-01** | `/teacher/grades` embedded by external origin | **Blocked** |
| **FRAME-02** | `/account/security` embedded same-origin | **Blocked** if `'none'` |
| **FRAME-03** | `/public/widget` embedded by approved partner portal | **Allowed** |
| **FRAME-04** | Same widget embedded by unlisted origin | **Blocked** |
| **FRAME-05** | Widget inside nested iframe on unapproved third origin | **Blocked** if ancestor chain invalid |
| **FRAME-06** | Page after login/redirect | Final page headers and browser enforcement (do not test `302` alone) |
| **FRAME-07** | SPA fallback or error pages with sensitive content | Consistent header policy applied across special responses |

For **allowed-embedding** cases, also test functionality, sessions, and data permissions. Rendering inside an iframe **does not give the portal permission to read arbitrary data**; browser origin isolation and app authorization must still hold.

### 11.3. Browser-Level Scenarios

Automated tests via Playwright/Selenium or supported harnesses can:

1. Open the harness page on a **controlled origin**.
2. Point an iframe to staging HTML pages expecting either block or allow per policy.
3. Verify browser framing blocks (responses, console logs, rendering behavior) rather than inspecting CSS alone.
4. Test approved partner widget embedding while verifying sensitive pages reject framing.
5. Verify CSP permits needed scripts/styles without causing unintended functional regressions.

Never try reading a **cross-origin** iframe's DOM to prove framing succeeded: Same-Origin Policy blocks that read even when the iframe rendered visibly. Observe **load/block state** using authorized browser test hooks.

## 12. Triaging Alerts: Missing Headers Do Not Prove Exploitable Clickjacking

### 12.1. Outcome Matrix

| Situation | Initial Assessment | What to Verify |
| --- | --- | --- |
| Missing XFO, enforced `CSP: frame-ancestors 'none'` | Likely **inapplicable scanner finding** for clickjacking on modern browsers | Final headers, browser support, and legacy policy |
| `CSP-Report-Only: frame-ancestors 'none'`, no XFO/enforced policy | **No enforced framing protection** | Check real browser blocking and route risk |
| `default-src 'none'; frame-src 'none'` without `frame-ancestors`/XFO | **Wrong directive**; likely still frameable | Test framing and fix directive |
| XFO `DENY` and CSP `frame-ancestors 'none'` on sensitive page | **Appropriate config** for supported browsers | Verify HTML response and no proxy stripping |
| Partner-embedded widget has XFO `DENY` | **Functional/policy conflict** | Supported browser matrix, split routes, test in portal |
| Strict CSP yet app passes untrusted input to `innerHTML` | **Independent XSS risk** | Trace source–sink and fix code; do not rely on CSP alone |
| ZAP scans only login page and reports clean | **Coverage incomplete** | Authenticated scan, route/method/role inventory |
| Headers appear in MockMvc tests yet absent on staging | **Deployment/integration gap** | Proxy/CDN, security filters, build mismatch |

### 12.2. When to Call False Positive vs. False Negative

- **False positive:** a rule reports “page permits cross-origin framing,” yet evidence on the exact response proves enforced CSP `frame-ancestors 'none'` blocks framing in target browsers; after checking compatibility policy, classify per rule hypothesis.
- **False negative:** a rule designed to catch HTML pages lacking framing protection ran completely on the target response yet **failed to alert** even though browsers allow unauthorized framing.
- **Coverage gap:** scanner failed to log in, missed admin routes, saw only redirects, or missed the target build. Never call that an FN for a rule that never saw the response.
- **Risk accepted:** policy approves embedding a widget in a specific portal; record owner/approval, origin bounds, data scope, and retest. Never label intentional framing a “false positive” if unaddressed risks remain.

A ZAP warning may accurately reflect **missing a baseline header** without proving exploitable clickjacking on a given route. Keep **policy compliance**, **misconfiguration**, and **exploitability** distinct.

### 12.3. Expected Triage Evidence

```yaml
finding_id: "BROWSER-SEC-EXAMPLE-009"
service: "learning-web-example"
environment: "staging"
build: "commit-under-test"
route: "/teacher/grades"
content_type: "text/html"
authentication: "teacher-test-session"
observation:
  x_frame_options: "DENY"
  csp_enforced: "frame-ancestors 'none'"
  csp_report_only: "not-configured"
  browser_framing_test: "blocked"
  response_headers_redacted: true
classification: "verified_protection"
coverage:
  route_reachable: true
  final_html_response_checked: true
  cross_origin_frame_attempted_in_test_scope: true
owner: "web-platform-team"
```

This is strictly an **illustrative example**, not output from a real app. Never attach cookies, `Authorization` headers, token-bearing queries, or student data to tickets or CI artifacts.

## 13. Case Study: Grade Publishing Page and Portal Widget

### 13.1. Hypothetical Context

A learning management system has two features:

- `GET /teacher/grades` and `POST /api/grades/{id}/publish` allow instructors to publish grades; must never be embedded elsewhere.
- `GET /public/course-widget` displays public schedules and must be embedded by partner portal `https://portal.partner.example.test`.

A config change removed `X-Frame-Options: DENY` **across the entire website** to make the widget work. ZAP flagged numerous HTML pages missing XFO, yet the report showed only one generic message.

### 13.2. Problem Analysis

| Question | Instructor Page | Public Widget |
|---|---|---|
| Embedding allowed? | No | Only approved partner origin |
| Framing CSP | `frame-ancestors 'none'` | `frame-ancestors 'self' https://portal.partner.example.test` |
| XFO | `DENY` appropriate | Omit conflicting headers blocking partner |
| Data / role | Teacher session, sensitive data | Public data per contract |
| CSRF / authz | Mandatory on publish action per architecture | Never relax private API permissions |
| Testing | Cross-origin browser must block; publish API still checks permissions | Partner allowed, other origins denied, no private data exposed |

**Design root cause:** applying one site-wide header policy across routes with opposing embedding needs. Separate widget endpoints from sensitive pages, apply policies **per HTML target**, and inspect proxy responses.

### 13.3. Combined Verification Plan

1. **SAST/config review:** locate disabled frame options in Spring and CSP/XFO rules in proxy/CDN.
2. **DAST/passive:** collect headers for both HTML pages using matching test sessions.
3. **Manual browser test:** attempt framing the instructor page from an untrusted harness (must block), then embed the widget from the approved portal (must render).
4. **Authorization/API test:** test a student calling the publish API with a test account (rejected); instructor publishes only grades for assigned classes in valid state.
5. **CSP functional test:** JS/CSS and API calls on both pages still work under enforced policies.
6. **Regression/CI:** tag protected routes, allowed-widget routes, and explicit pass/fail criteria.

**Key reminder:** clickjacking protection on the instructor page does not eliminate authorization checks on `POST /api/grades/{id}/publish`. Even legitimate clicks on the real UI must pass identity, role, class ownership, and publish-state checks on the server.

## 14. Integrating Header and Browser Tests into CI/CD

### 14.1. Layering Checks

| Stage | Check | Why |
|---|---|---|
| **Pull request** | Unit/MockMvc header tests; Semgrep/CodeQL code/config scan; CSP template tests | Catch regressions when editing filters, security chains, or assets |
| **Build/integration** | Spring + sample reverse proxy tests; verify headers across HTML routes | Catch headers added/stripped in transit |
| **Post-staging deploy** | ZAP baseline/passive; API import/authorized Spider; session verification | Observe real deployed responses |
| **Browser security regression** | Allowed/denied iframe tests, CSP functional tests on supported browsers | Verify browser enforcement rather than header strings alone |
| **Scheduled or CDN changes** | Verify edge/proxy headers, policy changes, and new routes | Catch infrastructure drift from source code |
| **Post-remediation** | Re-run flagged cases, verify XFO/CSP and business permissions | Confirm root fix without breaking widgets |

### 14.2. Separating Scan Health, Coverage, and Findings

| Status | Meaning | CI Action |
|---|---|---|
| **Scanner completed + coverage sufficient** | Required routes/browser cases executed properly | Evaluate findings per policy |
| **Scanner completed + coverage incomplete** | Scan finished yet missed authenticated pages or widgets | Never treat “0 alerts” as a full pass |
| **Scanner failed/canceled** | Insufficient verification data | Surface incomplete clearly; fix/retry per policy |
| **Confirmed misconfiguration** | Sensitive page embeddable against requirements | File issue, gate per severity and policy |
| **Suspected header warning** | Signal present with CSP/XFO/browser nuances | Triage; do not assume exploitable |
| **Functional regression** | CSP breaks legitimate JS/login/portal | Block release until fixed |

### 14.3. Route × Header × Browser Matrix

A test suite can track outcomes:

| Case ID | Route | Embedding Origin | Expected | Test Layer |
|---|---|---|---|---|
| **BS-01** | `/teacher/grades` | Any external origin | Denied | HTTP header + browser |
| **BS-02** | `/account/security` | Same origin | Denied under `'none'` | Browser |
| **BS-03** | `/public/course-widget` | Approved partner | Allowed | Browser + functionality |
| **BS-04** | `/public/course-widget` | Unfamiliar origin | Denied | Browser |
| **BS-05** | `/login` | External origin | Denied per login policy | HTTP + browser |
| **BS-06** | SPA fallback `/teacher/**` | External origin | Denied | Proxy/integration |
| **BS-07** | Sensitive page | Not framed | JS/CSS work, zero CSP errors | Browser functional |
| **BS-08** | Sensitive resource | Another user's session | Denied by authorization | API/security test |

**BS-08 is not a clickjacking test**, yet represents an independent defense layer on the same feature. Correct headers must never substitute for data access controls.

### 14.4. Auditable Metrics

- **Protected HTML coverage:** sensitive HTML pages with final responses verified / total sensitive pages in scope.
- **Framing enforcement coverage:** expected-denied iframe cases verified in browser / total denied cases in scope.
- **Allowed embedding compatibility:** permitted widgets still working with partner portals/roles per contract.
- **CSP enforcement coverage:** routes enforcing CSP rather than report-only; flag exceptions.
- **Content functionality:** critical JS/CSS/API/form tests passing under enforced CSP.
- **Scan health:** authenticated responses, crawler coverage, and tool failures.
- **Triage quality:** evidenced alerts, false positives, turnaround times, and approved exceptions.

Always report percentages with **denominators, environment, build, browser, and route set**. “100% of URLs have CSP” does not prove CSP is correct or features work.

## 15. Exercises: Read the Response and Choose the Conclusion

Assume all responses below come from a **sensitive HTML page forbidden from embedding**, unless stated otherwise. Snippets are **synthetic practice data**.

### Case A

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

**Question:** Are the anti-framing headers sound?

**Guided answer:** Yes, at the header level. Still verify the response is the target HTML page, enforced in target browsers, and backed by authorization/CSRF for sensitive actions.

### Case B

```http
Content-Security-Policy: default-src 'none'; frame-src 'none'
```

**Question:** Is clickjacking blocked?

**Guided answer:** Insufficient evidence. `frame-src` restricts **child** frames, not who may embed this page. Missing `frame-ancestors`/XFO; test in browser and fix the directive.

### Case C

```http
Content-Security-Policy-Report-Only: frame-ancestors 'none'
```

**Question:** Will the browser enforce blocking?

**Guided answer:** Never treat Report-Only as a blocking control; enforce CSP or appropriate XFO. Zero logged violations do not prove protection.

### Case D

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example.test
X-Frame-Options: DENY
```

**Question:** Is the legitimate partner portal guaranteed to embed cleanly?

**Guided answer:** No. Conflicting headers behave differently across mechanisms/browsers; maintain consistent allowlists, test supported browsers, and omit conflicting XFO on the **widget route** without weakening private pages.

### Case E

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; frame-ancestors 'none'">
```

**Question:** Does this meta tag prevent the page from being framed?

**Guided answer:** No. `frame-ancestors` has no effect in CSP `<meta>` tags; deliver via an enforced HTTP response header.

### Case F

ZAP alerts “Missing X-Frame-Options” on `/teacher/grades`, while the actual HTML response carries `Content-Security-Policy: frame-ancestors 'none'` and target browsers block cross-origin iframes.

**Question:** Is this a confirmed clickjacking vulnerability?

**Guided answer:** No. Check browser support scope and organizational requirements; this may be a compliance/heuristic warning for missing XFO rather than exploitable in verified modern browsers. Document triage rationale without disabling the rule globally if other pages lack CSP.

## 16. Pre-Handover Browser Security Checklist

- [ ] Inventoried sensitive HTML pages, legitimate widgets, and authorized embedding origins.
- [ ] On non-embeddable pages, applied `frame-ancestors 'none'` and/or XFO per browser support policy.
- [ ] Did not confuse `frame-src` with `frame-ancestors`; did not expect `default-src` to protect framing.
- [ ] Delivered anti-framing CSP via **enforced HTTP response header**, not `<meta>` or Report-Only.
- [ ] Ensured XFO and CSP do not conflict with approved embedding requirements.
- [ ] Tested both blocked pages and permitted widgets, including nested frames where applicable.
- [ ] Verified **final HTML** responses past login/redirects/proxies, not `302`/`401` alone.
- [ ] Applied policies consistently across SPA fallbacks, login, error pages, and admin routes.
- [ ] Confirmed CSP `script-src`/`style-src`/`connect-src` do not break features; allowlisted sources have rationale.
- [ ] Avoided `'unsafe-inline'`/`'unsafe-eval'` just to silence CSP errors; nonces are random and per-response.
- [ ] Evaluated `object-src 'none'`, `base-uri`, `form-action`, and related directives per app.
- [ ] Applied HSTS, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, and cache headers by purpose without treating them as clickjacking defenses.
- [ ] Separated and tested CORS, `SameSite`, CSRF, and authorization as independent layers.
- [ ] Verified Spring Security and proxies/CDNs do not emit duplicate, missing, or conflicting headers on deployment.
- [ ] Scanned relevant modules with Semgrep/CodeQL solely as code/config review signals, not exploit proof.
- [ ] Ensured ZAP/passive scans have auth and route coverage; cross-checked missing-header alerts against real CSP.
- [ ] Executed in-scope browser framing tests with both allowed and denied origins.
- [ ] Classified false positives, false negatives, coverage gaps, and risk acceptance with evidence and owners.
- [ ] Separated incomplete scans, header violations, browser enforcement failures, and functional regressions in CI/CD.
- [ ] Documented build/commit, environment, browser, route, redacted headers, and retest results.

**Key takeaway:** Clickjacking is the risk of **tricking users into interacting with a sensitive page while embedded**. `frame-ancestors` determines **who may embed the current page**; `frame-src` determines **what the current page may embed**; `X-Frame-Options` provides legacy compatibility. CSP and defense headers shrink browser attack surfaces yet never replace fixing XSS, CSRF, business permissions, or sessions. Combining Java/Spring configuration, real response checks, browser tests, ZAP, and Semgrep/CodeQL produces trustworthy evidence for CI/CD quality gates.
