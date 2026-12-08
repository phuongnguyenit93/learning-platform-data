# Drawing Browser Trust Boundaries

A browser trust boundary is the boundary between components that have different levels of trust, control, and data access in a web application. Drawing boundaries accurately helps the development team see where data flows, where credentials are sent, where code can execute, and where authorization checks must happen. This diagram serves as an input for threat modeling, cookie/CORS/CSP design, security testing, and incident response.

This exercise uses a customer portal with login, a BFF, an identity provider, a business API, a CDN, a payment iframe, and browser extensions. You will map out trust zones, mark data and credential flows, and then identify threats along with controls. The goal is to produce a diagram that others can use to audit the architecture, rather than merely drawing server boxes and connecting lines.

## 1. Expected Outcomes

After this exercise, you will be able to:

- Distinguish between origin, site, cookie domain, and trust boundaries.
- Identify which components run in the browser, which reside on the server, and who controls them.
- Diagram navigation, fetch/XHR, cookie, token, iframe, postMessage, service worker, and CDN resource flows.
- Mark sensitive data, credentials, entry points, and code execution locations.
- Explain which flows are affected by Same-Origin Policy, CORS, SameSite, CSP, and sandbox.
- Identify risks of XSS, CSRF, clickjacking, token theft, confused deputy, SSRF, and leaked cached data.
- Translate the diagram into test cases and a verification checklist.

The diagram must answer these questions: who sends the data, where is it sent, by what mechanism, which credentials are attached automatically, what does the receiving component trust, and what checks are performed before taking action.

## 2. System Context Used in the Exercise

An enterprise provides a customer portal at `https://portal.example.test`. Users log in to view their profiles and orders, and can then pay through a partner page embedded via an iframe.

The hypothetical architecture consists of the following components:

| Component | Address or Location | Role | Initial Trust Level |
|---|---|---|---|
| Browser tab | User's machine | Renders the portal, executes JavaScript, and sends requests | Untrusted |
| Portal frontend | `https://portal.example.test` | HTML, CSS, JavaScript, and customer UI | Code controlled by the portal team; input data remains untrusted |
| BFF | `https://portal.example.test/bff/*` | Manages sessions, checks CSRF/authorization, and calls server-side APIs | Trusted system component |
| Session store | Internal network | Stores opaque sessions, state, and token references | Highly trusted, requires restricted access |
| Identity provider | `https://login.identity.test` | Authenticates users and performs OAuth/OIDC | Trusted party per issuer configuration |
| Orders API | `https://orders.internal` | Provides order data | Accessible only from authorized networks/services |
| Payments iframe | `https://pay.partner.test` | Collects payment information and processes transactions | Independent partner; not in the same trust domain |
| Static CDN | `https://static.example-cdn.test` | Serves JavaScript, CSS, fonts, and images | Trusted based on release source and CDN configuration |
| Upload storage | `https://files.example-upload.test` | Serves user-uploaded files | Untrusted content |
| Service worker | Portal scope `/` | Caches resources and handles requests within its scope | Code published by the portal, runs in the portal origin |
| Browser extension | User's browser | Can read/modify the page according to granted permissions | Not controlled by the portal |

This is an illustrative model. The `.test` and `.internal` domains are not real service addresses. When doing this exercise for a real system, replace them with actual hostnames, ports, reverse proxies, CDNs, IdPs, and APIs; do not infer that a component is trusted solely from its domain name or network location.

### Business Flow

1. The user opens the portal over HTTPS.
2. The portal redirects the browser to the IdP to log in using the OAuth 2.0/OIDC Authorization Code Flow.
3. The BFF handles the callback, verifies the login result, and creates a server-side session.
4. The browser receives an opaque session cookie with `Secure`, `HttpOnly`, and an appropriate `SameSite` attribute.
5. The portal's JavaScript calls the same-origin BFF; the browser automatically sends cookies according to cookie rules.
6. The BFF verifies the session, checks authorization, and uses a server-side token to call the Orders API.
7. The user opens the payment screen; the portal embeds the Payments iframe.
8. The portal and iframe exchange status via `postMessage` following a defined contract.
9. The service worker may serve cached resources or forward requests within its scope.
10. The user's extension may interact with the page depending on permissions granted by the user.

## 3. Distinguishing Origin, Site, and Cookie Domain

Before drawing, define these concepts because they establish different boundaries.

**Origin** is defined by the tuple of scheme, host, and port. For example:

