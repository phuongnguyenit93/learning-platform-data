# Authorization and structure by authentication scheme

In an HTTP request, a client can send the `Authorization` field to present **authentication information** (*credentials*) intended for the target resource. Although sharing the same `Authorization` header name, its value **does not have a single fixed token format**. The leading part typically identifies the **authentication scheme**, followed by the credential portion formatted according to that scheme's rules:

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

or:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Both examples share the same header name, yet are interpreted completely differently. With `Basic`, the following part is Base64-encoded user-id and password data. With `Bearer`, the following part is an access token that the server must verify against the token-issuing system; **one must not assume that the token is always a JWT or a Base64 string that can simply be decoded and trusted**.

The topic **“Authorization and structure by authentication scheme”** belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The lesson focuses on HTTP syntax and semantics from request to response: URL, method, `Authorization` header, `WWW-Authenticate`, statuses `401`/`403`/`407`, how proxies and HTTP versions handle credentials, along with caching, redirects, content negotiation, and transport errors.

> **Key takeaway:** the `Authorization` header name indicates *where credentials are sent to the origin*; the **auth-scheme** determines *the mechanism by which credentials are constructed and verified*. Even when credentials are valid, the server must still evaluate **permissions for the specific action and resource**.

URIs under the `example.test` domain, tokens in `<...>`, and username/password pairs in this lesson are **illustrative data**, not credentials for real deployments.

## 1. Position of Authorization in HTTP request–response

Consider a protected resource:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <ACCESS_TOKEN>

```

Each field serves a distinct responsibility:

| Component | Question answered | Example |
|---|---|---|
| Method | What does the client want to do? | `GET`, `POST`, `PATCH` |
| Target URI | Which resource is targeted? | `/v1/orders/812` |
| `Accept` | Which representation does the client prefer? | `application/json` |
| **`Authorization`** | Under which scheme does the client present credentials? | `Bearer <ACCESS_TOKEN>` |
| HTTP response status | How did the server handle the request? | `200`, `401`, `403` |
| `WWW-Authenticate` in response | Which HTTP authentication challenge does the server advertise? | `Bearer realm="orders"` |
| Response body | Representation or error details (if any) | JSON, Problem Details, HTML... |

Upon receiving Authorization, the server **does not merely check whether the header exists**. It must know whether the scheme is supported, whether the credentials are valid, which resource/audience they are intended for, and whether the principal is allowed to perform the requested operation.

### 1.1. Why is the header named Authorization when it primarily carries credentials?

In the HTTP authentication framework, `Authorization` is a request field used to present credentials. It is **not** a field declaring “I have already been authorized” or “my role is admin.”

For example, a client might send a valid token that lacks sufficient scope or does not own order 812. In that case:

- **Authentication:** token is valid, establishing the principal.
- **Authorization:** principal lacks permission to read/edit the specific order.
- **HTTP response:** may be `403 Forbidden` or `404 Not Found` when resource concealment is needed.

Conversely, a client missing or sending invalid credentials to a protected resource is normally answered with `401 Unauthorized` accompanied by an appropriate challenge.

### 1.2. Authorization is a request header, not a response header

In a standard exchange:

```text
Client -> Origin:
    Authorization: <scheme> <credentials>

Origin -> Client:
    HTTP status: 200 / 401 / 403 / ...
    WWW-Authenticate: <challenge>     (when needed)
    Content-Type: ...                 (if body present)
```

Do not place `Authorization: Bearer ...` in a response to “return the token to the client” as a default HTTP authentication behavior. If a system issues an access token in a token endpoint response, it has its own contract and body; that **does not mean** an HTTP origin sends the Authorization request header back to the client.

## 2. General structure of Authorization by auth-scheme

In RFC 9110, the syntax form can be summarized as:

```abnf
Authorization = credentials
credentials   = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

This means:

1. **`auth-scheme`:** the mechanism name, e.g., `Basic`, `Bearer`, `Digest`.
2. **One or more spaces** if credential data follows.
3. **Credentials** in one of the forms specified by the scheme: a `token68`-style value or a list of `auth-param` items.

A client cannot arbitrarily choose one universal parsing method for every scheme. **The scheme precisely defines how the credential portion is constructed, verified, and interpreted**.

### 2.1. Comparing the two payload styles

