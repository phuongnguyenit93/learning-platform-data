# Configuring CORS

Cross-Origin Resource Sharing (CORS) is a mechanism that allows a server to declare which responses JavaScript from another origin is permitted to read. CORS extends controlled data sharing alongside the Same-Origin Policy (SOP). To configure CORS safely, you must clearly define which origins may access it, which endpoints are shared, which methods and headers are required, whether requests use credentials, and how state-changing operations are protected.

This exercise builds an integration flow between a partner portal and an account API. The portal runs on a different origin from the API, needs to read account data using a session cookie, and sends an update operation with a CSRF token. You will configure allowlist-based CORS, handle preflight, validate credentials, verify requests in the browser, and confirm that unauthorized origins cannot read responses.

Configuring CORS is not turning on one global header for the entire application. The configuration must match the API contract and trust model. CORS does not replace authentication, authorization, or CSRF protection; those controls must still be enforced server-side.

## Objectives

After this exercise, you will be able to:

- Accurately identify source and destination origins by scheme, host, and port.
- Distinguish simple requests from requests requiring an `OPTIONS` preflight.
- Configure allowlists for origins, methods, request headers, and credentials per route.
- Handle cookies in cross-origin requests and understand the limitations of `SameSite`.
- Combine CORS with CSRF tokens, server-side authentication, and authorization.
- Test exposed responses, preflight-blocked requests, and requests that still reach the server even when JavaScript cannot read the response.
- Evaluate caching, error responses, redirects, and common misconfigurations.

## Lab Context

You are operating an account management application. The primary API serves at `https://app.example.test`. A partner portal running at `https://portal.example.test` needs to read account details and send email change requests for logged-in users.

The two URLs have different origins because their hostnames differ, yet they share the same scheme and registrable domain, making them typically same-site. This makes it easy to observe the difference between origin and site: CORS still applies because the origins differ, while a `SameSite=Lax` cookie may be sent in a same-site request if cookie and Fetch credentials conditions are satisfied.

Add an untrusted origin `https://evil.example.test` to test the case of a same-site subdomain that is not authorized. You can also add `https://attacker.test` to test a completely different site.

| Component | Origin | Role |
|---|---|---|
| Application API | `https://app.example.test` | Validates sessions and processes account data |
| Partner portal | `https://portal.example.test` | Origin permitted to call specific APIs |
| Untrusted subdomain | `https://evil.example.test` | Same-site origin not on the allowlist |
| External website | `https://attacker.test` | Cross-site origin to test cross-site requests |

Use test accounts and mock data. Do not use real sessions, cookies, tokens, or personal data. If `Secure` cookies are needed, run the lab over HTTPS with a certificate trusted by the test browser.

## Understanding CORS Flows Before Configuring

SOP restricts JavaScript from reading cross-origin data. CORS lets the server specify which origins may read responses via response headers. The browser enforces this rule; the server still receives and processes requests according to its own logic.

Three scenarios must be distinguished:

1. **Request sent and response exposed:** the origin is allowed, the request satisfies CORS, and JavaScript reads the status/body per granted permissions.
2. **Request sent but response not exposed:** the server may have processed the request, yet the browser prevents scripts from reading the response due to missing or mismatched CORS headers.
3. **Preflight fails:** the browser does not send the main request for preflighted requests because the server rejects the requested origin, method, or headers.

HTML forms and some simple requests can be sent cross-origin without preflight. Thus, CORS is not a CSRF-prevention mechanism. A form `POST` request can reach the server even though JavaScript on the sending page cannot read the response.

### Origin Is a Tuple

An origin consists of scheme, host, and port. The following addresses are different origins:

- `https://app.example.test` and `https://portal.example.test`: different host.
- `https://portal.example.test` and `http://portal.example.test`: different scheme.
- `https://portal.example.test` and `https://portal.example.test:8443`: different port.

Path, query, and fragment are not part of the origin. Compare origins using parsed URLs and normalized values; do not use `includes`, `endsWith`, or regexes that check only part of the hostname.

### Simple Requests and Preflight

