# Third-party integration

Third-party integrations allow web applications to use payment services, authentication, maps, behavioral analytics, customer support, and many other capabilities. Each integration introduces another organization, network domain, runtime component, or data flow into the system. Therefore, deciding to integrate is also deciding to extend the application's trust boundary.

In the browser, the most important thing to understand is that **where code is loaded from does not equate to where code is isolated**. A JavaScript file loaded from a vendor's CDN yet executed directly in the page still holds the page's permissions. Conversely, a widget running inside a cross-origin iframe has its own origin boundary and must communicate through explicitly designed cross-origin mechanisms. On the server side, calling vendor APIs or receiving webhooks has a different security model than calling APIs from the browser.

## Learning objectives

After this lesson, learners can:

- Distinguish integrations via embedded JavaScript, iframes, OAuth redirects, browser-to-API calls, and server-to-server APIs.
- Identify the permissions a third-party component receives when running in a page and the data it can observe.
- Choose appropriate mechanisms among Same-Origin Policy, CORS, CSP, SRI, sandboxing, `postMessage`, cookies, and CSRF.
- Design authentication flows with providers without placing long-lived secrets in browser code.
- Verify integrations across origin, permissions, data, sessions, browser policies, and revocation capability.

## 1. Defining the trust boundary of an integration

Before selecting an SDK or writing code, identify which component actually runs where, under which origin identity, and what data it can read or send. Seeing a vendor domain in a resource-loading URL is insufficient to conclude the code is isolated.

| Integration type | Where it executes | Primary boundary | Risks to examine |
|---|---|---|---|
| JavaScript SDK embedded via `script` | Inside the application's document | Same execution context and origin as the embedding page | Reads DOM, forms, displayed data; calls APIs with page privileges; modifies UI; observes user events |
| Widget in a cross-origin iframe | Vendor's separate document | Same-Origin Policy prevents parent page from directly reading iframe DOM | `postMessage` communication, sandbox config, iframe permissions, data passed into widget |
| Redirect or popup to provider | Top-level page or separate window | Origin changes; return flow must be authenticated | Forged redirects, login CSRF, validating `state`, `nonce`, redirect URI |
| Browser calling vendor API | App code sends cross-origin requests | SOP and CORS control reading responses in browser | Token leakage, overly broad CORS, CSRF if cookie-based, data sent to wrong destination |
| Backend calling vendor API | Application server | Authentication and network policies between backends | API key leakage, over-broad permissions, secret management, timeouts and retries |
| Vendor calling webhook | Backend receiving incoming requests | Public endpoint and sender verification mechanism | Spoofed requests, event replay, duplicate handling, out-of-order delivery |

### Externally loaded JavaScript still holds page permissions

Suppose `https://shop.example` loads an SDK from `https://cdn.vendor.example/sdk.js`. The browser fetches the file from the CDN, yet once executed, the SDK operates inside `shop.example`'s document. It can access any DOM that the page's JavaScript can access, read displayed content, register listeners, modify forms, and send requests. SOP does not create a separate sandbox per `script` tag.

This means a compromised SDK, malicious release, or hijacked vendor account can become a security incident for your application. Actual access still depends on CSP, environment sandboxing, page permissions, and other defenses, yet loading from a different origin must never be treated as an isolation layer.

### Iframes create separate documents and origins

A cross-origin iframe has its own document. SOP prevents the parent page from arbitrarily reading the DOM or JavaScript variables inside the iframe, and prevents the iframe from arbitrarily reading the parent page's DOM. Both sides can still exchange messages via `postMessage`, yet the application must validate origin, sender window, and data structure.

An iframe reduces a widget's direct privileges over the page, yet does not automatically make the widget safe. The widget can still receive sensitive data sent by the page, navigate within granted bounds, send requests, and use permitted browser features. Configure sandboxing, Permissions Policy, and CSP strictly according to need.

## 2. Threat modeling before integrating

