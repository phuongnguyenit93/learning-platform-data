# 401, WWW-Authenticate, and authentication challenges

A client sends a request to read a protected resource and receives:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

This is not merely a generic “access error” notice. **`401 Unauthorized`** indicates the request **lacks valid authentication credentials** for the requested resource. The **`WWW-Authenticate`** response header carries an *authentication challenge*—telling the client which **authentication scheme** can be used to supply credentials on a subsequent request.

Although the name `Unauthorized` sounds like it refers to *access permissions*, HTTP clearly distinguishes:

- **Authentication:** can the client prove an identity/principal with credentials accepted by the resource?
- **Authorization:** is the authenticated principal **permitted** to perform this method on the specific URI, object, and tenant?

A client that has not sent an access token may receive `401`; a client with a valid token that is not allowed to edit an order may receive **`403 Forbidden`**. Never collapse authentication, authorization, routing, caching, and connection failures into a single status code.

This lesson belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The goal is to understand the complete HTTP request–response journey—from URL, method, status code, headers, body, protocol versions, and connections; practice reading authentication challenges, distinguishing caching/redirects/content negotiation, client handling, and recognizing transport errors through gateways.

**Primary scope:** semantics of `401`, structure of `WWW-Authenticate`, how clients answer challenges with `Authorization`, Basic/Bearer/Digest cases, relationships with `403`/`407`, and security considerations.

Hostnames under the `example.test` domain, resource IDs, tokens, and illustrative credentials in this lesson **are not real systems or secrets**.

## 1. 401 is an HTTP response with specific semantics

**HTTP 401 Unauthorized** belongs to the **4xx Client Error** class. Under HTTP semantics (RFC 9110), it indicates that the request **has not been applied because it lacks valid authentication credentials for the target resource**.

The core requirement of the HTTP authentication framework: **a server generating a 401 response must send at least one challenge in the `WWW-Authenticate` field applicable to the target resource**.

### 1.1. An initial request without credentials

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="members", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401
}
```

Reading in sequence:

1. `GET /v1/profile` requests the profile representation.
2. The server requires authentication but sees no suitable credentials.
3. The server sends **`401`**, not `200 OK` with an error JSON payload.
4. `WWW-Authenticate: Basic ...` announces the Basic scheme and protection scope (*realm*).
5. `Content-Type: application/problem+json` describes the **error body**, without replacing the challenge.
6. The client must decide whether to collect credentials and issue **another request**; the 401 response does not automatically grant access.

In the example, `Cache-Control: no-store` is an **API policy choice** to limit storing sensitive responses; not every 401 response is required to include this directive.

### 1.2. 401 does not assert a wrong password

A 401 response can occur because:

- The request **lacks `Authorization`** even though the API requires an HTTP authentication mechanism.
- Credentials are wrong or unacceptable.
- The access token has expired or been revoked.
- The token has an invalid issuer, audience, intended purpose, or signature.
- The client supplied a scheme unsupported by the endpoint.
- A proxy/gateway rejected the credentials before the request reached the application.

Therefore, never assume “the user entered the wrong password” before determining **which credentials were sent and who generated the response**.

### 1.3. 401 does not automatically start a login flow

`401` and challenges tell an HTTP client **which authentication mechanism to use**. They do not themselves create usernames/passwords, access tokens, or login sessions. Subsequent actions depend on the client:

- A browser may display an HTTP Basic prompt if browser policy permits.
- An SDK holding an access token may obtain a new token via a permitted flow, then send a new request.
- An application client may show a “login required” state without retrying.
- A service-to-service client may record an identity configuration error and stop retrying.

**Not every 401 request should be retried.** Retries require new/valid credentials and must respect retry limits and side-effect policies.

## 2. WWW-Authenticate is a response header containing challenges

`WWW-Authenticate` is an HTTP **response** field, not a request header clients use to send tokens. It consists of **one or more challenges** under the HTTP authentication framework.

```text
Client --> Server:
    GET /resource
    [optionally Authorization: <scheme> <credentials>]

Server --> Client:
    HTTP status: 401
    WWW-Authenticate: <scheme> <challenge-parameters>
    [optionally Content-Type + response body]
```

### 2.1. General syntax under the HTTP authentication framework

A simplified excerpt of the ABNF grammar in RFC 9110:

```abnf
WWW-Authenticate = #challenge
challenge        = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
Authorization    = credentials
credentials      = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

Concept explanations:

| Component | Meaning | Example |
|---|---|---|
| **auth-scheme** | Name of the authentication mechanism | `Basic`, `Bearer`, `Digest` |
| **token68** | Grammar representation of a single credentials/challenge token string | Basic Base64 credential |
| **auth-param** | Name/value parameter, token or quoted string | `realm="orders"`, `error="invalid_token"` |
| **challenge** | Authentication offer pairing scheme and its parameters | `Bearer realm="orders"` |
| **credentials** | Data presented by the client per the scheme | `Bearer <ACCESS_TOKEN>` |
| **#challenge** | List of one or more challenges per HTTP list syntax | Multiple Basic/Bearer options |

Crucially, the part after auth-scheme **does not mean the same thing across all schemes**. `Basic` uses credentials representing `user-id:password`; `Bearer` uses an access token; `Digest` uses challenge and specific parameters to compute a response.

The **authentication scheme name is case-insensitive** under the HTTP framework; HTTP header names are also case-insensitive. However, **token/credential values must be preserved exactly** per contract; do not arbitrarily change case, strip characters, or truncate strings.

### 2.2. What is a Realm?

Example:

```http
WWW-Authenticate: Basic realm="reports"
```

`realm` is a parameter identifying the **protection space**—the scope within which a user agent can apply credentials under the corresponding scheme.

Distinguish clearly:

- `realm="reports"` is **not a role** `REPORT_ADMIN`.
- `realm="reports"` **does not grant permission** `reports:read`.
- Sharing a realm does not mean a client may send the same credentials to every hostname.
- Realm is part of the HTTP challenge mechanism; it **does not replace per-resource authorization**.