| URL | Origin | Comparison with Portal |
|---|---|---|
| `https://portal.example.test/home` | `https://portal.example.test:443` | Same origin as portal |
| `https://portal.example.test:8443/home` | `https://portal.example.test:8443` | Different origin due to port |
| `http://portal.example.test/home` | `http://portal.example.test:80` | Different origin due to scheme |
| `https://api.example.test/data` | `https://api.example.test:443` | Different origin due to host |
| `https://login.identity.test/` | `https://login.identity.test:443` | Different origin |

The Same-Origin Policy (SOP) restricts how a document or script interacts with and reads data from another origin. SOP does not prevent all cross-origin requests: the browser can still navigate, load images, submit forms, or send certain requests; whether JavaScript can read the response is governed by separate rules such as CORS.

**Site** is typically understood as a schemeful site: scheme plus registrable domain. Site is used in mechanisms such as SameSite cookies and Fetch Metadata. Two subdomains can have different origins yet belong to the same site. For example, `https://portal.example.test` and `https://api.example.test` are two different origins but are typically the same schemeful site. Therefore, SameSite cookies do not replace origin checks or CSRF tokens.

**Cookie domain** is the hostname scope to which a cookie can be sent. Cookies are not bound to an origin the way JavaScript origins work. A cookie without a `Domain` attribute is a host-only cookie. A cookie with `Domain=example.test` can be sent to matching subdomains, increasing the blast radius if a subdomain is compromised.

A host-only cookie using the `__Host-` prefix must have `Secure`, `Path=/`, and no `Domain`. For example:

```http
Set-Cookie: __Host-portal_session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie is restricted to the host that issued it. Do not put session IDs, access tokens, or permission information in URLs. An `HttpOnly` cookie cannot be read by JavaScript, but the browser still sends the cookie automatically when requests match cookie rules.

When drawing, record three attributes separately for each component: origin, site, and cookie scope. Do not merge them all into a single "same domain" label.

## 4. Identifying Trust Zones Before Drawing

A trust boundary appears whenever data or authority crosses a region with a different owner, security policy, or trust level. A boundary can exist between the browser and the server, between two origins, between the application and a provider, or between verified and unverified data within the same service.

Use the following zones for the exercise:

| Zone | Components | Conditions for Trust |
|---|---|---|
| TB-1: Browser runtime | Portal browser tab/document, iframe, service worker, cache, and extension | The device and all client data/requests are untrusted; page code executes in this zone |
| TB-2: Portal application tier | Web server and BFF endpoints published under the portal origin | Released server code is trusted; still verify every request, cookie, and browser-sent data |
| TB-3: Identity domain | IdP and callback endpoints | Trust the configured issuer; verify state/nonce/PKCE and tokens |
| TB-4: Internal service zone | Session store, token vault, Orders API, and token service | Authorized service identities only; verify principal, audience, scope, and business authorization |
| TB-5: Partner origin | Payments iframe and partner API | Trust per integration contract; verify messages and transactions |
| TB-6: Static delivery | CDN and release artifacts | Trust based on build/sign/release pipeline and cache controls |
| TB-7: Untrusted content | Uploaded files, images, documents, and user-generated content | Treat as untrusted data; isolate origin and handle by content type |

A component may reside in the same infrastructure yet still belong to a different trust zone. Conversely, two different hostnames may be administered by the same organization yet remain two separate origins requiring separate CORS/credential configurations. Trust boundaries are determined by control, data, and security assumptions; they are not merely network partition lines.

Distinguish origin from execution zone: a document with origin `https://portal.example.test` is downloaded and executed on the device in TB-1; `/bff/*` endpoints may share the same origin, but BFF code executes server-side in TB-2. Being same-origin lets the browser apply SOP/cookie rules consistently, but it does not turn the browser into a trusted server zone. Similarly, site isolation and renderer process sandboxes are browser implementation mechanisms; do not use them in place of authentication, authorization, or application-level data boundaries.

## 5. Drawing the System-Level Context Diagram

Start with a context diagram, placing only actors and systems that interact directly. Mark trust boundaries with subgraphs or borders, not color alone. Every arrow should be labeled with the protocol or key data.

