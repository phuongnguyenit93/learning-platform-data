# Access-Control-Allow-Credentials — Allowing Credentialed Responses to Be Shared

> **Chapter:** CORS  
> **Objectives:** Understand how browsers handle cross-origin requests carrying cookies or authentication credentials; distinguish Fetch credentials mode from cookie policies; properly configure `Access-Control-Allow-Credentials` and `Access-Control-Allow-Origin`; handle preflight, caching, and server-side security checks.

## 1. The Problem: Request Has Cookies, Yet JavaScript Cannot Read the Response

Suppose the frontend is running at `https://app.example.com` and the login API is at `https://api.example.com`. The user has already logged in on the API; the browser may hold a session cookie. The frontend wants to fetch account data:

```js
const response = await fetch("https://api.example.com/account", {
  credentials: "include",
});

const account = await response.json();
console.log(account);
```

The two URLs have different **origins** because their hostnames differ. By default, browsers do not expose every cross-origin response to JavaScript. When a request requires credentials, the server must explicitly declare the permitted origin and consent to share the response in credentialed mode.

The two core response headers are:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

The first header specifies the exact origin allowed to read the response. The second indicates that the server permits the browser to share the response in a credentialed request context. If either condition is missing, JavaScript may receive a CORS error even though the actual request was sent and processed by the server.

**`Access-Control-Allow-Credentials` does not automatically send cookies and does not log users in.** It is only one part of the CORS decision regarding whether JavaScript may read the response. Whether cookies are actually sent also depends on the Fetch credentials mode, cookie attributes, and browser privacy policies.

## 2. What Are Credentials?

In Fetch, *credentials* are browser-managed authentication credentials that can be attached to a request, such as:

- Cookies matching the target URL.
- HTTP authentication credentials managed by the browser.
- TLS client certificates in environments using client-certificate authentication.

An application-supplied `Authorization` header warrants separate attention: it is a request header excluded from CORS wildcards and must be explicitly listed in `Access-Control-Allow-Headers` when the request requires a preflight. Do not confuse adding this header with enabling Fetch credentials mode.

The Fetch API has a `credentials` property with three values:

| Value | Meaning |
| --- | --- |
| `same-origin` | Only send credentials for same-origin requests. This is the Fetch default. |
| `include` | Allow sending credentials even on cross-origin requests, if cookie and browser policies permit. |
| `omit` | Do not send browser credentials and do not use credentials in the response. |

Examples:

```js
// Default: credentials: "same-origin"
fetch("https://api.example.com/public");

// Allow sending credentials for a cross-origin request
fetch("https://api.example.com/account", {
  credentials: "include",
});

// Explicitly omit credentials
fetch("https://api.example.com/public", {
  credentials: "omit",
});
```

For XMLHttpRequest, `withCredentials` defaults to `false` for cross-origin requests. To send credentials in that case, the application must set:

```js
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.com/account");
xhr.withCredentials = true;
xhr.onload = () => console.log(xhr.responseText);
xhr.send();
```

Fetch credentials mode and XHR `withCredentials` are client-side choices. They cannot force the browser to send cookies blocked by `SameSite`, third-party cookie policies, partitioning, the `Secure` attribute, or Domain/Path scoping.

## 3. Three Independent Conditions to Distinguish

When an application calls a cookie-authenticated API, there are at least three separate questions:

1. **Does the client allow the request to carry credentials?** Fetch must use `credentials: "include"` for cross-origin requests; XHR must set `withCredentials = true`.
2. **Is the cookie eligible to be sent?** The browser checks `Domain`, `Path`, `Secure`, `SameSite`, expiration, third-party cookie policies, and other restrictions.
3. **Is JavaScript allowed to read the response?** CORS must allow the specific origin and allow credentials.

```mermaid
flowchart TD
  A["JavaScript calls cross-origin API"] --> B{"Credentials mode = include?"}
  B -->|No| C["Do not send browser credentials cross-origin"]
  B -->|Yes| D["Browser evaluates cookie/auth policy"]
  D --> E["Request may carry credentials"]
  C --> F["Server processes request per app policy"]
  E --> F
  F --> G["Server returns response"]
  G --> H{"ACAO matches specific origin?"}
  H -->|No| X["Browser refuses to share response with script"]
  H -->|Yes| I{"ACAC has value true?"}
  I -->|No| X
  I -->|Yes| J["Script can read response if other CORS checks pass"]
```

