# Trust Model Between Browser, Application, and Third-Party Services

## Objectives and Scope

A modern Spring Security application rarely consists of only one server and one HTML page. Users may access an **SPA at one origin**, call an **API at another origin**, log in through an **Identity Provider (IdP)**, load assets from a CDN, open a payment partner's iframe, and traverse multiple **reverse proxies/gateways**. Every time data or privileges cross such a boundary, we must answer: **who can initiate the request, who may read the data, who authenticates identity, and who holds final decision-making authority?**

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, aimed at applying HTTP and browser protection layers in **Spring Security**: **CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection**, across both **Servlet** and **Reactive/WebFlux** stacks.

After this lesson, you can:

1. Draw a **trust boundary diagram** across the browser, JavaScript, BFF, API, IdP, CDN, iframes, webhooks, and proxies.
2. Distinguish **origin**, **site**, **same owning organization**, and **trusted**—four concepts that are not synonymous.
3. Evaluate each piece of evidence—such as **cookies, Bearer tokens, Origin, Sec-Fetch-Site, client IP, webhook signatures**—by its provenance and limitations.
4. Explain the distinct responsibilities of **SOP/CORS, SameSite, CSRF tokens, CSP, iframe sandboxing, TLS/HSTS, authorization, and OAuth2/OIDC**.
5. Design login, API call, and third-party integration flows following the **least privilege** principle without unintended privilege delegation.
6. Configure Spring Security Servlet/WebFlux and conduct boundary tests for valid, spoofed, unauthorized, and header-missing requests.
7. Diagnose deployment issues such as **OPTIONS 401/403**, unsent cookies, broken login callback redirects, overly broad CORS, spoofed proxy headers, and data leakage through iframes.

## 1. What Is a Trust Boundary and Why Model It?

A **trust boundary** is where data, commands, or privileges cross from one actor/control zone to another. What needs protection is not merely transport confidentiality, but also **actor authenticity**, **resource permissions**, and **intended use of data**.

Example order placement flow:

~~~text
Browser holds session cookie
  → Frontend sends POST /api/orders
  → Reverse proxy forwards request
  → Spring Security authenticates session
  → CSRF filter validates token
  → Authorization checks order-creation permission
  → OrderService validates business rules
  → Payment provider is requested to process payment
~~~

A correct decision at one layer does not prove every other layer is correct:

- **TLS** protects the connection to the endpoint; it does not prove the user actually intended to transfer money.
- **CORS** allows JavaScript from declared origins to read responses; it does not grant permission to edit someone else's order.
- **CSRF tokens** verify request intent in an auto-sent credential model; they do not replace resource authorization.
- **A validly signed JWT** is not enough: you must also verify issuer, audience, expiration, scopes, and permissions.
- **A validly signed webhook** is not enough to skip verifying transaction state or duplicate-event protection.
- **A valid Origin** does not mean the request is authenticated, and non-browser HTTP clients can declare Origin themselves.

For each path, document **protected assets**, **who can control inputs**, **trust conditions**, and **checks at the receiving end**.

### 1.1. Assets to Identify

| Asset | Examples | Compromise leads to |
| --- | --- | --- |
| **Identity** | User ID, session principal, IdP subject | User impersonation or account confusion. |
| **Credentials** | Session ID, refresh token, access token, API key | Session hijacking or unauthorized API calls. |
| **Private data** | Profiles, orders, addresses, transaction history | Information leakage via JavaScript, responses, logs, or caches. |
| **Business actions** | Money transfer, email change, data deletion | CSRF, privilege abuse, or duplicate processing. |
| **Trust configuration** | CORS allowlist, redirect URI, token signing keys, proxy list | Unintended expansion of trust boundaries. |
| **Connection metadata** | Host, Forwarded, scheme, source IP | Open redirects, malicious URL generation, HTTPS bypass, or IP spoofing. |
| **Integration state** | Payment status, webhook event, callback state | Spoofed events, replays, or order-state mismatch. |

### 1.2. An Overview Diagram

Suppose an e-commerce application uses a frontend, BFF, IdP, payment service, and CDN:

~~~mermaid
flowchart LR
    subgraph UA["User device and browser"]
      P["Document app.example.com"]
      JS["JavaScript + cookie jar"]
      P --- JS
    end

    subgraph EDGE["Enterprise-controlled perimeter"]
      RP["TLS reverse proxy / gateway"]
      BFF["BFF/session"]
      API["Spring Security API"]
      RP --> BFF
      BFF --> API
    end

    subgraph THIRD["Third-party services"]
      IDP["IdP auth.partner.test"]
      PAY["Payment provider"]
      CDN["CDN scripts/assets"]
    end

    JS -->|"HTTPS request + credentials per policy"| RP
    JS -->|"Browser redirect / OIDC"| IDP
    CDN -.->|"Script loaded into page"| P
    API -->|"Server-to-server credential"| PAY
    PAY -.->|"Signed webhook"| RP
~~~

The arrows represent **different security models**:

- Browser to BFF: typically uses **session cookie + CSRF**.
- Browser to IdP: **front-channel navigation/redirect** and flow-binding parameters.
- API to payment provider: **server-to-server** with service credentials, never exposed to the frontend.
- Payment provider to webhook: verifies **signature + freshness/replay + idempotency**, never relying on CORS.
- CDN to page: normal script loading can run code with **the app document's privileges**, unless deliberately isolated.

**Single corporate ownership does not mean every origin, subdomain, and partner should be granted the same privileges.**

## 2. Origin, Site, Organization, and Trust Level

### 2.1. Same-Origin Does Not Mean Business Authorization

For regular HTTP/HTTPS:

**Origin = (scheme, host, port)**

~~~text
https://app.example.com             → origin A
https://app.example.com:8443        → origin B
https://api.example.com             → origin C
http://app.example.com              → origin D
~~~

B, C, and D all differ from A in at least one component. The **Same-Origin Policy (SOP)** restricts code in one origin from reading the DOM/responses of another origin in applicable contexts.

However, **same-origin is not authentication**: an XSS script inside app.example.com can execute within the application's origin; the server must still check session, permissions, and business rules. SOP is a browser boundary, not an authorized user list.

### 2.2. Same-Site Is Broader Than Same-Origin

For regular hosts, **schemeful site** is determined from scheme and **registrable domain** (per the Public Suffix List). Example:

~~~text
https://app.example.com  → site https://example.com
https://api.example.com  → site https://example.com
https://evil.example.com → site https://example.com
https://outside.test     → site https://outside.test
http://app.example.com   → site http://example.com
~~~

The first three HTTPS URLs are **same-site yet different origins**. That matters for **SameSite cookies**, yet does not prove evil.example.com is a trusted source. A subdomain may be operated by a partner, vulnerable to DNS takeover, or compromised.

| Relationship | Characteristics | Key point to remember |
| --- | --- | --- |
| **Same-origin** | Same scheme, host, port | JavaScript can usually read same-origin responses, yet server authorization is still required. |
| **Cross-origin, same-site** | Different origin, same schemeful site | CORS is required for JS to read responses; SameSite cookies may be eligible to be sent. |
| **Cross-site** | Different schemeful site | Can involve navigations/forms/embedded assets; SameSite cookies and CORS apply by request type. |
| **Same provider/org** | Two endpoints owned by one company or cloud account | Does not automatically make them same-origin, same-site, or equal in privilege. |
| **Conditionally trusted** | Allowlisted origin, client ID, service, or proxy | Granted **specific scopes and flows only**, never unlimited privileges. |

Do not compute registrable domains by taking the "last two labels" of a hostname: public suffixes like **co.uk** require proper handling. Port does not participate in site comparison, yet participates in origin.

### 2.3. Even the Internal Network Is Not Trusted by Default

A service on a private IP or behind a gateway must not skip authentication just because a call comes from the same network. Network segmentation, mTLS, and firewall policies help, yet internal requests can still come from a compromised host, misconfigured proxy, or over-privileged service.

Every API must define **which principals may call**, **intended token audience**, **scopes/roles**, and **resource-level permissions**. This continues the trust boundary from the browser into backend systems.

## 3. What the Browser Manages vs. What Clients Can Self-Declare

In a request, know **which headers ordinary JavaScript is allowed to set** and **which headers the browser generates itself**. Still, servers must never treat browser-generated headers as absolute anti-spoofing proof, because non-browser clients can send arbitrary HTTP requests.

### 3.1. Source Signals and Credentials

| Signal / credential | Who typically supplies it in a browser? | What should the server use it for? | What must never be inferred |
| --- | --- | --- | --- |
| **Origin** | Computed by browser from request context. | CORS evaluation and optional CSRF origin checks. | That it is user identity; that non-browser HTTP clients cannot forge it. |
| **Referer** | Browser per referrer policy; may be truncated/omitted. | Supplementary source signal. | That the header is always present or reflects the full URL. |
| **Sec-Fetch-Site/Mode/Dest** | Browsers supporting Fetch Metadata. | Classify request context, support resource isolation. | That same-site means safe, or headers cannot be forged outside browsers. |
| **Session cookie** | Selected by browser per cookie policy. | Look up session and authenticate if session is valid. | That the user intentionally initiated every request carrying the cookie. |
| **Authorization: Bearer** | App actively attaches token; browsers also have other auth mechanisms. | Verify token, issuer/audience/scope/permissions. | That header presence means the token is valid. |
| **X-Tenant-Id / X-User-Id** | Typically supplied by client or gateway. | Hint data, or trusted info under separate controlled provenance. | That client-declared values grant access to that tenant/user. |
| **X-Forwarded-For/Proto/Host** | Proxy may add; external clients can also send. | Use only after establishing a trusted proxy chain. | That anything named X-Forwarded is trustworthy. |

