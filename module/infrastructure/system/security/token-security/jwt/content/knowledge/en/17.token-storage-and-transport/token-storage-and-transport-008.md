# CORS and How It Differs from Token Authentication

## 1. What Problem Does CORS Solve?

A web application is often loaded from one origin and then sends requests to an API hosted at a different origin. For example:

- Frontend: `https://app.example.org`
- API: `https://api.example.org`

These two addresses have different hostnames and are therefore two distinct origins. Under the **Same-Origin Policy (SOP)**, the browser restricts how documents or code running in one origin interact with and read data from another origin. CORS (Cross-Origin Resource Sharing) is the mechanism allowing a server to declare which origins are permitted to read cross-origin responses in the browser.

Crucial point: **CORS is not a login mechanism, does not verify JWTs, and does not determine whether a user has permission to read or modify a resource.** CORS governs whether the browser permits webpage code to access a cross-origin response. The API must still authenticate credentials and authorize every request.

Quick distinction:

- **CORS:** does the browser allow a webpage at one origin to read a response from another origin?
- **Authentication:** which principal/client is sending the request and is the credential valid?
- **Authorization:** which actions on which resources is that principal/client allowed to perform?
- **CSRF protection:** how do we stop the browser from being abused to send requests on behalf of a logged-in user?

This article is within the general **Security - JSON Web Token (JWT)** scope, focusing on how CORS interacts with transmitting access tokens/JWTs in browsers, independent of any programming language or framework.

## 2. Origin and the Same-Origin Policy

### 2.1. What Components Make Up an Origin?

An origin is defined by the tuple:

```text
scheme + host + port
```

Examples:

| URL | Origin | Same Origin as `https://app.example.org`? |
| --- | --- | --- |
| `https://app.example.org/home` | `https://app.example.org` | Yes |
| `https://app.example.org:443/api` | `https://app.example.org` (HTTPS defaults to port 443) | Yes |
| `http://app.example.org` | `http://app.example.org` | No — different scheme |
| `https://api.example.org` | `https://api.example.org` | No — different host |
| `https://app.example.org:8443` | `https://app.example.org:8443` | No — different port |

The path does not participate in determining origin. Two URLs sharing scheme, host, and port with different paths remain same-origin.

### 2.2. What Does the Same-Origin Policy Do?

SOP is a browser security boundary. It restricts a webpage from arbitrarily reading data or interacting with resources belonging to another origin. Without controls, a malicious page could attempt to read data from an application where the user is logged in on another tab.

CORS is the mechanism for a server to selectively allow cross-origin response reading. CORS does not make two origins become the same origin and does not replace SOP; it adds sharing rules for server-permitted cases.

### 2.3. Where Does CORS Apply?

CORS is primarily a mechanism enforced by the **user agent/browser** for cross-origin requests initiated by webpages. It is not a general network protection layer:

- A program calling an API from another server is not governed by browser CORS.
- HTTP tools such as command-line clients or API testing tools are not automatically blocked by CORS.
- CORS does not stop attackers from sending requests directly to the API.
- CORS does not replace authentication, authorization, rate limiting, or input validation.

Therefore, configuring CORS alone must never be considered sufficient to protect an endpoint from unauthorized access.

## 3. CORS Works via Response Headers

In CORS, the browser sends the `Origin` header to tell the server the origin of the page initiating the request. The server returns `Access-Control-Allow-*` headers to declare its policy.

### 3.1. Key Headers

| Header | Direction | Meaning |
| --- | --- | --- |
| `Origin` | Request | Origin of the page initiating the request |
| `Access-Control-Allow-Origin` | Response | Origin allowed to read the response, or `*` when credentials mode `include` is not used |
| `Access-Control-Allow-Methods` | Preflight response | Permitted HTTP methods |
| `Access-Control-Allow-Headers` | Preflight response | Request headers allowed to be sent |
| `Access-Control-Allow-Credentials` | Response | Allows the browser to share the response when credentials mode is `include` if set to `true` |
| `Access-Control-Expose-Headers` | Response | Additional response headers that page code is allowed to read |
| `Access-Control-Max-Age` | Preflight response | Duration the browser may cache the preflight result |
| `Access-Control-Request-Method` | Preflight request | HTTP method the actual request intends to use |
| `Access-Control-Request-Headers` | Preflight request | Non-safelisted headers the actual request intends to send |
| `Vary: Origin` | Response | Signals caches that the response can vary by `Origin` |