The diagram emphasizes that CORS is a response-reading boundary. The browser can send the request first and then refuse to share the response with JavaScript. Therefore, a CORS error does not prove the server never received the request.

## 4. Configuring `Access-Control-Allow-Credentials` Properly

When a request includes credentials and JavaScript needs to read the response, the server must return both headers:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

Rules to remember:

- `Access-Control-Allow-Origin` must contain **a single specific permitted origin**, e.g., `https://app.example.com`. No path or trailing slash.
- `Access-Control-Allow-Credentials` must have the exact lowercase value `true`. Do not use `True`, `TRUE`, or `1`.
- Never use `Access-Control-Allow-Origin: *` for credentialed responses. Wildcards are invalid when Fetch credentials mode is `include`.
- If the server selects the origin dynamically based on the request `Origin`, emit `Vary: Origin` so caches do not serve one origin's response to another origin.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"id":"u-123","displayName":"An"}
```

The `Access-Control-Allow-Origin` value must match the origin sent by the browser, including scheme, canonical hostname, and port if non-default. Never reflect arbitrary `Origin` values without checking an allowlist.

### Why Can Wildcards Not Be Used?

If the server returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

the browser will not let JavaScript read the response under credentials mode `include`. Wildcard means public to every origin; it cannot simultaneously express permission to read credentialed data for a specific session.

If the API is genuinely public and does not need credentials, wildcard can be appropriate:

```http
Access-Control-Allow-Origin: *
```

However, do not enable credentials just because one frontend wants a uniform fetch call. Determine whether the data requires a login session and grant only the minimum necessary sharing permissions.

## 5. Preflight When Requests Have Credentials

A cross-origin request may require a **preflight** if it uses a non-simple method or request header. For example:

```js
fetch("https://api.example.com/account", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": "token-value",
  },
  body: JSON.stringify({ action: "refresh" }),
});
```

The browser may send a preliminary check request:

```http
OPTIONS /account HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

**A preflight request does not carry the actual request's credentials.** The server must handle `OPTIONS` without demanding the user's session cookie, or the browser cannot complete the check to send the actual request. Still, the server should validate the requested origin, method, and headers, and never return sensitive business data in a preflight response.

The preflight response for the example above can be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Once preflight succeeds, the browser sends the actual request according to credentials mode and cookie policies. The **actual** response must also include a matching `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true` for JavaScript to read the body.

Preflight is not user authentication. It has no session cookie; the server should never rely on `OPTIONS` to decide whether a user is permitted to modify an account. The actual request must be authenticated, authorized, and checked for CSRF as usual.

### What Preflight Checks

| Response Header | Role |
| --- | --- |
| `Access-Control-Allow-Origin` | Origin allowed for CORS sharing |
| `Access-Control-Allow-Credentials` | Allows sharing responses of credentialed requests |
| `Access-Control-Allow-Methods` | Methods permitted for the actual request |
| `Access-Control-Allow-Headers` | Request headers permitted |
| `Access-Control-Max-Age` | Duration the browser may cache the preflight result, within browser limits |

Not every cross-origin request preflights. Some simple requests can be sent directly; this is why CORS cannot be used as the sole anti-CSRF mechanism.

## 6. Wildcards in Other CORS Headers

When a request uses credentials mode `include`, `*` no longer means "any value" in several CORS headers:

| Header | Wildcard | With Credentials Mode `include` |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | `*` | Invalid; must specify exact origin |
| `Access-Control-Allow-Methods` | `*` | Does not act as a wildcard; list specific methods |
| `Access-Control-Allow-Headers` | `*` | Does not act as a wildcard; list specific headers |
| `Access-Control-Expose-Headers` | `*` | Does not mean expose all headers; list readable headers |

Specifically, `Authorization` is a **CORS non-wildcard request-header name**. If a request needs to send this header across a preflight, the server must list it explicitly:

```http
Access-Control-Allow-Headers: Authorization, Content-Type
```