**Conceptual illustration:** the following lines do not represent valid credentials for real use.

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
Authorization: Bearer <OPAQUE_TOKEN_OR_JWT>
Authorization: Digest username="demo", realm="api", nonce="<NONCE>", uri="/v1/orders/812", response="<DIGEST>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"
```

In practice, **each request uses the Authorization field according to the appropriate scheme**, rather than sending all three lines simultaneously. They are placed together solely to compare formats:

| Scheme | Typical form after scheme | Interpretation |
|---|---|---|
| `Basic` | `token68`-style Base64-encoded string | Encodes `user-id:password` information for transmission per Basic syntax |
| `Bearer` | A bearer token (RFC 6750 token syntax) | Proves access rights by presenting the token |
| `Digest` | Multiple parameters `username`, `nonce`, `response`, `qop`... | Challenge–response mechanism with a response value computed per Digest rules |

### 2.2. Casing of scheme names and credential values

The **authentication scheme name is case-insensitive** under the HTTP authentication framework. However, libraries and API documentation conventionally use standard casing like `Basic` and `Bearer` for readability.

The **token/credential portion is rule-governed data**, typically strictly case-sensitive. Do not lowercase the entire `Authorization` value, strip trailing `=` characters, URL-decode arbitrarily, or alter encodings outside scheme rules.

HTTP header names are also case-insensitive:

```text
Authorization: Bearer <TOKEN>
authorization: Bearer <TOKEN>
AUTHORIZATION: Bearer <TOKEN>
```

These are simply three HTTP-equivalent ways of writing the **field name**; they are not three headers to send simultaneously. In HTTP/2 and HTTP/3, header names are represented in lowercase at the protocol layer, while preserving HTTP Authorization semantics.

### 2.3. token68 and auth-param are not two names for the same token

`token68` is a restricted character form for credentials, containing letters/digits and certain symbols like `-`, `.`, `_`, `~`, `+`, `/`, and trailing `=` per syntax. **The name token68 does not mean the data is always Base64**.

Meanwhile, `auth-param` typically takes the form:

```text
parameter-name = parameter-value
realm="orders"
qop=auth
```

When a scheme uses multiple auth-params, the parser must respect quoted-string rules, escaping, commas, and the scheme's specific definition. **Do not split on the first space and assume everything remaining is a JWT**.

### 2.4. Do not send multiple conflicting Authorization fields

`Authorization` is **not an arbitrary list field** for combining unrelated credentials. If a client or intermediary layers emit duplicate headers or simultaneously send different schemes, the server may encounter ambiguity when interpreting them.

Client design should emit **one appropriate credential for the resource/challenge**. Servers should apply a clear policy for missing, duplicate, malformed values, or unsupported schemes, rather than randomly picking the “first token” or “last token.”

## 3. HTTP authentication challenge–response

Many HTTP authentication mechanisms start with a **challenge** sent by the server when a request lacks valid credentials:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Origin Server
    C->>S: GET /v1/orders/812 (no credentials)
    S-->>C: 401 Unauthorized + WWW-Authenticate: Bearer realm="orders"
    Note over C: Select supported scheme and obtain credential securely
    C->>S: GET /v1/orders/812 + Authorization: Bearer token
    Note over S: Verify token, check permissions on order 812
    S-->>C: 200 OK or 403/404 per policy
```

Each GET turn in the diagram is a separate HTTP request. Receiving an initial `401` does not mean a transport failure, and sending a token on the second turn **does not guarantee** an eventual `200`: the server still has to check permissions.

### 3.1. WWW-Authenticate has a different structure from Authorization

The **`WWW-Authenticate`** field appears in responses and can contain **one or more challenges**. Summarized syntax:

```abnf
WWW-Authenticate = #challenge
challenge        = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Cache-Control: no-store
Content-Length: 0

```

This reads as: the server supports a `Basic` challenge in the protection space with `realm="reports"` and advertises charset representation rules for Basic. **The client does not copy the challenge string verbatim into Authorization**. It must **construct credentials per the scheme**, such as properly encoding `user-id:password`.

### 3.2. Multiple challenges in a single response

A server may offer more than one option:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Length: 0

```

The client selects one scheme **it supports and is permitted to use**, rather than sending both Basic and Bearer. Because `WWW-Authenticate` can appear multiple times or contain a list of challenges, naively splitting strings on commas is **syntactically unsafe**: commas also appear between auth-params.

Use only a trusted HTTP authentication parser or scheme-compliant implementation; do not use a pattern that treats “every comma as a new challenge.”

### 3.3. Realm is not a role

`realm="reports"` or `realm="orders"` helps identify the protection scope under the HTTP authentication mechanism. It **does not** prove the principal holds a role named `reports`/`orders`, grants no permissions, and does not replace tenant/owner checks.

### 3.4. Authorization can be sent on the very first request

In modern APIs, a client often already holds an access token and can send:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

without waiting for a `401`. This is **preemptive authentication** according to the contract. Correctness does not depend on having seen a challenge beforehand, though the server must still verify the credential and resource.

## 4. Basic: Base64-encoded user-id:password Authorization

HTTP Basic authentication is specified in **RFC 7617**. The client concatenates:

```text
user-id ":" password
```

Then converts the string to octets per the scheme's encoding rules and Base64-encodes it:

```text
user-id:    demo
password:   pass123
combined:   demo:pass123
Base64:     ZGVtbzpwYXNzMTIz
```

Illustrative request:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

By recognizing the `Basic` scheme, the server can Base64-decode according to Basic rules, split user-id/password at the first colon, and authenticate them via the configured identity system. **Base64 decoding itself is not password verification**.

### 4.1. Base64 is not security encryption

Anyone holding the Base64 value can decode it to recover the original information. Do not use Basic over connections without proper TLS. Avoid logging the header and avoid using overly privileged accounts or real passwords in public exercises.

Example:

```text
Basic ZGVtbzpwYXNzMTIz
          |
          +-- Base64 decode --> demo:pass123
