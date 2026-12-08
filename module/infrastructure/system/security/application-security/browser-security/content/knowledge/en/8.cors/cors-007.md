# CORS Allowed Headers: Controlling Cross-Origin Request Headers

## 1. What Is `Access-Control-Allow-Headers`?

When a web page's JavaScript sends a request to another origin, the browser applies **Cross-Origin Resource Sharing (CORS)** to decide whether JavaScript is allowed to read the response. For certain requests, before sending the actual request, the browser sends a check request called a **preflight** using the `OPTIONS` method. The server uses the **`Access-Control-Allow-Headers`** header to declare which **request headers** the client is permitted to include in that cross-origin request.

For example, a frontend at `https://app.example.test` needs to call an API at `https://api.example.test` and send an `X-Request-ID` header:

~~~js
const response = await fetch("https://api.example.test/v1/orders", {
  method: "GET",
  headers: {
    "X-Request-ID": "req-123"
  }
});
~~~

`X-Request-ID` does not belong to the CORS-safelisted request headers. The browser needs to verify permission to use this header via preflight. The API can return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: X-Request-ID
Vary: Origin
~~~

If the preflight is valid and the other CORS conditions are satisfied, the browser proceeds to send the actual `GET` request with `X-Request-ID`. If the header is not permitted, JavaScript is not granted permission to make the request under that CORS flow and will receive a CORS error.

This lesson belongs to the **CORS** chapter of the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module. It focuses on distinguishing request headers, response headers, and CORS headers; preflight conditions; configuring allowlists; limitations with credentials, wildcards, and browser-controlled headers; and finally verifying real behavior.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the role of `Access-Control-Allow-Headers` in CORS preflight.
2. Distinguish headers sent in a request, headers permitted to be sent, and response headers readable by JavaScript.
3. Identify CORS-safelisted request headers and scenarios where a header triggers preflight.
4. Understand why `Content-Type: application/json`, `Authorization`, and custom headers typically require preflight.
5. Configure header allowlists by origin, method, credentials, and endpoint.
6. Avoid wildcards or reflecting client-requested headers without validation.
7. Distinguish `Access-Control-Allow-Headers` from `Access-Control-Expose-Headers`.
8. Inspect preflights and actual requests in DevTools, Network, and server logs.

## 2. Distinguishing Three Commonly Confused Header Groups

In CORS, the phrase "allowed headers" easily causes confusion because multiple headers contain the word "header" yet serve different roles.

| Group | Header or Example | Who Sends It? | Meaning |
| --- | --- | --- | --- |
| Application request headers | `Content-Type`, `Authorization`, `X-Request-ID` | Client/browser | Metadata or request-control data. |
| CORS preflight request headers | `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` | Browser | Informs the server of the origin, method, and header names intended to be used. |
| CORS response permission headers | `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` | Server | Declares the permitted scope of cross-origin interaction. |
| API response headers | `X-Request-ID`, `Content-Disposition`, `ETag` | Server | Metadata returned to the client. |
| CORS response exposure header | `Access-Control-Expose-Headers` | Server | Declares which response headers JavaScript is allowed to read. |

Key points:

- `Access-Control-Allow-Headers` specifies the **request headers** the browser is allowed to send in a CORS request.
- `Access-Control-Expose-Headers` specifies the **response headers** JavaScript is allowed to read.
- `Access-Control-Request-Headers` is sent by the browser in preflight to list the names of request headers the actual request wants to use.
- `Access-Control-Allow-Origin` controls which origin may read the response; it does not replace header allowlists.

### 2.1. Preflight Flow Diagram

~~~mermaid
sequenceDiagram
    participant JS as JavaScript app.example.test
    participant Browser as Browser
    participant API as api.example.test

    JS->>Browser: fetch() with X-Request-ID
    Browser->>API: OPTIONS /v1/orders
    Note over Browser,API: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
    API-->>Browser: ACAO, ACAM, ACAH
    Note over Browser: Verify origin, method, and request headers
    Browser->>API: GET /v1/orders + X-Request-ID
    API-->>Browser: Response + CORS headers
    Browser-->>JS: Allow JavaScript to read response if CORS valid
