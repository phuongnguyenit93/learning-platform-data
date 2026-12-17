# Inspecting Response Headers in a Real Browser

## Objectives

CORS (Cross-Origin Resource Sharing) is the mechanism browsers use to decide whether a web page is allowed to read a response from a different origin. CORS is typically configured in the application, API gateway, or reverse proxy, yet the outcome must be verified in a browser because the browser is the component that enforces the Same-Origin Policy and the CORS protocol.

Seeing a header in server configuration or in an HTTP command response does not prove a browser will accept the response. The browser also evaluates the actual origin, request type, preflight, credentials, redirects, the final response, and Fetch/CORS rules.

After this lesson, you will be able to:

- Identify the calling page's origin and inspect CORS headers on actual responses.
- Distinguish `OPTIONS` preflight requests from actual requests.
- Verify `Allow-Origin`, `Allow-Credentials`, `Allow-Methods`, `Allow-Headers`, and `Expose-Headers`.
- Understand the impact of credentials, wildcards, redirects, and error responses.
- Use DevTools Network and Console to pinpoint the exact step where CORS was rejected.
- Distinguish CORS from authentication, authorization, and CSRF protection.

## 1. CORS Is Enforced by the Browser

An origin is defined by the tuple of scheme, host, and port. For example, the following addresses are distinct origins:

| URL | Difference |
| --- | --- |
| https://app.example.com | Application origin |
| https://api.example.com | Different host |
| http://app.example.com | Different scheme |
| https://app.example.com:8443 | Different port |

By default, the Same-Origin Policy restricts JavaScript on one origin from reading data from another origin. CORS allows a server to declare which origins the browser may permit to read responses.

For example, a page at `https://app.example.com` calls the API `https://api.example.com`. The browser sends a request with an `Origin` header indicating the page's origin. The API must return appropriate response headers for the browser to let JavaScript read the response.

~~~http
GET /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
~~~

The response may contain:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Content-Type: application/json
~~~

The browser checks the headers on the response. If they do not match policy, JavaScript is denied permission to read the response and typically receives a CORS network-style error. That does not necessarily mean the request never reached the server: for simple requests, the server may already have processed the request before the browser blocked reading the response.

## 2. Identifying the Right Request and Response in DevTools

When troubleshooting CORS errors, use a real browser and open Developer Tools:

1. Open the web page from the exact origin users will use, including scheme, hostname, and port.
2. Open the Network tab before taking action so no requests are missed.
3. Enable **Preserve log** if the flow involves redirects or navigations.
4. Perform the exact action that triggers the error in the application.
5. Filter by the API endpoint and inspect request headers, response headers, status, and initiator.
6. Check the Console to read the CORS message reported by the browser.
7. If an `OPTIONS` request exists, inspect the `OPTIONS` response first before inspecting the actual request.
8. Inspect the final response after any reverse proxy/CDN, not just the origin server's response.

In Network, select a request and examine:

- **General:** Request URL, Request Method, Status Code, and redirects if present.
- **Request Headers:** `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, `Cookie` or `Authorization` when sent.
- **Response Headers:** `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Expose-Headers`, and `Vary`.
- **Timing/Initiator:** what initiated the request and whether the request was redirected or canceled.

Tab names and layout may vary by browser. What matters is inspecting the exact request and response received by the browser. Headers can be added, stripped, or overwritten along the path by gateways, CDNs, WAFs, or reverse proxies.

## 3. Checking `Access-Control-Allow-Origin`

`Access-Control-Allow-Origin` (ACAO) indicates which origin is allowed to read the response. For a specific origin, the value must match the exact scheme, host, and port of the request `Origin`:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

If the endpoint is public and uses no credentials, the server may return:

~~~http
Access-Control-Allow-Origin: *
~~~

Items to verify:

- The value must match the actual origin; do not arbitrarily add or omit ports.
- Do not return multiple origins separated by commas. ACAO contains only one origin or a wildcard.
- If the server supports multiple origins, the server must check `Origin` against an allowlist and return the single approved origin.
- Do not reflect any client-sent `Origin` without validation.
- Do not use substring matching or suffix matching lacking hostname boundaries.

Dynamic allowlist example:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function applyCors(req, res) {
  const origin = req.headers.origin;

  if (allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Vary", "Origin");
  }
}
~~~

This is an illustrative example. In real applications, handle missing `Origin`, preflight, credentials, and error responses under a consistent policy. Do not use conditions like `endsWith("example.com")` if they could accept spoofed hostnames such as `attacker-example.com` or `example.com.attacker.test`.

If a response varies ACAO by request `Origin`, send `Vary: Origin` so shared caches distinguish responses by that request header. Otherwise, a cache might serve a response carrying an earlier origin's ACAO to another origin. Cache keys and CDN configuration must also be checked; simply adding `Vary` is insufficient if the CDN ignores that header.

## 4. Checking Simple Requests and Preflight

Not every cross-origin request has a preflight. Browsers can send certain simple requests directly; other requests must send `OPTIONS` beforehand to ask the server whether the method and request headers are permitted.

Preflight typically triggers when a request uses a method outside the simple set, includes non-safelisted headers, or sets a `Content-Type` outside the CORS-safelisted media types. For example, JSON requests with `Content-Type: application/json` or requests carrying an `Authorization` header normally require preflight.

Example preflight request:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

The response may be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

The browser verifies that the origin is allowed, the `PATCH` method is allowed, and the required request headers are permitted. If preflight fails, the browser does not send the actual request.

Do not inspect `OPTIONS` alone. After preflight succeeds, the browser sends the actual request and still checks the CORS response headers on that response. Ensure the actual response also carries an appropriate ACAO and, if credentials are used, an appropriate `Allow-Credentials`.

## 5. Checking Preflight Headers

| Header | Purpose | What to Verify |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | Allows the origin | Matches specific origin or wildcard per policy |
| `Access-Control-Allow-Methods` | Allows methods | Includes requested method; do not rely solely on lists in another config |
| `Access-Control-Allow-Headers` | Allows request headers | Includes non-safelisted headers requested by the browser |
| `Access-Control-Max-Age` | Caches preflight results | Appropriate TTL; browsers may impose their own cap |
| `Vary` | Varies response by request header | Includes `Origin`; consider other headers if the response genuinely depends on them |

`Access-Control-Request-Headers` in `OPTIONS` shows which headers the browser wants to send in the actual request. Compare this list against `Access-Control-Allow-Headers` in the response.

Header names are case-insensitive in HTTP. Nonetheless, configure header names in canonical casing for readability and to avoid brittle string comparisons in middleware.

Do not allow every method and every header just to make preflight succeed. Open only the methods and headers the API actually supports. If `Authorization`, `Content-Type`, or custom headers are used, declare them accurately and test the actual request.

## 6. Checking Requests with Credentials

Credentials can include cookies, HTTP authentication, or client certificates depending on the mechanism and Fetch configuration. With the Fetch API, requests must set an appropriate credentials mode, typically `include` when sending cross-origin cookies:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

const profile = await response.json();
~~~

The server must return ACAO as a specific origin, not a wildcard, and:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

The valid value for `Access-Control-Allow-Credentials` is `true` in exact lowercase. Do not use arbitrary values such as `yes` or `1`.

When a request has credentials mode `include`, a wildcard ACAO is rejected by the browser. Do not configure:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

If credentials must be supported for multiple origins, check `Origin` against an allowlist and return one specific origin. Never reflect `Origin` arbitrarily and never combine arbitrary reflection with `Allow-Credentials: true`.

Cross-site cookies remain subject to cookie attributes such as `SameSite`, `Secure`, and browser third-party cookie rules. Thus, even with correct CORS headers, cookies may still not be sent if cookie policy or browser privacy policy forbids it. Conversely, CORS does not replace CSRF protection: some requests can be transmitted even if JavaScript on another origin cannot read the response.

`OPTIONS` preflight normally carries no credentials from the actual request. The server should not require the user's session cookie to answer `OPTIONS`; handle preflight based on route, origin, method, and requested headers. The actual request must still perform normal authentication and authorization.

## 7. Checking `Access-Control-Expose-Headers`

JavaScript can only read a default set of safelisted response headers. If an application needs to read custom headers such as `X-Request-Id`, `Content-Disposition`, or `X-RateLimit-Remaining`, the server must declare `Access-Control-Expose-Headers`:

~~~http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition, X-RateLimit-Remaining
~~~

Client example:

~~~javascript
const response = await fetch("https://api.example.com/report");
const requestId = response.headers.get("X-Request-Id");
const disposition = response.headers.get("Content-Disposition");
~~~

If a header appears in Network yet `response.headers.get()` returns `null`, inspect `Expose-Headers`. The header may have been received by the browser but not exposed to JavaScript.

For credentialed requests, do not rely on a wildcard in `Expose-Headers` to expose all headers; list required headers explicitly. Only expose non-sensitive headers that have a clear purpose. Do not expose `Set-Cookie`; browsers do not permit JavaScript to read this header via Fetch.

## 8. Checking Error Responses and Redirects

### 8.1. Error Responses

CORS headers must be applied consistently to both success and error responses if the frontend needs to read error bodies/statuses. Branches commonly missed include:

- `400` from validation.
- `401` when unauthenticated.
- `403` when unauthorized.
- `404` when a resource is not found.
- `429` when rate-limited.
- `500` or `503` when a service errors.

If only `200` responses have ACAO, the frontend can read successful requests normally yet fail to read error bodies. The browser may show only a generic CORS error instead of letting JavaScript inspect the actual status and error code.

Position CORS middleware so it applies to error responses generated by the framework, gateway, and exception handlers. Never return stack traces or internal details merely to make frontend debugging easier.

### 8.2. Redirects

Redirects can generate one or more additional requests to different URLs. Browsers enforce CORS rules along the relevant request/redirect chain; redirecting to another origin or an endpoint missing CORS headers can cause the operation to fail.

In Network, enable **Preserve log** and inspect every step:

- Status `301`, `302`, `303`, `307`, or `308`.
- `Location` header.
- Origin of each URL in the chain.
- CORS response headers at intermediate and final endpoints.
- Whether the request was redirected to a different scheme or host.

Do not automatically allow redirects to arbitrary input URLs. For APIs, prefer stable endpoints and avoid unexpected redirects. If cross-origin redirects are necessary, test in a browser with actual authentication methods.

## 9. CORS Is Not Authentication, Authorization, or CSRF Protection

CORS governs whether a browser allows JavaScript from another origin to read a response. It does not verify user identity, determine whether a user has permission to access a record, or guarantee a request cannot be sent.

| Mechanism | Question Addressed |
| --- | --- |
| Authentication | Who is the caller? |
| Authorization | Is the caller permitted to perform this action on this resource? |
| CORS | Which origin's JavaScript does the browser allow to read the response? |
| CSRF protection | Was the state-changing request legitimately initiated in the user's context? |
| TLS | Is the transport channel protected and the peer verified? |

Do not use a CORS allowlist in place of API permission checks. Even a same-origin request must pass authentication and authorization. A cross-origin request blocked from being read by the browser may still have reached the server when preflight was not required; therefore, endpoints using cookies need appropriate CSRF protection.

## 10. Example CORS Configurations for Two API Types

### 10.1. Public API, No Credentials

If the data is genuinely public and the API does not need cookies or HTTP credentials, policy may allow any origin:

~~~http
Access-Control-Allow-Origin: *
~~~

Do not add `Allow-Credentials: true`. Authentication and data access permissions must still be enforced independently if the endpoint includes protected data.

### 10.2. Private API for a Set of Frontends

For an API returning session-scoped data:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Expose-Headers: X-Request-Id
Vary: Origin
~~~

This is a policy example. Permit only genuinely needed methods/headers; authenticate sessions/tokens on the actual request; verify CSRF if using cookies; and ensure the CDN does not cache personalized responses under an incorrect cache key.

If the frontend spans multiple origins, use an exact allowlist. For disallowed origins, do not return ACAO. Never return a wildcard combined with credentials.

## 11. Browser Testing Matrix

Test from a web page running in a real browser, not solely from Postman or `curl`. HTTP tools can display response headers, yet they do not enforce the Same-Origin Policy/CORS like a browser.

| Case | What to Observe | Expected Result |
| --- | --- | --- |
| Allowlisted origin | Request `Origin` and ACAO | JavaScript can read response |
| Disallowed origin | ACAO absent or mismatched | Browser blocks JavaScript from reading response |
| Origin with different scheme | `http` vs. `https` | Not treated as the same origin |
| Origin with different port | `443` vs. `8443` | Allowed only if that specific origin is in allowlist |
| Simple request | No `OPTIONS` | Actual response still carries valid ACAO |
| Preflighted request | `OPTIONS` before actual request | Preflight allows exact method/headers |
| Custom header | `Access-Control-Request-Headers` | `Allow-Headers` includes needed header |
| Credentials `include` | Cookie policy and ACAO/ACAC | Specific origin, ACAC `true`, and cookies permitted by browser |
| Wildcard with credentials | ACAO is `*` and credentials `include` | Browser rejects CORS response |
| Exposed header | `response.headers.get()` | Custom header readable when exposed |
| Error response | `401`/`403`/`429`/`500` | Frontend can read error if response has proper CORS headers |
| Redirect | `Location` and step-by-step responses | Redirect chain complies with CORS policy |
| CDN/cache | `Age`/`Via` headers and ACAO by `Origin` | Cache does not return ACAO of another origin |
| Cross-site cookie | `SameSite`/`Secure` and browser policy | Cookie sent only when all cookie conditions are met |

When testing multiple origins, use test pages hosted on genuinely distinct origins. Do not merely spoof the `Origin` request header manually in an HTTP client, as that does not simulate browser security enforcement.

## 12. Workflow for Diagnosing CORS Errors

When the Console reports a CORS error, identify the stage at which the browser rejected the flow:

1. **No request visible:** check frontend code, mixed content, DNS, TLS, extensions, or CSP `connect-src`.
2. **`OPTIONS` present but no actual request:** preflight failed; check status and `Allow-Origin`/`Methods`/`Headers`.
3. **Actual request present but JavaScript cannot read it:** check ACAO and ACAC on the actual response, not just on `OPTIONS`.
4. **Response `200` but custom header is `null`:** check `Access-Control-Expose-Headers`.
5. **Fails only when sending cookies:** check credentials mode, specific ACAO, ACAC `true`, cookie `SameSite`/`Secure`, and browser privacy policies.
6. **Fails only on `401`/`403`/`500`:** CORS middleware may not run on the error path.
7. **Fails only via CDN/gateway:** compare origin response headers with the final headers received by the browser; check cache keys, `Vary`, and override rules.
8. **Fails only on redirect:** inspect every `Location` and origin along the chain.

Do not conclude "CORS is enabled on the server" just because a header appeared on a different response. Match the exact URL, method, `Origin`, credentials, and request headers of the failing call.

## 13. Implementation Checklist

- Have frontend origins been precisely identified including scheme, host, and port?
- Does the allowlist match origins exactly without reflecting arbitrary origins?
- Does the response have a single valid ACAO rather than a comma-separated list of multiple origins?
- If ACAO varies by `Origin`, are `Vary: Origin` and an appropriate cache policy present?
- Does preflight return the proper status along with `Allow-Methods` and `Allow-Headers`?
- Is `OPTIONS` handled without requiring the actual request's cookie/session?
- Does the actual request carry appropriate ACAO on both success and error responses?
- When credentials are used, is ACAO a specific origin and ACAC literally `true`?
- Do cookies have appropriate `SameSite`/`Secure` attributes and does the frontend set the right credentials mode?
- Does `Expose-Headers` list only needed headers without attempting to expose `Set-Cookie`?
- Are redirects constrained and tested in a real browser?
- Are authentication, authorization, and CSRF protection independent of CORS?
- Are there real browser tests covering allowed origins, denied origins, preflight, credentials, error responses, and CDN?

Inspecting response headers in a real browser verifies the full path from frontend, browser, and gateway/CDN to the API. Reading `OPTIONS` and actual responses properly, verifying origin/credentials/exposed headers, and correlating Network with Console distinguishes true CORS failures from authentication, cookie, redirect, or infrastructure misconfigurations.