With application tokens, permissions also depend on scope, audience, issuer, subject, tenant, and resource server policies; realm captures none of those.

### 2.3. A challenge can be sent before the client knows how to authenticate

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Protected Origin
    C->>S: GET /v1/reports/42, no credentials
    S-->>C: 401 + WWW-Authenticate: Basic realm="reports"
    Note over C: Pick supported scheme and prepare credentials
    C->>S: GET /v1/reports/42 + Authorization: Basic ...
    Note over S: Verify credentials and permissions on report 42
    S-->>C: 200, 403, 404, or appropriate response
```

Each request arrow represents an **independent HTTP request**. The second turn is not a continuation of the 401 response body; the client must finish/release the first response before reusing the connection/stream per library contract.

### 2.4. Can Authorization be sent on the first turn?

Yes. A client that knows the API contract and holds an access token for that API can send it preemptively:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

This does not violate the HTTP authentication framework. The server checks the credential; if invalid/expired, it may return `401` with a suitable challenge. Clients are not forced to “wait for 401” before every call.

However, **preemptively sending credentials** requires targeting the right **scheme, origin, audience, TLS transport, and resource**, avoiding sending secrets to the wrong service.

## 3. Multiple challenges: the client selects, never sends all

A protected resource may support multiple schemes:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Length: 0

```

Another implementation might represent the same idea as a **list of challenges** in a single header field per HTTP syntax. The client selects one scheme it supports and is allowed to use according to the application's security policy.

### 3.1. Do not treat commas naively

The tricky part of the grammar:

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Token expired"
```

The commas in the example **separate auth-params of a single Bearer challenge**, not three distinct challenges. In other syntax instances, commas also separate different challenges. Quoted-strings may also contain characters and escaping per HTTP rules.

Therefore, **do not use `split(",")` to split challenges/params**. Use a standards-compliant HTTP authentication parser or scheme library, especially when handling multiple challenges.

### 3.2. Unsupported schemes

A server may issue a challenge for a scheme the client does not support. The client can:

1. Select another challenge that is supported and policy-compliant.
2. Ask the user/configuration to supply the corresponding mechanism.
3. Report an understandable authentication error.

It **must not** automatically convert a Bearer token into Basic credentials or inject passwords into arbitrary headers on a whim. If the server supports only a weak scheme failing security policy, the client should reject rather than downgrade security.

### 3.3. Do not send multiple conflicting Authorization headers

A normal request should carry **one set of credentials for the chosen scheme**:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Never send two `Authorization` lines for Basic and Bearer in the same request hoping the server picks the right one. `Authorization` is not a list field for combining arbitrary credentials; duplicate/ambiguous requests must be safely handled by the server.

### 3.4. Can WWW-Authenticate appear outside 401?

Yes. HTTP allows sending `WWW-Authenticate` in other responses where appropriate to indicate that supplying credentials could affect future responses; for example, the Bearer scheme can pair `WWW-Authenticate` with `403` and `insufficient_scope`.

However, **`401` is the case where a challenge is mandatory**. Never assume “presence of WWW-Authenticate” guarantees the status is 401; read the **actual received status first**, then interpret the challenge in context.

## 4. Basic challenge: requesting user-id and password

**HTTP Basic** is described in RFC 7617. A server can challenge with:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

A Basic-capable client joins `user-id:password`, converts it into a byte sequence per encoding rules, and encodes it in **Base64**:

```text
user-id       = demo
password      = pass123
user-pass     = demo:pass123
Base64        = ZGVtbzpwYXNzMTIz
```

Then sends:

```http
GET /v1/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

**Base64 does not encrypt secrets.** Anyone reading the header can decode `ZGVtbzpwYXNzMTIz` back to `demo:pass123`. **HTTPS/TLS with proper hostname/certificate verification** is required; never allow sending Basic credentials over plaintext HTTP in real environments.

### 4.1. Meaning of charset

The `charset="UTF-8"` challenge parameter in Basic indicates that the server accepts RFC 7617 UTF-8 encoding rules, including Unicode normalization (NFC) where applicable. It is **not** a parameter clients normally append to `Authorization: Basic ...`.

With ASCII example `demo:pass123`, Base64 is straightforward to verify. With accented usernames/passwords, parties must agree on encoding per the challenge and Basic rules; never strip diacritics to coerce into ASCII.

### 4.2. Splitting the colon properly

In the Basic string `user-id:password`, the first `:` separates the two parts. User-id must not contain colons; password may.

```text
user-id = demo
password = p:a:ss
user-pass = demo:p:a:ss

When decoded: user-id = demo, password = p:a:ss
```

Do not split on **every colon** and accidentally lose part of the password.

### 4.3. Valid Basic does not guarantee permission

Even when the server confirms `demo:pass123` is valid, that principal may still **not be permitted** to access report 42 due to missing permissions or a different tenant. In that scenario, `403 Forbidden` or `404` per concealment policy is more appropriate than `401`.

## 5. Bearer challenge: missing, invalid, or under-scoped token

**OAuth 2.0 Bearer Token Usage (RFC 6750)** specifies how Bearer access tokens are used to access protected resources and defines error parameters in `WWW-Authenticate`.

### 5.1. No Bearer token sent

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

The resource server informs the client it needs credentials under the Bearer scheme. When **no authentication information is present at all**, the server normally **does not add detailed error codes** like `invalid_token` because no token was supplied to inspect.

### 5.2. Invalid or expired token: invalid_token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401
}
```

The `error="invalid_token"` value in the challenge indicates a token was sent yet **not accepted by the resource server**, e.g., expired, wrong audience/issuer, revoked, or malformed/invalid signature per contract.

**Do not conflate**:

- `WWW-Authenticate`: header describing the authentication scheme and Bearer error per RFC 6750.
- `application/problem+json`: body describing the problem per RFC 9457.
- `HTTP/1.1 401` or `:status: 401`: actual response status code.

Clients must rely on **status + headers**; never assume every `401` has a JSON body, or that every gateway returns Problem Details.

### 5.3. Valid token but lacking scope: insufficient_scope

Client calls:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CHI_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Deliver in the afternoon"}
```

