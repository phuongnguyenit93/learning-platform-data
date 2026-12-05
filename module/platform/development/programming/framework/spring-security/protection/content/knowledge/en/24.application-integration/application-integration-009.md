# Embedded Pages, Popups, and Third-Party Resources

## Learning Objectives

This lesson belongs to the **Application Integration** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module and focuses on how Spring Security works together with browser-enforced security boundaries when an application embeds or opens content from other systems.

After completing this lesson, learners will be able to:

- Distinguish **top-level navigation, iframe/embed, popup/window.opener, script/font/image from a CDN, fetch/XHR, and webhooks** by their ability to read data, send cookies, execute code, and affect the application origin.
- Design a **clickjacking protection** policy using `X-Frame-Options` and **CSP `frame-ancestors`**, and understand why `frame-src` does not replace `frame-ancestors`.
- Allow a page to be embedded by a partner **in a route- and origin-scoped manner** without disabling iframe protection for the entire application.
- Use **`<iframe sandbox>`, Permissions Policy/`allow`, `referrerpolicy`**, and origin isolation to restrict the privileges of untrusted content; explain the limitations of sandboxing and the dangerous condition created when combining `allow-scripts` with `allow-same-origin`.
- Build **`window.postMessage`** communication that validates `origin`, `source`, schema, message type, and correlation; avoid sending secrets or accepting arbitrary HTML/JS commands.
- Use **`noopener`/`noreferrer`** for ordinary popups/links, while recognizing the security boundary of SSO/OAuth popups that require a channel to return results.
- Analyze **SameSite, third-party cookie restrictions, cookie partitioning, and the Storage Access API** in login iframes, embedded widgets, payment pages, and federated login callbacks.
- Mitigate **third-party script/supply-chain compromise** risks through vendor minimization, CSP, Subresource Integrity (SRI), version pinning, CSP reporting, asset provenance checks, and revocation/rollback plans.
- Distinguish **CORS, Same-Origin Policy (SOP), CSP, CORP, COEP, and COOP** to avoid overlapping configurations or accidentally breaking popup/embedded integrations.
- Configure and test response header protection, CSRF, CORS, and framing policies for **Servlet/Spring MVC and Reactive/WebFlux** using `MockMvc`, `WebTestClient`, browser E2E tests, and Network inspection tools.
- Diagnose "Refused to frame" errors, sandbox blocks, CORS, CSP, SRI hash mismatches, blocked popups, severed `window.opener` references, missing cookies in iframes, and proxy-induced HTTP responses.

## 1. Context: System Integration Does Not Mean Shared Privileges

An application may simultaneously:

1. Display a company dashboard inside an iframe on a partner portal.
2. Embed a video, map, or payment gateway from a vendor into the application's own page.
3. Open a federated login window via an IdP and wait for the result to update the UI.
4. Load JavaScript/CSS/fonts from a CDN and call a third-party API.
5. Receive server-to-server webhooks from a payment provider.

These operations look similar because they all "work with third parties," yet they involve **completely different trust boundaries**.

Example system:

~~~text
Main application / Spring RP:  https://app.example.com
Partner embedding dashboard:   https://partner.example.net
Widget embedded in app:        https://widget.vendor.example
Identity provider:             https://login.identity.example
JavaScript CDN:                https://cdn.vendor.example
Webhook:                       POST /integrations/payment/webhook
~~~

You **must not** assume that a domain permitted to open an iframe is permitted to read user data, send POST commands, execute scripts in the parent page, or authenticate webhooks. Every privilege must be granted with the **right mechanism and in the right direction**.

### 1.1. Boundary Diagram

~~~mermaid
flowchart LR
    U[User Browser] --> P[Main page at app.example.com]
    P -->|iframe src| W[Widget at widget.vendor.example]
    P -->|script src| J[Vendor JavaScript CDN]
    P -->|window.open| O[IdP or external popup]
    P -->|fetch API| A[Cross-origin API]
    Partner[partner.example.net page] -->|iframe src| E[Page /embed/report at Spring app]
    Provider[Payment provider backend] -->|HTTPS webhook| H[Spring webhook endpoint]
~~~

**Security questions to ask for every arrow:**

- Who **chooses the URL**? Can an arbitrary domain be supplied?
- **In which origin** does third-party code execute?
- Does the browser send RP or IdP cookies/sessions?
- Who can **read the response** or manipulate the DOM?
- Who verifies identity and resource authorization?
- On **which document** are the header/CSRF policies emitted—by Spring, a reverse proxy, or a CDN?
- When the integration fails, does the feature remain safe and free of data leaks?

### 1.2. Key Concept: Importing Code and Importing UI Are Two Different Things

These two markup snippets:

~~~html
<iframe src="https://widget.vendor.example/chat"></iframe>

<script src="https://cdn.vendor.example/chat.js"
        defer></script>
~~~

do not carry the same risk.

- **Cross-origin iframe**: content executes inside the widget's browsing context and origin, restricted by the Same-Origin Policy from reading the parent's DOM. You still need to control framing policy, sandbox, postMessage, cookies, UI overlays, clickjacking, and the widget's permissions.
- **Script loaded from a cross-origin CDN**: once accepted, the JavaScript executes **in the origin and with the privileges of the page that embedded it**. It can read the DOM, extract CSRF tokens exposed in HTML, issue requests under the user's session, and manipulate the UI; `HttpOnly` prevents directly reading cookies, but **does not prevent a same-origin script from sending requests**.

Therefore, third-party JavaScript generally requires a **much higher level of trust** than a properly sandboxed cross-origin iframe.

## 2. Origin, Site, Browsing Context, and Data Flow Direction

### 2.1. Origin Is Not Site

An HTTP(S) **origin** is the combination of **scheme + hostname + port**:

~~~text
https://app.example.com
https://api.example.com
https://app.example.com:8443
http://app.example.com
~~~

The four URLs above have different origins. Meanwhile, under modern SameSite policies, a **site** is typically a **schemeful site**—the scheme plus the registrable domain based on the Public Suffix List. Two HTTPS subdomains of the same registrable domain can be same-site yet cross-origin.

| URL Pair | Same-origin? | Same-site? | Main Consequence |
|---|---|---|---|
| `https://app.example.com` and itself | Yes | Yes | Same-origin JS can access the same DOM under SOP |
| `https://app.example.com` and `https://api.example.com` | No | Usually yes | Cross-origin fetch requires CORS; cookies still require matching Domain/Path |
| `https://app.example.com` and `https://widget.vendor.example` | No | No | SOP restricts the iframe; SameSite/third-party cookies matter |
| `http://app.example.com` and `https://app.example.com` | No | Different under schemeful site | HTTPS/Secure/SameSite can change behavior |
| `https://app.example.com` and `https://app.example.com:8443` | No | Yes | Port affects origin, not the registrable site |

A **host-only** cookie for `app.example.com` is not automatically sent to `api.example.com` even if the two hosts are same-site; `Domain`, `Path`, `Secure`, expiration, and browser policy must all be satisfied.

### 2.2. Different Communication and Loading Paths

| Mechanism | Navigation? | Can parent JS read partner DOM/response? | Key Conditions |
|---|---|---|---|
| `<iframe src="...">` | Creates a child browsing context | No if cross-origin, except via permitted channels | Parent `frame-src`, child `frame-ancestors`, sandbox, cookies |
| `window.open(url)` | Opens a new browsing context | Restricted by SOP if cross-origin | Popup blocker, opener/noopener, COOP, OAuth |
| `<script src="...">` | No | Script runs with **embedding page** privileges | CSP `script-src`, SRI, vendor trust |
| `<img src="...">` | No | Cannot read arbitrary bytes just because image renders | `img-src`, CORS when processing canvas, referrer |
| `<link rel="stylesheet">` | No | CSS can affect layout and resource requests | `style-src`, URLs inside CSS, SRI/CORS when used |
| `fetch("https://other/...")` | No | Limited by CORS/response tainting | `connect-src`, CORS, credentials |
| HTML `<form action="...">` | Can navigate tab/frame | Does not require CORS for submit navigation | `form-action`, target CSRF protection, SameSite |
| Browser top-level `302 Location` | Yes | Does not require CORS for navigation | Redirect allowlist, protocol tokens |
| Backend webhook POST | Does not go through browser | Browser CORS does not apply | HMAC/signature, replay/idempotency, network trust |

### 2.3. Same-Origin Policy Does Not Replace Authorization

SOP prevents scripts from one origin from directly reading DOM, cookies, or responses of another origin in many contexts. It **does not prove the user is authorized to view a file or project**. If a widget calls the Spring endpoint `GET /api/projects/99`, the backend must still verify the principal, tenant, and resource ACL; you must not rely on "a cross-origin iframe cannot read it" as the sole defense.

An embed URL can be copied or shared; **`frame-ancestors` only restricts which pages the browser may render it inside**, and neither grants nor revokes server-side API permissions.

## 3. Threat Model: Clickjacking, Spoofed Messages, Malicious Scripts, and Data Leaks

### 3.1. Attack Targets

| Threat | How It Happens | Primary Defenses |
|---|---|---|
| **Clickjacking/UI redressing** | Attacker embeds an iframe in a decoy page and overlays/hides buttons | `frame-ancestors`, XFO, action confirmation UX |
| **Data leak in embedded page** | Unchecked URL IDs/secrets without ACLs or shared caching | Authentication + object-level authorization, `no-store` |
| **Cross-origin message spoofing** | Another site sends spoofed `postMessage` commands | Validate `event.origin`/`source`, schema, nonce/correlation |
| **Popup tabnabbing** | Opened page changes the opener's location | `rel=noopener`, opener policy, COOP when appropriate |
| **OAuth popup response injection** | Spoofed popup reports login success or injects attacker code/token | State/nonce/PKCE, trusted callback, message verification |
| **Third-party cookie breakage** | Browser refuses to send RP/IdP cookies inside an iframe | Architecture choice, Storage Access/partitioning, never disable auth |
| **CSRF from embedded context** | Browser automatically attaches credentials on unsafe POST if cookie policy allows | Spring CSRF token, method semantics, authorization |
| **Third-party script compromise** | Compromised CDN/vendor update injects malicious JS into app origin | Minimize vendors, version pinning, CSP/SRI, monitoring |
| **SRI bypass via dynamic loader** | Pinned script loads additional unpinned code dynamically | Strict CSP, dependency auditing, do not rely on SRI alone |
| **XSS in embedded content** | User-uploaded content executes under RP origin | Origin isolation, sandbox, CSP, sanitization |
| **Overly permissive CORS** | API lets external origins read credentialed responses | Exact allowlist, credentials policy, auth/ACL |
| **COOP breaking popup channels** | Browsing context group severs the opener reference | Test COOP and design popup flow/fallback |
| **COEP blocking widgets** | Cross-origin resource lacks CORS/CORP opt-in | Assess isolation need and vendor support |
| **Information leak via Referer** | URL containing tokens/PII leaks to third-party assets | `Referrer-Policy`, token hygiene, never put secrets in URLs |
| **Spoofed webhook** | Attacker POSTs fake "payment success" to backend | Signature + timestamp + replay prevention + idempotency |
| **External asset outage** | CDN/IdP/widget fails or stalls | Timeouts, graceful fallback, vendor health monitoring |

### 3.2. Clickjacking in Detail

An attacker builds a page:

~~~html
<div class="decoy">Click to claim your prize</div>
<iframe
  src="https://app.example.com/account/delete"
  class="transparent-overlay"></iframe>
~~~

CSS can position a transparent iframe directly over the decoy so the user **believes they are clicking something else**. If the page can be framed, the user is authenticated, and the dangerous action can be triggered by a click, this is UI redressing.

**CSRF tokens do not solve all clickjacking**: the victim can interact with a genuine RP page inside the iframe, and that page legitimately carries a valid CSRF token. Therefore, you need framing policies on **sensitive page responses**, along with action confirmations and reauthentication/MFA where appropriate.

### 3.3. When Your Application Embeds Third-Party Content

When the RP is the **parent** embedding a widget, the risks differ: the widget might display deceptive UI, receive data via `postMessage`, load resources from other origins, abuse capabilities granted via `allow`, or link out to phishing sites. Apply sandboxing, minimize capabilities, allowlist provider origins, and keep secrets out of URLs and widgets.

### 3.4. Layers Must Not Be Substituted for Each Other

- `frame-ancestors` restricts **who may embed this page**.
- `frame-src` restricts **which pages this page may embed**.
- `sandbox` restricts the capabilities of a child browsing context.
- SOP restricts cross-origin JavaScript access.
- CORS governs whether JavaScript may read a cross-origin response under policy.
- Spring Security CSRF protects unsafe browser requests.
- Authentication/authorization verifies the caller and the object.
- SRI verifies the downloaded bytes of **a pinned subresource**, not the business logic behavior of legitimate JS.
- COOP/COEP/CORP handle isolation and resource-loading policies, not CSP, cookie, or token validation.

## 4. CSP `frame-ancestors` and `frame-src`: Inbound vs. Outbound

### 4.1. Inbound: Who Is Allowed to Embed the RP's Document?

Response of the **document being embedded**:

~~~http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors 'none'; default-src 'self'; object-src 'none'
~~~

`frame-ancestors 'none'` instructs the browser not to allow **any ancestor** to place this document inside a frame. This is the right choice for account pages, admin dashboards, transfer pages, or any screen that does not need embedding.

An app that permits framing only within its own origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'; default-src 'self'; object-src 'none'
~~~

A **dedicated page** embedded by a partner:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://partner.example.net; default-src 'self'; object-src 'none'
~~~

**Important notes:**

- `frame-ancestors` must be delivered in the **HTTP CSP response header** of the embedded document. Do not expect a `<meta http-equiv="Content-Security-Policy">` tag setting `frame-ancestors` to have the same effect.
- `frame-ancestors` does not automatically fall back to `default-src`; it must be declared explicitly.
- Browsers check the **entire ancestor chain**, not just the immediate parent. A partner page embedded inside an attacker's frame will be blocked if the attacker is not allowed.
- Exact origins include scheme/host/port; wildcards like `https:` or `*` are overly permissive and not a safe partner allowlist.
- `frame-ancestors` **does not authenticate** the partner and does not grant permission to read data inside the RP page.

### 4.2. Outbound: Which Origins May the Parent Load in an Iframe?

Response of the **RP parent page**:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://widget.vendor.example; object-src 'none'
~~~

`frame-src` restricts the iframe destinations created by the **parent document**. It **does not allow the widget/vendor to embed the RP parent in return**. The widget itself can still send `frame-ancestors` to restrict who may embed the widget.

