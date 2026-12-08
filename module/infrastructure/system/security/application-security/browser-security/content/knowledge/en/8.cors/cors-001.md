# What is CORS?

> **Chapter:** CORS  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

When a web page calls an API on a different origin, the browser needs to decide whether the page's JavaScript is allowed to **read the response**. **Cross-Origin Resource Sharing (CORS)** is an HTTP mechanism that allows a server to declare which origins are permitted to read cross-origin responses through a browser.

CORS is a controlled extension of the **Same-Origin Policy (SOP)**. It enables web applications to integrate frontends and APIs across different origins, but it does not replace authentication, authorization, CSRF protection, or server-side input validation. To understand CORS properly, you must distinguish three separate questions: whether the browser sends the request, how the server processes the request, and whether JavaScript is allowed to read the response.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain what problem CORS solves and how it relates to SOP.
2. Determine whether a request is same-origin or cross-origin based on `scheme + host + port`.
3. Distinguish a CORS simple request from a request that requires an `OPTIONS` preflight.
4. Read and properly configure `Access-Control-Allow-*` response headers.
5. Explain CORS with credentials, cookies, and caching; identify cases where wildcards are invalid.
6. Diagnose CORS errors using DevTools and inspect actual requests and responses.
7. Recognize why CORS is not an API authentication mechanism or a CSRF defense.

## 2. What Problem Does CORS Solve?

An **origin** is defined by the tuple:

```text
scheme + host + port
```

For example, `https://app.example.com` and `https://api.example.com` are two different origins because their hosts differ. `https://app.example.com` and `https://app.example.com:8443` are also different origins because their ports differ. The path, query string, and fragment do not participate in determining the origin.

Suppose a frontend page at `https://app.example.com` executes:

```js
const response = await fetch("https://api.example.com/profile");
const profile = await response.json();
```

The request goes from the page's origin to a different API origin. For cross-origin `fetch` calls, the browser applies CORS. If the API does not return response headers allowing the frontend origin to read the response, the browser will not expose the response content to JavaScript. The console typically displays a CORS error message.

```mermaid
sequenceDiagram
    participant JS as JavaScript at app.example.com
    participant B as Browser
    participant API as api.example.com
    JS->>B: fetch() to a cross-origin API
    B->>API: HTTP request with Origin
    API-->>B: HTTP response + CORS headers (if configured)
    alt Response allows origin
        B-->>JS: Allow JavaScript to read response
    else Missing or invalid CORS policy
        B--xJS: Block JavaScript from reading response
    end
```

The server decides which origins are granted read access to a response by sending CORS headers. The browser reads those headers and enforces the policy before handing the response to JavaScript.

## 3. CORS and the Same-Origin Policy (SOP)

**SOP** is an isolation policy between origins. It restricts a document or script on one origin from reading data belonging to another origin, such as the DOM of a cross-origin iframe or responses from certain APIs. However, the web still needs to load resources and communicate across origins in many scenarios. CORS allows a server to **explicitly relax response-reading permissions** for selected origins.

| Mechanism | Primary Question | How It Is Enforced |
| --- | --- | --- |
| SOP | Is a script on origin A allowed to read data from origin B? | The browser enforces same-origin rules and platform exceptions |
| CORS | Does server B allow JavaScript from origin A to read this response? | The server returns CORS response headers; the browser checks and enforces them |
| Authentication | Does the caller have a valid identity? | The server verifies a session, token, or other authentication mechanism |
| Authorization | Does that identity have permission to perform this action on the specific resource? | The server checks permissions by user, resource, and action |

CORS does **not** make two origins same-origin. Nor does it grant arbitrary read access to another page's DOM. CORS only applies to resource-loading/API protocols for which the browser defines CORS checks; some resources such as images can be displayed cross-origin in other ways, though reading pixels from a canvas can be restricted if the image was not loaded with appropriate CORS permissions.

## 4. Two Request Types: Simple Requests and Preflight

In documentation and day-to-day development, cross-origin requests are commonly divided into two groups: **simple requests** (requests that are simple under CORS criteria) and requests that require a **preflight**. This is a familiar shorthand for explaining browser behavior; the exact conditions are specified in the *CORS-safelisted method/header* rules of the Fetch Standard.

### 4.1 Simple Request

A request may skip preflight if its method and request headers belong to the CORS safelist and satisfy header-value restrictions. Common cases include:

- The method is `GET`, `HEAD`, or `POST`.
- Custom request headers only use safelisted headers such as `Accept`, `Accept-Language`, `Content-Language`, or `Content-Type` with an allowed media type.
- `Content-Type` is one of the common types: `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` (without violating additional standard limits).

Example:

```js
fetch("https://api.example.com/search?q=browser", {
  method: "GET",
});
```

Or submitting a POST form with standard form encoding. The browser can send the request directly; after receiving the response, the browser checks `Access-Control-Allow-Origin` before allowing JavaScript to read the response.

**Important security point:** A simple request can reach the server and trigger side effects even when the browser subsequently prevents JavaScript from reading the response. This is why CORS does not automatically prevent CSRF.

### 4.2 Preflight Request

If a request uses a non-safelisted method, a non-safelisted request header, or a `Content-Type` outside the safelisted group, the browser typically sends a preliminary check request called a **preflight**. A preflight uses the `OPTIONS` method to ask the server whether the actual request is permitted from this origin.

For example, the frontend sends JSON along with an `Authorization` header:

```js
fetch("https://api.example.com/orders/42", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer ACCESS_TOKEN",
  },
  body: JSON.stringify({ status: "confirmed" }),
});
```

Because `PATCH`, `application/json`, and `Authorization` are not in the safelisted request group, the browser sends a preflight similar to:

```http
OPTIONS /orders/42 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

If allowed, the server responds:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

If the preflight check succeeds, the browser proceeds to send the actual `PATCH` request. The actual request's response must also include appropriate CORS headers for JavaScript to read the result.

```mermaid
sequenceDiagram
    participant JS as Frontend
    participant B as Browser
    participant API as API server
    JS->>B: fetch PATCH + JSON + Authorization
    B->>API: OPTIONS + Origin + Access-Control-Request-*
    API-->>B: Allow-Origin / Allow-Methods / Allow-Headers
    alt Valid preflight
        B->>API: Actual PATCH request
        API-->>B: Response + CORS headers
        B-->>JS: Response readable
    else Invalid preflight
        B--xJS: Do not send actual request
    end
```

A preflight is a browser-generated request. It **normally does not carry cookies or HTTP credentials**; the server should not require a session cookie to answer a preflight. Having a preflight accepted also does not mean the actual request has been authenticated or authorized. The server must still verify credentials and permissions when handling the actual request.

### 4.3 Credentials Do Not Automatically Trigger Preflight

Fetch's `credentials: "include"` mode controls whether credentials are sent cross-origin, subject to cookie and browser rules. Enabling `include` by itself is not a condition that forces an otherwise safelisted request to preflight. The method, headers, and other CORS criteria determine whether a request needs a preflight.

## 5. Key CORS Response Headers

CORS is enforced primarily through **response headers**. No request header sent by the frontend can grant CORS permission to itself.

| Response Header | Meaning |
| --- | --- |
| `Access-Control-Allow-Origin` | Origin allowed to read the response; typically `https://app.example.com` or `*` for public non-credentialed responses |
| `Access-Control-Allow-Methods` | Methods permitted in cross-origin requests after preflight |
| `Access-Control-Allow-Headers` | Non-safelisted request headers accepted by the server after preflight |
| `Access-Control-Allow-Credentials` | Allows the browser to share the response when the request uses credentials mode `include`; value must be `true` |
| `Access-Control-Expose-Headers` | Additional response headers that JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache the preflight result in its CORS cache |
| `Vary: Origin` | Tells HTTP caches that the response may vary based on the `Origin` request header |

### 5.1 `Access-Control-Allow-Origin`

This is the core header. To allow only a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
```

An origin consists of scheme, host, and port if non-default; it does **not** include a path, query, fragment, or trailing `/` like a full URL. For example, `https://app.example.com/dashboard` is not a valid origin value for this header.

Wildcard:

```http
Access-Control-Allow-Origin: *
```

`*` is suitable for public resources that do not require credentials. It does **not** allow JavaScript to read responses to requests made with credentials mode `include`.

A server cannot send a comma-separated list of multiple origins in `Access-Control-Allow-Origin`. If multiple frontends are needed, the server must match the request's `Origin` against an **exact allowlist**, then return the single accepted origin. When responses vary by origin, add `Vary: Origin` so caches do not serve one origin's response to another.

Do not arbitrarily reflect every `Origin` value sent by a client. If a server always echoes back the requested origin without checking an allowlist, the CORS configuration effectively allows any website to read responses.

