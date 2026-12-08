# Designing an Origin Policy

A web application typically spans multiple origins: storefront, admin portal, API, CDN, and payment service. Each origin can have different code, data, login sessions, and owners. If permissions are too broad, a compromised component can read data or perform actions beyond what it needs. If configured too strictly without understanding the flows, legitimate features will break or operations teams will have to add uncontrolled exceptions.

Designing an origin policy is the process of defining **which origin may communicate with which origin, by what mechanism, and for what types of data and actions**. The policy must coordinate Same-Origin Policy (SOP), CORS, Content Security Policy (CSP), cookies, iframes, `postMessage`, redirects, and server-side authentication. No single header replaces all of those decisions.

## Practice Objectives

After this lesson, learners will be able to:

- Determine an origin from scheme, hostname, and port; distinguish origin from site.
- Inventory origins, owners, assets, and data flows of a multi-domain application.
- Write an allowlist matrix by source, destination, route, method, and data type.
- Choose the right mechanism among SOP, CORS, CSP, cookies, CSRF, sandbox, and `postMessage`.
- Implement environment-specific policies, test both allowed and denied cases, and monitor changes after release.

## 1. Problem Statement: One Application, Multiple Origins

Suppose an online store has the following architecture. Domain names used in this lesson are illustrative:

| Origin | Role | Key Data or Privileges |
|---|---|---|
| `https://shop.example.vn` | Customer storefront | Catalog, cart, orders of the signed-in user |
| `https://admin.example.vn` | Admin portal | Customer data, refunds, price changes, and operational privileges |
| `https://api.example.vn` | JSON API | Token validation, reading and modifying data per permissions |
| `https://checkout.pay.example` | Provider-operated payment page | Payment session and transaction status |
| `https://static.example-cdn.net` | Static asset CDN | Public images and fonts |

The storefront needs to read the catalog and create orders. The admin portal needs to call admin APIs with higher privileges. The storefront may embed the checkout page. Both pages load images and fonts from the CDN. There is no reason for the admin portal to be embedded in another website, for the payment widget to read the store's DOM, or for the CDN to execute arbitrary JavaScript on the page.

High-level flow diagram:

```mermaid
flowchart LR
  S[Storefront<br/>shop.example.vn] -->|API with customer scope| A[API<br/>api.example.vn]
  M[Admin<br/>admin.example.vn] -->|API with admin scope| A
  S -->|iframe or navigation| P[Checkout<br/>checkout.pay.example]
  S -->|images and fonts| C[CDN<br/>static.example-cdn.net]
  M -->|images and fonts| C
  P -->|signed webhook| W[Webhook backend]
  W --> O[(Order status)]
```

The diagram shows flows with different purposes. Policies must allow only the minimum required for each flow; an origin appearing in the diagram does not mean it may read all data or call every endpoint.

## 2. Identifying Origins Accurately

An origin is the tuple of **scheme, host, and port**. Path, query string, and fragment do not participate in origin comparison.

| URL | Origin | Relationship to `https://shop.example.vn` |
|---|---|---|
| `https://shop.example.vn/products/1` | `https://shop.example.vn` | Same origin |
| `https://shop.example.vn/cart` | `https://shop.example.vn` | Same origin |
| `http://shop.example.vn` | `http://shop.example.vn` | Different origin due to different scheme |
| `https://admin.example.vn` | `https://admin.example.vn` | Different origin due to different host |
| `https://shop.example.vn:8443` | `https://shop.example.vn:8443` | Different origin due to different port |
| `https://shop.example.vn:443` | `https://shop.example.vn` | Same origin after default port normalization |

Two URLs have the same origin when their scheme, host, and normalized port match. `https://shop.example.vn/a` and `https://shop.example.vn/b` are same-origin despite having different paths. Consequently, an origin policy cannot provide granular authorization per path; the API must still enforce authorization on each route and resource.

### Origin vs. Site

Origin and site are two distinct concepts. In the context of `SameSite` cookies, a site is typically determined by scheme and registrable domain (eTLD+1), accounting for the public suffix list. Thus, `https://shop.example.vn` and `https://api.example.vn` are two different origins but usually the same site. Conversely, `https://shop.example.vn` and `https://checkout.pay.example` are cross-site.

Practical consequences:

