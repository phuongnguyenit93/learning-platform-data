# CSP to Reduce Token Theft Risk

## 1. Objective and Browser Token Security Context

**Content Security Policy (CSP)** is a browser-enforced security mechanism based on a policy published by a website, typically via the `Content-Security-Policy` HTTP response header. CSP can restrict script sources, network connections, forms, and many resource types a web document may use. Its primary benefit in this lesson is **making Cross-Site Scripting (XSS) code execution harder**, thereby reducing a common path leading to **token theft**.

This lesson belongs to module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`, chapter **Browser security**. To evaluate CSP properly, place it within the complete token lifecycle: the Authorization Server issues tokens; the OAuth/OIDC client receives, stores, and uses tokens; the Resource Server validates claims, `issuer`, `audience`, `scope`, and validity; and the system provides refresh, revocation, and compromise response mechanisms.

Key points to grasp immediately:

- An **access token**, whether JWT or opaque, can be abused if it is a *bearer token* and someone else obtains a still-valid copy.
- A **refresh token** is especially high-value because it can request new access tokens; if accessible to JavaScript during an XSS incident, impact can outlast a single access token's lifetime.
- **CSP reduces certain XSS paths leading to token extraction**; CSP does not convert a bearer token into a sender-constrained token, does not encrypt tokens, and does not replace API authorization checks.
- Even if malicious code **cannot exfiltrate a token**, XSS executing inside a valid session can still call APIs on the user's behalf. Thus, "preventing token copying" and "preventing unauthorized in-session actions" are distinct goals.

> **Learning outcomes:** After this lesson, you can explain the XSS → token theft → replay chain, read and design appropriate CSP policies, implement script nonces, distinguish directive effects, recognize CSP limits, and plan testing, monitoring, and incident response.

## 2. Threat Model: How Can XSS Lead to Token Theft?

Suppose a Single-Page Application (SPA) receives an access token from an Authorization Server via OAuth 2.0 Authorization Code + PKCE and keeps it in `localStorage`. The app has a screen displaying user comments. If comment text is inserted into the DOM in a way that interprets HTML/script, an attacker can try to run code with the privileges of the application's origin.

```mermaid
sequenceDiagram
    actor U as User
    participant WEB as Browser / OAuth client
    participant AS as Authorization Server
    participant API as Resource Server
    actor X as Attacker
    U->>WEB: Visits app, logs in
    WEB->>AS: Authorization Code + PKCE
    AS-->>WEB: Access token
    Note over WEB: Token may reside in memory or Web Storage
    X->>WEB: Attempts to inject untrusted data into DOM
    Note over WEB: App hits an unsafe DOM sink
    alt CSP blocks unauthorized script execution
        WEB-->>X: Injected code does not run
    else Weak policy or bypass exists
        WEB->>WEB: XSS code executes
        Note over WEB: Code may read JS-accessible tokens
        WEB->>API: May call APIs with session privileges
    end