### 3.2. Example Response for a Specific Origin

The page `https://app.example.org` calls the API `https://api.example.org`. The API can return:

```http
Access-Control-Allow-Origin: https://app.example.org
Vary: Origin
```

The browser may allow the page at the permitted origin to read the response. If a request arrives from an origin not in the allowlist, the server omits the matching allow header and the browser denies the page access to read the response.

The server must match the origin against a managed allowlist. Never reflect arbitrary `Origin` values sent by the client verbatim into `Access-Control-Allow-Origin`.

## 4. Simple Requests and Preflight Requests

Not all CORS requests follow the same sequence. The browser may send certain simple requests directly; for requests outside the safelisted criteria, the browser typically sends a **preflight** first.

### 4.1. Simple Requests

A request can take the simple path only if it meets the Fetch Standard's conditions, including safelisted methods and request headers/content types. Common methods in this group are:

- `GET`
- `HEAD`
- `POST`

Request headers and their values must also satisfy safelist rules. For `Content-Type`, the commonly safelisted MIME types are:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

These are specific technical conditions; simply using GET/POST does not automatically make a request simple.

For a simple request, the browser may send the actual request immediately. Afterward, it inspects the CORS headers in the response to decide whether the page can read the response.

### 4.2. Preflight Requests

If a request uses a method, header, or content type outside the safelisted set, the browser sends a pre-check request using the `OPTIONS` method. This request is called a **preflight**.

For example, suppose a webpage wants to send:

```http
POST /api/orders HTTP/1.1
Host: api.example.org
Origin: https://app.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
```

Because `Authorization` is not a CORS-safelisted request header and `application/json` is not a safelisted Content-Type, the browser typically performs a preflight before sending the actual POST request.

Illustrative preflight request:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.org
Origin: https://app.example.org
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

Note: the preflight does not send the access token in an `Authorization` header. It only lists the header names the actual request intends to send.

### 4.3. Server Preflight Response

If the origin, method, and headers are permitted, the server can return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.org
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

The browser checks the preflight response. If conditions fail, it does not send the actual POST request under that CORS flow. If conditions pass, the browser proceeds with the actual request; the server must still authenticate the access token and check permissions.

### 4.4. Preflight Is Not an Authentication Step

A preflight is a cross-origin policy question: is this origin permitted to send the intended method/headers? It does not prove the user is logged in and does not prove an access token is valid.

Browsers do not send credentials in CORS preflight requests. Consequently, an API typically needs to handle `OPTIONS` preflight requests before access token authentication middleware or apply dedicated rules allowing preflight through. The actual request afterward must still be fully authenticated.

Do not broaden resource access simply because preflight succeeded. Allowing a browser to dispatch a request is completely different from authorizing the request to execute business logic.

## 5. CORS and JWT Bearer Access Tokens

### 5.1. The Authorization Header Triggers Preflight

A common way to send a JWT access token is:

```http
Authorization: Bearer <jwt-access-token>
```

`Authorization` is not a CORS-safelisted request header. When a webpage sends this header to another origin, the browser typically executes a preflight asking the API whether the `Authorization` header is permitted.

The server must permit this header in the preflight response, for example:

```http
Access-Control-Allow-Headers: Authorization, Content-Type
```

If the server permits only `Content-Type` without permitting `Authorization`, the browser may block the actual request before sending it. This is a CORS configuration error, not evidence of an invalid JWT signature or expiration.

### 5.2. The Actual Request Must Still Verify the JWT

After preflight succeeds, the browser sends the actual request with the access token:

```http
GET /api/orders HTTP/1.1
Host: api.example.org
Origin: https://app.example.org
Authorization: Bearer <jwt-access-token>
```

The API must execute an independent verification workflow:

1. Check structure and supported access token type.
2. Verify the signature using trusted keys if the token is a JWT.
3. Validate issuer, audience, and timestamps.
4. Check scopes/permissions.
5. Enforce authorization on the specific resource and operation.
6. Return the business result with appropriate CORS response headers so the page can read the response.

CORS does not read or verify claims like `iss`, `sub`, `aud`, `exp`, or `scope`. Those responsibilities belong to the API/resource server.

### 5.3. CORS Does Not Make JWTs More Secure

CORS does not:

- Sign JWTs or verify signatures.
- Encrypt JWT payloads.
- Prevent tokens from being stolen from storage.
- Restrict a token's audience or scope.
- Revoke access tokens.
- Block direct requests from tools or other servers.
- Replace HTTPS/TLS.

An API with strict CORS that accepts forged JWTs remains insecure. An API with strict JWT verification but broken CORS configuration may prevent a legitimate frontend from reading responses. These are two independent configuration layers.

## 6. CORS and Cookie/Session Credentials

JWTs may be transmitted in an `Authorization` header or stored in cookies depending on architecture. The two approaches behave differently in browsers.

### 6.1. Sending Cookies Cross-Origin

For cross-origin requests, browsers do not send cookies by default under the default `same-origin` credentials mode. If an application needs to send cookies to another origin, it must use credentials mode `include` on the request.

For requests with credentials mode `include`, the server must return:

```http
Access-Control-Allow-Origin: https://app.example.org
Access-Control-Allow-Credentials: true
Vary: Origin
```

Key rules:

- `Access-Control-Allow-Origin: *` is invalid for responses shared with credentials mode `include`.
- `Access-Control-Allow-Credentials` must be the exact value `true` to allow sharing the response in this case.
- The server must specify the exact permitted origin; if echoing the request's origin, validate against an allowlist first.
- Cookies must still satisfy `SameSite`, `Secure`, domain/path, and browser cookie policies.

### 6.2. Bearer Authorization Header Does Not Equal Cookie Credentials

A JWT manually placed in the `Authorization` header normally triggers a preflight because the header is non-safelisted. That does not automatically mean the request requires `Access-Control-Allow-Credentials: true`.

Distinguish between:

- `Authorization: Bearer ...` headers explicitly added by the page to requests, which must be allowed via `Access-Control-Allow-Headers`.
- Cookies, HTTP authentication entries, and other browser credentials governed by credentials mode; when using cross-origin credentials mode `include`, responses require `Access-Control-Allow-Credentials: true` and a specific origin.

Do not mechanically add `Access-Control-Allow-Credentials: true` to every API merely because it uses JWT Bearer tokens. Determine whether requests actually use cookie/credentials mode `include`.

### 6.3. Cookie Flags Still Matter

If a cookie holds a session identifier or credential, evaluate:

| Attribute | Role |
| --- | --- |
| `Secure` | Sends cookie only over secure connections per cookie rules |
| `HttpOnly` | Prevents page scripts from reading the cookie directly |
| `SameSite` | Partially controls cookie transmission in cross-site contexts |
| `Domain`, `Path` | Restricts host/path scope for sending cookies |
| `Max-Age`, `Expires` | Limits browser cookie retention lifetime |

These flags do not replace server-side session checks, CSRF protection, or authorization verification. `HttpOnly` helps reduce cookie theft via script reads, yet malicious code running in the origin can still perform actions on the user's behalf.

## 7. CORS Is Not CSRF Protection

This is a critical distinction when APIs use cookies.

### 7.1. Why Can't CORS Stop All CSRF?

CSRF occurs when a user's browser is abused to send a request to an application where the user has an active session. With cookies, the browser can attach cookies automatically based on cookie rules and request context.

Certain simple requests can reach the server even when CORS denies the initiating page permission to read the response. CORS primarily governs response sharing with the calling page; it does not guarantee a request causes no server-side effects.