- SOP and CORS operate on origins.
- Cookie `SameSite` operates on sites.
- A request can be cross-origin yet same-site. A `SameSite=Lax` cookie may still be sent in a same-site context if other conditions match.
- Never use "same site" to conclude that two applications can read each other's DOM or responses.

Some documents or environments also have an opaque origin, such as a document created by a sandboxed iframe without `allow-same-origin`. In that case, `event.origin` in a message may be the string `"null"`. Never use `null` as a general allowlist entry; many unrelated contexts can share that origin representation.

## 3. Establishing Threat Model and Policy Principles

Before writing headers, identify what needs protection and who can act upon it.

| Asset | Threat | Decision Required |
|---|---|---|
| Customer session | Third-party script reads DOM or tokens; CSRF sends requests using cookies | Minimize scripts, scope cookies, check CSRF and API authorization |
| Admin session | External page embeds admin portal or malicious script alters data | Strict CSP, `frame-ancestors 'none'`, strong auth, and server-side authorization |
| API data | Unauthorized origin reads responses or caller accesses unauthorized resources | Exact CORS allowlist and authorization on every endpoint |
| Payment transaction | Spoofed message reports successful payment | Validate origin/source/schema; backend verifies webhook or provider API |
| Static assets | Misconfigured CDN or dynamic content embedded as code | Use CDN only for needed asset types; restrict via CSP and appropriate CORS |

Apply the following principles:

1. **Deny by default:** allow only origins and capabilities that are truly required.
2. **Allow by purpose:** `connect-src`, `frame-src`, CORS, and cookies have different scopes; do not share one broad list across all mechanisms.
3. **Separate environments:** development, staging, and production have separate allowlists. Never put `localhost`, preview deployments, or test domains into production for testing convenience.
4. **Separate privileges:** higher-privilege admin origins must have dedicated policies and never inherit unnecessary storefront exceptions.
5. **Independent verification:** a valid origin is only a prerequisite for certain browser flows; it does not prove the user has permission on the data.
6. **Assigned owner and review date:** every exception needs a justification, responsible owner, applicable environment, and review schedule.

## 4. Building the Origin Policy Matrix

The matrix is the design document before configuration. Clearly state the source, destination, purpose, communication type, data, authentication method, and selected controls.

| Source | Destination | Purpose | Selected Controls |
|---|---|---|---|
| `shop.example.vn` | `api.example.vn` | Read catalog, create orders | CORS only for storefront origin on needed routes; customer token and scope; avoid cross-origin cookies if unnecessary |
| `admin.example.vn` | `api.example.vn` | Manage products and orders | CORS only for admin origin on admin routes; admin scope, MFA, and server-side authorization |
| `shop.example.vn` | `checkout.pay.example` | Display hosted checkout | `frame-src` only for checkout; iframe sandbox per provider docs; `postMessage` validating origin/source/schema |
| `shop.example.vn` | `static.example-cdn.net` | Load images and fonts | CSP `img-src`/`font-src`; CORS for fonts if needed; exclude CDN from `script-src` when not loading scripts |
| `admin.example.vn` | `static.example-cdn.net` | Load images and fonts | Allow only asset types actually used; do not relax admin policy to match storefront |
| Any origin | `admin.example.vn` | Embed admin portal | Deny via `frame-ancestors 'none'` |

Do not write a single `*.example.vn` entry and apply it everywhere. Wildcard subdomains can include stale staging hosts, test services, or hijacked subdomains. Declare each full origin explicitly and scope it per route. If supporting multiple tenants or custom domains, implement domain ownership verification and dedicated allowlist management.

## 5. Distinguishing Roles of SOP, CORS, and CSP

These three mechanisms are often lumped together into one "origin policy", but they control different directions.

| Mechanism | Who Sets the Policy? | What Does It Control? | What Does It Not Do? |
|---|---|---|---|
| Same-Origin Policy (SOP) | Browser rule | How a document or script accesses cross-origin resources | Does not block all cross-origin requests; does not replace API authorization |
| CORS | Receiving server returns headers; browser enforces | Allows JavaScript on designated origins to read responses | Does not authenticate users; is not CSRF protection; does not block curl or backend clients |
| Content Security Policy (CSP) | Application sends response headers | Restricts sources of scripts, connections, frames, images, forms, and other resources a page may use | Does not grant permission to read API responses; does not replace CORS or authorization |