~~~

Preflight is a **browser-side CORS policy check**, not user authentication or business authorization. The actual request must still be authenticated and authorized by the server.

## 3. When Does the Browser Send a Preflight?

A cross-origin request generally does not need a preflight if it satisfies all conditions of a **CORS-safelisted request**. When a request uses a method, header, or value outside that safe group, the browser normally sends a preflight first.

Common cases that trigger a preflight:

- Using methods like `PUT`, `PATCH`, or `DELETE` (outside the safelisted method group).
- Sending custom request headers such as `X-Request-ID`, `X-API-Key`, or `X-Client-Version`.
- Sending `Content-Type: application/json` because this MIME type is not safelisted.
- Sending `Authorization` or another request header outside the safelisted group.
- Using a header value that exceeds limits or violates safelist conditions.

Example:

~~~js
await fetch("https://api.example.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Client-Version": "2.4"
  },
  body: JSON.stringify({ productId: "P-42" })
});
~~~

The browser needs to check whether the server permits the `POST` method and the `Content-Type` and `X-Client-Version` headers.

### 3.1. CORS-Safelisted Request Headers

Core header names commonly treated as safelisted include:

| Header | Primary Limits / Conditions |
| --- | --- |
| `Accept` | Value must satisfy safelist rules, including byte limits and no CORS-unsafe bytes. |
| `Accept-Language` | Value must satisfy safelist rules. |
| `Content-Language` | Value must satisfy safelist rules. |
| `Content-Type` | MIME type essence must be one of the allowed types: `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`. |
| `Range` | Only a single byte range satisfying safelist conditions. |

Certain client-hint headers may have their own safelist rules depending on the specification/browser. When designing an API, test behavior on target browsers and never rely on an obscure header to bypass CORS checks.

Having a header name in the table does not make every value safelisted. The rules also inspect the **value**; header values containing unsafe bytes, excessive length, or invalid structure can disqualify the request from being simple.

### 3.2. Why Does JSON Usually Trigger Preflight?

`Content-Type` is only safelisted for a small set of MIME types. `application/json` is not among the three safelisted MIME types, so cross-origin `POST` JSON requests normally require preflight.

For example:

~~~http
Content-Type: application/json
~~~

Differs from:

~~~http
Content-Type: application/x-www-form-urlencoded
~~~

This does **not** mean form encoding is automatically safe against CSRF or injection. The safelist only governs CORS request-sending rules; the backend must still validate, authenticate, authorize, and defend against CSRF as appropriate.

### 3.3. Header Names Are Compared Case-Insensitively

HTTP header names are case-insensitive:

~~~http
X-Request-ID: req-123
x-request-id: req-123
X-REQUEST-ID: req-123
~~~

These forms refer to the same header name. Therefore, the server should normalize header names (typically to lowercase) before comparing against an allowlist. Never use case-sensitive string comparison to create unintended permission differences.

## 4. What Does a Preflight Request Look Like?

For a `POST` JSON request with `X-Client-Version`, the browser can send a preflight request like:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, x-client-version
~~~

Explanation:

- `OPTIONS`: preflight method.
- `Origin`: origin of the page initiating the request.
- `Access-Control-Request-Method`: method the actual request intends to use.
- `Access-Control-Request-Headers`: list of non-safelisted request header names the actual request wants to send.

The browser lists **header names**, without sending the `X-Client-Version` value or the JSON payload in the preflight. The server evaluates the requested names according to policy.

### 4.1. Preflight Response Allowing Headers

Example API allowing the frontend origin, `POST` method, and both request headers:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-Client-Version
Vary: Origin
~~~

If the actual request uses credentials, the CORS response must also configure credentials appropriately (see Section 7). If the server omits a required header, the browser may reject the request under CORS.

### 4.2. The Actual Request Follows Preflight

Once preflight succeeds, the browser sends the actual `POST` request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
X-Client-Version: 2.4