For example, a malicious page submits a simple HTML form POST to a state-changing endpoint. Even though the page cannot read the response, the server can still receive and process the request if proper CSRF defenses are missing.

### 7.2. CSRF Defenses

Depending on architecture, combine:

- **CSRF tokens:** require an unpredictable session-bound value verified on the server.
- **SameSite cookies:** curb cookies being sent in certain cross-site contexts; choose an appropriate value and understand exceptions.
- **Origin/Referer validation:** verify the initiating source for state-changing requests.
- **Custom request headers:** can force requests through preflight in the browser model, yet do not replace server-side checks.
- **Never use GET for state-changing operations:** preserve safe method semantics.
- **Verify permissions and session state on the server:** never rely on CORS for business decisions.

Not every app needs every measure, yet every app needs a threat model and controls aligned with how credentials are transmitted.

### 7.3. Bearer Tokens in the Authorization Header and CSRF

If an application stores an access token where the page explicitly reads it and attaches the `Authorization` header, browsers normally do not automatically attach that header to cross-site requests initiated by another page. This reduces classic auto-sent-cookie CSRF risks.

However:

- If the token leaks via XSS, an attacker can read it and send requests from another environment.
- If the application stores the token in a cookie, the cookie can be auto-sent and CSRF risks must be addressed.
- Misconfigured CORS can allow untrusted origins to read responses or issue credentialed requests.
- The API must still verify tokens and permissions on every request.

Never conclude "using JWT means no CSRF protection is needed." Examine how tokens are stored, how browsers send credentials, and which requests can cause side effects.

## 8. Secure CORS Configuration

### 8.1. Use an Explicit Origin Allowlist

The server should predefine valid origins, for example:

```text
https://app.example.org
https://admin.example.org
```

Upon receiving the `Origin` header, the server matches it against the allowlist before returning `Access-Control-Allow-Origin`. Avoid:

- Permitting all origins while using cookie credentials.
- Verbatim reflection of any `Origin` without validation.
- Loose string checks such as checking only whether the hostname contains `example.org`.
- Permitting untrusted origins because they share a suffix or look-alike name.
- Arbitrarily permitting `null`.

An origin is a scheme/host/port tuple; compare parsed origin values against a trusted configuration list.

### 8.2. Allow Only Needed Methods and Headers

For instance, an API needing only:

```http
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
```

Do not open every method or header if unused. Note that `Authorization` is a request header that must be explicitly listed in the allowlist; do not rely on wildcards as a substitute.

### 8.3. Expose Only Necessary Response Headers

By default, page scripts can only read a safelisted set of response headers. If the client must read extra headers such as `X-Request-ID` or `Content-Disposition`, the server must declare:

```http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition
```

Do not unnecessarily expose all headers. Never expose secret headers or internal metadata to untrusted origins.

### 8.4. Use Vary When Responses Depend on Origin

If the server dynamically returns `Access-Control-Allow-Origin` based on an allowlist, the response should include:

```http
Vary: Origin
```

This helps caches distinguish responses per origin. Without `Vary: Origin`, a shared cache might serve a response bearing one origin's CORS headers to another origin, causing errors or vulnerabilities depending on cache setup.

### 8.5. Limit Preflight Caching

`Access-Control-Max-Age` allows browsers to cache preflight results for a duration. Longer durations reduce `OPTIONS` requests, yet policy updates may not take effect immediately on browsers holding cached entries. Choose a value based on operational requirements and config agility.

The preflight cache is for CORS only; it does not cache access tokens or JWT validation outcomes.

## 9. Handling OPTIONS and Authentication Middleware

### 9.1. Why Do Preflights Usually Carry No Access Token?

Browsers send preflights to ask the server whether the actual request is allowed to use the intended origin, method, and headers. Preflight requests do not carry credentials. If an API requires every request—including `OPTIONS` preflights—to present a valid JWT, the browser may fail before sending the actual request.

A common structure:

1. Handle `OPTIONS` preflight requests according to the configured CORS policy.
2. Only return approval for allowlisted origins/methods/headers.
3. Never execute business logic or return sensitive data merely because `OPTIONS` is permitted.
4. For the actual request, verify the access token and authorization as normal.

Allowing preflight does not mean allowing endpoint access. The actual request must still carry valid credentials when required by the API.

### 9.2. CORS Headers Needed on Error Responses

If an allowed origin sends an actual request with an expired token, the API may return `401` with appropriate CORS headers. That enables the page to read the response and handle login/token refresh.

If error responses omit CORS headers, the browser may surface only a generic CORS error to the page; the client cannot read the real status/body to tell whether the API returned `401` or `403`.

Therefore, apply CORS policy consistently to both success and error responses for permitted origins, while never leaking data to disallowed origins.

## 10. Distinguishing CORS Errors, Authentication Errors, and Authorization Errors

| Symptom | Layer at Fault | Example | How to Investigate |
| --- | --- | --- | --- |
| Preflight rejected | CORS | Missing `Authorization` in `Allow-Headers` | Check `OPTIONS` and CORS response headers |
| Browser blocks page from reading response | CORS | Missing or mismatched `Access-Control-Allow-Origin` | Check `Origin` and response headers |
| API returns `401` | Authentication | Missing JWT, invalid signature, expired, or wrong audience | Check API response and token validation workflow |
| API returns `403` | Authorization | Valid token lacking scope or resource permission | Check policy, scopes, and resource permissions |
| API accepts request and mutates state unexpectedly via auto-sent cookie | CSRF | Missing CSRF defense on state-changing endpoint | Check cookies, `SameSite`, CSRF token, and `Origin` |
| HTTP tool succeeds yet browser fails | CORS/browser policy | API works yet denies frontend origin from reading response | Check preflight and CORS headers |

A CORS error proves neither that a token is valid nor invalid. A `401` error is not necessarily a CORS error. Inspect the browser Network panel to distinguish `OPTIONS` preflight, the actual request, and response headers.

## 11. Complete Cross-Origin JWT Flow Example

Suppose:

- Frontend: `https://app.example.org`.
- API: `https://api.example.org`.
- Client sends JWT access token via `Authorization: Bearer`.
- API permits only the registered frontend origin.

### 11.1. Preflight

Request:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.org
Origin: https://app.example.org
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.org
Access-Control-Allow-Methods: GET, OPTIONS
Access-Control-Allow-Headers: Authorization
Access-Control-Max-Age: 600
Vary: Origin
```

The preflight contains no Bearer token header. The API simply confirms the origin may send `GET` with an `Authorization` header.

### 11.2. Actual Request

```http
GET /v1/orders HTTP/1.1
Host: api.example.org
Origin: https://app.example.org
Authorization: Bearer <jwt-access-token>
```

The API:

1. Verifies the JWT by issuer, keys, algorithm, audience, and timestamps.
2. Checks scopes and permissions on orders.
3. Processes the request.
4. Returns the response with CORS headers for the valid origin.

Illustrative success response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.org
Vary: Origin
Content-Type: application/json

{"items":[]}
```

Illustrative token error response:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.org
Vary: Origin
Content-Type: application/json