For example: `shop.example.vn` sends `fetch()` to `api.example.vn`. SOP prevents JavaScript from freely reading cross-origin responses. The API can return CORS headers allowing the storefront to read the response. The page's CSP `connect-src` must also allow connecting to the API. All three conditions must align; the API still authenticates the token and checks user permissions.

A simple cross-origin request can be sent even when JavaScript cannot read the response. For requests requiring preflight, the browser sends `OPTIONS` before sending the actual request. Therefore, never rely on CORS blocking response reads to protect state-changing operations.

## 6. Designing CORS for the API

### Selecting Route-Specific Allowlists

The API must distinguish storefront and admin privileges. Example design-level policy:

| Route Group | Origins Allowed to Read Response | Required Methods | Request Headers |
|---|---|---|---|
| `/v1/catalog/*` | `https://shop.example.vn` | `GET` | `Authorization`, `X-Request-ID` if used |
| `/v1/orders/*` | `https://shop.example.vn` | `GET`, `POST` | `Authorization`, `Content-Type`, `X-Request-ID` |
| `/v1/admin/*` | `https://admin.example.vn` | Per actual admin API | `Authorization`, `Content-Type`, `X-Request-ID` |

If admin does not need to call a route, do not add admin to that route's allowlist. A CORS allowlist does not replace authorization: a user holding an admin token must still have role, tenant, object-level permissions, and business state checked by the backend.

### Example CORS Response Without Cookies

For an SPA using an access token in the `Authorization` header, requests can use `credentials: "omit"`. The API replies only with the exact permitted origin:

```http
Access-Control-Allow-Origin: https://shop.example.vn
Vary: Origin
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
```

`Access-Control-Allow-Credentials` is not needed in this pattern because the request does not use cookies or automatic HTTP authentication. The `Authorization` header typically triggers a preflight; the `OPTIONS` endpoint must allow the methods and headers matching the actual request.

Browser-side example:

```javascript
const response = await fetch("https://api.example.vn/v1/orders", {
  method: "POST",
  mode: "cors",
  credentials: "omit",
  headers: {
    "Authorization": `Bearer ${accessToken}`,
    "Content-Type": "application/json",
    "X-Request-ID": requestId
  },
  body: JSON.stringify({ items })
});

if (!response.ok) {
  throw new Error(`API request failed: ${response.status}`);
}
```

Access tokens should be short-lived with appropriate scopes and audience; for SPAs, consider Authorization Code + PKCE and keep tokens in memory where feasible. If you want to avoid holding tokens in JavaScript, use a BFF so the browser calls same-origin endpoints and the backend calls the API.

### Handling Preflight and Dynamic Origins

When an API serves multiple approved origins, the server can inspect `Origin`, verify it against an exact allowlist, and respond with that exact origin. Never reflect arbitrary `Origin` values from requests.

```javascript
const corsPolicies = [
  {
    path: /^\/v1\/catalog(?:\/|$)/,
    origins: ["https://shop.example.vn"],
    methods: ["GET"],
    headers: ["authorization", "x-request-id"]
  },
  {
    path: /^\/v1\/orders(?:\/|$)/,
    origins: ["https://shop.example.vn"],
    methods: ["GET", "POST"],
    headers: ["authorization", "content-type", "x-request-id"]
  },
  {
    path: /^\/v1\/admin(?:\/|$)/,
    origins: ["https://admin.example.vn"],
    methods: ["GET", "POST", "PATCH", "DELETE"],
    headers: ["authorization", "content-type", "x-request-id"]
  }
];

function applyCors(req, res) {
  const policy = corsPolicies.find((rule) => rule.path.test(req.path));
  const origin = req.headers.origin;
  const vary = new Set(
    String(res.getHeader("Vary") || "")
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean)
  );
  vary.add("Origin");
  if (req.method === "OPTIONS") {
    vary.add("Access-Control-Request-Method");
    vary.add("Access-Control-Request-Headers");
  }
  res.setHeader("Vary", [...vary].join(", "));

  if (!policy || !origin || !policy.origins.includes(origin)) {
    return false;
  }
  if (req.method !== "OPTIONS" && !policy.methods.includes(req.method.toUpperCase())) {
    return false;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);

  if (req.method === "OPTIONS") {
    const requestedMethod = req.headers["access-control-request-method"];
    const requestedHeaders = String(
      req.headers["access-control-request-headers"] || ""
    )
      .split(",")
      .map((header) => header.trim().toLowerCase())
      .filter(Boolean);

    if (!policy.methods.includes(String(requestedMethod).toUpperCase())) {
      return false;
    }
    if (!requestedHeaders.every((header) => policy.headers.includes(header))) {
      return false;
    }

    res.setHeader("Access-Control-Allow-Methods", policy.methods.join(", "));
    res.setHeader(
      "Access-Control-Allow-Headers",
      policy.headers.join(", ")
    );
    res.setHeader("Access-Control-Max-Age", "600");
  }

  return true;
}
```