{"productId":"P-42"}
~~~

The server must handle the actual request like any normal API request: authenticate the user, verify permissions, validate the body, enforce CSRF defenses if the session mechanism requires them, and execute business logic. A successful preflight **does not** prove the user is authorized to create an order.

### 4.3. Preflight Normally Carries No Credentials

Per the CORS protocol, preflight requests are sent without the actual request's credentials. Therefore, the server should not require a user session cookie or bearer token to answer an `OPTIONS` preflight. Instead, the server evaluates the origin, method, and header names against CORS policy.

This does not turn `OPTIONS` into an authorization bypass: the actual request still undergoes authentication and authorization. For credentialed actual requests, CORS responses must satisfy credentialed CORS rules.

## 5. `Access-Control-Allow-Headers`: Syntax and Meaning

Example:

~~~http
Access-Control-Allow-Headers: Content-Type, Authorization, X-Request-ID
~~~

This is a list of request header names the server allows in preflighted cross-origin requests. The value consists of comma-separated header field names.

Notes:

- Header names are case-insensitive.
- Listed headers must be valid HTTP header names.
- This is **permission under browser CORS policy**, not an instruction for the backend to skip validation.
- Allowing a header does not require every request to send that header.
- Do not list a response header here expecting JavaScript to be able to read that response header.
- ACAH cannot grant JavaScript permission to set headers that the browser forbids scripts from setting.

Example where a server permits three request headers:

~~~http
Access-Control-Allow-Headers: Content-Type, Authorization, X-Request-ID
~~~

The frontend can use them if other CORS conditions are also met. The server must still validate the content, permissions, and purpose of each header.

### 5.1. Custom Headers Are Not Trustworthy Evidence

Some applications add headers such as:

~~~http
X-Internal-Request: true
X-User-Role: admin
X-Trusted-Client: yes
~~~

Header names like "internal," "trusted," or "admin" do not make that data trustworthy. Clients can send arbitrary headers through many HTTP tools. Even if CORS allows the browser to send that header, it remains untrusted client input.

Never rely on client-set custom request headers as sole proof of:

- Administrator role.
- User identity.
- Resource ownership.
- Whether the request passed authentication.
- Whether the request definitely originated from the official frontend.

Headers such as `X-User-Role` should be treated as untrusted input if supplied by clients. Permissions must be derived from verified sessions/tokens and backend policies.

## 6. Wildcard `*` in `Access-Control-Allow-Headers`

A server may return:

~~~http
Access-Control-Allow-Headers: *
~~~

However, `*` does not always mean "allow all headers."

### 6.1. When Requests Do Not Use Credentials

If the request does not use credentials mode `include`, the wildcard can be interpreted as allowing any request header **within CORS wildcard scope**.

There is a crucial exception: **`Authorization` is not covered by the wildcard**. If a request wants to send an `Authorization` header, the server must list it explicitly:

~~~http
Access-Control-Allow-Headers: Authorization, X-Request-ID
~~~

Do not rely on `Access-Control-Allow-Headers: *` to permit `Authorization`.

### 6.2. When Requests Use Credentials

When a request has credentials mode `include`, `*` in `Access-Control-Allow-Headers` is treated as the literal header name `*`, rather than a wildcard for all header names.

Example that is insufficient to allow `X-Request-ID` in a credentialed request:

~~~http
Access-Control-Allow-Headers: *
Access-Control-Allow-Credentials: true
~~~

The server must list headers explicitly:

~~~http
Access-Control-Allow-Headers: Content-Type, X-Request-ID
Access-Control-Allow-Credentials: true
~~~

In applications using credentials, an explicit allowlist is easier to audit and safer.

### 6.3. `Access-Control-Allow-Origin: *` Has Its Own Restrictions

Do not confuse a wildcard in ACAH with a wildcard in ACAO. For credentialed requests, browsers reject:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

The server must return a specific permitted origin, for example:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
~~~

These are two separate rules: ACAH governs request header names; ACAO governs which origin may read the response.

## 7. Credentials and Request Headers