### 4.3. Independent Verification Pair

Suppose `app.example.com` embeds `widget.vendor.example`:

~~~text
Parent app:
  CSP frame-src https://widget.vendor.example
  -> allows creating an iframe pointing to the widget

Child widget:
  CSP frame-ancestors https://app.example.com
  -> allows the parent app to display the widget

If either policy blocks -> the iframe does not render
even if the other side allows it.
~~~

When your application is embedded into a partner portal, the direction flips: **the partner is the parent**, and the Spring app is the child. Your Spring response's `frame-ancestors` is what needs configuring.

### 4.4. `frame-src`, `child-src`, and `default-src`

In modern CSP, `frame-src` is the dedicated directive for iframe sources. When absent, browsers have fallback rules to `child-src` and `default-src` depending on the CSP level; avoid relying on ambiguous fallbacks. Declare `frame-src` explicitly whenever a page actively embeds partners.

`connect-src` restricts fetch/XHR/WebSocket, `script-src` restricts scripts, `img-src` restricts images, `font-src` restricts fonts, `form-action` restricts form submission destinations, and `frame-ancestors` restricts ancestors. **Do not use one directive to substitute for another.**

## 5. X-Frame-Options and CSP: Two Anti-Clickjacking Mechanisms

### 5.1. Useful `X-Frame-Options` Values

`X-Frame-Options` (XFO) is a response header with common modes:

~~~http
X-Frame-Options: DENY
~~~

~~~http
X-Frame-Options: SAMEORIGIN
~~~

- **`DENY`**: prevents the document from being rendered in any frame.
- **`SAMEORIGIN`**: allows framing by the same origin according to browser behavior; does not allow embedding from a cross-origin partner.
- **`ALLOW-FROM`** is obsolete and not consistently supported in modern browsers; **do not** use it to maintain a partner allowlist.

CSP `frame-ancestors` provides a far more flexible origin allowlist. When a browser supports and enforces CSP `frame-ancestors`, modern specifications dictate that it **takes precedence over XFO**; however, older browsers or specialized setups may behave differently. You should therefore avoid emitting two **conflicting** headers and hoping every browser picks the same one.

### 5.2. Spring Security Defaults and Route Exceptions

Spring Security Servlet sends `X-Frame-Options: DENY` by default via its security response headers, so a dashboard that must not be embedded is protected even before CSP is configured. This is a **useful protective default**; change it only when the product genuinely requires embedding.

**Avoid:**

~~~java
// Every page (including /account, /admin) loses XFO:
http.headers(headers ->
    headers.frameOptions(frame -> frame.disable()));
~~~

This snippet alone creates no replacement CSP and can open the entire application to clickjacking.

**Recommended:** apply a tailored policy only to routes that require embedding, while protecting all remaining pages with `frame-ancestors 'none'` / XFO `DENY`.

### 5.3. Intent-to-Header Matrix

| Intent | Document CSP | Corresponding XFO | Notes |
|---|---|---|---|
| Forbid all embedding | `frame-ancestors 'none'` | `DENY` | Good default for sensitive pages |
| Self-embedding same origin only | `frame-ancestors 'self'` | `SAMEORIGIN` | Does not automatically allow cross-origin subdomains |
| Allow a specific partner origin | `frame-ancestors 'self' https://partner.example.net` | **Do not emit XFO blocking the partner** on this route | Apply only to dedicated URLs; evaluate legacy browser support |
| Public page requiring no auth yet still unframeable | `frame-ancestors 'none'` | `DENY` | Public does not mean frameable |
| Vendor widget embedded inside your app | `frame-ancestors` is on the **vendor response** | XFO belongs to vendor | Parent Spring app only controls outbound `frame-src` |

### 5.4. Be Careful When Routes Serve Both HTML and JSON

An API `/embed/report.json` returning JSON likely needs no framing, yet it still requires proper authentication/authorization, an accurate content type, and `nosniff`. Do not "fix clickjacking" by making APIs public or accepting all origins. Only HTML routes intentionally designed for embedding should receive a partner-allowing framing policy.

## 6. Designing Secure Partner-Embedded Pages

Suppose portal `https://partner.example.net` needs to display report `https://app.example.com/embed/report/42`.

### 6.1. Separate Embed Routes and Capabilities from Core Business Pages

~~~text
Main app:
  GET /account
  GET /admin
  GET /reports/42
  -> framing denied, includes sensitive nav/actions

Embed page:
  GET /embed/report/42
  -> minimal read-only UI
  -> explicit parent origin allowlist
  -> still checks read permission for report 42
~~~

Do not reuse HTML containing delete/admin buttons for an embed page just because "the partner needs to view a table." If embedding genuinely needs no state mutations, intentionally design it as **read-only** and omit mutating controls.

### 6.2. CSP on the `/embed/report/42` Response

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'self'; script-src 'self'; frame-ancestors 'self' https://partner.example.net; object-src 'none'; base-uri 'self'; form-action 'self'
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
~~~

Verify that the response has **no conflicting XFO DENY** when targeting a cross-origin partner and consider any legacy browser support requirements. `form-action 'self'` prevents arbitrary form submissions to the partner; `script-src 'self'` avoids external scripts unless required.

### 6.3. Framing Allowlists Do Not Replace User Authorization

CSP `frame-ancestors https://partner.example.net` only governs browser rendering; it **does not** prove the iframe request belongs to an authorized user. If the URL contains Alice's report ID, Bob knowing that URL must still be denied without an ACL match.

Common patterns:

- User is logged into the RP in a **top-level context**, and the iframe points to the RP: verify whether cookies are actually sent in a third-party context.
- A backend-issued **embed token/capability** created after authorization: scoped to tenant, report ID, audience/origin as needed, TTL, read-only permission, and revocable. Never rely on a guessable ID or an infinitely lived token in a URL.
- A backend-to-backend integration exchanging a scoped token for an RP viewing session: avoid embedding client secrets in HTML or `iframe src`.

In every model, **the RP backend must authorize access to report 42**; `Origin`, `Referer`, and CSP must never be used as the sole proof of principal identity.

### 6.4. Tokens in Iframe URLs Can Leak

~~~html
<!-- Unsafe if token is long-lived or overly broad -->
<iframe src="https://app.example.com/embed/report/42?token=LONG_LIVED_SECRET">
</iframe>
~~~

Tokens in URLs can appear in browser history, proxy logs, server logs, analytics, screenshots, and support tickets. If a URL capability must be used due to cross-origin communication constraints, it should be **short-lived, least-privilege, bound to the exact resource/version, HTTPS-only, uncached**, and intentionally managed/revoked. Where browser context allows, consider a server-side token exchange into a scoped cookie; never assume third-party cookies always work.

### 6.5. Prevent Cross-User / Cross-Tenant Cache Leaks

Embedded pages often display sensitive data. `Cache-Control: no-store` is a helpful default when access permissions can change frequently. If using a CDN or edge cache, key caches strictly by principal/tenant authorization and avoid public caching that could serve one user's report to another.

### 6.6. Send Minimal Data Back to the Parent

If the partner needs the iframe's height for resizing, `postMessage` can send just the **height** or benign status info. Do not send the entire report JSON, CSRF tokens, session IDs, or access tokens to the parent unless explicitly contracted and separately authorized.

A parent allowed to frame an iframe is not automatically authorized to read all iframe contents via JavaScript.

## 7. Iframe `sandbox`, `allow`, and `referrerpolicy`

### 7.1. Sandboxing Restricts Content Capabilities

Example of a parent embedding a widget that only needs to render and communicate via messages:

~~~html
<iframe
  id="partnerWidget"
  src="https://widget.vendor.example/panel"
  title="Partner dashboard"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  loading="lazy">
</iframe>
~~~

When `sandbox` is enabled, the browser restricts the child browsing context. Add only the `allow-*` tokens **proven necessary by business requirements**. `sandbox="allow-scripts"` lets scripts run without granting same-origin access; sandboxing may assign an **opaque origin**, affecting cookies, storage, and `postMessage` origin behavior depending on granted tokens.

### 7.2. The Danger of `allow-scripts` + `allow-same-origin`

If an iframe contains **untrusted content on the same origin as the parent**, combining:

~~~html
<!-- Avoid for untrusted same-origin content -->
<iframe
  src="/untrusted-page"
  sandbox="allow-scripts allow-same-origin">
</iframe>
~~~

can undermine the sandbox: a same-origin script inside the iframe may be able to modify the parent element's `sandbox` attribute and navigate/reload in certain circumstances. **Do not use this combination as a trust isolation boundary** for user-generated HTML sharing the RP's origin. Isolate untrusted content onto a **dedicated origin** and enforce server-side restrictions.

For a cross-origin vendor iframe, enabling both `allow-scripts` and `allow-same-origin` does not make it same-origin with the parent, though it does grant greater capabilities to the vendor origin. Enable them only if cookies/storage/functionality truly require them and the provider has been reviewed.

### 7.3. Sandbox Tokens to Evaluate

| Token / Attribute | What Capability It Grants | Considerations |
|---|---|---|
| Empty `sandbox` | Maximum restrictions on capabilities | Static widget needing no scripts, forms, or navigation |
| `allow-scripts` | Allows scripts inside child | Interactive widget; origin restrictions still apply |
| `allow-forms` | Allows form submission from child | Payment/login flows needing submit; verify CSRF on target |
| `allow-same-origin` | Retains real origin instead of opaque origin | Only when storage/cookies are needed and content is sufficiently trusted |
| `allow-popups` | Allows opening popups | Payment/OAuth UI needing popups; popup policies still apply |
| `allow-popups-to-escape-sandbox` | Opened popups do not inherit sandbox restrictions | May be needed for external logins; weigh risks carefully |
| `allow-top-navigation-by-user-activation` | Child can navigate top-level page on user gesture | Only when UX demands it and child is trusted |
| `allow-downloads` | Allows downloads from sandboxed frame | Only when genuinely required |
| `allow="camera; microphone"` | Permissions Policy delegation for specific features | Scope to specific origin/provider with least privilege |

Not all tokens behave identically across every browser. An iframe's `allow` attribute and the document's `Permissions-Policy` response header **work together**—`allow` cannot grant a capability blocked by top-level policy or browser/user permissions.

### 7.4. Iframe `title` and Accessibility Also Matter Operationally

Provide a meaningful `title`, never create invisible overlays that hide which vendor a user is interacting with, and display provider branding where appropriate. `loading="lazy"` reduces loading overhead but is not a security boundary.

### 7.5. `Referrer-Policy` Limits URL Data Sent to Vendors

When an RP page URL query contains campaign IDs, document IDs, or temporary tokens, loading third-party iframes/scripts/images can send a `Referer` header under policy. Using `referrerpolicy="no-referrer"` on the iframe or responding with `Referrer-Policy: strict-origin-when-cross-origin` / `no-referrer` helps prevent URL leakage.

**Never treat Referrer-Policy as the sole protection for secrets**: avoid placing long-lived access, session, or refresh tokens in URLs in the first place.

## 8. `postMessage`: Two-Way Validated Communication Channel

### 8.1. Why `postMessage` Is Needed

SOP prevents a parent from directly reading a cross-origin `iframe.contentWindow.document`. Sometimes, however, the parent only needs to ask a widget "are you ready?" or receive its height for resizing. `window.postMessage` enables controlled messaging between browsing contexts.

**Risk:** Any window permitted to reach your window through browser rules can attempt to send a message. If your handler trusts arbitrary `event.data` or checks `event.origin.includes("vendor.example")`, an attacker can spoof the source or register a lookalike domain.

### 8.2. Parent Sending Messages with Exact `targetOrigin`

~~~html
<iframe
  id="reportWidget"
  src="https://widget.vendor.example/report"
  title="Vendor report">
</iframe>
~~~

~~~javascript
const childOrigin = "https://widget.vendor.example";
const frame = document.getElementById("reportWidget");
const requestId = crypto.randomUUID();

frame.addEventListener("load", () => {
  frame.contentWindow?.postMessage({
    version: 1,
    type: "INIT",
    requestId
  }, childOrigin);  // Never use "*" when target origin is known.
});

window.addEventListener("message", (event) => {
  if (event.origin !== childOrigin) return;
  if (event.source !== frame.contentWindow) return;

  const msg = event.data;
  if (!msg || typeof msg !== "object") return;
  if (msg.version !== 1 || msg.type !== "RESIZE") return;
  if (msg.requestId !== requestId) return;

  // Enforce strict shape/range: never pass into innerHTML.
  if (!Number.isSafeInteger(msg.height)) return;
  if (msg.height < 120 || msg.height > 1200) return;

  frame.style.height = `${msg.height}px`;
});
~~~

This example handles **resize only**, never accepting HTML, JavaScript, tokens, or arbitrary URLs. `event.origin` must match the allowlisted origin **by strict equality** (including scheme, host, and port); `event.source` must match the exact active iframe window. `requestId` correlates a single initialization round-trip and should not be treated as an authorization secret.

### 8.3. Child Verifying the Parent's Origin

Widget-side code (managed by the vendor, illustrating the child-side contract):

~~~javascript
const allowedParent = "https://app.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedParent) return;
  if (event.source !== window.parent) return;

  const msg = event.data;
  if (!msg || typeof msg !== "object") return;
  if (msg.version !== 1 || msg.type !== "INIT") return;
  if (typeof msg.requestId !== "string") return;
  if (msg.requestId.length > 128) return;

  const boundedHeight = Math.min(
    1200, Math.max(120, document.documentElement.scrollHeight)
  );

  window.parent.postMessage({
    version: 1,
    type: "RESIZE",
    requestId: msg.requestId,
    height: boundedHeight
  }, allowedParent);
});
~~~

Remember: `event.source` only ties the message to a window—it **does not prove the user is authenticated** or authorized on the report. State-changing operations must still go through backend authorization/CSRF or a separate capability protocol.

### 8.4. Message Handler Checklist

- Explicitly define allowed origins by **scheme, hostname, and port**; never use substrings, naive suffixes, or `*`.
- On receipt, verify both `event.origin` and `event.source` match the expected frame/popup.
- Treat every message as **untrusted input**: validate type, version, schema, and length, allowlist actions, and avoid merges vulnerable to prototype pollution.
- Verify correlation/nonce/transaction IDs in multi-session or multi-request contracts; include timeouts and listener cleanup.
- Never pass uncontrolled message data into `innerHTML`, `eval`, or dynamic script/URL sinks.
- Never post session IDs, CSRF tokens, access/refresh tokens, or private report contents without a reviewed threat model and authorized channel.
- If a sandbox produces an opaque origin, `event.origin` can be `"null"`; never blindly trust `"null"` origins. Design protocols with explicit origin isolation—either avoid opaque sandboxing for trusted widgets or use a bounded capability mechanism.
- If a frame navigates to a different origin, re-send messages only after verifying the new origin/session; do not retain a window reference and trust whatever content replaces it.
- Detach listeners when components unmount or popups close to avoid stale handlers.