```mermaid
flowchart LR
    U[User] -->|HTTPS navigation| B[Portal document in browser]
    subgraph TB1["TB-1 Browser runtime - untrusted"]
        B
        SW[Service worker]
        EXT[Browser extension]
        CACHE[(Browser cache)]
        B <--> SW
        SW <--> CACHE
        EXT -.->|Can interfere per permissions| B
    end
    subgraph TB2["TB-2 Portal application tier"]
        WEB[Portal web server]
        BFF[BFF endpoint]
    end
    subgraph TB3["TB-3 Identity domain"]
        IDP[Identity provider]
    end
    subgraph TB4["TB-4 Internal service zone"]
        SS[(Session store)]
        VAULT[(Token vault)]
        API[Orders API]
    end
    subgraph TB5["TB-5 Partner origin"]
        PAY[Payments iframe]
    end
    subgraph TB6["TB-6 Static delivery"]
        CDN[Static CDN]
    end
    subgraph TB7["TB-7 Untrusted content"]
        FILES[Uploaded files]
    end
    B -->|HTTPS document request| WEB
    WEB -->|HTML/JS response, portal origin| B
    B -->|Same-origin fetch + session cookie| BFF
    B <-->|Authorization redirect / callback| IDP
    BFF -->|Token exchange| IDP
    BFF -->|Session lookup| SS
    BFF -->|Server-side token| VAULT
    BFF -->|Bearer token / service identity| API
    B -->|Load scripts, CSS, fonts| CDN
    B -->|Embed cross-origin iframe| PAY
    PAY <-->|postMessage transaction status| B
    B -->|Load isolated user content| FILES
```

This diagram is a system map, not yet a complete data flow diagram. Add return paths, callback endpoints, and services that actually have data access. Do not connect the Browser directly to the Orders API if the architecture requires all requests to go through the BFF.

For a large system, draw the context diagram first, then create detailed diagrams for each flow handling sensitive data. Do not cram every route and header into a single diagram that becomes unreadable.

## 6. Detailing the Browser Zone and Data Flows

In the detailed diagram, separate the components inside the browser: top-level document, iframe, service worker, browser storage, cache, and extension. They have different privileges and code sources. The BFF, session store, and token vault must be placed in their respective server zones, even when the BFF shares the same hostname as the frontend.

```mermaid
flowchart TB
    subgraph DEVICE["TB-1: Browser on user device"]
        TOP["Top-level document<br/>portal.example.test"]
        DOM["DOM and JavaScript context"]
        SW["Service worker scope /"]
        BCACHE[("HTTP cache / Cache API")]
        EXT["Extension context"]
        IFRAME["Iframe document<br/>pay.partner.test"]
        TOP <--> DOM
        SW <--> BCACHE
        EXT -.->|Content script / extension API| DOM
        TOP -->|Embeds frame| IFRAME
        DOM <-->|Validated postMessage| IFRAME
    end
    subgraph APP["TB-2: Portal application tier"]
        BFF["BFF endpoint"]
    end
    subgraph INTERNAL["TB-4: Internal service zone"]
        SESSION[("Session store")]
        TOKEN[("Token vault")]
        ORDERS["Orders API"]
        BFF --> SESSION
        BFF --> TOKEN
        BFF --> ORDERS
    end
    subgraph IDENTITY["TB-3: Identity provider"]
        IDP["OIDC authorization server"]
    end
    DOM -->|Same-origin fetch + cookie| BFF
    BFF -->|Authorization Code exchange| IDP
    TOP <-->|Redirect to IdP / callback| IDP
    ORDERS -->|Business JSON| BFF
    BFF -->|Authorized and filtered JSON| DOM
```

On each flow, document at minimum:

- **Source and destination:** which component initiates, which component receives.
- **Direction:** request, response, redirect, event, or message.
- **Protocol:** HTTPS, fetch, form submit, cookie, OAuth/OIDC, postMessage, or service-to-service.
- **Credential:** session cookie, CSRF token, authorization code, access token, or service identity.
- **Data classification:** public, internal, personal, sensitive, or secret.
- **Validation:** where origin, session, token, schema, authorization, or message source is checked.
- **Failure behavior:** reject, redirect, fallback, retry, or audit log.

A request from the Browser to the BFF may automatically carry a cookie, but the browser does not prove that the user is authorized for the object ID in the URL. The BFF must verify the session, retrieve the principal from the server-side session, and check authorization for that object. A request from the BFF to the Orders API with a bearer token still requires audience/scope validation and business authorization.

## 7. Marking Credentials and Sensitive Data

Use consistent notation across the diagram. For example: `C` for credential, `S` for secret, `P` for personal data, `U` for untrusted input, and `A` for authorization decision. Do not include actual secret values in diagrams or documentation.