This snippet illustrates origin selection; production middleware must also bind route-specific method/header policies, handle `OPTIONS` with an appropriate status, and continue to authentication/authorization for actual requests. The code adds `Vary` before checking the allowlist so caches distinguish responses by origin even when CORS is not granted; it also preserves existing `Vary` values. A return value of `false` only means CORS response-reading permission is not granted. For invalid preflights, the endpoint should return an error; actual requests must still go through authentication, authorization, and appropriate CSRF protection. For preflight caching, also vary on `Access-Control-Request-Method` and `Access-Control-Request-Headers`.

Preflights generally do not carry the actual request's credentials. Do not require an access token to answer `OPTIONS`; verify the requested origin, method, and headers, and allow only valid configurations. The actual request must still undergo authentication and authorization.

If the origin is not in the allowlist, do not send `Access-Control-Allow-Origin` for it. For browser-only APIs, the server may reject unexpected origins per its threat model. Keep in mind, however, that `Origin` is not an identity: non-browser clients can set this header arbitrarily. Do not rely on CORS to protect an API from curl, server-side scripts, or mobile apps.

### When Cross-Origin Cookies Are Truly Needed

If the design uses cookies for the API, both the browser and server must allow credentials:

```javascript
fetch("https://api.example.vn/v1/profile", {
  credentials: "include"
});
```

The API must return a specific origin and `Access-Control-Allow-Credentials: true`:

```http
Access-Control-Allow-Origin: https://shop.example.vn
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` with credentials. Cookies must have `Secure`, `HttpOnly` where appropriate, and `SameSite` chosen per context. If frontend and API are two HTTPS subdomains of the same site, requests are still cross-origin but can be same-site; `SameSite=Lax` does not automatically block all requests between them. For cookie-authenticated state-changing requests, CSRF tokens and `Origin`/`Referer` checks are needed as designed.

## 7. Designing Separate CSPs per Application

CSP controls which sources a page is allowed to load or connect to. Build policies by resource type rather than adding domains to `default-src` or `script-src` just to silence an error quickly.

### Storefront

The example below allows the storefront to load scripts from its own origin, connect to the API, embed checkout, and fetch images/fonts from the CDN:

```http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self' https://checkout.pay.example; script-src 'self' 'nonce-{NONCE_PER_RESPONSE}'; style-src 'self' 'nonce-{NONCE_PER_RESPONSE}'; img-src 'self' data: https://static.example-cdn.net; font-src 'self' https://static.example-cdn.net; connect-src 'self' https://api.example.vn; frame-src https://checkout.pay.example; upgrade-insecure-requests
```

Nonces must be randomly generated per response and attached only to authorized inline script/style tags. Never reuse a nonce across responses. Adjust directives to the application's real resources; if inline styles are not used, a nonce in `style-src` may not be needed. Never add `unsafe-inline`, `unsafe-eval`, or wildcards just to clear console errors.

### Admin Portal

The admin portal has high privileges and should have its own policy, such as disallowing framing and loading no third-party frames:

```http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{NONCE_PER_RESPONSE}'; style-src 'self' 'nonce-{NONCE_PER_RESPONSE}'; img-src 'self' https://static.example-cdn.net; font-src 'self' https://static.example-cdn.net; connect-src 'self' https://api.example.vn
```

`frame-src` restricts which iframes the current page is allowed to load. `frame-ancestors` restricts which origins are allowed to embed the current page. These two directives control opposite directions. `frame-ancestors 'none'` fits an admin portal with no embedding requirements; if a product has a legitimate embedding flow, specify exact origins and evaluate clickjacking risks.

### CSP and CDNs