## 9. `SameSite` and Cookies Inside Embedded Pages

### 9.1. A Cross-Site Iframe Is Not Top-Level Navigation

Suppose a browser views `https://partner.example.net`, which contains an iframe pointing to `https://app.example.com/embed/report/42`. From the RP's cookie perspective, the iframe request is an **embedded cross-site** context, not top-level navigation.

| RP Cookie | Cross-site iframe request | Cross-site top-level GET navigation | Notes |
|---|---|---|---|
| `SameSite=Strict` | Usually not sent | Usually not sent when arriving from another site | Can drop sessions on iframe and deep-link flows |
| `SameSite=Lax` | Usually not sent | Can be sent on safe GETs | Suits many OAuth GET callbacks, not cross-site iframe cookies |
| `SameSite=None; Secure` | Can be sent if browser permits | Can be sent | Still blocked by third-party cookie blocking policies |
| `Partitioned` cookie (CHIPS) where supported | May store per top-level site partition | Depends on partition design | Not equivalent to a shared cross-site SSO session |

Never say "we enabled `SameSite=None` so the iframe will definitely stay logged in." Browsers can still block or partition third-party cookies depending on privacy settings and vendor defaults.

### 9.2. Cookie Attributes Are Not Authorization

Setting `SameSite=None; Secure; HttpOnly` only governs **when the browser may send the cookie**. The backend must still authenticate the session and verify the user is allowed to read the report inside the iframe. When the browser withholds the RP cookie, **never** disable authentication "to make the widget work."

### 9.3. Third-Party Cookie Partitioning and CHIPS

Cookies with the `Partitioned` attribute in supporting browsers are keyed by **top-level site partition**, allowing an embedded service iframe to maintain separate state per embedding site. However:

- Support and exact behavior vary across browsers and versions.
- A cookie partitioned under parent A is not automatically shared with parent B.
- Never treat a partitioned cookie as a global SSO session.
- `Secure` is a mandatory requirement for `Partitioned` cookies in browsers.
- Perform normal CSRF and authorization checks on requests carrying partitioned cookies.
- If using Spring Session, verify serializer/`Set-Cookie` support for the required attributes on your exact version.

### 9.4. Storage Access API Is Not a Security Bypass

Some browsers offer the **Storage Access API** so embedded content can request access to unpartitioned cookies/storage under restricted conditions (typically requiring user interaction and browser approval). Permission is not guaranteed, and it never bypasses `SameSite` rules or server authorization.

Avoid building an architecture that "only works when third-party cookies are enabled" without a top-level navigation fallback or an appropriate embed-token / server-side authorization model.

### 9.5. OAuth/OIDC and Silent SSO Inside Iframes

An IdP session cookie might work when the IdP is visited at **top level**, yet be blocked inside a **hidden silent-login iframe**. That does not mean `state`/`nonce`/PKCE is broken. Do not fix it by removing protocol validation; instead, consider **Authorization Code + PKCE via top-level redirect**, a BFF/session architecture, or an IdP-supported flow compatible with privacy constraints.

## 10. Popups, `window.opener`, and Reverse Tabnabbing

### 10.1. A Popup Is a New Browsing Context, Not Automatically Trusted

When a page uses `window.open` or `<a target="_blank">`, the browser opens a new window or tab. If that opened page retains a `window.opener` reference, it may retain limited interaction capabilities with the opener even while **SOP blocks cross-origin DOM reads**. A classic threat is **reverse tabnabbing**, where an untrusted opened page redirects the opener to a phishing site.

For external informational links:

~~~html
<a href="https://help.vendor.example"
   target="_blank"
   rel="noopener noreferrer">
  Open vendor documentation
</a>
~~~

`noopener` severs the opener relationship; `noreferrer` additionally suppresses the `Referer` header and typically implies `noopener`. Modern browsers default to implicit `noopener` on many `target="_blank"` links, but declaring it explicitly improves code clarity during review.

JavaScript:

~~~javascript
// External popup that does not need to talk back to the parent:
window.open(
  "https://help.vendor.example",
  "_blank",
  "noopener,noreferrer"
);
~~~

If `window.open` runs directly inside a valid user gesture, browsers generally allow it; popups triggered asynchronously outside user activation are commonly blocked.

### 10.2. Why "Adding `noopener` to Every Popup" Can Break SSO

Some OAuth/OIDC popup flows rely on:

~~~text
Parent RP/SPA
   -> window.open(authorization URL)
   -> IdP login inside popup
   -> popup callback back to RP origin
   -> callback posts completion message to parent
~~~

For the popup callback to call `window.opener.postMessage(...)`, **`window.opener` must exist**. With `noopener`, `window.opener` is `null` and the return channel disappears. Conversely, omitting `noopener` unconditionally leaves an opener reference active while the popup visits the IdP and intermediate origins.

**Safer choice:** prefer **top-level redirects** whenever product UX permits; if a popup is mandatory, use a controlled handshake, minimal notification payloads, strict origin checks, and verified COOP/browser behavior. Never use popups as an excuse to drop OAuth `state`, `nonce`, or PKCE.

### 10.3. COOP Can Sever `window.opener`

The **Cross-Origin-Opener-Policy (COOP)** response header places top-level documents into isolated browsing context groups.

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

COOP `same-origin` strengthens isolation across cross-origin documents, but can **sever `window.opener`** when a popup navigates to an external IdP. Choosing the right policy depends on browser versions, both opener and popup COOP headers, and whether cross-origin isolation is actually needed.

Values such as `same-origin-allow-popups` exist for certain popup patterns, yet **you must not assume it guarantees OAuth popups work across every browser and IdP**. Test the full lifecycle—RP opens popup -> IdP -> RP callback -> message -> popup closes—under real header policies.

### 10.4. Popups Do Not Grant Cross-Origin Data Access

Suppose the parent is on `app.example.com` and the popup is on `login.identity.example`. Opening the popup gives the parent zero right to read the IdP's DOM or cookies. Polling `popup.location.href` cross-origin throws `SecurityError`; never swallow exceptions and skip validation to work around it.

Only after the popup **navigates back to a callback on the RP's own origin** can the same-origin callback execute under SOP—and that callback must still verify server-side OAuth `state`/`nonce`/PKCE before declaring login successful.

## 11. OAuth/OIDC via Popup: Separating Responsibilities Across Parent, Callback, and IdP

### 11.1. Recommended Secure Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant P as Parent RP page
    participant W as Login popup
    participant IDP as OIDC provider
    participant BFF as Spring OAuth2 Login RP

    U->>P: Click Login
    P->>W: window.open(RP start-login URL)
    W->>BFF: GET /oauth2/authorization/corporate
    BFF->>BFF: Generate state, nonce, PKCE as configured
    BFF-->>W: 302 IdP authorize URL
    W->>IDP: Login/MFA/consent
    IDP-->>W: Redirect code+state to RP callback
    W->>BFF: GET /login/oauth2/code/corporate?code=...&state=...
    BFF->>BFF: Match expected request, exchange code, validate ID token
    BFF-->>W: Set/update RP session; redirect to RP popup-complete page
    W->>P: postMessage LOGIN_COMPLETE, send no raw tokens
    P->>BFF: GET /api/me to verify new session
    BFF-->>P: Authorized user summary
~~~

**Key point:** The popup callback **must never treat a query `code` alone as proof of login**; Spring/BFF validates state, PKCE, nonce, issuer, audience, and signature first. The parent receives only a **notification** and must re-query the server to verify the active session.

### 11.2. Completion Callback Sending Minimal Notification

Assuming the server has completed token validation, established the session, and redirected to a **same-origin page** such as `/auth/popup-complete`, script on that page can run:

~~~javascript
// Runs only on https://app.example.com/auth/popup-complete,
// after the RP server has verified and committed the session.
const parentOrigin = "https://app.example.com";

if (window.opener && !window.opener.closed) {
  window.opener.postMessage({
    type: "LOGIN_COMPLETE",
    version: 1
  }, parentOrigin);
}

window.close();
~~~

Never forward `code`, ID tokens, access tokens, refresh tokens, CSRF tokens, or session IDs to the parent via `postMessage`.

Parent:

~~~javascript
let loginPopup = null;

document.getElementById("loginButton")
  .addEventListener("click", () => {
    loginPopup = window.open(
      "/oauth2/authorization/corporate",
      "corporate-login",
      "width=520,height=660"
    );
    if (!loginPopup) {
      // Popup blocked: fall back to top-level redirect for UX.
      window.location.assign("/oauth2/authorization/corporate");
    }
  });