Example exposing custom headers for the frontend to read:

```http
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
```

List only the exact methods and headers the frontend needs. Overly broad allowances increase integration surface area and complicate auditing, especially on APIs holding personal data.

## 7. Cookies Remain Subject to `SameSite` and Browser Privacy Policies

`credentials: "include"` only allows Fetch to send cross-origin credentials. Cookies must still satisfy cookie attributes and browser policies:

- **Domain and Path:** the cookie must match the request's hostname/path scope.
- **Secure:** cookies with this attribute are only sent over secure connections per cookie rules.
- **SameSite:** `Strict`, `Lax`, or `None` controls cookie transmission in same-site/cross-site contexts. Cross-site cookies normally require `SameSite=None; Secure`.
- **Third-party cookie policy:** browsers or user settings may block third-party cookies even when `SameSite=None; Secure` is set.
- **Partitioning:** some browsers partition cookies/storage by top-level site, preventing cookies in iframes or third-party contexts from being shared as before.

Example session cookie for scenarios where cross-site transmission is genuinely required:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=None
```

This does not guarantee the cookie will always be sent: third-party cookie policies, partitioning, expiration, `Domain`, and other limits still apply.

### Same-Site Does Not Mean Same-Origin

`https://app.example.com` and `https://api.example.com` can be same-site yet cross-origin. Fetch defaults to `credentials: "same-origin"`, so credentials **are not sent to a cross-origin API simply because the two hosts are same-site**. To allow browser credentials on cross-origin requests, the client needs `include`; cookies must still pass their own conditions afterward.

Conversely, two cross-site websites may need `SameSite=None; Secure` if cookies are genuinely used in a cross-site context, though browsers can still block or partition third-party cookies.

## 8. Secure Server Configuration: Allowlist Instead of Reflecting `Origin`

A common anti-pattern:

```js
// WRONG: reflects any Origin and grants read access to credentialed responses.
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

If an endpoint returns private session data, an attacker's website can cause the browser to send a credentialed request and read the response whenever the server allows all origins. This can become a severe **CORS misconfiguration** vulnerability.

Use an explicit origin allowlist instead:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

function applyCors(req, res) {
  const origin = req.headers.origin;

  // Response varies by Origin: tell caches to key variants.
  res.setHeader("Vary", "Origin");

  if (typeof origin !== "string" || !allowedOrigins.has(origin)) {
    return false;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.setHeader(
    "Access-Control-Expose-Headers",
    "X-Request-Id"
  );
  return true;
}
```

This is an illustrative Node-style server example; in real systems, integrate with your framework, merge existing `Vary` values rather than overwriting arbitrarily, and apply middleware in the proper order. More importantly, treat the allowlist as security configuration.

### Why Should `Origin: null` Not Be Permitted?

Certain contexts can send `Origin: null`, such as opaque-origin documents, sandboxed iframes, or special environments. If a server permits `null` with credentials, unrelated documents can fall into the allowed group. Only accept `null` when there is a specific business requirement, a completed risk analysis, and reliable additional bindings; reject it by default.

### Do Not Use Loose Regexes to Allow Subdomains

Avoid checks like:

```js
if (origin.endsWith("example.com")) {
  // Unsafe: attackerexample.com also matches.
}
```

If a group of subdomains genuinely needs access, parse the origin with a URL parser, normalize the hostname, and check label boundaries along with scheme and port. Also evaluate whether every subdomain shares the same trust level. An explicit list of origins is usually safer than suffix wildcards.

## 9. Caching and `Vary: Origin`

When a server responds differently based on the `Origin` header, caches must know which response belongs to which origin. If the server returns:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

then `Vary: Origin` informs caches that `Origin` affects the response. Missing `Vary` in a dynamic-origin setup can cause caches to serve a CORS response generated for one origin to a different origin.

For dynamic preflight responses, caches may also need to distinguish:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

`Access-Control-Max-Age` controls how long browsers cache preflight results within browser limits. Preflight caching is not authentication caching: the browser still executes the actual request and the server must still verify the session and permissions.

If using a CDN or reverse proxy, verify cache configuration at **every layer**. Do not inspect only headers emitted by the application; verify the final response received by the browser.