```

This is a training example with dummy credentials, **not a recommendation to store passwords in Base64**. Servers must store password verification data using proper password hashing techniques; never store plaintext or use Base64 as hashing.

### 4.2. Colon position and charset issues

In Basic, the `:` character separates user-id and password. Hence, user-id cannot contain a colon under this representation; password may contain colons. Do not split the string on **every** colon and drop part of the password.

For non-ASCII characters, encoding can cause discrepancies between client and server. Basic provides the `charset="UTF-8"` challenge parameter per RFC 7617 rules; do not assume all Basic credentials use UTF-8 in legacy environments if the server has not advertised it. In this lesson, `demo:pass123` uses ASCII only to avoid ambiguity.

### 4.3. 401 when Basic credentials are invalid

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

The server should return a generic public message without disclosing which usernames exist or internal password-checking mechanisms. The client should not continuously retry with the same invalid credentials.

## 5. Bearer: Authorization carrying an access token

**Bearer Token Usage** in OAuth 2.0 (RFC 6750) defines how to present a bearer token to a protected resource:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Under this scheme:

- `Bearer` is the authentication scheme name.
- The trailing part is an **access token**, not a Base64 username/password.
- The holder of the token can use it under conditions accepted by the resource server system: therefore, the token must be protected like a sensitive credential.
- The token may be an **opaque token**, a **JWT**, or another format agreed upon by the issuer/server.
- A valid token is only **one condition**, not complete authorization for every resource.

### 5.1. Do not assume Bearer = JWT

Examples:

```text
Authorization: Bearer 7v9x0Gf4...                 # illustrative opaque token
Authorization: Bearer eyJ...eyJ...signature       # illustrative compact JWT
```

Both strings are placeholders; real formats may differ. **Do not extract JWT claims for every Bearer token**. For JWTs, the server must verify the signature/allowed algorithm, issuer, audience, lifetime, and policies per the security contract. For opaque tokens, lookup/introspection can be used per design.

Do not merely decode a JWT payload and trust `"role":"admin"` or `"scope":"orders:read"` without full verification. Decoding data **does not prove origin or validity**.

### 5.2. 401 when the token is invalid

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

The `invalid_token` code in `WWW-Authenticate` belongs to the **Bearer challenge**, not a standard Problem Details member. It may indicate an expired, revoked, or verification-failing token; sensitive details need not be exposed to attackers.

If the request **sent no credential at all**, the challenge may contain only `Bearer realm="orders"` without providing a detailed error code.

### 5.3. 403 when the token is valid but lacks permission

Suppose the token has scope `orders:read`, yet the `PATCH` request requires `orders:write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

`insufficient_scope` is the error code specified for Bearer when the token's permission scope is inadequate. The `scope` parameter can describe the required scope per contract; **not every 403 error must disclose required permissions**.

Notably, even when a token has `orders:write`, the server must still check **tenant, owner, order state, and other policies**. A scope does not automatically legitimize access to someone else's order.

### 5.4. 401, 403, and 404 with a Bearer token

| Request | Potentially appropriate outcome | Why? |
|---|---|---|
| No token, endpoint requires authentication | `401 + WWW-Authenticate` | Client has not supplied valid authentication credentials |
| Token expired or wrong issuer/audience | `401` with appropriate challenge | Credential is invalid for this resource |
| Token valid, missing required scope | `403`; may include Bearer `insufficient_scope` | Has identity/credential but lacks sufficient permission |
| Token valid, resource outside tenant | `403` or `404` if masking is required | Protection per individual resource |
| Token valid, action/resource permitted | Response per processing outcome, e.g., `200`/`201`/`204` | Authentication and authorization passed; business logic applies |

`401 Unauthorized` **does not mean** every “rejection” case is a password error. This status has a historically confusing name; in HTTP it relates to authentication challenges.

## 6. Digest: example of a scheme with multiple parameters in Authorization

Not every authentication scheme places a single token after the scheme name. **Digest Access Authentication** (RFC 7616) illustrates the **auth-params** form: the client computes a response value from challenge information, method, and resource using an agreed algorithm.

### 6.1. Server sends challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Digest realm="reports", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
Cache-Control: no-store
Content-Length: 0

```

Breakdown:

- `Digest`: scheme name.
- `realm`: protection scope.
- `nonce`: server-issued challenge value, helping bind the response turn under Digest rules.
- `algorithm`: selected/accepted algorithm, here illustrating SHA-256.
- `qop`: quality of protection option under Digest, such as `auth`.

Then the client sends Authorization with **multiple parameters**:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Digest username="demo", realm="reports", nonce="<SERVER_NONCE>", uri="/v1/reports/weekly", algorithm=SHA-256, response="<CALCULATED_RESPONSE>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"

```

Values inside `<...>` are **only placeholders**. On a real system, `response` must be computed using the exact negotiated formula, encoding, and Digest algorithm; copying this example does not produce a valid credential.

### 6.2. How does it differ from Basic and Bearer?

| Aspect | Basic | Bearer | Digest |
|---|---|---|---|
| Part after scheme | `token68` containing Base64 of `user-id:password` | Access token | List of auth-params |
| Challenge required first? | Can receive challenge, though can send preemptively | Can send preemptively when token is already held | Usually needs nonce/challenge to compute response |
| How server verifies | Matches credential against identity system | Validates token, issuer/audience/permissions | Computes/verifies Digest response from parameters |
| Can TLS be omitted due to this scheme? | **No** | **No** | **No** |

Digest is presented to illustrate **the structural diversity of HTTP Authorization**, not as a recommendation to implement the algorithm from scratch. Compatibility, nonce management, replay prevention, and implementation weaknesses must be carefully assessed. For modern APIs, prefer mechanisms well supported by your ecosystem, using HTTPS and vetted authentication libraries.

### 6.3. What easily goes wrong when hand-parsing Digest?

- Parsing everything after `Digest` as a single token: wrong because there are multiple name/value pairs.
- Splitting on commas while ignoring quoted-strings/escaping: causes parsing errors.
- Trusting `username` without verifying the digest response: no authentication has occurred.
- Not verifying nonce, `nc`, `cnonce`, or selected qop: weakens replay protection.
- Blindly accepting weak algorithms or unapproved algorithm downgrades: breaks security policy.

**General lesson:** before building HTTP authentication middleware, determine the **specific scheme** and use the corresponding parser and validator; a single “decode token” function cannot serve Basic, Bearer, and Digest.

## 7. When authentication does not live in Authorization

HTTP does not mandate that every authentication system use the Authorization field. Other mechanisms have their own locations and semantics:

| Mechanism | Where does the data live? | Uses `Authorization: scheme credentials` syntax? |
|---|---|---|
| Basic, Bearer, Digest | `Authorization` | Yes, per respective scheme |
| Session-based web login | Usually `Cookie`; server issues `Set-Cookie` | Not by default |
| Mutual TLS | Client certificate in TLS handshake | No |
| API key in custom header | E.g., `X-API-Key` per contract | No, unless the API defines a custom auth-scheme |
| Signed HTTP request | May use a scheme and multiple dedicated signature headers | Depends on signature protocol |
| Proxy authentication | `Proxy-Authorization` | Similar scheme structure, but intended for proxies |

Example of a browser application using cookies:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=<OPAQUE_SESSION_ID>

```

Here there is no Authorization field, yet **an authentication mechanism is still present**. The server can use the session ID to look up the session and establish the principal. A valid session still **does not automatically guarantee** the user has permission to access every resource.

### 7.1. Cookies are credentials, with browser-specific risks

Session cookies are commonly protected with attributes such as:

```http
Set-Cookie: session=<SESSION_ID>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Note that this is the **response header `Set-Cookie`**, distinct from `Cookie` sent by the browser in requests. `Secure` restricts transmission over insecure connections; `HttpOnly` restricts JavaScript from reading the cookie; `SameSite` restricts certain cross-site cases.

Because browsers can automatically attach cookies, state-changing endpoints must account for **CSRF** and corresponding policies. `HttpOnly` and `SameSite` do not replace per-resource authorization checks.

### 7.2. Is an API key a Bearer token?

Not necessarily. If an API requires:

```http
X-API-Key: <API_KEY>
```

that is a **custom API header**, not `Authorization: Bearer ...` under RFC 6750 unless the contract explicitly declares it so. A key may identify an application, enforce quotas, or participate in authentication depending on design.

Do not silently convert `X-API-Key` into a Bearer credential, or send multiple different keys simultaneously expecting the server to guess precedence.

### 7.3. OAuth 2.0, OpenID Connect, and token types

**OAuth 2.0** is an authorization/access-delegation framework, while `Bearer` is one way to **use an access token** with a protected resource. **OpenID Connect** adds an identity authentication layer on top of OAuth 2.0.

Key points:

- Access tokens are used to call resource APIs per appropriate audience and scope.
- OpenID Connect ID tokens are primarily for the client to verify login identity information; **they do not replace access tokens by default**.
- OAuth access tokens can represent an **application/service**, not necessarily an end user.
- The Authorization header transports credentials; it **does not create or issue tokens itself**. Token issuance belongs to the authorization server and related protocols.

## 8. Proxy-Authorization: same scheme concept, different recipient

Do not confuse **origin authentication** with **proxy authentication**.

| Aspect | Origin/resource | Forward proxy |
|---|---|---|
| Request field | `Authorization` | `Proxy-Authorization` |
| Challenge response field | `WWW-Authenticate` | `Proxy-Authenticate` |
| Status when authentication required | `401 Unauthorized` | `407 Proxy Authentication Required` |
| Credential belongs to | Resource/protection space at the origin | Proxy on the appropriate hop |

Example of a forward proxy requesting credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

The client can send separate credentials to the proxy under the supported scheme:

```http
GET http://docs.example.test/manual HTTP/1.1
Host: docs.example.test
Proxy-Authorization: Basic <BASE64_PROXY_CREDENTIAL>

```

In this example, the request-target uses absolute-URI form illustrating an HTTP/1.1 forward proxy request. For HTTPS via CONNECT, tunnel establishment details differ; do not copy this request verbatim as a template for all HTTPS connections.

**Proxy-Authorization is not intended for the origin.** A proxy must not insert its own credentials into the Authorization header sent to the backend as if they belonged to the end user. Similarly, a client must not send an origin access token under `Proxy-Authorization` just to bypass a 407.

### 8.1. A gateway may validate Authorization before the origin

An API gateway can verify a Bearer token, build a principal context, and forward the request to the origin. Therefore, a `401` generated by the **gateway** may not appear in the application's access logs.

Trust boundary principles:

1. The gateway must verify credentials before generating internal user/tenant headers.
2. The gateway must strip or overwrite client-supplied identity headers, such as `X-User-ID`.
3. The origin must trust context only from a protected and controlled connection/intermediary layer.
4. The origin must evaluate **object/action/tenant-level authorization**, unless an equivalent policy has already been enforced at a layer possessing complete trusted data.
5. Do not forward tokens/credentials to downstream services that do not need them.

### 8.2. Why checking Authorization once at the gateway is not enough

The gateway may know a token has scope `orders:read`, yet not know which tenant owns order 812. If the origin relies merely on an “authenticated=true” indicator and returns data for arbitrary IDs, **Broken Object Level Authorization (BOLA/IDOR)** still occurs.

Therefore:

```text
Valid Bearer token              -> authentication PASS
Scope orders:read               -> preliminary permission PASS
Order 812 belongs to another tenant -> object-level authorization FAIL
HTTP outcome                    -> 403 or masked 404 per policy
```

Use `200 OK` only when the request has passed all required checks and been processed according to the contract.

## 9. How the server processes Authorization step by step

Reliable HTTP authentication middleware must separate **parse**, **verify**, and **authorize**:

```mermaid
flowchart TD
    A["Receive request + Authorization"] --> B{"Does resource require authentication?"}
    B -- "No" --> X["Apply public endpoint policy"]
    B -- "Yes" --> C{"Credentials present per supported scheme?"}
    C -- "No" --> D["401 + WWW-Authenticate"]
    C -- "Yes" --> E["Parse per exact auth-scheme"]
    E --> F{"Credential structure/value valid?"}
    F -- "No" --> D
    F -- "Yes" --> G["Verify credential against trusted source"]
    G --> H{"Is principal authenticated?"}
    H -- "No" --> D
    H -- "Yes" --> I["Check permission, action, resource, tenant"]
    I --> J{"Does policy allow?"}
    J -- "No" --> K["403 or masked 404"]
    J -- "Yes" --> L["Execute request and return response"]
```