### 5.2 `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`

These two headers primarily answer preflight requests:

```http
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, Authorization, X-CSRF-Token
```

- `Access-Control-Allow-Methods` declares the methods the server permits under CORS.
- `Access-Control-Allow-Headers` declares the request headers the server accepts.
- Header names are case-insensitive per HTTP rules, but ensure the allowed values cover the exact headers requested by the browser.

Do not confuse `Access-Control-Allow-Headers` with `Access-Control-Expose-Headers`: one permits **sending request headers**, while the other permits JavaScript to **read response headers**.

### 5.3 `Access-Control-Expose-Headers`

JavaScript can only read a default set of safelisted response headers. If the frontend needs to read additional headers such as `X-Request-Id` or `Content-Disposition`, the server must expose them:

```http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition
```

Seeing a header appear in the Network panel does not mean JavaScript has permission to read it via `response.headers.get(...)`.

### 5.4 `Access-Control-Max-Age`

```http
Access-Control-Max-Age: 600
```

This value tells the browser how long (in seconds) it may cache the preflight result. Browsers may enforce their own upper limits, so do not assume large values are always honored as-is. Preflight caching reduces the number of `OPTIONS` requests; it is not API data caching and does not replace authorization checks on the actual request.

## 6. CORS with Credentials and Cookies

If the frontend needs to send session cookies to a cross-origin API, **both Fetch and the CORS response** must be configured, and the cookie must satisfy independent cookie policies.

```js
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include",
});
```

By default, Fetch uses `credentials: "same-origin"`; credentials are not sent on cross-origin requests by default. Use `include` when cross-origin credentials need to be sent. On the server side, return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Key rules:

- `Access-Control-Allow-Credentials` must have the exact value `true` for the browser to allow sharing a credentialed response.
- Do not use `Access-Control-Allow-Origin: *` for requests with credentials mode `include`; return a specific origin accepted by the allowlist.
- If the frontend needs to send `Authorization` or custom headers, the server must allow them in preflight via `Access-Control-Allow-Headers`.
- If JavaScript needs to read custom response headers, also declare `Access-Control-Expose-Headers`.
- Setting `credentials: "include"` does not bypass `SameSite`, `Secure`, domain/path, cookie expiration, or the browser's third-party cookie policies.

Example of an invalid configuration for a credentialed response:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser will not allow JavaScript to read the response under this configuration. Use a specific origin instead of a wildcard.

### 6.1 CORS Does Not Decide Whether Cookies Are Sent

CORS and cookies are two separate layers. `credentials: "include"` only tells Fetch to allow sending credentials under include mode; the browser still evaluates whether a cookie is eligible for the request. Factors to check include:

- Whether the cookie is host-only or has a `Domain` attribute.
- `Path`, expiration, `Secure`, and `HttpOnly`.
- `SameSite=Strict`, `Lax`, or `None`.
- Whether the request is truly same-site or cross-site, and whether it goes through an iframe.
- Whether the browser blocks or partitions third-party cookies in that context.

For example, `https://app.example.com` calling `https://api.example.com` is cross-origin but usually same-site under schemeful site rules. SOP/CORS still apply because the hosts differ; cookies may be treated in a same-site context, yet must still match domain/path and credentials mode. If the frontend is at `https://app.other.test`, requests to `api.example.com` are cross-site; cookies must also pass cross-site restrictions, typically requiring `SameSite=None; Secure`, and may still be blocked by browser policies.

## 7. CORS Is Not Authentication, Authorization, or CSRF Protection

This is the most important limitation of CORS.

### 7.1 CORS Does Not Block All Cross-Origin Requests

A browser can send certain cross-origin requests without preflight and only block JavaScript from reading the response afterward if the server does not allow it. HTML forms, images, navigations, and simple requests existed long before CORS. Therefore, CORS configuration cannot be used as the sole gate protecting state-changing operations.

For example, a malicious website could attempt to submit a POST form to a website where the user is logged in. If cookies are attached by the browser and the endpoint lacks CSRF protection, the server may execute the operation. The malicious page may not be able to read the response, but the action has already occurred.

### 7.2 CORS Does Not Block `curl`, Backends, or Custom Clients

The following command can send requests and read responses because `curl` does not enforce browser SOP/CORS:

```bash
curl -i https://api.example.com/profile
```

