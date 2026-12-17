# Assessing Real-World Exploitability of Browser-Side Alerts

## 1. An Alert Does Not Equal an Exploitable Vulnerability

In **DAST (Dynamic Application Security Testing)**, tools such as **OWASP ZAP** commonly report signals from running applications: missing security headers, permissive CORS policies, cookies missing protective flags, reflected inputs in responses, or patterns that could lead to XSS. In **SAST (Static Application Security Testing)**, **Semgrep** and **CodeQL** can flag dataflows to dangerous DOM sinks, `innerHTML` assignments, `postMessage` handlers lacking origin checks, or loose HTTP configurations.

However, these three statements represent **different levels of evidence**:

1. **Risky configuration or pattern:** e.g., missing `Content-Security-Policy` or an `innerHTML` call.
2. **Feasible exploitation path:** an untrusted data source exists, the sink is reachable, and browser conditions/policies permit unintended behavior.
3. **Proven impact in a test environment:** using a test account and supported browser, policy-violating behavior is observed with synthetic data without affecting out-of-scope systems.

A page missing CSP does not prove XSS exists; a cookie without `HttpOnly` does not prove cookie theft is possible; `Access-Control-Allow-Origin: *` does not automatically allow external websites to read cookie-authenticated data; and a field rendering special characters does not prove script execution. **Exploitability assessment** bridges raw tool findings and risk-based remediation decisions.

In the **DEVSECOPS_SAST_DAST** module, learners choose appropriate techniques—SAST for code paths and configs, DAST for real HTTP and browser behavior—verify false positives, state coverage limits explicitly, and automate regressions in CI/CD with **Semgrep, CodeQL, and ZAP**.

**Learning objectives:** identify prerequisites for browser-side findings; design safe probes; distinguish CSP, CORS, cookies, clickjacking, DOM XSS, `postMessage`, HSTS, and mixed content; evaluate impact by privileges, origin, and data; document reproducible evidence and security gates.

## 2. Evaluation Framework: Input Control, Path to Sink, Browser, and Impact

Rather than relying solely on scanner-suggested severity, describe each scenario using these dimensions:

| Dimension | Question | Example |
|---|---|---|
| **Asset** | Which data or function needs protection? | Account profile, test token, role-change action |
| **Actor/attacker** | Who can supply or modify what data? | Anonymous visitor, regular user, owner of an external link |
| **Entry/source** | Where does data enter the browser? | URL query/hash, response HTML, JSON API, `postMessage`, third-party script |
| **Path/reachability** | Does data reach the target code in the deployed build? | Does handler run post-login? Is branch/feature flag enabled? |
| **Sink/behavior** | How does the browser consume the data? | `innerHTML`, `eval`, DOM navigation, frame rendering, cookie transmission |
| **Policy/guard** | Are encoding, sanitization, CSP, SOP, `SameSite`, authorization, or browser guards active? | `textContent` instead of `innerHTML`, `frame-ancestors`, `event.origin` check |
| **Exploit prerequisites** | Does it require victim click, active session, cross-origin page, content-creation rights, or UI interaction? | Victim logged in and opens URL containing input |
| **Impact** | What actually changes or leaks? | DOM altered, private content read, unintended action triggered |
| **Evidence** | What was observed, and in which environment? | Browser/version, request/response, DevTools, test account |

```mermaid
flowchart TD
    A["SAST/DAST Finding"] --> B["Identify asset, actor, source"]
    B --> C{"Does data/condition reach sink?"}
    C -- "No / unclear" --> D["Review path, auth, feature flag, scan coverage"]
    C -- "Yes" --> E["Inspect browser policy and runtime"]
    E --> F{"Can it cause policy-violating behavior?"}
    F -- "Unproven" --> G["NEEDS_REVIEW + missing preconditions"]
    F -- "Yes" --> H["Harmless PoC on isolated staging"]
    H --> I["Confirm impact, privileges, scope"]
    I --> J["Triage severity + fix + regression"]
    D --> G
```

**Practical takeaway:** severity is a **context-driven judgment**, not arbitrary arithmetic on header flags. A finding exploitable in a user context holding sensitive data typically outranks a configuration warning on a static public page; yet systemic missing defenses across many routes still create **systemic risk** requiring attention.

## 3. Understanding Browser Security Context Before Testing

Accurate analysis requires separating key concepts:

### 3.1. Origin and Site Are Not the Same

An **origin** is the triple **scheme + hostname + port**. Two URLs share an origin only when all three match; path is outside origin definition.

```text
https://app.example.test            -> origin A
https://app.example.test:443        -> normally same origin A (default port)
http://app.example.test             -> different origin (scheme)
https://api.example.test            -> different origin (hostname)
https://app.example.test:8443       -> different origin (port)
```

**Site** in modern cookie models typically refers to *schemeful site*, based on scheme and registrable domain. `app.example.test` and `api.example.test` can be **same-site** yet **cross-origin**. This matters because cookie **`SameSite`** and **CORS/SOP** enforce different boundaries.

### 3.2. SOP, CORS, and Cookie Transmission

**Same-Origin Policy (SOP)** restricts scripts on one origin from reading content from another origin. **CORS** lets servers intentionally permit another origin to read specific responses in the browser. CORS is **not** backend authorization and **not** a complete anti-CSRF control.

Browsers may **send** certain cross-origin requests while **blocking scripts from reading the response** if proper CORS is absent. Whether cookies attach depends on `SameSite`, `Secure`, `fetch` `credentials`, browser settings, and related restrictions. Therefore, separate **was the request sent** from **could scripts read the response**.

### 3.3. Browser Choice Matters

Actual behavior depends on browser vendor, version, CSP, extensions, sandboxes, `iframe` contexts, third-party cookie blocking, HTTPS, and test settings. Never infer from a `curl` response that a browser will execute code or let JavaScript read responses. Verify against **browsers and versions within product support scope**.

## 4. Four Evidence Levels When Triaging an Alert