| Data | Where It Appears | Label | Rule |
|---|---|---|---|
| Session cookie | Browser cookie jar → BFF | C | Opaque, Secure, HttpOnly, appropriate SameSite; do not log |
| CSRF token | Frontend memory → BFF header | C | Bound to session/transaction; do not place in URL |
| Authorization code | IdP redirect → BFF callback | C | Single-use, short-lived, do not log query |
| ID token | IdP → BFF token endpoint | C | Verify signature, issuer, audience, expiration, and nonce |
| Access token | Token vault → Resource API | C | Keep server-side, minimal audience/scope, do not return to browser |
| Refresh token | Token vault ↔ IdP | S | Strictly protected, rotation, handle reuse and concurrency |
| Customer profile | Orders/Profile API → BFF → Browser | P | Check authorization, filter fields, appropriate cache policy |
| File upload | Browser → upload endpoint/storage | U | Validate content, MIME, size, and isolate origin |
| postMessage payload | Iframe ↔ portal | U | Validate origin/source/schema and transaction state |
| Browser telemetry | Browser → telemetry endpoint | U/P | Can be spoofed; minimize personal data |

Mark where data is created, verified, transformed, stored, and deleted. In particular, distinguish tokens visible to the browser from tokens that exist only server-side. If an access token appears in the portal's DevTools responses, the BFF diagram or implementation has a leak that needs investigation.

## 8. Analyzing SOP and CORS on the Diagram

SOP restricts reading data across origins. CORS is the mechanism by which a server declares which origins are allowed to read responses via the browser. When mapping CORS, specify which requests are simple requests, which require preflight, whether requests carry credentials, and which server returns the response headers.

| Scenario | Can Browser Send Request? | Can JavaScript Read Response? | What Needs Control |
|---|---|---|---|
| Portal calls same-origin BFF | Yes | Yes, per document privileges | Session, CSRF, authorization |
| Portal calls cross-origin API without CORS | Some request types can still be sent | Blocked from reading by CORS if policy disallows | Do not rely on CORS to prevent CSRF |
| Portal calls cross-origin API with appropriate CORS | Yes; preflight if needed | Yes per policy | Origin allowlist, credentials, method/header |
| Portal submits form to another origin | Possible | Normally script cannot read cross-origin response | CSRF and business behavior of receiving endpoint |
| Portal loads image from CDN | Yes | Can display; reading pixels via canvas has CORS conditions | Cache, release source, and CORS if canvas is needed |
| Partner iframe | Can embed if policy allows | DOM isolated by SOP | CSP frame-src/frame-ancestors, sandbox, postMessage |

If the browser needs to send cookies in a cross-origin CORS request, the client must enable credentials and the server must return a specific origin along with `Access-Control-Allow-Credentials: true`. `Access-Control-Allow-Origin: *` cannot be used for credentialed responses. If the response varies by reflected origin, `Vary: Origin` is needed so caches do not serve the wrong policy.

CORS does not verify that a user has business authorization. An origin permitted to read an API can still send requests with invalid data or access out-of-scope objects. The server must perform authentication and authorization independently.

## 9. Analyzing Cookies, SameSite, and CSRF

Cookies are managed and automatically sent by the browser based on domain, path, Secure, SameSite, expiry, and request context rules. The diagram must record where cookies are set, which hostnames receive them, which request types carry them, and which server validates the session.

Check the following cases:

- A host-only cookie for `portal.example.test` is not automatically sent to `api.example.test`.
- A cookie with `Domain=example.test` can be sent to matching subdomains, increasing the trust scope.
- `SameSite=Lax` generally allows cookies on safe top-level cross-site navigations, while restricting many subresource or cross-site POST requests; test the actual login flow.
- `SameSite=None` requires `Secure` and allows cookies in many cross-site contexts; corresponding CSRF defenses must be in place.
- `HttpOnly` prevents JavaScript from reading the cookie, but an XSS script can still call the BFF using the automatically sent cookie.
- `Secure` requires sending the cookie over HTTPS; it does not protect the cookie from scripts running in the origin if those scripts can make HTTPS requests.

Mark every state-changing endpoint such as changing email, creating orders, paying, adding/removing MFA, and logging out. For each endpoint, document the CSRF controls: synchronizer token or secure double-submit, Origin check, Fetch Metadata, and appropriate HTTP method. Do not use GET for state-changing operations.

