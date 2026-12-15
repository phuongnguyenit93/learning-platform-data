# Cookie HttpOnly

## 1. What does HttpOnly protect?

**HttpOnly** is a cookie attribute instructing the browser not to expose that cookie through script-accessible APIs such as `document.cookie`. The attribute is sent by the server in the `Set-Cookie` header.

Example:

```http
Set-Cookie: __Host-session=<opaque-session-secret>; HttpOnly; Secure; Path=/; SameSite=Lax
```

The value in angle brackets is a placeholder. A real credential must be generated using a secure mechanism and must never be placed in documentation, logs, or source code.

The primary goal of HttpOnly in session management is **reducing the ability of JavaScript code to read and exfiltrate session credentials from the browser**. If an XSS vulnerability allows script execution on a page, an HttpOnly cookie does not appear via `document.cookie` like an ordinary cookie.

However, the browser can still automatically attach the cookie to matching requests. Therefore:

> Scripts being unable to read the credential does not mean scripts cannot use the user’s session.

This is a critical boundary when translating HttpOnly into security requirements. Requirements should not merely state “enable HttpOnly to prevent XSS”; they must specify the protected asset, cookie-issuance paths, mechanism limits, and complementary controls.

The requirements and configurations below are design examples for web applications using session cookies. They do not automatically apply verbatim to every client type or authentication model.

## 2. Cookie exchange mechanism

### 2.1. Set-Cookie vs. Cookie

The server issues the cookie via response:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-session-secret>; HttpOnly; Secure; Path=/; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

After the browser stores the cookie and sending conditions are satisfied, a request may contain:

```http
GET /api/profile HTTP/1.1
Host: portal.example
Cookie: __Host-session=<opaque-session-secret>
```

Attributes such as HttpOnly, Secure, and SameSite are not sent back in the `Cookie` header. The server receives the cookie name and value, not an attestation from the browser that the cookie was stored with those attributes.

Therefore, the server cannot inspect a request carrying `Cookie` and conclude “HttpOnly is enabled”. Configuration evidence must be verified on the `Set-Cookie` issuance path and browser behavior.

Basic semantics of HttpOnly and Cookie are described in [RFC 6265, sections 4.1.2.6 and 4.2](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.6).

### 2.2. Three capabilities to distinguish

| Capability | Cookie with HttpOnly |
|---|---|
| Page script reads value via `document.cookie` | Blocked by browser per HttpOnly mechanism |
| Browser sends cookie in qualifying requests | Still occurs |
| Server reads value in request `Cookie` header | Still occurs to verify session |

HttpOnly does not make the cookie invisible to the server or authorized browser inspection tools. It restricts how ordinary page scripts access the cookie.

The frontend also cannot create an HttpOnly cookie merely by appending the attribute in `document.cookie`. Secret cookies for this profile must be issued via HTTP responses from an authoritative component.

### 2.3. Set-Cookie is not a header freely readable by frontend code

In Fetch, `Set-Cookie` is a forbidden response header filtered out from JavaScript’s surface. That `response.headers.get("set-cookie")` returns no value does not prove a cookie has HttpOnly; that is a separate browser API restriction.