| Level | Current Evidence | Can Conclude | Cannot Yet Conclude |
|---|---|---|---|
| **A — static/config** | Semgrep/CodeQL flags `innerHTML`, ZAP flags missing header | Area warrants review | Exploit exists or data leaked |
| **B — runtime reachability** | Route runs, input reaches DOM or live headers | Path is reachable | Sink causes unauthorized impact |
| **C — browser behavior** | In test browser, harmless marker triggers unintended behavior | Browser condition proven on fixture | All users/routes/browsers are impacted |
| **D — impact proof** | Evidence of policy-violating privilege, data, or side effect on staging | Concrete impact in tested scope | Entire system shares identical risk |

**Record the current level** and preconditions required to advance. A low-confidence finding may still warrant priority if potential impact is high, yet never label it “confirmed exploitable” without corresponding observations.

### 4.1. Finding Record Template

```yaml
finding_id: BROWSER-EXAMPLE-001
component: profile-preview
environment: isolated-staging
build: test-build-123
actor: synthetic-customer
source: query-parameter-preview
sink_or_behavior: DOM innerHTML
browser: supported-browser-and-version
observation_level: runtime-reachability
prerequisites:
  - viewer-opens-approved-test-url
  - profile-preview-route-enabled
evidence:
  - sanitized-request-response
  - dom-snapshot-with-synthetic-marker
limitations:
  - script-execution-not-confirmed
triage: NEEDS_REVIEW
```

This is an **illustrative internal report template**, not a runnable ZAP configuration file. Never store real cookies/tokens, active signed URLs, or personal data inside artifacts.

## 5. Core Example: From DOM XSS Sink to Exploitability

**DOM-based XSS** occurs when browser-side JavaScript takes potentially attacker-controlled data and uses it to create unintended executable content or markup. Not every `innerHTML` is a vulnerability: it may receive static strings, context-sanitized HTML, or be constrained by other controls.

Intentionally unsafe test-app example:

```html
<div id="preview"></div>
<script>
  const params = new URLSearchParams(location.search);
  const text = params.get("preview") ?? "";
  document.getElementById("preview").innerHTML = text;
</script>
```

Here:

- **Source:** `location.search`, controllable by anyone crafting the URL.
- **Propagation:** `URLSearchParams.get("preview")`.
- **Sink:** `element.innerHTML` parses string as markup.
- **Conditions:** route loads, script runs, data is unencoded/unsanitized, browser policies do not block the behavior.

To demonstrate without **executing attack code**, start with an inert HTML marker:

```text
?preview=<strong data-test="synthetic-marker">TEST-ONLY</strong>
```

If a `strong` element appears in the DOM, you have evidence of **HTML injection** at that sink, **without yet proving JavaScript executes** or tokens can be read. To verify XSS feasibility inside an authorized lab, use a **harmless probe that flips only a synthetic local document marker**, never touching cookies or real-account data. Record console output, DOM state, and CSP violations; browser protections can make those two checks yield different outcomes.

### 5.1. Fix When Data Should Render as Text

```javascript
const params = new URLSearchParams(window.location.search);
const untrusted = params.get("preview") ?? "";
const preview = document.getElementById("preview");

// Use textContent when only plain-text display is required.
preview.textContent = untrusted;
```

If business needs require rich-text formatting, use a **context-trusted sanitizer** with an explicit tag/attribute allowlist and check behavior when upgrading dependencies. **HTML escaping and URL encoding do not replace each other**: controls must fit the exact sink (HTML text, attribute, URL, JavaScript, CSS, or DOM).

### 5.2. Look Beyond the Initial HTML Response

DOM XSS can read from `location.hash`, `localStorage`, `postMessage`, or JSON APIs and write to the DOM after load. Traditional spiders and passive scans checking only initial HTTP responses **often miss** these flows. Combine browser workflows/DevTools with SAST dataflow analysis.

## 6. Distinguishing Reflected XSS, Stored XSS, and DOM XSS

| Variant | Entry Point | When It Triggers | What Must Be Proven |
|---|---|---|---|
| **Reflected XSS** | Query/form echoed into HTTP response | When user opens crafted URL or submits matching form | Input reflects into dangerous context and browser processes against policy |
| **Stored XSS** | Content persisted in profile, comment, description | When another user views stored content | Attacker can write data, victim reads it, data reaches unsafe sink |
| **DOM XSS** | Browser source: URL, storage, message, API | After JavaScript processes data | Source reaches DOM sink, reachable execution path, browser behavior |

A **stored HTML injection** finding in comments **cannot** be concluded solely from seeing `<` in the database. Trace the **publishing and rendering flow**: if the page uses `textContent`, text prints literally; if a sanitizer runs, inspect its policy and real parser. Conversely, HTML submitted by a low-privilege user may render for support/admins, making **recipient context** decisive for impact.

### 6.1. What Do Browser Protections Do?

`Content-Security-Policy`, Trusted Types (in supporting browsers), `HttpOnly` cookies, and origin isolation can **narrow execution paths or impact**, yet generally **do not replace fixing flawed source–sink code**. XSS can still alter UIs or issue same-origin requests using the user's session even when `HttpOnly` prevents `document.cookie` reads.

## 7. CSP: Missing Policy Differs from Bypassable Policy

**Content Security Policy (CSP)** restricts content sources, scripts, frames, and behaviors by directive. ZAP may flag **CSP Header Not Set**, overly broad CSP, or `unsafe-inline`, yet assessment depends on **which response** and **which scenario**.

| Signal | Calibrated Interpretation | Never Conclude Automatically |
|---|---|---|
| Missing CSP | Missing a defense-in-depth layer | Exploitable XSS exists |
| `script-src 'unsafe-inline'` | Permits certain inline scripts, weakening protection | Every input becomes XSS |
| `script-src 'self'` | Restricts script loads to same origin | All same-origin scripts are safe or XSS is impossible |
| `default-src 'none'` | Blocks resources lacking explicit directives | Specific directives cannot widen access |
| `Content-Security-Policy-Report-Only` | Logs violations without enforcing | Behavior is blocked by report-only |
| Valid nonce/hash | Permits specific scripts per CSP mechanism | Permitted scripts are inherently safe |
| `require-trusted-types-for 'script'` | Guards select injection sinks in supporting browsers | Covers every browser and every sink |