Example diagram/request for an email change request:

```http
POST /bff/profile/email HTTP/1.1
Host: portal.example.test
Cookie: __Host-portal_session=<opaque-session>
Origin: https://portal.example.test
Content-Type: application/json
X-CSRF-Token: <session-bound-token>

{"email":"new@example.test"}
```

In the diagram, the cookie is a credential automatically sent by the browser; the CSRF token is additional proof explicitly sent by the frontend; the BFF checks both along with permission to change the email. CORS does not replace this check.

## 10. Drawing Iframes, Sandbox, and postMessage

An iframe creates a separate browsing context. If the iframe has a different origin, SOP prevents the parent from directly reading the frame's DOM and vice versa. Applications often need to exchange some state via `postMessage`, so a message contract must be designed instead of opening DOM access.

When embedding the Payments iframe:

- `frame-src` in the portal's CSP specifies which frame sources the portal is allowed to load.
- `frame-ancestors` in the payment page's CSP specifies which origins are allowed to embed that page.
- `X-Frame-Options` can support some older browsers; CSP `frame-ancestors` is the more flexible modern mechanism.
- The `sandbox` attribute on the iframe restricts capabilities of the embedded content. Grant tokens such as `allow-scripts`, `allow-forms`, or `allow-same-origin` only when the flow truly needs them.
- Do not combine `allow-scripts` and `allow-same-origin` for content sharing the parent's origin if doing so lets the content escape the sandbox's purpose.
- Do not trust message data just because it came from an embedded iframe; verify `event.origin`, `event.source`, schema, size, and transaction state.

Example of sending messages safely to an expected origin:

```javascript
const paymentFrame = document.querySelector("#payment-frame");
const paymentOrigin = "https://pay.partner.test";

paymentFrame.contentWindow.postMessage(
  {
    type: "PAYMENT_STATUS_REQUEST",
    version: 1,
    transactionRef: serverIssuedTransactionRef
  },
  paymentOrigin
);

window.addEventListener("message", (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== paymentFrame.contentWindow) return;

  const message = event.data;
  if (!message || typeof message !== "object") return;
  if (message.type !== "PAYMENT_STATUS") return;
  if (message.version !== 1) return;
  if (typeof message.transactionRef !== "string") return;
  if (message.transactionRef !== serverIssuedTransactionRef) return;

  // Validate schema and business state before updating the UI.
});
```

`targetOrigin` should be an exact origin; do not use a wildcard for frames with normal origins. The receiver must verify both `origin` and `source`, then validate the schema and transaction reference. Messages from the iframe are only signals; the final payment status must be verified via server-to-server communication or an authoritative API. Never finalize an order simply because the frame sent a "success" message.

For a sandboxed iframe with an opaque origin, `event.origin` may be the string `null`. In that case, you cannot authenticate it by comparing against a normal hostname. If communication is unavoidable, design a handshake using a short-lived random capability, verify `event.source`, bind the channel, and minimize message privileges. Avoid using `postMessage(..., "*")` as a convenient workaround.

## 11. Service Workers, Cache, and Extensions in the Trust Model

A service worker runs in the application's origin and can control requests within its registered scope. It can serve offline cache, handle fetch events, and affect the data the browser receives. Therefore, the service worker is a privileged component in the diagram. Document its script URL, scope, update process, and types of cached responses.

Do not cache responses containing sessions, tokens, or personal data without a per-user partitioning strategy and logout cleanup. The Cache API can persist across page loads and account switches. If the application supports multiple accounts on the same profile, inspect cache keys and purge behavior. The service worker should not accept commands from unauthenticated messages to fetch arbitrary URLs or data.

A browser extension may have content scripts running in an isolated world while still interacting with the page DOM. An extension with broad permissions can read visible content, modify the DOM, or observe requests according to granted permissions. The portal cannot treat an extension as code under its own control. During investigations, record extensions as a separate actor; do not place extensions in the application's trust zone merely because they run in the same browser.

CDN resources also require clear boundaries. Scripts loaded from a CDN and executed in a document run with the privileges of the document's origin. Hosting a script on a CDN hostname does not mean the script is confined to the CDN origin. Control the release pipeline, CSP, Subresource Integrity where appropriate, and CDN administration permissions. Do not serve untrusted HTML/SVG/uploaded files on the same origin that holds portal cookies and privileges.

## 12. Threat Analysis Across Each Trust Boundary