window.addEventListener("message", async (event) => {
  if (event.origin !== window.location.origin) return;
  if (event.source !== loginPopup) return;

  const msg = event.data;
  if (!msg || msg.version !== 1 ||
      msg.type !== "LOGIN_COMPLETE") return;

  // Treat the message strictly as a signal; the backend decides auth state.
  const response = await fetch("/api/me", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (response.ok) {
    // Update UI based on authorized JSON response.
    window.location.reload();
  }
});
~~~

This is an **illustrative pattern**, not a complete production OAuth popup adapter. Production code should add parent-held **transaction correlation**, listener/reference cleanup on cancellation, popup-close and timeout handling, asynchronous session fetch race handling, and checks for COOP severing `opener`.

### 11.3. Same-Origin Messages Still Need Transaction Checks

Checking `event.origin === location.origin` blocks external sites, but if another tab or window on the same origin posts a message, checking origin alone is insufficient. Check `event.source === loginPopup` and bind a **transaction ID or session state** when multiple login attempts or tabs may run concurrently.

Never treat "the message reported success" as proof that the application is authenticated; always call `/api/me` or an authenticated status endpoint, since messages can arrive late or after a session changes.

### 11.4. Browser Session Cookies in Popups

Because a popup acts as a top-level browsing context during IdP login, IdP cookies may behave differently than in **iframe silent SSO**. Once redirected back to the RP callback, RP cookies must still have proper `Domain`, `Path`, `Secure`, and `SameSite` attributes; test session persistence and session fixation rotation.

If popup and parent share the same browser cookie jar, setting the session cookie in the callback updates the parent's session too. Still, never assume every browser profile or partitioning mode behaves identically—verify with browser E2E tests.

### 11.5. Popup Blockers and Fallbacks

`window.open` generally must execute synchronously inside a user-gesture handler; calling `await fetch(...)` beforehand often causes the browser to block the popup. Opening a window synchronously during user activation and navigating it afterward works in some flows, but never turn an attacker-supplied URL into the popup destination.

When popups are blocked or COOP severs `opener`, provide a **top-level redirect fallback**; avoid weakening CSP or COOP broadly without analyzing the trust boundary.

## 12. Third-Party Resources: Scripts, Styles, Fonts, Images, and WebSockets

### 12.1. Capability Matrix by Resource Type

| Resource | Relevant CSP Directive(s) | Key Risks |
|---|---|---|
| External `<script src>` | `script-src`/`script-src-elem` | Runs with RP origin privileges; supply-chain/XSS |
| External stylesheet | `style-src`/`style-src-elem` | CSS injection, UI manipulation, outbound asset requests |
| External font | `font-src` | Unwanted network fetches, availability, privacy |
| External image | `img-src` | Tracking pixels, `Referer`/URL leakage |
| AJAX/fetch/WebSocket | `connect-src` | Exfiltration to attacker endpoints, CORS on reads |
| External iframe | `frame-src` | UI deception, cookies, sandbox/postMessage surface |
| External form destination | `form-action` | Submitting forms/PII to unapproved sites |
| Worker/service worker | `worker-src`, scope/origin policy | Malicious background workers, long-lived persistence |
| Plugin/object content | `object-src` | Legacy active content; should be `'none'` |
| Base URL modification | `base-uri` | Alters relative URL resolution; usually `'self'` or `'none'` |

**A `script-src` allowlist entry for a vendor origin authorizes vendor code to execute inside the RP origin**—not merely to download a harmless static file.

### 12.2. What Third-Party JavaScript Can Do

A script loaded via:

~~~html
<script src="https://cdn.vendor.example/analytics.js" defer></script>
~~~

once executed by the browser, can:

- Read and modify any DOM accessible to the RP page;
- Read CSRF tokens embedded in HTML/JS state or displayed data;
- Send same-origin requests carrying the user's session cookies (even though JS cannot read `HttpOnly` cookies);
- Exfiltrate data to domains allowed by CSP `connect-src` or resource directives;
- Create iframes/popups or rewrite links and UI within CSP/Trusted Types/DOM policies;
- Affect tracking and user privacy.

**Therefore, never assume an external script is safe merely because it comes over HTTPS from a CDN.** HTTPS secures transport and authenticates the host, not the future integrity of vendor code.

### 12.3. Minimizing Vendor Privileges

- Integrate only vendors justified by business need and security review.
- Prefer a **cross-origin iframe** over running vendor scripts in the RP origin whenever functionality can be encapsulated.
- When scripts are unavoidable, pin exact versions, enforce CSP and SRI where compatible, and disallow silent auto-upgrades.
- Keep vendor scripts isolated from tokens, sessions, and authentication objects wherever possible.
- Constrain outbound destinations via `connect-src`, `form-action`, and `img-src`.
- Maintain a rapid kill switch for any vendor (feature flag, emergency CSP update, fallback).
- Monitor CSP violation reports, vendor releases, console errors, and availability, ensuring report endpoints do not log PII.

### 12.4. External Images Are Not Always "Just Images"

Images can act as tracking pixels whose requests leak `Referer` data. Untrusted SVGs or HTML served from the RP origin can execute active content if rendered in the wrong context or with permissive headers; never serve user uploads inline as HTML/SVG from the main app origin.

`X-Content-Type-Options: nosniff`, accurate `Content-Type`, and `Content-Disposition` provide defense-in-depth, not substitutes for content validation and origin isolation.

## 13. CSP for Pages Loading Third-Party Resources

### 13.1. Start from an Asset Inventory Before Writing Policy

Suppose an application genuinely uses:

- First-party scripts from `'self'`;
- One widget iframe from `https://widget.vendor.example`;
- Images from `'self'` and an approved image CDN;
- First-party APIs plus one analytics endpoint;
- No plugins/objects;
- No external form submissions.

**Illustrative** policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://images.vendor.example; font-src 'self'; connect-src 'self' https://metrics.vendor.example; frame-src https://widget.vendor.example; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'
~~~

This CSP protects the **RP parent page**; it does not allow widgets to embed the RP. For a **partner-embedded `/embed/**` route**, emit a separate CSP with its dedicated `frame-ancestors` allowlist.

### 13.2. Overly Broad CSP Allowlists Mask Real Vulnerabilities

**Avoid:**

~~~http
Content-Security-Policy: default-src * 'unsafe-inline' 'unsafe-eval'; frame-src *; connect-src *
~~~

This policy loses nearly all source control and weakens XSS and exfiltration defenses. `'unsafe-inline'` permits inline script execution in applicable contexts, while `'unsafe-eval'` enables dangerous eval-like operations.

An effective CSP must align with your actual frontend build and pass real browser verification—not merely exist as a header that "looks enabled."

### 13.3. Nonces and Hashes for Inline Scripts

When a page requires a controlled inline script, generate a **fresh cryptographic nonce per response** and emit the matching value in both the HTTP CSP header and the `<script>` tag:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-FRESH_RANDOM_VALUE'; object-src 'none'; base-uri 'self'
~~~

~~~html
<script nonce="FRESH_RANDOM_VALUE">
  // Reviewed code only; never interpolate unescaped user input here.
</script>
~~~

**Both placeholder values must be dynamically generated per response on the server, never hardcoded**, and never set to a static string in `application.yml`. Configure Servlet or Reactive CSP templating/header integration accordingly, and ensure HTML caching never serves mismatched headers and bodies.

### 13.4. Exact Hashes Differ from Dynamic Nonces

An immutable inline script can use a CSP `'sha256-...'` hash over its exact bytes. SRI uses hashes for **external subresource bytes**, whereas CSP hashes apply to inline scripts/styles with different semantics. Never ship placeholder hashes or ignore hash mismatches in production.

### 13.5. Observe in Report-Only Mode Before Enforcing

During rollout, you can temporarily deploy:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; frame-src https://widget.vendor.example
~~~

Report-Only reveals violations without immediately breaking features, but **never mistake Report-Only for enforcement**. Once stabilized, switch to enforcing `Content-Security-Policy`, apply `frame-ancestors` on protected responses, and continue monitoring.

CSP reports may contain URLs or source snippets holding sensitive data; lock down the collection endpoint and retention policy, and avoid forwarding user security reports to unapproved vendors.

## 14. Subresource Integrity (SRI), Version Pinning, and Limitations

### 14.1. SRI Verifies the Bytes of an External Asset

Example of a version-pinned script:

~~~html
<script
  src="https://cdn.vendor.example/v3/widget.min.js"
  integrity="sha384-BASE64_DIGEST_OF_THE_ACTUAL_FILE"
  crossorigin="anonymous"
  defer>
</script>
~~~

**`BASE64_DIGEST_OF_THE_ACTUAL_FILE` is strictly an illustrative placeholder**; replace it with the digest computed from the exact approved asset bytes. If CDN bytes change, the browser refuses execution due to the hash mismatch.

For cross-origin resources using SRI, ensure a **CORS-enabled fetch**—for instance `crossorigin="anonymous"` alongside an appropriate `Access-Control-Allow-Origin` header from the CDN. Otherwise, the browser blocks verification under CORS/integrity rules.

### 14.2. Generating Reproducible Digests

In a build environment with OpenSSL:

~~~bash
openssl dgst -sha384 -binary widget.min.js | openssl base64 -A
~~~

Prefix the Base64 output with `sha384-`, lock the asset version in your pipeline, and verify it in CI. Never point SRI at an unversioned auto-updating URL and expect integrity pins to "self-update."

### 14.3. SRI Does Not Solve the Entire Supply Chain

- SRI guarantees bytes match an **accepted digest**; it does not prove the approved code is free of vulnerabilities or malice.
- A pinned script can still make dynamic imports, `fetch` calls, or subresource requests; enforce CSP/network controls and audit dependencies.
- Third-party scripts run with RP DOM/API privileges; SRI **does not sandbox** code.
- When a vendor releases a new version, review the changes and recompute the digest—never strip SRI to fix breakage.
- Iframes follow a different isolation model; a `<script>` SRI tag does not cover arbitrary iframe navigations or redirects.
- If a vendor loads scripts via a tag manager, audit **both the tag manager and all dynamically loaded tags/scripts**; allowlisting one manager can pull in an entire chain of external scripts.

### 14.4. When to Move a Vendor Script into an Iframe

If a widget only renders a self-contained chart or form over a minimal `postMessage` API, a cross-origin iframe with `frame-src`, sandboxing, and proper cookie controls eliminates direct execution inside the RP origin. However, iframes also carry tradeoffs in UX, tracking, accessibility, CSP, third-party cookies, and permission prompts—it is an **architectural tradeoff**, not an automatic silver bullet.

## 15. CORS, CORP, COEP, and COOP: Four Distinct Policies

### 15.1. Boundary Matrix

| Mechanism | Where Set | Primary Purpose | Does Not Replace |
|---|---|---|---|
| **CORS** | Resource/API response & preflight | Allows cross-origin JS to read responses under policy | Authentication, CSRF, `frame-ancestors` |
| **CORP** (`Cross-Origin-Resource-Policy`) | Resource response | Restricts certain **no-cors** cross-origin/cross-site resource loads | CORS authorization, object-level ACLs |
| **COEP** (`Cross-Origin-Embedder-Policy`) | Document response | Requires embedded cross-origin resources to opt in via CORS/CORP or supported modes | CSP, CSRF, login/session |
| **COOP** (`Cross-Origin-Opener-Policy`) | Document response | Controls browsing context group and opener isolation | OAuth state, `postMessage` validation |
| **CSP `frame-src`** | Parent document response | Restricts iframe sources the parent loads | CORP/COEP, child `frame-ancestors` |
| **CSP `frame-ancestors`** | Child document response | Restricts origins permitted to frame the child | Authentication or widget script policies |

A single response may use several mechanisms together, provided you understand **which request types each header governs**.

### 15.2. CORS Governs Browser JS Response Reads, Not Authentication

Suppose an SPA at `https://app.example.com` calls:

~~~javascript
const result = await fetch("https://api.example.com/me", {
  credentials: "include"
});
~~~

The cross-origin API must return matching CORS headers before JavaScript may read the response. For credentialed requests, never pair wildcard `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`; allowlist exact trusted origins along with allowed methods, headers, and credentials.

**CORS does not block all cross-origin requests from being sent**: browsers can still dispatch simple requests, form posts, and navigations even when scripts cannot read the response. Hence CORS never replaces CSRF protection for cookie-authenticated APIs.

### 15.3. CORP Restricts Unwanted `no-cors` Embedding

For internal assets intended strictly for the same origin:

~~~http
Cross-Origin-Resource-Policy: same-origin
~~~

Assets shared across same-site subdomains may use `same-site`, while intentionally public assets may use `cross-origin` depending on the threat model. CORP is not an authorization signature and will not stop leaks if an endpoint publicly serves private content.

**Do not confuse CORP with CSP `frame-ancestors`**: CORP governs resource loading in cross-origin embedding contexts, whereas `frame-ancestors` controls **who may frame a document**.

### 15.4. COEP Can Break Third-Party Assets That Do Not Opt In

~~~http
Cross-Origin-Embedder-Policy: require-corp
~~~

COEP helps establish cross-origin isolation by requiring cross-origin subresources to explicitly opt in via CORS or CORP. Vendor scripts, images, and iframes lacking opt-in headers fail to load.

Applications needing features like `SharedArrayBuffer` in a cross-origin isolated context require matching COOP + COEP. However, **do not turn on COEP site-wide merely to score higher on a "security header scanner"** when widgets or CDNs do not support it.

Some browsers support `credentialless` COEP semantics; never assume it grants cookie access or fixes broken iframe logins.

### 15.5. COOP vs. OAuth Popups Involves Tradeoffs

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

can sever `window.opener` across cross-origin documents. Because SSO popups visit an external IdP origin, the opener channel may break. `same-origin-allow-popups` helps some popup flows, though behavior still depends on browser and provider policies—never treat it as a guaranteed "fix for OAuth popups."

If `crossOriginIsolated` is needed for compute/worker features, isolate those pages onto dedicated routes or origins rather than inadvertently breaking login across the entire RP.

### 15.6. Test Every Asset Before Enabling Cross-Origin Isolation

~~~text
RP Document:
  COOP: same-origin
  COEP: require-corp
Assets:
  CDN scripts: proper CORS/opt-in?
  Vendor images: CORP/CORS present?
  Partner iframes: compatible policies on both sides?
  OAuth popups: opener preserved or fallback working?
  WebSockets: connect-src and authorization verified?
~~~

When an asset is blocked, inspect Network/Console and response headers to pinpoint whether COEP, CORP, CORS, or CSP blocked it—never fix it with blanket `*` policies. Fixing missing vendor headers requires vendor coordination or re-hosting assets, since Spring Security filters alone cannot alter external CDN responses.

## 16. Spring Security Servlet: Default Deny with Route-Scoped Embed Exceptions

### 16.1. Two Explicit `SecurityFilterChain` Beans

Suppose a Spring MVC/Servlet app has:

- `/embed/**`: minimal read-only HTML pages embeddable only by partner `https://partner.example.net`, still requiring authentication and object ACLs.
- All other routes: forbid framing by any parent.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletEmbeddingSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain embeddedPage(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/embed/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .headers(headers -> headers
                // Suppress XFO DENY only on /embed/**.
                // CSP frame-ancestors enforces the parent allowlist.
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "frame-ancestors 'self' " +
                        "https://partner.example.net; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "form-action 'self'"
                    )
                )
            )
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserPages(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "frame-ancestors 'none'; " +
                        "object-src 'none'; " +
                        "base-uri 'self'"
                    )
                )
            )
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Conditions required for this example to hold:**

- These two chains represent an **illustrative design** and must not conflict with another `SecurityFilterChain` matching overlapping routes or orders.
- Only the **first matching chain** handles a request. `/embed/**` must be ordered ahead of the catch-all chain.
- Calling `frameOptions.disable()` inside the embed chain removes only the **XFO header writer on that route**—it **does not** disable CSP or Spring CSRF; CSP `frame-ancestors` enforces the parent allowlist there.
- Legacy browsers lacking `frame-ancestors` support will not receive an equivalent XFO fallback on `/embed/**`. Define a clear browser support contract rather than exposing embeds to unsupported browsers.
- `.authenticated()` confirms only an active session; controllers/services must still authorize `reportId` and tenant/ACL. Furthermore, `SameSite=Lax` session cookies may **not be sent** in cross-site iframes, so design an appropriate auth mechanism instead of disabling authentication.
- Per-route CSP directives may need exact asset/frame sources; never introduce wildcards simply because a font is missing.

### 16.2. Controller Serving Embed Pages Checked by ID and ACL

~~~java
import java.security.Principal;

import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@Controller
class ReportEmbedController {

    private final ReportAccessService reports;

    ReportEmbedController(ReportAccessService reports) {
        this.reports = reports;
    }

    @GetMapping("/embed/report/{id}")
    String report(@PathVariable String id,
                  Principal principal,
                  Model model) {

        // Service must verify principal has read permission for ID/tenant.
        ReportSummary safeSummary =
            reports.findAuthorizedSummary(principal, id);

        model.addAttribute("report", safeSummary);
        return "embed/report";
    }
}
~~~

`ReportAccessService` and `ReportSummary` are **application components you must implement**; the illustrative controller does not verify credentials or prove output escaping.

Templates must escape rendered output—never inject user-controlled HTML via `th:utext` or `innerHTML`. If the widget is read-only, render no edit/delete/admin forms.

### 16.3. Keep Configuration Simple When Embedding Is Not Needed

If no application pages need to be framed externally, avoid dual chains. Keep Spring Security's default XFO `DENY` alongside CSP `frame-ancestors 'none'` on HTML responses.

**Do not blindly switch to `SAMEORIGIN`** just because the RP embeds a **cross-origin** vendor widget inside an iframe. When the RP is the parent, inspect the RP's `frame-src` and the vendor's `frame-ancestors`—not the RP's XFO.

### 16.4. Framing Permission Does Not Imply CORS Permission

Allowing `https://partner.example.net` in `frame-ancestors` **does not grant** `Access-Control-Allow-Origin` for partner JavaScript to fetch `/api/reports/42`. If cross-origin API reads are needed, design CORS allowlists, authentication, CSRF/credential policies, and object-level ACLs **separately**.

### 16.5. Proxies or CDNs Can Override XFO and CSP

Spring may emit the intended CSP while Nginx or a CDN injects `X-Frame-Options: DENY` globally, or strips CSP and weakens `/embed/**`. Always inspect the **final HTTP response at the public URL**, not only Spring's internal controller response.

Whenever a policy changes, test `/account`, `/admin`, `/embed/report/42`, error responses, and redirects/login pages—not solely the happy path.

## 17. Spring WebFlux: `SecurityWebFilterChain` and Framing Policies

### 17.1. Reactive Equivalent

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
class ReactiveEmbeddingSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain embed(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/embed/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "frame-ancestors 'self' " +
                    "https://partner.example.net; " +
                    "object-src 'none'; " +
                    "base-uri 'self'"
                ))
            )
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                // Reactive default frame-options mode is DENY.
                .frameOptions(Customizer.withDefaults())
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "frame-ancestors 'none'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'"
                ))
            )
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

DSL signatures may vary slightly across **Spring Security versions**; compile and test against your project version and inspect wire-level headers—especially confirming XFO removal on `/embed/**`. Security intent: isolate `/embed/**` into its own reactive chain, forbid framing everywhere else, and keep CSRF enabled when using `WebSession` cookies.

### 17.2. `WebSession` and Cross-Site Iframes

WebFlux uses `WebSession`, typically via `CookieWebSessionIdResolver` or Spring Session. A default `SameSite=Lax` cookie normally will not travel inside a cross-site iframe as it does on top-level GETs, causing an allowed embed page to redirect to login or return 401.

Never work around this via:

~~~java
// Do not turn off all security on embedded routes:
.authorizeExchange(auth -> auth.anyExchange().permitAll())
~~~

unless the product **deliberately serves non-sensitive public content** and has reviewed the risk. Private embeds require browser/infrastructure-compatible authentication alongside ACL checks.

### 17.3. Reactive Controller Example

~~~java
import java.security.Principal;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.reactive.result.view.Rendering;

import reactor.core.publisher.Mono;