**Illustrative pseudocode** (framework-independent):

```text
handleProtectedRequest(request):
    rawAuthorization = request.headers.getSingle("Authorization")

    if rawAuthorization is absent:
        return response(
            status=401,
            headers={"WWW-Authenticate": "Bearer realm=\"orders\""}
        )

    parsed = httpAuthenticationParser.parse(rawAuthorization)
    if parsed is invalid or parsed.scheme is not "Bearer":
        return response(401, challenge="Bearer realm=\"orders\"")

    principal = tokenVerifier.verify(
        parsed.credentials,
        expectedIssuer=trustedIssuer,
        expectedAudience="orders-api"
    )
    if principal is invalid:
        return response(401, challenge="Bearer realm=\"orders\"")

    order = repository.findByIdWithinTenant(
        request.path.orderId, principal.tenantId
    )
    if order is absent:
        return response(404)

    if not accessPolicy.canPerform(principal, request.method, order):
        return response(403)   # or masked 404 per disclosure policy

    return processRequest(principal, order, request)
```

**What the pseudocode deliberately avoids doing:**

- Does not read `role` or `tenantId` from caller-supplied headers to substitute for the principal.
- Does not accept “a parseable JWT” as proof of a valid token.
- Does not ignore token `aud`/issuer/expiry when required by contract.
- Does not grant permissions merely because `Authorization` is present.
- Does not return details about accounts or tenants outside authorized access.

At the syntax step, an implementation may choose `400 Bad Request` for a malformed request per HTTP policy or `401` per authentication scheme rules; **there is no single mandatory code for all forms of broken Authorization data**. For a protected resource with missing/invalid credentials, `401` with a challenge is the framework's core choice.

### 9.1. Guarding against ambiguous parsing

Middleware should exhibit clear behavior when:

- The `Authorization` field is completely missing.
- The scheme is unsupported or uses varying uppercase/lowercase.
- A scheme is present without a credential portion where the scheme requires one.
- A token contains spaces, invalid characters, is truncated, or is overly long.
- Multiple duplicate Authorization fields exist or proxies have merged them ambiguously.
- A challenge contains multiple auth-params, commas inside quoted-strings, or multiple schemes.
- A Bearer token is syntactically valid but has the wrong issuer/audience, is expired, or is unauthorized.

Do not write a parser by searching for the substring `Bearer` anywhere and treating the rest of the string as a token. Do not use `split(",")` on every `WWW-Authenticate` without a syntactically compliant parser. Enforce header size limits and safe rejection behavior for malformed input.

### 9.2. Should permissions be checked before fetching data?

It depends on policy. Some permissions can be decided by role before querying an object; many permissions require knowing the **owner/tenant/state of the resource**, thus needing data to make the decision. Fetching data for permission evaluation must stay within the proper trust boundary and **must not expose representations** to the client before authorization completes.

Use tenant/owner-scoped queries whenever possible and enforce policies on every path, including downloads, exports, bulk endpoints, search, and internal APIs. Never rely on frontend-only permission checks.

## 10. Authentication schemes and HTTP statuses read together

| Status | Related header | Interpretation |
|---|---|---|
| `200 OK` | Request may have sent Authorization | Request succeeded at the HTTP level; does not mean token has unlimited rights |
| `201 Created` | `Location` may describe the new resource | Authentication/authorization succeeded for creation; check URI/resource per contract |
| `204 No Content` | No response body | Operation succeeded with no content sent; do not parse JSON errors |
| **`401 Unauthorized`** | **`WWW-Authenticate` must carry an appropriate challenge** | Missing or invalid credentials for the protected resource |
| **`403 Forbidden`** | May carry Bearer `insufficient_scope` | Server denies authorization; not merely a token syntax error |
| `404 Not Found` | Challenge not required | Resource does not exist or server conceals its existence |
| **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | Credentials required for the proxy |
| `429 Too Many Requests` | `Retry-After` when appropriate | Rate limit does not mean wrong password |
| `500`/`502`/`503`/`504` | Body/headers depend on origin/gateway | May be infrastructure errors; do not infer invalid credentials |

A `401` without `WWW-Authenticate` is a sign that the server/proxy is not handling authentication in compliance with HTTP semantics. `WWW-Authenticate` may appear on other responses when appropriate for a scheme, but it **does not turn a 403 into a 401**.

### 10.1. Error responses can use Problem Details

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Authentication failed",
  "status": 401,
  "requestId": "req-72ac"
}
```

`application/problem+json` (RFC 9457) describes problems as structured JSON, but **does not replace WWW-Authenticate**. The `type`, `title`, and `status` members belong to the Problem Details structure; `requestId` in the example is a **contract extension**, not a mandatory standard field.

If an API gateway returns HTML instead of Problem Details when blocking a request, the client must still handle the **actual HTTP status received** and actual `Content-Type`, rather than attempting to parse every `401`/`403` as JSON.

## 11. Protecting Authorization across the network, redirects, and caches

Credentials are security-sensitive data. **A leaked valid token can be used by another party**, so simply formatting the header syntax correctly is not enough to make a system secure.

### 11.1. Using HTTPS/TLS

Clients should send credentials over properly verified TLS. HTTP Basic transmits Base64 data from which user-id/password can be recovered; Bearer tokens are also easily abused if observed or stolen.

You must:

- Verify server certificates and hostnames; do not disable TLS validation to “make it work.”
- Do not place tokens/passwords into URL query strings or logs.
- Restrict lifetime, scope, and audience of access tokens; implement proper revocation/rotation mechanisms.
- Do not retain credentials in memory/clipboard longer than necessary when avoidable.
- Do not log sensitive fields such as `Authorization`, `Cookie`, or `Proxy-Authorization` in access logs, exception logs, traces, or public messages.

TLS protects data over one connection hop; if a gateway terminates TLS and forwards the request to a backend, **the new hop still requires a trust boundary and secure transport**.

### 11.2. Redirects: do not blindly forward tokens to another origin

Client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Server/proxy returns:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The subsequent request to `https://other.example.test` targets a **different origin**. The client must not automatically attach the same Bearer token just because it came from the initial request.