Reference config requiring per-app tuning:

```http
Content-Security-Policy: default-src 'none'; script-src 'self' 'nonce-TESTNONCE'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
```

`TESTNONCE` is a placeholder: real nonces must be **unpredictable and per-response**, placed consistently on trusted scripts and shielded from attacker tampering. Never ship static nonces in production. Nonce-based CSP requires reviewing browser support, SPA compatibility, dynamic scripts, and third-party assets—never copy this snippet as a finished deployment config.

### 7.1. Questions to Assess Exploitability

1. Which response lacks CSP: login, private content, JSON API, static image, or input-bearing HTML?
2. Does an **attacker-controlled source** reach an HTML/JS sink?
3. Does active CSP block the tested behavior? Are multiple CSP headers or report-only active?
4. Are there exceptions like `unsafe-inline`, overly broad host allowlists, or user-uploaded same-origin scripts?
5. Which browsers enforce relevant directives? Do `iframe`/sandbox contexts apply extra restrictions?

**Fixing sinks and HTML handling** takes priority when real XSS exists; strong CSP is defense-in-depth, never a universal cure-all.

## 8. CORS: Separate Sending Requests from Reading Responses

**CORS misconfiguration** is frequently misassessed. Example response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

This **can be completely valid** if `portal.example.test` is genuinely trusted, the response is meant to be shared per policy, and the server does not reflect arbitrary origins. Risk arises when the app lets an untrusted origin **read sensitive data** browsers should isolate.

### 8.1. Prerequisites to Prove Cross-Origin Data Reads via CORS

A meaningful exploitability check verifies:

1. **Adversarial origin:** a controlled origin outside the allowlist in the test lab.
2. **Server policy:** response emits `Access-Control-Allow-Origin` matching that origin (not an unrelated static header).
3. **Credential state:** protected data appears only with an authenticated session, and the browser attaches credentials in that context.
4. **Browser enforcement:** the browser exposes the response to scripts on that test origin without blocking via CORS.
5. **Sensitivity:** the response actually contains data needing protection rather than public info.
6. **Scope:** exact endpoint, method, headers, preflight, and supported browser verified.

```mermaid
sequenceDiagram
    participant O as Unlisted Test Origin
    participant B as Browser with Synthetic Session
    participant A as Staging API
    O->>B: Test script requests API read
    B->>A: Cross-origin fetch, Origin and credentials per policy
    A-->>B: Response + CORS headers
    alt Browser allows read
        B-->>O: Synthetic data marker only
    else Browser blocks read
        B-->>O: CORS error, response body withheld from script
    end
```

**Never use real user data**: staging APIs can return a synthetic marker `SYNTHETIC_PRIVATE_DATA` for a test account, and the test checks solely whether external-origin JS can read that marker.

### 8.2. Common Misunderstandings

- `Access-Control-Allow-Origin: *` **does not** let scripts read **credentialed responses** when `credentials: 'include'` is used; browsers block that combination. Wildcards still pose risks if **sensitive info requires no cookies** or auth design exposes data unintentionally.
- `Access-Control-Allow-Credentials: true` **does not create** an exploit alone; an accepted origin and valid session/response are required.
- Swapping `Origin` in `curl` and inspecting headers does not prove browsers will attach cookies or expose bodies to scripts.
- CORS **does not block sending** many request types; never substitute it for CSRF defense or server-side authorization.
- `Origin: null` can originate from sandboxed or opaque contexts; never allow `null` indiscriminately for private data.

### 8.3. Safe CORS Policy

Enforce **exact origin allowlists across scheme/host/port**, restrict methods/headers to actual needs, never reflect arbitrary origins, and avoid unsafe suffix/substring checks. For origin-dependent responses, evaluate `Vary: Origin` to avoid cross-origin cache poisoning. Never use “same domain” heuristics in place of exact origin checks.

## 9. Cookie Flags and Real-World Exploitability

Scanners routinely check `Secure`, `HttpOnly`, and `SameSite`. Missing a flag is a **configuration or defense-in-depth finding**, yet assess **what the cookie actually represents**.

| Attribute | Role | Contextual Evaluation |
|---|---|---|
| `Secure` | Restricts cookies to secure connections per browser rules | Crucial for session cookies; missing flag does not prove active MITM |
| `HttpOnly` | Prevents JS from reading/writing cookies via APIs like `document.cookie` | Non-sensitive preference cookies have different needs; XSS remains dangerous even with `HttpOnly` |
| `SameSite=Lax` | Reduces cookies on certain cross-site flows while keeping safe top-level navigations | Does not replace CSRF tokens or isolate same-site cross-origin subdomains |
| `SameSite=Strict` | Stronger cross-site restriction; can affect workflows | Test login redirects, external links, and UX |
| `SameSite=None; Secure` | Enables legitimate cross-site flows in supporting browsers | Demands assessing third-party context, CSRF, and cookie policies |
| `Domain` / `Path` | Scopes where cookies are sent | Broad `Domain` widens subdomain surface; `Path` is not access control |
| `__Host-` prefix | Enforces tight cookie constraints in supporting browsers | Useful for session cookies; never replaces auth/CSRF/authorization |

Illustrative **session cookie**:

```http
Set-Cookie: __Host-session=TEST-PLACEHOLDER; Path=/; Secure; HttpOnly; SameSite=Lax
```

Under `__Host-`, cookies require `Secure`, `Path=/`, no `Domain`, and a secure origin per browser rules. Never place real session values into logs or documentation.

### 9.1. Always Check Cookie Purpose

Missing `HttpOnly` on a UI theme cookie carries very different weight than on an authentication session cookie. Missing `Secure` on a session cookie warrants priority remediation, yet claiming **network credential interception** requires evaluating the real threat model and transport paths. **`HttpOnly` does not stop XSS from issuing same-origin requests**; it primarily blocks direct JS reads of cookie values.