A request can be sent without preflight if its method, headers, and content type meet CORS-safelisted conditions. Common cases are `GET`, `HEAD`, and `POST` with certain headers and content types such as `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`.

The browser generally sends a preflight when a request uses methods like `PATCH`, `PUT`, or `DELETE`, custom headers, or `Content-Type: application/json`. A preflight is an `OPTIONS` request containing:

- `Origin`: origin of the calling page.
- `Access-Control-Request-Method`: method of the main request.
- `Access-Control-Request-Headers`: list of headers the main request intends to send.

The server responds with appropriate `Access-Control-Allow-*` headers. If preflight fails, the browser does not send the main request. Preflight is not authentication and typically does not carry session cookies; the server should not require a session cookie to answer a valid preflight.

## Defining the CORS Contract

Before writing configuration, build a permission table per endpoint. Do not use one broad policy across all routes if their requirements differ.

| Endpoint | Allowed Origin | Method | Request Headers | Credentials | Purpose |
|---|---|---|---|---|---|
| `GET /api/public-info` | No CORS needed or specific partner origin per requirement | `GET` | No custom headers | No | Public data |
| `GET /api/account` | `https://portal.example.test` | `GET` | `X-Request-Id` if needed | Yes | Read session account info |
| `PATCH /api/account/email` | `https://portal.example.test` | `PATCH` | `Content-Type`, `X-CSRF-Token` | Yes | Update email with CSRF token |
| `POST /api/account/email-form-test` | No CORS granted | `POST` | Form URL-encoded | Session may be sent in same-site lab | Endpoint used solely to prove CORS does not replace CSRF |

In the lab, only `portal.example.test` is allowed to read the account API. `evil.example.test` and `attacker.test` are not granted CORS permissions. Never add an origin to the allowlist just because it is a same-site subdomain.

### Credentials Decision

If the API uses session cookies, cross-origin requests from the portal require `credentials: "include"`. The server must return:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
```

Never use `Access-Control-Allow-Origin: *` for responses with credentials. When credentials are enabled, the origin must be a specific value verified against an allowlist. `Access-Control-Allow-Credentials` only has one valid value, `true`; do not use `false` to indicate disallowance.

If the API does not need cookies or HTTP authentication, prefer `credentials: "omit"` and do not send `Access-Control-Allow-Credentials`. The fewer endpoints needing cross-origin credentials, the smaller the risk surface.

### Cookies in the Lab

The session cookie for `app.example.test` should be host-only with appropriate attributes, for example:

```http
Set-Cookie: __Host-session=TEST_SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

A `__Host-` cookie requires `Secure`, `Path=/`, and no `Domain`. It is not shared with `portal.example.test`; the browser sends the cookie to `app.example.test` when the portal calls the API if cookie rules allow it. Because both origins in the lab are same-site, `SameSite=Lax` can permit the cookie in same-site requests. `fetch()` still requires `credentials: "include"` because the request is cross-origin.

If two applications are on different sites, cross-site cookies typically require `SameSite=None; Secure`, though browser third-party cookie blocking policies may still prevent the cookie from being sent. Successful CORS does not guarantee cookies are sent. Observe actual requests in Network and design integrations around the browser policies the product supports.

## Server-Side CORS Configuration

The example below uses Node.js and Express to illustrate per-route middleware. Adjust the framework, routes, and policies to your application. This is a learning sample and must be reviewed alongside authentication, CSRF middleware, error handlers, and proxy configuration before production use.