Credentials can include cookies, browser-managed HTTP authentication, and client certificates in corresponding contexts. In the Fetch API, the `credentials` option controls how a request handles credentials:

~~~js
fetch("https://api.example.test/v1/profile", {
  method: "GET",
  credentials: "include"
});
~~~

For a credentialed CORS request, the server typically needs:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
~~~

If the request includes custom request headers, the preflight must explicitly permit those headers:

~~~http
Access-Control-Allow-Headers: X-Request-ID, Content-Type
~~~

Notes:

1. `credentials: "include"` does not bypass `SameSite`, `Secure`, cookie domain/path, or browser cookie policies.
2. ACAH does not turn cookies into a request header set manually by JavaScript; the browser manages cookies.
3. CORS credentials do not replace CSRF protection.
4. The backend must still verify sessions, tokens, authorization, and per-resource permissions.
5. Never use wildcards when credentialed CORS is needed; list exact origins and header names.

### 7.1. Fetch Example Using `Authorization` and a Custom Header

~~~js
const response = await fetch("https://api.example.test/v1/profile", {
  method: "GET",
  headers: {
    "Authorization": "Bearer ACCESS_TOKEN",
    "X-Request-ID": "req-789"
  }
});

if (!response.ok) {
  throw new Error("Could not fetch profile");
}

const profile = await response.json();
~~~

The browser will require a preflight because `Authorization` and `X-Request-ID` are non-safelisted request headers. The API must permit them via ACAH alongside policy-compliant origin/method headers.

**Note:** Bearer tokens accessible to JavaScript carry risk if the page suffers from XSS. CORS permitting the header does not mean the token is safely stored or protected. Manage tokens according to your threat model and defend against XSS.

## 8. Headers JavaScript Cannot Arbitrarily Set

`Access-Control-Allow-Headers` cannot grant JavaScript permission to set every header. Fetch defines **forbidden request-header names** and corresponding safeguards so the browser retains control over certain headers.

Examples of headers scripts cannot arbitrarily set:

- `Host` and `Content-Length`.
- `Cookie` and `Cookie2`.
- `Origin` (managed by the browser in applicable contexts).
- Headers with the `Sec-` prefix.
- Certain connection or protocol-control headers such as `Connection` and `Transfer-Encoding`.

The exact list has specific rules and exceptions in Fetch; these examples illustrate the principle rather than an exhaustive list.

Example:

~~~js
const headers = new Headers();
headers.set("X-Request-ID", "req-123");
headers.set("Cookie", "session=anything");
headers.set("Host", "internal.example.test");

console.log([...headers.entries()]);
~~~

Attempts to add forbidden headers may be ignored or handled according to Fetch rules. ACAH cannot override that.

If an application needs to send cookies, use appropriate credentials modes and cookie policies instead of attempting to craft a `Cookie` header. When `Origin` is needed, the browser sets it on applicable requests; servers must not treat values sent by non-browser clients as authentication proof.

## 9. `Access-Control-Allow-Headers` Differs from `Access-Control-Expose-Headers`

This is a frequently confused pair of headers.

### 9.1. Allowing Request Headers to Be Sent

`Access-Control-Allow-Headers` lets the browser use non-safelisted request headers in a cross-origin request after a successful preflight.

~~~http
Access-Control-Allow-Headers: X-Request-ID, Content-Type
~~~

### 9.2. Allowing JavaScript to Read Response Headers

Suppose the API returns:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
X-Request-ID: req-123
Content-Disposition: attachment; filename="report.csv"
~~~

Certain safelisted response headers are readable by JavaScript under CORS rules. Other headers must be exposed:

~~~http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition
~~~

Afterward, the frontend can read:

~~~js
const response = await fetch("https://api.example.test/report");
console.log(response.headers.get("X-Request-ID"));
console.log(response.headers.get("Content-Disposition"));
~~~

### 9.3. Do Not Use ACAH to Expose Response Headers

Misuse example:

~~~http
Access-Control-Allow-Headers: X-Request-ID
~~~