A mobile app, backend service, script, or user can call the API directly. The `Origin` header can be forged by an HTTP client; it is not proof of identity. **Never grant access to data solely because a request's `Origin` is in the CORS allowlist.**

### 7.3 CORS Does Not Replace CSRF Protection

For applications authenticated with cookies, design proper CSRF defenses, potentially combining:

- Server-verified CSRF tokens.
- Exact-policy `Origin` and/or `Referer` checks.
- `SameSite` cookies as a mitigation layer, not the sole layer.
- Fetch Metadata (`Sec-Fetch-Site`) as an additional signal.
- Never using `GET` for state-changing operations.
- Server-side authentication and authorization on every request.

A preflight can prevent a custom request from being sent if the check fails, but that does not turn CORS into a CSRF token. Attackers can still use other forms of cross-origin requests. In particular, a same-site but cross-origin subdomain can be a source of untrusted requests even when `SameSite` cookies are sent in a same-site context.

### 7.4 The Server Must Protect Data Itself

For example, an API must verify the session and resource ownership:

```text
GET /api/orders/42
  → authenticate session or access token
  → look up order 42
  → verify current user is authorized to read this order
  → return only permitted data
```

When a request is unauthorized, the server returns `401` or `403` (or `404` under a policy to avoid disclosing resource existence). CORS only decides whether the browser lets JavaScript read the response; the server must still make the security decision for the request.

## 8. Secure CORS Configuration

A configuration should start from the list of origins that genuinely need to read the API, the required methods and headers, and the credentials requirements. Example middleware pseudocode:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

function corsPolicy(req, res, next) {
  const origin = req.headers.origin;
  const allowed = origin && allowedOrigins.has(origin);

  // If the response varies by Origin, caches must key on Origin.
  res.vary("Origin");

  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
  }

  const requestedMethod = req.headers["access-control-request-method"];
  const isPreflight = req.method === "OPTIONS" && requestedMethod;

  if (isPreflight) {
    if (!allowed) return res.sendStatus(403);

    res.setHeader("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE");
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Content-Type, Authorization, X-CSRF-Token"
    );
    res.setHeader("Access-Control-Max-Age", "600");
    return res.sendStatus(204);
  }

  return next();
}
```

This is an illustrative flow example, not drop-in middleware for every framework. In production implementations, ensure CORS headers are also present on **error responses** that the frontend needs to read (e.g., `401`, `403`, `404`, `500`); handle `OPTIONS` properly with routers/proxies; omit credentials headers if an endpoint does not need credentials; and verify method/header policies per API. Middleware must run in the right order so early responses and exceptions do not accidentally bypass CORS headers.

Configuration principles:

1. **Explicit allowlist:** Compare origins strictly by scheme, host, and port; do not use `endsWith("example.com")` without a hostname boundary, as strings like `evil-example.com` would slip through.
2. **Allow only what is needed:** Do not open all methods/headers/credentials if the application only needs a small subset.
3. **Never reflect Origin unconditionally:** Only return verified origins.
4. **Handle credentials deliberately:** If using cookies or HTTP credentials, allow only specific origins and evaluate CSRF risk.
5. **Add `Vary: Origin` when responses depend on Origin:** Prevent caches from serving one origin's response to another origin.
6. **Apply to error responses:** Without CORS headers on a `401`, the frontend may only see a CORS error instead of reading the authentication status.
7. **Separate CORS from authorization:** The API must always authenticate, authorize, and validate data independently.

Do not allow `Origin: null` by default. A `null` value can come from opaque origin contexts such as certain sandboxed documents or `file:`/`data:` URLs. Broadly allowing `null` can grant read access to unintended contexts; if a special case exists, understand the source thoroughly and restrict it tightly.

## 9. Common Misconfigurations and Misconceptions

| Mistake | Symptom / Consequence | Remediation |
| --- | --- | --- |
| Using `Access-Control-Allow-Origin: *` with credentials | Browser refuses to share the credentialed response | Return a specific allowlisted origin and `Access-Control-Allow-Credentials: true` |
| Not handling `OPTIONS` | Preflight returns `404`, `405`, or an invalid redirect | Allow preflight through proxy/router and return required headers |
| Adding CORS headers only to `200` responses | Frontend cannot read `401`, `403`, `500` error bodies/statuses | Attach CORS headers consistently on relevant responses, including errors |
| Allowing origins via loose string checks | Untrusted websites may be granted access | Use standard URL/origin parsing and an exact allowlist |
| Reflecting any `Origin` | Any website can be allowed to read responses | Reflect only validated origins |
| Assuming CORS protects APIs from `curl` | API can still be called directly | Enforce server-side authentication, authorization, and rate limiting |
| Assuming CORS blocks CSRF | Simple requests can reach the server even when reading the response is blocked | CSRF tokens, SameSite, Origin/Fetch Metadata, and business rules |
| Forgetting `Vary: Origin` with dynamic origins | Shared caches may serve wrong responses across origins | Add `Vary: Origin` and inspect cache/CDN behavior |
| Confusing Allow-Headers with Expose-Headers | Requests succeed, but JS cannot read response headers | Choose the right header for request vs. response direction |
| Using `mode: "no-cors"` as a "fix" | Response becomes opaque; JS cannot read body/headers | Fix CORS on the server and call with the appropriate mode |

### 9.1 Why Is `mode: "no-cors"` Not a CORS Fix?

```js
const response = await fetch("https://api.example.com/data", {
  mode: "no-cors",
});
```

`no-cors` creates a request restricted in methods/headers and typically returns an **opaque response**. JavaScript cannot read the status, body, or headers like a normal response. This does not grant permission to read cross-origin data and does not solve JSON API integration requirements. Configure CORS properly on the server instead.

### 9.2 CORS and Caching

If an API returns a specific origin from an allowlist, the response can differ depending on `Origin`. The header:

```http
Vary: Origin
```

tells HTTP caches that the response varies by that request header. Without `Vary`, a CDN or shared cache could store a response with `Access-Control-Allow-Origin: https://app.example.com` and serve it to a request from a different origin. Check cache keys, CDN rules, and response headers along the actual request path.