```js
const corsPolicies = new Map([
  ["/api/account", {
    origins: new Set(["https://portal.example.test"]),
    methods: new Set(["GET"]),
    headers: new Set(["x-request-id"]),
    credentials: true,
    exposedHeaders: new Set(["X-Request-Id"])
  }],
  ["/api/account/email", {
    origins: new Set(["https://portal.example.test"]),
    methods: new Set(["PATCH"]),
    headers: new Set(["content-type", "x-csrf-token"]),
    credentials: true,
    exposedHeaders: new Set(["X-Request-Id"])
  }]
]);

function corsPolicy(req, res, next) {
  const policy = corsPolicies.get(req.path);
  if (!policy) return next();

  // Distinguish responses without Origin from responses with Origin in cache.
  res.vary("Origin");
  const origin = req.get("Origin");
  if (!origin) return next();

  if (req.method === "OPTIONS") {
    res.vary("Access-Control-Request-Method");
    res.vary("Access-Control-Request-Headers");

    const requestedMethod = (req.get("Access-Control-Request-Method") || "").toUpperCase();
    const requestedHeaders = (req.get("Access-Control-Request-Headers") || "")
      .split(",")
      .map((header) => header.trim().toLowerCase())
      .filter(Boolean);

    const originAllowed = policy.origins.has(origin);
    const methodAllowed = policy.methods.has(requestedMethod);
    const headersAllowed = requestedHeaders.every((header) => policy.headers.has(header));

    if (!originAllowed || !methodAllowed || !headersAllowed) {
      return res.sendStatus(403);
    }

    res.set("Access-Control-Allow-Origin", origin);
    if (policy.credentials) {
      res.set("Access-Control-Allow-Credentials", "true");
    }
    res.set("Access-Control-Allow-Methods", [...policy.methods].join(", "));
    if (requestedHeaders.length > 0) {
      res.set("Access-Control-Allow-Headers", requestedHeaders.join(", "));
    }
    res.set("Access-Control-Max-Age", "600");
    return res.sendStatus(204);
  }

  if (policy.origins.has(origin) && policy.methods.has(req.method)) {
    res.set("Access-Control-Allow-Origin", origin);
    if (policy.credentials) {
      res.set("Access-Control-Allow-Credentials", "true");
    }
    if (policy.exposedHeaders.size > 0) {
      res.set("Access-Control-Expose-Headers", [...policy.exposedHeaders].join(", "));
    }
  }

  next();
}

// Register CORS middleware before authentication so preflight does not require cookies.
app.use(corsPolicy);
```

Key points in this example:

- Policies are declared per route with dedicated origins, methods, headers, and credentials settings.
- Origins are matched exactly against an allowlist. Arbitrary `Origin` values are never reflected.
- Preflight is answered only when the origin, method, and all requested headers are allowed.
- `Vary: Origin` is set because CORS responses vary by origin. Preflights also vary by requested method and headers.
- `Access-Control-Max-Age` limits how long the browser may cache preflight results; actual durations may be capped by the browser.
- `Access-Control-Expose-Headers` is needed only when JavaScript must read response headers beyond the safelisted ones.
- The middleware does not grant data access and does not replace CSRF. Actual requests from disallowed origins can still reach the route; the server must protect side effects independently.

In production applications, ensure CORS middleware runs before authentication middleware to handle preflight, while authentication, authorization, and CSRF still run on the main request. Ensure error handlers also return CORS headers for valid origins when responses are `401`, `403`, or `500`, if the frontend needs to read error codes. Never expose stack traces or internal data just to handle CORS errors.

### CSRF and Authorization Must Still Run

The `PATCH /api/account/email` endpoint must verify the session, CSRF token, and permission to update the account. Example processing order:

```js
app.patch(
  "/api/account/email",
  requireSession,
  requireCsrfTokenBoundToSession,
  requireAccountOwner,
  validateEmail,
  updateEmail
);
```

The middleware names above are illustrative. `requireCsrfTokenBoundToSession` must verify that the token is valid and bound to the current session; `requireAccountOwner` must check authorization on the server. Never trust a `userId` or role sent from the frontend. If the token is missing or invalid, reject before updating data.

CORS only decides whether the browser exposes the response to the portal's script. It does not prevent an HTML form from another site from sending a simple request, nor does it block curl or non-browser clients. CSRF tokens, authentication, and authorization protect the operation server-side.

To verify this difference, create a lab-only endpoint `POST /api/account/email-form-test`. The endpoint accepts URL-encoded forms while still running `requireSession`, `requireCsrfTokenBoundToSession`, and authorization checks before updating. Never include this test endpoint in production. From `evil.example.test`, submit the form:

```html
<form action="https://app.example.test/api/account/email-form-test" method="POST">
  <input type="hidden" name="email" value="forged@example.test">
  <button type="submit">Submit test form</button>
</form>
```