Example request:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Cookie: __Host-session=opaque
X-Tenant-Id: tenant-42
Content-Type: application/json

{"productId":42}
~~~

The server must verify the session, check CSRF for state-changing operations, verify access permission to tenant-42, and validate order data. **X-Tenant-Id** never substitutes for tenant permissions in the security context.

### 3.2. Browsers Control Certain Headers, Yet Do Not Authenticate for the Server

JavaScript in normal pages cannot arbitrarily alter **Cookie, Host, Origin, Content-Length**, or **Sec-** prefixed headers via the Fetch API. Browsers also control sending HttpOnly cookies and preflight headers.

Conversely, a non-browser HTTP client can try:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com" \
  -H "Sec-Fetch-Site: same-origin" \
  -H "X-Tenant-Id: tenant-admin"
~~~

Clients like curl are not constrained by website JavaScript's **forbidden request headers** rules the way a browser is. Therefore **CORS and Fetch Metadata** are not an authentication mechanism for HTTP clients in general.

### 3.3. Trust at Least Privilege

A suggested model:

~~~text
Browser-supplied signals:
  Origin / Sec-Fetch-Site
    → Can support origin/CSRF policy; does not authenticate principal

Authentication proof:
  Valid session / valid OAuth2 access token
    → Identifies principal and granted authorities

Business request:
  tenantId / orderId / amount
    → Requires object-level authorization and business validation

Final outcome:
  Execute only if every required condition holds
~~~

Good security never tries to "turn" a header into proof substituting for missing checks.

## 4. Browser ↔ Application Boundary: Sessions, Cookies, and CSRF

### 4.1. Cookies Are Credentials the Browser Can Send Automatically

A server can create a session cookie:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A valid **__Host-** cookie requires Secure, Path=/, and no Domain; it has host-only scope. **HttpOnly** prevents normal JavaScript from reading the session ID via document.cookie, yet does not prevent the browser from sending the cookie when conditions match.

A request created by **another website** can still reach the server; whether the cookie is sent depends on SameSite, request type, target URL, and other conditions. The browser does not know which requests were genuinely authorized by the user to change balances or cancel orders.

### 4.2. CORS and CSRF Solve Two Different Questions

| Mechanism | Question it answers | What it does not replace |
| --- | --- | --- |
| **CORS** | Which origins' JavaScript may read cross-origin responses and send certain request types? | Authentication, authorization, CSRF tokens. |
| **CSRF token** | Did a state-changing request using auto-sent credentials go through a valid token-issuing app flow? | Resource ownership checks, complete XSS prevention. |
| **SameSite cookie** | In which same-site/cross-site contexts should the browser send the cookie? | CORS, CSRF tokens; protection from untrusted same-site subdomains. |
| **SOP** | May code from one origin read/interact with data from another origin? | Does not block every form, navigation, or resource-loading request. |
| **Authentication** | Which principal is associated with the request? | Does not confirm every credentialed action was user-intended. |
| **Authorization** | What may the principal do on a specific resource? | Does not replace CSRF confirmation in session-based applications. |

Example POST form from outside.test:

~~~html
<form action="https://app.example.com/api/orders/42/cancel" method="POST">
  <button type="submit">Submit</button>
</form>
~~~

The form can be sent by the browser without a **CORS preflight**, even when outside.test is not allowed by CORS to read the response. If valid cookies are sent, the server must still verify the CSRF token and permissions.

**Never use GET for state-changing actions**: SameSite=Lax cookies are typically sent on cross-site top-level GET navigations. If GET /transfer or GET /logout actually changes state, CORS and SameSite will not fix that design flaw.

### 4.3. Cross-Origin SPA and Cookie-Based API

Suppose frontend is at https://app.example.com and API is at https://api.example.com. The two hosts are typically **same-site yet cross-origin**.

~~~javascript
// Example where the app is permitted to use session cookies with the API.
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Could not read profile: " + response.status);
}
const me = await response.json();
~~~

For JavaScript to read credentialed responses, the API must return a matching CORS policy:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Do not** use wildcard Allow-Origin with Allow-Credentials true for responses read with credentials. Never reflect every Origin and enable credentials. Even with valid CORS, cookies may still not be sent due to Domain/Path/Secure/SameSite or third-party cookie policies.

### 4.4. Preflight Differs from the Actual Request

A JSON POST with an X-CSRF-TOKEN header typically triggers an OPTIONS preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Preflight **usually carries no session cookie**. CORS must be processed before filters that might reject OPTIONS for lacking a session. Yet once the actual POST is sent, it **must still pass authentication, CSRF token, and authorization checks**.

Having a valid Allow-Origin on preflight does not guarantee the browser can read **the actual POST response**: the actual response must also satisfy CORS. A POST may have already created an order on the server before the browser blocked JavaScript from reading the result. Never retry a transaction solely because you saw a CORS error.

### 4.5. Backend-for-Frontend (BFF) Reduces Some Token Exposure Surface

In a **Backend-for-Frontend** architecture, the browser typically holds only a session cookie with the BFF, while the BFF keeps access tokens/service credentials on the server to call backends or other services:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Same-origin BFF
    participant A as Backend API
    B->>F: GET /orders + session cookie
    F->>F: Verify session / permissions
    F->>A: HTTPS + server-stored access token
    A->>A: Validate token audience/scopes
    A-->>F: Permitted data
    F-->>B: Response for user
~~~

Benefit: **access tokens do not necessarily have to be exposed to JavaScript** or stored in localStorage. Yet a BFF does not make CSRF disappear: session cookies from browser to BFF can still be sent automatically. Keep **CSRF protection, SameSite, authentication, authorization, session invalidation, and TLS**.

Never turn a BFF into a proxy that "forwards any URL from the frontend", as that can lead to **SSRF** or unintended API access expansion.

## 5. Application Page ↔ Third-Party Script Boundary

When app.example.com's HTML embeds a script:

~~~html
<script src="https://cdn.partner.test/widgets/v3/widget.js"></script>
~~~

code loaded from the CDN typically **executes within app.example.com's document context**, not sandboxed by default to cdn.partner.test's origin. A legitimate or compromised script can access DOM/storage accessible to the document's own code, call same-origin APIs, and make requests with the browser's privileges.

This is a **code execution delegation decision**, not merely a network asset loading decision.

### 5.1. Three Integration Models with Different Trust Levels

| Model | Third-party privileges | When to consider |
| --- | --- | --- |
| **Direct script embedding** | Runs inside the document; can hold broad page privileges. | Only for code audited and trusted to that level. |
| **Cross-origin iframe** | Separate document with SOP; communicates only via permitted channels. | Widgets, checkouts, standalone forms, content that should not get DOM access. |
| **Server-to-server API** | No script running in browser; privileges based on backend service credentials. | Business integrations needing API keys or sensitive data kept server-side. |

Never choose direct script embedding merely for implementation convenience if the partner does not need access to your application's DOM.

### 5.2. Governing Script Sources

Mitigations:

- Inventory every third-party script and the **minimum data scope genuinely needed**.
- Pin versions, control updates, and avoid unreviewed auto-updates.
- Use **Subresource Integrity (SRI)** for static assets where appropriate, so browsers verify content matches an approved hash.
- Configure **CSP script-src** allowing only necessary sources/patterns; prefer nonces/hashes for inline scripts where design fits.
- Consider sandboxed iframes instead of full-privilege scripts when a partner only needs to render a widget.
- Monitor script errors and network activity; limit exporting sensitive data to third parties.

Illustrative SRI structure (hash is only a placeholder):

~~~html
<script
  src="https://cdn.partner.test/widget/v3/app.js"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_HASH"
  crossorigin="anonymous"></script>
~~~

SRI detects **downloaded content differing from the pinned content**; it does not guarantee an originally approved dependency has no malicious behavior. When intentionally upgrading versions and updating hashes, still review the content and supplier trust.

### 5.3. CSP Restricts Resources, Does Not Grant Identity

An illustrative CSP policy for frontend HTML:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.example.com; frame-src https://checkout.partner.test; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

The policy above allows connecting to the API and embedding the checkout iframe from designed sources, without automatically permitting scripts from arbitrary CDNs. Tailor it to legitimate app features. Never open wildcards or 'unsafe-inline' just to silence errors without assessing risk.

**CSP takes effect for the document receiving the policy.** If frontend HTML is served from app.example.com, putting CSP only on api.example.com's JSON responses does not automatically protect HTML at app.example.com.

CSP is only one defense layer. You still need **context-aware output encoding, safe DOM APIs, sanitization for permitted HTML, Trusted Types when supported**, dependency governance, and server-side authorization.

## 6. Iframe ↔ Parent Boundary: Isolation and Controlled Communication