@Controller
class ReactiveReportEmbedController {

    private final ReactiveReportAccessService reports;

    ReactiveReportEmbedController(
            ReactiveReportAccessService reports) {
        this.reports = reports;
    }

    @GetMapping("/embed/report/{id}")
    Mono<Rendering> report(@PathVariable String id,
                           Mono<Principal> principal) {

        return principal
            .flatMap(user -> reports.findAuthorizedSummary(user, id))
            .map(summary -> Rendering.view("embed/report")
                .modelAttribute("report", summary)
                .build());
    }
}
~~~

`ReactiveReportAccessService` is an illustrative service that **must** authenticate user/tenant/report permissions without blocking. Never assume route-level `.authenticated()` authorizes access to a specific report ID.

### 17.4. Never Mix Servlet and Reactive Filter APIs

- Servlet uses `HttpSecurity`, `SecurityFilterChain`, `CsrfFilter`, and Servlet response headers.
- WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, and `WebFilter` / `ServerWebExchange` APIs.
- Never copy a Servlet `OncePerRequestFilter` into WebFlux to emit CSP headers; use a `WebFilter` or reactive header integration for dynamic policies.
- `WebTestClient` checks server headers and authorization only—it **does not** prove the browser enforces CSP or framing policies.

## 18. Per-Route CSP and Dynamic Nonces: Avoiding Header Collisions

### 18.1. Static Policies Suit Bundled Assets Without Dynamic Inline Scripts

The `.headers().contentSecurityPolicy(...policyDirectives(...))` examples above emit **static CSP strings**. They work well when JS/CSS are compiled into approved static assets and per-response nonces are unnecessary.

### 18.2. Dynamic Nonces Cannot Be Hardcoded in `application.yml`

When an HTML document genuinely needs inline scripts, generate a fresh random nonce **on every response**:

~~~text
1. Server generates a fresh CSPRNG nonce N for this HTML response.
2. Server emits CSP header:
   script-src 'self' 'nonce-N'; object-src 'none'; ...
3. HTML renderer attaches nonce=N only to reviewed inline scripts.
4. HTML body and CSP header are sent together; never cache stale mismatches.
5. Next response generates a new N—never reuse across a session.
~~~

In Spring Servlet, generate the nonce in a filter, interceptor, or templating layer and emit the synchronized header; in WebFlux, use a `WebFilter`/`ServerWebExchange` and reactive view model. **Avoid accidentally emitting two conflicting `Content-Security-Policy` headers** when both Spring Security's header writer and a custom filter modify the response. Combine directives cleanly and test in a real browser.

### 18.3. CSP Does Not Replace Output Escaping and Sanitization

Even with nonces, interpolating raw attacker strings into an inline script or loading trusted scripts alongside an untrusted widget can enable XSS. Continue applying contextual output encoding, input validation, avoiding unsafe `innerHTML`, and evaluating Trusted Types for DOM XSS defense-in-depth.

### 18.4. Multi-Origin CSP Policies Must Be Version-Controlled

Never concatenate raw `?partnerOrigin=...` query parameters into `frame-ancestors` or `frame-src` without validation. When supporting multiple tenants or partners, derive policies from a **managed allowlist**, never from request headers like `Origin` or `Referer`.

If allowlists vary per tenant, test CSP headers across tenants so Partner A cannot embed Tenant B's reports. **Framing allowlists do not enforce data access**, so backend ACL checks remain mandatory.

## 19. Payment, Identity, CAPTCHA, and Webhook Integrations

### 19.1. Hosted Payment Pages and Hosted Fields

A checkout flow may combine:

- **Top-level redirect** to a provider-hosted checkout page;
- **Hosted-fields iframes** for sensitive card fields;
- A provider **JavaScript SDK** loaded in the app;
- **Server-to-server webhooks** delivering authoritative transaction status.

Each model carries a distinct security footprint. To minimize cardholder data scope, hosted fields collect card details directly inside a **provider-owned iframe** rather than passing through RP JavaScript or endpoints. Always follow the **provider's exact integration contract and payment compliance standards**—never assume an iframe alone satisfies compliance requirements.

### 19.2. Payment Iframes Require Matching Policies on Both Sides

RP parent:

~~~http
Content-Security-Policy: frame-src 'self' https://checkout.payment.example; form-action 'self' https://checkout.payment.example; object-src 'none'
~~~

The provider child document must allow framing by the RP parent and handle session/credential/`allow` requirements cleanly. If sandboxing is enabled, verify whether the provider requires `allow-forms`, `allow-scripts`, popups, or user-activated top-level navigation. **Never disable sandboxing or CSP site-wide just because checkout breaks.**

### 19.3. A Payment Success Redirect Does Not Prove Payment Completion

A browser request like:

~~~text
GET /payments/return?order=123&status=success
~~~

is not trustworthy evidence that funds were captured. Clients can tamper with query parameters, refresh, or hit Back. The server must verify payment state via provider APIs or verified webhooks/signatures and reconcile **order ID, amount, currency, merchant, version, and idempotency**.

Similarly, an OAuth popup posting `LOGIN_COMPLETE` is solely a **UI signal**, never standalone authentication proof.

### 19.4. Webhook POSTs Are Not Cookie-Authenticated Browser POSTs

Example provider backend request:

~~~http
POST /integrations/payments/webhook HTTP/1.1
Host: app.example.com
Content-Type: application/json
X-Provider-Signature: SIGNATURE_OVER_RAW_BODY
X-Provider-Timestamp: 1800000000

{"eventId":"evt-123","type":"payment.succeeded","orderId":"123"}
~~~

Header names above represent an **illustrative contract**, not a universal standard across all providers. Because webhooks are not sent by a browser carrying ambient session cookies, you may **exempt the exact webhook path and method from Spring CSRF**.

Never do this overly broadly:

~~~java
.csrf(csrf -> csrf.ignoringRequestMatchers("/integrations/**"))
~~~

as it can silently strip CSRF protection from browser endpoints or other APIs. Keep matchers **narrow** and enforce provider cryptographic verification:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

// Exempt only the signed POST webhook endpoint:
var paymentWebhook = new AntPathRequestMatcher(
    "/integrations/payments/webhook", "POST");

// HttpSecurity snippet:
// .csrf(csrf -> csrf.ignoringRequestMatchers(paymentWebhook))
~~~

**Only apply this** once signature/HMAC validation over the **raw request body**, timestamp tolerance checks, event-ID replay prevention, provider identity verification, and idempotent processing are implemented. Never rely solely on IP allowlists, `status=success` queries, or client-supplied fields; add mTLS or IP restrictions if required by the provider.

### 19.5. Comparing Three Callback Categories

| Callback | Originator | Anti-Spoofing Mechanism | Pitfall to Avoid |
|---|---|---|---|
| OAuth/OIDC authorization callback | Browser navigation from IdP | `state`, PKCE, OIDC `nonce`/token checks per flow | Disabling `state` to fix popups |
| Payment browser return | User browser post-checkout | Ignore status query; verify via server API/events | Marking orders paid from query string alone |
| Payment webhook | Provider backend -> Spring API | HMAC/signature, timestamp, replay/idempotency, provider keys | Unauthenticated public POST because "CSRF was exempted" |
| Browser business POST | Logged-in browser session | Spring CSRF token + authentication/authorization | Disabling CSRF globally because of webhooks |

### 19.6. CAPTCHA and Third-Party Identity Widgets

CAPTCHA scripts and iframes may collect telemetry, load additional resources, and require CSP script/frame/connect allowlist entries. Any browser-submitted **CAPTCHA result token** must undergo **server-side verification** with the provider—never assume rendering the widget stopped bots.

If an IdP offers an embedded login iframe, check whether the **IdP permits framing**, verify third-party cookie rules, and meet anti-phishing/clickjacking requirements. Never proxy IdP HTML or strip its `frame-ancestors 'none'` / XFO `DENY` headers—that breaks the trust model and likely violates provider terms.

## 20. Security Headers and Where Responses Originate

### 20.1. Ownership Table

| Response | Header Issuer | What to Verify |
|---|---|---|
| Main RP HTML | Spring MVC/WebFlux, CDN, or reverse proxy | CSP, `frame-ancestors`, XFO, HSTS, `Referrer-Policy` |
| RP `/embed/report` HTML | Spring/edge embed route | Partner CSP allowlist, no conflicting XFO, authz, `no-store` |
| Vendor iframe widget | **Vendor** | Vendor `frame-ancestors`/XFO, cookies, CSP, sandbox compatibility |
| External JS/CDN asset | **CDN/vendor** | CORS for SRI, `Content-Type`, cache/integrity |
| RP JSON API | Spring API | CORS if cross-origin JS reads it, authentication, CSRF, `nosniff` |
| OAuth popup callback/complete | Spring RP | Auth transaction check, CSP, referrer, `no-store`, opener behavior |
| Payment webhook | Spring API | Signature/replay/idempotency, route-scoped CSRF exemption |
| Edge 403/404/413 responses | Proxy/WAF | Preserve HTTP status (do not mask as 200 HTML); check headers/CORS |
| Isolated untrusted content host | Content server/CDN | CSP, CORP/COEP per threat model, no shared app session cookies |

**Spring Security header writers cannot alter responses served directly by a third-party CDN or vendor.** If the browser fetches `https://widget.vendor.example` directly, RP header configuration cannot "inject `frame-ancestors`" into the vendor response.

### 20.2. `X-Content-Type-Options` and `Content-Disposition`

~~~http
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"
~~~

When serving untrusted downloads, combining `attachment`, accurate `Content-Type`, `nosniff`, and origin separation prevents browsers from interpreting files as active content. Still, none of these replace file validation, malware scanning, or object-level ACLs.

### 20.3. `Referrer-Policy` and `Permissions-Policy`

~~~http
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
~~~

Some widgets legitimately require camera, microphone, or geolocation permissions. Never enable dangerous permissions for all origins just to fix one vendor; combine scoped iframe `allow` attributes with document-level `Permissions-Policy` and browser prompts.

`Referrer-Policy` reduces path/query exposure when fetching external resources, yet never replaces keeping tokens and sensitive data out of URLs entirely.

### 20.4. HSTS, Caching, and Proxies

- `Strict-Transport-Security` belongs on public HTTPS responses; add `includeSubDomains` or `preload` only when all subdomains are ready.
- Private embedded views should use `Cache-Control: no-store` to avoid shared cross-user/tenant caches.
- Proxies stripping CSP or enforcing global XFO `DENY` break `/embed/**` even when Spring is configured correctly; verify wire-level responses at the **public domain**.
- Misconfigured `X-Forwarded-Proto` or `Host` headers can cause OAuth popup callbacks to redirect to the wrong scheme/host, breaking `Secure` or host-only cookies.

### 20.5. Fetch Metadata and CSRF Filters Can Affect Embedding

A filter checking `Sec-Fetch-Site` may block all cross-site requests by default. Yet a partner-hosted iframe **is by definition a cross-site subdocument navigation**. If your application intentionally supports partner embedding, allow an **explicit, narrow exception for the read-only embed route** while still enforcing authentication, ACLs, session, and tenant checks.

Never open all cross-site POSTs simply because embedded GETs are permitted. State-changing browser POSTs must still pass CSRF validation and authorization.

## 21. `MockMvc`: Verifying Frame Headers and CSRF in Servlet Apps

### 21.1. Test Contract and Fixtures

Assuming the dual-chain configuration from Section 16:

- `GET /account` returns 200 for an authenticated user;
- `GET /embed/report/42` returns 200 when a fake `ReportAccessService` permits it;
- `POST /embed/report/42/action` represents an unsafe action used to verify CSRF protection rejects missing tokens.

