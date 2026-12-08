# Credential Policy and Access Policy Are Two Different Layers

A web application calls an API from `https://app.example.com` to `https://api.example.com`. The browser can send cookies or an access token, yet sending credentials and the API permitting reading/modifying data are two separate decisions. CORS decides whether JavaScript at an origin is allowed to read a cross-origin response. Authentication identifies who the caller is; authorization decides which actions the caller may perform on which resources.

If you configure `Access-Control-Allow-Credentials: true` and assume the API is already secure, the system may still let a user read another tenant's data. If you only block unfamiliar origins via CORS and treat that as authorization, a script running outside a browser or a direct request can bypass that control completely. Conversely, if API authorization is correct but CORS is misconfigured, the browser may prevent a legitimate frontend from reading responses or share private responses with an unauthorized website.

**Credential policy controls whether the browser sends credentials in a request and whether the server allows responses to be shared in a credentialed context. Access policy checks identity, permissions, and data scope on the server. CORS does not grant data access permissions and does not replace authentication, authorization, or CSRF protection.**

## 1. Distinguishing credential policy, CORS, and access policy

These concepts operate at different layers:

| Layer | Question | Typical mechanisms |
|---|---|---|
| Browser credential policy | Does the browser send cookies, HTTP authentication, or client certificates according to the request mode? | Fetch `credentials`, cookie policy, SameSite |
| CORS policy | Which origin's JavaScript is permitted to read cross-origin responses? | `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, preflight headers |
| Authentication | Are the credentials valid and which principal do they represent? | Session cookie, bearer access token, mTLS, API key per design |
| Authorization | Is the principal permitted to perform the action on the specific object/tenant/field? | RBAC, ABAC, ReBAC, policy engine, business rules |
| CSRF protection | Could a request automatically sent by the browser be exploited by another website to perform an action? | CSRF token, SameSite, Origin/Referer validation, custom request controls |

For example, `Access-Control-Allow-Credentials: true` does not mean "every user with a cookie is allowed to read every account." This header only participates in the browser's CORS decision for credentialed responses. The API must still verify the session and check whether the user has permission on the requested account.

### 1.1. CORS is a browser mechanism

Cross-Origin Resource Sharing (CORS) is the mechanism by which a server declares which origins the browser permits to share responses with scripts. It extends how the browser applies the Same-Origin Policy to certain cross-origin requests.

CORS primarily controls JavaScript's ability to read responses. It is not an API firewall and does not prevent every cross-origin request from being sent. Tools like `curl`, Postman, mobile apps, or server-to-server clients are not bound by browser CORS enforcement.

### 1.2. Credentials do not equal permissions

A valid session cookie proves the browser carries a credential bound to a session. A valid bearer token proves the token was issued by a trusted issuer to a principal/client according to verified claims. Both only establish authentication; they do not by themselves determine whether the principal may read invoice `inv-100` or invoke `payment:refund`.

A logged-in user can still be denied because:

- They lack permission for the action.
- The object belongs to another user or tenant.
- Sensitive fields are outside their read permissions.
- The transaction exceeds limits or violates business state.
- The session/token has been revoked, expired, or lacks the required authentication assurance level.

## 2. How do browsers send credentials?

In the Fetch API, the `credentials` option controls whether the browser sends credentials and how it handles `Set-Cookie` from responses. Common values:

| Value | High-level behavior |
|---|---|
| `omit` | Do not send credentials and do not process credentials from the response under normal Fetch mode |
| `same-origin` | Send credentials for same-origin requests; this is Fetch's default value |
| `include` | Allow sending credentials even on cross-origin requests, if other cookie/browser policies permit |

Example:

```javascript
// Do not send cookies cross-origin per credentials mode.
fetch("https://api.example.com/profile", {
  credentials: "omit"
});

// Ask the browser to send matching cookies for a cross-origin request.
fetch("https://api.example.com/profile", {
  credentials: "include"
});
```

`credentials: "include"` is a request from the application, not a command forcing the browser to bypass cookie policies. Cookies remain governed by `SameSite`, `Secure`, domain/path, expiry, and browser third-party cookie blocking policies.

### 2.1. Cookies and SameSite

Session cookies can be sent automatically by the browser when domain/path and SameSite conditions match. Three common SameSite values:

