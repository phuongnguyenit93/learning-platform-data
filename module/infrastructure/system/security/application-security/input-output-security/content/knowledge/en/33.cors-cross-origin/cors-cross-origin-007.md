# Never Use CORS as a Substitute for Authorization

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **CORS and Cross-Origin Output** chapter. It distinguishes Cross-Origin Resource Sharing (CORS) policies from identity verification (authentication) and permission enforcement (authorization). CORS is a browser mechanism used to decide whether JavaScript from one origin may read responses from another origin. It does not verify who the caller is, does not decide which resources the caller may view or modify, and does not replace server-side access control.

An API must still authenticate and authorize every request, even when the request arrives from a CORS-allowed origin. Conversely, requests from origins not permitted by CORS can still reach the server in many cases; the browser merely restricts scripts from reading the response. Confusing CORS with authorization can expose data to non-browser clients, form-submitted requests, or authenticated users who lack permissions on the target resource.

## 1. Origins and the Same-Origin Policy

An origin is defined by a tuple:

- Scheme, e.g., `https`.
- Hostname, e.g., `app.example.test`.
- Port, e.g., `443`.

Two URLs share the same origin only when all three components match under browser rules. For instance, `https://app.example.test` and `https://api.example.test` are two different origins; `http://app.example.test` and `https://app.example.test` are also different origins.

The Same-Origin Policy (SOP) is the browser's foundational mechanism restricting how a document or script interacts with resources on another origin. CORS is an opt-in mechanism enabling a server to let browsers share selected cross-origin responses with the calling script.

CORS generally applies to browser APIs such as Fetch and XMLHttpRequest. It is not a firewall, not a general request filter, and does not inherently protect endpoints against `curl`, mobile applications, backend services, or custom HTTP clients.

## 2. What Does CORS Actually Control?

CORS tells the browser which origins are allowed to read cross-origin responses, under which methods, request headers, and credential policies. The server expresses policy using response headers such as:

- `Access-Control-Allow-Origin`
- `Access-Control-Allow-Methods`
- `Access-Control-Allow-Headers`
- `Access-Control-Allow-Credentials`
- `Access-Control-Expose-Headers`
- `Access-Control-Max-Age`

When the browser receives a response, it evaluates these headers against the request context. If policy does not match, JavaScript is typically denied access to the response; developer tools may display a CORS error.

This does not mean the server rejected the request or protected the data. In many situations, the server has already received and processed the request before the browser blocks the script from reading the response.

| Mechanism | Question It Answers | Primary Enforcement Point |
|---|---|---|
| CORS | Scripts from which origin may the browser allow to read this response? | Browser inspecting server-sent response headers. |
| Authentication | Which identity does the request belong to? | Server or identity provider verifying credentials. |
| Authorization | Which actions on which resources is this identity allowed to perform? | Server/service evaluating policies and resources. |
| CSRF protection | Was a request using automatic browser credentials genuinely intended by the user/application? | Server and browser mechanisms such as `SameSite`, tokens, `Origin`/Fetch Metadata. |
| Network access control | Which systems can connect to the service? | Firewalls, gateways, network policies, and service meshes. |

These mechanisms solve different problems. A secure system normally needs to combine them.

## 3. Why Is CORS Not Authorization?

Suppose an API exposes the endpoint:

~~~http
GET /api/accounts/42/statements
~~~

A browser may send a request from `https://portal.example.test` and the server returns:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

That header only tells the browser it may let scripts from that origin read the response. It does not prove the caller owns account `42`. If the endpoint does not check sessions/tokens and account ownership, another user can access the data by changing the ID, calling from a backend, or using an HTTP client that does not enforce CORS.

Similarly, if the server allows the origin `https://portal.example.test`, anyone can open that portal. An origin does not represent a specific user, role, or tenant. A user logged into the portal may still lack permission to read every account.

The server must verify:

1. Does the request carry valid credentials?
2. Which user/service is the authenticated identity?
3. Which user or tenant owns the resource?
4. Is the requested action permitted by policy?
5. Does the resource's current state permit the action?

CORS answers none of these questions.

## 4. Requests Can Be Sent Even When Responses Cannot Be Read

A common misunderstanding is believing CORS blocks all requests from other origins. In reality, one must distinguish simple requests from preflighted requests.

For certain simple cross-origin requests, the browser may send the request to the server first and check response headers afterward. If CORS denies access, the script cannot read the response, yet the request may already have been processed.

