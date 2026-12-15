# Web Origins, CORS, and the Boundary with Authentication

An application can log in successfully through Keycloak yet JavaScript still fails to read the response when calling the token endpoint, UserInfo, or an API. Conversely, a request can reach the server even though the browser reports a CORS error. Both phenomena stem from the fact that **CORS is a mechanism controlling whether browser-executed code can read a response**, not a user or client authentication mechanism.

In Keycloak, the Web Origins configuration participates in handling supported CORS interactions per client and endpoint. It must be configured accurately, but it does not replace redirect URIs, PKCE, token verification, API authorization, MFA, or CSRF protection.

This lesson helps learners determine origins properly, understand simple and preflight requests, configure narrowly scoped Web Origins, and diagnose errors without unintentionally widening access.

## 1. What Is an Origin?

For typical HTTP/HTTPS URLs, an origin is defined by the tuple:

```text
scheme + host + effective port
```

For example:

```text
https://portal.example.test
```

has scheme `https`, host `portal.example.test`, and the default HTTPS port. Path, query, and fragment are not part of the origin.

| URL | Relationship to `https://portal.example.test` |
|---|---|
| `https://portal.example.test/home` | Same origin |
| `https://portal.example.test/callback?x=1` | Same origin |
| `https://portal.example.test:443` | Same origin via normalized default port |
| `http://portal.example.test` | Different scheme, different origin |
| `https://portal.example.test:8443` | Different port, different origin |
| `https://admin.example.test` | Different host, different origin |
| `https://api.example.test` | Different host, different origin |

Subdomains of the same domain do not automatically share an origin. Two paths on the same origin also do not become separate security zones merely by having different paths.

When configuring Web Origins, the value generally needs to be an origin:

```text
https://portal.example.test
```

not a callback URL:

```text
https://portal.example.test/oidc/callback
```

Origins can have special rules for other URLs or environments. Do not allow `null` just to accommodate opaque sources such as certain `file:` pages or sandboxed iframes; many unrelated contexts can all send `Origin: null`.

## 2. What Problem Do Same-Origin Policy and CORS Solve?

Browsers use the same-origin policy to restrict code from one origin from reading data from another origin. Without this boundary, a malicious page could attempt to read data from systems where the user is logged in.

CORS gives a server a way to declare that code from certain origins is allowed to read responses to cross-origin requests under specific conditions.

For example:

```text
Frontend page:
  https://portal.example.test

Keycloak:
  https://identity.example.test

API:
  https://api.example.test
```

JavaScript on the frontend is calling two different origins. Keycloak controls CORS for Keycloak's responses; the API controls CORS for the API's responses. Configuring one side does not configure the other.

### Not Every Cross-Origin Access Is a CORS Fetch

The following behaviors use different mechanisms:

| Behavior | Point to Understand |
|---|---|
| Redirecting the whole page to Keycloak's login screen | This is browser navigation, unlike JavaScript fetching a login response |
| `fetch`ing UserInfo or an API from the frontend | Subject to CORS rules when cross-origin |
| Backend calling the token endpoint | Not subject to browser-enforced CORS |
| Embedding a page in an iframe | Also subject to frame policies, cookies, and separate browser restrictions |
| Loading insecure content from an HTTPS page | May be blocked by mixed content before CORS is evaluated |

Do not edit Web Origins to fix every login, iframe, or cookie error. Identify the exact type of interaction being blocked.

## 3. Simple Requests Can Be Sent Before CORS Is Accepted

For certain requests meeting safelisted conditions on method, headers, and content type, the browser can send the actual request without sending a preflight first.

After receiving the response, the browser checks CORS headers to decide whether JavaScript may read the response.

For example, a POST using `application/x-www-form-urlencoded` and no non-safelisted headers might not require a preflight. Therefore, seeing no OPTIONS request does not mean CORS is absent.

Key security takeaway:

> A blocked response does not prove the request never reached the server or that the server did not execute an action.

That is one reason CORS does not replace CSRF protection. A state-changing action using cookies still needs appropriate server-side protection, even if a malicious page cannot read the result.

Also, do not use GET to perform sensitive mutations and expect CORS to protect them. Endpoint semantics and authentication/authorization policies must be right first.

## 4. How Does Preflight Work?

A request with a non-safelisted method or header usually causes the browser to send an OPTIONS request first. This is a preflight asking the server whether that type of cross-origin request is permitted.

For example, the frontend wants to call UserInfo with a Bearer token:

```http
OPTIONS /realms/workforce/protocol/openid-connect/userinfo
Origin: https://portal.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

An appropriate response may look like:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin
```