- `Strict`: restricts sending cookies in cross-site contexts.
- `Lax`: permits certain safe top-level navigations, while restricting many other cross-site requests.
- `None`: allows cookies in cross-site contexts; cookies must have `Secure` per modern browser requirements.

Example session cookie:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

An `HttpOnly` cookie cannot be read directly by JavaScript, yet the browser can still send matching cookies automatically. `HttpOnly` reduces the risk of stealing cookies via JavaScript in certain XSS scenarios; it does not prevent CSRF and does not replace authorization.

If the frontend and API are genuinely cross-site and require cross-site cookies, `SameSite=None; Secure` may be necessary, but this increases CSRF protection requirements and remains subject to third-party cookie restrictions. "Cross-origin" and "cross-site" are distinct concepts: two different subdomains can be cross-origin yet same-site under schemeful site rules.

### 2.2. Authorization header and bearer tokens

Applications can send bearer access tokens in a header:

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

An `Authorization` header added by JavaScript typically causes a cross-origin request to require preflight because it is not a CORS-safelisted request header. CORS must allow this header in `Access-Control-Allow-Headers` if the frontend is permitted to send it.

Bearer tokens are not sent automatically by the browser like cookies. JavaScript or the application's networking layer must attach the token to the request. However, if the token is stored where JavaScript can read it and the page suffers XSS, an attacker can steal the token; CORS cannot stop malicious code already running in a valid origin.

### 2.3. Client certificates and HTTP authentication

Browsers may participate in TLS client authentication or use HTTP authentication depending on configuration. These are also credentials, yet business permissions must never be inferred solely from the handshake or credential acceptance. The server must still map the credential to a principal and evaluate the access policy.

## 3. CORS controls response sharing

An origin is defined by scheme, host, and port. For example:

```text
https://app.example.com
https://api.example.com
http://app.example.com
https://app.example.com:8443
```

These URLs do not necessarily share the same origin. CORS response headers tell the browser which origin is allowed to read the response. Key headers:

| Header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response, or `*` for non-credentialed responses per CORS semantics |
| `Access-Control-Allow-Credentials` | Allows sharing responses in credentialed CORS when set to `true` |
| `Access-Control-Allow-Methods` | Allowed methods in a preflight response |
| `Access-Control-Allow-Headers` | Allowed request headers in a preflight response |
| `Access-Control-Expose-Headers` | Additional response headers that JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache the preflight result within supported limits |

Example response for a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-CSRF-Token
Access-Control-Expose-Headers: X-Request-Id, ETag
Vary: Origin
```

These headers do not authenticate users and do not verify whether a user has permission to read an object. They only govern browser response sharing.

### 3.1. Credentialed CORS must not use wildcard origins

If a request uses credentials mode `include`, the server cannot return:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser will not allow JavaScript to read the response under this configuration. The server must return the exact verified origin, such as `https://app.example.com`, together with `Access-Control-Allow-Credentials: true` when credentialed cross-origin access is genuinely needed.

Do not arbitrarily reflect the `Origin` value into `Access-Control-Allow-Origin`. The safe approach is to parse the origin, match it exactly against a configured allowlist, and echo it only upon match. If it does not match, grant no CORS permission.

### 3.2. Wildcards are not shorthand for an allowlist

Configurations like `https://*.example.com` are not valid standard wildcard origin syntax for `Access-Control-Allow-Origin`. Frameworks may support patterns in internal config, but you must understand exact semantics and avoid inadvertently matching `evil-example.com`, user-controlled subdomains, or untrusted preview environments.

An origin allowlist should specify scheme, host, and port. Do not use substring matching like:

```pseudo
if origin contains "example.com": allow
```

That condition can permit `https://example.com.attacker.test`. Parse the origin and exact-match the canonicalized tuple against an explicit list.

### 3.3. The `null` origin

Certain contexts can send `Origin: null`, such as sandboxed documents or opaque/file schemes depending on the browser. Do not allow `null` merely to make a local app or test work without understanding the request source. If support is necessary, restrict it to controlled environments and use cases.

## 4. Simple requests and preflight

Browsers can send certain CORS requests without a preflight. Other requests are checked beforehand via an `OPTIONS` request called a preflight.