This header does **not** make the response header `X-Request-ID` readable by JavaScript. To expose that response header, you need:

~~~http
Access-Control-Expose-Headers: X-Request-ID
~~~

Sensitive response headers such as `Set-Cookie` are **forbidden response-header names** and cannot be exposed to JavaScript merely by listing them in `Access-Control-Expose-Headers`. Cookies are managed separately by the browser.

## 10. How Should a Server Build Its Allowlist?

A solid configuration starts from the actual requirements of each endpoint rather than enabling every header to silence errors.

Example order-creation endpoint contract:

| Request Header | Needed? | Reason | Policy |
| --- | --- | --- | --- |
| `Content-Type` | Yes | JSON body | Allow. |
| `Authorization` | Yes in bearer-token model | Auth token | Explicitly allow; verify token on backend. |
| `X-Request-ID` | Possibly | Correlation/trace ID | Allow if needed; restrict format and length. |
| `X-User-Role` | No | Never trust client-supplied roles | Disallow / never use for authorization. |
| `X-Internal-Request` | No | Not proof of internal origin | Never rely on this header to grant access. |

Example configuration for that route:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, Authorization, X-Request-ID
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

If the route does not use cookies or credentials, omit `Access-Control-Allow-Credentials` and design ACAO/ACAH under an appropriate non-credentialed policy. Avoid applying one overly broad configuration across all routes when endpoints have different sensitivity levels.

### 10.1. Server-Side Preflight Handling Flow

Conceptual flow:

1. Receive `OPTIONS` for the target resource.
2. Read `Origin`, `Access-Control-Request-Method`, and the `Access-Control-Request-Headers` list.
3. Match `Origin` against an exact allowlist (scheme, host, port).
4. Match the method against the methods supported by the endpoint.
5. Parse header names, normalize to lowercase, and verify each name against the endpoint's allowlist.
6. If valid, return the appropriate CORS response headers.
7. If invalid, do not grant CORS permissions; handle/log errors per policy without arbitrarily reflecting input.
8. When the actual request arrives, authenticate and authorize independently; validate header values and body.

**Never blindly reflect** `Access-Control-Request-Headers` into `Access-Control-Allow-Headers` without validation. Doing so lets the client propose its own header permissions. Check each name against a defined allowlist.

### 10.2. Allowlist Pseudocode

~~~js
const allowedOrigins = new Set([
  "https://app.example.test"
]);

const allowedMethods = new Set(["GET", "POST"]);

const allowedHeaders = new Set([
  "content-type",
  "authorization",
  "x-request-id"
]);

function parseRequestedHeaderNames(value) {
  if (!value) return [];

  return value
    .split(",")
    .map((name) => name.trim().toLowerCase())
    .filter(Boolean);
}

function evaluatePreflight(request) {
  const origin = request.headers.origin;
  const method = request.headers["access-control-request-method"];
  const requestedHeaders = parseRequestedHeaderNames(
    request.headers["access-control-request-headers"]
  );

  if (!allowedOrigins.has(origin)) return { allowed: false };
  if (!allowedMethods.has(method)) return { allowed: false };

  const allHeadersAllowed = requestedHeaders.every((name) =>
    allowedHeaders.has(name)
  );

  if (!allHeadersAllowed) return { allowed: false };

  return {
    allowed: true,
    origin,
    method,
    headers: requestedHeaders
  };
}
~~~

This is illustrative pseudocode, not complete middleware. Handle header parsing, token syntax, HTTP errors, endpoint mapping, credentials, caching, and CORS responses per your actual framework/server. Never interpret `allowed: true` as meaning the user is authorized to perform the business operation.

### 10.3. Do Not Require Session Authentication on Preflight

Because browser preflights do not carry the actual request's credentials, middleware requiring a login cookie on every `OPTIONS` request can cause legitimate CORS requests to fail before the actual request is ever sent.

How to handle it:

- Allow endpoints to answer preflights according to the configured origin/method/header policy.
- Do not perform data-mutating business logic in preflight.
- Do not return allowlists to arbitrary origins.
- Still enforce normal authentication/authorization on the actual request.
- For credentialed CORS, configure credentials properly on CORS responses; actual cookies remain subject to browser policy.

## 11. Preflight Cache and the `Vary` Header

A server can specify how long the browser may cache preflight results using:

~~~http
Access-Control-Max-Age: 600
~~~

The unit is seconds. Browsers may apply their own limits and do not necessarily cache for the exact server-requested duration.

Distinguish:

- **Browser preflight cache:** stores checked CORS permissions keyed by attributes related to origin, URL, method, and header names.
- **HTTP caches** and intermediate caches: follow separate rules. If responses vary by request headers or origin, configure `Vary` accordingly to prevent serving cached responses incorrectly.

Example where a server sets `Access-Control-Allow-Origin` dynamically per origin:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

If an HTTP cache stores `OPTIONS` responses that depend on origin, requested method, and requested headers, consider:

~~~http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Include only dimensions that genuinely affect the response. Incorrect cache configuration can cause CORS responses to be reused in inappropriate contexts.

## 12. Common Misconfigurations

### Mistake 1 — Allowing the Origin While Forgetting Headers

Frontend sends:

~~~js
fetch("https://api.example.test/data", {
  headers: { "X-Request-ID": "abc" }
});
~~~

Server only returns:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

Preflight does not allow `X-Request-ID`, so the browser blocks the CORS flow. Add the header name to ACAH if genuinely required.

### Mistake 2 — Misusing ACAH to Read Response Headers

Server wants the frontend to read `X-RateLimit-Remaining` but only returns:

~~~http
Access-Control-Allow-Headers: X-RateLimit-Remaining
~~~

Wrong direction. Needs `Access-Control-Expose-Headers`:

~~~http
Access-Control-Expose-Headers: X-RateLimit-Remaining
~~~

### Mistake 3 — Assuming `Content-Type: application/json` Is Safelisted

`application/json` is not among the three safelisted MIME types for `Content-Type`. Cross-origin `POST` JSON normally needs preflight. The server must permit `Content-Type` in ACAH.

### Mistake 4 — Using Wildcard with Credentials

~~~http
Access-Control-Allow-Headers: *
Access-Control-Allow-Credentials: true
~~~

Wildcard does not act as a list of all headers when credentials mode is `include`. List required header names explicitly.

### Mistake 5 — Forgetting That Wildcard Does Not Cover `Authorization`

~~~http
Access-Control-Allow-Headers: *
~~~

Insufficient to permit `Authorization`. Specify it explicitly:

~~~http
Access-Control-Allow-Headers: Authorization, Content-Type
~~~

### Mistake 6 — Reflecting Every Client-Requested Header

If a server copies `Access-Control-Request-Headers` directly into ACAH, the allowlist no longer expresses an explicit policy. Parse, normalize, and check each name against endpoint policy.

### Mistake 7 — Confusing ACAH with Authentication

Permitting `X-Admin-Action` in CORS does not prove the sender is an admin. Non-browser clients can also send that header. The backend must verify sessions/tokens and actual permissions.

### Mistake 8 — Ignoring Headers Forbidden for Script Control

Listing `Cookie`, `Host`, or `Origin` in ACAH does not give JavaScript permission to bypass forbidden header rules. Use the appropriate browser-managed mechanisms.

## 13. Decision Matrix: Does a Request Header Need ACAH?