## 10. `Access-Control-Allow-Credentials` Is Not a CSRF Defense

CORS primarily controls **whether JavaScript may read the response**. CSRF is about **whether a request can cause the server to execute an unintended action**.

For example, a malicious website creates a form submitting a request to a bank's transfer endpoint. The browser may attach session cookies in certain contexts; the malicious website does not necessarily need to read the response to cause an effect. For simple requests, the browser may not send a preflight beforehand.

Therefore:

- The server must verify authentication and authorization on every sensitive operation.
- Use CSRF tokens or anti-CSRF mechanisms suited to the cookie/session architecture.
- Consider `SameSite`, `Origin`/`Referer` verification, and Fetch Metadata as additional layers.
- Never use `GET` for state-changing actions.
- CORS must restrict which origins may read responses, but must never be treated as authorization or CSRF protection.

A request may already have been executed by the server even when calling JavaScript cannot read the response due to a CORS error. The frontend must never infer that "fetch rejected" guarantees an operation did not occur; financial operations require idempotency, clear transaction states, and server-side error handling.

## 11. End-to-End Implementation Pattern

### Client: Fetch

```js
async function loadAccount() {
  const response = await fetch("https://api.example.com/account", {
    method: "GET",
    credentials: "include",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("API returned HTTP " + response.status);
  }

  return response.json();
}
```

### Server: Actual Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"id":"u-123","role":"customer"}
```

### Server: Preflight for POST JSON

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The preflight response contains no account data and requires no session cookie. When the actual `POST` request arrives, the server must authenticate the session, validate the CSRF token, authorize the action, validate input, and return the proper CORS headers if the origin is allowed to read the result.

### When Using an `Authorization` Header

```js
fetch("https://api.example.com/account", {
  credentials: "include",
  headers: {
    Authorization: "Bearer access-token",
    Accept: "application/json",
  },
});
```

The `Authorization` header normally requires preflight and must be explicitly listed in `Access-Control-Allow-Headers`. Never place access tokens in URL query strings; URLs easily leak into logs, browser history, referrers, or monitoring tools.

## 12. Diagnosing Credentialed CORS Failures

When a request fails, inspect both **Network** and **Console**. Do not rely solely on a "blocked by CORS" message.

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Browser reports wildcard origin cannot be used with credentials | Server returns `Access-Control-Allow-Origin: *` | Return a specific origin from the allowlist |
| Credentials mode is `include` but credential permission is missing | Missing or invalid `Access-Control-Allow-Credentials` | Actual response must have the exact value `true` |
| Preflight fails | `OPTIONS` blocked by auth middleware or missing allow-method/header | Inspect `OPTIONS` in Network and response headers |
| Preflight succeeds but actual request has no cookie | Cookie fails Domain/Path, `SameSite`, `Secure`, or is blocked by browser | Check Request Cookies and cookie blocked reasons |
| Request is sent but JavaScript cannot read body | Missing/invalid CORS headers on actual response | Check endpoint's actual response, including error responses |
| API returns 401/403 | Expired session, cookie not sent, invalid token/permissions | Check server logs and auth; CORS does not grant access rights |
| Origin allowed yet cache serves another origin's headers | Missing or misconfigured `Vary: Origin` | Inspect CDN/proxy and cache keys |
| `Authorization` header rejected | Not listed in `Access-Control-Allow-Headers` | Explicitly allow `Authorization` on preflight |

### Distinguishing Unsent Requests from Unshared Responses

1. Open Network and enable Preserve log.
2. Locate any `OPTIONS` request; inspect its status and allow-method/header/origin headers.
3. Locate the actual request; verify whether it appeared and whether request cookies were sent.
4. Open the actual response; check `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`.
5. Correlate Console errors with server logs. A `200` response can exist in Network while JavaScript lacks permission to read it.

Never disable browser security, use extensions to disable CORS, or open the allowlist to all origins to "fix" issues in production. Pinpoint the exact layer rejecting the flow.

## 13. Local Verification Experiment

This experiment illustrates the difference between non-credentialed requests, credentialed CORS, and wildcard failures. Use two local origins, such as frontend `http://localhost:8000` and API `http://localhost:8001`. Never use production cookies or data.