Preflight typically occurs when a request uses a non-safelisted method, includes non-safelisted headers like `Authorization`, or has a `Content-Type` outside the safelisted values under Fetch/CORS rules.

### 4.1. Preflight example

The frontend wants to send:

```http
PATCH /api/profile HTTP/1.1
Origin: https://app.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
```

The browser may first send:

```http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

The server responds:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Only after preflight succeeds does the browser send the actual request. The actual request still requires authentication, authorization, appropriate CSRF protection, and validation.

### 4.2. Preflight is not a login step

CORS preflight requests do not carry credentials under Fetch's preflight mechanics. Consequently, if authentication middleware mandates cookies or bearer tokens on every request and rejects `OPTIONS` before CORS middleware runs, the browser may fail to send the actual request.

Distinction to note: preflight does not carry cookie/session credentials, yet if the actual request is sent with credentials mode `include`, the preflight response must still permit the specific origin and declare `Access-Control-Allow-Credentials: true` for the browser to allow the next step. The actual request's response must also satisfy the corresponding credentialed CORS conditions. Never inject cookies into preflight and never treat a successful preflight as proof that the user is signed in.

Preflight may be handled by CORS middleware with strict origin/method/header configuration and zero business side effects. That does **not** exempt the real endpoint from authentication. The `PATCH` request after preflight must still verify the token/session and profile update permissions.

### 4.3. Preflight cache

`Access-Control-Max-Age` lets the browser cache the preflight result for a set duration, capped by browser limits. An overly long TTL can delay CORS policy updates taking effect on clients that cached the preflight. A short TTL increases the number of OPTIONS requests.

The preflight cache is not an authorization decision cache. It does not prove the user is still logged in, that the token has not been revoked, or that the user still has permissions on the object. Every actual request must still be checked on the server.

## 5. CORS does not prevent requests from being sent and does not stop CSRF

This is the most important security distinction. CORS mainly decides whether the browser shares the response with JavaScript. Certain simple cross-origin requests can be sent by the browser without preflight, even though JavaScript is blocked from reading the response.

If an endpoint relies on automatically sent session cookies and performs side effects, a malicious website can attempt to make the victim's browser send the request. CORS does not inherently prevent that request from reaching the server. Therefore, APIs using cookies need a dedicated CSRF evaluation.

Dangerous example:

```html
<form action="https://bank.example.com/api/transfer" method="POST">
  <input name="to" value="attacker-account">
  <input name="amount" value="1000">
</form>
```

If the endpoint accepts form requests, the browser can submit the request and attach matching cookies according to cookie policy. The attacker's inability to read the response does not stop the side effect from occurring.

### 5.1. CSRF defense layers

Depending on the cookie/session architecture, combine:

- A CSRF token bound to the session and verified server-side.
- Appropriate cookie `SameSite`, without relying on it as the sole layer.
- `Origin` or `Referer` checks for state-changing requests per policy.
- Custom request headers for APIs called solely by legitimate scripts, combined with CORS preflight and server validation.
- Never using GET for data-modifying operations.
- Requiring re-authentication/step-up for sensitive actions.

No single CORS header replaces a CSRF token across all architectures. Identify which cookies are automatically sent by the browser and which endpoints create side effects.

### 5.2. Bearer tokens in the Authorization header

APIs using bearer tokens attached by the frontend in the `Authorization` header generally reduce certain CSRF risks because browsers do not automatically attach bearer headers to ordinary cross-site form requests. However, tokens can still be stolen via XSS, insecure storage, or logging. If a token is placed inside a cookie, requests regain automatic credential characteristics and require CSRF evaluation.

Do not conclude "using JWT means no CSRF" or "CORS blocks CSRF." Examine how credentials are sent by the browser and how endpoints process requests.

## 6. The Origin header is not proof of authentication

Browsers send `Origin` on many cross-origin requests, yet server-to-server clients or arbitrary tools can fabricate this header. Therefore:

- Do not authenticate users by `Origin`.
- Do not grant object read permissions solely because the origin is in the CORS allowlist.
- Do not treat requests lacking `Origin` as trusted internal requests.
- Do not rely on CORS to protect APIs from `curl`, mobile apps, or bots.
- Do not use `Origin` in place of token issuer/audience or workload identity.

An Origin allowlist is useful for browser response sharing and can serve as an auxiliary signal in CSRF defense. It is not a proof-of-possession credential and does not identify a principal.

## 7. Access policy must be checked on the server

An API request must pass through independent steps:

```mermaid
flowchart TD
    R[HTTP request] --> C[CORS handling for browser]
    C --> A[Authenticate credential]
    A --> P[Resolve principal and tenant]
    P --> Z[Authorize action/object/field]
    Z --> V[Validate input and business state]
    V --> D[Execute operation]
    D --> O[Filter response]