This is a cross-origin yet same-site request between two HTTPS subdomains. The host-only cookie of `app.example.test` may be sent to the API under cookie rules; CORS does not need to allow the form-submitting page. The server must reject it because the form lacks a valid CSRF token and must not change the email. When testing with `attacker.test` on a different site, `SameSite=Lax` cookies are normally not sent in cross-site form POSTs; keep CSRF validation anyway to protect other cookie configurations and flows.

## Calling the API from the Portal

Example reading account details using a session cookie:

```js
async function loadAccount() {
  const response = await fetch("https://app.example.test/api/account", {
    method: "GET",
    mode: "cors",
    credentials: "include",
    headers: {
      "X-Request-Id": crypto.randomUUID()
    }
  });

  if (!response.ok) {
    throw new Error(`Account API failed: ${response.status}`);
  }

  return response.json();
}
```

Example updating the email using a CSRF token obtained via a trusted bootstrap flow and bound to the session:

```js
async function updateAccountEmail(email, csrfToken) {
  const response = await fetch("https://app.example.test/api/account/email", {
    method: "PATCH",
    mode: "cors",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken
    },
    body: JSON.stringify({ email })
  });

  if (!response.ok) {
    throw new Error(`Update failed: ${response.status}`);
  }

  return response.json();
}
```

A `PATCH` request with `application/json` and `X-CSRF-Token` requires preflight. The browser sends `OPTIONS` first; if the preflight is accepted, the browser sends the actual `PATCH`. `credentials: "include"` allows sending cookies subject to cookie rules and browser policies.

Do not set the `Origin` header manually in JavaScript; it is a forbidden request header managed by the browser. Do not put tokens in URLs or logs. If tokens are issued to the portal, the portal must belong to the appropriate trust domain; XSS on the portal could use any token readable by the portal, so both applications must be protected.

## Testing with Chrome DevTools

### Testing Valid Requests

1. Open `https://app.example.test` and log in with a lab account.
2. Open the portal `https://portal.example.test` in the same browser profile.
3. Open DevTools → Network and enable Preserve log.
4. Call `GET /api/account` from the portal.
5. Select the request and inspect Request Headers, Response Headers, cookies, and response body.
6. Call `PATCH /api/account/email` and observe both the `OPTIONS` request and the `PATCH` request.

For a valid preflight, verify `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`. For the actual request, verify the response contains the exact origin and credentials per policy. Confirm the browser sends the appropriate session cookie, valid CSRF token, and data changes exactly once.

### Testing Disallowed Origins

Open `https://evil.example.test` and call the same API. For an origin not on the allowlist, JavaScript must not be able to read the response. For preflighted requests, the browser must stop before the main request if the preflight is rejected.

Also try an HTML POST form from `evil.example.test` to the lab endpoint to demonstrate that CORS does not block all cross-origin requests. If the request reaches the server, CSRF middleware must reject the action and data must remain unchanged. Use a safe test endpoint and do not create real transactions.

### Testing Error Responses

From the permitted portal, make a request missing a session or with an invalid CSRF token. The frontend needs to read the status/error code if CORS headers are applied to error responses. The server must not return stack traces, session IDs, or tokens in the body.

If the Console only shows a generic CORS error message, inspect Network and server logs to determine whether the request was sent, what response was returned, and which middleware handled it. A CORS error does not always reveal the exact underlying cause to JavaScript.

## Testing with curl

`curl` is useful for inspecting server response headers and simulating preflight. It does not enforce SOP/CORS like a browser and can set the `Origin` header arbitrarily; therefore, curl results do not replace browser testing.

Simulate preflight for an update request:

```bash
curl -i -X OPTIONS "https://app.example.test/api/account/email" \
  -H "Origin: https://portal.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
```

The expected response has a successful preflight status and allow headers matching the policy. No cookies need to be sent in the preflight.

Test a disallowed origin:

```bash
curl -i -X OPTIONS "https://app.example.test/api/account/email" \
  -H "Origin: https://evil.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
```

