# Cross origin recovery calls

## 1. Why does recovery involve cross-origin calls?

A system may separate the recovery UI and API:

```text
UI:  https://app.example.com
API: https://recovery.example.com
```

JavaScript running in the UI calls the API on a different host, making this a **cross-origin call**. This architecture can be valid, but it requires deciding explicitly which origins may read responses, which credentials are sent, and how the backend prevents forged requests.

For example, after the user verifies a recovery step, the API might issue a restricted session cookie. The UI needs to call the API to fetch the next step or complete the password reset. If configured too broadly, an untrusted page could also exploit this session.

The goal is not to open CORS just so requests "stop failing." The goal is to let the right UI execute the right operation, with the right recovery context and server-side validation layers.

All domain names, endpoints, and values in this article are illustrative.

## 2. Distinguishing origin, site, and account

An origin consists of scheme, host, and port. In the example above, the two hosts differ and therefore have different origins. Sharing HTTPS and the registrable domain `example.com`, they may be same-site.

| Two URLs | Illustrative relationship |
| --- | --- |
| `https://app.example.com` and `https://recovery.example.com` | Cross-origin, same-site |
| `https://app.example.net` and `https://recovery.example.com` | Cross-origin, cross-site |
| `https://app.example.com` and `https://app.example.com:8443` | Cross-origin due to port |

This distinction matters because CORS evaluates origin, whereas cookie SameSite evaluates site context. Being "same-site" does not automatically grant permission to read another origin's responses.

Account binding is a separate constraint altogether. An origin being in an allowlist does not mean every account ID submitted by the client may be modified. The API must still resolve the account and purpose from verified credentials or recovery state.

Likewise, permission to call the password-reset API does not automatically unlock removing MFA, registering a passkey, or replacing an authentication device.

## 3. Three decisions that must not be conflated

A recovery call must distinguish:

| Decision | Question |
| --- | --- |
| Browser policy and CORS | To what extent may code on this origin send preflighted request types and read responses? |
| Authentication and authorization | Does the request carry valid credentials, matching the right account, purpose, and state? |
| CSRF defense and request source | Does a request using auto-sent credentials meet the endpoint's anti-forgery requirements? |

CORS is primarily a protocol governing response sharing across origins, along with a preflight mechanism for certain request types. It does not verify account ownership. See [Fetch Standard on the CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol).

A non-browser client can call the API without browser CORS enforcement. Consequently, the server cannot rely on an origin list as its sole authorization mechanism.

The reverse is also critical: a cross-origin form can generate requests without requiring preflight. Once the server applies a change, an external script being unable to read the response does not undo that change.

## 4. Choosing how credentials are carried before configuring CORS

There are two common models:

| Model | Characteristics to consider |
| --- | --- |
| Cookie-based recovery session | Browser attaches the cookie automatically when conditions match; requires proper CSRF defense |
| Client-attached recovery token | Secret must be protected, audience/purpose restricted, and misdirected transmission avoided |

Do not infer that JWT never needs CSRF protection. A JWT stored in an auto-sent cookie still needs evaluation under cookie behavior. An endpoint accepting a bearer token that also falls back to cookies cannot be treated as bearer-only either.

This article uses the cookie-based recovery model for its primary example. The cookie belongs to the API host and does not need `Domain=.example.com` so JavaScript on the app origin can read it.

```http
Set-Cookie: recovery_session=DEMO_NOT_VALID; Path=/api/recovery; Secure; HttpOnly; SameSite=Lax
```

This cookie fits the illustrated API URL scope; routes outside that scope must be designed separately. Cookie Path is not a business-level authorization mechanism.