```

Specific implementation order may differ by framework and request type, especially for preflight. Yet actual requests must never skip authentication, authorization, or validation simply because CORS permitted the origin.

### 7.1. Authentication

The server must verify credentials according to the corresponding mechanism:

- Session cookie: query session store, check expiry/revocation and user status.
- JWT access token: verify signature, issuer, audience, lifetime, and claims per profile.
- Opaque token: introspection or state check per design.
- API key: verify key ID/secret, owner, scope, quota, and lifecycle.
- mTLS: verify peer certificate/workload identity at the appropriate trust boundary.

Do not trust client-submitted `userId`, `role`, `tenantId`, or `authenticated=true` in the body/headers unless bound by a verified credential/assertion.

### 7.2. Authorization

After authentication, check permissions on the action and resource:

```pseudo
principal = authenticate(request)
order = orderRepository.findWithinTenant(orderId, principal.tenantId)

if order is missing:
    denyAccordingToDisclosurePolicy

if not policy.can(principal, "order:read", order):
    deny

return orderResponseFor(principal, order)
```

A CORS-allowed origin can still hold a user without permission to read this order. Conversely, a non-browser client can legitimately call the API without CORS headers, provided authentication and authorization succeed.

### 7.3. Field-level read permissions

Even when a user has permission to read an object, responses must filter fields per policy. Never return `bankAccount`, `internalNote`, `riskScore`, or secrets simply because CORS allows the frontend to access the API.

## 8. Configuring credentialed CORS safely

Enable credentialed CORS only when the frontend truly needs cross-origin browser-managed credentials. If using JavaScript-attached bearer tokens without cookies/client certificates, `Access-Control-Allow-Credentials: true` may not be needed depending on credential delivery and browser flows.

An allowlist configuration might look like:

```text
Allowed origins:
  https://app.example.com
  https://admin.example.com

Allowed methods:
  GET, POST, PATCH

Allowed request headers:
  Authorization, Content-Type, X-CSRF-Token

Allow credentials:
  true

Exposed response headers:
  X-Request-Id, ETag
```

### 8.1. Exact origin allowlist

When supporting dynamic origins:

1. Parse `Origin` into scheme/host/port.
2. Exact-match against the configured allowlist.
3. Echo only the matched origin into `Access-Control-Allow-Origin`.
4. Add `Vary: Origin` if responses vary by origin.
5. If unmatched, grant no CORS permission; let API authentication/authorization proceed per design.

Do not reflect every origin, do not use overly broad regexes, and do not permit user-created subdomains without a clear trust boundary. Watch out for preview environments, tenant subdomains, and expired domains susceptible to takeover.

### 8.2. Do not use wildcards for credentials

For credentialed requests, `Access-Control-Allow-Origin` must be a specific origin. `Access-Control-Allow-Credentials` must have the exact value `true` (case-sensitive per CORS processing). Omit this header when unnecessary.

For credentialed requests, also explicitly declare methods, allowed headers, and exposed headers rather than relying on wildcard semantics. Certain wildcards do not behave as broad wildcards when credentials mode is `include`.

### 8.3. Do not allow `null` or wildcards out of habit

Allow `Origin: null` only if legitimate callers have been identified and the risk is accepted. Do not use `*` on APIs returning private data just to support every frontend. Public, unauthenticated, read-only resources may use a wildcard if responses are genuinely public and contain no user-specific data.

## 9. Caching and CORS responses

If the server returns different `Access-Control-Allow-Origin` values depending on request origin, caches must know the response varies by `Origin`.

Example:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Without `Vary: Origin`, shared caches may store a response generated for one origin and serve it to another origin. When responses also contain user/session-private data, add cache policies such as `Cache-Control: private` or `no-store` as required.

For preflight, responses can vary by `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`; intermediate caches require corresponding `Vary` headers if caching is enabled. Browsers maintain their own preflight cache, which does not mean CDNs may cache all OPTIONS responses indiscriminately.

Do not mistake `Vary: Origin` for authorization. It only helps caches partition representations by origin; user/object permissions must still be verified.

## 10. CORS middleware and processing order

Frameworks must process CORS early enough that valid preflight requests are not mistakenly blocked by authentication middleware. Actual requests must still pass through security filters.

Conceptual flow:

```text
Incoming request
    |
    +-- Is this a CORS preflight OPTIONS?
    |       |
    |       +-- Validate Origin + requested method + requested headers
    |       +-- Return CORS preflight response (no business side effect)
    |
    +-- Actual request
            |
            +-- Apply CORS response policy
            +-- Authenticate credential
            +-- Authorize action/resource
            +-- Validate and execute
            +-- Return response with appropriate CORS headers