If a CDN only serves images and fonts, add it only to `img-src` and `font-src`. Do not add the CDN to `script-src` out of habit. JavaScript loaded from a CDN via a `script` tag still runs in the page's execution context; the hosting domain does not create a separate sandbox. If third-party scripts are unavoidable, pin versions, use SRI for immutable resources, vet the provider, and limit loading time/scope.

Deploy CSP in stages: inventory legitimate resources, enable `Content-Security-Policy-Report-Only`, review reports and remove unneeded sources, then switch to enforcement. Do not let the report endpoint become an unintended collector of sensitive URLs or data.

## 8. Cookies, Site, and CSRF

Cookies are sent according to domain, path, secure context, and SameSite rules; cookies are not partitioned by port. Therefore, two services on different ports of the same host can receive the same cookie if cookie attributes permit it.

For storefront sessions, host-only cookies are a good choice when the application does not need to share cookies across subdomains:

```http
Set-Cookie: __Host-shop_session=OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. This restricts the cookie to the host that set it. `HttpOnly` prevents JavaScript from reading the cookie, but does not prevent the browser from automatically sending it with requests. `SameSite=Lax` is usually appropriate for standard web sessions; special cross-site flows may require a different design. `SameSite=None` cookies must have `Secure` and may be subject to browser third-party cookie restrictions.

Do not set `Domain=.example.vn` merely for convenient session sharing. Broad-domain cookies widen the set of subdomains that can affect the cookie and let a weaker application impact another application's session. If two applications need separate sessions, use separate host-only cookies. If SSO is needed, use an identity provider flow with redirects and verified tokens rather than sharing raw cookies across applications.

SameSite is an additional defense layer for CSRF. For cookie-authenticated state-changing endpoints, apply a synchronizer token or properly designed double-submit cookie, check `Origin`/`Referer` where appropriate, restrict methods and content types, and never perform state changes over GET. Enforce CSRF checks server-side; CORS does not replace these steps.

## 9. Iframes and postMessage

When the storefront embeds checkout, SOP prevents both sides from reading each other's DOM directly. Communication must go through a validated message protocol.

```html
<iframe
  id="checkout-frame"
  src="https://checkout.pay.example/embed/session/SHORT_LIVED_ID"
  title="Payment"
  sandbox="allow-scripts allow-forms allow-same-origin"
  allow="payment"
  referrerpolicy="strict-origin"></iframe>
```

The sandbox tokens in the example are a starting point, not a default list for every provider. Grant `allow-scripts`, `allow-forms`, `allow-popups`, `allow-downloads`, or `allow-top-navigation` only if the flow requires them. `allow-same-origin` preserves checkout's real origin so the parent page can verify `event.origin`; because the iframe is on the provider's origin rather than the storefront's, it remains isolated from the parent by SOP. Never combine `allow-scripts` and `allow-same-origin` for untrusted content sharing the parent's origin, as that content could remove its own sandbox.

Example of validating messages from checkout:

```javascript
const checkoutFrame = document.querySelector("#checkout-frame");
const checkoutOrigin = "https://checkout.pay.example";
let checkoutInitialized = false;