The API requires `orders:write` permission and may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Insufficient permission",
  "status": 403
}
```

Meaning:

- **`403`:** request denied permission, not an error demanding password re-entry at all costs.
- **`insufficient_scope`:** under the Bearer scheme, the token's scope is insufficient.
- **`scope="orders:write"`:** describes the required permission scope per contract, not a global HTTP default scope.

Servers may limit details disclosed in challenges to avoid leaking sensitive permission info to untrusted parties. **Do not infinitely retry with the same under-scoped token**.

### 5.4. Malformed Bearer usage: invalid_request

A request containing an invalidly structured Bearer token or simultaneously supplying credentials via multiple methods can trigger `invalid_request`. Under RFC 6750, `400 Bad Request` is the recommended status for this case:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Content-Length: 0

```

Do not mask all Authorization parsing errors as `invalid_token`, or use `403 insufficient_scope` to describe an unverified token.

### 5.5. Bearer does not mean JWT

A Bearer access token may be:

- An **opaque token**, checked via a state store or introspection.
- A **JWT access token**, requiring verification of signature/algorithm, issuer, audience, expiry, token purpose, and policy.
- Additionally bound to proof of key/certificate possession under an appropriate protocol, if deployed.

Never decode a JWT payload and treat claims like `role=admin` as trusted without verifying the token. Also never use an **OpenID Connect ID token** in place of an access token to call a resource API when audience and token purpose do not match.

## 6. Digest challenge: illustrating multiple auth-params

**Digest authentication (RFC 7616)** demonstrates that challenges are not always a simple “scheme name + single token.”

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Digest realm="reports", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
Cache-Control: no-store
Content-Length: 0

```

A response request can carry parameters following Digest rules:

```http
GET /v1/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Digest username="demo", realm="reports", nonce="<SERVER_NONCE>", uri="/v1/reports/42", algorithm=SHA-256, response="<CALCULATED_DIGEST>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"

```

Values inside `<...>` are solely **placeholders**, not valid Digest credentials. `response` must be accurately computed from the algorithm, nonce, request, and related parameters; copying the HTTP snippet does not create a real login.

**Why study Digest here?** To see that `WWW-Authenticate` can contain `realm`, `nonce`, `algorithm`, and `qop`; the client must use a **scheme-specific implementation**. Never build a parser splitting on every comma or a single “Base64-decode all credentials” function.

Never treat Digest as a reason to omit TLS: systems still face configuration, replay, proxy, logging, and application data risks. Use HTTPS with a supported and maintained authentication method.

## 7. Distinguishing 401, 403, 404, 407, and other errors

A pragmatic decision table:

| What the server knows about the request | Suggested status | Characteristic header | Typical reasonable next step |
|---|---|---|---|
| Endpoint requires auth, **missing credential** | **`401 Unauthorized`** | **`WWW-Authenticate`** | Obtain valid credentials per challenge |
| Credential sent, **but invalid** | **`401 Unauthorized`** | Corresponding challenge; Bearer may use `invalid_token` | Check valid reason; do not retry infinitely |
| Valid credential, **lacks permission** for action | **`403 Forbidden`** | Bearer may use `insufficient_scope` | Request permission via allowed flow or stop |
| Resource **does not exist**, or server must **conceal** forbidden resource | **`404 Not Found`** | Challenge not required | Do not disclose out-of-scope resources |
| **Forward proxy** demands proxy authentication | **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | Configure proxy credentials; do not send origin credentials |
| Malformed request, improper Bearer usage | May be **`400 Bad Request`** | Bearer `invalid_request` when applicable | Fix request/credential delivery |
| Request exceeds rate limit | **`429 Too Many Requests`** | `Retry-After` if present | Wait/backoff per policy |
| Gateway failed communicating with upstream | **`502`/`504`** | Gateway-dependent | Diagnose upstream hop; do not assume wrong token |
| DNS/TLS/timeout before response | **No HTTP status** | No HTTP headers to read | Handle transport error separately |

### 7.1. 401 means lacking valid credentials, not lacking resource ownership

An API needs to **identify a valid principal** before permitting reading an order. When the client sends no token, returning `401 + WWW-Authenticate` is proper rather than guessing order ownership.

Once the principal is authenticated, policy evaluates:

```text
subject = alice
action  = orders:read
object  = order 812, tenant shop-b
context = token audience/orders-api, account state, timestamp