Some HTTP libraries enforce policies to **strip Authorization across origins**, yet exact behavior depends on platform and configuration. **Do not assume** every library or redirect chain protects tokens as expected.

Check:

1. Scheme: never downgrade HTTPS to HTTP when carrying sensitive data.
2. Host/port: is the redirect target within the allowed set?
3. Method: `301`/`302`, `303`, `307`/`308` have different rules for preserving or changing the method.
4. Credentials: are `Authorization`, cookies, and proxy credentials scoped properly?
5. Redirect loops/hops: limit follow count and total time.

For SDKs/APIs performing sensitive write operations, **disabling automatic redirects** and explicitly evaluating each `Location` is good practice.

### 11.3. Caching and requests with Authorization

A private response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
Connection: close

{"orderId":812,"customer":"alice"}
```

Here `no-store` instructs caches not to store the response under HTTP caching rules; `private` also indicates the response is not meant for shared caches. This is an example of protecting private data, not a mandatory directive for all APIs.

Per RFC 9111, a **shared cache** must not use a stored response to a request containing `Authorization` to satisfy another request unless specified permissive directives/conditions are met (such as `public`, `s-maxage`, or `must-revalidate` in appropriate contexts). Do not configure a CDN to bypass those safeguards.

**Do not treat `Vary: Authorization` as an automatic guarantee that caching is safe.** Whether data can be stored/served still depends on cache directives, user identity, cookies, tokens, credential lifecycles, and application policy.

### 11.4. Cache revalidation must also preserve permission rules

`GET` with `Authorization` and `If-None-Match` can be used to revalidate a cached representation. However, `304 Not Modified` **is not proof that the caller is permitted to view every cached entry**.

If permissions are revoked or the user changes tenants, caches and origins must apply appropriate authorization/caching rules; do not use `ETag` to skip permission checks. Similarly, a `200 OK` from a misconfigured cache can leak data even when the origin implements authentication properly.

### 11.5. HTTP/1.1, HTTP/2, and HTTP/3

The Authorization field name and value share the same semantics across versions:

| Aspect | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Where request credential sits | Header field `Authorization` | Header field `authorization` transmitted in header block |
| HTTP status | Status line, e.g., `HTTP/1.1 401 Unauthorized` | Pseudo-header `:status`, e.g., `401` |
| Challenge | `WWW-Authenticate` | Same header semantics |
| Connection | TCP/TLS may be reused across requests | Multiplexed streams on HTTP/2 or QUIC in HTTP/3 |
| Credential security | Depends on TLS and trust boundaries | Still depends on TLS, header compression/logging implementation, and trust boundaries |

HTTP/2/3 **does not make Authorization safe if tokens are logged or forwarded to the wrong origin**. In systems using header compression, libraries and proxies must handle sensitive fields properly, avoiding data leaks through logging/indexing or misconfiguration.

## 12. Browsers: Authorization, Cookie, and CORS are three different concepts

In JavaScript, a client can **explicitly set** the Authorization header on an API request:

```javascript
async function loadOrder(orderId, accessToken) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "manual"
    }
  );

  if (response.status === 401) {
    // Perform authorized authentication flow; do not retry infinitely.
    throw new Error("Valid authentication required");
  }
  if (response.status === 403) {
    throw new Error("Operation not permitted");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

This is an HTTP client illustration, not advice to store access tokens in localStorage or broad-access JavaScript. Browser app design must decide **token storage, lifetime, XSS defenses, refresh, and frontend architecture** prior to implementation.

### 12.1. CORS preflight related to the Authorization header

For a cross-origin `fetch` sending `Authorization`, the browser typically sends a **CORS preflight** via `OPTIONS` because Authorization is not a CORS-safelisted request header.

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

The server/gateway can respond with the appropriate CORS policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Preflight does not mean the GET request is authenticated.** It is only the browser querying cross-origin policy; the actual request carrying credentials must still pass authentication and authorization on the server. Preflight typically carries no credentials from the main request.

CORS also **cannot prevent cURL or non-browser clients** from sending requests; it does not replace authorization mechanisms.

### 12.2. Automatically sent cookies differ from explicitly set Bearer tokens

When using cookie-based sessions, browsers can automatically attach cookies matching domain/path/SameSite/credentials mode. Thus write endpoints must account for **CSRF**, using tokens/Origin checks and proper cookie configuration.

By contrast, `Authorization: Bearer ...` is normally set explicitly by the application on the request. **One must not** conclude from this that XSS is harmless or that all CSRF controls can be dropped: security depends on the entire architecture, token storage/endpoints, and other attack surfaces.

## 13. Java 11+ practice: selecting the right scheme, reading status/challenge

This example uses a **Bearer access token** provided from the `ACCESS_TOKEN` environment variable for a hypothetical endpoint. The code **does not print credentials**, **does not follow redirects automatically**, and checks status/headers only; `BodyHandlers.discarding()` consumes and discards content.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class InspectAuthorizationScheme {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("ACCESS_TOKEN for test environment is missing.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Challenges: " + challenges);
                System.out.println("Need to check authentication/token.");
            } else if (status == 403) {
                System.out.println("Permission denied for this request.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Possible redirect/cache; inspect "
                        + "status and Location before next request.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Request succeeded at HTTP level.");
            } else {
                System.out.println("Handle response per HTTP/API contract.");
            }
        } catch (IOException e) {
            System.err.println("Network/response reading error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP request interrupted.");
        }
    }
}
```

Key learning points:

1. The HTTP client sends an **Authorization header with the Bearer scheme**; it does not implicitly know whether the token is valid.
2. `HttpClient.send()` does not automatically throw an exception simply because the server returned `401` or `403`.
3. `WWW-Authenticate` belongs to the response and may contain **multiple values**. Automatically picking a challenge and building credentials requires a scheme-specific parser/implementation, not naive string splitting.
4. `BodyHandlers.discarding()` consumes and discards the body; suitable for small responses when only status/headers are needed, not for unbounded streams.
5. `Redirect.NEVER` allows inspecting the initial status and avoids automatically forwarding Authorization to an unverified Location.

### 13.1. Constructing a Basic credential when the endpoint genuinely supports Basic

For ASCII data in the example:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class BasicHeaderExample {
    public static void main(String[] args) {
        String user = "demo";
        String password = "pass123";  // Illustration only; do not hard-code real secrets.

        byte[] bytes = (user + ":" + password)
                .getBytes(StandardCharsets.US_ASCII);
        String credential = Base64.getEncoder().encodeToString(bytes);
        String authorization = "Basic " + credential;

        System.out.println(authorization);
        // Basic ZGVtbzpwYXNzMTIz
        // In production: do not log headers containing login credentials.
    }
}
```