| Request Header | Safelisted? | Usually Triggers Preflight Cross-Origin? | Notes |
| --- | --- | --- | --- |
| `Accept` with valid value | Yes | Not due to this header alone | Value must still satisfy safelist. |
| Valid `Accept-Language` | Yes | Not due to this header alone | Subject to value limits. |
| `Content-Type: application/x-www-form-urlencoded` | Yes | Not due to this header alone | Does not imply the request is business-safe. |
| `Content-Type: multipart/form-data` | Yes | Not due to this header alone | Browser normally manages boundary with `FormData`. |
| `Content-Type: text/plain` | Yes | Not due to this header alone | Still requires server-side content validation. |
| `Content-Type: application/json` | No | **Yes** | Requires `Content-Type` in ACAH. |
| `Authorization` | No | **Yes** | Must be listed explicitly; wildcard does not cover it. |
| `X-Request-ID` | No | **Yes** | Custom header. |
| `X-API-Key` | No | **Yes** | Should not be used as sole proof of authorization. |
| Valid single-range `Range` | Yes | Not due to this header alone | Multi-range requests may not be safelisted. |
| Script-set `Cookie` | Forbidden | Scripts cannot arbitrarily set it | Browser manages cookies. |
| Script-set `Host` | Forbidden | Scripts cannot arbitrarily set it | Browser/network stack manages it. |

If a request already preflights because of a non-safelisted method, the browser checks both the method and all non-safelisted request headers the actual request plans to send. The table above describes the effect of individual headers; other factors in the request can still trigger preflight.

## 14. Lab A — Observing Preflight in DevTools

Run in a local or staging environment you control. Setup:

- Frontend: `http://localhost:3000`.
- API: `http://localhost:4000`.
- API exposes endpoint `POST /v1/demo` and handles `OPTIONS` for it.

Open DevTools → **Network**, enable Preserve log, and run from the frontend:

~~~js
fetch("http://localhost:4000/v1/demo", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Request-ID": "demo-001"
  },
  body: JSON.stringify({ message: "hello" })
});
~~~

Observe:

1. The `OPTIONS` request appears first.
2. In Request Headers, find `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Preflight typically lists `content-type` and `x-request-id` in the request header.
4. In Response Headers, check `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.
5. If preflight succeeds, observe the actual `POST` request and its response.

If the API does not return ACAH for `X-Request-ID`, the browser will report a CORS error and prevent JavaScript from completing that cross-origin flow.

## 15. Lab B — Comparing Safelisted and Non-Safelisted Headers

From the same frontend, test each request:

~~~js
// Usually no preflight because Accept is safelisted with an appropriate value.
fetch("http://localhost:4000/v1/demo", {
  headers: { "Accept": "application/json" }
});

// Usually preflights because X-Debug is a custom header.
fetch("http://localhost:4000/v1/demo", {
  headers: { "X-Debug": "1" }
});

// Usually preflights because application/json is not a safelisted Content-Type.
fetch("http://localhost:4000/v1/demo", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ ok: true })
});
~~~

Record the number of `OPTIONS` requests and the headers listed by the browser. Change `Content-Type` values or use an `Accept` value that violates safelist rules in the test environment to see how behavior changes.

Do not draw conclusions from header names alone: **values and the full request** can affect the preflight decision.

## 16. Lab C — Testing Wildcards and `Authorization`

On the test API, first configure:

~~~http
Access-Control-Allow-Origin: http://localhost:3000
Access-Control-Allow-Headers: *
~~~

From the frontend, try sending a custom header:

~~~js
fetch("http://localhost:4000/v1/demo", {
  headers: { "X-Debug": "1" }
});
~~~

Observe behavior for a request without credentials.

Next, test:

~~~js
fetch("http://localhost:4000/v1/demo", {
  headers: { "Authorization": "Bearer demo-token" }
});
~~~

Wildcard does not cover `Authorization`; the server must allow it explicitly:

~~~http
Access-Control-Allow-Headers: Authorization, X-Debug
~~~

Finally, test a request with `credentials: "include"` and verify wildcard no longer means "any header." Use only dummy tokens in the lab, never real credentials.

## 17. Lab D — Distinguishing ACAH and ACEH

Have the test API return:

~~~http
X-Request-ID: demo-123
Content-Disposition: attachment; filename="demo.txt"
~~~

Frontend:

~~~js
const response = await fetch("http://localhost:4000/v1/demo");

console.log(response.headers.get("Content-Type"));
console.log(response.headers.get("X-Request-ID"));
console.log(response.headers.get("Content-Disposition"));
~~~

Initially, non-safelisted response headers cannot be read via the Fetch API. Add to the response:

~~~http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition
~~~

Call again and observe. Do not change ACAH to solve this lab; ACAH applies to request headers, whereas ACEH applies to response headers.

## 18. Review Checklist for Allowed Headers Configuration

- [ ] Enumerate the exact request headers the frontend genuinely needs per endpoint.
- [ ] Distinguish safelisted headers from headers that trigger preflight; inspect both names and values.
- [ ] Verify whether `Content-Type` uses a safelisted MIME type.
- [ ] Explicitly list `Authorization` when needed; do not rely on wildcards.
- [ ] For credentialed requests, use specific origins and header names; do not use wildcards as a catch-all list.
- [ ] Normalize header names case-insensitively before checking the allowlist.
- [ ] Never arbitrarily reflect `Access-Control-Request-Headers`.
- [ ] Never permit headers pretending to assert internal roles/privileges just because the frontend asks for them.
- [ ] Do not attempt to permit forbidden request headers such as `Cookie` or `Host` via ACAH.
- [ ] Handle `OPTIONS` preflight independently of the actual request's session cookie; execute no business logic in preflight.
- [ ] Actual requests must still authenticate, authorize, and validate header values and bodies.
- [ ] If JavaScript needs to read response headers, configure ACEH separately; do not confuse it with ACAH.
- [ ] When ACAO varies by origin, return `Vary: Origin`; if HTTP caching of `OPTIONS` depends on method/headers, configure `Vary` accordingly.
- [ ] Set a reasonable `Access-Control-Max-Age` and verify actual caching behavior.
- [ ] Test in target browsers using Network and server logs; never use `curl` to declare browser CORS working.

## 19. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "ACAH lets JavaScript read response headers." | **False** | Use `Access-Control-Expose-Headers` for that. |
| "CORS-safelisted means the data is safe." | **False** | The safelist only affects preflight; it does not prove content safety. |
| "POST JSON is always a simple request." | **False** | `application/json` is not a safelisted `Content-Type`. |
| "ACAO alone is enough for all custom headers." | **False** | Non-safelisted request headers must be permitted via preflight. |
| "`Access-Control-Allow-Headers: *` always allows everything." | **False** | Has limitations with credentials and the `Authorization` exception. |
| "Allowing `Authorization` means the token is valid." | **False** | The backend must verify tokens and permissions. |
| "ACAH can let JavaScript set `Cookie` or `Host`." | **False** | Forbidden request-header rules still apply. |
| "`OPTIONS` preflight already authenticated the user." | **False** | Preflight normally carries no credentials; actual requests must authenticate. |
| "CORS replaces CSRF defense." | **False** | Some cross-origin requests can still be sent without reading the response. |
| "Succeeding with `curl` proves CORS is right." | **False** | `curl` does not enforce SOP/CORS like a browser. |
| "Header names are case-sensitive." | **False** | HTTP field names are case-insensitive. |
| "Just allow all `X-*` headers to avoid frontend errors." | **False** | Overly broad permissions reduce policy control. |

## 20. Summary

`Access-Control-Allow-Headers` is part of CORS preflight, enabling the server to declare which **request header names** the browser is allowed to use in a cross-origin request. It works alongside `Access-Control-Allow-Origin` and `Access-Control-Allow-Methods` to verify policy before the actual request.

Three principles to remember:

1. **Right direction:** ACAH permits request headers; ACEH permits JavaScript to read response headers. Never mix up the two.
2. **Right scope:** Header safelisting has conditions; custom headers, JSON `Content-Type`, and `Authorization` usually require preflight. Wildcards have limitations, especially with credentials and `Authorization`.
3. **Right responsibility:** CORS is not authentication, authorization, or CSRF protection. The server must allowlist origins/methods/headers as needed, validate inputs, and verify permissions on the actual request.

When debugging a CORS error, examine step by step: **did the request preflight, which headers did the browser request, which headers did the server allow, were credentials used, and did the actual request reach the backend?** This approach lets you fix configurations accurately while keeping cross-origin policies at the minimum necessary scope.