A brief yet concrete threat model avoids checking merely whether an SDK works. For each integration, document:

1. **Assets:** login sessions, access tokens, payment details, customer profiles, cart data, form contents, order IDs, and analytics data.
2. **Actors:** users, application code, third-party code, vendor iframes, application backend, vendor backend, and webhook receivers.
3. **Data flows:** what data exits, enters, or passes through URLs, messages, cookies, headers, forms, or logs.
4. **Permissions:** which component can read the DOM, store cookies, open popups, send requests, access the camera, or process payments.
5. **Trust anchors:** what proves vendor identity, file integrity, message validity, and webhook authenticity.
6. **Revocation capability:** who can disable the integration, revoke tokens, rotate secrets, block domains, or roll back to an earlier version.

For instance, a product review widget may need only a product ID to display a review list. If the page passes the entire user object, email, shipping address, and access token into the widget, data privileges exceed functional necessity. Pass minimal reference identifiers; let the backend enforce permissions and supply filtered data.

## 3. Controlling third-party JavaScript

If an SDK must run directly in the page, treat it like privileged application code. Load the SDK only when the feature is needed, use specific versioned URLs, verify integrity, and restrict the connections the page can open.

### Prefer immutable versions and SRI

Subresource Integrity (SRI) lets the browser verify that downloaded content matches a declared hash. The example below illustrates structure; the hash value must be generated from the exact audited release file, never copied from a placeholder string:

```html
<script
  src="https://cdn.vendor.example/sdk/4.2.1/sdk.min.js"
  integrity="sha384-REPLACE_WITH_REAL_RELEASE_HASH"
  crossorigin="anonymous"
  defer></script>
```

SRI fits resources with stable content. If a URL always points to `latest` and the vendor frequently updates the contents, hashes will mismatch and browsers will block the resource. Pin immutable versions, verify hashes in the update workflow, and maintain an upgrade plan. For cross-origin resources, the serving host must return appropriate CORS headers so browsers can verify SRI.

SRI protects file integrity at load time; it does not prove the code is safe, does not restrict code permissions, and does not protect dynamic requests the SDK makes afterward.

### Use Content Security Policy to restrict sources

CSP is a policy sent by the application via response headers. Directives such as `script-src`, `connect-src`, and `frame-src` restrict which sources the page can use for each resource category. Lines in the example are split for readability; when sent over HTTP, combine them into a single header value:

```http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  frame-ancestors 'self';
  script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}' https://cdn.vendor.example;
  connect-src 'self' https://api.vendor.example;
  frame-src https://checkout.vendor.example;
  img-src 'self' data: https://images.vendor.example;
  form-action 'self' https://identity.vendor.example;
  upgrade-insecure-requests
```

Nonces must be randomly generated per response and attached accurately to permitted inline script tags. Tailor each directive to actual flows; the example above is not a copy-paste configuration for every application. `frame-src` controls iframes loaded by your page. `frame-ancestors` controls which pages may embed your application. These two directives govern opposite directions.

Do not add a domain to `script-src` just to make an SDK work without evaluating the privileges of code at that domain. Avoid `unsafe-inline` and `unsafe-eval` when the architecture permits. You can deploy `Content-Security-Policy-Report-Only` first to collect violations, refine the source list, and then enable enforcement. CSP reports must also be bounded and filtered to avoid inadvertently collecting sensitive URLs or data.

### Minimize execution window and scope

- Load SDKs only on pages that actually use the feature; avoid global loading when unnecessary.
- Prefer loading after user interaction or after appropriate consent for data processing purposes.
- Never pass session cookies, access tokens, payment info, or full personal data into global variables readable by SDKs.
- Track version, business owner, domain, purpose, permissions, and next review date for every script.
- Use Trusted Types alongside CSP to reduce DOM XSS at dangerous sinks if supported by the application; Trusted Types does not isolate third-party SDKs and does not replace script controls.
- Maintain a kill switch to quickly disable SDKs or block domains during a vendor incident.