## 10. Debugging CORS with DevTools

When the Console reports a CORS error, identify which step stopped the request instead of guessing header changes.

1. Open **DevTools → Network** and enable Preserve log if requests redirect or the page reloads.
2. Locate the API request and inspect **Request URL**, method, status, `Origin`, and credentials/cookies if present.
3. If an `OPTIONS` request exists, inspect the preflight request: `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
4. Check whether the preflight response includes `Access-Control-Allow-Origin` and the required methods and headers; check whether the origin matches exactly.
5. If preflight succeeded, check whether the actual request was sent.
6. Check whether the actual response also includes the appropriate CORS headers, even when the status is an error.
7. If using credentials, verify `credentials: "include"`, `Access-Control-Allow-Credentials: true`, the specific origin, and whether the browser allows sending the cookie.
8. Check whether redirects, reverse proxies, CDNs, caches, or middleware drop or overwrite headers.

| Observation in Network | Potential Issue to Check |
| --- | --- |
| `OPTIONS` present, no actual request | Preflight failed or was blocked by proxy/router |
| `OPTIONS` returns `404`/`405` | Server does not handle `OPTIONS` for the endpoint or router does not forward it |
| `OPTIONS` returns `200`/`204`, actual request sent, but JS still reports CORS | Actual response is missing or has invalid CORS headers |
| `Access-Control-Allow-Origin` does not match current page | Allowlist or origin logic is wrong; compare scheme, host, and port |
| Credentialed request, but ACAO is `*` | Needs a specific origin and `Access-Control-Allow-Credentials: true` |
| Network shows `401`/`403`, but JS reports CORS | Error response may be missing CORS headers; also check session/authorization |
| Cookie is absent from request | Check credentials mode and cookie policy; this is not necessarily a CORS error |

Console messages are a helpful signal, though they do not always show the full actual response. The Network panel, server logs, and proxy configs help pinpoint exactly how far the request got.

## 11. Local Verification Lab

Create two test servers:

- Frontend: `http://localhost:5173`.
- API: `http://localhost:3000`.

Different ports mean **cross-origin**, even with the same hostname `localhost`. Use dummy data and never put secrets in a lab environment.

### Test A — Simple Request Without CORS Headers

From the frontend, call:

```js
fetch("http://localhost:3000/api/demo")
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
```

On the API, return JSON without adding `Access-Control-Allow-Origin`. Observe the Console, Network panel, and server logs.

**Expected:** JavaScript cannot read the response due to CORS. The GET request may still have reached the server. Verify via server logs; do not infer that a CORS error means the server did not process the request.

### Test B — Allowing a Single Exact Origin

Add response headers on the API:

```http
Access-Control-Allow-Origin: http://localhost:5173
Vary: Origin
```

Call again from the frontend. Then test from a page on another port or change the frontend port.

**Expected:** The allowed origin can read the response; the disallowed origin cannot read the response from JavaScript. Port is part of the origin, so `localhost:5173` and `localhost:5174` are not the same.

### Test C — Observing Preflight

Send a request that requires preflight:

```js
fetch("http://localhost:3000/api/items/1", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    "X-Lab-Token": "demo",
  },
  body: JSON.stringify({ name: "sample" }),
});
```

Inspect the `OPTIONS` request in Network. Configure the API to return:

```http
Access-Control-Allow-Origin: http://localhost:5173
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Content-Type, X-Lab-Token
Access-Control-Max-Age: 600
```

Try removing `PATCH` from Allow-Methods or removing `X-Lab-Token` from Allow-Headers and resend.

**Expected:** When preflight does not allow the method/header, the browser does not send the actual PATCH request. When preflight succeeds, the actual PATCH response still needs matching CORS headers.

### Test D — Credentials and Wildcard

In a lab with a test cookie, call:

```js
fetch("http://localhost:3000/api/session", {
  credentials: "include",
});
```

Test a response with `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`, then switch to a specific origin while keeping `Access-Control-Allow-Credentials: true`.

**Expected:** Wildcard is invalid for sharing a credentialed response. After switching to a specific origin, you must also check whether the cookie satisfies sending conditions. With two different ports on the same hostname, cookies are not port-isolated; pay attention to domain/path and browser configuration when interpreting results.

### Test E — Using `curl` to See CORS Limitations

Send:

```bash
curl -i \
  -H "Origin: http://localhost:5173" \
  http://localhost:3000/api/demo
```

Observe the status, body, and CORS headers. Then try omitting `Origin` or sending a different origin value.

**Expected:** `curl` still reads the HTTP response regardless of whether the CORS headers allow it, because `curl` is not a browser and does not enforce SOP/CORS. This demonstrates that the server must authenticate and authorize requests itself.

## 12. Design Questions Before Enabling CORS

Before opening CORS on an API, answer:

- Which origins genuinely need to call this API? Does this include staging, localhost, admin, or dedicated tenant origins?
- Does the endpoint serve public data or personal data? Does it need cookies or an Authorization header?
- Which methods and request headers are actually needed? Can the allowlist be narrowed?
- Does the API handle `OPTIONS` preflights through gateways, reverse proxies, and middleware?
- Do `401`, `403`, `404`, and `500` responses need to be readable by the frontend?
- Does a dynamic origin configuration include `Vary: Origin` and cache properly on CDNs?
- Is CSRF protection aligned with the cookie and subdomain model?
- Does the API enforce authentication, per-resource authorization, input validation, and rate limiting independently of CORS?

There is no single safe CORS configuration for every application. Public non-credentialed resources may suit `*`; internal session-authenticated APIs generally need an exact allowlist and CSRF assessment. Choose a policy based on your product's actual data flows, authentication, and trust model.

## 13. Self-Check Questions

1. Why is `https://app.example.com` calling `https://api.example.com` still cross-origin even though they may be same-site?
2. When does a browser send an `OPTIONS` preflight? Name three factors that can require a request to preflight.
3. Can a simple POST without CORS headers reach the server and modify data? Why?
4. Why cannot `Access-Control-Allow-Origin: *` be used for credentialed responses?
5. Distinguish `Access-Control-Allow-Headers` from `Access-Control-Expose-Headers`.
6. When the Console reports a CORS error while Network shows `401`, what should you check in the browser and on the server?
7. Why can `curl` call an API even when a browser reports a CORS error?
8. If an API only allows the frontend's `Origin`, what else must the server check before returning a user's order?

## 14. Key Takeaways

**CORS is a browser-enforced mechanism driven by server-supplied response headers that allows or denies JavaScript access to cross-origin responses.** For requests requiring preflight, the browser sends `OPTIONS` to check methods and headers before sending the actual request. For simple requests, the request may already have been sent before the browser blocks JavaScript from reading the response.

Always separate three decisions: **does the browser send the request, does the server allow the operation, and is JavaScript allowed to read the response**. CORS addresses the third decision and supports the first on certain preflighted requests. Authentication, authorization, CSRF defense, cookie protection, and input validation remain the responsibility of the application/server.