A cross-origin iframe typically has **its own origin** and is subject to SOP: parent code cannot automatically read a cross-origin iframe's DOM or storage; iframe code likewise cannot arbitrarily read the parent's DOM.

Yet iframes are not automatically completely safe. The parent may display third-party content; **sandbox, Permissions-Policy, frame-src, frame-ancestors, and postMessage** options govern much of the interaction surface.

### 6.1. Embedding Iframes with Least Privilege

Example of an informational widget requiring no scripts or forms:

~~~html
<iframe
  src="https://widgets.partner.test/receipt-preview"
  sandbox=""
  referrerpolicy="no-referrer"
  title="Receipt preview">
</iframe>
~~~

An **empty sandbox** enables a strong set of restrictions; widgets may require specific permissions to function. Never blindly add every flag just to "make it work"; grant only evaluated permissions.

A widget needing scripts might require:

~~~html
<iframe
  src="https://widgets.partner.test/widget"
  sandbox="allow-scripts"
  referrerpolicy="strict-origin-when-cross-origin"
  title="Partner widget">
</iframe>
~~~

This is only an example. Many real widgets require forms, popups, or other features; each added flag must be reviewed. Be especially cautious with combining **allow-scripts** and **allow-same-origin** when embedded content could be same-origin with the parent, as that can negate much of the sandbox's benefit in those cases.

**Important note on opaque origins:** When an iframe has sandbox="allow-scripts" **without allow-same-origin**, the embedded document normally carries an **opaque origin**; messages emitted from it may appear with **event.origin equal to "null"**, rather than the iframe URL's origin. Never treat origin "null" as a trusted source; it cannot identify a partner. The URL-based event.origin check example in the next section applies to iframes **whose real origin is preserved** (e.g. a cross-origin iframe not forced into an opaque origin by sandbox). If choosing an opaque-origin iframe, design a dedicated communication protocol, limit exchanged data, check event.source and message structure, and never send secrets based solely on "null". For postMessage sent **to** an opaque origin, a regular origin URL cannot serve as an exact targetOrigin; any choice using wildcard must be strictly evaluated and must never transmit sensitive data.


### 6.2. postMessage: Sending to the Exact Target Origin

When a parent wants to communicate with a cross-origin iframe:

~~~javascript
const targetOrigin = "https://widgets.partner.test";
const iframe = document.querySelector("#partner-frame");

iframe.contentWindow.postMessage(
  { type: "PING", requestId: "req-42" },
  targetOrigin
);
~~~

Use a **specific targetOrigin** for sensitive information; never use "*" merely for convenience. On the receiving side, check **event.origin**, **event.source**, and schema:

~~~javascript
const allowedOrigin = "https://widgets.partner.test";
const expectedWindow = document.querySelector("#partner-frame").contentWindow;

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;
  if (event.source !== expectedWindow) return;

  if (event.data?.type === "STATUS_UPDATED" &&
      typeof event.data.status === "string" &&
      event.data.status.length <= 80) {
    document.querySelector("#status").textContent = event.data.status;
  }
});
~~~

This is an example for **a parent receiving messages from an iframe** and displaying text status. If the example were on the iframe side, origin and expectedWindow would swap according to sender/receiver roles. For sensitive data, also consider user session, message correlation, and server-side transaction state.

Never use **postMessage as the sole authorization mechanism** for state-changing requests: message payloads can be sent wrongly by a legitimate yet compromised sender, or replayed. The server still needs authentication/authorization and business validation.

### 6.3. Policy for Allowing Embedding Differs from Policy for Embedding Others

- **CSP frame-src** on the parent page restricts **which iframes the parent may load**.
- **CSP frame-ancestors** on the target page's response restricts **which pages may embed the target page**.
- **X-Frame-Options** is an older mechanism to restrict framing of a document.
- **Permissions-Policy** can restrict browser features usable inside a document/iframe by context.

Do not confuse frame-src with frame-ancestors. To prevent a checkout page from **clickjacking**, configure frame-ancestors or equivalent on **the checkout page itself**. A parent cannot unilaterally declare permission to embed a page if the target page forbids it.

### 6.4. Third-Party Cookies and Iframes

A cross-site iframe may have third-party cookies restricted by the browser, even when using **SameSite=None; Secure**, depending on browser policies and context. Some environments support **cookie partitioning/CHIPS** or the **Storage Access API** under specific conditions.

Never rely on the assumption that a third-party iframe will always see the user's session on the provider's site. Test on target browsers; avoid putting tokens into query strings just to bypass cookie restrictions because URLs can leak via logs/history/Referer.

## 7. Application ↔ Identity Provider Boundary: OAuth2/OIDC

When an application delegates login to an **Identity Provider (IdP)**, it must not blindly trust every redirect or token passed through the browser. Verify **registered client, IdP endpoints, redirect URI, state, PKCE, issuer, audience, lifetime, and user identity**.

Example:

~~~text
Browser:   https://app.example.com
Backend:   https://app.example.com
IdP:       https://identity.partner.test
Callback:  https://app.example.com/login/oauth2/code/partner
~~~

Suppose the Spring Security application acts as an **OAuth2 Client/OIDC Relying Party**, using the authorization code flow. A simplified flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant APP as Spring App (OAuth2 Client)
    participant IDP as Third-party IdP
    B->>APP: Request login
    APP->>APP: Generate state/PKCE and store flow context
    APP-->>B: Redirect to authorization endpoint
    B->>IDP: Authorization request
    IDP->>IDP: Authenticate user/consent if applicable
    IDP-->>B: Redirect callback?code=...&state=...
    B->>APP: Callback code + state
    APP->>APP: Verify state / callback context
    APP->>IDP: Back-channel token request with code + PKCE
    IDP-->>APP: Token response
    APP->>APP: Verify ID token/issuer/audience/nonce if OIDC
    APP-->>B: Establish application session
~~~

### 7.1. Front-Channel and Back-Channel Are Not Equivalent

- **Front-channel** through the browser: authorization requests, redirects, and callbacks. The browser transports data via URLs; it is not where a client secret belongs.
- **Back-channel** server-to-server: exchanging the authorization code for tokens when the backend acts as the OAuth2 Client; client secrets or private keys reside only on the trusted server side when client type permits.
- **Application session** after login: the app may create a session cookie independent of the IdP's session cookie. Logging out of the app and logging out of the IdP are **two different actions** and must be designed around SSO/single-logout requirements.

Never pass access tokens, refresh tokens, or client secrets in callback URLs just for the frontend to read, since URLs can appear in browser history, logs, analytics, or Referer.

### 7.2. State, PKCE, and Nonce Protect Different Boundaries

| Mechanism | Role | Does not mean |
| --- | --- | --- |
| **state** | Binds the authorization response to the request initiated by the client, helping prevent login CSRF and flow swapping. | Token is already signed and grants API access. |
| **PKCE** | Binds the authorization code to the client that started the flow via code verifier/challenge. | No need to verify redirect URI, tokens, or permissions. |
| **OIDC nonce** | Binds the ID token to the client authentication session when requested and validated per spec. | Can skip state or audience checks. |
| **redirect URI allowlist** | Prevents codes/tokens from being sent to arbitrary endpoints. | Automatically validates a tampered callback payload. |
| **ID token validation** | Verifies issuer, audience, signature, expiry, and protocol conditions. | ID token automatically becomes an access token usable for every API. |

**OIDC ID tokens** serve to authenticate the user to the client. **OAuth2 access tokens** serve to access resources per audience/scopes. Never use an ID token as a Bearer token for arbitrary APIs merely because it contains sub and is signed.

### 7.3. A Validly Signed Token May Still Not Be Intended for Your Application

An access token validly signed by the IdP yet having **another service's audience** must not be accepted by the orders API. When validating tokens, verify:

- **iss (issuer)** matches the configured trusted issuer.
- **aud (audience)** includes the target API per contract.
- **exp, nbf, and related timestamps**, with properly managed clock skew.
- **signature/algorithm/key** from a trusted source; never accept client-chosen algorithms or keys arbitrarily.
- **scopes/authorities**, and client identity if required.
- **Business-layer authorization**, e.g. a user may view only orders belonging to their tenant.
- **Revocation/rotation** or lifetime policies matching the actual token type.

A token with scope **orders:read** must not be allowed to call **POST /api/orders/{id}/cancel** merely because Spring Security verified the signature.

### 7.4. Redirects / Open Redirects Are a High-Risk Area

If an application accepts an arbitrary next parameter and redirects after login:

~~~text
/login?next=https://untrusted.test
~~~

it can become an **open redirect** or aid phishing. Never use user-supplied URLs as redirect targets without strict policy. When returning users to a pre-login page, prefer validated internal paths or an allowlist of genuinely required origins/routes.

When integrating an IdP, callback URLs must be registered accurately with the provider and bound to the specific OAuth2 Client flow. Never "enable wildcard CORS" on callbacks to fix redirect errors: **OIDC login flows rely on navigations and protocol validation**, not every step being an XHR needing CORS.

### 7.5. IdP Cookies and Application Cookies Are Two Independent Sessions

A user may log out of app.example.com while still holding a session at identity.partner.test; the next login may be quickly re-authenticated by the IdP without re-entering a password, depending on policy. Conversely, an expired IdP session does not necessarily invalidate the application session immediately.