```

If the attacker obtains a bearer access token, they can attempt to send it to the API from another environment. The API still sees a valid signature, `exp`, `iss`, `aud`, and `scope` if the token has not expired or been revoked. With opaque tokens, lookup or introspection can likewise return active status. **Neither JWT signatures nor opaque formats prevent replay of a copied token.**

CSP intervenes at **two related but distinct links**:

1. **Restricting unauthorized code execution:** For example, blocking inline scripts, HTML event handlers, and untrusted JavaScript sources.
2. **Limiting certain outbound data channels:** For example, governing `fetch`/`XMLHttpRequest` with `connect-src`, image loads with `img-src`, and form targets with `form-action`.

The second link **is not a complete Data Loss Prevention mechanism**: page navigations, already-permitted destinations, abused internal endpoints, and other channels can still carry data out. If malicious code genuinely executes within the origin, never rely on `connect-src` alone to claim tokens are safe.

## 3. How Does CSP Work?

The server returns one or more `Content-Security-Policy` headers with the HTML page response. The browser evaluates which directive applies to each operation and rejects actions violating the policy. Responses can carry distinct policies; multiple enforced policies combine additively to tighten restrictions rather than later ones overriding earlier ones.

| Mechanism | Role | Notes |
| --- | --- | --- |
| `Content-Security-Policy` | **Enforces** restrictions on supporting browsers | Real protection when properly configured |
| `Content-Security-Policy-Report-Only` | Monitors violations **without blocking** | Suitable for measuring impact before enabling a new policy |
| `<meta http-equiv="Content-Security-Policy">` | Declares partial restrictions directly in HTML | Has timing limits and omits certain directives; prefer response headers |
| CSP violation reports | Provide signals about resources/scripts blocked or flagged | Can be noisy, spoofed, or contain sensitive URLs; treat as untrusted input |

**Not all directives fall back to `default-src`.** Many resource types use `default-src` when a dedicated directive is omitted, whereas `form-action`, `base-uri`, and `frame-ancestors` must be specified explicitly to enforce their restrictions.

### 3.1. Key Directives Related to Token Theft

| Directive | What It Controls | Relation to Token Theft |
| --- | --- | --- |
| `script-src` | Allowed script sources and execution rules, including inline scripts with matching nonce/hash | Primary defense against many XSS vectors |
| `script-src-attr` | Inline script in handler attributes like `onclick` | Can be set to `'none'` to block HTML-embedded handlers |
| `connect-src` | `fetch`, XHR, WebSocket, EventSource, `sendBeacon`, and related connections | Limits certain exfiltration paths for tokens/responses to external hosts |
| `img-src` | Allowed image loading sources | Limits abuse of image requests as an exfiltration channel |
| `form-action` | Allowed form submission targets | Prevents forms from submitting data to unauthorized domains |
| `base-uri` | Document `<base>` element URLs | Prevents attackers from altering how relative URLs resolve |
| `object-src` | Content embedded via `<object>`/`<embed>` | Eliminates unnecessary legacy execution surfaces |
| `default-src` | Fallback for certain resource directives | Sets a minimal baseline, does not replace specialized directives |
| `frame-ancestors` | Who may embed the current page in a frame | Primarily mitigates clickjacking; **does not directly stop scripts from reading tokens** |
| `require-trusted-types-for 'script'` | Enables Trusted Types at selected DOM sinks on supporting browsers | Reduces untrusted strings reaching executable sinks |

For instance, without `connect-src` and with a permissive `default-src`, a strict `script-src` **does not mean** all network activity is locked down. Conversely, a strict `connect-src` **does not stop malicious scripts from executing** if the policy lets that code run.

## 4. Starter CSP Pattern for an Authenticated Web App

The example below targets an application executing server-nonced JavaScript and calling only same-origin APIs or `https://api.example.test`. It is a **template to adapt**, not a copy-paste configuration for every product:

```http
Content-Security-Policy: default-src 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}' 'strict-dynamic'; script-src-attr 'none'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.test; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
```

Explanation of choices:

- `default-src 'none'` denies most resource loads by default unless overridden by a specific directive.
- `script-src 'nonce-…' 'strict-dynamic'` requires initial scripts to carry a valid nonce or be trusted by another configured CSP mechanism. On browsers supporting `'strict-dynamic'`, trust **propagates** to scripts dynamically loaded by a trusted script via script-creation APIs; this is convenient for bundlers, but means **initially permitted scripts must be trustworthy**.
- `script-src-attr 'none'` blocks inline event handlers. Avoid relying on `onclick="…"` in HTML.
- `connect-src` lists only hosts genuinely needed for API calls, such as same-origin or a specific backend.
- `img-src`, `style-src`, `font-src` permit only needed sources; adjust if the app genuinely requires data images, CDNs, or cross-domain fonts.
- `form-action 'self'` restricts form submission targets; when flows redirect to an OAuth provider or payment service, examine flow behavior specifically rather than widening arbitrarily.
- `base-uri 'none'`, `object-src 'none'`, and `frame-ancestors 'none'` further reduce abuse surfaces; adjust `frame-ancestors` if intentional embedding is required.

`{RANDOM_PER_RESPONSE}` is an illustrative placeholder—**never** use it as a real nonce. If the app uses WebSockets, OAuth iframes, CDN images, or special bootstrap scripts, declare their exact sources.

**What does this CSP block?** Many cases of user-injected markup, including HTML with inline scripts or event handlers, will not execute without a valid nonce/hash. The policy can block connections and resource loads to non-allowlisted origins.

**What does this CSP not guarantee?** It cannot stop token theft by a compromised trusted third-party script, modified legitimate application code, a compromised user machine, or backend/log leaks. If malicious code manages to run, it can still send requests to the exact APIs the app itself is allowed to call.