Policy result: DENY
HTTP response: 403 or 404 if concealment needed
```

**Having valid credentials does not grant permissions across all objects.** If an API verifies only the Bearer token while skipping owner/tenant checks, it risks **Broken Object Level Authorization (BOLA/IDOR)**.

### 7.2. 403 does not demand re-authentication at all costs

A server that **understands** a request yet refuses to authorize it may return `403`. If the token is valid yet lacks scope, resending the **same token** creates no new permissions.

Occasionally a server uses `403` for policies independent of whether the caller authenticated. Thus **there is no absolute rule that “403 only appears when authentication succeeds.”** Yet for challenge–response protected APIs, the practical distinction is typically:

- **Missing/invalid credential → 401.**
- **Acceptable credential lacking permission → 403 or masked 404.**

### 7.3. 404 can be a non-disclosure policy

When a cross-tenant record may exist, servers sometimes choose `404 Not Found` to avoid disclosing it:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

This is **intentional security behavior**, not an excuse to skip authorization or return records outside the caller's permissions. Error messages and side channels must remain consistent to limit information leakage.

### 7.4. 407 is a proxy challenge, not an origin challenge

A forward proxy may return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

Distinguish the two header pairs:

| Party requiring auth | Request credential | Response challenge |
|---|---|---|
| Origin/resource server | `Authorization` | `WWW-Authenticate` |
| Forward proxy | `Proxy-Authorization` | `Proxy-Authenticate` |

A proxy-issued `407` does not prove the origin API rejected the user. Never send user passwords or origin API Bearer tokens under `Proxy-Authorization` simply to clear a 407.

### 7.5. Redirecting to a login page is not always equivalent to 401

A website built for **browser navigation** might send unauthenticated users to a login page with `302 Found` and `Location: /login` per web design. Yet if an API returns `302` to an HTML page and an SDK auto-follows it, the application could receive **`200 OK` with login HTML**, even though it expected JSON.

When designing APIs for SDKs:

- Prefer **clear authentication statuses** (typically 401 with challenge under HTTP auth).
- Never return `200 OK` with `{"error":"unauthorized"}` instead of HTTP 401 just to be “easy to parse.”
- If redirects occur, clients must know whether they are following them and **must not forward credentials to untrusted origins**.
- Inspect the `Content-Type` of the final response; never assume 2xx means valid JSON.

## 8. Challenges and client responsibilities: who does what?

A secure client cycle can be split into tasks:

```mermaid
flowchart TD
    A["Client receives HTTP response"] --> B{"Valid HTTP status present?"}
    B -- "No" --> T["Handle transport/TLS/timeout"]
    B -- "Yes" --> C{"HTTP status?"}
    C -- "401" --> D["Read WWW-Authenticate"]
    D --> E{"Supported scheme and valid new credential available?"}
    E -- "No" --> F["Report authentication required / stop"]
    E -- "Yes" --> G["Verify host/scheme/audience, retry count"]
    G --> H["Send new request with scheme-matched Authorization"]
    C -- "403" --> I["Insufficient permission / policy denied; no blind retry"]
    C -- "407" --> J["Authenticate with proxy per Proxy-Authenticate"]
    C -- "3xx" --> K["Evaluate Location, method, credential forwarding"]
    C -- "Other" --> L["Handle status/body per contract"]
```

### 8.1. 401 does not “halt” an already-sent request; it is its outcome

If a client sends `POST /v1/payments` and receives HTTP 401, it has received an **HTTP outcome** for that request. To try again with new credentials, it must **issue a new request**, replaying method/body if the endpoint permits.

Never enable infinite retries. For requests with **side effects**, inspect the contract for idempotency and body replayability; with timeouts/504 after sending, the server may have executed the action even though the client received no response.

### 8.2. Can access tokens be auto-refreshed after 401?

Yes, **if the system provides an allowed token-issuance flow** and the client is permitted to use it. For example, an OAuth client holding a refresh token (when issued by the flow) can call the **authorization server/token endpoint**—never send a refresh token directly to the resource API.

Enforce limits:

- **Retry condition:** typically only when there are signs the credential needs replacement, not for every 401.
- **Retry count:** maximum of one or a very small number of re-fetch/retry attempts per policy.
- **Concurrency:** prevent hundreds of requests refreshing a token simultaneously, causing a “refresh storm.”
- **Target:** the new token must carry the audience/scope matching the resource.
- **Security:** never log tokens, never forward to other hosts.
- **Side effects:** replay requests only when the API contract supports it and the body can be safely reused.

A gateway-generated 401 might carry HTML/Problem Details different from the app. Never rely solely on body text like “Unauthorized” to trigger refresh; prioritize status, challenge, and contract.

### 8.3. Every branch must release the response body

An HTTP 401 response may have a JSON, HTML, or empty body. If a client uses streaming body handlers, it must **drain or close/cancel the stream** per library contract **before discarding the response or retrying**.

Example bug:

```text
response = send(request)
if response.status == 401:
    return refreshAndRetry()    # forgot to release response body/connection
```

If the 401 branch triggers repeatedly, it can exhaust the connection pool even when authentication logic is correct. Use appropriate discarding handlers, bounded reads, or try-with-resources/close across every branch.

## 9. Securing challenges, credentials, and protection spaces

### 9.1. TLS is a vital prerequisite

Basic credentials are reversible Base64. Bearer tokens can also be used by anyone possessing them. Therefore:

- Send credentials only over **HTTPS/TLS** with proper certificate/hostname verification per policy.
- Never disable TLS verification to “ignore certificate errors.”
- Never write `Authorization`, `Proxy-Authorization`, cookies, or secrets into logs/CI artifacts/public traces.
- Never place access tokens/passwords in URL queries or fragments to pass between pages.
- Constrain permissions, audience, lifetime, and scope of credentials.

TLS protects the **encrypted connection hop**, not logs or internal downstreams after TLS terminates at a gateway.

### 9.2. Realm does not authorize sharing credentials across hosts

A client previously authenticated at `https://api.example.test` **must not** send the same credential to `https://other.example.test` just because both advertise `realm="orders"`. Origin scope, scheme, protection space, token audience, and trust boundaries must be checked per auth scheme and library.

An attacker can stand up another service that also returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="orders"
Content-Length: 0

```

This challenge **does not prove** that service is authorized to receive the main API's credentials. Never auto-fill passwords/tokens for every challenge sharing a realm name.

### 9.3. Do not trust caller-supplied identity headers

A reverse proxy or API gateway can verify a token and attach internal metadata like `X-Authenticated-User`. Yet if a client directly sends:

```http
X-Authenticated-User: admin
```

that is **no proof of authentication**. The gateway must strip/overwrite external values, and the origin must trust headers only from a protected, authenticated connection/intermediary; both gateway and origin must enforce required permissions.

### 9.4. Limit sensitive details in error messages

Error responses should not expose:

```json
{
  "token": "<ACCESS_TOKEN>",
  "secretKey": "<SIGNING_KEY>",
  "detail": "User alice exists; password hash mismatched"
}
```

Supply enough info for the client to act without revealing secrets:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Request IDs/trace IDs aid investigation inside access-controlled systems; **never print raw tokens as IDs**.

### 9.5. Browser challenges and unintended prompt risks

Some browsers include built-in HTTP Basic authentication UI, and a `401 + WWW-Authenticate: Basic` response can trigger a browser prompt or credential storage. This is **user-agent behavior**, not a standard modal defined by HTTP itself.

In modern apps:

- Do not arbitrarily emit Basic challenges merely to trigger a “re-login” message inside an SPA.
- Design web login flows around the chosen identity/session mechanism, separating navigation requests from API fetches.
- If an API does not support Basic, do not emit Basic challenges that mislead clients into sending passwords.
- Never auto-send credentials to other origins or loop prompts endlessly when the server repeatedly returns 401.

## 10. 401 across proxies, gateways, CDNs, and HTTP caches

Status `401` does not identify **which component generated the response**:

```text
Browser / SDK
    |
    v