For instance, an HTML form can submit a cross-origin `POST` with a browser-supported form content type. The server still receives the request. If the endpoint transfers funds, changes an email, or deletes a resource relying solely on a session cookie without CSRF protection, CORS is insufficient to prevent that action.

For non-simple requests, the browser usually sends an `OPTIONS` preflight first. If preflight is rejected, the browser does not send the actual request in that flow. However, never rely on this as authorization because:

- Non-browser clients can skip preflight.
- Simple requests can still be sent.
- Preflight only checks browser cross-origin policy, not user identity or resource permissions.
- An endpoint may be reachable from an internal network or another service not subject to CORS.

The safe mental model is: CORS limits response reading in the browser; the server must still treat every incoming request as untrusted.

## 5. Preflight Is Not a Permission Check

Preflight is an `OPTIONS` request sent by the browser when a cross-origin request requires a pre-check, typically because the method or request headers are non-simple.

Example:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

The server may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

This response only tells the browser the request may proceed under CORS policy. It does not mean the user is logged in, has permission to `PATCH` a profile, or is authorized to modify any particular account's profile.

`OPTIONS` preflight requests normally carry no credentials from the actual request. Therefore, never design preflight as a business operation requiring a session cookie. Return the appropriate CORS policy, then authenticate and authorize the actual request when it arrives. `OPTIONS` must also cause no side effects such as updating data or mutating state.

The server must still enforce methods on the actual route. Listing `PATCH` in `Access-Control-Allow-Methods` does not automatically enable or protect the `PATCH` endpoint.

## 6. Authentication Must Be Verified on the Server

Authentication verifies credentials according to the application's mechanism—such as session cookies, bearer tokens, mutual TLS, or service identities. CORS does not authenticate credentials and does not turn an allowed origin into a principal.

Example of a bearer-token API:

~~~http
GET /api/me HTTP/1.1
Authorization: Bearer <access-token>
Origin: https://portal.example.test
~~~

The server must verify signature/issuer/audience/expiry or perform introspection according to the token type, then establish the authenticated principal. If the token is missing, expired, or has the wrong audience, the server rejects the request regardless of whether the origin is in the CORS allowlist.

If an API uses session cookies, the server must still verify the session and login state. Configuring CORS to allow credentials only determines whether the browser may share credentials cross-origin and read responses under matching conditions; it does not verify that the session has permission to access the requested resource.

Never treat headers such as `Origin`, `Referer`, `User-Agent`, or `X-Requested-With` as proof of authentication. They do not replace verified sessions or tokens.

## 7. Authorization Must Check Every Resource and Action

After authentication, the server must enforce authorization per resource and action. Do not merely check a coarse role such as `user` or `admin`; verify permissions on the specific account, tenant, record, or object.

Pseudocode example:

~~~ts
async function getStatement(request, response) {
  const principal = await authenticate(request);
  if (!principal) {
    return response.status(401).json({ code: "UNAUTHENTICATED" });
  }

  const accountId = parseAccountId(request.params.accountId);
  if (!accountId) {
    return response.status(400).json({ code: "INVALID_ACCOUNT_ID" });
  }

  const allowed = await authorization.can(
    principal,
    "account.statement.read",
    { accountId }
  );

  if (!allowed) {
    return response.status(403).json({ code: "FORBIDDEN" });
  }

  const statement = await statements.getForAccount(accountId);
  return response.json(statement);
}
~~~

CORS middleware may run before or after other middleware depending on the framework, yet authorization must remain on the actual execution path of the endpoint. Never skip authorization merely because a request's `Origin` is in the CORS allowlist.

If an API is multi-tenant, derive the tenant from the authenticated principal and verify that the resource belongs to that tenant. Never trust client-supplied `tenantId`, `userId`, `role`, or `isAdmin` in queries or bodies.

## 8. CORS with Credentials and Session Cookies

When browsers send cross-origin credentials, requests typically require `credentials: "include"` in Fetch or `withCredentials = true` in XMLHttpRequest. The server must return a specific origin and `Access-Control-Allow-Credentials: true` if it wants the browser to let scripts read credentialed responses.

Example response:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never use `Access-Control-Allow-Origin: *` alongside credentials mode. For credentialed requests, a wildcard is not a way to let all origins read responses; the browser will refuse to share the response under CORS.

Cookies remain governed by attributes such as `SameSite`, `Secure`, `HttpOnly`, `Domain`, and `Path`. CORS does not bypass browser cookie policies. Even when CORS policy is correct, cookies may not be sent due to `SameSite`, third-party cookie restrictions, or domain/path settings.