### 9.2. `SameSite` and CSRF: Analyze by Workflow

`SameSite` depends on site boundaries and navigation/request types. Modern browsers apply defaults when `SameSite` is omitted, yet **never rely on implicit defaults** for security-critical flows where browser/version nuances matter. For state changes, enforce **CSRF tokens, `Origin`/`Referer` checks where suitable, proper HTTP methods, and authorization** rather than `SameSite` alone.

## 10. Clickjacking: Does Missing Frame Protection Equal Exploitability?

Clickjacking occurs when another page **frames** a sensitive UI and tricks users into unintended clicks. Scanners often alert on missing `X-Frame-Options` or CSP `frame-ancestors`.

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Both mechanisms restrict framing differently. For modern browsers, **CSP `frame-ancestors`** is flexible; `X-Frame-Options` aids legacy compatibility without multi-origin allowlist flexibility. Keep policies consistent if a trusted portal intentionally embeds a page.

**Missing frame headers do not automatically confirm clickjacking.** Check:

1. Does a browser actually allow an unlisted origin to frame the page?
2. Does the UI expose **real sensitive actions**, or is it merely static public info?
3. Must the user be logged in, click, drag, confirm, or pass MFA?
4. Is `frame-ancestors` present on live responses, only report-only, or sandboxed?
5. Can testing demonstrate a **harmless** interaction on a synthetic page, avoiding real payments or deletions?

```html
<!-- Use strictly in an authorized lab against harmless test pages. -->
<iframe
  src="https://staging.example.test/synthetic-settings"
  title="Browser framing test"
  width="600"
  height="400">
</iframe>
```

If the iframe renders, that proves **frameability** under test conditions—not yet **user deception** or business impact. Stop at non-mutating interaction evidence and document constraints.

## 11. `postMessage`: Origin and Data Schema Determine Risk

`window.postMessage` enables communication across windows/frames, including cross-origin. Risk emerges when a handler **trusts arbitrary messages** and passes data to navigation, DOM updates, or state mutations, or when a page **sends sensitive data to overly broad origins**.

Handler intentionally missing guards:

```javascript
// INTENTIONALLY UNSAFE: omits origin and schema checks.
window.addEventListener("message", (event) => {
  const payload = event.data;
  document.getElementById("notice").innerHTML = payload.text;
});
```

Here:

- **Source:** `event.data` from any window able to message the target.
- **Missing validation:** lacks `event.origin`, sender checks where needed, and data schema/type checks.
- **Sink:** `innerHTML` consuming untrusted text.
- **Exploitability:** confirm an external window can obtain a reference to the target, deliver matching messages, trigger the handler, and cause impactful browser interpretation.

### 11.1. Safer Handler for Text Data

```javascript
const allowedOrigin = "https://portal.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "showNotice" ||
    typeof data.text !== "string" ||
    data.text.length > 200
  ) {
    return;
  }

  document.getElementById("notice").textContent = data.text;
});
```

When multiple authorized windows share an origin, also verify `event.source` or a correlation/nonce mechanism per threat model. **Checking origin does not validate data schema**; conversely, valid schema never makes an untrusted origin trustworthy. Never compare origins with `endsWith("example.test")`, which matches lookalike hosts.

When **sending** private data, specify an exact `targetOrigin`, avoiding `"*"` unless strictly justified. Verify partner origins and sandbox flags; `event.origin === "null"` is never a safe general allowlist.

## 12. Open Redirects and Navigation: Impact Depends on Abuse Chain

An API may accept a `next` parameter to return users to an expected page post-login:

```text
/login?next=/dashboard
```

If server/client code redirects to arbitrary off-site URLs unvalidated, scanners report **open redirect**. While needing remediation, **severity depends on context**: are links issued from trusted domains, usable for phishing, involved in OAuth redirects, or leaking tokens/secrets in URLs?

Common controls:

- Allow only **relative paths** from an allowlist or map valid targets via server-side route IDs.
- If absolute URLs are required, verify **exact origin** and scheme per policy—never simple substring/suffix checks.
- Never attach tokens, authorization codes, session IDs, or sensitive data to queries before redirecting off-origin.
- For OAuth/OIDC, enforce strict **redirect URI validation** per provider spec; do not assume “any redirect” steals codes without knowing exact flow configuration.

**Testing:** use a **team-owned lab target URL carrying zero real data** to see whether browsers redirect outside the allowlist. Never assign high severity automatically solely because an endpoint returns `302`; internal redirects are normal behavior.

## 13. Mixed Content, HTTPS, HSTS, and Resource-Loading Surfaces

An HTTPS page loading HTTP assets triggers **mixed content** alerts. Impact depends on **resource type**, browser behavior, and network exposure:

| Alert | What to Check | Notes |
|---|---|---|
| HTTPS page loads HTTP script | Does browser block active mixed content? | Behavior varies by request type and browser; load scripts over HTTPS by design |
| HTTPS page loads HTTP image | Does browser auto-upgrade or block? | Do not assign equal impact to all mixed content |
| Missing HSTS | Does origin enforce HTTPS across visits? | Missing header does not prove traffic was intercepted/read |
| HTTP → HTTPS redirect | Is there an initial plain-HTTP hop? | Redirects do not match HSTS from first visit once cached |
| TLS/cert errors | Do real browsers accept the connection? | Scans with cert verification disabled differ from runtime |
| CDN scripts | How are dependencies trusted and pinned? | SRI and origin governance add defense-in-depth |

**HSTS** applies once browsers receive a valid header over HTTPS; **first-visit** protection may require preload mechanisms under specific conditions. `includeSubDomains` and `preload` carry large operational impact—never enable blindly if subdomains lack HTTPS. HSTS **does not fix XSS** or validate third-party content.

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This example fits domains **whose subdomains are inventoried** and approved for policy, not arbitrary rollout. On staging with separate hostnames and test objectives, tailor values to the environment.