{"error":"invalid_token"}
```

The permitted origin can still read the `401` error and prompt the client to handle the expired token. CORS neither turns a `401` response into success nor bypasses token verification.

### 11.3. If Using Cookies Instead of the Authorization Header

If the application switches to cross-origin cookies, re-evaluate:

- Requests use credentials mode `include`.
- Responses must specify an exact `Access-Control-Allow-Origin`.
- Responses must include `Access-Control-Allow-Credentials: true`.
- Cookies require appropriate `Secure`, `SameSite`, and domain/path attributes.
- The API must enforce proper CSRF protection.
- The server still verifies the session or cookie credential and checks permissions.

You cannot simply add `Access-Control-Allow-Credentials: true` and skip CSRF or session verification.

## 12. Common CORS Misconfigurations

1. **Using `Access-Control-Allow-Origin: *` with credentials mode `include`:** browsers refuse to share credentialed responses under this configuration.
2. **Forgetting to allow `Authorization`:** preflight fails even with a valid JWT.
3. **Requiring a JWT on preflight:** `OPTIONS` carries no credentials, preventing the actual request from ever being sent.
4. **Reflecting every `Origin`:** allows untrusted websites to read responses.
5. **Allowing origins via loose string matching:** can accept spoofed hostnames sharing a suffix with a trusted domain.
6. **Omitting `Vary: Origin` on dynamic responses:** caches may serve wrong CORS headers.
7. **Adding CORS headers only on `200` responses:** clients cannot read `401`/`403` errors to handle them properly.
8. **Permitting all methods/headers:** widens request surface unnecessarily.
9. **Confusing CORS with authentication:** permitting an origin does not mean a token is valid.
10. **Confusing CORS with CSRF protection:** requests can still be sent and trigger side effects even if pages cannot read responses.
11. **Assuming CORS protects APIs from curl/Postman:** CORS is a browser mechanism, not a general network access control.
12. **Enabling credentials for all origins:** can expose session data to untrusted websites.

## 13. CORS Design Checklist for JWT APIs

### Origin Policy

- [ ] Maintain environment-specific explicit origin allowlists.
- [ ] Match scheme, host, and port; never arbitrarily reflect `Origin`.
- [ ] Permit only necessary origins.
- [ ] Include `Vary: Origin` when responses vary by `Origin`.

### Preflight and Headers

- [ ] Handle `OPTIONS` preflight without requiring an access token on preflight.
- [ ] Permit only required methods.
- [ ] Explicitly allow `Authorization` if clients send Bearer tokens.
- [ ] Allow only necessary request headers.
- [ ] Expose only needed response headers, avoiding blanket exposure.
- [ ] Select an appropriate `Access-Control-Max-Age`.

### Credentials and Cookies

- [ ] Identify whether requests use Bearer headers or cookies/sessions.
- [ ] Enable credentials mode `include` only when genuinely required.
- [ ] If using credentials mode `include`, return a specific origin and `Access-Control-Allow-Credentials: true`.
- [ ] Never use a wildcard origin with credentialed responses.
- [ ] Cookies have `Secure`/`HttpOnly`/`SameSite` and appropriate scope.
- [ ] Enforce CSRF protection when browsers automatically attach cookies.

### Authentication and Authorization

- [ ] API verifies JWTs/sessions on actual requests, independent of CORS.
- [ ] Validate issuer, signature, audience, timestamps, and token type.
- [ ] Enforce scopes/permissions and resource access rights.
- [ ] Return `401`/`403` with CORS headers for permitted origins.
- [ ] Never log raw tokens or cookies.
- [ ] Enforce rate limiting, input validation, and monitoring like other APIs.

## 14. Conclusion

CORS is a cross-origin resource sharing mechanism enforced by browsers based on server-supplied response headers. It decides which webpage origins may read responses, which methods/headers may be sent, and whether responses may be shared under credentials mode `include`.

CORS **does not authenticate JWTs, does not validate issuer/audience/expiry, does not grant scopes, does not determine resource access rights, and does not replace CSRF protection**. When using JWT Bearer tokens, the `Authorization` header typically triggers a preflight and must be explicitly allowed. Once preflight passes, the actual request must still go through the API's full token verification and authorization pipeline.

If using cross-origin cookies, configure credentials, cookie flags, and CSRF protection properly. Secure designs keep layers distinct: CORS for browsers, authentication for credentials, authorization for resource permissions, and CSRF protection for requests the browser could send on a user's behalf.

## References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS algorithm, preflight, credentials, and CORS headers.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454): the origin concept.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting and protecting bearer access tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and claims.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/docs/Web/HTTP/CORS): guide to CORS, simple requests, and preflights.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): distinguishing and mitigating CSRF.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser-side credential storage and related risks.