After drawing the diagram, list threats per flow. Use STRIDE or another threat modeling methodology to avoid omissions. The table below is a starting template.

| Boundary/Flow | Threat | Impact | Controls to Represent |
|---|---|---|---|
| Browser → Portal | XSS or input tampering | Script runs in portal origin, calling BFF under current session | Output encoding, sanitization, CSP, Trusted Types, server-side authorization |
| Browser → BFF with cookie | CSRF | Unintended state-changing request | SameSite, CSRF token, Origin/Fetch Metadata, proper HTTP method |
| Portal → IdP → callback | Login CSRF, code injection, or callback mix-up | Session bound to wrong account or transaction | State, nonce, PKCE, issuer/redirect URI allowlist, one-time code |
| BFF → Orders API | Confused deputy or over-privileged token | Reading/modifying data beyond user permissions | Minimal audience/scope, principal delegation, object-level authorization |
| Portal ↔ Payments iframe | Message spoofing or clickjacking | Spoofed payment status or tricking user actions | Origin/source/schema check, frame policy, server-side status verification |
| Browser → CDN | Script supply-chain compromise | Third-party code runs in portal origin | CSP, SRI, release/CDN governance, dependency review |
| Browser → Upload storage | Stored XSS or content sniffing | File opened as active content in portal origin | Separate origin, accurate MIME, nosniff, attachment/sandbox |
| Service worker → Cache | Cache poisoning or cross-account data | Serving stale responses or another user's data | Cache allowlist, cache key, purge, update integrity |
| Extension → DOM | Reading or modifying page data | Data leakage via malicious extension | Minimize displayed data, warn on unmanaged devices, check extensions in IR |
| BFF → Upstream URL | SSRF | BFF accesses metadata, localhost, or internal network | Upstream allowlist, DNS/IP validation, redirect control, timeout |

For each threat, also record the owner, exploitability, impact level, existing controls, test evidence, and missing actions. Do not assess risk based solely on the name of a control. For instance, having a CSP header does not prove the CSP is strict enough; having a CSRF token does not prove every state-changing endpoint checks it.

## 13. Practical Workflow: Drawing from System Level to Detailed Flows

Follow these steps. Each step produces a portion of the deliverable.

### Step 1: Inventory Actors and Assets

List users, browsers, extensions, portal frontend, BFF, IdP, session store, token vault, APIs, CDN, partner iframes, upload storage, and telemetry. Record the owner, hostname, environment, owned data, and access permissions. Separate external actors from services managed by the organization.

### Step 2: List Data and Credentials

Compile a list of session cookies, CSRF tokens, authorization codes, ID/access/refresh tokens, personal data, uploaded files, and inter-iframe messages. For each type, record creation source, storage location, transmission path, lifetime, who can read it, and how it is deleted.

### Step 3: Record Origin and Cookie Scope

For each document or endpoint accessed by the browser, record the scheme, host, and port. Identify the site, whether cookies are host-only or Domain cookies, SameSite, Secure, HttpOnly, Path, and expiration. Specify the CORS policy if the browser needs to read cross-origin responses.

### Step 4: Draw Trust Zones

Place components into zones based on control and security assumptions. Draw boundaries at browser/server, portal/IdP, portal/partner, portal/CDN, and trusted/untrusted content. Do not group systems into the same zone merely because they share a subnet if they have different owners or privileges.

### Step 5: Draw Flows and Add Labels

Draw requests, responses, redirects, events, and messages in their actual directions. On each line, note the protocol, credentials, data type, and validation at the destination. Use solid lines for requests/responses and dashed lines for events or optional flows; add a legend so readers understand the notation.

### Step 6: Place Control Points

Attach authentication, authorization, CSRF, CORS, CSP, sandbox, token validation, schema validation, rate limiting, logging, and cache policy checks to the exact component enforcing them. If a control sits at a reverse proxy or CDN, show that location explicitly.

### Step 7: Create Threat List and Tests

Walk through every trust boundary and ask: can data be spoofed, can it be read by another party, are credentials sent automatically, can redirects change the host, can messages be forged, can cache be reused across sessions? Convert every identified risk into a test case.

### Step 8: Review with Owners

Have the owners of frontend, identity, API, CDN, security, and partners confirm the diagram. Record the verification date, architecture version, and unverified assumptions. Trust boundary diagrams must be updated whenever a new origin, iframe, CDN, service worker, endpoint, or credential type is added.