window.addEventListener("message", (event) => {
  if (event.origin !== checkoutOrigin) return;
  if (event.source !== checkoutFrame.contentWindow) return;

  const data = event.data;
  if (data === null || typeof data !== "object") return;
  if (data.type === "checkout.ready") {
    if (!checkoutInitialized) {
      checkoutFrame.contentWindow.postMessage(
        { type: "checkout.initialize", locale: "vi-VN" },
        checkoutOrigin
      );
      checkoutInitialized = true;
    }
    return;
  }
  if (data.type !== "checkout.completed") return;
  if (typeof data.sessionId !== "string") return;
  if (data.sessionId.length === 0 || data.sessionId.length > 128) return;

  // Display pending verification status only.
  // Backend confirms the transaction via webhook or provider API.
  showPaymentPending(data.sessionId);
});
```

In a real system, only send the initialization message after a verified `checkout.ready` handshake to avoid sending before the iframe is ready. The example uses an exact `targetOrigin` and initializes only once. Never use `"*"` for sensitive data. Do not treat a `checkout.completed` message as proof of payment; the backend must verify the webhook signature, timestamp, event ID, and transaction status with the provider.

If an iframe is sandboxed to an opaque origin, `event.origin` may be `"null"`; in that case you cannot authenticate the provider by comparing origins as shown above. Choose a configuration that preserves the provider's origin if the protocol requires origin verification, or design an alternative flow that does not grant privileges based on messages from an opaque origin.

## 10. Redirects and Login Flows

A redirect URI is the return destination after login or payment. Register and validate exact URIs, including scheme, host, port, and path per protocol rules. Never allow users to pass an arbitrary URL that the backend redirects to.

For OAuth 2.0/OIDC:

- Use Authorization Code Flow with PKCE for public clients.
- Generate a random `state`, bind it to the session, and verify it on callback to prevent CSRF in the authorization flow.
- For OIDC, verify signature, `iss`, `aud`, `exp`, and `nonce` per the protocol.
- Do not place access tokens or refresh tokens in query strings.
- After callback, redirect to an allowlisted internal route; avoid open redirects that leak authorization codes or tokens.

For payment redirects, the backend creates a transaction session and stores the association between the provider session and the internal order. When the browser returns, the page displays a pending-verification status. The backend independently verifies the result before marking the order as paid.

## 11. Complementary Headers and Their Limits

An origin policy may require additional headers depending on functionality, but do not enable every mechanism without understanding its impact.

| Header | Purpose | When to Consider |
|---|---|---|
| `Referrer-Policy: strict-origin-when-cross-origin` | Limits referrer information sent to other origins | Reasonable baseline for many apps; choose stricter if URLs contain sensitive data |
| `Permissions-Policy` | Restricts browser features like camera, microphone, geolocation, payment | When the app or iframe does not need those permissions; explicitly grant only to frames that need them |
| `Cross-Origin-Opener-Policy` (COOP) | Separates browsing context groups and opener relationships | When isolating popups/windows or enabling cross-origin isolation; test OAuth/popup flows |
| `Cross-Origin-Embedder-Policy` (COEP) | Requires embedded resources to meet CORS/CORP conditions | When `crossOriginIsolated` is genuinely needed, such as certain high-performance APIs |
| `Cross-Origin-Resource-Policy` (CORP) | Resource owner restricts which sites/origins may embed the resource | For resources not meant to be shared cross-origin; check shared images/fonts/scripts before enabling |

COOP, COEP, and CORP are not variants of CORS. They control different aspects of window opening, embedding, and resource isolation. Enabling COEP can break loading cross-origin resources if CDNs/providers do not return appropriate CORS or CORP headers. Deploy only when there is a clear requirement and all dependencies have been tested.

## 12. Environment-Specific Rollout and Allowlist Operations

Do not scatter allowlists across multiple hard-to-audit configuration files. Manage origin lists per service and environment, reviewing changes as part of security reviews.

Example configuration structure:

```yaml
environments:
  production:
    storefront_origins:
      - https://shop.example.vn
    admin_origins:
      - https://admin.example.vn
    api_origins:
      - https://api.example.vn
    checkout_origins:
      - https://checkout.pay.example
    static_origins:
      - https://static.example-cdn.net
  staging:
    storefront_origins:
      - https://shop.staging.example.vn
    admin_origins:
      - https://admin.staging.example.vn
    api_origins:
      - https://api.staging.example.vn
```

This is illustrative configuration data; the system must validate the schema and never auto-generate wildcards. Never put credentials or secrets in allowlist files. If a provider changes domains, require a ticket stating the owner, reason, proof of official domain, scope of directives/routes to open, duration, and rollback plan.

The change workflow should include:

1. Identify the feature and data flow requiring the new origin.
2. Verify the full origin, TLS certificate, owner, and provider documentation.
3. Add the origin only to the necessary directive or route; do not automatically add it to all allowlists.
4. Test in staging with mock data, covering both valid requests and spoofed origins.
5. Roll out via canary, monitoring CSP violations, CORS errors, frame errors, and login/payment flows.
6. Retain the ability to roll back configuration or disable the integration quickly.
7. Review periodically and remove unused origins.

## 13. Lab: Verifying Policies in the Browser

### Preparation

Set up four HTTPS environments or use dedicated local mapped hosts for the lab:

- `shop.lab.test`: storefront page.
- `admin.lab.test`: admin page.
- `api.lab.test`: API.
- `checkout.vendor.test`: simulated provider iframe.

To test cross-origin behavior, hosts must be accessed with the proper scheme/port and have trusted certificates in the lab environment. You can use two different ports on the same host to observe that port also participates in determining origin. Never put lab domains into production configurations.

### Experiment 1 — SOP and CORS

1. From `shop.lab.test`, use `fetch()` to call `api.lab.test` before the API returns CORS headers. Observe the request in the Network panel and the response-read error in the Console.
2. Add CORS only for `https://shop.lab.test`; retry and confirm JavaScript can read the response.
3. Call the same API from `https://admin.lab.test`; JavaScript must not be able to read the response if admin is not in that route's allowlist.
4. Add `Authorization` to the request to observe the `OPTIONS` preflight and verify allowed methods/headers.
5. Send a request from an unknown origin. Confirm the server does not reflect that origin.