## 4. Isolating widgets with iframes

When a vendor provides a widget that can run inside an iframe, this is often the right choice for functions needing standalone UIs such as payments, identity verification, or customer support. The parent page should pass only the minimal data the widget needs.

```html
<iframe
  id="vendor-widget"
  src="https://widget.vendor.example/embed"
  title="Vendor widget"
  sandbox="allow-scripts allow-forms allow-same-origin"
  referrerpolicy="strict-origin"
  loading="lazy"></iframe>
```

Permissions in `sandbox` must match actual functional needs. Omit `allow-scripts` if the content does not need JavaScript; omit `allow-forms` if form submission is unneeded; do not grant `allow-top-navigation`, popups, or downloads without explicit requirement. `allow-same-origin` preserves the iframe document's real origin instead of forcing an opaque origin. Grant it only when cookies, storage, or message origin verification are needed; for an iframe from a separate vendor origin, it remains cross-origin to the parent page. Never combine `allow-scripts` and `allow-same-origin` for untrusted content sharing the parent page's origin, as that document may be able to strip its own sandbox restrictions.

The `allow` attribute (Permissions Policy for iframes) should grant only necessary features, such as payment or camera permissions when business-justified and the user is informed. The parent page's CSP `frame-src` must also restrict allowed iframe origins.

## 5. Safe data exchange with postMessage

`window.postMessage` allows two cross-origin browsing contexts to exchange messages. This API is an intentional bridge across SOP, so both sender and receiver must validate destination and source.

The parent page can validate messages as follows:

```javascript
const frame = document.querySelector("#vendor-widget");
const trustedOrigin = "https://widget.vendor.example";

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== frame.contentWindow) return;

  const message = event.data;
  if (message === null || typeof message !== "object") return;
  if (message.type === "widget.ready") {
    frame.contentWindow.postMessage(
      { type: "widget.init", locale: "vi-VN" },
      trustedOrigin
    );
    return;
  }
  if (message.type !== "checkout.completed") return;
  if (typeof message.orderId !== "string") return;
  if (message.orderId.length === 0 || message.orderId.length > 100) return;

  // Use the message only to update the UI.
  // The backend must still verify order status with the vendor.
  showPendingConfirmation(message.orderId);
});
```

Key principles:

- Compare `event.origin` against the full configured origin, including scheme, hostname, and port if applicable. Never use loose string checks like `endsWith("vendor.example")`.
- Check `event.source` to ensure the message comes from the exact expected iframe or popup window.
- Validate type, size, and allowed fields of `event.data`. Treat messages as untrusted input.
- When sending, specify a concrete `targetOrigin`. Never use `"*"` for security-relevant data.
- Never perform sensitive operations merely upon receiving messages like `payment.success`, `role.changed`, or `account.verified`. The backend must verify state with an authoritative source.
- If possible, establish a dedicated `MessageChannel` after completing an authenticated handshake; origin and source must still be verified during initial setup.

Sandboxed iframes with an opaque origin can emit messages with `event.origin` equal to `"null"`. Do not treat this value as a trusted identity and do not allow messages from `null` origins to trigger sensitive actions. If verifying vendor origin is required, design the iframe and sandbox to preserve a verifiable dedicated origin, or change the protocol so permissions are not granted based on those messages.

## 6. CORS when the browser calls third-party APIs

The Same-Origin Policy restricts JavaScript from reading responses from another origin. CORS is the mechanism by which the target server declares which origins may read responses in the browser. CORS is not a caller authentication mechanism, does not replace authorization, and does not guarantee cross-origin requests are not sent.

A simple request can be sent by the browser to a cross-origin server even if JavaScript is not permitted to read the response. For requests requiring preflight, the browser sends `OPTIONS` first to query allowed methods and headers. Therefore, "CORS blocks the response" cannot be used as an anti-CSRF defense.

For example, if an API serves only `https://shop.example`, the server can return:

```http
Access-Control-Allow-Origin: https://shop.example
Vary: Origin
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, Authorization, X-Request-ID
```

If cross-origin cookies must be sent, the server must allow credentials and specify an exact origin:

```http
Access-Control-Allow-Origin: https://shop.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never combine `Access-Control-Allow-Credentials: true` with `Access-Control-Allow-Origin: *`. If the server dynamically echoes origins based on requests, echo only origins on an exact allowlist; never reflect arbitrary `Origin` values. For responses that vary by origin, send `Vary: Origin` so caches do not mix responses across origins.

Browsers may send preflights when requests use non-simple methods or headers, such as `Authorization` or `X-Request-ID`. The `OPTIONS` endpoint must return policies consistent with actual requests. The API must still authenticate tokens, check per-resource permissions, rate limit, and log safely. CORS controls only response readability by code running in the browser.

## 7. Cookies, sessions, and CSRF in cross-site integrations

Do not design integrations assuming third-party cookies will always be sent by browsers. Browsers and privacy modes may block or partition third-party cookies/storage; behavior also depends on browser policies and usage contexts. A widget relying on cross-site cookies may behave differently across browsers, configurations, and user sessions.

For application session cookies, configure appropriate attributes, for example:

```http
Set-Cookie: __Host-session=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`, helping restrict the cookie to the setting host. `HttpOnly` prevents JavaScript from reading the cookie; it does not prevent requests from automatically carrying the cookie. `SameSite=Lax` generally fits web sessions with top-level navigation; choose `Strict` or `None` based on actual flows and test the impact. `SameSite=None` cookies require `Secure`, yet can still be blocked by browsers or user policies in third-party contexts.

If an API uses cookies to authenticate state-changing requests, implement CSRF defenses such as synchronizer tokens or properly designed double-submit cookies, validate `Origin`/`Referer` when appropriate, and use SameSite as an additional defense layer. Never treat CORS as an anti-CSRF layer. For widget integrations, prefer short-lived, narrowly scoped tokens tied to a specific session or transaction; never pass the application's primary session cookie to third parties.

## 8. Authentication and authorization with providers

When integrating an identity provider using OAuth 2.0 or OpenID Connect, the application must verify both redirect flows and tokens. For browser-based applications, Authorization Code Flow combined with Proof Key for Code Exchange (PKCE) is appropriate for public clients. With a backend-for-frontend (BFF) architecture, the backend can hold tokens server-side while the browser holds only an application session cookie.

Control points:

- Register exact redirect URIs, avoiding wildcards and user-controllable redirect URIs.
- Generate random `state`, bind it to the login session, and verify on callback to prevent CSRF in the authorization flow.
- Use PKCE with `code_challenge` and verify `code_verifier` when exchanging authorization codes.
- For OpenID Connect, verify signature, issuer (`iss`), audience (`aud`), expiration (`exp`), and `nonce` per protocol.
- Never place access tokens or refresh tokens in query strings. URLs can appear in history, logs, analytics, and referrer headers.
- Avoid storing long-lived tokens in `localStorage` if possible; XSS or same-page SDKs can read that data. Prefer a BFF holding tokens server-side.
- Limit scopes, token lifetimes, and client privileges; have revocation procedures when users disconnect or vendors experience incidents.

If using popups, verify `origin` and `source` of callback messages, bind callbacks to pending login transactions, and verify outcomes on the backend. Never accept a message solely because it contains `authenticated: true`.

## 9. Server-to-server APIs and webhooks

When the backend calls a vendor API, requests are not subject to browser CORS policies. Primary protections lie in server authentication, secret management, authorization, and network controls.

- Store API keys and client secrets in a secret manager or deployment secret store; never embed them in JavaScript, HTML, source maps, or repositories.
- Use distinct credentials per environment and integration. Grant least-privilege scopes, rotate periodically, and keep them revocable when needed.
- Prefer OAuth client credentials, mTLS, or request signing per vendor support; verify TLS and endpoint hostnames.
- Configure timeouts, retry limits, backoff, and circuit breakers so vendor outages do not exhaust application resources.
- Filter outbound data and mask tokens, secrets, and payment details from logs.

Webhooks are requests from a vendor to a public application endpoint. Never trust payloads merely because a URL is hard to guess or arrives from a known IP. Verify signatures per vendor specification, use raw request bodies when required by the algorithm, validate timestamps to reduce replay, compare signatures safely, and persist event IDs for idempotent processing. Verify signatures before executing business side effects; handle duplicates and out-of-order events per business state. When supported by the provider, cross-check critical events against the provider's API before confirming transactions.

## 10. Minimizing shared data and protecting privacy

Every field sent to a vendor increases blast radius if their account, SDK, or systems are compromised. Before sending, define the purpose and minimum required data. For example, a support widget might need a random support session ID and UI language; it likely does not need access tokens, home addresses, or full purchase history.

Clearly define:

- What data is sent, intended purpose, and lawful processing basis.
- Where data is stored, for how long, and whether it is used for analytics or training under agreements.
- Whether the vendor uses subprocessors or shares data onward.
- How to delete, export, or revoke data upon user or business request.
- What data is stripped from URLs, referrers, console logs, telemetry, and error reports.

Never place identifiers or secrets into iframe query strings or redirect URLs. URLs are frequently recorded by browser history, proxies, server logs, and analytics systems. When passing data, prefer POST or authenticated channels; still constrain payload sizes and lifetimes.

## 11. Choosing an appropriate integration architecture

| Need | Architecture pattern to consider | Security rationale |
|---|---|---|
| Payments or sensitive data entry | Hosted checkout or vendor-operated iframe | Keeps third-party code out of app DOM and reduces data scope app must handle |
| Calling APIs requiring secrets | Backend-for-frontend or backend integration | Secrets stay on server; browser calls only same-origin app APIs |
| Federated login | Authorization Code + PKCE; BFF when appropriate | Standardizes redirect, login transaction, and token bindings |
| Small widget needing DOM access to render UI | Audited JavaScript SDK, version pinning, SRI, and CSP | Explicitly accepts same-origin privileges and restricts load sources |
| Widget needing independent UI | Cross-origin iframe with sandbox and message schema | Separates DOM and enforces validated communication protocol |
| Status updates from provider | Signed webhooks with idempotent processing | Authenticates event source and prevents replay/duplicates |

A common architecture for APIs with secrets is BFF:

```mermaid
flowchart LR
  U[Browser] -->|App session cookie| BFF[Backend for Frontend]
  BFF -->|Access token or API secret| V[Vendor API]
  V -->|Validated response| BFF
  BFF -->|Filtered data| U
  V -->|Signed webhook| WH[Webhook endpoint]
  WH --> S[Signature check and replay protection]
  S --> D[(Update business state)]