### 4.1. Nonces and Hashes: Allowing Required Scripts Without Opening All Inline Scripts

A **nonce** is a strong random value generated fresh per HTML response and included in both the CSP header and the `nonce` attribute of authorized scripts:

```html
<script nonce="{{CSP_NONCE}}" src="/assets/app.js"></script>
```

The browser runs only scripts whose nonce matches the policy. One response may share the same nonce across valid scripts within **that response**; never reuse a static nonce across users or page loads. Avoid caching HTML carrying stale nonces if headers and bodies are not regenerated together.

A **hash** authorizes a specific inline script via a cryptographic digest of its exact contents, suited to static scripts that rarely change. Whenever script content changes, the hash must be updated. Both nonces and hashes must follow CSP rules; a predictable string does not establish a trust boundary.

Configurations to avoid:

```http
# Weak policy example: do not use to protect pages handling tokens.
Content-Security-Policy: script-src * 'unsafe-inline' 'unsafe-eval'; connect-src *
```

`'unsafe-inline'` weakens blocking of inline scripts and event handlers; `'unsafe-eval'` re-enables string execution APIs such as `eval` per browser behavior. Wildcards and overly broad allowlists likewise create unwanted execution or exfiltration paths. Certain CSP combinations have nonce/hash compatibility quirks across browsers; evaluate the **effective policy on target browsers** rather than grepping header keywords.

### 4.2. Node.js Backend Nonce Example

The illustrative snippet below uses Express and Node.js's `crypto` API. The server generates 16 random bytes (128 bits) per response, sets the CSP header, and passes the nonce to the HTML template:

```javascript
import { randomBytes } from "node:crypto";
import express from "express";

const app = express();

app.use((req, res, next) => {
  const nonce = randomBytes(16).toString("base64");
  res.locals.cspNonce = nonce;

  const policy = [
    "default-src 'none'",
    `script-src 'nonce-${nonce}' 'strict-dynamic'`,
    "script-src-attr 'none'",
    "style-src 'self'",
    "img-src 'self'",
    "font-src 'self'",
    "connect-src 'self' https://api.example.test",
    "form-action 'self'",
    "base-uri 'none'",
    "object-src 'none'",
    "frame-ancestors 'none'",
  ].join("; ");

  res.setHeader("Content-Security-Policy", policy);
  next();
});

app.get("/", (req, res) => {
  // Template engine must contextually escape user content.
  res.render("index", { cspNonce: res.locals.cspNonce });
});
```

In templates, attach the nonce only to **legitimate scripts**; properly escape attributes and never render nonces inside user-controlled HTML fragments. Adapt rendering to your real framework; this middleware demonstrates only the nonce mechanism, omitting full deployment config, static assets, and OAuth flows.

Specifically for SPAs served as static HTML via a CDN, choose **hash-based CSP** for static scripts or an edge/server mechanism generating distinct nonces synchronously for both HTML and headers. Never generate a nonce once at build time and reuse it like a configuration password.

## 5. How Well Does CSP Protect Tokens Across Storage Locations?

| Location / Architecture | What Can Executed XSS Do? | How Far Does CSP Help? |
| --- | --- | --- |
| `localStorage` | Same-origin JavaScript can directly read bearer tokens | CSP blocks many paths for XSS to **start running**; once malicious code executes, tokens are exposed |
| `sessionStorage` | Scripts in the same tab can read tokens | Narrower persistence than `localStorage`, but creates no isolation against XSS |
| `IndexedDB` or JS-accessible storage | Same-origin scripts can query data depending on permissions and structure | CSP does not turn browser storage into a vault safe from malicious scripts |
| App variables/memory | Not all variables are trivially readable, yet page code can tamper with flows or call exposed APIs | Can block the XSS trigger; provides no absolute protection against same-origin code |
| **`HttpOnly`** session cookie | Cannot read cookie value via `document.cookie`, yet can still issue authenticated session requests | CSP lowers XSS likelihood; `HttpOnly` separately reduces **credential extraction** |
| **BFF holding access/refresh tokens server-side** | Cannot extract backend tokens from JS alone if BFF omits tokens from responses; can still abuse session requests | Combining CSP + BFF narrows token exfiltration paths, but does not replace authorization or XSS prevention |

### 5.1. Why `HttpOnly` and BFF Complement CSP Well

