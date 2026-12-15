# 401 vs. 403 and how to identify where rejection happens

An application using Keycloak does not mean every access error originates from Keycloak. A request can be rejected at a WAF, reverse proxy, gateway, Keycloak, or the business API itself. A 401 or 403 status code is only the starting point of an investigation; you must combine endpoint, challenge, response content, and logs along the path to pinpoint the cause.

In the **Diagnostics and Testing** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson establishes a workflow to separate authentication failures from access denials and locate the exact component that made the decision. The approach applies to OIDC/OAuth 2.0 applications, SAML integrations, and administrative or business APIs, independent of language or framework.

## 1. Understanding the true meaning of 401 and 403

Under HTTP, 401 indicates the request lacks valid authentication credentials for the target resource. A server generating a 401 response must send an appropriate challenge in `WWW-Authenticate`. By contrast, 403 indicates the server understood the request yet refuses to authorize it; the reason may relate to permissions or another policy. See [RFC 9110, sections 15.5.2 and 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

| Code | Initial diagnostic interpretation | What must not be inferred solely from the code |
| --- | --- | --- |
| 401 | The error-returning component has not accepted credentials for this resource | The user entered a wrong Keycloak password |
| 403 | The error-returning component decided to deny executing the request | The token definitely passed validation at every layer |
| 404 | Resource not found or system hides its existence | No authorization checks were involved |
| 302/303 | Browser is being redirected to another step | Login completely succeeded or completely failed |

The shorthand "401 means unauthenticated, 403 means authenticated but lacking permissions" is useful for an API designed around that convention, yet insufficient when investigating multi-layer systems. A WAF can return 403 before any token validation occurs. A gateway can rewrite upstream status codes. An application may also use status codes non-idiomatically.

For APIs using OAuth bearer tokens, RFC 6750 notes `invalid_token` typically accompanies 401 and `insufficient_scope` typically accompanies 403. These are valuable signals when components adhere to the spec, not proof that every 403 stems from scopes. See [Bearer Token Usage, Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

## 2. First, identify which exact request failed

A single click on "Sign in" or "View orders" can fire multiple requests. Record the **method, URL, endpoint, timestamp, and status code of the exact failing request**.

| Endpoint or request type | Components to consider |
| --- | --- |
| Keycloak authorization endpoint | Browser flow, redirects, sessions, and login policies |
| Keycloak token endpoint | Grant, client authentication, code/refresh token, and client config |
| UserInfo or introspection | Token and access conditions for that endpoint |
| `/admin/realms/...` | Keycloak administrative authentication and permissions |
| Business API such as `/orders/42` | Gateway, token validator, and API policies |
| `OPTIONS` before an API call | CORS preflight at proxy/gateway/API |
| SAML or broker callback | Response validation, auth session, and recipient policies |

Core Keycloak OIDC endpoints are listed in the [OIDC application security guide](https://www.keycloak.org/securing-apps/oidc-layers). Do not lump a `/token` error and an API call error into the same bucket just because both occur after sign-in.

In Browser DevTools, inspect the Network tab rather than reading only UI messages. An application may translate every failure into "you lack permission" even when the real response is 401 for an expired token. When redirects occur, examine the response chain to see where the first error code originated.

If there is no HTTP response because DNS, TCP, or TLS failed, you are not yet in a 401/403 problem. Finding the exact failing layer prevents changing roles to fix a certificate error.

## 3. Mapping the actual request path

A common architecture:

```mermaid
flowchart LR
    A[Browser or client] --> B[WAF and reverse proxy]
    B --> C[API gateway]
    C --> D[Business API]
    A --> E[Keycloak for login and token issuance]
    D -. Fetch keys or introspect as needed .-> E
```

With local JWT verification at the API, business requests do not necessarily call Keycloak. The API can use cached keys to validate tokens and enforce authorization itself. Therefore, seeing no new events in Keycloak when `/orders/42` returns 403 can be completely normal.

Every component in the diagram can:

- Generate a rejection response itself.
- Forward an upstream status code.
- Alter the response body, headers, or status code.
- Redirect to a login page or a different error page.

To pinpoint where rejection occurred, determine which layer the request reached and what that layer returned. Looking at the public hostname alone is insufficient, as many different endpoints can be published behind the same proxy.

## 4. Reading the response in order: status, challenge, body, trace

### 4.1. Illustrative responses

Missing credentials at a bearer API might look like:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json

{"error":"authentication_required"}
```

Token invalid per API rules:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{"error":"invalid_token"}
```

Token accepted yet lacking required scope per contract:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

These are mock examples for reading structure, not guarantees of the exact body returned by every library or Keycloak endpoint. Systems also do not necessarily expose internal details like policy names or tenant conditions to clients.

### 4.2. Value of each signal

| Signal | What it may suggest | Limitations |
| --- | --- | --- |
| `WWW-Authenticate` | Protocol auth/authz scheme and error | May be stripped by proxies or omitted by components |
| JSON error | Specific endpoint handling branch | Body may be overwritten or use custom format |
| Error HTML | Proxy/WAF page or login page | Cannot identify source from UI appearance alone |
| `Server`, `Via` | Some traversed components | Headers can be hidden, altered, or not reflect decision maker |
| Request/trace ID | Correlate logs across components | Must know which component generates, forwards, and logs ID |
| Logs with rejection reason | Evidence of decision at a layer | Must correlate exact request, not match approximate timestamps |

`realm` in an HTTP challenge is not necessarily a Keycloak realm name. It is part of the challenge chosen by the responding component. Likewise, a missing `WWW-Authenticate` header does not prove the response came from a WAF; the app or proxy may have failed to preserve standard headers.

## 5. Workflow to pinpoint where rejection occurs

### Step 1: Frame a single test attempt

Pick one read endpoint in a test environment, one identity, and one timestamp. Record method, path, origin if browser-based, and token type sent. Do not start by altering multiple policies at once.

### Step 2: Capture the very first response

In a POSIX-compatible shell, inspect the test endpoint response like this:

```bash
curl --include --silent --show-error \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  'https://api-test.example.com/orders/42'
```

The example uses a lab access token supplied securely; never record real tokens in scripts or reports. The command omits `--location` so you observe the first response rather than following redirects automatically. On Windows, invoke `curl.exe` with appropriate shell variable syntax.

Do not substitute `HEAD` for `GET` if the actual failure is on `GET`: methods can traverse different policies or routes. For write operations, reproduce only on test data and control duplicate submissions.

### Step 3: Correlate edge and upstream logs

Use a request ID or trace ID managed by trusted systems, combined with method/path and timestamp. Check:

1. Did the edge receive the request and what status did it return?
2. Did the edge forward the request to the gateway/upstream?
3. Did the gateway accept authentication and call the API?
4. Did the API receive the request and which principal did it resolve?
5. Which layer logged the first rejection reason or error status?

If no logs appear at the API, confirm logging is actually enabled and not sampled out before concluding the request never reached it. Absence of logs is a signal to check, not absolute proof.

### Step 4: Compare outermost status with upstream status

Illustrative mock log:

```text
request_id=diag-072 edge.status=403 edge.upstream_status=401
request_id=diag-072 gateway.status=401 gateway.reason=missing_bearer
request_id=diag-072 gateway.api_called=false
```

In this example, the client sees 403, yet the gateway rejected due to a missing bearer token; the API was never called. Changing roles in Keycloak will not fix a missing header or a status-mapping policy at the edge.

### Step 5: Inspect inputs at the deciding layer

Once the rejecting layer is found, inspect the exact data it received: is the Authorization header present, was the principal verified, which roles/scopes were read, and which tenant owns the resource? Never infer from a different token on the frontend that the deciding layer received the right token.

## 6. 401 branch at the API: missing or unaccepted credentials

### 6.1. Verify credentials actually arrive

Compare the request at the client and at the token verifier:

- Is the header formatted properly as `Authorization: Bearer <access-token>`?
- Did a proxy or gateway strip the header on this route?
- Did the client mistakenly send an ID token, refresh token, or an external identity provider's token?
- Was the failing request a different request, such as a preflight, redirect, or unauthenticated background call?
- Does the route require another mechanism like mTLS or a gateway-specific credential?

An upstream IdP's access token used for broker login does not automatically become trusted by the API. The API may accept only the configured Keycloak issuer.

### 6.2. If the token arrives, check validation rules

| Checkpoint | What to compare |
| --- | --- |
| Issuer | Exact realm, hostname, and environment trusted by the API |
| Audience | Target API present in audience per contract |
| Signature and keys | Permitted algorithm, right verification key, and proper key cache |
| Lifetimes | `exp`, `nbf` if present, clocks, and allowed skew |
| Token type | Access token for this resource, not a token meant for another purpose |
| Additional checks | Introspection, state, or token bindings per architecture |

Successfully decoding a payload does not prove the signature is valid. Introspection reporting an active state also does not replace all API permission and constraint checks.

If the API returns `invalid_token` due to wrong audience, fix token issuance or the audience contract. Never turn off audience checks just to turn requests into 200. If issuer is wrong due to environment mismatch, refreshing tokens from the same wrong environment still will not fix the cause.

### 6.3. Watch timing and multiple nodes

Old and new tokens can coexist in applications, caches, or gateways. Record issuance/expiration timestamps and an appropriate correlation trace to tell which request used which token, rather than logging full tokens.

If errors occur on only one instance, compare issuer/audience configs, key sources, clocks, and policy versions across nodes. Do not conclude Keycloak issues tokens randomly before ruling out config drift across verifiers.

## 7. 403 branch: locate the denying policy

### 7.1. Successful authentication does not mean sufficient authorization

If API logs show the token was accepted and the principal resolved, inspect the authorization evaluation:

- Which role or scope does the endpoint require?
- Is it a realm role, client role, or a custom business permission?
- Does the API read the right claim path and right client ID?
- Does the resource belong to the user's tenant or data scope?
- Are there ownership, timing, account status, or step-up authentication conditions?
- Is the request a read or write, and is the method governed by a different policy?

For example, a token carrying client role `orders-api / order-read` does not inherently permit modifying orders. A user allowed to read tenant A data is not inherently allowed to read tenant B's orders.

Never resolve a 403 by granting broad admin roles when the endpoint needs only a narrow permission. First prove which condition failed and whether that was the policy-intended outcome.

### 7.2. 403 can occur before token validation

If the request never reached the API's validator, inspect upstream policies: IP/network allowlists, WAF, routes, origins, methods, or gateway access limits. Refreshing a token cannot change a request blocked by those conditions.

For Keycloak behind a reverse proxy, documentation notes misconfigured proxy headers can yield 403 on origin-checked requests. When seeing this symptom, check public URLs, proxy mode, and forwarded headers from trusted sources. See [Keycloak reverse proxy configuration](https://www.keycloak.org/server/reverseproxy).

Never add user permissions to fix an origin mismatch, and never trust arbitrary forwarded headers sent by external clients. The fix belongs in proxy configuration and real trust boundaries.

## 8. Token endpoint and Admin API errors mean different things

### 8.1. 401 at the token endpoint can be client authentication

In many grants, the client must authenticate at the token endpoint. Consequently, 401 can relate to client ID, client secret, client auth method, or assertions; it does not prove the user's password is wrong.

Read the `error` field in the response. OAuth distinguishes `invalid_client`, `invalid_grant`, `unauthorized_client`, and other request errors. Many grant errors return 400, so do not mechanically apply a resource server 401/403 table to the token endpoint. See [RFC 6749, Token Error Response](https://www.rfc-editor.org/rfc/rfc6749.html#section-5.2).

When diagnosing client credentials, the token principal is the service account. Adding permissions to a user logged into the Console does not change that service account's permissions.

### 8.2. 403 at Admin API is an administrative permission issue

An access token capable of calling business APIs does not necessarily have permission to call `/admin/realms/...`. Conversely, a business role named `admin` is not automatically a Keycloak admin role.

Check the target realm, calling identity, admin roles, or Fine-Grained Admin Permissions for the exact resource and action. Viewing, managing, assigning roles, or resetting credentials can be distinct permissions. See [Managing realm resource permissions](https://www.keycloak.org/docs/26.8.1/server_admin/#_fine_grained_permissions).

If a token authenticates validly yet is scoped to manage a specific user group, calling against users outside that group may be denied by design. Verify both allowed and denied cases rather than granting `realm-admin` so every request succeeds.

## 9. When the browser reports CORS or invalid session

### 9.1. Separate preflight from the business request

Browsers may send `OPTIONS` to check allowed origins, methods, and headers before sending the Authorization-bearing request. Preflight requests do not send the business request's bearer token as seen on `GET`/`POST`. If the gateway demands a bearer token on preflight itself, the browser may never send the business request.

Example observing preflight in a lab:

```bash
curl --include --silent --show-error --request OPTIONS \
  --header 'Origin: https://portal-test.example.com' \
  --header 'Access-Control-Request-Method: GET' \
  --header 'Access-Control-Request-Headers: authorization' \
  'https://api-test.example.com/orders/42'
```

This command observes the response for a similar request, though `curl` does not enforce CORS policies like a browser. You still must confirm behavior in Browser DevTools. CORS and credentials behavior is defined in the [Fetch Standard](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials).

Permitting a valid preflight does not mean permitting data access. The subsequent business request must still be authenticated and authorized. Configuration must allow exact origins, methods, and headers per contract, without opening all origins to mask a 401/403.

### 9.2. CORS can mask the real response

If an error response lacks proper CORS headers, JavaScript may receive only a generic network/CORS error while the Network tab still shows 401 or 403. Identify the true response and originating layer first, then fix header emission on both success and error paths per policy.

Keycloak client Web Origins do not automatically configure CORS for arbitrary business APIs. The API or gateway serving resources still needs its own CORS configuration.

### 9.3. Cookie- or form-based flows

Admin Console, Account Console, or browser-flow requests can depend on session cookies, origins, and action state. A 403 here is not necessarily solved by a new bearer token.

Inspect expired sessions, whether cookies are sent properly, URL/scheme, origin, and form state per flow. Never disable CSRF or origin checks just to make a browser action work. With SAML, also inspect callback requests and assertion-verifying logs rather than guessing from UI error strings.

## 10. Three typical investigation cases

### Case A: 401 at API due to wrong token audience

User logs in via `portal-web`; the token has a valid signature yet is not intended for `orders-api`. The API logs audience validation failure and returns 401.

Resolution: determine audience per contract, inspect client scope/audience mapper and token request, then fetch a fresh access token. Completion evidence is the right token accepted by the API while tokens meant for other APIs remain rejected.

### Case B: 403 at API due to cross-tenant access

The API accepts the token and the user has order-read permission, yet the requested order belongs to another tenant. Policy logs record denial at resource-scope evaluation.

Resolution: if the request targeted the wrong resource, fix tenant/resource selection on the client. If policy/mapping is wrong, fix the exact business relationship. Never open read access across all tenants just to pass this test case.

### Case C: Outermost 403 caused by origin/proxy

After changing the login domain, some proxied requests to Keycloak return 403. The user has valid permissions and the token did not change.

Resolution: compare responses, origin-check logs, and hostname/proxy header configs. Prove the public URL is reconstructed accurately behind the proxy. After fixing, re-test requests from valid origins and unauthorized sources.

The three cases look similar at the UI level, yet the fixes lie in three different places: token issuance, resource authorization, and proxy configuration.

## 11. Testing to confirm the fix does not widen permissions

| Test case | What to prove |
| --- | --- |
| No token on protected API | Challenged for authentication per contract |
| Expired token or invalid signature | Rejected |
| Token with wrong issuer or audience | Cannot be used in place of target resource's token |
| Valid token lacking required role/scope | Cannot perform restricted operation |
| Valid token with sufficient permissions in right tenant | Completes expected business action |
| Same token against another tenant's resource | Still rejected per policy |
| Preflight from allowed origin | CORS works without dropping protection on real requests |
| Request from WAF/policy-blocked source | Preserves designed restrictions |
| Calling Admin API with scoped user/service account | Operates only within granted admin scope |

Verify both the error-originating component and the outermost response. A fix making the API emit the right challenge while a gateway still turns every error into 403 will continue confusing clients and observability.

Clients also need an appropriate response strategy. With expired tokens where refresh is permitted, refresh per designed flow and retry within bounds. With 403 due to missing permissions, repeatedly refreshing the same identity normally will not change the outcome. Never create infinite login loops or infinite retries, especially for state-mutating operations.

## 12. Root-cause reporting by component and decision

A useful report should follow this structure:

```text
Request: GET /orders/42 in test environment
Client observed: 401
Decision point: orders-api token validator
Evidence: same request ID, token reached API, audience mismatch
Root cause: required optional client scope was not requested during token issuance
Fix: updated portal-web scope request and obtained fresh token
Verification: authorized access succeeds; wrong-audience token remains rejected
```

This is a mock report template; record only proven facts. If the decision point has not been located yet, explicitly document the unobserved gap and next check instead of concluding "Keycloak permission bug."

When encountering 401 or 403, sequentially identify the request, endpoint, response-originating layer, credentials received by that layer, and denying condition. The target outcome is a verifiable root cause with a scoped fix that keeps unauthorized access denied.