This is a simplified protocol example. Actual status codes, header sets, and endpoint behavior must be verified against the deployment.

Only after the preflight is accepted does the browser send the actual corresponding request:

```http
GET /realms/workforce/protocol/openid-connect/userinfo
Origin: https://portal.example.test
Authorization: Bearer <access-token>
```

The actual response also needs appropriate CORS headers for JavaScript to read it. A successful OPTIONS call is not enough if the GET or POST response lacks necessary headers.

### Preflight Is Not a Login Request

A typical preflight does not carry the actual request's Bearer token to prove the user. If a proxy requires every OPTIONS request to have an Authorization header like a business API, valid preflights can be rejected before the real request is sent.

Allowing preflight handling does not mean dropping authentication on business requests. Separate them:

```text
OPTIONS: check CORS conditions
Actual GET/POST/...: check required CORS and full endpoint protections
```

An accepted preflight does not prove the token is valid, the user is logged in, or required roles are present.

## 5. What Scope Does Web Origins Control in Keycloak?

Web Origins sits in the client configuration and is used by Keycloak at endpoints/flows with corresponding CORS handling. Do not treat it as a global CORS switch for every resource on the same hostname.

For example, if client `portal-spa` is allowed to run at:

```text
https://portal.example.test
```

then this origin must be properly configured for cross-origin requests that the client makes to Keycloak.

Distinguish between:

- Token endpoint or UserInfo having specific client/context identification and CORS handling.
- Administrative endpoints not being opened to frontends simply because a regular client has Web Origins.
- Custom endpoints or extensions possibly needing separate handling.
- Business APIs outside Keycloak needing their own CORS policies.

Do not add an origin to a random client and expect every request to Keycloak to be allowed. You must identify which client a request belongs to, which context the token or code belongs to, and which endpoint returns the response.

### Specific and Owned Configuration

A production list might contain:

```text
https://portal.example.test
https://operations.example.test
```

Add only origins that genuinely need to read responses associated with the client. Every added origin expands the set of browser code allowed to interact under that policy.

If an origin belongs to a third party or is supplied by a tenant, a process is needed to verify ownership and intended use. Do not copy a user-submitted URL straight into the trusted list without verification.

## 6. Distinguishing Web Origins, Redirect URIs, and Other URLs

| Configuration | Question It Answers |
|---|---|
| Valid Redirect URIs | After a login flow, to which callbacks may Keycloak redirect results? |
| Web Origins | JavaScript from which origins is permitted to read supported cross-origin responses? |
| Root URL and related base URLs | Base for resolving certain client URLs/configurations |
| Valid post-logout URLs | After corresponding logout operations, where may redirection go? |
| Frame/cookie configuration | May the page be embedded, and are cookies sent in that context? |

Example:

```text
Valid Redirect URI:
  https://portal.example.test/oidc/callback

Web Origin:
  https://portal.example.test
```

A successful login redirect does not prove CORS is configured right. Conversely, allowing an origin does not permit arbitrarily using every callback on that origin.

A common mistake is adding `https://portal.example.test` to Web Origins to fix a rejected redirect URI. The two configurations check different boundaries, so that change may fail to fix the error while unnecessarily expanding surface area.

## 7. Meaning of `+` and `*`

### The `+` Value

Keycloak supports the special value `+` to derive web origins from Valid Redirect URIs in the corresponding configuration. This reduces duplication, but creates a dependency between the two configurations.

If you add a callback on a new origin, the set of derived origins changes as well. Therefore, evaluate CORS impact whenever editing redirect URIs.

With relative URLs, Root URL, and related settings, verify the actually resolved origins in the deployment. Do not treat `+` as a permanently audited static set.

Choose `+` when the relationship "every origin of a valid callback is permitted to read related responses" aligns with policy. Otherwise, use an explicit origin list.

### The `*` Value

Wildcard allows a broad scope and is unsuitable as a generic fix for an application whose origin is known. Do not enable it just to make an error message disappear and then forget to narrow it.

Browser CORS has specific constraints on credentialed requests: an `Access-Control-Allow-Origin: *` response does not substitute for a specific origin when a request requires the corresponding credentials mode.

That does not mean wildcard is safe thanks to browsers blocking everything. For data or endpoints permitting access without browser-managed credentials, response readability can still be broad.

Do not assume a string like `https://*.example.test` is supported by every CORS configuration in the way desired. CORS responses must be emitted according to protocol rules; whether pattern configuration is supported must be checked separately, rather than returning the literal pattern as a valid origin.

## 8. Cookies, Credentials, and Bearer Tokens Are Related but Distinct