Results to record: which requests were sent, which triggered preflight, which responses were readable, which CORS headers appeared, and whether the API enforced authorization.

### Experiment 2 — Resource-Specific CSP

1. Configure `connect-src` for only `self` and `api.lab.test`; attempt connecting to another origin.
2. Configure `frame-src` for only `checkout.vendor.test`; attempt embedding an iframe from `evil.test`.
3. Keep the CDN in `img-src` but exclude it from `script-src`; verify images load while scripts from the CDN are blocked.
4. Enable `Content-Security-Policy-Report-Only`, collect violations, refine the policy, and switch to enforcement.

Results to record: which directive blocked the resource, whether the request was sent, and whether reports contained sensitive URLs or data.

### Experiment 3 — Cookies and Site

1. Set a host-only cookie for `shop.lab.test`; confirm the cookie is not automatically sent to `api.lab.test`.
2. Set a dedicated cookie for `api.lab.test`; call the API with `credentials: "include"` and observe CORS/credentials conditions.
3. Compare a request from a same-site subdomain with a request from `checkout.vendor.test`.
4. Test `SameSite=Lax`, `Strict`, and `None; Secure`; record behavior in top-level navigation, iframes, and fetch.
5. Send a state-changing request without a CSRF token; confirm the backend rejects it.

Results to record: which cookies were stored, which cookies were sent, whether the request was same-site or cross-site, and how the server handled CSRF.

### Experiment 4 — Iframes and Messages

1. Embed the checkout iframe from the designated provider origin.
2. Send a valid message from the iframe and verify `event.origin` and `event.source`.
3. Send a message with the same schema from an iframe on another origin; the page must ignore it.
4. Send a message with wrong data types, missing fields, or an oversized payload; the page must ignore it.
5. Test an opaque-origin sandbox and observe `event.origin` is `"null"`.
6. Emit a fake `checkout.completed` message; confirm the UI only shows pending verification and the backend does not change order status.

### Diagnostic Commands

You can use `curl` to inspect headers returned by the server:

```bash
curl -i \
  -H 'Origin: https://shop.lab.test' \
  https://api.lab.test/v1/catalog

curl -i -X OPTIONS \
  -H 'Origin: https://shop.lab.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://api.lab.test/v1/orders
```

`curl` does not enforce SOP or CORS like a browser. These commands only help inspect response headers and endpoint behavior; you must test with a real browser to confirm whether JavaScript can read the response.

## 14. Positive and Negative Test Matrix

| # | Scenario | Expected Result |
|---:|---|---|
| 1 | Storefront calls catalog route from allowed origin | CORS allows reading response; API still verifies token |
| 2 | Admin calls admin route with valid token | Both CORS and authorization allow |
| 3 | Storefront calls admin route | May be blocked from reading by CORS; backend must still deny due to missing privilege |
| 4 | Origin `https://evil.example` calls API | No ACAO for this origin; origin is not reflected |
| 5 | Spoofed origin `https://shop.example.vn.attacker.test` | Rejected because it does not match exactly |
| 6 | Origin uses HTTP instead of HTTPS | Rejected if not in allowlist |
| 7 | Valid origin hostname but different port | Rejected if that port is not declared |
| 8 | Request has `Authorization` but preflight disallows header | Browser does not send actual request |
| 9 | CORS credentials combined with wildcard origin | Configuration caught by checks and blocked from release |
| 10 | Cookie-authenticated POST missing CSRF token | Backend returns error and does not alter data |
| 11 | Admin page embedded from external origin | Blocked by `frame-ancestors 'none'` |
| 12 | Storefront embeds iframe from unknown domain | Blocked by CSP `frame-src` |
| 13 | Script from CDN not listed in `script-src` | Blocked by CSP |
| 14 | Message from checkout has valid origin but wrong source | Ignored |
| 15 | Message from wrong origin has valid payload | Ignored |
| 16 | Message reports payment success but webhook not verified | Order remains in pending-verification status |
| 17 | Request without Origin from backend client | Handled via server-to-server authentication/authorization, not treating CORS as access control |
| 18 | Origin is `null` | Not automatically trusted and no wildcard added to make flow work |