Do not design login flows around frontend scripts reading `Set-Cookie` and manually storing session secrets. See [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

## 3. Threat model: blocking reads differs from blocking actions

Suppose a page has an XSS flaw allowing unauthorized script execution within the application’s origin.

### 3.1. Cookie without HttpOnly

If cookie scope allows script access, the script can read the credential via `document.cookie`. Once exfiltrated and while still valid, an attacker can attempt to replay it from another environment.

### 3.2. Cookie with HttpOnly

Scripts cannot read the cookie via this API. However, they can still call application endpoints in the user’s context, read data the origin is permitted to read, or alter the UI to deceive the user.

```mermaid
flowchart TD
    X[Unauthorized script runs in application]
    X --> R[Attempts to read session cookie via document.cookie]
    R --> H[HttpOnly blocks this read path]
    X --> F[Sends request to same-origin endpoint]
    F --> B[Browser may attach cookie]
    B --> S[Server checks session, permissions, and business conditions]
```

HttpOnly closes one credential-theft vector; it does not fix the root XSS flaw and does not force the server to reject requests initiated by unauthorized scripts.

### 3.3. Risks beyond HttpOnly’s reach

| Risk | Does HttpOnly handle it alone? |
|---|---|
| Script reads cookie via `document.cookie` | Yes, for protected cookies in compliant browsers |
| XSS sends requests using the active session | No |
| CSRF causes browser to send unintended requests | No |
| Cookie transmitted over unprotected channel | No; requires channel protection and Secure |
| Proxy or application writes credentials to logs | No |
| Endpoint echoes credential in JSON or HTML | No |
| Credential captured from another source and replayed | No |
| Authorization flaw permits excessive access for session | No |
| Malware or privileged component on device compromised | HttpOnly cannot be treated as a guarantee at this boundary |

Design conclusions must stay proportionate: HttpOnly protects one cookie access surface in the browser, not a mechanism verifying who drives every request.

## 4. Coordinating with Secure, SameSite, and cookie scope

Each attribute solves a distinct problem.

| Component | Security question |
|---|---|
| HttpOnly | Can ordinary scripts read the credential via cookie APIs? |
| Secure | Can the cookie be sent over non-HTTPS connections? |
| SameSite | Is the cookie sent in corresponding cross-site contexts? |
| Domain | Which hosts fall within cookie sending scope? |
| Path | Which request paths fall within sending scope? |
| Max-Age / Expires | How long does the browser retain the cookie per storage directive? |
| Server-side policy | Is the credential still valid and which actions are permitted? |

### 4.1. HttpOnly does not replace Secure

A cookie with HttpOnly yet lacking channel protection can still be exposed along paths HttpOnly does not control.

Requirements should separate clearly:

> Cookies serving as session credentials must carry HttpOnly and Secure. Requests carrying credentials must travel over channels protected according to deployment architecture.

TLS termination at reverse proxies must be evaluated together with the backend connection leg. Browsers seeing HTTPS does not prove all downstream hops are protected.

### 4.2. HttpOnly does not replace SameSite or CSRF protection

HttpOnly does not prevent browsers from sending cookies automatically. For state-changing requests using cookies, an anti-CSRF mechanism selected for the application is needed.

SameSite can complement this, yet is not an authorization mechanism. Same-site also does not mean same-origin; a related subdomain may not share the same trust level.

Anti-CSRF token mechanisms, origin checks, or corresponding measures must be specified and verified per profile rather than inferred from HttpOnly presence. See [OWASP — CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### 4.3. Restricting Domain and understanding Path properly

If only one host needs the session cookie, do not set a broad `Domain` to share across an entire group of subdomains without a clear need.

`Path` controls cookie sending scope, not a trustworthy isolation boundary between applications of differing trust levels on one host. Scripts in an origin can interact with other paths under that origin’s privileges.

For architectures hosting multiple applications with differing trust levels, consider isolating hosts or origins appropriately.

### 4.4. The `__Host-` prefix does not automatically include HttpOnly

In browsers supporting this prefix, a cookie named starting with `__Host-` must be issued with Secure, `Path=/`, and no Domain.

That does not mean the prefix automatically adds HttpOnly. If the cookie is a session credential, HttpOnly must still be set explicitly:

```http
Set-Cookie: __Host-session=<opaque-session-secret>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Using Lax here is the example’s choice and must be checked against real login, SSO, and cross-site interaction flows. Do not indiscriminately switch every cookie to another config to fix a callback bug without identifying the root cause.

## 5. Classifying cookies by security role

Do not apply the same policy mechanically to every cookie. Classify first.

| Data type | Illustrative policy |
|---|---|
| Session secret used for authentication | Mandatory HttpOnly in this web profile |
| Refresh credential designed for cookie storage | Mandatory HttpOnly, plus dedicated scope, CSRF, rotation, and revocation policies |
| Remember-me credential | Treat as authentication secret; needs HttpOnly and dedicated lifecycle |
| Language or UI preference | May be script-readable if needed; contains no permissions or secrets |
| Anti-CSRF token designed for JavaScript reading | May omit HttpOnly per chosen mechanism; must not be equated with session secret |
| Permission data for UI rendering | May be fetched from an appropriate API; server must still enforce authorization |

A cookie merely having a different name does not mean different sensitivity. If `remember-me` can be exchanged for a new session, it remains a credential needing protection.

Exceptions for anti-CSRF tokens must tie to a specific design. A script-readable cookie must not become a substitute login credential; anti-CSRF tokens also do not make an XSS-vulnerable page safe.

Do not place authoritative roles in a script-modifiable cookie and trust it directly on the server. If the client needs permissions to render UI, that is display data, not an authoritative decision source.

## 6. Structuring frontend without reading session secrets

### 6.1. Browser manages cookies automatically

For same-origin applications, the frontend can call APIs without extracting session credentials from cookies.

Example reading user context:

```javascript
async function loadSessionContext() {
  const response = await fetch("/api/session/context", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (response.status === 401) {
    return { authenticated: false };
  }

  if (!response.ok) {
    throw new Error("Unable to load session context");
  }

  return response.json();
}
```

The endpoint should return only necessary information such as authentication state and permitted display data. Never return session secrets, refresh credentials, or a copy of the cookie.

This code illustrates how the frontend uses a session, not a complete login implementation. State-changing requests still require separate CSRF and authorization controls.

How Fetch sends credentials depends on the `credentials` option and other browser rules. See [MDN — Using Fetch, Including credentials](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch#including_credentials).

### 6.2. Do not break the boundary by copying secrets

A design defeats HttpOnly if:

1. Server issues a session cookie with HttpOnly.
2. Same response returns the secret in JSON.
3. Frontend saves the secret to `localStorage` for convenient API calls.

The cookie still carries the right flag, yet the credential already gained another read path. Requirements must therefore cover every copy usable for authentication.

Similar leak paths include hidden inputs, bootstrap JSON in HTML, debug endpoints, error codes, and support tools.

### 6.3. Cross-origin setups require more than adding `include`

If frontend and API reside on different origins, `credentials: "include"` is only part of the mechanism. Sending, storing, and reading responses also depend on CORS, SameSite, cookie scope, and browser policies.

Explicitly list allowed origins and trust relationships. Do not reflect arbitrary `Origin` headers alongside credentialed access.

CORS primarily governs whether scripts can read responses and browser-enforced request conditions. For certain request types, the server may still receive the request even if script cannot read the response. Thus “CORS blocks reading responses” is not a blanket guarantee against CSRF.

## 7. Cookie issuance must be consistent across all paths

A correct flag on the login endpoint is insufficient if the session-renewal endpoint re-issues the same cookie without HttpOnly.

For a cookie of the same name and scope, a re-issuing HTTP response can overwrite the stored cookie’s attributes. Never rely on the cookie previously having had HttpOnly.

### 7.1. Paths to inventory

- Password-based login.
- Federated login callbacks.
- Session renewal or extension.
- Re-authentication and assurance elevation.
- Security context switching if it re-issues cookies.
- Account recovery or remember-me flows.
- Intermediate redirect responses.
- Error responses that still issue or replace cookies.
- Logout and cookie deletion.

These paths must use centrally managed issuance configuration or provide equivalent evidence.

### 7.2. Gateways can alter outcomes

The application may emit the right headers while a reverse proxy or gateway modifies, strips, or emits another cookie.

Requirements should target the actual response received by the browser:

> After all proxy and gateway layers, every `Set-Cookie` carrying an in-scope credential must preserve mandatory attributes. No re-issuance path may downgrade protection policies.

One response can contain multiple `Set-Cookie` headers. In automated checks, use proper multi-value header parsing; do not blindly split on commas because date attributes may contain commas.

### 7.3. Same-named cookies with differing scopes

Two cookies sharing a name with different `Domain` or `Path` attributes can coexist. Do not assume a cookie name uniquely identifies one stored entry.

Avoid issuing credentials of the same name across multiple scopes causing ambiguity. If the server receives duplicate-named values unexpectedly, handle them per explicit policy rather than accidentally picking a value favorable to an attacker.

HttpOnly does not replace scope management and input cookie parsing. Prefixes with supported security constraints can reduce some misconfigurations, yet behavior must still be verified across supported clients.

## 8. Expiration, logout, and revocation

HttpOnly does not determine session lifetime.

A cookie still in the browser may no longer represent a valid session. Conversely, deleting a cookie on one browser does not eliminate copies of the credential captured elsewhere.

### 8.1. Deleting the right stored entry

Example deleting a host-only cookie of this profile:

```http
Set-Cookie: __Host-session=; Max-Age=0; Secure; HttpOnly; Path=/; SameSite=Lax
```

Name and scope must match the previously issued cookie. If the system previously issued cookies under another `Domain` or `Path`, plan to clean up those legacy entries properly rather than deleting only one name in the new scope.

Protective attributes are kept in the deletion header for consistent issuance policy; identifying the stored entry does not depend solely on HttpOnly.

### 8.2. Server-side revocation is an independent requirement

Example requirement:

> When the user logs out, the server must invalidate the session within the defined scope and clear the client-side cookie. Replayed old credentials must not continue granting access past the published revocation limit.

For multiple nodes or associated access tokens, separate time budgets and measurement methods are needed. HttpOnly does not propagate revocation state across nodes.

Do not use cookie expiry as the sole mechanism to terminate sensitive sessions. Idle timeout, absolute timeout, account lock, and security incidents must be checked against server-side policy.

## 9. Translating into concrete security requirements

### HTTPONLY-01 — Secret cookie inventory

> The system must maintain an inventory of cookies capable of directly authenticating or recreating access. In the cookie-based browser profile, every cookie in the inventory must be issued with HttpOnly.

The inventory must include legacy names still accepted and remember-me mechanisms, not only the most common login flow’s cookie.

### HTTPONLY-02 — Coverage across all issuances

> Every response creating or replacing an inventoried cookie must include HttpOnly, including login, callbacks, renewal, re-authentication, and cookie-issuing error flows.

The pass criterion is not “source config has true”, but the final headers and cookie behavior being right on every supported path.

### HTTPONLY-03 — No script-readable copies

> The system must not return the same credential via JSON, HTML, URLs, JavaScript, or script-readable client storage. Session-context endpoints may return only data unusable as a credential substitute.

If another client type requires a separate token, give it a separate profile; do not open an endpoint exporting the web cookie’s secret.

### HTTPONLY-04 — Coordinated protective controls

> Secret cookies must carry Secure and policy-defined scope. HttpOnly must not be used as a reason to omit XSS prevention, CSRF protection, authorization, timeouts, or revocation.

This prevents misinterpretation; it does not mean every cookie shares the same SameSite value or lifetime.

### HTTPONLY-05 — Evidence without exposing secrets

> Check results may record cookie names, attributes, and issuance routes, but must not store raw credential values in reports or routine telemetry.

Example safe configuration record:

```yaml
eventType: SESSION_COOKIE_POLICY_CHECK
cookieName: __Host-session
routeCategory: FEDERATED_LOGIN_CALLBACK
httpOnlyPresent: true
securePresent: true
path: /
domainAttributePresent: false
sameSite: Lax
outcome: PASS
```

This describes test evidence, not an actual HTTP response header.

## 10. Verifying exactly what was required

### 10.1. Header inspection

Collect responses as close to the browser as possible after the gateway, using authorized test accounts and environments.

Inspect each `Set-Cookie` by name and scope, including intermediate redirect responses. Checking only the final homepage response can miss where the cookie was actually created.

An HTTP client tool can prove the server emitted the header, yet does not replace browser behavioral testing. Such tools do not necessarily enforce full browser cookie rules.

### 10.2. Testing script visibility without printing secrets

Once confirmed that the cookie is actually stored, one can check whether the cookie name is exposed via `document.cookie`:

```javascript
const sessionCookieVisible = document.cookie
  .split(";")
  .some((entry) => entry.trim().startsWith("__Host-session="));

if (sessionCookieVisible) {
  throw new Error("Session cookie exposed via document.cookie");
}
```

This snippet evaluates visibility by name only and does not print the cookie value.

A `false` result alone is insufficient to prove success: the cookie might not have been created, may have been rejected by the browser, or may belong to a different observed scope. Combine it with evidence that the cookie exists, has HttpOnly, and is properly used in requests.

Do not treat automation tools or DevTools reading cookie values with browser-inspection privileges as a failure of HttpOnly. The boundary being tested is the page’s script API.

### 10.3. Proving the session still works per design

After the cookie is issued:

- Scripts cannot read the session cookie via the stated API.
- Valid requests are still sent by the browser per policy.
- The server authenticates and authorizes accurately.
- Requests lacking a session or with a revoked session receive no privileges.

A test showing “cookie absent from `document.cookie`” while the app fails to log in only proves the flow is broken, not that the design is secure.

## 11. Acceptance criteria matrix

| Scenario | Expected result |
|---|---|
| Normal login | Secret cookie has HttpOnly in final headers and browser store |
| Federation callback issuing session | Same protective policy applies |
| Renewal or re-authentication | No re-issuance drops HttpOnly |
| Intermediate redirect setting cookie | Checked like any other response |
| Error response setting cookie | Does not create credentials lacking policy flags |
| Script reads `document.cookie` while cookie exists | Protected session cookie is not visible |
| Frontend reads `response.headers.get("set-cookie")` | Do not use this result as standalone evidence of HttpOnly |
| Same-origin API request with valid session | Session works without frontend needing to read the secret |
| Session-context or debug endpoint | Returns no credentials or auth-usable copies |
| `localStorage` and `sessionStorage` | No web-profile session secrets present |
| Unintended state-changing request | Controlled by CSRF and business checks, not inferred from HttpOnly |
| Duplicate-named cookies across scopes | Does not create ambiguous out-of-policy credential selection |
| Logout | Clears right cookie and revokes session server-side |
| Proxy modifies or re-emits `Set-Cookie` | Does not strip mandatory attributes |
| Test reports and logs | Contain no replayable credentials |

These test cases are design criteria to execute during implementation and acceptance. Authoring this article is not evidence that a specific system has passed these test cases.

## 12. Conclusions to preserve when specifying

HttpOnly is a useful control because it keeps cookie credentials off a major JavaScript access surface. Its value depends on every issuance being accurate and no alternate path returning the same secret.

A sound requirement must distinguish **reading a credential**, **the browser sending a credential**, and **the server accepting a credential**. From there, expectations align cleanly: protect cookies with HttpOnly, protect transport with TLS and Secure, control unintended requests, enforce permissions server-side, and revoke sessions when needed.

Setting a flag is a configuration action. Proving the flag protects the right asset across the entire session lifecycle is the goal of security specification.