## 14. `Referrer-Policy`, SRI, and `Permissions-Policy`: Data-Driven Evaluation

Many browser alerts highlight **missing defense-in-depth controls**; assess which data or capability they actually guard.

### 14.1. `Referrer-Policy` and Data in URLs

`Referrer-Policy` limits how much `Referer` data accompanies navigations and resource loads. When URLs carry sensitive IDs, temporary tokens, or user details, loose policies contribute to URL leakage. Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Match strictness to the product. **Keeping secrets out of URLs** remains primary because URLs enter history, logs, analytics, and copy/paste regardless of `Referrer-Policy`. Evaluate **real URLs**, outbound navigations, browsers, and effective headers.

### 14.2. Subresource Integrity (SRI)

For select external static assets, `integrity` lets browsers verify fetched bytes match expected hashes. Useful for pinned static scripts/styles, though impractical for dynamic third-party scripts. Missing SRI signals a **dependency trust/supply-chain** review point rather than proving a library was tampered with.

### 14.3. `Permissions-Policy`

`Permissions-Policy` restricts browser capabilities inside documents/iframes. Check whether the app uses camera, microphone, geolocation, fullscreen, or related APIs. Missing the header on a static page does not prove camera access occurred; browsers enforce permission prompts and origin restrictions.

## 15. Tie HTTP Header Alerts to Specific Responses

Not all responses require identical headers. HTML pages, JSON APIs, static images, user uploads, redirects, and error pages carry distinct threat models.

| Response | Common Findings | What to Evaluate |
|---|---|---|
| Input-bearing HTML page | CSP, XSS, clickjacking, mixed content | Source–sink, session, user interaction, script execution |
| Authenticated JSON API | CORS, caching, content type, data exposure | Permitted read origins, auth/session, data sensitivity |
| Cookie response | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path` | Is this a session cookie and how is it used? |
| Login page | HSTS, CSP, framing, redirects | Auth workflow, callbacks, content scripts |
| User-uploaded files | MIME, `nosniff`, `Content-Disposition`, origin isolation | Can browser render content as HTML/SVG? |
| `3xx` redirect | `Location`, caching, HSTS | Allowed targets, tokens in URL, external flows |
| Error page | CSP, debug info, caching | Sensitive info leak or unescaped HTML? |

Scanners may flag missing headers on **one specific response**; check deployment routing, reverse proxies/CDNs, and scope to determine whether it is **site-wide** or a valid exception. Never alter global headers without reviewing impacts on embedding, OAuth, and browser functionality.

## 16. Threat Modeling and Reproducible Exploitation Scenarios

### 16.1. Attacker Capabilities and Victim Actions

| Scenario | What Attacker Controls | What Victim Must Do | Evidence Needed |
|---|---|---|---|
| Reflected/DOM injection | Query/hash/link | Open test URL | Browser DOM behavior |
| Stored injection | Content written by lower-privilege account | View page rendering stored data | Low-role source → other-role viewer |
| CORS data read | Lab origin and script | Browser holds valid session/conditions | Cross-origin JS reads synthetic private marker |
| Clickjacking | Lab iframe host page | Interact with UI inside frame | Framing permitted and impactful action reachable |
| `postMessage` | Message from cross-origin window | Target window open/listening | Handler accepts and acts on policy-violating message |
| Open redirect | Target URL parameter | User follows link | Navigation leaves allowlist |
| Cookie risk | Cookie transport/sending context | Depends on threat model | Cookie attributes and realistic leak/CSRF opportunity |
| Mixed content | Network path / HTTP asset | Load page in browser | Resource loaded/blocked and sensitivity |

**Never build genuinely harmful attacks** to verify browser behavior. Use synthetic accounts and markers, harmless routes, test-only features, team-owned test origins, and request caps. Never steal cookies, harvest others' data, trigger sensitive actions, or touch out-of-scope systems.

### 16.2. Feasibility Differs from Likelihood of Exploitation

A scenario may be **technically feasible** yet require multiple prerequisites (victim logged in, clicks link, feature enabled, attacker controls an allowlisted origin). Another runs automatically on a dashboard for every user and is far more exposed. Reports should separate **feasibility**, **exposure**, and **impact**, avoiding “unexploitable” claims merely because the lab lacked one precondition.

## 17. Practice: Reading Evidence with DevTools and ZAP

### 17.1. Preflight

1. Confirm target host is **authorized staging/test**, seeded with synthetic data and role/tenant-scoped accounts.
2. Record **commit/build**, ZAP version, supported browser, and baseline CSP/CORS/cookie configs.
3. Verify authentication via an endpoint like `/api/me` when flows require sessions.
4. Distinguish server-rendered pages from **SPA/DOM routes**; script workflows that actually trigger handlers.
5. Lock host/path/method scope, duration and request limits, and isolated browser profiles.

### 17.2. Observing with Browser DevTools

| Tab / Source | What to Look For | Insufficient Alone to Conclude |
|---|---|---|
| **Network** | URLs, redirects, `Origin`, CORS headers, cookies, responses, statuses | Presence of CORS headers does not guarantee JS can read body |
| **Console** | CSP violations, CORS errors, script errors | Zero console errors does not prove code is safe |
| **Elements / DOM** | Whether input renders as text, HTML, or nodes/attributes | HTML nodes do not prove script execution |
| **Application / Cookies** | `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, storage | Cookie presence does not prove session validity |
| **Sources / breakpoints** | Runtime source–sink and active branches | One trace does not cover all routes/roles |
| **Security** | TLS, origin, and blocked resources | Valid TLS does not prevent XSS/CSRF |

Capture screenshots/traces carefully and **redact cookies, `Authorization`, signed URLs, and personal data**. Browser logs can hold fixture data; keep raw captures out of public artifacts.

### 17.3. Where Does ZAP Fit?

ZAP captures and analyzes HTTP traffic, passive-scans headers/cookies/CORS, and runs authorized active checks. **Traditional Spider** discovers URLs from static responses; DOM-based behavior requires browser/AJAX crawling or test harnesses executing JS. A passive alert never proves full exploitability on its own.