In real applications, never place passwords in source code or logs. Depending on the challenge `charset` and actual characters, choose the right encoding per RFC 7617. Never use Base64 to *store* passwords.

### 13.2. When using Basic or Digest, a client Authenticator may be needed

Some HTTP clients have built-in challenge-handling mechanisms (such as configuring an `Authenticator`) for supported schemes. When using such mechanisms, understand **which schemes the library supports, when credentials are sent, proxy/origin scoping, retry counts, and redirect policies**. Do not add a manual Authorization header while simultaneously configuring an authenticator unless you understand how they interact.

Do not implement Digest response calculation manually when a suitable, maintained library exists.

## 14. cURL practice: observing schemes and challenges

The URLs below are hypothetical endpoints. Commands are for Unix shells; **do not use real credentials in commands that get logged or publicly shared**.

```bash
# No credential sent: view HTTP status and WWW-Authenticate.
curl --http1.1 -i https://api.example.test/v1/orders/812

# Send Bearer token from an environment variable already set in the test environment.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# Basic: curl can prompt for the password when only username is provided.
# Do not put real passwords directly into shell history.
curl --http1.1 -i --basic --user demo \
  https://api.example.test/v1/reports/weekly

# Request an action that may require a different scope.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Deliver in the afternoon"}' \
  https://api.example.test/v1/orders/812

# Do not follow redirects: check Location before sending token to a new URL.
curl --http1.1 -i https://api.example.test/old-path
```

Read results in order:

1. Identify the actual received **status** and request method.
2. If `401`, check `WWW-Authenticate` to see which schemes/challenges are advertised.
3. If `407`, check `Proxy-Authenticate` and inspect the proxy instead of assuming the origin requested a token.
4. If `403`, check policy/scope; do not automatically refresh and infinitely retry the same request.
5. If `3xx`, inspect `Location` and credential-protection policies for the next hop.
6. If a network error occurs before headers, **no HTTP status may exist**; distinguish DNS/TLS/timeout from 401/403.

**Logging warning:** cURL `-v` or verbose traces can log Authorization/Cookie headers. Use only when strictly necessary and redact data before sharing logs. On Windows PowerShell, environment variable and line-continuation syntax differ from Unix shells—for example, use `$env:ACCESS_TOKEN` instead of `$ACCESS_TOKEN`.

## 15. Common implementation mistakes

| Mistake | Why wrong or dangerous? | Proper handling |
|---|---|---|
| Allowing request just because Authorization is present | Header existence does not prove credential validity | Parse, verify, then authorize |
| Assuming all Authorization values are JWTs | Basic/Digest/opaque Bearer have different structures | Dispatch by auth-scheme |
| Decoding Basic Base64 and treating it as authenticated | Decoding does not verify passwords | Verify credentials via identity system |
| Trusting unverified JWT claims | Data may be forged or have wrong audience | Verify signature/issuer/audience/expiry |
| Comparing scheme names case-sensitively | HTTP auth-schemes are case-insensitive | Parse scheme name case-insensitively |
| Lowercasing the entire Bearer token | Corrupts credential and can cause bugs | Preserve token value verbatim |
| Sending multiple Authorization fields simultaneously | Ambiguous when parsers/proxies combine headers | Choose one valid scheme per contract |
| Splitting WWW-Authenticate on every comma | Auth-params also use commas | Use an HTTP authentication parser |
| Treating realm as a role or permission | Realm is part of a protection space | Permissions require separate policies |
| Using `401` for all permission-denied cases | 401 relates to challenges; 403 differs | Distinguish authentication and authorization |
| Omitting `WWW-Authenticate` on `401` | Violates HTTP authentication framework | Emit an appropriate challenge |
| Returning `200` with `{"error":"invalid_token"}` | Breaks HTTP semantics, monitoring, and clients | Use proper error status codes |
| Using `Proxy-Authorization` instead of `Authorization` | Credentials go to the wrong recipient | Distinguish proxies and origins |
| Auto-following redirects with credentials to other hosts | Token leakage risk | Restrict origin, scheme, redirect hops |
| Using CORS as the sole permission control | Non-browser clients can still send requests | Enforce permissions on the server |
| Letting shared caches serve personal data | Leaks representations across users | Apply valid cache directives/keys |
| Logging Authorization or dumping in exceptions | Exposes passwords/tokens | Redact sensitive headers |
| Retrying forever with the same invalid token | Increases load without fixing the cause | Handle challenge and credential-issuance flows |