### Cookie-Based Requests

If the application needs the browser to send cookies cross-origin, all of the following must be evaluated:

- Corresponding fetch/XHR configuration, such as credentials mode.
- Appropriate `Access-Control-Allow-Origin`.
- `Access-Control-Allow-Credentials` when required.
- Cookie attributes such as SameSite and Secure.
- Third-party cookie policies and browser-specific restrictions.
- CSRF protection on state-changing operations.

Example response for a credentialed CORS case may require:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
```

These headers do not make the browser send a cookie that has been blocked by cookie policy. Nor should credentials be enabled on every endpoint when unnecessary.

### Bearer Token Requests

An SPA can put an access token into the Authorization header when calling an API. This header typically triggers a preflight. The API must allow the corresponding header in its CORS policy and still verify the token.

Having a Bearer token does not automatically mean enabling `credentials: include`. Sending an explicit token in Authorization vs. having the browser automatically send cross-origin cookies must be designed separately per the application model.

Whether a request uses cookies or Bearer, CORS does not decide if the token has the right issuer, audience, lifetime, or roles. That is the recipient's job.

## 9. CORS Is Not Authentication and Not a Firewall

The Origin header is managed by the browser within the relevant web context. A non-browser HTTP client can set or omit that header at will. Therefore, the server must never use:

```text
Origin is in whitelist -> treat as authenticated
```

A command-line tool can send `Origin: https://portal.example.test`; this does not prove the request came from code approved by the organization.

| Mechanism | Primary Protection | Does Not Replace |
|---|---|---|
| CORS | Read permission for cross-origin browser code responses | Authentication, authorization, blocking non-browser clients |
| PKCE | Binds code to the holder of the verifier in appropriate flows | Server client secret or API policy |
| Client authentication | Authenticates client via configured method | User permissions and API roles |
| Access token verification | Verifies evidence sent to the API | Resource and business conditions |
| CSRF protection | Protects against certain forced requests using automatic credentials | XSS or all CORS errors |
| CSP and frame policy | Restricts resources or page embedding per policy | CORS and API access permissions |

Public endpoints such as protocol metadata may intentionally permit broad reading. That does not mean endpoints containing user data should share the same policy. Policies must match the data and purpose of each resource.

## 10. An Allowed Origin Is a Broad Trust Boundary

An origin has no path. If `https://portal.example.test` is allowed, code at other paths on the same origin falls inside the same browser origin boundary.

For example:

```text
https://portal.example.test/app
https://portal.example.test/legacy
https://portal.example.test/uploads
```

You cannot use Web Origins to say "trust only JavaScript at `/app`." If another area on the same origin suffers XSS or allows running untrusted code, that code can perform the interactions allowed for the origin, within the scope of credentials it can access.

This leads to architectural decisions:

- Separate untrusted content to a different origin when needed.
- Do not allow an origin merely because it shares the organization's domain if governance levels differ.
- Evaluate domain lifecycles and the risk of legacy origins no longer under organizational control.
- Clean up decommissioned origins instead of keeping them forever to avoid errors.

CORS cannot fix XSS on the trusted origin itself. Strong user authentication also does not eliminate the risk of malicious code running within their session.

## 11. Practical Configuration Process

### Step 1: Map the Request Path Accurately

Document clearly:

```text
Which page runs the JavaScript?
What is the page's origin?
Does the request go to Keycloak or another API?
What is the exact endpoint?
Is this a navigation or a fetch/XHR?
Does the request use cookies, Bearer, or another mechanism?
```

Example:

```text
source origin: https://portal.example.test
OIDC client: portal-spa
target: https://identity.example.test/.../userinfo
method: GET
header: Authorization
```

### Step 2: Configure the Right Client

In the corresponding client in the Admin Console, open Web Origins and declare the required origins or an appropriate derivation mechanism. Tab names and locations may vary by version.

Keep Valid Redirect URIs aligned to valid callbacks. Do not replace both with wildcards to shortcut diagnosis.

### Step 3: Check Proxy and Gateway Layers

Identify which component emits CORS headers. If both the proxy and Keycloak add `Access-Control-Allow-Origin`, the response may contain duplicate or invalid values.

Do not return a comma-separated list of origins in a single header as if it were a valid origin. With dynamic origin policies, the response must contain the exact permitted origin and handle caching properly, typically involving `Vary: Origin`.

Proxies must also not redirect OPTIONS to a login page or strip required headers unexpectedly.

### Step 4: Test in a Real Browser