For browser-based OAuth clients, avoid keeping long-lived refresh tokens in Web Storage when safer architectures are viable. A **Backend-for-Frontend (BFF)** architecture lets the backend execute the OAuth flow, store access/refresh tokens server-side, and issue an appropriate `HttpOnly; Secure; SameSite` session cookie to the browser:

```mermaid
flowchart LR
    B[Browser] -->|HttpOnly session cookie| W[BFF]
    W -->|Server-held access token| R[Resource Server]
    W <-->|OAuth 2.0 / OIDC| A[Authorization Server]
    R -->|API response| W
    W -->|App data| B
```

- **CSP** makes XSS execution harder and limits certain unwanted connections.
- **`HttpOnly`** prevents JavaScript from directly reading the session cookie value.
- **BFF** avoids delivering bearer access tokens and refresh tokens to JavaScript in a suitable deployment model.
- **Resource Server** must still validate `iss`, `aud`, `exp`, `nbf` (if present), `scope`/permissions, and token bindings.
- **CSRF protection** remains mandatory for cookie-based auth on state-changing requests; `SameSite` helps reduce some cases but does not replace all controls.

**Limitation:** Once XSS runs, it can ask the BFF to perform any action permitted by the session. Never claim BFF or `HttpOnly` cookies "prevent XSS"; they reduce one specific consequence—**copying raw tokens for use outside the browser**.

An anti-pattern to avoid: storing the refresh token in an `HttpOnly` cookie while exposing a same-origin endpoint that returns raw access tokens to JavaScript. XSS can call that endpoint and retrieve access tokens from the response. Audit the **entire token path** rather than assuming safety from refresh token placement alone.

### 5.2. CSP Does Not Replace OAuth 2.0/OIDC Token Controls

- **Authorization Code + PKCE:** Mitigates theft/abuse of authorization codes during exchange; does not prevent post-login XSS.
- **`state` and OIDC `nonce`:** Bind authorization/authentication responses to pending transactions; do not protect tokens in `localStorage` from malicious scripts.
- **`aud`, `scope`, `exp`:** Restrict target API, permissions, and lifetime of an access token; do not prove the sender legitimately owns the token.
- **Refresh token rotation and reuse detection:** Help detect replayed refresh tokens; require atomic token consumption and family revocation policies.
- **DPoP or mTLS-bound access tokens:** Bind tokens to keys/certificates. They restrict replaying copied tokens elsewhere, but client-side XSS can invoke signing or issue in-session API calls; they do not eliminate XSS.
- **Revocation and session invalidation:** Response layers when compromise is suspected. Self-contained JWTs need short lifetimes or explicit state-checking mechanisms that APIs enforce.

## 6. Trusted Types, Safe DOM Sinks, and Supply-Chain Security

A strong CSP can block many injected scripts in HTML, yet it is far better **never to turn data into executable code** in the first place.

Unsafe data flow example:

```javascript
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#search-term").innerHTML = query; // Dangerous
```

When plain text is intended, use:

```javascript
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#search-term").textContent = query; // Safe for text
```

When intentional HTML subsets are required, use a trusted sanitization library with a strict allowlist, validate URLs and attributes, and add **Trusted Types** if target browsers support them. Example directive:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

This snippet **illustrates only the Trusted Types portion**: merge it into the page's primary CSP, and actually define and enforce a reviewed `app-policy`. Trusted Types cover specific DOM sinks rather than every browser operation or platform. Defining a pass-through policy that "trusts every string" defeats the control.

Pay special attention to analytics, ads, extensions, or CDN scripts: any CSP-authorized script runs with the application's privileges. If a trusted script is compromised, `strict-dynamic` may allow it to load additional scripts. Minimize third parties, audit dependencies, use **Subresource Integrity (SRI)** for static external assets where feasible, and consider isolating untrusted content in minimal-privilege sandboxed iframes.

## 7. Limitations and Common Misconceptions