Design must decide:

1. Does logout sign out of only the application or also the IdP?
2. Does the IdP support front-channel/back-channel logout?
3. Does the application session have an upper limit independent of the IdP?
4. Are server-held access/refresh tokens revoked or cleared per policy?
5. When an account is disabled at the IdP, how quickly does the application update permissions?

Never rely on the browser deleting one cookie to claim **all related sessions across services have been revoked**.

## 8. Backend ↔ Third-Party Service Boundary

When an application calls payment, shipping, CRM, email, or sensitive data APIs, explicitly define **where credentials live** and **what permissions the token/service account holds**.

### 8.1. Never Put Service API Keys in Browser JavaScript

Configuration to avoid:

~~~javascript
// DO NOT DO THIS: sensitive service key inside frontend bundle.
const API_KEY = "server-secret-example";
await fetch("https://payments.partner.test/charge", {
  headers: { "X-API-KEY": API_KEY }
});
~~~

Any data shipped to JavaScript or a browser-downloaded bundle can be extracted by users/adversaries with page access. Minifying or obfuscating code **does not keep keys secret**.

A better flow:

~~~text
Browser → POST /api/orders (session + CSRF + permissions)
   → Spring API validates business rules and server-side prices
      → Server calls provider over HTTPS using server credentials
         → Provider authenticates credentials and performs restricted action
      → Server reconciles state and records transaction
   → Browser receives authorized status
~~~

The frontend must never supply **final prices, provider permissions, or service API keys** as trusted facts. The backend must retrieve prices/transaction terms from trusted server sources and recompute before calling the provider.

### 8.2. Service Credentials Are Not User Sessions

A service account may be authorized to call a provider, yet must not be permitted to execute arbitrary actions on behalf of users without matching **delegation/authorization context**.

Common models:

| Model | When appropriate | Boundary to verify |
| --- | --- | --- |
| **OAuth2 client credentials** | Service calling service as an application identity. | Service scopes/audience and permissions; do not treat as user consent. |
| **On-behalf-of / token exchange** | Backend calling a service on behalf of a user when protocol/infra supports it. | User, client, audience, and delegated permissions bindings. |
| **mTLS** | Authenticating client-service connections in controlled networks. | Certificate identity, certificate lifecycle; still enforce API authorization. |
| **Service-specific API key** | Provider integrations supporting keys. | Store secrets server-side, least-privilege scope, rotation, audit, no log leakage. |

**Never forward browser session cookies verbatim** to an external partner API. Application-issued session cookies usually mean nothing to the provider and can accidentally leak credentials.

### 8.3. Server-to-Server Does Not Need Browser CORS

Example backend using WebClient to call a provider API:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

class PaymentGatewayClient {
    private final WebClient webClient;

    PaymentGatewayClient(WebClient.Builder builder, String paymentBaseUrl) {
        this.webClient = builder.baseUrl(paymentBaseUrl).build();
    }

    // Illustrative method; credentials must be securely configured
    // on the backend and attached per provider contract.
}
~~~

A WebClient running on the server **is not blocked by browser SOP/CORS**. Adding Access-Control-Allow-Origin on the provider does not solve service-to-service authorization. What matters is **TLS, provider authentication, timeouts, retries/idempotency, response validation, permissions, and secret storage**.

Never pass arbitrary user-supplied base URLs into WebClient. If a backend endpoint accepts a client-specified URL or hostname and fetches resources, assess **Server-Side Request Forgery (SSRF)**.

### 8.4. SSRF: The Backend Has Broader Network Reach Than the Browser

An endpoint like:

~~~text
GET /api/preview?url=https://somewhere.example
~~~

if it lets the backend fetch any client-supplied URL, can be abused to reach **cloud metadata services, internal corporate services, or admin endpoints** unreachable by an external browser.

Mitigations:

- Use destination/host allowlists and URL types tailored to business purpose rather than allowing arbitrary addresses.
- Block loopback, link-local, private, or internal IP ranges when architecture disallows them; mind DNS resolution and redirects.
- Disable or strictly govern redirects, non-HTTP/HTTPS protocols, ports, IPv6, and DNS rebinding.
- Enforce network egress policies at infrastructure level, not merely URL string checks.
- Cap response size, timeouts, content types, and avoid reflecting internal responses back to the browser.
- Never treat a request as safe merely because JavaScript validated the URL before sending it to the backend.

No single hostname string check suffices against all SSRF variants.

### 8.5. Webhooks Are Service Requests, Not Browser Requests

Providers typically notify events via HTTP POST to an application webhook endpoint:

~~~http
POST /webhooks/payment HTTP/1.1
Host: app.example.com
Content-Type: application/json
X-Provider-Signature: provider-specific-signature
X-Provider-Timestamp: provider-specific-timestamp

{"eventId":"evt-42","type":"payment.succeeded","orderId":"o-42"}
~~~

**Headers and payload above are only illustrative**; each provider has its own webhook verification contract. A valid webhook must be verified using:

1. **Signature/HMAC or actual provider authentication mechanism**, over the exact **raw request body** and fields specified by the provider.
2. **Freshness/timestamp** and anti-replay if supported by the protocol.
3. **Event ID / idempotency** to avoid processing the same event multiple times.
4. **Business state**: allow order state transitions only under valid rules, verifying order, amount, and currency.
5. When needed, **re-query the provider over an authenticated server-to-server channel** for sensitive or anomalous events.
6. Logs/audits that omit secrets, full signatures, or unnecessary personal data.

Never rely on **Origin, Referer, or CORS** to authenticate webhooks. Providers send server-to-server, not browser JavaScript subject to SOP. IP allowlists can supplement, yet do not replace signatures when the provider supports event signing.

### 8.6. Webhook CSRF Decisions Must Match the Authentication Mechanism