CDN / WAF / API Gateway
    |-- Can return 401/403 before origin receives request
    |
    v
Origin Application
    |-- Can return 401 when credentials are invalid
    |-- Can return 403/404 when lacking resource permission
    v
Database / Policy engine
```

A gateway might handle token validation at the edge while the origin handles object-level authorization. If no request appears in origin logs yet the client received `401`, search gateway request IDs/traces instead of blaming a Java bug for an unreached endpoint.

### 10.1. Is caching 401 safe?

Do not assume all 401 responses are publicly cacheable or forever uncacheable by default. HTTP caching governs statuses, freshness, directives, and **requests containing Authorization**. Private data risks leaking if a shared cache serves the wrong principal.

An API might choose:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`no-store` is an appropriate directive protecting content/metadata when caching the response is undesirable. Never assume `Vary: Authorization` alone makes any shared cache safe.

If a cache serves a stale `401` after the client begins sending a valid token, investigate **cache keys, Authorization header forwarding, freshness/revalidation, gateway policies, and error caching** rather than inspecting only the origin app.

### 10.2. Authorization and 304 Not Modified

When a client sends a conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

the resource server must still enforce authentication/authorization and caching rules. **`304 Not Modified` carries no new body and is not proof of granted permission**. ETags must never bypass order permission checks or allow reusing another user's data.

### 10.3. Redirects before or after a challenge

```http
HTTP/1.1 302 Found
Location: https://login.example.test/start
Content-Length: 0

```

A redirect is a **separate 3xx response**, not a 401. The client must decide whether to follow it, accounting for method, body, and **credentials on the subsequent request**. A Bearer SDK must not take an access token meant for `api.example.test` and send it to `login.example.test` merely because Location pointed there.

Chains of redirects ending in 401 can hide intermediate steps if auto-follow is enabled; diagnosing requires inspecting **each hop** and its headers/status.

### 10.4. Content negotiation for error responses

A request sending:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

does not compel the server to return a **success JSON payload**. If unauthenticated, status 401 remains 401. The server may supply `application/problem+json`, HTML, plain text, or no body per contract, while `WWW-Authenticate` retains its challenge role.

**`Accept` and `Accept-Language` only negotiate representations**; they grant no scopes/permissions. With `Vary` and error response caching, maintain proper variants and cache policies. Clients must read the actual received `Content-Type` before parsing bodies, rather than parsing every 401 as JSON.

## 11. HTTP/1.1, HTTP/2, HTTP/3, and transport errors

`401` and `WWW-Authenticate` preserve **the same HTTP semantics** across versions, though wire formats differ:

| Aspect | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Status code | Status line: `HTTP/1.1 401 Unauthorized` | Pseudo-header `:status: 401` |
| Challenge | `WWW-Authenticate` header | `www-authenticate` header field in header block |
| Resent credentials | `Authorization` | `authorization` with same semantics |
| Message framing | Content-Length/chunked/close as applicable | Stream ends via frames/QUIC; no HTTP/1.1 chunking |
| Response cleanup | Read/close body to avoid holding connection | Read/cancel stream properly without stalling flow control |

HTTP/2/3 omits HTTP/1.1 reason phrases on the wire. Seeing only the string `Unauthorized` in logs is insufficient; identify the actual status code.

### 11.1. HTTP 401 differs from DNS/TLS errors

If a client receives:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

at least the responding hop delivered an **HTTP message**. By contrast, if the client hits:

- DNS lookup failure.
- TLS certificate/hostname verification failure.
- Connection reset before headers.
- Connect timeout.
- Stream reset before a status arrives.

then **no HTTP response may have been received**. Never map those exceptions to status 401, 403, or 500.

### 11.2. Returning 200 with a truncated body is not full authentication success

A `200 OK` response may have an incomplete body when the connection drops. Distinguish:

1. **HTTP status:** the server emitted `200`.
2. **Body completion:** was the full content received per framing?
3. **Business outcome:** did the API complete the operation properly?

Likewise, receiving `401` and leaving a streaming body unclosed can stall the connection pool on retry. Handling bodies/I/O errors properly is part of the HTTP lifecycle, **not unique to authentication**.

## 12. Java 11+: reading status and challenges with HttpClient

Example using `java.net.http.HttpClient` to **observe a 401 response** and try a request with a pre-issued token targeting the **exact destination API**. The program **does not select schemes via string parsing**, does not auto-follow redirects, and does not log access tokens. The token step runs only because the contract assumes the target API accepts Bearer.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class InspectAuthenticationChallenge {
    private static final URI API =
            URI.create("https://api.example.test/v1/orders/812");

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        try {
            // Step 1: request without Authorization.
            HttpRequest firstRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            HttpResponse<Void> first = client.send(
                    firstRequest, HttpResponse.BodyHandlers.discarding());

            System.out.println("First HTTP status: " + first.statusCode());
            if (first.statusCode() == 401) {
                List<String> challenges = first.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("WWW-Authenticate values: " + challenges);
                // To genuinely handle multiple challenges:
                // use an HTTP authentication parser / scheme library.
            } else {
                System.out.println("No 401 challenge on first turn.");
            }

            // Step 2: separate illustration, only when the API contract
            // confirms Bearer tokens are accepted for this origin.
            String token = System.getenv("ACCESS_TOKEN");
            if (token == null || token.isBlank()) {
                System.out.println("No ACCESS_TOKEN; stopping after first turn.");
                return;
            }

            HttpRequest authenticated = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Authorization", "Bearer " + token)
                    .header("Accept", "application/json, application/problem+json")
                    .GET()
                    .build();

            HttpResponse<Void> second = client.send(
                    authenticated, HttpResponse.BodyHandlers.discarding());

            int status = second.statusCode();
            System.out.println("Authenticated HTTP status: " + status);
            if (status == 401) {
                System.out.println("Token rejected by API.");
                System.out.println("Challenge: "
                        + second.headers().allValues("WWW-Authenticate"));
            } else if (status == 403) {
                System.out.println("Request lacks appropriate authorization.");
            } else if (status == 404) {
                System.out.println("Resource missing or masked.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Redirect present; check Location first.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; does not prove unlimited access.");
            } else {
                System.out.println("Handle other status per API contract.");
            }
        } catch (IOException e) {
            System.err.println("Network/body error; status uncertain: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
    }
}
```