| Claim | Accurate Assessment |
| --- | --- |
| "We have CSP, so XSS cannot happen." | **False.** CSP is defense-in-depth; logic bugs, broad allowlists, compromised trusted scripts, or incomplete policies still let XSS cause damage. |
| "`connect-src 'self'` alone guarantees tokens cannot leave." | **False.** Other channels exist, including images, forms, navigations, and already-allowed same-origin/external endpoints. `connect-src` does not block every data flow. |
| "CSP protects JWTs better than opaque tokens." | **False.** CSP governs the page execution environment regardless of bearer token format. |
| "`'unsafe-inline'` lets the SPA run and still stops XSS." | **Do not use as a baseline.** Broadly allowing inline scripts undermines a core pillar of CSP defense. |
| "A nonce can be hardcoded if only the server knows it." | **False.** CSP nonces must be unpredictable and rotate per response. |
| "`Report-Only` already blocks malicious scripts." | **False.** Report-Only merely logs; enforcement requires the `Content-Security-Policy` header. |
| "`frame-ancestors 'none'` prevents token theft." | **Not directly.** It primarily prevents framing/clickjacking—beneficial for page security, but a different goal from stopping script token extraction. |
| "`HttpOnly` plus CSP makes every session action safe." | **False.** Executing XSS can still abuse legitimate APIs within the user's active session. |

Additionally, `CORS` governs whether another origin may read cross-origin responses in the browser; it **does not replace CSP** and cannot stop same-origin XSS from using APIs the application itself is permitted to access.

## 8. Incremental CSP Rollout on Real Systems

Existing pages often contain inline scripts, legacy libraries, CDN images, and varied integrations. Turning on `default-src 'none'` immediately without auditing can break functionality. Roll out with observation and testing.

### 8.1. Audit Surface and Author Policy

1. **Inventory resource sources:** Scripts, CSS, images, fonts, iframes, APIs, WebSockets, analytics, OAuth/OIDC redirects, and third-party integrations.
2. **Audit DOM sinks:** Trace paths from untrusted data to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, dynamic scripts, and event handlers. Fix dangerous sinks before relying on CSP.
3. **Choose nonce/hash or static architecture:** Use nonces for per-request rendered HTML; hashes for managed static scripts; address caching and framework hydration requirements.
4. **Set minimal allowlists:** Avoid wildcards, `data:`, or `blob:` unless truly required; review image/CSS sources, telemetry connections, and open-redirectable domains.
5. **Review token storage:** Where access/refresh tokens live in JavaScript, plan to shorten storage duration, restrict permissions, or move to a BFF architecture when appropriate.

### 8.2. Start with Report-Only

During rollout, the server can emit a `Content-Security-Policy-Report-Only` header with proposed directives and observe behavior across representative browsers and flows. Reporting can use `report-to` with `Reporting-Endpoints` or `report-uri` for broader compatibility, ensuring the report receiver is rate-limited, protects sensitive data, and treats reports as untrusted input.

CSP reports are not definitive proof of exploitation: ad blockers, extensions, legacy browsers, or legitimate code can trigger violations. Conversely, **zero reports do not prove zero XSS**, because browsers may omit reports, reports can be blocked, or malicious code may use paths that do not trigger violations.

Once tuned from real traffic, switch to the **enforcing** header and optionally retain a stricter Report-Only policy to test future tightening. Test desktop, mobile, older supported browsers, and login/logout/session-refresh flows.

### 8.3. Recommended Tests

| Test | Expectation |
| --- | --- |
| User data containing HTML injected into display area | Rendered as text or sanitized HTML; never executes as script |
| Inline script lacking valid nonce/hash | Blocked by enforced CSP on supporting browsers |
| Disallowed inline event handler | Blocked by `script-src-attr`/appropriate fallback policy |
| Legitimate script with matching nonce | Executes normally; does not break login or hydration |
| Page `fetch` to disallowed domain | Blocked by `connect-src`; do not assume all exfil channels are closed |
| Image load or form submit to disallowed target | Blocked by the corresponding directive |
| API call using access token with wrong `aud`, expired, or missing `scope` | Resource Server rejects **independently of CSP** |
| Malicious code executes in session even with BFF-only tokens | Server still enforces authorization, CSRF protection, and re-authentication for sensitive actions |
| Cached HTML or multi-instance backend | Header nonce and HTML nonce always match for each actual response |

When testing outbound data channels, use only **dummy tokens or harmless marker strings**—never real access/refresh tokens in payloads or URLs.

## 9. Responding When Token Exposure Is Suspected Despite CSP

CSP violations on `script-src` or `connect-src` are signals to investigate rather than conclusive proof of token extraction. Correlate with authentication and operational logs:

1. **Contain the source:** Identify affected URLs/pages, scripts, input features, and exposure window. Disable or remove malicious content as appropriate.
2. **Fix execution bugs:** Replace unsafe DOM sinks, sanitize HTML under strict control, update libraries, and tighten CSP and Trusted Types.
3. **Assess affected tokens:** Distinguish access tokens, refresh tokens, ID tokens, and session cookies; determine whether they were readable by JavaScript.
4. **Cut short abuse windows:** Revoke refresh tokens/sessions, enable reuse detection, force re-authentication; revoke access tokens if supported. Self-contained JWTs need short TTLs or state checks to shrink replay windows.
5. **Inspect API activity:** Monitor anomalous requests, excessive access, and privilege changes; do not rely solely on IP/user-agent.
6. **Prevent recurrence:** Add regression tests, monitor CSP violations, and review third-party asset deployment pipelines.

Never log verbatim access tokens, refresh tokens, session cookies, authorization codes, or secret keys. CSP reports may contain URLs, directives, or blocked snippets; **strip sensitive data before storing or forwarding to observability systems**.

## 10. Self-Assessment Scenarios

**A — SPA with CSP storing access tokens in `localStorage`:** CSP blocks an injected inline event handler. **Conclusion:** Code execution was blocked, cutting one XSS → token theft path; do not conclude all XSS vectors or token leak channels are eliminated.

**B — `connect-src` allows only internal APIs, but an allowlisted third-party script is compromised:** The script can read JS-accessible tokens and send requests to permitted destinations. **Conclusion:** An allowed host list does not guarantee scripts stay trustworthy; minimize third-party scripts and keep tokens out of JavaScript where possible.

**C — Static nonce embedded in CDN-cached HTML:** All responses share the same nonce. **Conclusion:** The nonce loses unpredictability; generate fresh nonces per response or adopt hash-based CSP suited to static assets.

**D — Tokens live only in BFF; browser holds an `HttpOnly` cookie:** XSS cannot read backend tokens directly, but calls APIs on the user's behalf via the session cookie. **Conclusion:** BFF reduces bearer token exfiltration risk, while CSP, XSS defenses, API authorization, CSRF, and step-up auth remain necessary.

**E — API accepts a JWT with valid signature and claims even though an attacker copied it:** **Conclusion:** Browser CSP does not control requests sent from outside the browser. APIs need short TTLs, `audience`, `scope`, revocation, and sender-constrained tokens when higher assurance is needed.

### Operations Checklist

- [ ] Identified untrusted inputs and fixed DOM sinks capable of executing content.
- [ ] Enforced CSP via HTTP header on sensitive pages; Report-Only used strictly for observation.
- [ ] Scripts use proper nonces/hashes; no static nonces, wildcards, or broad `'unsafe-inline'`/`'unsafe-eval'`.
- [ ] `connect-src`, `img-src`, `form-action`, `base-uri`, and `object-src` follow least privilege.
- [ ] Legitimate SPA/OAuth/OIDC, WebSocket, CSS, and CDN resources function across target browsers.
- [ ] Evaluated Trusted Types, sanitization libraries, third-party scripts, and JS dependencies.
- [ ] Mapped locations of access/refresh/ID tokens; avoided long-lived credentials in JS-readable storage where architecture allows.
- [ ] Resource Server verifies claims, validity, permissions, and token bindings; revocation/window-limiting exists for leaks.
- [ ] Tested **XSS blocking**, **exfiltration limits**, and **session abuse** with safe test fixtures.
- [ ] Established CSP report triage, incident response, and redaction preventing secrets in logs.

## 11. Summary

CSP is a valuable **browser-layer** control that reduces XSS execution risk and limits certain data channels, thereby lowering **token theft** exposure. The primary defense is typically a strict `script-src` using proper nonces/hashes, combined with directives restricting connections/resources and safe DOM handling. CSP still has limits when trusted scripts are compromised or malicious code already executes within the origin.

A complete token protection model combines **CSP + eliminating XSS at the source + secure token storage + API claim/scope/audience validation + short lifetimes/revocation + replay resistance**. BFFs, `HttpOnly` cookies, and sender-constrained tokens can further reduce risk under suitable architectures, without replacing API authorization or in-session action protections.

### Further Reading

- [MDN — Content Security Policy (CSP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): policy model, directives, nonces/hashes, reporting policies.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): design, rollout, and common misconfigurations.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding, HTML sanitization, and DOM sinks.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): technical semantics of directives.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security, refresh tokens, token replay, and sender constraints.