```

Do not open all `OPTIONS` requests or all routes without validating CORS request headers. Preflight should only return the required methods/headers for allowed origins. Actual requests require the full access policy.

### 10.1. CORS on error responses

If an actual request returns 401/403 without matching CORS headers, the browser may surface only a generic CORS error to JavaScript instead of letting the frontend read the status/body. This hinders debugging and can cause clients to retry incorrectly.

CORS headers may be added to error responses for valid origins after the origin matches the allowlist. That does not mean returning sensitive authorization details. Error bodies must still follow the error contract and never leak out-of-scope objects.

### 10.2. CORS should not replace authentication filters

Some frameworks allow configuring CORS separately at both the gateway and the application. Establish a single source of truth or inspect final responses to avoid duplicate headers such as two `Access-Control-Allow-Origin` values. Browsers may reject responses with conflicting headers; do not join multiple origins into one arbitrary string.

## 11. Implementation examples

### 11.1. Express/Node.js with an allowlist

Illustrative example using an exact allowlist and handling preflight:

```javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function corsForTrustedOrigins(req, res, next) {
  const origin = req.get("Origin");

  if (origin && allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Expose-Headers", "X-Request-Id, ETag");
  }

  if (req.method === "OPTIONS" && req.get("Access-Control-Request-Method")) {
    if (!origin || !allowedOrigins.has(origin)) {
      return res.sendStatus(403);
    }

    res.setHeader("Access-Control-Allow-Methods", "GET, POST, PATCH");
    res.setHeader("Access-Control-Allow-Headers", "Authorization, Content-Type, X-CSRF-Token");
    res.setHeader("Access-Control-Max-Age", "600");
    res.vary("Access-Control-Request-Method");
    res.vary("Access-Control-Request-Headers");
    return res.sendStatus(204);
  }

  next();
}