Explanation:

1. `BodyHandlers.discarding()` consumes content and drops the body; sufficient when only status/headers are needed. Avoid for huge response bodies or infinite streams if early cancellation is desired.
2. `HttpClient.send()` **does not throw an exception just because status is 401**; the program must check `statusCode()`.
3. `first.headers().allValues("WWW-Authenticate")` returns a list of field values; **do not naively split complex challenges**. Compliant parsers must handle lists of challenges and auth-params.
4. `Redirect.NEVER` ensures the code can inspect 3xx/Location statuses rather than blindly resending credentials to unverified URLs.
5. Step two is an **example of a client already holding a token**, not advice to “send a Bearer token after every 401.” Never send this API's token to an untrusted realm/host.
6. If `401` repeats, stop/cap retries; verify issuer, audience, expiry, and token status via authorized mechanisms.
7. The snippet prints no Authorization headers, tokens, or personal response bodies. Environment variables illustrate token supply only and do not replace proper production secret management.

### 12.1. Reading error bodies when Problem Details is needed

If the API contract uses `application/problem+json`, `BodyHandlers.ofString()` can be used **for small responses**, then verify:

- HTTP status before parsing.
- Actual received `Content-Type`, never assuming request `Accept` guarantees it.
- Valid JSON syntax and `type`, `title`, `status`, `detail`, `instance` members as applicable.
- Stable extension members defined by the API contract.
- Body size limits and sensitive data exclusions.

With streaming responses, perform bounded reads and **close/cancel or consume** bodies in error branches. Never force the app to parse gateway HTML as JSON just because the status is 401.

## 13. Browsers and JavaScript: 401, CORS, preflight

A web app running at `https://app.example.test` may call an API at `https://api.example.test`. If JavaScript explicitly sends a cross-origin `Authorization` header, the browser sends a **CORS preflight** first:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

That request queries **cross-origin policy**, not a user Bearer-token request to read an order. Illustrative preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

After a matching preflight, the browser can send the **actual GET** with Authorization. That GET must still pass authentication and object-level authorization.

**Never require a Bearer token on an OPTIONS preflight and conclude the frontend has a wrong password when the browser reports a CORS error.** Design proper gateway CORS policies without leaving internal OPTIONS endpoints wide open.

### 13.1. JavaScript fetch does not reject on status 401

```javascript
async function getOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    // In cross-origin fetch, this header may be unreadable
    // unless the server exposes WWW-Authenticate via CORS.
    const challenge = response.headers.get("www-authenticate");
    console.log("Authentication needed; readable challenge present:",
                challenge !== null);
    throw new Error("Valid credentials required");
  }
  if (response.status === 403) {
    throw new Error("Permission denied for resource");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const mediaType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (mediaType !== "application/json") {
    throw new Error("Did not receive JSON per contract");
  }
  return await response.json();
}
```

With `fetch`, HTTP `401`/`403` normally resolves a `Response` rather than triggering a **Promise rejection**. Network errors, TLS errors, CORS policy blocks, or blocked redirects reject before JavaScript has a status to read.

### 13.2. Why can WWW-Authenticate be present in the response yet invisible to JavaScript?

In **cross-origin** fetch, browsers can let JavaScript read status/body if permitted by CORS, yet many response headers are **not exposed automatically**, including `WWW-Authenticate`. If policy allows, the API can add:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

Use only when compliant with CORS policy; never expose sensitive details in challenges. A gateway-generated `401` needs the **same proper CORS policy** if the frontend must inspect it. When using cookies/credentials mode, also satisfy `Access-Control-Allow-Credentials` and exact-origin rules; never misuse wildcards.

**CORS is not authorization:** outside browsers, cURL and HTTP SDKs are not constrained by CORS for authorization. Authorization must still be enforced on the server.

### 13.3. Cookie login and WWW-Authenticate are distinct mechanisms

Web apps using session cookies can have dedicated login flows without `Authorization` Bearer/Basic. Requests carrying `Cookie: session=...` are authenticated by the server via a session store before enforcing permissions.

Because browsers automatically send cookies, write endpoints need **CSRF** defenses per policy. `SameSite` and `HttpOnly` mitigate different risk classes, yet neither replaces all CSRF controls or per-object permissions.

## 14. cURL practice: observing 401 and picking a scheme

The commands below use hypothetical `example.test` URIs. Run against test endpoints you are permitted to access; syntax is Unix shell.

```bash
# 1. No credentials sent: view status and challenges.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# 2. Bearer token taken from test environment variable.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# 3. Basic for an endpoint configured to support Basic.
#    curl can prompt for the password when only username is provided.
curl --http1.1 --basic --user demo -i \
  https://api.example.test/v1/reports/42

# 4. True HEAD: status/headers, no response body.
curl --http1.1 -I \
  https://api.example.test/v1/orders/812

# 5. Show status only, discard content body on Unix.
curl --http1.1 -sS \
  -o /dev/null \
  -w 'status=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# 6. Observe redirect without auto-following to an unfamiliar host.
curl --http1.1 -i \
  https://api.example.test/old-resource
```

### 14.1. Debugging notes