When the frontend and API are cross-origin, default fetch calls do not send cookies the way same-origin calls do. The client must choose the appropriate credentials mode. Per [MDN on credentials in Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch#including_credentials), `credentials: "include"` allows credentials in cross-origin calls, but it does not bypass SameSite restrictions or other browser cookie policies.

Thus, when the frontend is truly cross-site, a Lax or Strict cookie will not be sent in a cross-site fetch merely by adding `include`. Switching to `SameSite=None; Secure` does not guarantee every browser allows third-party cookies either. This is an architectural and cookie-policy decision, not a reason to drop CSRF checks.

## 5. Example call from a trusted frontend

Assume:

- The UI runs at `https://app.example.com`.
- The API runs at `https://recovery.example.com`.
- The user already holds a valid recovery cookie.
- The UI obtained a CSRF token bound to that exact session via a protected API.
- The endpoint requires JSON and a CSRF token header.

Illustrative code:

```javascript
async function completePasswordRecovery(csrfToken, newPassword) {
  const response = await fetch(
    "https://recovery.example.com/api/recovery/password",
    {
      method: "POST",
      mode: "cors",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken
      },
      body: JSON.stringify({ newPassword })
    }
  );

  if (!response.ok) {
    throw new Error("Unable to complete recovery.");
  }

  return response.json();
}
```

The API target comes from trusted configuration, never directly from query strings, fragments, or fields controlled by external pages. Never attach CSRF tokens or bearer tokens to arbitrary URLs via an unscoped global interceptor.

The CSRF token is not the password-reset token sent via email. It does not replace recovery authorization; the cookie and server state must still permit the corresponding action.

Never use `mode: "no-cors"` to fix configuration errors. That mode restricts the request and prevents the app from reading responses properly; it neither grants API permissions nor bypasses security requirements.

## 6. Preflight permits the call shape, not recovery authority

With JSON and custom headers in this example, the browser issues a preflight when needed and no matching cached result exists:

```http
OPTIONS /api/recovery/password HTTP/1.1
Host: recovery.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The response for an allowed origin and contract might be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Allowed headers are listed explicitly for this endpoint. The server does not need to echo every method and header requested by the client.

Cross-origin preflights do not carry the actual request's session cookies under the Fetch specification. Therefore, do not require them to carry the recovery cookie or CSRF token like the POST does. Nor should recovery business logic run inside OPTIONS. The preflight response only answers whether the browser may proceed with that call structure.

The subsequent POST must still check source per policy, credentials, CSRF token, account, purpose, expiration, and current state.

Do not assume every POST is immediately preceded by a fresh OPTIONS request: browsers can reuse cached preflight permissions. If an origin's access must be revoked, the backend must still enforce source policies on actual requests rather than only modifying the OPTIONS branch.

## 7. Actual responses also need the right policy

Example success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{
  "status": "COMPLETED"
}
```

For calls with credentials included, never use `Access-Control-Allow-Origin: *`. The response requires a specific permitted origin and matching credentials configuration; see [MDN on CORS with credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#requests_with_credentials).

A response carries only one accepted origin value, not a comma-separated list of multiple URLs. When supporting multiple frontends, the server selects the matching origin from a verified allowlist.

If header values depend on the request's `Origin`, include `Vary: Origin` alongside any other required `Vary` values. [MDN on Access-Control-Allow-Origin and caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin#cors_and_caching) explains this role.

`Vary` does not replace policies prohibiting caching sensitive recovery data. Personalized responses still need `no-store` and appropriate intermediary configurations.

Business errors for valid origins must also be handled consistently. If the frontend is allowed to read neutral error outcomes, error responses can carry matching CORS headers while still returning an error status. Never turn errors into successes merely to silence console warnings.

For untrusted origins, never share sensitive responses and block the operation per backend policy before making changes.

## 8. Designing a narrow and explicit allowlist

An illustrative allowlist:

```text
Recovery browser clients:
  https://app.example.com

Not automatically allowed:
  https://preview.example.com
  https://customer-content.example.com
  http://app.example.com
  https://app.example.com:8443
  null
```

This is the example's choice, not a list applicable to every system. Development origins or preview environments require separate configuration and must never accidentally gain permission to read production data.

Never select origins using string checks like:

```text
Origin contains "example.com"
Origin ends with an unvalidated suffix
Reflect any Origin that the client supplies
```

The server must validate serialized origin syntax, reject malformed cases, and match against trusted configuration. The `Origin` header has no path component to authorize sub-pages selectively.

Allowing an origin means code executing within that origin can participate in the configured calls. One cannot trust only `/recovery` on an origin and treat other pages on the same origin as an independent security boundary.

[OWASP on custom headers and CORS](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#custom-headers-and-cors) emphasizes allowing only origins genuinely under your control. A subdomain hosting user content, dangling CNAME records, or untrusted code must be treated as a risk source.

Never treat `Origin: null` as "no origin, hence safe." If a special client is needed, design a dedicated authentication contract instead of expanding permissions for opaque origin contexts.

## 9. Issuing CSRF tokens to a cross-origin frontend

The app frontend cannot read the recovery `HttpOnly` cookie, and does not need to. One pattern is:

1. The API creates or validates the recovery session using accepted evidence.
2. The frontend calls a context-retrieval endpoint with `credentials: "include"`.
3. The API verifies the session, allowed origin, and returns only data needed for the current step.
4. The JSON response carries a CSRF token bound to that session.
5. The frontend sends the token in a custom header on state-changing requests.
6. The API validates the token alongside authorization checks before applying changes.

The context endpoint must never return recovery secrets to arbitrary origins. If an untrusted origin is allowed to read the CSRF token alongside the session cookie, the anti-forgery token layer can lose effectiveness against that origin.

In this model, the token is obtained from the JSON response for trusted origins without exposing the session cookie to JavaScript. Nor should one attempt to use `Access-Control-Expose-Headers` to read `Set-Cookie`: that header is not exposed to JavaScript through that mechanism.

Tokens must follow the session lifecycle. When a session is rotated or privileges are elevated after verification, the application must manage tokens and context accordingly. Never reuse a token from another attempt simply because the browser still has the same page open.

The frontend only attaches tokens to known trusted endpoints. A target URL influenced by an external party could cause legitimate code to send secrets to the wrong destination.

## 10. Server-side handling according to the endpoint contract

Pseudocode for a browser endpoint using a recovery cookie:

```text
if request is a CORS preflight:
    validate requested origin, route, method and header names
    return the allowed CORS contract without changing recovery state
else:
    validate actual origin according to browser endpoint policy
    validate method and content type
    resolve the recovery session
    verify CSRF token bound to this context
    authorize account, tenant, purpose and current recovery step

    atomically perform the permitted action and consume one-use rights
    return a minimal response with CORS policy for the allowed origin
```

A non-browser client does not become valid merely by setting a matching `Origin` header. Credentials and permissions must still be verified independently.

Conversely, requests missing `Origin` should not automatically be accepted as a broad exception on cookie-based endpoints. If supporting a client type that omits that header, there must be a clear fallback policy or dedicated contract.

If using Fetch Metadata as an extra signal, remember that a cross-origin frontend and API can still be same-site. A `same-site` value does not replace a specific origin allowlist.

Keep rules synchronized between gateway and backend. A proxy must not add overly permissive headers after the backend has rejected a request. Nor should the backend trust external target origins from arbitrary client-sent forwarding headers.

## 11. Interpreting failure scenarios accurately

| Symptom | What may be happening | Proper interpretation |
| --- | --- | --- |
| OPTIONS is rejected | Origin, method, or header not in contract | Do not disable CSRF or open all origins to fix it |
| POST lacks cookie | Credentials mode, cookie scope, or SameSite mismatch | CORS response headers do not create valid cookies |
| Frontend reports network/CORS error | Response not shared or connection failed | Cannot assume the operation never reached the server |
| POST returns CSRF error | Missing token, wrong session, or wrong lifecycle | Do not skip checks merely because the origin is allowlisted |
| Browser can read response | CORS contract satisfied | Does not prove the action was properly authorized |
| Request works via non-browser tool but fails on web | The two clients undergo different mechanisms | Do not use non-browser results as proof CORS is configured correctly |

When the frontend does not receive a result after an operation using single-use authority, do not retry endlessly. The operation may already have completed on the server. A protected status-lookup API or dedicated idempotency mechanism may be needed; an idempotency key does not replace credentials.

Separating frontend and API introduces extra boundaries to manage. If cross-origin separation is unnecessary, a same-origin architecture or a backend layer serving the frontend can reduce the number of browser conditions that must align. Whichever architecture is chosen, recovery privileges must remain narrow, time-bounded, and verified on the server before every sensitive change.