### Step 1 — API Returns CORS Headers

Create a test API endpoint that responds based on an allowlist containing only `http://localhost:8000`. When the origin matches, return:

```http
Access-Control-Allow-Origin: http://localhost:8000
Access-Control-Allow-Credentials: true
Vary: Origin
```

For `OPTIONS` requests, also return the test methods/headers without requiring a session cookie:

```http
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-Demo-Header
Access-Control-Max-Age: 300
```

Ensure the endpoint only serves mock data and performs no sensitive actions.

### Step 2 — Call the API with Fetch

```js
const response = await fetch("http://localhost:8001/demo", {
  credentials: "include",
});

console.log(response.status);
console.log(await response.text());
```

Observe the request and response. To test cookies in a controlled way, you can have the server set a test cookie with appropriate attributes and inspect Network; never assume a cookie will be sent solely because `include` was specified.

### Step 3 — Test Misconfigurations

Change the API response to:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Keep Fetch `credentials: "include"`. The browser will refuse to share the response with the script. Next, omit `Access-Control-Allow-Credentials` or change its value to `True` to observe the corresponding errors.

### Step 4 — Test Preflight

Send a POST JSON request or add `X-Demo-Header` so the browser requires `OPTIONS`. Intentionally omit `X-Demo-Header` from `Access-Control-Allow-Headers`; preflight will fail and the browser will not send the actual request. Restore the header and observe the POST request.

**Expected conclusion:** client credentials mode, cookie policy, and CORS response headers are distinct conditions. Only when all required conditions are satisfied can JavaScript read a credentialed response.

## 14. Checklist for Implementing `Access-Control-Allow-Credentials`

- Enable credentials only on endpoints that genuinely require cookies or browser-managed credentials.
- Use `credentials: "include"` or `withCredentials = true` only where needed; do not enable it out of habit on every request.
- Verify `Domain`, `Path`, `Secure`, `SameSite`, expiration, and third-party cookie policies.
- Use an exact origin allowlist; never reflect arbitrary `Origin` values.
- Return `Access-Control-Allow-Origin` set to the exact permitted origin; never use `*` for credentialed responses.
- Return `Access-Control-Allow-Credentials: true` in exact lowercase `true` on actual responses and necessary preflight responses.
- For preflights, list specific methods and request headers; do not require session cookies to answer `OPTIONS`.
- For `Authorization`, list it explicitly in `Access-Control-Allow-Headers`.
- Use `Vary: Origin` when responses depend on `Origin`; consider including preflight request headers in cache variation.
- Disallow `Origin: null` unless there is a specific reason and completed security review.
- Enforce authentication, authorization, and CSRF protection on the server; CORS does not replace them.
- Test both success and error responses, preflights, CDN/proxy caches, and behavior across target browsers.

## 15. Self-Check Questions

1. Why does `credentials: "include"` not guarantee cookies will definitely be sent?
2. For credentialed requests, why is `Access-Control-Allow-Origin: *` invalid?
3. What exact value must `Access-Control-Allow-Credentials` have, and why must it be lowercase?
4. Why does a preflight not carry session cookies, yet the preflight response must still grant CORS configuration matching the actual request?
5. Why does Fetch's default `same-origin` not send cookies to a cross-origin API even when the two hosts are same-site?
6. Why does `SameSite=None; Secure` still not guarantee third-party cookies are always sent?
7. Why can reflecting any `Origin` alongside `Access-Control-Allow-Credentials: true` create a data-exposure vulnerability?
8. How does `Vary: Origin` protect cache correctness?
9. Why does CORS not replace CSRF tokens and server-side permission checks?

**Key Takeaway:** `Access-Control-Allow-Credentials: true` signals the browser to allow sharing cross-origin responses in credentialed mode when the remaining CORS checks pass. It does not send cookies by itself, does not bypass `SameSite` or third-party cookie policies, and does not authenticate users. A secure configuration requires a specific origin allowlist, exact `Access-Control-Allow-Origin`, proper preflight handling, `Vary: Origin` caching, and server-side authentication, authorization, and CSRF protection.