- `-i` prints response headers and body; sensitive if the response carries private data.
- `-I` sends the **HEAD** method, not a GET that discards JSON. HEAD has no response body.
- `-o /dev/null` still receives content and discards it; not equivalent to HEAD. On Windows `-o NUL` can be used when appropriate.
- `curl -v` or traces can print `Authorization`, `Cookie`, tokens, proxy credentials, or private URLs. **Never share unsanitized logs**.
- Never use `curl -k`/`--insecure` to skip certificate verification when sending credentials.
- Never place real passwords directly inside shell commands saved to history, even with `-u`.
- Never add `-L` to follow redirects while carrying sensitive credentials unless you understand forwarding scope and client policy.
- `$ACCESS_TOKEN` and `\` line continuations follow Unix shell syntax; PowerShell uses different syntax.

### 14.2. Checklist for logging an anomalous response

A useful diagnostic record should include:

1. **Method, URL, and timestamp** with any secret-bearing query params removed.
2. **HTTP version**, status, key response headers, especially `WWW-Authenticate` or `Proxy-Authenticate`.
3. **Who could have generated the 401**: origin, gateway, CDN/WAF, or proxy.
4. **Which credential scheme was sent**, without **recording the secret value**.
5. **Redirect hop count** and whether Location changes host/scheme.
6. **Complete body or stream error**; actual received media type.
7. **Request ID/trace ID** if available; correlate with access-controlled logs.
8. **Outcome of retrying with a valid token**—whether 401 transitions to 403 or 2xx.

Never paste an access token into a support ticket just so the recipient can “reproduce the bug.”

## 15. Server-side example: separating authentication and authorization boundaries

This is **framework-independent pseudocode**, illustrating how a resource server handles 401 and WWW-Authenticate without treating a valid token as unlimited permission:

```text
handle GET /v1/orders/{orderId}:
    if endpoint requires Bearer:
        authorization = getSingleAuthorizationHeader(request)

        if authorization missing:
            return 401
                WWW-Authenticate: Bearer realm="orders"

        if malformed authorization or unsupported scheme:
            return response according to HTTP/Bearer error contract

        token = parseBearerCredential(authorization)
        tokenState = verifier.verify(
            token,
            trustedIssuer = configuredIssuer,
            audience = "orders-api"
        )
        if not tokenState.valid:
            return 401
                WWW-Authenticate: Bearer realm="orders",
                    error="invalid_token"

        principal = tokenState.principal

        if not tokenState.scope.includes("orders:read"):
            return 403
                WWW-Authenticate: Bearer realm="orders",
                    error="insufficient_scope", scope="orders:read"

        order = repository.findWithinTenant(
            orderId, principal.tenantId
        )
        if order not visible:
            return 404         # per disclosure policy

        if not policy.canReadOrder(principal, order):
            return 403 or masked 404

        return 200 + serializeAllowedFields(order)
```

Real systems must also handle concurrency, revocation, disabled users, auditing, rate limits, all routes, field-level security, and re-authorizing when resource state changes. **Never trust** `X-User-ID`, `tenantId`, or roles in query parameters, bodies, or self-declared client headers.

### 15.1. Avoid user enumeration

When a server uses Basic to verify username/password, avoid overly granular differing messages:

```text
401 user-does-not-exist
401 password-is-wrong
```

If differing messages distinguish existing accounts, the system creates **username enumeration** risks. Use a uniform public message like “invalid credentials,” while recording detailed reasons in internal **secret-redacted** logs.

### 15.2. Combine rate limiting without replacing 401 with 429 everywhere

Repeated bad password attempts may warrant rate limiting, controlled lockouts, or anti-brute-force signals. `429 Too Many Requests` is the status for request limits, **not the definition of authentication failure**. Policy must separate:

- Invalid credential → appropriate authentication challenge.
- Client sending too many requests → rate-limit response per policy.
- Unauthorized action → 403/masked 404.

Do not expose remaining retry counts or overly specific internal details if doing so aids exploitation.

### 15.3. Designing tests for 401 responses

Testing only “no token returns 401” is not enough. A useful test suite covers:

| Case | What to verify |
|---|---|
| Missing Authorization | 401 with appropriate WWW-Authenticate |
| Unsupported Authorization scheme | Does not accept wrong-scheme credentials; responds per contract |
| Wrong/expired/wrong-audience token | 401, Bearer `invalid_token` when applicable |
| Valid token, missing scope | 403, Bearer `insufficient_scope` if advertised |
| Valid token, cross-tenant order | 403/masked 404 and **no data leaked** |
| Multiple challenges | HTTP client parses list accurately without mis-splitting auth-params |
| Headers with commas, quoted-strings | Parser does not pick the wrong challenge |
| 401 via gateway | Can inspect request ID, challenge, and Content-Type |
| Cross-origin redirect | Does not leak tokens/passwords |
| CORS fetch | OPTIONS preflight succeeds, actual GET still enforces permissions |
| Caching with Authorization | Does not serve stale/wrong responses across users |
| Large or truncated response body | Does not stall connections/streams or treat body as complete |

## 16. Scenario exercises

### A — 401 without credentials

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**Question:** Which header is the challenge? Has the server proven the user lacks permission to edit the order?

### B — 401 missing WWW-Authenticate

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
```

**Question:** What is wrong with respect to the HTTP authentication framework? Can a JSON body replace the challenge?

### C — Basic credential in Base64

```http
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
```

The client prepares `Authorization: Basic ZGVtbzpwYXNzMTIz`. **Question:** What does the Base64 value decode to? Does decoding prove the password is right? Why must TLS be used?

### D — Expired Bearer token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Question:** Should the client infinitely retry with the same token or execute a permitted new-token flow?

### E — Valid token lacking scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Question:** Is this a 401? Why won't resending the same token magically grant `orders:write`?

### F — Challenge with commas

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Token expired"
```

**Question:** How many Bearer challenges appear in the illustrative line? Why can't you split on every comma to find challenges?

### G — Proxy demanding authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

**Question:** Which request header carries proxy credentials? Should you send the Orders API access token to the proxy?

### H — Redirect after a Bearer request

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Question:** Should `Authorization: Bearer` for `api.example.test` automatically be resent to the new host?

### I — API gateway returns 401

```text
Client receives 401 + WWW-Authenticate: Bearer.
Origin application has no access log for that request.
Gateway has a token validation module.
```

**Question:** Who likely generated the 401? Where should you look for request ID/logs first?

### J — Blocked CORS preflight

```text
Browser sends OPTIONS preflight:
    Access-Control-Request-Headers: authorization