## 15. Common Design Mistakes

- Using `Access-Control-Allow-Origin: *` for APIs with credentials.
- Reflecting any `Origin` header without checking an allowlist.
- Using `endsWith("example.vn")` or unanchored regexes to validate hosts; lookalike hosts can bypass them.
- Treating CORS as authentication or CSRF protection.
- Allowing all subdomains via wildcards without inventorying old subdomains, previews, or third-party services.
- Adding the CDN domain to `script-src` even when the CDN only needs to serve images/fonts.
- Using the same CSP and cookie policy for the admin portal and storefront despite different privilege levels.
- Using a broad `Domain` cookie to share sessions across multiple applications.
- Relying on `SameSite` while dropping CSRF tokens or request origin checks.
- Accepting a `payment.success` message as proof that the transaction completed.
- Letting development or staging domains leak into the production allowlist.
- Using a successful `curl` call to conclude CORS works properly in the browser.

## 16. Design Completion Checklist

- [ ] Inventoried origins including scheme, host, port, environment, and owner.
- [ ] Distinguished origin from site and identified cross-origin/same-site flows.
- [ ] Built data-flow/threat model for storefront, admin, API, CDN, and providers.
- [ ] CORS allowlists are scoped by origin, route, method, and header.
- [ ] API authenticates users and enforces authorization independently of CORS.
- [ ] Credentials configuration is enabled only when needed; cookies have appropriate scope and SameSite.
- [ ] State-changing endpoints have CSRF protection if using automatically sent cookies.
- [ ] CSP is separated by application and resource type; no wildcards or redundant sources.
- [ ] Sensitive pages have appropriate `frame-ancestors`; iframes have minimal sandbox.
- [ ] `postMessage` validates origin, source, schema, and target origin.
- [ ] Redirect URIs are exact; OAuth/OIDC includes `state`, PKCE, and token validation.
- [ ] Tested negative cases, real browsers, logging/monitoring, and rollback procedures.
- [ ] Allowlists have owners, justification, expiration dates, or review schedules.

## 17. Design Exercise and Self-Check Questions

**Exercise:** A new product feature adds `https://support.vendor.example` to display a support widget on the storefront. The widget needs to display the current order ID and let customers submit support requests. Propose updates to the origin policy matrix.

In your answer, clearly address:

1. Should the widget run as a same-page script or a cross-origin iframe? Explain the privileges and data exposure of each option.
2. If using an iframe, how should `frame-src`, `sandbox`, Permissions Policy, and `postMessage` change?
3. Which order IDs are passed into the widget? How does the backend verify the user is authorized to access that order?
4. Does the widget need to call the API directly? If so, which routes and origins are permitted by CORS?
5. Does the support data contain personal information, how long is it retained, and what deletion/revocation mechanisms exist?
6. How would you test spoofed origins, spoofed messages, and cases where third-party cookies are blocked?

**Self-check questions:**

1. Why can two URLs with different paths share the same origin, whereas two URLs with different ports have different origins?
2. Why can two subdomains be cross-origin yet same-site?
3. Which three aspects do SOP, CORS, and CSP control?
4. Why does CORS not prevent a non-browser client from calling an API?
5. When is `Access-Control-Allow-Credentials` needed, and why can it not be used with a wildcard origin?
6. In which control direction does `frame-src` differ from `frame-ancestors`?
7. Why do host-only cookies reduce risk compared to `Domain=.example.vn`?
8. Why can a message from an iframe not confirm payment by itself?
9. If `event.origin` is `"null"`, what must be considered before designing a message flow?
10. When should a BFF be chosen to reduce the number of browser cross-origin trust relationships?

A good origin policy clarifies every trust relationship, binds permissions to exact purposes, and can be verified through both allowed and denied cases. When policies are managed per application and environment, development teams can evolve the architecture while preserving privilege boundaries, observability, and a fallback path when an integration has issues.