app.use(corsForTrustedOrigins);
app.use(authenticationMiddleware);
app.use(authorizationMiddleware);
```

This is a skeleton to illustrate responsibilities, not complete production middleware. Ensure the framework handles duplicate Origin/headers properly, `Vary` is not overwritten, preflight executes no business actions, and all actual routes pass through authentication/authorization. Do not place CORS middleware after middleware that already emits error responses if browsers need to read error responses.

### 11.2. Spring Security

In Spring Security, CORS must be configured within the security chain so preflight is processed before authentication filters require credentials. Conceptual example:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of(
        "https://app.example.com",
        "https://admin.example.com"
    ));
    config.setAllowedMethods(List.of("GET", "POST", "PATCH"));
    config.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "X-CSRF-Token"
    ));
    config.setExposedHeaders(List.of("X-Request-Id", "ETag"));
    config.setAllowCredentials(true);
    config.setMaxAge(Duration.ofMinutes(10));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

The security chain can enable `.cors(...)` while maintaining authentication and authorization for actual requests. How CSRF is configured depends on whether the application uses session cookies or bearer tokens in the Authorization header; do not disable CSRF globally merely because CORS is enabled. Consult documentation for the exact Spring Security version in use.

### 11.3. Fetch with cookies and a CSRF token

```javascript
const response = await fetch("https://api.example.com/profile", {
  method: "PATCH",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ displayName: "An" })
});
```

In this example, the browser is instructed to send cookies cross-origin if cookie policy permits. The CSRF token is sent separately and the server must verify that it matches the corresponding session. The CORS allowlist only allows legitimate browsers to read the response; the API must still verify the session, CSRF token, profile update permissions, and validation.

## 12. Common configuration mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Treating CORS as authentication | API can still be called by non-browser clients or direct requests | Authenticate credentials on the server |
| Treating an allowlisted origin as an authorized user | Users from a legitimate frontend can still read another tenant's objects | Authorize by principal/object/tenant |
| Echoing every Origin | Attacker websites can read credentialed responses if cookies are sent | Exact allowlist, no arbitrary reflection |
| `Access-Control-Allow-Origin: *` with credentials | Browser rejects credentialed responses; misconfigured | Return a specific verified origin |
| Enabling credentials unnecessarily | Increases risk of sharing cookie/session-bound responses | Enable only when the use case requires it |
| Broadly allowing `Origin: null` | Permits unintended opaque contexts | Reject by default or allowlist specific use cases |
| CORS preflight blocked by auth filter | Legitimate frontends cannot call API | Handle OPTIONS preflight properly while authenticating actual requests |
| Assuming CORS prevents CSRF | Browser can still send certain cross-origin requests | CSRF token, SameSite, and appropriate request checks |
| CORS configured only at gateway while origin has another path | Direct API paths behave differently | Protect the origin and test all ingresses |
| Missing `Vary: Origin` when echoing origin | Caches may serve responses to the wrong origin | Add Vary and check shared caches |
| Allowing all methods/headers | Expands browser capabilities beyond needs | Minimal method/header allowlist |
| Using broad origin substrings/regexes | Fake domains or untrusted subdomains permitted | Parse and exact-match scheme/host/port |
| CORS error responses missing headers | Frontend sees only a CORS error, making 401/403 hard to handle | Apply CORS to valid error responses, keep bodies safe |
| Disabling CSRF because CORS exists | Cookie-authenticated actions remain vulnerable to CSRF | Design CSRF separately per credential model |

## 13. Testing credential policy and access policy

Tests must separate whether the browser can read the response from whether the server permits the action. Passing a CORS test does not prove authorization passes.

### 13.1. CORS/browser matrix

| Scenario | Expected result |
|---|---|
| Allowlisted origin, non-credentialed request | Browser reads response if CORS headers match |
| Allowlisted origin, credentials mode `include`, server allows credentials | Browser reads response if origin is specific and other conditions hold |
| Origin outside allowlist | Browser cannot read cross-origin response |
| Credentialed request with ACAO `*` | Browser blocks JavaScript from reading response |
| `Access-Control-Allow-Credentials` not literally `true` | Credentialed CORS rejected |
| Method/header outside preflight policy | Browser does not send actual request after preflight failure |
| OPTIONS preflight without cookies | CORS middleware still handles preflight per policy |
| `null` origin | Denied unless explicitly permitted for a use case |
| Origin-specific responses through a cache | Cache partitions via `Vary: Origin` |

### 13.2. Authentication/authorization matrix

| Credential | Principal/resource | Expected result |
|---|---|---|
| No credential | Private API | 401 or contract-defined auth response |
| Token with invalid signature/issuer/audience/expired | Any object | Authentication denies |
| Valid session | Another user's object | Authorization denies or conceals per policy |
| Valid token lacking scope/action permission | Sensitive action | Authorization denies |
| Valid user role, wrong tenant | Another tenant's resource | Object/tenant authorization denies |
| User allowed to read object but not sensitive fields | Response containing sensitive fields | Fields omitted/masked or request denied per contract |
| Valid origin, user lacking permission | Business operation | Still denied |
| Non-allowlisted origin, valid token from non-browser client | Machine-to-machine API | Decided by API authentication/authorization; CORS does not apply to that client |

### 13.3. CSRF testing

- Submit a cross-site form POST to a cookie-authenticated endpoint and verify CSRF defenses block the request.
- Test cookie SameSite in a real browser and across top-level navigation flows.
- Try requests with missing/invalid CSRF tokens.
- Verify GET endpoints cause no side effects.
- Check Origin/Referer validation per policy and behavior when headers are absent.
- Verify a passing CORS preflight does not let the actual request bypass CSRF/authentication.

### 13.4. Testing with browser and non-browser clients

Use browser automation to verify real CORS behavior because `curl` does not enforce CORS. Use separate `curl`/integration tests to prove the API does not rely on CORS as access control. Test requests with and without `Origin`, valid/invalid credentials, and direct origin access paths if permitted in test environments.

## 14. Logging, monitoring, and operations

Logs should distinguish CORS decisions from authentication/authorization decisions:

- Normalized Origin header and CORS policy ID/version.
- Preflight result, requested method, and requested headers.
- Credential mode is not directly observable by the server; do not infer it from headers without reliable signals.
- Authentication result, principal/client ID, and token/session status using safe identifiers.
- Authorization action, object/tenant scope, and reason code.
- CSRF validation result for cookie-based endpoints.
- Request ID, route, method, status, latency, and cache behavior.

Do not log cookies, access tokens, refresh tokens, CSRF secrets, or full Authorization headers. Origin can aid investigations but is not a user identifier; store only for stated purposes with appropriate retention.

Signals to monitor:

- Sudden spikes in CORS denials after deployment.
- Unknown origins repeatedly requesting credentialed responses.
- Preflight failures by method/header or frontend version.
- Rising 401/403 counts even while preflight succeeds.
- CSRF validation failures or cookie/session anomalies.
- Direct-to-origin requests lacking expected ingress identity.
- Cached responses where `Access-Control-Allow-Origin` does not match the request origin.

Do not automatically block users solely for an unfamiliar Origin. Non-browser clients may omit Origin; browser extensions, privacy features, and navigation contexts can also cause variations. Combine signals with authentication, rate limits, and business behavior.

## 15. Design checklist

- [ ] Distinguish browser credential mode, CORS response policy, authentication, authorization, and CSRF.
- [ ] Enable `credentials: include` and `Access-Control-Allow-Credentials: true` only when the use case truly requires them.
- [ ] Credentialed CORS uses specific allowlisted origins; never combine ACAO `*` with credentials.
- [ ] Parse and exact-match scheme/host/port; never reflect Origin arbitrarily or use substring matching.
- [ ] Deny `Origin: null` by default except for approved use cases.
- [ ] Minimize allowed methods, request headers, and exposed response headers.
- [ ] Process OPTIONS preflight before auth middleware when needed; preflight has no business side effects.
- [ ] Actual requests always pass authentication, authorization, validation, and business policy.
- [ ] Cookie-based APIs have appropriate CSRF defenses; never treat CORS as CSRF protection.
- [ ] Cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and domain/path attributes.
- [ ] Responses varying by Origin include `Vary: Origin`; private caches are properly configured.
- [ ] Error responses for valid origins include appropriate CORS headers without leaking sensitive data.
- [ ] Never rely on the Origin header to authenticate users or grant permissions.
- [ ] Maintain browser tests for CORS and server-side tests for authentication/authorization/CSRF.
- [ ] Logs/metrics separate CORS, authN, authZ, and CSRF; never record credentials.

## 16. Key principles to remember

Credential policy answers whether the browser sends credentials and whether the server allows credentialed responses to be shared with that origin. CORS is a browser response-sharing policy. Authentication verifies the principal; authorization decides which actions the principal may perform on which objects/tenants/fields; CSRF protection mitigates the risk of other websites abusing automatic browser credentials.

An allowlisted origin does not turn every user from that origin into an administrator. A request whose response is blocked from being read by the browser may still have been sent and caused side effects if the endpoint uses cookies without CSRF protection. An API called by `curl` or a service-to-service client is not subject to CORS enforcement, so the server must protect itself.

Use an exact origin allowlist, enable credentials only when necessary, handle preflight properly, and check cache variation. Most importantly, every actual request must still verify credentials, resource-specific authorization, validation, and business rules. That is the security boundary CORS cannot replace.

## References

- WHATWG Fetch Standard — CORS protocol, credentials mode, CORS-preflight fetch, and response sharing.
- MDN Web Docs — Cross-Origin Resource Sharing (CORS), credentials, and preflight requests.
- RFC 6454 — The Web Origin Concept.
- OWASP Cross-Site Request Forgery Prevention Cheat Sheet.
- OWASP HTML5 Security Cheat Sheet — CORS and browser storage considerations.
- OWASP Authorization Cheat Sheet — deny by default and server-side authorization.
- RFC 6265bis / HTTP State Management Mechanism — cookie attributes and SameSite behavior (refer to current specification when implementing).