The server must not grant `Access-Control-Allow-Origin` for this origin. It may return `403` or a response lacking the required CORS headers; what matters is that the browser does not accept the preflight. Do not assume status `403` is mandatory in all designs.

## Caching and Response Headers

If `Access-Control-Allow-Origin` varies based on the request origin, responses need `Vary: Origin` so caches do not serve a response generated for another origin by mistake. For preflight, the response also depends on `Access-Control-Request-Method` and `Access-Control-Request-Headers`, so include corresponding `Vary` headers if caching preflight responses.

If an API returns session- or credential-dependent data, configure caching carefully. Use `Cache-Control: private` or `no-store` depending on sensitivity and caching needs. `Vary: Origin` does not replace per-user/credential cache controls.

Key headers:

| Header | Purpose | Notes |
|---|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response | A specific origin, or `*` only in valid non-credentialed cases |
| `Access-Control-Allow-Credentials` | Permits credentialed responses | Value must be `true` |
| `Access-Control-Allow-Methods` | Methods permitted in CORS | List only required methods |
| `Access-Control-Allow-Headers` | Request headers permitted | Explicit header allowlist |
| `Access-Control-Expose-Headers` | Response headers readable by JavaScript | Expose only necessary fields |
| `Access-Control-Max-Age` | Preflight cache duration | Browsers may enforce their own caps |
| `Vary` | Declares dimensions that vary the response | Include `Origin`; preflight adds method/headers when needed |

Ensure CORS headers are present on error responses intended for valid origins if clients need to read errors. Check CDNs, reverse proxies, and application servers to ensure headers are not overwritten or stripped. Never return multiple `Access-Control-Allow-Origin` values in a single response; browsers require one valid value.

## Test Matrix

Run both allowed and denied cases. A configuration that rejects everything may pass negative tests while breaking legitimate integrations.

| ID | Scenario | Expected Result |
|---|---|---|
| CORS-01 | Allowed portal calls GET with credentials | Browser exposes response; valid cookie is sent |
| CORS-02 | Disallowed origin calls GET | JavaScript cannot read response |
| CORS-03 | Portal sends PATCH with allowed headers | Preflight succeeds, main request is sent |
| CORS-04 | Disallowed origin sends PATCH | Preflight fails; browser does not send main request |
| CORS-05 | Method not in allowlist | Preflight is rejected |
| CORS-06 | Request header not in allowlist | Preflight is rejected |
| CORS-07 | Credentials used with `Access-Control-Allow-Origin: *` | Browser rejects CORS response |
| CORS-08 | `Origin: null` | Not granted access without a reviewed special requirement and policy |
| CORS-09 | Cookie blocked by SameSite/third-party policy | Observe cookie not sent; distinguish from CORS failure |
| CORS-10 | Cross-origin form POST | Request may reach server; CSRF validation must reject side effects |
| CORS-11 | API returns 401/403 for allowed origin | Frontend reads status/error code without exposing internal details |
| CORS-12 | Response varies by Origin | `Vary: Origin` is present; cache does not mix responses across origins |
| CORS-13 | Same-origin request | No CORS needed for JavaScript to read response |
| CORS-14 | Client calls API directly with curl | Server still enforces authentication, authorization, and CSRF as appropriate |

For each case, record source origin, endpoint, method, preflight, actual request, whether cookies were sent, response headers, status, server decision, and before/after data state. Redact tokens and cookies in screenshots or reports.

## Common Misconfigurations