Using `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletFramingSecurityTests {

    @Autowired MockMvc mvc;

    @Test
    void accountCannotBeFramed() throws Exception {
        mvc.perform(get("/account").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")));
    }

    @Test
    void embedPageHasNarrowPartnerAllowlist() throws Exception {
        mvc.perform(get("/embed/report/42")
                .with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString(
                    "frame-ancestors 'self' " +
                    "https://partner.example.net")))
            .andExpect(header().doesNotExist("X-Frame-Options"));
    }

    @Test
    void unsafeEmbedPostStillRequiresCsrf() throws Exception {
        mvc.perform(post("/embed/report/42/action")
                .with(user("alice")))
            .andExpect(status().isForbidden());
    }
}
~~~

**Scope:** These tests verify **headers emitted by Spring and `CsrfFilter` chain behavior**, not actual browser iframe rendering. If using OAuth2 Login, replace `with(user(...))` with the appropriate test principal; matchers must match real application routes.

### 21.2. Verify Routes Stay Narrowly Scoped

Include assertions for:

~~~text
GET /account   -> frame-ancestors 'none', XFO DENY
GET /admin     -> frame-ancestors 'none', XFO DENY
GET /embed/report/42 -> partner allowlist only, no conflicting XFO
GET /embed/report/42 by unauthorized Bob -> 403/404 per contract
POST /embed/report/42/action without _csrf -> 403, no side effects
POST /embed/report/42/action with _csrf by unauthorized Bob -> 403/404
~~~

If requests from a partner iframe omit session cookies due to `SameSite`, the server may redirect to login or return 401. **Never add `permitAll()` just to make an iframe rendering test pass.** Iframe authentication must be designed properly.

### 21.3. `MockMvc` Does Not Simulate CSP Enforcement or SOP

`MockMvc` runs without a browser layout engine, iframe sandboxing, `postMessage`, popup blockers, COOP/COEP, or SRI. It can also attach cookies manually that real browsers would withhold.

Header assertions are therefore **necessary but not sufficient**. Run real browser E2E tests across all supported origin and cookie policies.

## 22. `WebTestClient`: Reactive Response Headers and CSRF

### 22.1. Testing the WebFlux Chains

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveFramingSecurityTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void accountBlocksAllFraming() {
        client().mutateWith(mockUser("alice"))
            .get().uri("/account")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*frame-ancestors 'none'.*")
            .expectHeader().valueEquals(
                "X-Frame-Options", "DENY");
    }

    @Test
    void embedPageAllowsOnlyTrustedPartner() {
        client().mutateWith(mockUser("alice"))
            .get().uri("/embed/report/42")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*frame-ancestors 'self' " +
                "https://partner[.]example[.]net.*")
            .expectHeader().doesNotExist("X-Frame-Options");
    }
}
~~~

As with Servlet, these tests require controller/service fixtures returning valid responses, and passing header assertions do not prove browsers render the partner iframe.

### 22.2. Unsafe Requests in Embedded Sessions Still Require CSRF

Add a test case to the class:

~~~java
@Test
void unsafeEmbeddedPostWithoutCsrfIsForbidden() {
    client().mutateWith(mockUser("alice"))
        .post().uri("/embed/report/42/action")
        .exchange()
        .expectStatus().isForbidden();
}
~~~

To test positive paths, supply `SecurityMockServerConfigurers.csrf()` and a real `POST` fixture while still asserting **authorization on the report ID**. Passing CSRF does not mean Alice is allowed to edit or delete Bob's report.

### 22.3. Verify Edge Proxies and CDNs End-to-End

When WebFlux sits behind an ingress or CDN in production, `WebTestClient` bound to the application context exercises only the internal filter chain. Run HTTP integration tests against the **public HTTPS endpoint** to catch proxies injecting or rewriting XFO/CSP, cache headers, cookies, or redirect URIs.

### 22.4. Do Not Assume Iframes Work Under COEP Without Testing

A unit test asserting `Cross-Origin-Embedder-Policy: require-corp` does not prove vendor widgets emit compatible CORP/CORS headers. Run browser Network/Console tests against **real vendor bytes and headers**, and maintain a fallback plan if providers lack opt-in headers.

## 23. Browser E2E Testing: Real Iframes, Popups, Messaging, and Scripts

### 23.1. Preparing a Multi-Origin Environment

Simulated HTTPS test topology:

~~~text
RP / Spring:        https://app.example.test
Partner parent:     https://partner.other.test
Vendor widget:      https://widget.vendor.test
Vendor CDN:         https://cdn.vendor.test
OIDC provider:      https://login.identity.test
Malicious parent:   https://attacker.other.test
~~~

These hostnames are illustrative; provision appropriate local DNS/hosts entries, certificates, or HTTPS test proxies. Ensure the partner, attacker, and RP sit on **distinct sites** when testing `SameSite` and third-party cookie restrictions.

Run browser tests under the exact privacy policies your product supports; testing only with permissive defaults is insufficient for third-party cookie behavior.

### 23.2. Verifying Public HTTP Headers with Playwright

Illustrative JavaScript/Playwright test (assuming a running test server with authenticated fixtures):

~~~javascript
import { test, expect } from "@playwright/test";

test("account response forbids framing", async ({ request }) => {
  // Request context requires authenticated storageState for private endpoints.
  const response = await request.get(
    "https://app.example.test/account"
  );

  expect(response.status()).toBe(200);
  const headers = response.headers();

  expect(headers["x-frame-options"]).toBe("DENY");
  expect(headers["content-security-policy"])
    .toContain("frame-ancestors 'none'");
});

test("embed response has narrow partner allowlist", async ({ request }) => {
  const response = await request.get(
    "https://app.example.test/embed/report/42"
  );

  expect(response.status()).toBe(200);
  const headers = response.headers();

  expect(headers["content-security-policy"])
    .toContain("https://partner.other.test");
  expect(headers["content-security-policy"])
    .toContain("frame-ancestors");
  expect(headers["x-frame-options"]).toBeUndefined();
});
~~~

**Test prerequisites:** Test-environment CSP allowlists must match test partner origins (e.g., overriding `partner.example.net` with `partner.other.test` via profile); the controller must return 200 HTML for the test identity. Playwright's `request` API **checks headers only**, not browser enforcement. To verify real clickjacking protection, load actual pages on partner and attacker origins.

### 23.3. Verifying Real Browser Iframe Blocking

Manual or automated test sequence:

1. On `attacker.other.test`, host a page containing `<iframe src="https://app.example.test/account">`.
2. The browser must block rendering the account page due to `frame-ancestors 'none'` / XFO, logging a framing refusal in Console.
3. On `partner.other.test`, embed `/embed/report/42` with an authorized account or designed embed auth; the browser renders it when CSP and policies align.
4. On `attacker.other.test`, embed `/embed/report/42`; the browser must block it under `frame-ancestors` even though the attacker knows the URL.
5. Test nested framing: attacker embeds partner, and partner embeds the RP page; since attacker is absent from `frame-ancestors`, the nested RP iframe must be blocked.
6. With Bob / Tenant B, even when the partner is allowed to frame and a cookie/token is structurally valid, the backend refuses to return Alice / Tenant A's report.

**Never rely solely on `iframe.contentDocument === null`**: SOP makes `contentDocument` inaccessible even on valid cross-origin iframes. Inspect browser Console/Network, accessible rendered content, `securitypolicyviolation` events where fired, and fixture UI state.

### 23.4. Testing Sandboxes and Permissions

Create a test widget with buttons attempting to:

- Send a resize `postMessage`;
- Open a popup;
- Submit a form;
- Navigate top-level;
- Access cookies/storage;
- Access camera/geolocation without grants.

Toggle `sandbox` tokens and iframe `allow` attributes, confirming **only explicitly granted capabilities work**. For untrusted same-origin content, never accept `allow-scripts allow-same-origin` as safe isolation.

### 23.5. Testing Spoofed `postMessage` and Origin Changes

- Valid `type/version/requestId/height` from the exact iframe origin: parent resizes cleanly within bounds.
- Same payload from another origin window: ignored.
- Message from the same origin but **a different window reference**: ignored.
- `height="10000px; background:red"`, object, negative number, or `NaN`: ignored.
- `type="EXECUTE_SCRIPT"` or HTML string: no matching handler action executes.
- Navigate the iframe to another origin, then send a message: rejected.
- Sandboxed iframe with opaque origin yielding `event.origin="null"`: never add wildcard trust as a "fix."
- Unmount/remount the component repeatedly: verify no stale listeners update the wrong iframe.

**Verify side effects:** malicious messages must never trigger POSTs, navigate the parent to an attacker site, leak DOM data, or open unauthorized popups.

### 23.6. Testing Popups and OAuth/OIDC

Run browser E2E tests against a test IdP:

1. Click login so the popup opens inside user activation; verify top-level redirect fallback if popups are blocked.
2. Step popup through RP -> IdP -> RP callback; confirm Spring checks `state`/PKCE/`nonce` as in production.
3. Completion page sends a **token-free notification** back to parent.
4. Parent checks `event.origin` and `event.source`, then queries `/api/me` to confirm session before showing logged-in UI.
5. Spoofed popup sends `LOGIN_COMPLETE` from another origin or window: parent UI remains unauthenticated.
6. Test different COOP policies to see if `opener` is severed; confirm safe fallback without dropping OAuth checks.
7. After logout or session expiration, replay/late messages do not restore authenticated UI.
8. Verify browser cookies/state when popups close prematurely or multiple popups/tabs run concurrently.

### 23.7. Testing External Scripts and SRI

In a controlled environment:

- Keep bytes matching hash: script loads and executes cleanly.
- Change a single byte while keeping the old `integrity`: browser blocks the script with an SRI error; app never strips `integrity` automatically.
- Omit CORS response headers for cross-origin SRI: browser rejects per CORS/integrity policy.
- Loader script tries fetching from a domain outside `script-src`: CSP blocks it.
- Embedded iframe tries fetching outside `connect-src`: verify enforcement on whichever document owns the CSP.
- Disable the CDN: app degrades gracefully instead of pulling arbitrary fallback JS domains.

### 23.8. Testing Cookies and Storage Access Inside Iframes

Using a browser profile with third-party cookies restricted:

1. Log into the RP at top level and inspect `Secure; HttpOnly; SameSite` cookie attributes.
2. Open the partner page hosting the RP iframe and observe whether the browser sends RP cookies on the **iframe request**.
3. Toggle `Lax` vs. `None; Secure` in test environments to distinguish `SameSite` rules from browser third-party cookie restrictions.
4. If using partitioned cookies or the Storage Access API, inspect partition keys and permission prompts without assuming universal browser support.
5. When credentials are missing, RP denies private reports or points to a top-level login flow—**never exposes data publicly**.
6. Verify CSRF protection on any authenticated POST allowed inside an embedded session.
7. Check login/redirect responses inside iframes: if the IdP blocks framing, respect that policy.

### 23.9. Protecting Test Artifacts

HAR files, Playwright traces, videos, and screenshots can capture session cookies, `code`/`state`/ID tokens, payment data, PII, and capability URLs. Use synthetic test identities, redact secrets before storage or sharing, enforce retention limits, and never forward full production traces to vendors.

## 24. HTTP Defense Verification Matrix for Embedded Integrations

| ID | Scenario | Expected Behavior |
|---|---|---|
| **EM-01** | Attacker parent embeds `/account` | Blocked by `frame-ancestors` / XFO |
| **EM-02** | Same-origin parent embeds page denying all frames | Blocked when policy is `'none'` |
| **EM-03** | Authorized partner embeds `/embed/report/42` | Renders under CSP when auth succeeds |
| **EM-04** | Attacker parent embeds `/embed/report/42` | Blocked by CSP |
| **EM-05** | Attacker -> partner -> RP nested iframe | Ancestor chain check prevents bypass |
| **EM-06** | XFO `DENY` left active on embed route | Detected as conflicting config, fails check |
| **EM-07** | `frame-ancestors` set only via `<meta>` instead of HTTP header | Rejected as invalid enforcement |
| **EM-08** | Parent `frame-src` omits widget | Browser blocks vendor iframe |
| **EM-09** | Vendor child `frame-ancestors` omits RP | Browser blocks iframe despite parent allowing it |
| **EM-10** | Unauthorized user guesses URL/report ID | Backend returns 403/404 with zero data leak |
| **EM-11** | `SameSite=Lax` RP cookie in cross-site iframe | Never assume cookie will be sent |
| **EM-12** | `SameSite=None; Secure` under 3PC blocking | Fails closed; never disables authentication |
| **EM-13** | Partitioned cookie across two top-level sites | Sessions/partitions remain isolated |
| **EM-14** | Sandboxed child attempts top-level nav without user gesture | Blocked by sandbox policy |
| **EM-15** | Sandboxed child attempts popup without `allow-popups` | Blocked |
| **EM-16** | Same-origin untrusted iframe with `allow-scripts allow-same-origin` | Flagged as insufficient isolation |
| **EM-17** | `postMessage` matching origin, source, and schema | Executes allowlisted action |
| **EM-18** | Spoofed `postMessage` from foreign origin | Ignored |
| **EM-19** | `postMessage` from another same-origin window | Rejected on source mismatch |
| **EM-20** | `postMessage` containing HTML/script payload | No `eval`/`innerHTML`, nothing executes |
| **EM-21** | `postMessage` with out-of-range height | Ignored |
| **EM-22** | External popup opened with `noopener` | No unnecessary opener reference exposed |
| **EM-23** | Spoofed OAuth popup reports success | Parent does not transition to authenticated state |
| **EM-24** | COOP severs popup login opener | Safe fallback executes; state/PKCE stays intact |
| **EM-25** | OAuth popup returns invalid `code`/`state` | RP refuses login |
| **EM-26** | Third-party script matches SRI hash | Browser loads script if CSP/CORS pass |
| **EM-27** | Third-party script modified with old hash | Browser blocks execution |
| **EM-28** | Third-party script fetches outside CSP | Browser blocks violating requests |
| **EM-29** | CORS `*` combined with credentials | Browser blocks credentialed JS response reads |
| **EM-30** | COEP `require-corp` with non-opt-in vendor | Diagnosable failure; never weaken globally |
| **EM-31** | CORP `same-origin` on private asset | Cross-origin `no-cors` embeds blocked |
| **EM-32** | Embed GET allowed, browser POST omits CSRF | POST still blocked |
| **EM-33** | POST carries valid CSRF but wrong tenant | Object-level ACL rejects request |
| **EM-34** | Spoofed `status=success` payment return query | Order never marked paid on return query alone |
| **EM-35** | Webhook lacks valid signature | Rejected with zero order state change |
| **EM-36** | Valid signed webhook replayed with same event ID | Idempotent handling prevents double update |
| **EM-37** | CAPTCHA widget renders with spoofed result token | Server-side verification rejects |
| **EM-38** | IdP XFO/CSP blocks login inside iframe | Never strip headers; switch to supported flow |
| **EM-39** | External iframe URL holds long-lived access token | Fails audit; replace with safe capability policy |
| **EM-40** | CDN/proxy alters XFO/CSP on embed route | Detected by public HTTP integration test |
| **EM-41** | CSP Report-Only fails to block malicious script | Never treat Report-Only as enforcement |
| **EM-42** | Error response on admin route remains frameable | Verify headers across error paths too |
| **EM-43** | Private file download GET via iframe | ACL, download policy, and no shared cache enforced |
| **EM-44** | Third-party image receives sensitive `Referer` | Protected by `Referrer-Policy` and no URL tokens |
| **EM-45** | Late popup message arrives after session expiry | Backend `/api/me` check prevents false login state |
| **EM-46** | Fetch Metadata blocks all cross-site GETs | Narrow exception for approved read-only embed route |
| **EM-47** | Host-only cookie misses callback host | Never drop auth/state to work around cookie host mismatch |
| **EM-48** | Partner allowlist uses wildcard subdomain | Tighten to exact origins; assess subdomain takeover |
| **EM-49** | User-generated HTML hosted under app origin in iframe | Must not execute with RP origin privileges |
| **EM-50** | Vendor script disabled | App falls back gracefully without loading arbitrary hosts |

### 24.1. Verify Final State, Not Just HTTP Status

For clickjacking/iframes, HTTP 200 on `/account` **does not prove** whether the browser rendered or blocked it; verify real browser enforcement. For webhooks, returning `403`/`401` is insufficient if database mutations happened before signature verification.

Example:

~~~text
Before:
  order 42 = PENDING
Send:
  POST /integrations/payments/webhook
  invalid signature, body payment.succeeded
After:
  order 42 remains PENDING
  no Paid event emitted
  no confirmation email sent.
~~~

For spoofed messages:

~~~text
Before:
  parent unauthenticated
Send:
  LOGIN_COMPLETE from untrusted origin
After:
  UI does not switch to authenticated state
  no message-supplied token/cookie stored
  no mutating API calls issued.
~~~

### 24.2. Negative Authorization Tests for Iframes

~~~text
Alice, tenant-A:
  GET /embed/report/F1 -> 200 (when properly authenticated)
Bob, tenant-B:
  GET /embed/report/F1 -> 403/404
Attacker parent:
  iframe /embed/report/F1 -> browser blocks framing under CSP

Three cases testing three distinct layers:
  user auth + ACL,
  parent framing allowlist,
  browser enforcement.
~~~

CSP does not replace ACLs, and ACLs do not prevent clickjacking. Both must be **simultaneously satisfied**.

## 25. Troubleshooting Symptoms via Browser Messages and HTTP Responses

| Symptom | Likely Cause | Diagnostic / Correct Action |
|---|---|---|
| "Refused to frame ... X-Frame-Options DENY" | Child sends XFO `DENY` | Inspect **child** response; decide whether to allow embed or keep deny |
| "Violates frame-ancestors" | Child CSP rejects parent/ancestor | Compare exact origins, nested ancestor chain, and child HTTP header |
| Parent CSP "frame-src" blocks widget | Parent omits widget origin | Add approved vendor to parent `frame-src` |
| `frame-src` allowed yet widget stays blank | Child XFO/`frame-ancestors`/sandbox/COEP blocks | Check both responses and Console |
| `<meta>` CSP fails to block framing | `frame-ancestors` unsupported in `<meta>` | Emit CSP as an HTTP response header |
| Partner embed shows login page or 401 | RP Lax cookie / 3PC blocked or missing auth | Inspect Cookie Network tab, `SameSite`, auth architecture |
| `SameSite=None` still loses iframe session | Browser blocks third-party cookies | Consider top-level auth, Storage Access, CHIPS, or capability design |
| Widget cannot submit form | Sandbox lacks `allow-forms` or CSP `form-action` | Enable only if required; ensure CSRF protection on target |
| Widget cannot open popup | Sandbox lacks `allow-popups` or popup blocker | Verify user gesture, sandbox tokens, and redirect fallback |
| Iframe script cannot access storage | Sandbox opaque origin or 3PC block | Check `allow-same-origin` / browser policy; avoid unreviewed exceptions |
| `postMessage` never arrives | Wrong `targetOrigin`, iframe unloaded, or COOP/opener issue | Verify actual origin, load lifecycle, and window reference |
| Attacker `postMessage` gets processed | Missing `origin`/`source`/schema validation | Fix handler and add negative tests |
| Popup always sees `window.opener === null` | `noopener` or COOP isolated group | Check whether opener is needed; implement fallback if not |
| OAuth popup reports success but parent stays logged out | Message arrived before session saved or bad session cookie | Have parent call `/api/me`; inspect cookie/callback |
| Popup blocked | Opened outside user activation | Open synchronously inside click handler + top-level fallback |
| SRI "Failed to find a valid digest" | Asset bytes changed or bad hash | Pin version/bytes and recompute digest after code review |
| SRI/CORS error from CDN | Missing cross-origin CORS opt-in for integrity | Configure CDN CORS / `crossorigin`; never drop SRI |
| CSP `script-src` blocks CDN | Origin/hash/nonce missing from policy | Review asset and grant minimal CSP permission |
| CSP Report-Only logs violations while page runs | Header is non-enforcing Report-Only | Enforce after fixing real violations and testing |
| COEP blocks vendor images/scripts/iframes | Resource lacks CORP/CORS opt-in | Coordinate with vendor or reconsider isolation design |
| COOP breaks OAuth popup opener | Browsing context isolation | Test policy/browsers and fallback; keep OAuth validation |
| CSP `connect-src` blocks analytics | Endpoint omitted from allowlist | Assess privacy/risk before allowlisting |
| Browser permission error in iframe | `allow` / `Permissions-Policy` / user prompt | Grant minimum required permissions; default deny |
| `403` on POST inside embedded view | Missing/invalid CSRF token or authz | Inspect `CsrfFilter`, session cookie, and business ACL |
| CORS error on third-party API | Cross-origin JS fetch disallowed | Inspect preflight/CORS; never confuse with iframe framing |
| Browser receives 200 SPA HTML instead of JSON | Proxy fallback intercepts API route | Fix proxy routing and status codes |
| Payment return shows success while order remains pending | Unverified return query; webhook/API pending | Never trust query; reconcile provider events |
| Webhook returns 403 CSRF | CSRF filter rejects server-to-server POST | Add narrow exception + signature/replay/idempotency |
| Spoofed payment webhook updates order | Missing signature/amount/order verification | Reject and audit; never rely on IP allowlist alone |
| Alice's embedded report shown to Bob | BOLA/IDOR or shared cross-tenant cache | Enforce resource ACL, `no-store`, and tenant cache keys |
| Framing fails only in production | CDN/ingress adds global XFO or rewrites headers | Compare public edge response vs. internal Spring response |
| Embed CSS/JS missing in production | CSP `default-src`/`style-src`/`script-src` or proxy path | Inspect Network/Console and route-specific policy |
| `frame-ancestors 'self'` blocks sibling subdomain | Same-origin != same-site | Add exact trusted origin only if required |
| XFO `SAMEORIGIN` assumed to cover all subdomains | Misunderstood origin definition | Compare scheme, hostname, and port |
| Page URL with token leaks `Referer` to vendor | Weak `Referrer-Policy` and URL token design | Keep long-lived tokens out of URLs; tighten referrer |
| Browser blocks IdP login inside iframe | IdP intentionally denies framing | Switch to vendor-supported top-level flow |
| Partner A allowlist lets attacker subdomain frame | Overly broad wildcard allowlist | Pin exact origins; evaluate subdomain takeover risk |

### 25.1. Troubleshooting Sequence for a "Blank Iframe"

~~~text
1. Does the iframe URL return proper HTML when visited at top level?
2. Does the parent's CSP frame-src permit the iframe URL?
3. What XFO and CSP frame-ancestors headers does the child return?
4. Is any nested ancestor missing from the allowlist?
5. Is iframe sandbox blocking needed scripts, forms, or navigation?
6. Is the browser actually sending the child's session cookie?
7. Is the backend returning an unexpected 200/401/403/redirect/SPA fallback?
8. Is there a COEP/CORP/COOP/CORS conflict?
9. Are scripts inside the child hitting CSP/SRI/postMessage errors?
10. Are proxies/CDNs altering headers relative to Spring internally?
11. Are user/tenant/report permissions valid?
12. After negative tests, do state and sessions remain intact?
~~~

### 25.2. Troubleshooting Sequence for "OAuth Popup Fails to Confirm Login"

~~~text
1. Was window.open called synchronously in a user click, or blocked?
2. Did the popup visit the RP-controlled start-login URL?
3. Are IdP authorize/redirect URIs valid (no proxy host/scheme mismatch)?
4. Did Spring OAuth callback validate state/PKCE/nonce and create a session?
5. Did the popup return to the RP origin on /auth/popup-complete?
6. Did COOP or noopener make window.opener null?
7. Does the parent listener verify event.origin, event.source, and schema?
8. Does the parent call backend /api/me rather than trusting the message?
9. Are Session cookie Secure/SameSite/Domain/Path and rotation right?
10. Have you verified the top-level redirect fallback when popups fail?
~~~

**Never** solve this checklist by disabling CSP, COOP, CSRF, or OAuth `state`/`nonce`/PKCE. Each symptom maps to a specific mechanism.

## 26. Production Deployment Checklist

| Topic | Pre-Release Requirement |
|---|---|
| **Origin/site map** | Inventory RP, partners, IdP, widgets, CDNs, APIs, webhooks, and cookie policies |
| **Embedding intent** | Document which page is parent, which is child, and strictly needed data |
| **Default frame protection** | Sensitive account/admin/checkout pages forbid all framing |
| **XFO and CSP** | `X-Frame-Options` and `frame-ancestors` consistent across routes and browser matrix |
| **Partner allowlist** | Exact origins; no `*` or unnecessary wildcard subdomains |
| **Outbound iframes** | Parent `frame-src` lists only approved vendors |
| **Nested frames** | Validate entire ancestor chain, not just immediate parent |
| **Authorization** | User/tenant/report ACLs enforced in Spring service; never trust CSP/Origin for authz |
| **Embed page scope** | Separate read-only route/UI; never expose admin controls in widgets |
| **Caching** | `no-store` or per-identity/tenant/version cache keys with zero shared leaks |
| **Cookies** | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path`; tested under cross-site iframe/3PC rules |
| **Cookie alternatives** | Where third-party cookies are blocked, provide safe top-level auth or scoped capabilities |
| **Sandbox** | Minimal tokens; never pair `allow-scripts` + `allow-same-origin` on same-origin untrusted content |
| **Permissions** | Camera/microphone/geolocation denied by default; enable only when explicitly contracted |
| **`postMessage` send** | Exact `targetOrigin`; avoid sending secrets or excess PII |
| **`postMessage` receive** | Verify `event.origin`, `event.source`, version, schema, size, and transaction correlation |
| **External popup links** | Use `noopener`/`noreferrer` when no return channel is needed |
| **Popup SSO** | `state`/nonce/PKCE, trusted RP callback, no tokens in messages, backend session recheck |
| **COOP** | Test impact on popup/opener flows whenever isolation is enabled |
| **COEP/CORP** | Enable only once vendors confirm opt-in for required resources |
| **Third-party scripts** | Inventory, pin versions, SRI/CSP, code review, emergency kill switch |
| **CSP** | Separate `script-src`, `frame-src`, `frame-ancestors`, `connect-src`, `img-src`, `style-src`, `form-action` |
| **Dynamic CSP nonce** | Per-response CSPRNG nonce synchronized across header and HTML without stale cache |
| **SRI** | Digest computed from reviewed artifact; CORS/`crossorigin` verified; never auto-disable |
| **CORS** | Origin allowlist for JS fetch; never treated as auth proxy or framing grant |
| **CSRF** | Cookie-authenticated unsafe POSTs still verify CSRF tokens, including inside embeds |
| **Webhooks** | Route-narrow exemption only; raw-body signature, timestamp, replay, and idempotency checks |
| **Payment return** | Never trust query success; verify server-side with provider backend |
| **CAPTCHA** | Result token verified server-side; rendering the widget proves nothing |
| **Redirects** | No open redirects; exact HTTPS callback host/URI via trusted proxy headers |
| **HTTP headers** | HSTS, `nosniff`, referrer, cache, permissions emitted by the right layer |
| **Network logs** | Redact codes, tokens, sessions, capability URLs, card data, and PII |
| **Browser E2E** | Test parent/child/attacker origins, `SameSite`/3PC, popups, and asset loading |
| **Error paths** | Headers and authz remain intact on 401/403/404/redirects/5xx |
| **Operations** | Monitor CSP violations, vendor outages, capability URL leaks, and rollbacks |