## 16. Exercises on structure analysis and next actions

### A — Identifying the scheme

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

Question: What is the scheme? What data does the Base64 portion represent? Is authentication successful simply because it can be decoded?

### B — Invalid or expired token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Question: Is this a request or response header? Should the client treat this as an authentication error or insufficient permission on a specific order?

### C — Valid token, insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Question: Why can't the client just resend the same token multiple times?

### D — Choosing a scheme from two challenges

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

Question: Must the client send both Basic and Bearer simultaneously? Can both challenges be parsed simply by finding commas?

### E — Digest and multiple auth-params

```http
Authorization: Digest username="demo", realm="reports", nonce="<N>", uri="/v1/reports/weekly", response="<R>", qop=auth, nc=00000001, cnonce="<C>"
```

Question: Why must the part after `Digest` not be treated as a bearer token?

### F — Proxy requesting credentials

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Question: Which headers must the client distinguish from an origin-issued `401`?

### G — Record outside tenant

```text
Alice has a valid Bearer token with scope orders:read.
GET /v1/orders/812 belongs to Alice -> 200.
GET /v1/orders/813 belongs to Bob in another tenant -> API also returns 200 with Bob's data.
```

Question: Is the bug in token parsing or permission checking? What additional checks are needed?

### H — Authorization header in cross-origin fetch

```text
Frontend at https://app.example.test sends GET with Authorization
to https://api.example.test.
Browser sends OPTIONS preflight before GET.
```

Question: Does preflight prove the user is logged in? Can the API skip object-level authorization if preflight succeeds?

**Answers and explanations:**

1. **A:** The scheme is Basic. The Base64 portion represents `demo:pass123`. Decoding only reads back the data; the server still must verify credentials and check permissions.
2. **B:** `WWW-Authenticate` is a **response header** on `401`. With Bearer `invalid_token`, this is an invalid-credential issue; object-level permissions have not been evaluated yet.
3. **C:** `403`/`insufficient_scope` indicates the token's scope is insufficient per contract. Retrying the same token grants no new permissions; an authorized permission flow or denial handling is needed.
4. **D:** No. The server offers challenge options; the client picks an appropriate scheme. Auth-params can contain commas, so parsers must understand the grammar.
5. **E:** Digest carries **multiple auth-params** and requires its own challenge/response rules; do not use a Bearer token parser.
6. **F:** `407` uses `Proxy-Authenticate` and `Proxy-Authorization` for the proxy; `401` uses `WWW-Authenticate` and `Authorization` for the target resource.
7. **G:** The token may have been verified correctly, yet **object-level authorization/BOLA** was skipped. Check owner, tenant, permission, action, and policy on the specific resource.
8. **H:** No. CORS preflight only queries cross-origin policy; the actual GET must still authenticate and authorize on the server. CORS does not replace authentication.

## 17. Checklist for designing and verifying Authorization

1. **Read request method and URL** to understand action, target resource, and protection space.
2. **Identify the endpoint's authentication mechanism:** Basic, Bearer, Digest, cookie/mTLS, or another option per contract.
3. **If using Authorization, parse by scheme:** do not apply a single decoder to all credentials.
4. **Distinguish header name and field value:** header/scheme names are case-insensitive; tokens and parameters follow scheme rules.
5. **Distinguish WWW-Authenticate from Authorization:** challenge in responses, credentials in requests.
6. **Authenticate before authorizing:** verify token/password/challenge response and establish a trusted principal.
7. **Authorize by action + resource + tenant + context:** a valid token/scope is not enough.
8. **Return proper status codes:** `401` with challenge, `403` when denied, `404` when concealed, `407` for proxies.
9. **Do not treat body error codes as substitutes for HTTP status:** read actual received status and Content-Type before parsing JSON/Problem Details.
10. **Keep credentials safe:** HTTPS/TLS, secret management, redaction, token scoping, never place in URLs.
11. **Control redirects:** if Location changes origin or uses disallowed schemes, do not blindly resend credentials.
12. **Control caching:** avoid misusing shared caches for Authorization/cookie data; review Cache-Control and Vary.
13. **Evaluate browser behavior:** CORS preflight, cookies, CSRF, token storage, and frontend policy.
14. **Distinguish proxy hops:** `Proxy-Authorization`/`Proxy-Authenticate` differ from `Authorization`/`WWW-Authenticate`.
15. **Check HTTP version differences:** HTTP/1.1/2/3 share Authorization semantics but differ in header/status framing.
16. **Test failure scenarios:** missing token, invalid/expired token, unsupported scheme, missing scope, cross-tenant, redirects, gateways, and network errors.

**Conclusion:** `Authorization` is a **request header carrying credentials formatted by authentication scheme**, not a “generic token field,” and does not by itself prove the caller is authorized to access a resource. Basic, Bearer, and Digest have distinct structures/algorithms; `WWW-Authenticate` informs the client of challenges, while `Proxy-Authorization` serves proxies. Correctly reading **scheme + credential + HTTP status + challenge**, and then enforcing **resource-level authorization**, keeps client–server systems both HTTP-compliant and protected against authorization bugs, redirect leaks, caching issues, and token exposure.