Gateway requires Bearer token on every OPTIONS and returns 401.
Frontend reports CORS error.
```

**Question:** Is preflight an authenticated GET request? At which layer should this be fixed?

### K — Request with valid token lacking object permission

```text
Alice has a valid token with scope orders:read.
GET /v1/orders/812 (Alice's) -> 200.
GET /v1/orders/913 (Bob's in another tenant) -> 200 with Bob's data.
```

**Question:** Did the authentication step or object-level authorization step fail?

### L — TLS error before HTTP headers

```text
Client receives a certificate verification failure while connecting.
No HTTP status line / :status received.
```

**Question:** Can you say the server returned 401? Should you disable TLS verification to test Bearer/Basic tokens?

### M — 401 response with HTML body

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="members"
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Authentication required</body></html>
```

**Question:** Should an HTTP client expecting Problem Details parse this body as JSON? What info must be read first?

### N — GET with ETag and Bearer

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

**Question:** If the ETag matches, can authorization be skipped to return `304` to any principal?

### Answers and explanations

1. **A:** `WWW-Authenticate: Bearer realm="orders"` is the challenge. Without a valid principal, nothing can be concluded about object permissions; authentication comes first.
2. **B:** `401` must include at least one appropriate `WWW-Authenticate` challenge. A JSON body cannot substitute for the mandatory header.
3. **C:** Decodes to `demo:pass123`. Base64 decoding does not verify passwords. TLS with proper server verification prevents exposing reversible strings in transit.
4. **D:** This is `invalid_token`; use only a permitted token-issuance/refresh mechanism if supported, with bounded retries. Do not keep sending the stale token.
5. **E:** This is a **`403`** response, which can carry Bearer `insufficient_scope`. Permissions do not increase simply by resending the same credential.
6. **F:** One Bearer challenge containing auth-params `realm`, `error`, and `error_description`. Naive comma splitting mistakes parameters for challenges.
7. **G:** Use `Proxy-Authorization` matching `Proxy-Authenticate`; do not arbitrarily send the Orders API origin access token to the proxy.
8. **H:** No. The new URI is a different origin; trust/redirect policies must be checked before sending credentials.
9. **I:** The gateway may have generated 401 before reaching the origin. Check gateway logs/traces/request IDs and its token validation policy.
10. **J:** Preflight queries CORS policy, not an authenticated GET. Check gateway CORS/preflight handling; the real GET still mandates AuthN/AuthZ.
11. **K:** Authentication and scope may be right, yet **object-level authorization/BOLA** failed, leading to cross-tenant data leakage.
12. **L:** No HTTP response exists, so it cannot be called HTTP 401. Never disable TLS verification; fix certificate/hostname/trust chain.
13. **M:** No. Read actual status and `Content-Type`, handling HTML or an appropriate fallback; `WWW-Authenticate` still conveys the challenge.
14. **N:** No. Caches/conditional GETs remain subject to authentication/authorization and cache rules. ETags are not proof of access permission.

## 17. Checklist when implementing or handling 401

1. **Identify the request properly:** method, URI, HTTP version, and which resources require authentication.
2. **Never equate authentication with authorization:** valid tokens/passwords do not permit every method, object, or tenant.
3. **Return 401 per framework:** include at least one `WWW-Authenticate` challenge fitting the target resource.
4. **Parse challenges by scheme:** Basic, Bearer, and Digest have different structures and response mechanics.
5. **Handle multiple challenges per grammar:** never split mechanically on every comma.
6. **Never mistake realm for role/scope:** realm only helps define the protection space.
7. **Distinguish 401/403/404/407:** missing credential, insufficient permission, concealed resource, proxy authentication.
8. **With Bearer:** distinguish `invalid_request`, `invalid_token`, and `insufficient_scope` accurately.
9. **With Basic:** Base64 is not encryption; use TLS and never store plaintext/Base64 passwords.
10. **Use tokens for their intended purpose:** access tokens are for APIs; never swap ID tokens or refresh tokens into Bearer headers.
11. **Verify tokens thoroughly:** issuer, audience, expiry, signature/introspection, revocation, and permissions per contract.
12. **Cap retries:** acquire new credentials only through permitted flows; prevent retry storms and duplicate side effects.
13. **Protect credentials:** never log tokens/passwords, never put them in URLs, never disable TLS verification.
14. **Control redirects:** never auto-send credentials to new origins or downgrade HTTPS.
15. **Control gateways and caching:** identify which layer produced 401; never cache/serve wrong representations across principals.
16. **Browser/CORS:** preflight does not mean authentication succeeded; expose challenge headers if the frontend needs and is allowed to read them.
17. **Read actual received status and Content-Type:** error bodies can be JSON, HTML, or empty; Problem Details does not replace WWW-Authenticate.
18. **Clean up client resources:** consume/close 401 response bodies before discarding or retrying to avoid exhausting connection pools.
19. **Never map network failures to 401:** DNS, TLS, and timeouts can occur before any HTTP response exists.
20. **Test every branch:** missing token, invalid/expired token, missing scope, cross-tenant, Basic/Digest/proxy, redirects, caching, and CORS.

**Conclusion:** `401 Unauthorized` is the response indicating **the request lacks valid authentication credentials for the resource**, and `WWW-Authenticate` is the **mandatory challenge in a 401 response** telling the client which HTTP authentication mechanism applies. Clients can answer with `Authorization` under the matching scheme, yet supplying credentials **does not automatically grant permission**: servers must still enforce action, object, tenant, and context policies. Understanding `401`/`403`/`407`, multi-challenge syntax, Bearer/Basic/Digest, TLS protection, caching, redirects, and response lifecycles keeps HTTP request–response handling accurate without exposing credentials.