### 26.1. Partner Integration Review Template

~~~text
Integration ID: vendor-report-42
Use case: Embed read-only report
Parent origin: https://partner.example.net
Child origin: https://app.example.com
Child route: /embed/report/{id}
Auth model: session / scoped capability / backend exchange
Is cross-site third-party cookie required? yes/no
Data classification: private / public / tenant-restricted
Object ACL provider: internal ReportAccessService
CSP parent frame-src:
CSP child frame-ancestors:
X-Frame-Options child:
Sandbox tokens:
Permissions Policy / iframe allow:
postMessage message types + schemas + targetOrigin:
Script/CDN assets + SRI/version:
COOP/COEP/CORP requirements:
Referrer/cache policy:
Token/session/code logging redaction:
Browser test coverage:
Vendor incident contact:
Feature flag / emergency disable:
~~~

This template forces review of **both sides of the integration** rather than merely asking "is `X-Frame-Options` set?" Never store real secrets or tokens inside the checklist.

### 26.2. When a Feature Combines Both Embedding and Popups

Suppose a partner page embeds an RP iframe, and the RP iframe opens an IdP popup. **Multiple layers can collide simultaneously**:

1. Does partner `frame-src` allow the RP?
2. Does RP child `frame-ancestors` allow the partner?
3. Does iframe `sandbox` include `allow-popups` and needed capabilities?
4. Do popup blockers / user activation allow opening it?
5. Does the IdP allow callback to the public RP URL?
6. Does RP or IdP COOP sever `opener`?
7. Do RP session cookies work across iframe and popup under `SameSite` / 3PC rules?
8. Are OAuth `state`/nonce/PKCE checks fully enforced?
9. Does the callback send only a minimal signal and does the parent verify it?
10. Does the post-login report enforce ACLs and prevent cross-tenant caching?

If an intentional security policy blocks part of this chain, **do not strip every policy globally**. Prefer top-level authentication before entering the embed, or replace the flow with a domain-appropriate capability model.

## 27. Hands-On Practice Exercises with Guided Solutions

### Exercise 1 — Admin Page Framed Inside a Decoy Site

An application exposes `GET /admin/delete-user` displaying a confirmation button. An attacker embeds this URL in an iframe inside a "claim prize" decoy page and overlays it to trick clicks.

**Prompt:** Explain why a CSRF token is insufficient.

**Guided solution:** The user genuinely interacts with the real RP page inside the iframe, whose form contains a valid CSRF token. Protect the admin page with `frame-ancestors 'none'` / XFO `DENY`, explicit confirmation UX, and business-appropriate authorization/reauthentication.

### Exercise 2 — Confusing `frame-src` and `frame-ancestors`

A Spring RP wants to embed a video iframe from `https://video.vendor.example`. A developer changes the RP's `X-Frame-Options` from `DENY` to `SAMEORIGIN`, yet the video remains blocked.

**Guided solution:** The RP is the parent, so check whether the parent's `frame-src` allows the video origin and whether the vendor child's `frame-ancestors` allows the RP. The RP's XFO protects the RP **when embedded**, not when embedding external vendors.

### Exercise 3 — Partner Allowed to Frame Still Must Not Read Bob's Report

The partner portal is listed in `frame-ancestors` for `/embed/report/{id}`. Alice and Bob own reports in different tenants, yet the controller checks only `.authenticated()` and loads the ID directly.

**Guided solution:** This is BOLA/IDOR. Framing headers govern rendering only, never data access; the service must verify principal, tenant, and resource ACL before rendering, and caches must not leak across tenants on shared CDNs.

### Exercise 4 — Flawed `postMessage` Origin Verification

A handler runs:

~~~javascript
if (event.origin.includes("trusted.example")) {
  document.querySelector("#status").innerHTML = event.data.html;
}
~~~

**Guided solution:** `.includes()` accepts lookalike domains like `evil-trusted.example.attacker.invalid`, and assigning untrusted input to `innerHTML` risks DOM XSS. Compare exact `event.origin` and `event.source`, validate schema and allowlisted actions, use `textContent` or safe DOM APIs, and reject arbitrary HTML.

### Exercise 5 — Same-Origin Sandbox Insufficient Isolation

A parent embeds user-uploaded HTML served at `/uploads/page.html` with `sandbox="allow-scripts allow-same-origin"` so cookies still work.

**Guided solution:** That combination is not a safe isolation boundary for untrusted same-origin content. Move untrusted uploads onto an isolated origin sharing no RP cookies, apply strict CSP/sandbox, never render untrusted active content on the RP origin, and enforce validation plus `Content-Disposition` for downloads.