Illustrative baseline scan against authorized staging (**omitting login/context flags in this snippet**):

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline runs spider + **passive scanning**; it does not verify DOM XSS, clickjacking interaction, browser credentialed CORS, or business logic automatically. Spiders can still trigger side effects if apps misuse `GET`. Configure contexts, exclusions, and limits before scanning real systems; never equate `0 alerts` with `0 vulnerabilities`.

## 18. Semgrep and CodeQL in Investigating Browser Alerts

### 18.1. High-Value Source–Sink Pairs

| Situation | Source | Sink / Behavior | Review Question |
|---|---|---|---|
| DOM XSS | `location.search/hash`, API JSON, `event.data` | `innerHTML`, `insertAdjacentHTML`, `document.write` | Context-appropriate sanitization applied? |
| Dynamic code execution | User-controlled string | `eval`, `Function`, string timers | Can callers actually influence data? |
| Unsafe navigation | `next` query, message | `location.href`, `window.open` | URL/origin allowlisted? |
| `postMessage` | `event.origin`/`event.data` | DOM update, API call, storage | Origin, source (if needed), schema checked? |
| Client-side auth state | `localStorage`, query, API data | Role flags / UI controls | Server enforces auth and authz independently? |
| CSP/header config | Server/middleware/proxy | HTTP response headers | Active on production paths? |
| Cookie config | Session middleware | `Set-Cookie` | Attributes match cookie sensitivity? |

Static patterns alone cannot explain full **browser exploitability**. CodeQL traces dataflow in JS/TS and certain frameworks depending on queries, yet DOM injections may route through unmodeled libraries, template engines, or custom sanitizers. Semgrep flags structural/taint patterns, yet `innerHTML` with a constant string is not proven XSS.

### 18.2. Illustrative Semgrep Rule Flagging Review Points

```yaml
rules:
  - id: javascript-review-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: Review data source, context, and sanitizer before innerHTML.
    pattern: $ELEMENT.innerHTML = $VALUE
```

Example command:

```bash
semgrep scan --config rules/browser-dom-review.yml \
  --json --output browser-dom-review.json .
```

This is a **review-entrypoint rule**, not XSS confirmation. It yields false positives on static constants or sanitized HTML and misses `insertAdjacentHTML`, other DOM APIs, framework templates, and wrappers. Triage by **attacker control**, reachability, and **browser policies**, then verify on staging.

### 18.3. Dataflow with CodeQL

Example path to verify:

```text
URL query ?preview=...
  → URLSearchParams.get("preview")
  → viewModel.setPreview(...)
  → component.render()
  → HTMLElement.innerHTML
  → browser DOM interpretation
```

CodeQL surfaces relationships via **static models**; it cannot prove what a browser actually executed. Check deployed routes, feature flags, sanitizers/Trusted Types, enforced CSP, conditional guards, and browser runtime. Internal library wrappers may require custom models or manual code review.

## 19. Distinguishing False Positives, False Negatives, and Blocked Verification

| Finding | Possible Explanation | Verification Step |
|---|---|---|
| Semgrep flags `innerHTML` | Data may be safe literal or sanitized | Trace source/transform/sink; browser marker |
| ZAP flags missing CSP | Missing defense-in-depth; injection unproven | Response scope and input–sink paths |
| ZAP flags broad CORS | Endpoint may be public or browser blocks credentialed wildcard | Cross-origin browser test, auth/credentials, sensitivity |
| Cookie missing `HttpOnly` | Cookie may be preference rather than session | Cookie name/origin/purpose; never expose value |
| Cookie `SameSite=None` | May support valid cross-site integration | CSRF policy, workflow, and browser behavior |
| Missing `X-Frame-Options` | `frame-ancestors` may already enforce block | Inspect active headers and test iframe |
| `postMessage` lacks origin check | Handler may never touch sensitive sinks | Schema, message source, real actions |
| Browser throws CORS error | Browser blocked response read, not an exploit | Inspect network, JS exception, CORS headers |
| CSP violation | Specific behavior blocked by browser | Separate enforced CSP from report-only |
| Zero ZAP findings on SPA | Scanner never ran JS workflows | Browser crawl/E2E, API inventory |
| XSS fails to reproduce | Sanitizer, CSP, or unreachable route | Record tested conditions; avoid absolute claims |
| Login/session failed | Test never reached target surface | Mark `BLOCKED` for auth-required cases |

### 19.1. Transparent Triage Statuses

- **`CONFIRMED`:** sufficient browser-behavior evidence and policy-violating impact within scope.
- **`FALSE_POSITIVE`:** tool finding proven inapplicable along verified path/conditions with technical rationale.
- **`NEEDS_REVIEW`:** unclear input source, policy, browser, role, or impact.
- **`BLOCKED`:** required checks could not run due to missing session, fixture, environment, or tooling.
- **`MITIGATED/DEFENSE_IN_DEPTH`:** risk-reducing config or guard active, though hardening work may remain.

These statuses are **illustrative triage conventions**, not universal defaults across every scanner. Never mark `FALSE_POSITIVE` solely because one under-configured probe failed to reproduce, or because another browser blocked behavior untested in target browsers.

## 20. Prioritizing Fixes by Impact and Exposure

When prioritizing multiple findings, apply consistent criteria:

| Criterion | Practical Question |
|---|---|
| **Attack prerequisites** | Anonymous access, regular user, victim click, or rare edge conditions? |
| **Reachability** | Does route/sink exist on deployed build with attacker-controlled source? |
| **Browser enforcement** | Do SOP/CORS/CSP/`SameSite`/sandboxes block the tested behavior? |
| **Asset sensitivity** | Account data, financial actions, admin privileges, or public info? |
| **Blast radius** | One widget, one tenant, multiple roles, or entire application origin? |
| **Detection confidence** | Static pattern, runtime marker, or oracle-backed impact proof? |
| **Compensating controls** | Do sanitizers, server authz, CSP, isolation, or user confirmations mitigate? |
| **Remediation scope** | Single sink, single middleware, global policy, or third-party pipeline? |