A webhook carrying no user session cookies and using independent signatures has a **different threat model from a session-backed form POST**. You may configure a **narrow CSRF exception** for that exact webhook endpoint, **after** implementing signature, timestamp, replay, and idempotency verification. Never disable CSRF across all of /api/** or the entire application just because one webhook needs to accept POSTs.

Distinguish clearly:

- **Webhook endpoints**: authenticated via service secret/signature; never trust browser cookies.
- **User-facing APIs**: authenticated via user/session or access token, object-level authorization, with CSRF when credentials are sent automatically.
- **Public status/read-only endpoints**: may use no session, yet still need data scoping and abuse protection.

## 9. Reverse Proxy/Gateway ↔ Spring Security Boundary

In production, many deployments follow this path:

~~~text
Browser --HTTPS--> Reverse Proxy / WAF
                     |
                     | Internal HTTP or HTTPS
                     v
                  Spring Boot
~~~

The proxy may terminate TLS, route URLs, enforce host rules, and forward connection metadata. Spring Boot behind a proxy needs the external scheme/host to generate accurate redirects or cookies, yet **must trust only information supplied by trusted proxies**.

### 9.1. Forwarded and X-Forwarded-* Require Source Control

Example:

~~~http
Forwarded: for=198.51.100.10;proto=https;host=app.example.com
X-Forwarded-For: 198.51.100.10
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
~~~

If clients can set these headers themselves and the proxy forwards them without stripping/overwriting, the backend can be misled into trusting:

- **Scheme** as HTTPS even though the initial request did not use TLS.
- **Host** chosen by an attacker, corrupting redirects, email links, or callbacks.
- **IP** self-declared by an attacker, bypassing rate limiting or IP allowlists.
- Other metadata used for origin checks or cookie configuration.

Principle: **establish a trusted proxy list, block direct backend access where needed, and sanitize headers at the edge**.

### 9.2. The Host Header Is Not Proof of Domain Ownership

The **Host** header is part of HTTP/1.1 routing; HTTP/2 and HTTP/3 use an equivalent authority pseudo-header. Browsers usually populate values matching the URL, yet direct HTTP clients can send any Host they choose.

If a server uses an unchecked Host to generate password-reset URLs:

~~~text
https://{request-host}/reset?token=...
~~~

an untrusted host can cause **Host header poisoning**. Determine valid public hosts from trusted edge/configuration rather than blindly reading request headers.

### 9.3. HTTPS and HSTS

**TLS** protects confidentiality/integrity of the connection to an endpoint authenticated via TLS. **HSTS** instructs browsers to prefer HTTPS once the host's policy is known.

Example response over HTTPS:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Use **includeSubDomains** only after verifying every relevant subdomain supports HTTPS, as it can break legitimate HTTP-only services not yet upgraded. HSTS does not protect non-browser HTTP clients ignoring browser policies, nor does it prove user permissions; nor does it replace CSRF, authorization, or token protection.

With TLS-terminating proxies, ensure **the backend hop has proper network boundaries**, forwarded headers are trusted properly, and Secure cookies/redirect URLs accurately reflect the external scheme.

### 9.4. HTTP Firewall and Handling Non-Standard Requests

Spring Security provides an HTTP firewall to filter or normalize malformed requests/URL-boundary bypass attempts per configuration and stack. However, **the HTTP firewall does not replace a WAF, proxy controls, authentication, or authorization**.

Watch out for:

- URLs/paths with unusual percent-encodings or inconsistent delimiters.
- Method/path parsing mismatches between proxy and backend.
- Duplicate headers or request shapes that could cause **HTTP request smuggling** if layers parse framing differently.
- OPTIONS preflights blocked at the gateway before reaching CORS configuration.
- HTTP↔HTTPS redirects or host switches causing cookies/CORS and callbacks to behave unexpectedly.

Never relax the HTTP firewall arbitrarily just to let an unusual URL through. Identify the root cause and ensure **every layer interprets requests consistently**.

### 9.5. Forwarded Headers Example in Spring Boot

In an environment with trusted proxies that sanitize relevant headers, Spring Boot can be configured with:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

This is only an option for processing forwarded headers, **not a mechanism that automatically verifies proxies**. Before enabling in production, lock down network paths, proxy configuration, host allowlists, and strip headers set by external clients.

## 10. Map of Security Headers and the Boundaries They Govern

| Mechanism | Primary boundary | Example scenario |
| --- | --- | --- |
| **SOP** | Ability of code from origin A to read/control data of origin B | External JavaScript cannot freely read account DOM in the app. |
| **CORS** | Server-granted permission for JavaScript to read cross-origin responses | Frontend SPA reading a cross-origin JSON API. |
| **CSP script-src** | Allowed script sources and execution modes in a document | Restricts inline/CDN scripts and lowers XSS exposure. |
| **CSP connect-src** | Destinations browsers may connect to from a document | Allows SPA to fetch only approved APIs and services. |
| **CSP frame-src** | Where a document is allowed to load iframes from | Parent embeds only the approved checkout provider. |
| **CSP frame-ancestors** | Which parents may embed this document | Account page cannot be iframed on arbitrary websites. |
| **X-Frame-Options** | Legacy anti-framing policy | Mitigates clickjacking on applicable pages. |
| **CORP** | Restricts certain cross-origin no-cors resource loads | Private assets should not be embedded from external sites. |
| **COOP/COEP** | Isolates browsing contexts and requires cross-origin resource opt-in for certain modes | Apps requiring specific cross-origin isolation. |
| **Referrer-Policy** | How much source info is transmitted via Referer | Avoids leaking sensitive paths/params to partners. |
| **Permissions-Policy** | Permissions to use specific browser features | Widgets do not need camera or microphone access. |
| **HSTS** | HTTPS policy for a host on browsers that received HSTS | Limits unintended plain HTTP access. |
| **X-Content-Type-Options: nosniff** | Restricts MIME-type sniffing on applicable resources | Reduces misinterpreting content types into unwanted scripts. |
| **Cookie Secure/HttpOnly/SameSite** | How cookies are stored/read/sent | Narrows session exposure and contextual CSRF risk. |
| **CSRF token** | Verifies state-changing actions when credentials are sent automatically | Unintended form POSTs from external sites are rejected. |
| **Authentication/authorization** | Identity and permissions at the receiving end | A user with a valid token still cannot edit someone else's order. |

These mechanisms are not interchangeable. For example:

- CORS allowing JSON reads **does not prove** the user is authorized to view that order.
- CSP frame-src on the parent **does not replace** frame-ancestors on the embedded page.
- HSTS protects HTTPS selection; it **does not stop** an XSS script inside the page.
- HttpOnly shields cookies from document.cookie; it **does not stop** same-origin code from calling APIs with the session.
- CORP/COOP/COEP can affect browser integrations, yet **do not replace CSRF tokens**.

## 11. Decision Playbook for Trust Levels per Flow

To avoid ad-hoc security decisions, establish a **trust contract** for each path:

| Flow | Who is a potentially untrusted source? | Evidence to verify | Permitted action |
| --- | --- | --- | --- |
| Browser → BFF read profile | Browser/client, URL inputs | Valid session, profile read permission, GET method | Read only the principal's own profile. |
| Browser → API change password | Browser, scripts, external sites | Session, CSRF, permissions, re-auth if needed, password policy | Update only the valid account. |
| SPA → cross-origin API | Browser origin and user | CORS allowlist + session/token + CSRF if applicable + authorization | Serve responses only to permitted origins and authorized users. |
| HTML frontend → CDN script | CDN/dependencies | Trusted source, pinned version, SRI/CSP when used | Execute approved code only. |
| Parent → partner iframe | Third party | Origin/sandbox/permissions, postMessage schema | Render widget without exposing unnecessary DOM/secrets. |
| App → IdP login | Redirects/front-channel, IdP response | state, PKCE, nonce if OIDC, issuer/audience/signature/expiry | Authenticate user and create app session. |
| Backend → payment provider | Service config and transaction data | TLS, service credentials, URL allowlist, amount validation | Request only authorized transactions. |
| Payment webhook → backend | External HTTP client, potentially spoofed | Signature, raw body, timestamp, event ID, provider state | Update transaction status per business state machine. |
| Proxy → Spring Boot | Proxy headers / client spoofing | Trusted proxy chain, host allowlist, TLS boundary | Accept only established scheme/host/IP. |
| Service A → Service B | Potentially compromised service | mTLS/token audience/scope, per-service authorization | Perform least-privilege scoped operations. |

During reviews, each row should have an owner, negative tests, and failure detection. **"Trusting a partner"** is meaningful only when translated into verifiable, bounded technical controls.
## 12. Spring Security Servlet: Enforcing the Browser ↔ API Boundary

Example for **Spring Security 6.x on Servlet/Spring MVC**, with these assumptions:

- Frontend at **https://app.example.com** is permitted to call the cross-origin API via CORS.
- The application uses **session cookies** for user requests, so **CSRF protection is preserved**.
- API lives under **/api/** and opens only required methods/headers.
- HTML pages served by the app must carry **CSP** set by whoever serves the HTML.
- A signed webhook uses a **separate path**, not relying on browser sessions or CORS.

### 12.1. SecurityFilterChain for Session/CORS/CSP

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletTrustBoundarySecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; " +
                                        "script-src 'self'; " +
                                        "connect-src 'self' https://api.example.com; " +
                                        "object-src 'none'; " +
                                        "base-uri 'self'; " +
                                        "frame-ancestors 'none'; " +
                                        "form-action 'self'")))
                // Keep default CSRF for session/cookie applications.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "Authorization"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**Meaning along the trust boundary:**

1. **CORS** allows only listed origins to read cross-origin responses. The server still authenticates every protected request.
2. **CSRF** applies by default to state-changing methods in session-based applications. Keep it rather than disabling it for SPAs or cross-origin frontends.
3. **CSP** restricts script sources, connections, embedded objects, and framing of the page itself per policy. It does not verify user login.
4. **formLogin** is an example application authentication mechanism; it does not mean OIDC or any IdP is integrated.
5. **CORS on /api/** does not automatically open webhooks or other system resources.
6. **Max-Age** is the preflight cache lifetime per server response; browsers may apply their own caps.

An important deployment detail: if **frontend HTML resides on a separate web server** and Spring only serves JSON APIs, CSP on the API **does not directly protect the frontend HTML document**. Place CSP on **app.example.com's HTML responses** or the corresponding edge configuration.

This snippet assumes authentication providers/sessions are configured as needed. It omits SPA CSRF token issuance, fine-grained resource authorization, HTTPS reverse proxy settings, and IdP registration; those must be added per architecture.

### 12.2. Servlet Cookies/Sessions

A Spring Boot 3.x example for the application's session cookie:

~~~yaml
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        name: __Host-session
        path: /
        secure: true
        http-only: true
        same-site: lax
~~~

These values are **examples**, not mandatory lifetime policies. With the **__Host-** prefix, browsers require **Secure, Path=/**, and **no Domain**. If the app serves plain HTTP in development, use a separate profile rather than disabling production's HTTPS cookie policy.

**HttpOnly** stops normal JavaScript from reading the session ID; it does not stop same-origin XSS code from calling APIs or stop the browser from sending cookies during CSRF. Combine XSS defenses, CSRF, timeouts, and session invalidation accordingly.

### 12.3. OAuth2/OIDC Login Is an Additional Option, Not CORS

If the application wants login via an IdP, use Spring Security's **oauth2Login** instead of form login, after registering clients and redirect URIs properly:

~~~java
// Illustrating one part inside HttpSecurity configuration:
http.oauth2Login(Customizer.withDefaults());
~~~

You need **spring-security-oauth2-client** and matching client/provider metadata: issuer URI or endpoints, client ID, client secret when required by client type, IdP-permitted redirect URI, and scopes. Configure these via secret management and environment config—never commit client secrets to the repository.

Spring Security handles many parts of authorization code flow, state, and OIDC token validation per configuration; applications must still verify exact versions, client registrations, logout, session policies, and business permissions. **Never use wildcard CORS or skip callback validation just to make login succeed.**

### 12.4. CSRF Token Endpoint for Session-Using SPAs

With Spring MVC, an illustrative endpoint can expose the token from the active CSRF mechanism:

~~~java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(CsrfToken token) {
        return Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken());
    }
}
~~~

Depending on Spring Security configuration, tokens may be issued/stored per repository and **deferred/masked CSRF token** handling. Verify how the frontend receives and sends the token properly. Never generate a random string in JavaScript and expect the server to accept it.

The token endpoint should not be cached unexpectedly and **must not be readable by arbitrary origins with credentials**. Evaluate whether the endpoint requires authentication and bind tokens to sessions per your chosen model.

Valid frontend example:

~~~javascript
const tokenResponse = await fetch("https://api.example.com/api/csrf", {
  credentials: "include"
});
if (!tokenResponse.ok) throw new Error("Failed to obtain CSRF token");

const csrf = await tokenResponse.json();

const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});

if (!response.ok) {
  throw new Error("Order creation rejected: " + response.status);
}
~~~

In an environment with appropriate **CORS and session cookies**, the JSON/custom-header POST usually goes through an OPTIONS preflight. **A passing preflight does not waive CSRF**; the actual request must still be checked by Spring Security.

### 12.5. Isolating the Webhook Boundary Instead of Disabling CSRF API-Wide

When receiving webhooks, if the endpoint is authenticated by an independent provider signature and does not use browser session cookies, you can define a **narrow CSRF exception**:

~~~java
// Example of a conditional setting inside HttpSecurity:
http.csrf(csrf -> csrf
        .ignoringRequestMatchers("/webhooks/provider"));
~~~

This is **only the CSRF matcher part**, not a complete webhook system. A webhook must reach the signature verifier (e.g., via a dedicated chain/route) and be rejected if the signature is invalid; meanwhile, user APIs must keep authentication and CSRF per policy.

**Never treat permitAll alone as meaning "the webhook is safe"**. permitAll only means Spring Security authorization does not block requests at that matcher; **the webhook verifier** must still validate raw body, signature, timestamp, anti-replay, and business logic.

If no webhook is needed, add no CSRF exceptions. Only configure exceptions when an actual service-authenticated endpoint exists.

### 12.6. Webhook Controller Must Validate Before Updating Data

An interface illustrating processing order:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class PaymentWebhookController {
    private final ProviderWebhookVerifier verifier;
    private final PaymentEventService paymentEvents;

    PaymentWebhookController(
            ProviderWebhookVerifier verifier,
            PaymentEventService paymentEvents) {
        this.verifier = verifier;
        this.paymentEvents = paymentEvents;
    }

    @PostMapping("/webhooks/provider")
    ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Provider-Signature") String signature,
            @RequestHeader("X-Provider-Timestamp") String timestamp) {

        // Must use the exact algorithm/signing string specified by the provider.
        verifier.verifyOrThrow(rawBody, signature, timestamp);

        // Service must still deduplicate and verify order/amount/status.
        paymentEvents.processVerifiedEvent(rawBody);
        return ResponseEntity.noContent().build();
    }
}
~~~

**ProviderWebhookVerifier and PaymentEventService** are application-implemented abstractions, not built-in Spring classes. This pattern illustrates **verification order**, not a working HMAC verifier: follow the provider's webhook signing specification, especially raw-byte signing, timestamps, and signature encoding.

Record event IDs and process **idempotently** with proper transactions/queues per design, since providers may retry webhooks and deliver events out of order.

## 13. Spring Security Reactive/WebFlux: Preserving Equivalent Boundaries

Browsers do not alter SOP/CORS/cookie/CSP enforcement just because the backend uses Reactive. Spring Security WebFlux uses **ServerHttpSecurity**, **SecurityWebFilterChain**, and CORS classes in the **reactive** package.

### 13.1. WebFlux Configuration with Session and CORS

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveTrustBoundarySecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth -> auth
                        .pathMatchers("/public/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; " +
                                        "script-src 'self'; " +
                                        "connect-src 'self' https://api.example.com; " +
                                        "object-src 'none'; " +
                                        "base-uri 'self'; " +
                                        "frame-ancestors 'none'; " +
                                        "form-action 'self'")))
                // Keep default CSRF for cookies/WebSession.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(
                List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN", "Authorization"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This is an **alternative to the Servlet configuration**, never used simultaneously just to include both frameworks.

Similarities:

- Must restrict CORS origins/methods/headers strictly to requirements.
- OPTIONS preflight usually carries no session cookie, so CORS must be processed before filters that might reject unauthenticated requests.
- CSRF remains important when browsers automatically send cookies/WebSession on state-changing operations.
- CSP and security headers must be attached to **the HTML document responses** actually loaded by the browser.
- Server-to-service webhooks require independent verification, never relying on CORS.

Differences:

- WebFlux uses **WebSession** and reactive security filters.
- CORS sources come from **org.springframework.web.cors.reactive**, not Servlet sources.
- CSRF token exposure and session repositories may use asynchronous publishers.
- Do not use HttpSession or HttpServletRequest directly in the reactive stack.

### 13.2. WebSession Cookies over HTTPS

Example configuring the WebSession cookie ID:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveCookieConfig {
    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("__Host-session");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax"));
        return resolver;
    }
}
~~~

This is the **WebSession** cookie on WebFlux, not JSESSIONID configured via Servlet's server.servlet.session.*. If the app uses Spring Session Reactive or already has a custom WebSessionIdResolver, clarify bean ownership to avoid conflicting configs.

**Do not equate cookie expiry with server-side session validity**. WebSessionStore/session repositories have independent timeouts and policies; logout must invalidate the server-side session via the proper mechanism.

### 13.3. OAuth2 Login and Resource Server on WebFlux Have Distinct Roles

When WebFlux acts as an OAuth2 Client supporting browser login, consider **oauth2Login** after registering client/provider per rules. When WebFlux acts as a Resource Server API accepting Bearer tokens, use **oauth2ResourceServer** and an appropriate token validator.

These are **two distinct roles**. One application can play both roles, yet must clearly separate chains, endpoints, cookies/sessions, token audiences, and CSRF. Never disable CSRF across all cookie-authenticated endpoints merely because the app also acts as a Resource Server.

Example Resource Server configuration in an isolated chain (illustrative):

~~~java
// Inside a SecurityWebFilterChain dedicated to token APIs:
http.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
~~~

Configure decoder/issuer/JWK source and an **audience** validator alongside other checks. This snippet does not automatically mean every signed access token may call every API. For sensitive endpoints, verify **scopes/authorities and object-level permissions**.

### 13.4. Reading WebFlux Headers Does Not Prove Authorization

Inside a reactive handler/filter with **ServerWebExchange exchange**:

~~~java
String origin = exchange.getRequest()
        .getHeaders().getFirst("Origin");
String fetchSite = exchange.getRequest()
        .getHeaders().getFirst("Sec-Fetch-Site");
String tenantId = exchange.getRequest()
        .getHeaders().getFirst("X-Tenant-Id");
~~~

These values are merely **observable request data**. Principal must come from Spring Security authentication; tenantId must be authorized against the authenticated user. Never use **Sec-Fetch-Site: same-origin** to bypass authorization, because non-browser clients can declare that header themselves.

## 14. Testing Trust Boundaries from Browser to Server

To evaluate a system, testing "login succeeds" and "API returns 200" is insufficient. You must test **requests from disallowed sources**, **missing or invalid credentials**, **valid tokens lacking permissions**, **preflights**, **redirects**, **iframes**, and **proxy layers**.

Run tests only against **environments and resources you are authorized to test**; use dummy data and endpoints that never trigger real payments, deletions, or emails.

### 14.1. Layer-by-Layer Test Matrix

| Scenario | What to observe | Expected outcome per trust contract |
| --- | --- | --- |
| Official frontend reads JSON API. | Origin, Cookie/Authorization, CORS response. | Only valid origins and authorized users can read data. |
| Frontend not in allowlist. | OPTIONS/actual response and browser messages. | Not granted CORS permission to read credentialed data. |
| Origin contains substring e.g. example.com yet is not allowed. | Access-Control-Allow-Origin. | Must not pass via substring matching. |
| Cross-origin GET with Authorization. | OPTIONS and Access-Control-Request-Headers. | Preflight evaluates Authorization; API still verifies actual token. |
| Cross-origin POST with session yet no CSRF. | Actual request and security logs. | Rejected by CSRF protection before business mutation. |
| POST with CSRF yet user lacks permission. | HTTP status and resource state. | Rejected by authorization. |
| Request from untrusted same-site subdomain. | Sec-Fetch-Site, Origin, cookie. | Never treat same-site as full trust proof. |
| External page tries to embed account page. | frame-ancestors/X-Frame-Options and Console. | Sensitive page cannot be framed if policy forbids it. |
| postMessage from disallowed origin. | event.origin/source and UI state. | Message is ignored; sensitive data is not updated. |
| OAuth callback with wrong state or redirect URI. | Authentication flow. | No user session created from a callback unbound to a valid flow. |
| Validly signed token with wrong audience. | JWT validator, API response. | API rejects tokens not intended for it. |
| Webhook with wrong signature or duplicate event. | Signature, event log, and business state. | No erroneous updates; valid events handled idempotently. |
| Proxy receives client-spoofed Forwarded. | Host/Proto/IP seen by Spring. | Client cannot override trusted proxy-supplied values. |
| CSP blocks unapproved script source. | HTML response and CSP Console. | Script does not execute in the document when policy forbids it. |

### 14.2. DevTools: Observing Both Preflight and Actual Requests

At **https://app.example.com**, with API **https://api.example.com**, execute GET and POST requests in a test environment:

~~~javascript
const readResponse = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
console.log("GET status", readResponse.status);

// csrfToken must be issued by the app per the real CSRF mechanism.
const writeResponse = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
console.log("POST status", writeResponse.status);
~~~

In **Network/Console/Application → Cookies**:

1. Identify **initiating URL**, page origin, and whether the target URL redirects.
2. Check whether **OPTIONS preflight** occurred, with which Origin and Access-Control-Request-Method/Headers, and which status it returned.
3. Check whether the actual request **was sent**, and whether Cookie and Authorization matched expectations.
4. Check whether the actual response had valid **Access-Control-Allow-Origin**, Allow-Credentials, and Vary headers.
5. Check whether **server 401/403** came from session, CSRF, or authorization; do not assume every browser-masked error is CORS.
6. Check **Cookie SameSite, Secure, HttpOnly, Domain/Path** and why the browser blocked any cookie.
7. If CSP reports errors, inspect **the frontend HTML document's CSP**, not only headers on JSON responses.

**Never immediately retry a payment or order-creation POST when fetch reports a CORS error**. The server may already have executed the transaction while the browser blocked reading the response. Check order state and idempotency first.

### 14.3. curl Tests CORS Policy, Yet Does Not Enforce SOP

In a test environment, simulate an allowed preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Try a disallowed origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com.attacker.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

The address **app.example.com.attacker.test** is a **different** origin from app.example.com and must not bypass the allowlist just because it contains example.com. Responses to disallowed origins **must not grant CORS access** per application policy; exact rejection status depends on layer.

**curl does not enforce SOP, CORS, SameSite, or third-party cookie behaviors like a browser**. It only reveals the actual HTTP response from the server. Also test end-to-end in a real browser.

### 14.4. Testing IdP Callbacks and Redirects

In an IdP integration test environment:

- Log in normally from the app and verify **state/PKCE/nonce** per configured flow.
- Verify callbacks with missing or wrong state do not create sessions.
- Verify **redirect URI** cannot be switched to an arbitrary host via client input.
- Verify ID tokens from another issuer, another audience, or expired are rejected.
- Verify the app session is still revoked per logout policy even if the browser still holds an IdP session.
- Observe re-login links: do not assume automatic IdP re-login means the app failed to clear its own session.

Never place client secrets or access tokens in publicly shared DevTools screenshots or logs. Fake-token tests must run against a test IdP/issuer you control, not a partner's production environment.

### 14.5. Testing Webhooks

With an authorized **test event** from the provider or test harness:

1. Verify a **valid signature on the raw body** is accepted.
2. Alter one byte of the body after signing in the test environment: the request must be rejected by the verifier.
3. Use an expired timestamp per policy: the request must not be processed if the protocol checks freshness.
4. Replay the same event ID: the application must not process the transaction multiple times.
5. Verify an event with a mismatched order ID or amount does not mutate someone else's order.
6. Verify the webhook cannot be validly triggered using only browser cookies/Origin/CORS headers.
7. Verify the webhook route is appropriately protected in routing/networking and has abuse controls.

Never write a signature verifier by guessing provider headers. Use the provider's **official specification and standard test vectors** when implementing.

### 14.6. MockMvc: CSRF and Authorization Are Two Independent Conditions

In Servlet, you can use **spring-security-test**. The example below assumes **POST /api/orders** exists and the authenticated test principal is authorized to create orders when CSRF is valid:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TrustBoundaryMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void postWithInvalidCsrfIsRejected() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithValidCsrfMayProceed() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("tester"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":42}"))
            .andExpect(status().isCreated());
    }
}
~~~

**201 Created is an illustrative expectation for the test controller**, not a guarantee for every app. Real tests must also cover an unauthorized user even with a valid CSRF token, requests belonging to another tenant, and verifying data stays unchanged after rejected calls.

### 14.7. WebTestClient: Same Principles on WebFlux

Illustrative snippet inside a test with **webTestClient** configured with the application and security filter chain:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient
    .mutateWith(mockUser("tester"))
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isForbidden();

webTestClient
    .mutateWith(mockUser("tester"))
    .mutateWith(csrf())
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isNoContent();
~~~

This is an **illustrative snippet** assuming the endpoint returns 204 when the user is authorized and passes CSRF and business checks. Do not treat test csrf() as a way for production clients to generate valid tokens on their own.

### 14.8. Comparing 401, 403, CORS, CSP, and Redirects

| Symptom | Boundary to check | Action to take |
| --- | --- | --- |
| Browser holds cookie, yet API returns 401. | Cookie not sent, server session expired, wrong token, or auth chain. | Inspect Network Cookie, session store, auth logs. |
| POST carries cookie yet returns 403. | CSRF token, permissions, or business rules. | Read filter/authorization logs; do not rush to disable CSRF. |
| OPTIONS returns 401/403, POST never appears. | CORS filter/gateway blocks preflight. | Check CORS ordering, Origin, method/header allowlists. |
| POST returns 200/201, yet frontend reports CORS. | Actual response CORS or proxy altering headers. | Check actual response and business state; avoid duplicate retries. |
| CORS is valid, yet browser cannot call API. | CSP connect-src, Mixed Content, DNS/TLS, redirects. | Check Console, request URL, and document headers. |
| Browser blocks iframe. | frame-ancestors, X-Frame-Options, sandbox. | Check policies on both parent and embedded page. |
| IdP callback is rejected. | state, PKCE, redirect URI, nonce/token validation, session. | Inspect flow and client registration config. |
| API rejects validly signed token. | audience, issuer, scopes, user entitlements. | Check claims/validator and actual token permissions. |
| Webhook is rejected. | Signature, raw body, timestamp, event ID, route policy. | Compare against provider contract; do not open CORS to fix. |
| Redirect uses wrong host or Secure cookie fails. | Trusted Forwarded/Host, TLS reverse proxy. | Check edge/proxy config and incoming headers. |

## 15. Scenario Exercises: Identifying the Crossed Boundary

### Scenario A — Same Company, Different Origin

A company operates **https://app.example.com** and **https://api.example.com**. The frontend calls the API, yet the browser reports CORS. A teammate says because it's the same company, the browser must allow reading the response. Is that right?

**Answer:** No. CORS relies on origin relationships and server policy, not corporate ownership. Two different hostnames are cross-origin; the API must grant appropriate CORS permission to the frontend while still authenticating/authorizing users.

### Scenario B — Same-Site Yet Untrusted Subdomain

A collaborator operates **https://blog.example.com**, while the API is at **https://api.example.com**. The API treats Sec-Fetch-Site: same-site as trust proof and skips CSRF checks. What is the problem?

**Answer:** Same-site does not mean same-origin or equal trust level. The blog may be compromised. Keep CSRF protection, restrict Origin/CORS appropriately, and enforce per-user authorization.

### Scenario C — Does a CDN Script Need to Read the DOM?

A website embeds a partner's chatbot script from a CDN. The partner only needs to display a chat box, yet a directly embedded script can read the DOM and client-side data. What should be considered?

**Answer:** This is a **JavaScript privilege-granting** decision. Consider integrating via an appropriately sandboxed cross-origin iframe, restricting postMessage, using CSP/SRI where appropriate, and sharing only minimal data.

### Scenario D — Are HttpOnly Cookies Enough?

An app uses Secure and HttpOnly session cookies. XSS malware runs inside the document. Can you conclude the script cannot do anything dangerous because it cannot read the session ID?

**Answer:** No. The script can call APIs with the active session and read valid responses with the document's privileges. Fix XSS at the source, apply CSP, govern scripts, and enforce server-side authorization.

### Scenario E — Wildcard CORS for Cookie-Based API

An API returns Access-Control-Allow-Origin: * together with Allow-Credentials: true. The frontend uses credentials: include. Will the browser let JavaScript read the response?

**Answer:** No. Credentialed CORS responses reject wildcard Allow-Origin. The server needs an explicit origin allowlist, and must still protect sessions/CSRF/authorization.

### Scenario F — Form POST Without Preflight

An external page contains a POST form targeting the user's shipping-address update endpoint. The browser does not send OPTIONS. The API's CORS only allows the official frontend. Can CSRF be skipped?

**Answer:** No. HTML forms can submit requests without preflight; CORS does not block all requests with side effects. CSRF tokens and server-side authorization are required when using cookies/sessions.

### Scenario G — OAuth Callback Missing/Mismatched State

An app receives a login callback from the IdP with an authorization code, yet state does not match the stored flow. Should it exchange the code for login because the IdP seems reputable?

**Answer:** No. The callback must be bound to the initiating request. Mismatched state must be rejected per protocol; afterward, verify tokens, issuer, audience, and OIDC conditions.

### Scenario H — Using ID Token to Call All APIs

The frontend receives a valid OIDC ID token and uses it as a Bearer token for the payment API. Should the API accept it merely because it was signed by the IdP?

**Answer:** No. An ID token authenticates the user to the client. APIs need tokens of the **right type, audience, scope, and permissions** per contract; a valid signature alone does not grant resource access.

### Scenario I — Client Secret Inside Bundle

The frontend team puts the payment-provider API key in a minified JavaScript file thinking users won't see it. Is this safe?

**Answer:** No. Bundles downloaded to the browser can be read/deobfuscated. Service credentials must stay in the backend/secret store; the browser calls the app's endpoint and the server decides whether to perform the operation.

### Scenario J — Webhook with Matching Origin

A webhook endpoint receives a POST with an Origin resembling the provider, yet no signature. Can the webhook be accepted as valid?

**Answer:** No. Webhooks are server-to-server HTTP; Origin can be absent or forged. Verify provider signature/authentication, timestamp, and anti-replay per contract.

### Scenario K — Duplicate Webhook Events

The provider resends the same eventId due to a timeout; the backend records payment completion twice and awards loyalty points twice. What went wrong?

**Answer:** Missing **idempotency/deduplication** in webhook processing. A valid signature does not mean an event arrives only once. Track event IDs and perform controlled business state transitions.

### Scenario L — Client-Set X-Forwarded-Proto

A backend uses X-Forwarded-Proto: https from any request to build sensitive URLs, even though requests might arrive directly without a proxy. Is that right?

**Answer:** No. External clients can set headers themselves. Trust forwarded headers only from verified proxies that strip/overwrite untrusted headers.

### Scenario M — postMessage from Another Origin

A parent accepts event.data.status from any origin and uses innerHTML to display it. Because data arrived via postMessage, is it safe?

**Answer:** No. Check event.origin, event.source, schema, and use textContent/safe DOM APIs. postMessage does not authenticate permission to alter backend data.

### Scenario N — Iframe Blocked from Embedding

The frontend added frame-src allowing checkout.partner.test, yet the browser still refuses to embed checkout. Why?

**Answer:** The parent permitting loading the iframe does not guarantee the checkout page permits being embedded. Check **frame-ancestors/X-Frame-Options on the checkout page's response**, sandbox, browser policies, and the provider contract.

### Scenario O — Service A Brings Token Intended for Service B

A validly signed access token has audience strictly for the inventory API; the orders API accepts it and returns data because the signature is valid. Is this design right?

**Answer:** Wrong. A Resource Server must verify audience and scopes/permissions intended for itself. Skipping audience checks risks token misuse across services.

### Scenario P — BFF Fetching Browser-Specified URLs

A BFF accepts an absolute URL from the frontend and fetches data to build a preview. What threat does the endpoint face?

**Answer:** **SSRF**, because the backend can reach networks/resources inaccessible to external browsers. Enforce destination allowlists, DNS/IP/redirect/port controls, egress policies, and response limits.

### Scenario Q — CSP Placed Only on JSON API

Frontend HTML is at app.example.com, while the JSON API is at api.example.com. The backend sets a strict CSP script-src on JSON responses and claims the SPA's HTML is XSS-protected. Is that true?

**Answer:** No. CSP protects the document receiving the policy. Place an appropriate CSP on **HTML responses from the frontend-serving origin**; an API's JSON CSP does not transfer to another origin's document.

### Scenario R — SameSite=None Cookie for an Iframe

A partner requires an iframe to work cross-site, so the backend sets SameSite=None; Secure cookies. Is it guaranteed browsers will send the cookie and the iframe login will work across all browsers?

**Answer:** No. Browsers also enforce third-party cookie restrictions, partitioning, and storage access rules. Test on target browsers and design valid fallbacks rather than passing credentials in URLs to bypass policies.

### Scenario S — Valid User Yet Wrong Tenant

A user has a valid session, valid CSRF token, valid CORS origin, and X-Tenant-Id pointing to someone else's tenant. Should the backend return that tenant's data?

**Answer:** No. CORS, session, and CSRF do not prove tenant permission. The server must verify the principal and access rights for **the specific resource/tenant**, ignoring any client-claimed privileges.

### Scenario T — Login Works Yet HSTS Breaks Auxiliary Service

A system enables HSTS includeSubDomains, and an older HTTP-only subdomain becomes unreachable. Should you assume the browser hit a CORS error?

**Answer:** No. That is an effect of HTTPS/HSTS policy, not CORS. Inventory all subdomains before enabling includeSubDomains and migrate valid services to proper HTTPS.

## 16. Threat Modeling and Implementation Review Checklist

### 16.1. Modeling Data and Privileges

- [ ] List **origins and sites** of frontend, API, BFF, IdP, CDN, partner iframes, webhooks, and reverse proxies.
- [ ] Document **who controls** each host, endpoint, script, and credential.
- [ ] Diagram **browser-to-server**, **server-to-server**, **front-channel redirect**, and **webhook callback** flows separately.
- [ ] For each flow, record sensitive assets, spoofable inputs, and **where final authorization decisions happen**.
- [ ] Assess same-site subdomains controlled by partners or susceptible to takeover.
- [ ] Assign least privilege, lifetimes, and rotation/revocation mechanisms to every credential.

### 16.2. Checking Browser and Frontend

- [ ] Frontend HTML has an appropriate CSP on the exact serving origin/document, with a plan for managing third-party scripts.
- [ ] Never trust DOM inputs, URL query/hash, postMessage, or localStorage as authorization data.
- [ ] Third-party scripts are governed; iframes/sandboxes and postMessage enforce strict origins/schemas.
- [ ] Session cookies have appropriate Secure/HttpOnly/SameSite/Path/Domain attributes, and server-side session timeouts/revocation are enforced.
- [ ] CORS grants access via explicit origin/method/header allowlists; never reflect arbitrary Origins when credentials are used.
- [ ] CSRF tokens are issued and validated for unsafe methods relying on cookies/sessions.
- [ ] GET/HEAD only query data; never cancel orders, change passwords, log out, or execute business mutations.
- [ ] Sensitive pages set frame-ancestors/X-Frame-Options as needed alongside other security headers.
- [ ] Private data in responses/caches/service workers does not persist or leak outside policy.

### 16.3. Checking Backend and Third-Party Integrations

- [ ] Authentication yields a trusted principal; authorization checks every endpoint/resource.
- [ ] OAuth2/OIDC login uses state, PKCE, and proper ID token validation; redirect URIs are restricted.
- [ ] API Resource Servers validate issuer, audience, expiry, scopes, and fine-grained permissions.
- [ ] Service credentials never appear in frontend bundles, HTML, URLs, client logs, or unnecessary localStorage.
- [ ] Outbound backend calls enforce allowlists/network egress policies against SSRF when URLs are client-influenced.
- [ ] Webhooks verify signature, raw body, freshness, anti-replay, idempotency, and valid business state transitions.
- [ ] Trusted proxy chain is established; Forwarded/Host cannot be dictated arbitrarily by clients.
- [ ] HTTPS/HSTS, Secure cookies, CSP, and redirects operate consistently through the gateway.
- [ ] HTTP firewall, proxy, and backend interpret methods/paths/headers consistently without loosening rules to hide errors.

### 16.4. Accepting the System via Negative Tests

- [ ] Browsers from disallowed origins cannot read credentialed cross-origin responses.
- [ ] POST with missing/wrong CSRF token is rejected before mutating data.
- [ ] POST with valid CSRF token yet unauthorized user is still rejected.
- [ ] OAuth callbacks with missing/wrong state, wrong-audience tokens, or expired tokens are rejected.
- [ ] Webhooks with invalid signatures, stale timestamps, and duplicate events cause no erroneous updates.
- [ ] Client-set proxy headers cannot cross the trust boundary.
- [ ] Iframes/postMessages from disallowed origins cannot control sensitive UI.
- [ ] Logout revokes sessions/tokens per policy, not merely hiding UI.
- [ ] When CORS/CSP blocks a response, verify whether the server **already processed the actual request** before retrying.
- [ ] Diagnostic logs capture root causes without exposing session IDs, access tokens, signatures, or unnecessary personal data.

## 17. Takeaways

1. **Trust boundaries do not align completely with network perimeters, origins, or corporate domain names.** Every actor and channel requires its own trust conditions.
2. **Browsers can send cookies automatically**, yet that does not prove user intent; **CSRF tokens** and authorization protect state-changing actions under the chosen authentication model.
3. **SOP/CORS** restricts JavaScript's cross-origin response read access; it does not replace server authentication and does not stop every form/navigation with side effects.
4. **Directly embedded third-party scripts** can run with document privileges; cross-origin iframes and sandboxes generally provide better isolation boundaries when used properly.
5. **CSP script-src/connect-src/frame-src/frame-ancestors** govern distinct boundaries. CSP must reside on **the response of the document to be protected**.
6. **OAuth2/OIDC** requires state, PKCE, nonce where applicable, exact redirect URIs, issuer, and audience; **an ID token is not an access token for arbitrary APIs**.
7. **Service-to-service** uses dedicated credentials and is not governed by browser CORS. Keep API secrets in the backend, restrict scopes, and defend against SSRF.
8. **Webhooks** must verify provider signatures/mechanisms, freshness, and idempotency; never use Origin, Referer, or CORS as webhook authentication proof.
9. **Forwarded/X-Forwarded-*** must be trusted only from established, header-sanitizing proxies; never take client-supplied headers directly as trusted host/scheme/IP.
10. With **Spring Security Servlet and WebFlux**, pick the right security APIs, keep CSRF for sessions/cookies, configure CORS/CSP where they actually apply, and test **rejected** requests as well.
11. A system has a clear trust model when operators can explain for every request: **who initiated it, which credentials were sent, where authentication happens, where authorization happens, and why data is permitted to cross that boundary**.