If an endpoint uses session cookies and accepts state-changing requests, independent CSRF protection is required. Never treat `Access-Control-Allow-Credentials` as CSRF protection.

## 9. CORS Does Not Replace CSRF Protection

CSRF occurs when the browser automatically sends credentials (typically cookies) to a site while a user is tricked into triggering an unintended request. An attacker may be unable to read the response yet can still cause the browser to send the request.

Certain simple requests or form submissions can be sent cross-origin without JavaScript reading the response. Therefore, CORS is insufficient to prevent CSRF.

Controls commonly combined:

- `SameSite=Lax` or `Strict` cookies where appropriate; if `None` is required, pair with `Secure` and carefully assess cross-site flows.
- Session- or context-bound CSRF tokens verified server-side.
- `Origin`/`Referer` validation as an additional signal for state-changing requests, with a clear fallback policy.
- Fetch Metadata headers such as `Sec-Fetch-Site` to help detect cross-site browser requests.
- Never using `GET` for state-changing operations.
- Re-authentication or confirmation for high-risk actions.

CORS and CSRF are related in browser security design, yet they cannot replace one another. CSRF tokens must never be issued or validated solely based on whether an origin is allowed by CORS.

## 10. `Origin` Is Not a Trusted Identity

The `Origin` header helps browsers inform the server where a request originated in defined scenarios. It is useful for enforcing CORS and certain CSRF checks, yet it is not a credential.

Non-browser clients can craft the `Origin` header themselves. A service, script, or HTTP tool can send any arbitrary value. Servers must never use `Origin` to identify a user, role, or tenant.

Also watch for special origin cases:

- `Origin: null` can occur with sandboxed documents, file URLs, or opaque origins.
- Subdomains may be controlled by third parties or users.
- An origin trusted today may later suffer takeover or DNS misconfiguration.
- `https://trusted.example.test.attacker.test` is not the origin `trusted.example.test`.
- Scheme and port are also components of an origin; matching hostname alone is insufficient.

Do not allow `null` globally. If a use case requires supporting opaque origins, design a separate flow with non-sensitive data and additional controls.

## 11. Avoid Arbitrary `Origin` Reflection

A common CORS mistake is taking any `Origin` value from the request and reflecting it into `Access-Control-Allow-Origin`. If credentials are also allowed, an attacker website can cause the browser to send requests with the user's cookies and read responses if other cookie/CORS conditions are met.

Do not use:

~~~js
response.setHeader("Access-Control-Allow-Origin", request.headers.origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Compare origins against an exact allowlist:

~~~js
const allowedOrigins = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

function applyCors(request, response) {
  const origin = request.headers.origin;

  if (typeof origin === "string" && allowedOrigins.has(origin)) {
    response.setHeader("Access-Control-Allow-Origin", origin);
    response.setHeader("Vary", "Origin");
    response.setHeader("Access-Control-Allow-Credentials", "true");
  }
}
~~~

This example illustrates only the origin selection portion. Add endpoint-specific method/header policies and handle `Vary` properly when responses are cacheable. If an origin is not in the allowlist, do not send `Access-Control-Allow-Origin` for it. The server must still authenticate and authorize the request; omitting CORS headers only stops the browser from sharing the response.

## 12. Origin Allowlists Need Exact Matching

Do not use substring checks or suffix checks without hostname boundaries:

~~~js
origin.includes("example.test")
origin.endsWith("example.test")
~~~

These checks can accept forged hostnames such as `example.test.attacker.test`, or lookalike hostnames. If allowing controlled subdomains, parse the origin with a URL parser and validate the hostname against domain boundaries, scheme, port, and ownership policy.

Prefer a list of complete origins such as `https://portal.example.test`. If a subdomain wildcard is needed, use it only when the organization controls all subdomains within that scope and prevents tenants/users from creating subdomains vulnerable to takeover. Never derive trusted origins from `Host` or `X-Forwarded-Host` headers not validated by a trusted proxy.

Allowlist configuration should live in server configuration or managed policy, never sourced from request bodies or query parameters. Review the list when domains change, staging/preview environments are added, or subdomains are transferred.

## 13. Restrict Methods and Request Headers per Endpoint

`Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` describe the methods/request headers browsers may use in cross-origin requests under policy. List only what the application needs.

For instance, a profile-reading endpoint may need `GET` and `Authorization`; an update endpoint may need `PATCH` and `Content-Type`. Do not permit `*` or all headers out of habit without a requirement.

Note:

- `Access-Control-Allow-Methods` is not method authorization.
- `Access-Control-Allow-Headers` does not verify header values or tokens.
- `Access-Control-Expose-Headers` only decides which response headers scripts may read.
- `Access-Control-Max-Age` caches preflight results within browser limits; it does not cache user permissions.
- The server must still verify method, content type, schema, and permissions on the actual request.

Do not let preflight policies expand automatically when new routes are added. CORS policies may be grouped by endpoint, yet care must be taken not to accidentally grant broad reading permissions to sensitive responses.

## 14. Caching and `Vary: Origin`

If a server reflects an allowlisted origin into the response, the response headers depend on the request `Origin`. Intermediary caches must know that representations vary by origin. Use `Vary: Origin` when CORS responses are generated dynamically by `Origin`, and inspect CDN/reverse proxy settings so caches never serve responses carrying another request's allow-origin.

Example:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Vary: Origin
~~~

If a response always uses a fixed origin or policy does not depend on request headers, caching requirements may differ; evaluate based on actual configuration. Never omit `Vary` when dynamically reflecting origins. Likewise, never cache responses containing personal data shared across different users merely because CORS headers are correct.

CORS is not cache authorization. Cache keys, `Cache-Control`, `private`/`no-store`, and partitioning by user/tenant must be designed specifically for sensitive data.

## 15. Public APIs, Private APIs, and Service-to-Service

A public API may allow broad CORS so browsers can read public data. That does not mean private APIs should use the same policy.

Distinguish:

- **Public read-only data:** may use `Access-Control-Allow-Origin: *` if data is genuinely public, uses no credentials, and contains no personal data.
- **User-specific APIs:** require authentication, authorization, and CORS origins matching supported frontends.
- **Admin APIs:** require strong authentication, granular authorization, auditing, and restricted CORS if called from browsers.
- **Service-to-service APIs:** do not rely on CORS; use service identities, mTLS, workload identities, or appropriate tokens and inter-service authorization.

CORS does not protect APIs from non-browser clients. Even if an endpoint is only intended to be called from a frontend, always assume an attacker can call it directly from a script, server, or HTTP tool.

## 16. Complete Design Example at the API Boundary

A browser-facing endpoint can apply independent steps:

~~~ts
async function updateProfile(request, response) {
  // CORS middleware has already handled browser policy for the origin.
  // This is not an authentication/authorization result.

  const principal = await authenticateSessionOrToken(request);
  if (!principal) {
    return response.status(401).json({ code: "UNAUTHENTICATED" });
  }

  const input = validateProfileInput(request.body);
  if (!input.ok) {
    return response.status(400).json({ code: "INVALID_PROFILE" });
  }

  const allowed = await authorization.can(
    principal,
    "profile.update",
    { profileId: principal.profileId }
  );

  if (!allowed) {
    return response.status(403).json({ code: "FORBIDDEN" });
  }

  // For cookie sessions, CSRF token/origin policy must also
  // be verified before performing state changes.
  await profileService.update(principal.profileId, input.value);

  return response.status(204).end();
}
~~~

Actual ordering may vary by framework and architecture, yet no step may be skipped. CORS middleware can return preflight responses without executing business handlers; actual requests must still pass through authentication, input validation, CSRF protection when applicable, and authorization.

Never substitute `allowedOrigins.has(origin)` for `authorization.can(...)`. The two policies have different inputs, objectives, and subjects.

## 17. Error Handling and Sensitive Responses

If a request originates from a CORS-disallowed origin, the browser may prevent scripts from reading the response. That does not guarantee the response body holds no sensitive data or that other clients cannot read it.

The server should:

- Return data only after authentication and authorization.
- Return stable error codes such as `UNAUTHENTICATED`, `FORBIDDEN`, or `INVALID_REQUEST`.
- Never return stack traces, SQL, internal paths, or secrets.
- Never use CORS errors as a mechanism for reporting permission errors.
- Avoid overly detailed distinction between existing and non-existing resources if enumeration is a risk.
- Ensure error handlers, proxies, and caches apply the same data policy.

A non-browser client can read responses regardless of CORS headers. Therefore, every sensitive response must be protected before being sent over the network, rather than relying on the browser to hide the response.

## 18. Testing CORS and Authorization Separately

CORS tests and authorization tests must have distinct goals. A test verifying only that the browser logs a CORS error does not prove the API denied access.

| Test Case | CORS Check | Server Authorization Check |
|---|---|---|
| Allowed origin, valid user, authorized | Browser can read response per policy | Request succeeds. |
| Allowed origin, no token/session | CORS may still let browser read error response | Server returns `401`. |
| Allowed origin, user does not own resource | Browser may read error response | Server returns `403` or `404` per policy. |
| Disallowed origin, valid user | Browser cannot read response per policy | Server still enforces authz; no data leaked to other clients. |
| `curl` client or backend calling API | CORS is not enforced like a browser | Authentication/authorization remain mandatory. |
| Simple cross-origin form request | Request can reach server even if script cannot read response | CSRF and authorization prevent unauthorized mutations. |
| `OPTIONS` preflight | Browser receives matching method/header policy | Preflight executes no business action; actual request still authorized. |
| Credentialed request | Specific origin, credentials policy, and cookie behavior correct | Session verified; CSRF checked when needed. |
| Spoofed/suffix origin | Origins outside allowlist are not reflected | Server does not use `Origin` as identity. |
| Multi-origin caching | `Vary: Origin` and cache behavior correct | No user/tenant response leakage across cache keys. |

Use browser automation to verify real CORS behavior. Use integration tests/API clients to verify authentication and authorization independently. `curl` is helpful for inspecting response headers yet does not simulate browser CORS enforcement.

## 19. Common Pitfalls

- **Assuming an allowed origin is a trusted user:** an origin is merely a web location, not an identity.
- **Skipping authorization because CORS allowed the frontend:** every sensitive endpoint still needs server-side permission checks.
- **Believing CORS blocks requests:** simple requests can be transmitted and processed even when responses cannot be read.
- **Using preflight as access control:** non-browser clients can call endpoints directly.
- **Reflecting any `Origin`:** can allow attacker websites to read responses in the browser.
- **Allowing `null` or subdomain wildcards arbitrarily:** can open read permissions to unintended contexts.
- **Using `Access-Control-Allow-Credentials` as CSRF protection:** cookie requests still require CSRF defenses.
- **Testing only in a browser:** misses HTTP clients, mobile apps, services, or direct requests.
- **Relying on `Origin` for authentication:** this header is not a credential.
- **Forgetting `Vary: Origin`:** caches can serve mismatched CORS responses across origins.
- **Allowing all methods/headers:** makes policies broader than actually required.
- **Returning sensitive data and expecting the browser to block it:** non-browser clients can still read the response.

## 20. Implementation Checklist

- [ ] CORS is treated as a browser response-sharing policy, not authentication or authorization.
- [ ] Every sensitive endpoint authenticates credentials on the server.
- [ ] Authorization verifies principal, resource, tenant, and action on every request.
- [ ] Never use `Origin`, `Referer`, or CORS allowlists as identity.
- [ ] Simple requests and non-preflighted requests are evaluated in the threat model.
- [ ] `OPTIONS` preflight executes no business actions; actual requests remain protected.
- [ ] Origin allowlist matches scheme, hostname, and port strictly.
- [ ] No arbitrary `Origin` reflection; never allow `null` or uncontrolled wildcards.
- [ ] Credentialed CORS uses specific origins and `Access-Control-Allow-Credentials` as needed.
- [ ] Session cookies have appropriate `SameSite`/`Secure`/`HttpOnly` attributes and independent CSRF protection.
- [ ] Methods, request headers, and exposed response headers are restricted to the use case.
- [ ] Responses varying dynamically by `Origin` carry `Vary: Origin` and an appropriate cache policy.
- [ ] Public APIs use wildcards only when data is genuinely public and no credentials are used.
- [ ] Service-to-service calls use dedicated service identities and authorization, never CORS.
- [ ] Error responses contain no sensitive data even if the browser may block reading them.
- [ ] Tests cover browser CORS, API authorization, CSRF, non-browser clients, and cache behavior.

## 21. Conclusion

CORS governs whether a browser permits JavaScript from one origin to read a cross-origin response. It does not authenticate the caller and does not authorize resource access. Requests can reach the server even when scripts cannot read the response, and non-browser clients bypass CORS entirely. Therefore, authenticate credentials and authorize the principal per resource and action on the server; protect cookie sessions with CSRF controls where needed; restrict CORS origins, methods, headers, and credentials as required; and test browser behavior separately from authorization testing.