Examples:

- **Finding A:** DOM XSS proven with harmless marker on a page where regular users author content viewed by support staff; clear scope and impact → high priority per policy.
- **Finding B:** missing `X-Frame-Options` on static HTML page enforcing `frame-ancestors 'none'` → never rank equal to A solely under the shared “browser security” label.
- **Finding C:** CORS reflects unlisted origins on a private endpoint, and test browser reads a synthetic user marker → stronger impact evidence than a bare header warning.
- **Finding D:** session cookie missing `Secure` → defense-in-depth config fix, without fabricating live MITM proof from a header alone.

Avoid arbitrary “score = 9.5” ratings untethered from organizational standards. When using CVSS or another severity framework, base inputs on **verified preconditions and proven scope**, not rule names.

## 21. Auditable Triage Report Template

A strong finding answers **what, where, who controls it, what must happen, and what was observed**.

```yaml
id: BRWS-011-CASE
title: DOM markup injection in synthetic preview
module: DEVSECOPS_SAST_DAST
environment: staging-isolated
commit: example-commit-sha
browser: supported-browser-version
actor: synthetic-customer-a
route: /profile/preview
source: query.preview
sink: innerHTML
scope: approved-test-origin-only
prerequisites:
  - preview-route-enabled
  - browser-loads-test-url
positive_control: plain-text-rendering-confirmed
observed:
  - synthetic-markup-becomes-dom-node
not_yet_proven:
  - script-execution
  - private-data-access
tool_evidence:
  - semgrep-review-rule
  - browser-dom-snapshot
  - zap-sanitized-http-record
decision: NEEDS_REVIEW
next_action: confirm-browser-impact-with-approved-inert-marker
owner: appsec-reviewer
```

**Never fabricate facts:** if only HTML injection was observed, never write “XSS exploited successfully.” When impact is verified, describe the exact synthetic test data and mechanism while omitting token-stealing payloads or sensitive records.

### 21.1. Signs of Incomplete Evidence

- Screenshot of `CORS` headers with zero browser testing.
- JavaScript `innerHTML` match without identifying calling source and route.
- Unexpected popup without proving attacker-controlled input caused it.
- Non-session cookie flag escalated as session hijacking.
- Harmless page rendered in `iframe` yet report claims clickjacking fund transfers.
- `0 alerts` from ZAP Baseline while login-gated SPA dashboard went uncrawled.
- CSP report-only misrepresented as active script-blocking enforcement.

## 22. CI/CD: Adding Browser Verification Beyond Running Scanners

DevSecOps pipeline structure:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build + unit/integration tests"]
    C --> D["Deploy staging, synthetic accounts"]
    D --> E["ZAP passive scan + header/cookie checks"]
    E --> F["Browser workflow/DevTools/E2E tests"]
    F --> G["Triage source→sink, CSP, CORS, role"]
    G --> H{"Preflight and coverage sufficient?"}
    H -- "No" --> X["BLOCKED / NEEDS_REVIEW"]
    H -- "Yes" --> I["Impact verification and regression tests"]
    I --> J{"Proven blocking defect?"}
    J -- "Yes" --> K["FAIL: fix and rerun"]
    J -- "No" --> L["Save evidence + release evaluation"]
```

| Step | Check | Failure / Block Condition |
|---|---|---|
| **SAST** | Rules/queries run on target sources, sinks, libraries | Tool failed or critical models missing → review |
| **Header checks** | CSP, CORS, cookie flags, HSTS, framing policy on key routes | Wrong policy or missing valid responses |
| **Auth preflight** | Test accounts/roles/tenants and sessions | `BLOCKED` if login fails or wrong actor |
| **DOM E2E** | Test data reaches DOM sink via JS workflows | Unreachable route/sink → incomplete, never fake PASS |
| **CORS browser tests** | Test origins and credentials policy reading synthetic sensitive markers | Unauthorized marker read → FAIL |
| **Clickjacking tests** | Framing policy on pages with sensitive actions | Framed against policy → assess/FAIL per oracle |
| **Cookie/CSRF tests** | Session cookies, state-changing actions | Broken token/CSRF guard → FAIL per specific test |
| **Regression gate** | Fixes verified on supported browsers | Bug repeats or valid workflow breaks |

### 22.1. Avoid False-Green Pipelines

Generating a ZAP report does not prove JavaScript ran in a browser. If routes require authentication, or cross-origin `fetch` was tested with `curl` rather than a browser, **test preconditions are unmet**. Mark `BLOCKED/INCOMPLETE` and require proper harnesses rather than downgrading findings due to missing preconditions.

### 22.2. Data and Tooling Governance

- Use strictly **authorized staging**, synthetic markers, and least-privilege test accounts.
- Enforce origin/path/method allowlists; never route test traffic to unauthorized third-party systems.
- Cap request rates, concurrency, and runtimes; isolate browser profiles and tokens across runs.
- Pin browser, ZAP, Semgrep/CodeQL, and rule-pack versions; record commit/build for reproducibility.
- Redact session cookies, bearer tokens, signed URLs, and personal data before saving artifacts.
- Never convert `test skipped` into `PASS` when browser automation errors.
- Maintain regression tests for **source–sink, header policies, and end-to-end behavior** post-fix.

## 23. Hands-On Exercise: Triaging Four Browser-Side Alerts

A staging test team collects this evidence:

```text
A. /profile/preview:
   Semgrep: element.innerHTML = value from URL query
   DevTools: marker <strong>TEST</strong> appears as an HTML node
   CSP: script-src 'self' (enforced)

B. /api/profile:
   ZAP: Access-Control-Allow-Origin: *
   API: profile data returned only with session cookie
   Cross-origin browser fetch with credentials not yet executed

C. /billing/settings:
   ZAP: missing X-Frame-Options
   Response: Content-Security-Policy: frame-ancestors 'none'
   Browser test: external-origin iframe blocked