### Exercise 6 — OAuth Popup Loses `opener`

An application adds `rel=noopener` / `COOP: same-origin` site-wide. The popup completes OIDC login, yet `window.opener === null` so the parent never receives `LOGIN_COMPLETE`.

**Guided solution:** Severing `opener` is an intentional isolation behavior that conflicts with opener-based popup handshakes. Evaluate COOP/`noopener` and implement a top-level redirect fallback or reviewed alternative channel; **never strip `state`, `nonce`, or PKCE** or pass ID tokens in query strings as a workaround.

### Exercise 7 — SRI Mismatch After CDN Release

`widget.min.js` at a `v3` URL is updated by the vendor while the HTML still carries the previous integrity hash. The browser refuses to load the script.

**Guided solution:** This is SRI doing its job. Pin exact versioned artifact bytes, review releases, and update the digest in your build pipeline; never remove `integrity` or open `script-src` globally for deployment convenience.

### Exercise 8 — Vendor Scripts and `HttpOnly` Cookies

A developer claims a vendor analytics script cannot submit an email-change request because session cookies are `HttpOnly`.

**Guided solution:** `HttpOnly` prevents JS from reading cookie bytes, yet a script executing in the RP origin can issue same-origin requests carrying ambient cookies and read DOM/CSRF tokens. Minimize vendor scripts and scope, apply CSP/SRI, enforce business authorization, and defend against XSS.

### Exercise 9 — `SameSite=Lax` Iframe Loses Session

A partner embeds a private report iframe. Although the user is logged into the RP in another tab, the iframe returns 401. A developer proposes `.permitAll()` across `/embed/**`.

**Guided solution:** `Lax` cookies normally are not sent inside cross-site iframes. Never disable auth; adopt top-level authentication, scoped TTL-bounded capability tokens with ACLs, or evaluated browser cookie partitioning / Storage Access solutions. Test in real browsers.

### Exercise 10 — Payment Webhook Blocked by CSRF

A provider sends server-to-server POSTs without a Spring CSRF token and receives 403. A developer disables CSRF application-wide.

**Guided solution:** Exempt **only the specific webhook POST endpoint** backed by provider signature/timestamp/replay/idempotency verification. Browser forms and account/delete endpoints must keep Spring CSRF enabled. Payment return queries must never mark orders paid.

### Exercise 11 — COEP Hides All CDN Images

A team enables `Cross-Origin-Embedder-Policy: require-corp` for cross-origin isolation, causing CDN/vendor images lacking CORS/CORP opt-in to disappear.

**Guided solution:** Obtain vendor/server opt-in via proper CORS/CORP headers, re-host approved assets, or isolate COEP onto specific routes if possible. Never drop all CSP/COEP blindly; verify actual security and feature requirements.

### Exercise 12 — CSP Reports Logged Without Blocking

Production emits `Content-Security-Policy-Report-Only`, logging alerts for unknown scripts while those scripts continue executing.

**Guided solution:** Report-Only only observes violations; migrate to enforcing CSP once genuine violations are resolved and tested. Violation reports can contain sensitive URLs, so enforce privacy and retention controls on the report collector.

### Exercise 13 — Nested Iframe Through Partner Site

`frame-ancestors https://partner.example.net` lets the partner embed the RP. However, an attacker embeds the partner page inside an attacker iframe, making the RP a nested grandchild.

**Guided solution:** Browsers evaluate **every ancestor** against `frame-ancestors`. Because the attacker origin is excluded, the RP iframe is blocked. Test nested chains in browser E2E, not solely the immediate parent.

### Exercise 14 — Third-Party Image Leaks URL Data

An RP page uses `/account?sessionToken=SECRET` and loads `<img src="https://tracking.vendor.example/pixel">`.

**Guided solution:** Never put session or access tokens in URLs; apply a restrictive `Referrer-Policy` and audit tracking privacy and cookies. `img-src` cannot stop allowed image fetches from exposing permitted headers once configured.

### Exercise 15 — Allowed Video Iframe Receives Access Token via `postMessage`

A parent sends `postMessage({type:"INIT", accessToken: "Bearer ..." }, "*")` to a vendor iframe "for convenience."

**Guided solution:** Never send credentials or tokens over `postMessage` without a reviewed authorization channel. Specify an exact `targetOrigin`, minimize payloads, and use backend-issued scoped/TTL capabilities where needed; receivers must validate `source` and `origin`.

## 28. Self-Assessment Questions

**Question 1.** Which header restricts which origins may embed an RP page?

**Answer:** CSP `frame-ancestors` on the response of the **embedded RP document**. `X-Frame-Options` supports `DENY` and `SAMEORIGIN` but lacks flexible partner origin allowlists like CSP.

**Question 2.** How do `frame-src` and `frame-ancestors` differ?

**Answer:** `frame-src` governs which iframe sources **a parent page may load**; `frame-ancestors` governs which **ancestors may frame a child document**. Both directions are enforced independently.

**Question 3.** Why shouldn't you use `X-Frame-Options: ALLOW-FROM https://partner.example` for authorization?

**Answer:** `ALLOW-FROM` is obsolete and inconsistently supported across modern browsers. Use exact-origin CSP `frame-ancestors` on the embedded route, avoid conflicting XFO headers, and define your browser support contract.

**Question 4.** Does allowing a page to be framed via `frame-ancestors` grant permission to read private data?

**Answer:** No. CSP controls rendering only; the backend must still authenticate the principal and verify object/tenant ACLs.

**Question 5.** When a vendor iframe is cross-origin, can the parent read its DOM via `contentWindow.document`?

**Answer:** Normally no, due to the Same-Origin Policy. Use `postMessage` with a minimal contract validating `origin`, `source`, and schema.

**Question 6.** Why is `event.origin.includes("vendor.example")` unsafe?

**Answer:** Substring matching admits attacker-controlled domains; enforce exact equality on scheme, hostname, and port, check `event.source`, and validate payload shape, action, and transaction ID.

**Question 7.** Should you send CSRF tokens or session cookies to a vendor iframe over `postMessage`?

**Answer:** Not by default. Those are sensitive RP secrets/credentials; if the integration requires data access, design a scoped, short-lived capability under a reviewed threat model.

**Question 8.** What is the hazard of using `allow-scripts allow-same-origin` on untrusted same-origin iframe content?

**Answer:** Sandboxing can lose isolation because same-origin scripts can interact with the parent/sandbox attribute. Isolate untrusted content onto a dedicated origin instead of combining both tokens casually.

**Question 9.** Does `SameSite=Lax` automatically send cookies in cross-site iframes?

**Answer:** Usually no, even though it can send on top-level cross-site safe GETs. Delivery also depends on `Domain`, `Path`, `Secure`, and browser privacy rules.

**Question 10.** Does `SameSite=None; Secure` guarantee third-party iframe cookies work in all browsers?

**Answer:** No. Third-party cookie blocking or partitioning can still apply; verify in real browsers and maintain compatible auth flows/fallbacks.

**Question 11.** Under which origin's privileges does an external `<script src>` execute?

**Answer:** Under the **origin of the document embedding the script**—loading a file from an external CDN does not sandbox it.

**Question 12.** What does SRI protect, and what does it leave unprotected?

**Answer:** SRI verifies downloaded bytes against a pinned digest; it does not prove approved code lacks bugs or malice, does not sandbox scripts, and does not cover dynamic secondary dependencies by itself.

**Question 13.** What extra requirements apply to cross-origin SRI?

**Answer:** `crossorigin` attributes and CORS-enabled CDN responses per browser rules, alongside matching exact bytes, hash, and version. Blocking a file whose CDN bytes changed without updating the hash is expected protection.

**Question 14.** What attributes should non-callback external popup links use?

**Answer:** `rel="noopener noreferrer"` on `target="_blank"` links where appropriate, or `window.open` with `noopener,noreferrer`, to prevent reverse tabnabbing and `Referer` leakage.

**Question 15.** Why might an OAuth popup not use `noopener` like an ordinary link?

**Answer:** Some flows require `window.opener.postMessage` from a same-origin completion page. `noopener` or COOP can sever that channel; design dedicated fallbacks while preserving OAuth `state`/`nonce`/PKCE.

**Question 16.** Should a parent receiving `LOGIN_COMPLETE` immediately assume the user is logged in?

**Answer:** No. Verify `event.origin` and `event.source`, then query an authenticated RP endpoint like `/api/me` to confirm the session established by server-side OAuth validation.

**Question 17.** Does CORS grant permission to frame an iframe?

**Answer:** No. Framing is controlled by parent `frame-src` and child `frame-ancestors`/XFO; CORS controls cross-origin JS response reading.

**Question 18.** How does COOP differ from COEP?

**Answer:** COOP controls opener and browsing context group isolation; COEP requires cross-origin subresources to opt in via supported headers. Neither replaces authentication or CSRF.

**Question 19.** Is CORP a user file authorization control?

**Answer:** No. CORP restricts certain cross-origin `no-cors` resource loads; the backend must still enforce user, tenant, and file ACLs.

**Question 20.** Why can a webhook be exempted from CSRF yet never left as an unprotected public POST?

**Answer:** Webhooks are server-to-server requests lacking browser session cookies, justifying narrow CSRF exemptions on the webhook path; however, requests must verify signatures, timestamps, replay protection, idempotency, and provider authenticity.

**Question 21.** Can a payment gateway return URL with `status=success` immediately mark an order paid?

**Answer:** No. Browser parameters can be forged; the backend must verify transaction status via trusted provider APIs or webhooks and reconcile order ID, amount, and currency.

**Question 22.** How does CSP Report-Only differ from enforcing CSP?

**Answer:** Report-Only records violation reports without blocking execution. Enforcement requires `Content-Security-Policy` plus real browser verification.

**Question 23.** Why verify XFO/CSP against the public URL rather than only internal Spring responses?

**Answer:** Proxies and CDNs can inject, strip, or rewrite headers, redirects, cookies, and caching; browsers enforce whatever **final response** arrives at the edge.

**Question 24.** Does a user holding a valid CSRF token automatically have permission to delete another tenant's report?

**Answer:** No. CSRF defends against forged cross-site requests, not unauthorized business actions; always enforce per-report and per-tenant ACLs.

**Question 25.** How can you tell whether an iframe was blocked by CSP or loaded without cookies?

**Answer:** Inspect Console and Network: CSP/XFO framing violations block rendering with console errors, whereas missing cookies let the server respond with 401, 302, or login HTML. Inspect child response headers, `Cookie` headers, `SameSite`/3PC behavior, and auth routing.

## Conclusion

**Embedded pages, popups, and third-party resources** span distinct HTTP and browser defense layers. An **iframe** runs in its own origin with DOM reads typically constrained by SOP; **CDN scripts** execute directly with the embedding page's full privileges; **popups** introduce browsing-context and `opener` rules; and **webhooks** run server-to-server outside browser CORS/CSRF threat models.

In Spring Security:

- Maintain **`X-Frame-Options: DENY`** and CSP `frame-ancestors 'none'` on pages not meant for framing, especially account and admin screens. When partner embedding is required, expose a **dedicated route** with an exact-origin CSP `frame-ancestors` allowlist and suppress conflicting XFO headers on that route alone.
- When the RP acts as a **parent** embedding a widget, verify parent `frame-src` and child **widget `frame-ancestors`/XFO**, followed by sandboxing, Permissions Policy, `SameSite`/third-party cookies, and messaging protocols.
- For `postMessage`, process messages only when `event.origin` and `event.source` match exact allowlists, validate schemas and allowlisted actions, and never execute message-supplied HTML/scripts or leak long-lived credentials.
- For OAuth/OIDC popups, enforce `state`/`nonce`/PKCE and server-side callback validation; let the parent receive only a notification and verify session state with the backend. Because `noopener` and COOP strengthen isolation at the cost of severing opener channels, test across browsers and support fallbacks.
- For third-party assets, maintain a vendor inventory, strict CSP, SRI/version pinning, and properly scoped CORS/CORP/COEP/COOP—never rely on `*` or disable headers site-wide to fix a single vendor.
- For session cookies in iframes, **`SameSite=Lax` does not ensure cookies reach cross-site embedded contexts**. Never weaken authentication or CSRF to make an iframe work; adopt an explicit auth/session/capability model and always enforce object-level authorization.
- For payment webhooks, narrow Spring CSRF exemptions to **the exact protocol POST endpoint**, backed by mandatory signature, anti-replay, and idempotency checks.

On **Servlet/Spring MVC**, configure `SecurityFilterChain`/`HttpSecurity` and test with `MockMvc`; on **Reactive/WebFlux**, use `SecurityWebFilterChain`/`ServerHttpSecurity` and `WebTestClient`. Both verify server-side headers and filter logic, while **browser E2E testing against public origins** confirms actual clickjacking defense, sandboxing, popups, `SameSite` cookies, and subresource enforcement.

The core principle of **SPRING_SECURITY_HTTP_PROTECTION** in the **Application Integration** chapter is: **grant embedding, messaging, and resource-loading privileges strictly where needed with verifiable least privilege, and never substitute browser policies for server-side authentication and authorization.**

## References

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): `X-Frame-Options`, CSP, HSTS, and response header configuration.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive header writers and `SecurityWebFilterChain`.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens for browser sessions and unsafe requests.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`/`WebSession`.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS preflight, filter ordering, and browser credentials.
- [MDN — Content-Security-Policy: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): who may embed a document.
- [MDN — Content-Security-Policy: frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): allowed iframe sources.
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): `DENY`, `SAMEORIGIN`, and `ALLOW-FROM` limitations.
- [MDN — HTML iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe): `sandbox`, `allow`, `loading`, and `referrerpolicy`.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): `targetOrigin`, `event.origin`/`source`, and security notes.
- [MDN — Window.open](https://developer.mozilla.org/en-US/docs/Web/API/Window/open): popups, `opener`, and browsing contexts.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): `script-src`, nonce/hash, reporting, and directives.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): integrity digests and `crossorigin`/CORS.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): COOP and opener/browsing context isolation.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): COEP and embedded resources.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): CORP and `no-cors` resource loads.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `SameSite`, `Secure`, `Partitioned`, and cookie scope.
- [MDN — Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API): scoped storage access in third-party contexts.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): controlling browser capabilities.
- [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html): `frame-ancestors`, XFO, and UI redressing.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): `postMessage` and web platform security.
- [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html): supply-chain risk and vendor controls.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF, `SameSite`, and defense-in-depth.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP safe methods and response semantics.