Use Network and Console tools to inspect actual requests, preflights if any, and responses. Non-browser HTTP tools are useful for viewing headers, but they do not enforce CORS like browsers and are insufficient to conclude the frontend works.

### Step 5: Test Disallowed Cases Too

Test an unlisted origin and an invalid or under-privileged token. The goal is for valid origins to read responses within scope while authentication/authorization protections operate independently.

Do not treat a request from a foreign origin reaching the server as an automatic control failure: for requests without preflight, what CORS checks is response readability. Business side effects must be protected by other layers.

## 12. Diagnosing CORS Error Messages

Console messages are usually browser-side symptoms. Inspect actual requests and responses to find the cause.

### No OPTIONS Request

The request may not require a preflight. Inspect the actual response and CORS headers. Or the request may have been blocked early by CSP, mixed content, DNS, or TLS.

Do not arbitrarily add headers to the frontend just to force a preflight as a workaround.

### OPTIONS Returns 401, 403, or Redirect

Check proxies, shared authentication layers, and the target endpoint. A preflight is not a business request already carrying an access token. Ensure actual requests remain authenticated after fixing preflight handling.

### OPTIONS Succeeds but the Actual Request Is Blocked

Check headers on the actual response, including error responses. The request may have been rejected due to an invalid token while the error handler failed to emit required CORS headers, causing the frontend to see only a generic CORS error.

Do not fix this by allowing all origins. Resolve both the underlying authentication error and how responses are returned to permitted origins per policy.

### `Access-Control-Allow-Origin` Mismatch

Compare the Origin value sent by the browser against configuration: scheme, host, port, `localhost` vs. `127.0.0.1`, and active environment.

Do not add paths to Web Origins to match page URLs. Paths are not part of an origin.

### Duplicate Headers or Cache Returning Wrong Origin

Check proxies/CDNs and response caching. If a response varies by Origin without proper cache keys, one request may receive headers intended for a different origin.

Choose a single clear owner for CORS and preserve required headers throughout the response path.

### Backend Succeeds but Browser Fails

This is completely expected because backends are not subject to browser CORS enforcement. Continue fixing CORS; do not conclude authentication should be disabled or client secrets given to the frontend.

### Login or Iframe Fails Despite Correct CORS

Check redirect URI, CSP, frame policy, SameSite, third-party cookies, and how the flow is executed. A fetch request following redirects to a login page is not equivalent to proper browser navigation in an OIDC flow.

## 13. Development Environments and Multi-Tenancy

### Localhost

These origins are all different:

```text
http://localhost:5173
http://localhost:3000
http://127.0.0.1:5173
https://localhost:5173
```

Configure the exact development origins needed, separated from production clients when the deployment model permits. Do not put every test port or origin into production just to avoid managing configurations.

Serving the frontend from a local web server with a clear origin is preferable to opening files directly and allowing `null`. Never ask users to disable browser protections as a deployment solution.

### Tenants with Separate Frontends

If each tenant has its own origin, govern the origin list lifecycle: verify domain ownership, add on onboarding, and remove on offboarding. Do not let tenants freely add origins to a shared client with broad data access without evaluating the trust model.

An allowed origin is not proof that a request belongs to that tenant. Tokens and APIs must still verify tenant, roles, and resources.

Dedicated clients or alternative governance designs may be needed to reduce change scope. The choice depends on isolation, tenant count, and operational needs, not just the number of lines in Web Origins.

## 14. Verification Matrix

| Scenario | What to Confirm |
|---|---|
| Valid origin, valid token | Frontend reads data per permissions |
| Valid origin, invalid or expired token | Endpoint protection rejects; frontend handles error cleanly |
| Valid origin, missing role | Cannot bypass authorization solely via CORS |
| Disallowed origin | Does not receive cross-origin response read permission outside policy |
| Safelisted request without preflight | Still understood and checked for CORS on actual response |
| Preflight without Bearer token | Handled per CORS policy, not mistaken for business request |
| OPTIONS accepted, real request missing token | Real request remains protected |
| Backend or HTTP tool spoofs Origin | Not treated as authenticated |
| Cross-origin cookie blocked by browser | Not fixed merely by widening Web Origins |
| Proxy and Keycloak both add headers | No duplicate headers or invalid values |
| Valid callback on new origin when using `+` | CORS impact evaluated intentionally |
| Business API on another origin | Has its own CORS policy and token verification |
| Frontend sharing origin with untrusted area | Trust boundary assessed, not relying on paths |

Web Origins is a necessary configuration for browser applications to interact properly with Keycloak. It fulfills its role when granting response read access only to defined origins, while authentication, authorization, tenancy, and transaction protection continue to be enforced at their respective layers.