| Mistake | Consequence | Fix |
|---|---|---|
| Reflecting any `Origin` | Any website can be granted permission to read responses | Compare origin against an exact allowlist |
| Using `*` with credentials | Browser rejects credentialed responses | Return an approved specific origin |
| Allowlisting via `endsWith` or `includes` | Lookalike hosts can bypass string checks | Parse URL and compare full origins |
| Allowing `null` arbitrarily | Untrusted opaque origins can gain access | Deny by default; allow only with dedicated design |
| Allowing all methods/headers | Expands API surface beyond requirements | Allowlist per endpoint and function |
| Requiring cookies on preflight | Browser does not send preflight as a normal credentialed request | Handle OPTIONS before authentication and return no sensitive data |
| Adding headers only to 200 responses | Frontend cannot read 401/403/500 errors | Apply CORS middleware before route/error handling |
| Forgetting `Vary: Origin` | Caches may serve the wrong response for an origin | Add appropriate Vary at proxy and application |
| Thinking CORS blocks CSRF | Forms or simple requests can still reach the server | Use CSRF tokens, Origin/Fetch Metadata, and authorization |
| Believing CORS is authentication | Non-browser clients can forge requests directly | Enforce server-side authentication and authorization on every request |
| Ignoring cookie policies | CORS-allowed requests lack sessions | Check `credentials`, `SameSite`, `Secure`, and third-party cookie policies |
| Allowing staging origins in production | Less trusted environments can read production data | Separate allowlists per environment and audit deploy configs |

## Pre-Release Checklist

- [ ] Each endpoint lists required origins, methods, and request headers.
- [ ] Origins are parsed/normalized and matched exactly; no arbitrary reflection.
- [ ] `Access-Control-Allow-Origin` contains only one valid value.
- [ ] Credentials are enabled only when needed and never combined with wildcard origins.
- [ ] Preflight handles OPTIONS before authentication and does not require cookies.
- [ ] Methods/headers are validated per route.
- [ ] CORS headers are applied to needed error responses.
- [ ] `Vary: Origin` and preflight vary dimensions are configured properly.
- [ ] Cookies have proper attributes; verified in browser that cookies are actually sent.
- [ ] CSRF tokens, authentication, and authorization remain enforced server-side.
- [ ] Browser tests cover valid origins, unknown origins, same-site different origins, and cross-site origins.
- [ ] Tests verify data state does not change after forged requests.
- [ ] No tokens, cookies, or personal data appear in logs/evidence.
- [ ] Allowlists have an owner, purpose, and review process when integrations change.

## Integrated Exercise

Deploy a lab with three origins: `app.example.test`, `portal.example.test`, and `evil.example.test`. The account API allows only the portal to read and update session-scoped details. `evil.example.test` is same-site yet untrusted.

Perform the following steps:

1. Create `GET /api/account` and `PATCH /api/account/email` endpoints with mock accounts.
2. Configure a host-only, `Secure`, `HttpOnly`, `SameSite=Lax` session cookie over HTTPS.
3. Write route-level CORS policies, allowlisting only the portal, permitting only necessary methods/headers, and enabling credentials for the two session-dependent endpoints.
4. Handle `OPTIONS` preflight before authentication middleware; return no account data in preflight.
5. Protect `PATCH` with a session-bound CSRF token, authentication, and server-side authorization checks.
6. Call the API from the portal via `fetch()` with `credentials: "include"`; verify GET and PATCH work.
7. Call the API from `evil.example.test`; verify the browser does not expose the response and preflight blocks the PATCH request.
8. Submit a form POST from `evil.example.test` to the lab endpoint `POST /api/account/email-form-test`; verify the server makes no changes when the CSRF token is missing even if the same-site cookie is sent.
9. Inspect error responses, `Vary`, redirects, and cookies in DevTools Network.
10. Run the test matrix, document results, and reset lab data.

Deliverables for this exercise include the CORS contract table, server configuration, portal API call snippets, test matrix, redacted header captures, and a report explaining why CORS does not replace CSRF or authorization.

## Key Takeaways

- CORS allows JavaScript from selected origins to read responses; it does not authenticate users and does not block all cross-origin requests.
- Origin consists of scheme, host, and port; same-site does not mean same-origin.
- Requests using non-safelisted methods/headers generally require an `OPTIONS` preflight.
- Preflight does not need session cookies; handle OPTIONS before authentication without granting data access.
- Credentials require `credentials: "include"`, a specific origin, and `Access-Control-Allow-Credentials: true`.
- Cookies remain subject to `SameSite`, `Secure`, and browser third-party cookie policies.
- Requests disallowed by CORS can still reach the server; CSRF tokens and authorization must protect side effects.
- Use exact allowlists, `Vary: Origin`, real browser testing, and verify data state.