```

In this model, the browser never knows the vendor's API secrets. The BFF authenticates the user via the application session, checks resource permissions, calls external APIs, and returns only necessary data. Webhooks go through a dedicated endpoint verified independently before updating state.

## 12. Production rollout workflow

**Before development:** document purpose, owner, domains, integration type, shared data, required permissions, authentication mechanism, data retention period, and kill switch. Review vendor security documentation, SDK update practices, incident notification, and credential revocation capabilities.

**During development:** build the integration in staging with synthetic data; pin versions; configure allowlist-based CSP and CORS; validate `postMessage`; keep secrets on backend; verify webhook signatures; handle timeouts and errors. Never use real production data to test unverified flows.

**Before release:** inspect the Network panel to catalog all requests, cookies, headers, and outbound data; inspect DOM and frame tree to verify where scripts run; test forged messages from unknown origins; test CORS from disallowed origins; verify tokens do not appear in URLs, storage, or logs; test browsers blocking third-party cookies; run CSP in report-only mode before enabling enforcement when appropriate.

**After release:** monitor SDK versions, new domains, CSP violations, CORS errors, API error rates, invalid webhooks, and browser policy changes. Periodically review whether the integration is still needed. During an incident, disable the script or iframe via configuration, revoke tokens/secrets, block relevant endpoints or domains, assess exposed data, and restore an audited version.

## 13. Practical scenario: integrating a payment widget

A store wants to embed a payment widget from `pay.vendor.example`. The widget must render its UI, receive an order ID, and notify when the user completes checkout. The system must ensure messages from the widget cannot self-confirm payment.

**Step 1 — Choose the boundary.** Prefer hosted checkout or a vendor-operated cross-origin iframe. Do not load an SDK directly into the page if an iframe widget meets requirements. CSP permits frames only from the verified payment origin.

**Step 2 — Create the payment session on the backend.** The browser sends a session-creation request to a same-origin store endpoint. The backend authenticates the user session, checks cart permissions, recalculates amounts from server data, and calls the vendor API using server-stored credentials. The backend returns a transaction-specific URL or short-lived session token.

**Step 3 — Initialize the iframe.** The page passes only the backend-generated session token or URL. Never pass API secrets, session cookies, or raw payment details. Sandbox and Permissions Policy grant only the permissions the widget genuinely needs.

**Step 4 — Handle messages.** The page validates `event.origin`, `event.source`, message type, and schema. A `checkout.completed` message updates the UI only to show a verification-pending state; it is never used to mark the order paid.

**Step 5 — Verify outcome.** The backend receives a webhook, verifies signature and timestamp, deduplicates via event ID, and updates order status. For critical events, the backend may query the vendor API to reconcile the transaction. The page fetches final status from the store's backend.

**Step 6 — Test failures.** Test messages from other origins, malformed schemas, closed iframes, replayed webhooks, invalid signatures, delayed webhooks, API timeouts, and browsers blocking third-party cookies. Orders must remain unpaid until backend verification succeeds.

## 14. Security review checklist

- [ ] Exact components running in page, iframe, popup, or backend documented.
- [ ] Domain, owner, version, permissions, and data documented for each integration.
- [ ] Scripts loaded from another domain are never assumed isolated from the page.
- [ ] SDKs are pinned to specific versions; SRI used where applicable with hashes matching release artifacts.
- [ ] CSP restricts scripts, frames, and connections as needed; no arbitrary wildcards.
- [ ] Iframes have minimal required sandbox, Permissions Policy, and `frame-src`.
- [ ] `postMessage` validates origin, source, schema, and uses concrete target origins.
- [ ] CORS uses exact allowlists; APIs still authenticate and authorize independently.
- [ ] Cookies have appropriate attributes; CSRF protected independently of CORS.
- [ ] OAuth/OIDC uses exact redirect URIs, `state`, PKCE, and protocol token validation.
- [ ] Secrets remain solely on backend; webhooks verify signatures and process idempotently.
- [ ] Shared data minimized; tokens and sensitive data kept out of URLs and logs.
- [ ] Monitoring, owner, update process, and disable/revocation mechanism in place.

## 15. Self-check questions

1. Does an SDK loaded from a cross-origin CDN run in a separate sandbox? Why or why not?
2. Which two embedding directions do `frame-src` and `frame-ancestors` control?
3. Why cannot CORS replace anti-CSRF mechanisms?
4. Upon receiving a `payment.success` message from an iframe, why cannot the frontend confirm the order as paid?
5. Why should access tokens not be placed in query strings or `localStorage` when a BFF option exists?
6. How should a webhook with a valid signature that is delivered repeatedly be handled?
7. If a widget depends on third-party cookies, what behaviors must be tested across target browsers?

A secure integration begins with granting the right permissions and sharing the right data with the right component. When boundaries are clearly defined, browser mechanisms such as SOP, CORS, CSP, sandboxing, and cookies can be coordinated with backend authentication, webhook verification, and operational processes to manage risk throughout the integration lifecycle.