D. /account:
   ZAP: cookie preference_theme missing HttpOnly
   Session cookie: __Host-session has Secure; HttpOnly; SameSite=Lax
   No evidence preference_theme carries permissions or secrets
```

### 23.1. Tasks

1. Assign the **evidence level for A/B/C/D** per Section 4 instead of trusting scanner severity alone.
2. For A, explain why an HTML marker reaching the DOM does not automatically prove script execution, and propose a source–sink fix.
3. For B, list prerequisites to evaluate whether cross-origin browsers can read private data; note wildcard limits with credentials.
4. For C, explain how `frame-ancestors` alters conclusions drawn from missing `X-Frame-Options`.
5. For D, distinguish preference cookies from auth cookies and assess when `HttpOnly` is needed.
6. Propose a regression test per case and state when to log `FAIL`, `NEEDS_REVIEW`, or `FALSE_POSITIVE`.
7. Specify how to archive evidence without leaking real cookies/tokens or personal data into CI artifacts.

### 23.2. Guided Solutions

- **A:** proves query data enters the DOM as markup. Verify script execution if claiming XSS, yet **HTML injection** is evidenced on the tested route. If UI needs text only, switch to `textContent` and add regression tests.
- **B:** browsers block JavaScript from reading credentialed CORS responses when `ACAO: *` is used. Risk evaluation requires testing a **controlled lab origin**, cookie/credentials policy, and synthetic private marker; also check whether public endpoints or other origin variants exist.
- **C:** enforced `frame-ancestors 'none'` blocking iframes in the browser proves clickjacking protection is active on that response; “missing XFO” alone does not prove frameability. Factor in legacy browser compatibility and organizational policy during triage.
- **D:** `preference_theme` lacking secrets carries a different threat profile than session cookies. Before assigning severity, verify it is unused for auth/authorization or sensitive data; the session cookie already carries strong flags, though CSRF still requires workflow checks.

## 24. Gherkin Acceptance Criteria for Regression Testing

```gherkin
Feature: Evaluating browser findings under realistic conditions

  Scenario: Render query data as text instead of HTML
    Given the preview page receives a synthetic HTML marker via query
    When the browser opens the preview page
    Then the marker is displayed as plain text
    And no new HTML node is created from that marker

  Scenario: Only trusted origins read private API data
    Given a synthetic user is logged in with a test account
    And the profile API returns a synthetic private data marker
    When a script on an unlisted test origin calls the API in the browser
    Then the script cannot read the marker per policy
    And the resource is returned by the backend only to the authorized user

  Scenario: Sensitive page cannot be framed outside allowlist
    Given the settings page response enforces CSP frame-ancestors none
    When an unlisted test origin attempts to embed the page in an iframe
    Then the browser blocks embedding

  Scenario: Session cookie carries protective attributes per contract
    Given a synthetic user logs in over HTTPS
    When the browser receives the session cookie
    Then the cookie has Secure and HttpOnly
    And SameSite matches the approved policy
```

These acceptance criteria require browser automation/harness implementation and assertions targeting supported browsers. Specifically, the CORS test requires **two authorized origins**, not spoofing `Origin` in an HTTP client; the test must verify scripts **cannot read the marker**, rather than inferring from a single header.

## 25. Practical Checklist Before Finalizing Severity

- [ ] Identified **asset, attacker, victim, origin/site, and actor privileges** for the finding.
- [ ] Distinguished config/pattern, runtime reachability, browser behavior, and proven impact.
- [ ] Confirmed whether the source is genuinely attacker-controlled and the sink executes in the deployed build.
- [ ] Checked for sanitizers, escaping, Trusted Types, CSP, or guards matched to the sink.
- [ ] Separated **HTML injection** from JavaScript execution, data reads, and side effects.
- [ ] For CORS, checked browser origin/credentials/cookies and response sensitivity.
- [ ] Avoided assuming wildcard `*` + credentialed `fetch` succeeds in letting JS read cookie responses.
- [ ] For cookie findings, verified whether the cookie is session/auth or preference/tracking.
- [ ] For clickjacking, checked `frame-ancestors`, `X-Frame-Options`, browsers, and actionable controls.
- [ ] For `postMessage`, verified origin, source where needed, schema, `targetOrigin`, and sink behavior.
- [ ] For HSTS/mixed content, evaluated live HTTPS, resource type, browser enforcement, and domain scope.
- [ ] For open redirects, checked permitted targets, attacker reach, and real impact chains.
- [ ] Verified in browsers/DevTools on staging—**never substituting inferences from `curl`**.
- [ ] Distinguished ZAP passive/active scans and ensured full DOM/SPA workflow execution.
- [ ] Triaged Semgrep/CodeQL by source–flow–sink and model coverage.
- [ ] Avoided marking `FALSE_POSITIVE` solely due to missing fixtures, sessions, or browser compatibility.
- [ ] Documented commit, URL, tool/browser versions, actor, preconditions, results, and limits.
- [ ] Used harmless PoC markers without stealing cookies/PII or causing real side effects.
- [ ] Enforced CI regression tests for source–sink, headers, cookies, and browser behavior per policy.
- [ ] Tracked coverage gaps as `BLOCKED`/`NEEDS_REVIEW` with assigned owners.

## 26. Summary

**Assessing real-world exploitability of browser-side alerts** transforms **tool signals** into **evidence of execution conditions and impact**. A missing CSP does not automatically create XSS; permissive CORS headers do not automatically let external scripts read authenticated data; missing cookie flags depend on cookie purpose; clickjacking depends on enforced framing policies and sensitive actions; and DOM source–sinks must be checked in real browsers.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to trace data sources, call flows, and DOM sinks; use **OWASP ZAP**, DevTools, and browser/API tests on **staging with synthetic data** to verify policies and exploitation conditions. Separate **reachability, exploitability, impact, and evidence limits**, mark false positives and blocked tests transparently, prioritize root-cause fixes, and maintain regression gates in CI/CD. **Trustworthy security conclusions do not just echo what the scanner saw—they establish who controls which inputs, what the browser executed, which guards held, and which impacts were verified.**