## 14. Diagram Review Questions

Use the following questions during review:

**Browser and origin**

- Are scheme, host, and port recorded for every origin?
- Is "same site" confused with "same origin"?
- Are any browser components omitted, such as iframes, workers, cache, or extensions?
- Is any untrusted content served under the portal origin?

**Cookies and sessions**

- Which cookies are automatically sent by the browser? To which hostnames?
- Does any cookie have a broad Domain or unmanaged subdomains?
- Is the session ID rotated after login, MFA, or privilege elevation?
- Does logout revoke the session server-side or only delete the cookie?

**CORS and CSRF**

- Which cross-origin endpoints require CORS and why?
- Does credentialed CORS use a specific origin allowlist?
- Do state-changing endpoints have CSRF protection?
- Are any endpoints using GET to modify data?

**Iframes and messages**

- Which origins are allowed to embed portal pages? Which origins is the portal allowed to embed?
- Do iframes have minimal sandbox and allow permissions?
- Does `postMessage` specify a concrete `targetOrigin`, verify origin/source, and validate schema?
- Is payment status verified server-side?

**BFF and API**

- Does the browser ever see access tokens or refresh tokens?
- Can the BFF be steered to call arbitrary URLs?
- Does the Resource API verify audience, scope, and object-level permissions?
- Do responses contain unnecessary internal data or headers?

**CDN, files, and telemetry**

- Do CDN scripts run with the privileges of the portal document?
- Are uploads isolated to a separate origin or served as attachments?
- Could caches return data from an old session or another user?
- Is client telemetry treated as untrusted data?

## 15. Verification Using DevTools and HTTP Clients

The diagram must be verified against actual behavior. In DevTools:

1. Open the Network tab, enable Preserve log, and inspect the login redirect chain.
2. Inspect the callback response and verify the session cookie is set with the right attributes.
3. Verify browser → BFF requests carry the cookie, CSRF header, and Origin as designed.
4. Check response headers: CSP, HSTS, Referrer-Policy, Permissions-Policy, nosniff, cache directives, and CORS.
5. Open Application/Storage to inspect cookies, service worker registrations, and Cache Storage; do not copy secrets into documentation.
6. Inspect the frame tree, iframe origins, and message listeners in Sources.
7. Check the console for CSP violations, CORS failures, mixed content, and postMessage errors.
8. Use Network Initiator to determine which script or frame initiated a request.

You can use curl to inspect headers on the portal and representative routes:

```bash
curl -sS -D - -o /dev/null https://portal.example.test/
curl -sS -D - -o /dev/null https://portal.example.test/bff/api/profile
curl -sS -D - -o /dev/null https://portal.example.test/oauth/callback
```

The requests above are header-checking examples. Real callbacks typically require a valid state/code; calling them directly with curl may return errors and does not prove the entire OAuth flow. Use browser tests or a test harness with a mock IdP to verify redirects, state, nonce, PKCE, and cookies.

Do not use `curl -k` to conclude TLS is secure. Never put real cookies, bearer tokens, authorization codes, or CSRF tokens into command history, screenshots, or tickets. When testing requests with cookies, use test accounts and temporary credentials in a test environment; clean up the data afterward.

## 16. Trust Boundary Test Matrix

| ID | Test | Expected Result |
|---|---|---|
| TB-01 | Attempt to read cross-origin iframe DOM from portal | SOP prevents direct access |
| TB-02 | Cross-origin fetch without CORS allowlist | JavaScript cannot read the response |
| TB-03 | Send cross-site state-changing request with cookie | BFF rejects when CSRF proof is missing or Origin is invalid |
| TB-04 | Test portal cookie from another subdomain | Host-only/`__Host-` cookie is not sent to subdomains |
| TB-05 | Read session cookie from JavaScript | Cannot read when cookie is HttpOnly |
| TB-06 | Inject message from non-payment-partner origin | Listener rejects |
| TB-07 | Send message with valid origin but invalid schema/transaction | Listener rejects |
| TB-08 | Embed portal in a disallowed origin | `frame-ancestors` blocks |
| TB-09 | Load script outside CSP allowlist | Browser blocks and logs violation |
| TB-10 | Access HTML/SVG uploaded file from portal origin | File is isolated or served under safe policy |
| TB-11 | Use service worker cache after logout/user switch | Does not return data from the previous session |
| TB-12 | Send metadata or localhost URL to BFF proxy | BFF rejects and makes no outbound connection |
| TB-13 | Send another user's userId/tenantId to BFF | Authorization rejects |
| TB-14 | Upstream redirects to host outside allowlist | BFF does not follow redirect |
| TB-15 | Inspect logs and telemetry | No tokens, cookies, codes, or sensitive data outside allowlist |
| TB-16 | Check headers on redirects and error responses | Required headers remain present per policy |

Record the browser/version, environment, request ID, reproduction steps, expected result, actual result, and redacted evidence. If a test cannot be executed due to missing permissions or environment constraints, explicitly mark it as unverified rather than marking PASS.

## 17. Common Mistakes When Drawing Trust Boundaries

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Drawing a single "Browser" box | Omits iframes, service workers, cache, and extensions | Separate browsing contexts and components with distinct privileges |
| Treating all subdomains as same-origin | Origin depends on scheme, host, and port | Record origin tuples and sites separately |
| Treating CORS as authentication or CSRF protection | CORS controls cross-origin response reading | Enforce authentication, authorization, and CSRF on the server |
| Assuming HttpOnly prevents XSS | Scripts can still call endpoints using automatically sent cookies | Prevent XSS and limit endpoint privileges |
| Trusting messages from an iframe just because it is embedded | Messages can be spoofed or belong to the wrong transaction | Verify origin, source, schema, and verify server-side |
| Treating CDN scripts as outside the origin | Scripts execute with the privileges of the loading document's origin | Control pipeline, CSP, SRI, and CDN permissions |
| Placing file uploads on the portal origin | Active HTML/SVG can execute inside the portal trust zone | Separate site/origin and use MIME/attachment/sandbox |
| Ignoring service workers | Workers can intercept and cache requests within scope | Include workers, scope, and cache in the diagram |
| Drawing only request flows | Misses returned data, redirects, and side effects | Draw requests, responses, callbacks, and events |
| Not marking credentials | Unclear where tokens/cookies are created, stored, and transmitted | Mark credential types and verification points |
| Placing controls at the wrong layer | Unclear who enforces the policy | Place controls accurately at browser, BFF, proxy, IdP, or API |

## 18. Deliverables and Completion Criteria

A complete diagramming deliverable should include:

1. A system-wide context diagram with actors, origins, and trust zones.
2. A detailed browser diagram showing top-level document, iframes, service worker, cache, and extensions.
3. An origin/site/cookie scope table for components accessed by the browser.
4. A list of data and credential flows with classifications.
5. A threat/control table for each trust boundary.
6. A test matrix with results and evidence.
7. A list of assumptions, unverified items, owners, and review dates.

You can use the following rubric for self-evaluation:

| Criterion | Points |
|---|---:|
| Actors, origins, and trust zones are correctly identified | 20 |
| Request/response/redirect/message flows include direction and protocol | 20 |
| Cookies, tokens, sensitive data, and verification points are marked | 20 |
| Threats and controls are mapped to the right trust boundaries | 20 |
| Test cases include results, evidence, and verification status | 15 |
| Diagram includes legend, owner, version, and review date | 5 |
| **Total** | **100** |

A passing diagram must enable a reviewer to trace where credentials travel, where untrusted data is processed, who holds decision authority, and which tests prove controls work. If it only contains "frontend", "backend", and "database" boxes that cannot answer these questions, the diagram is not detailed enough for threat modeling.

## 19. Final Checklist

- [ ] Listed actors, browser contexts, services, third parties, and untrusted data.
- [ ] Recorded scheme, host, port, site, and cookie scope separately for each origin.
- [ ] Drawn top-level document, iframe, service worker, cache, and extensions.
- [ ] Drawn all requests, responses, redirects, callbacks, and postMessages.
- [ ] Marked cookies, CSRF tokens, authorization codes, access tokens, and refresh tokens.
- [ ] Documented authentication, authorization, schema validation points, and where decisions originate.
- [ ] Identified where SOP/CORS, SameSite, CSP, frame-ancestors, and sandbox apply.
- [ ] Assessed XSS, CSRF, clickjacking, SSRF, confused deputy, cache leakage, and supply-chain risks.
- [ ] Converted threats into test cases with expected results.
- [ ] Recorded owner, version, assumptions, and unverified items.

A browser trust boundary is a model of control and data flows. When a diagram accurately captures origins, credentials, browsing contexts, partners, and server-side check points, the team can use it to review designs, build tests, and spot architectural changes that could expand the attack surface.
