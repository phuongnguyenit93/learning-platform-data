# Bearer token: meaning of access permissions according to the supplied token

When an application calls an API with the request:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <ACCESS_TOKEN>

```

the `Authorization: Bearer ...` header means **the client is presenting an access token under the Bearer mechanism**. Fundamentally, a *bearer token* can be used by whichever party **holds** it, as long as the token remains valid and is accepted by the target resource. For that reason, **anyone who obtains the token can impersonate the party entitled to use it within its scope**. Tokens must be treated as secrets.

However, **possessing a token does not mean having unlimited permissions**. For example, a token issued to *read orders* is not implicitly allowed to *delete orders*, nor is it guaranteed to read every order belonging to other users. The resource server must still verify the token and evaluate policies across **method, resource, tenant, subject, and context**.

This is the lesson **“Bearer token: meaning of access permissions according to the supplied token”** in the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The content connects the HTTP request–response journey—from URL, method, headers, body, and status through HTTP/1.1/2/3, caching, redirects, content negotiation, gateways, and transport errors. The focus is on **reading Bearer messages accurately, understanding the permissions a token represents, and never mistaking a credential for a final authorization decision**.

The `example.test` addresses, access tokens, and order IDs in this lesson are illustrative only; no live server or real tokens are provided.

> **Principle:** Bearer allows *presenting granted access rights via possession of a token*, yet actual access takes effect only when **the token is verified for the target API** and **the request satisfies all relevant access policies**.

## 1. What is Bearer, and how does it differ from Basic?

In the **HTTP authentication framework (RFC 9110)**, `Authorization` is a request header carrying credentials under an *authentication scheme*. With **Bearer** (RFC 6750), the part after the scheme name is an **access token**:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

| Component | Role | What not to infer |
|---|---|---|
| `Authorization` | Request field sending credentials to the origin/resource server | Not a declaration “already authorized” |
| `Bearer` | Authentication scheme name | Does not mean the token is a JWT, nor affirm token validity |
| `<ACCESS_TOKEN>` | Token currently held by the client | Does not automatically grant rights beyond scope, audience, or policy |
| HTTP method + URI | Action and resource requested by the client | Permissions cannot be decided from the token alone |
| `WWW-Authenticate` | Challenge/authentication requirement returned by the server when appropriate | Does not carry a new access token for the client to use |

### 1.1. Basic and Bearer both go in Authorization, but credentials differ

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

`Basic` encodes `user-id:password` using Base64 and is reversible. The example above corresponds to `demo:pass123`.

```http
Authorization: Bearer <ACCESS_TOKEN>
```

`Bearer` presents **an access token** defined by a token-issuing system or other contract. The token can be an **opaque** string with no readable claims, or structured as a **JWT**. Do not treat it as a `user:password` secret, do not run a Basic decoder on it, and do not split on `:`.

In both cases, **having a credential in the header does not prove authentication succeeded**. The server must verify the credential and then evaluate resource-level permissions.

### 1.2. “Bearer” describes proof of possession, not all rights of the holder

Bearer is a mechanism where a party requests access by **presenting a token**. If a token leaks, anyone possessing it can generally reuse (*replay*) it until it expires or is revoked, unless additional server-enforced bindings exist.

For example, the exact same token can be rejected in different situations:

```text
Token has scope: orders:read
Audience: orders-api
Subject: alice
Tenant: shop-a

GET /v1/orders/812 (shop-a, Alice's order): may return 200
PATCH /v1/orders/812 (requires orders:write): may return 403
GET /v1/orders/913 (shop-b): may return 403 or 404
GET /v1/payments/1 (API with different audience): must reject token
```

Note: **illustrative scopes and attributes do not automatically generate per-object policies**. The resource server must decide access using both the verified token and the application's authoritative data and policies.

## 2. Parties involved in the access token lifecycle

In the OAuth 2.0 ecosystem, there are typically four logical roles:

| Role | Function |
|---|---|
| **Resource owner** | Party owning or having authority over a resource (often an end user) |
| **Client** | Application wishing to call a protected resource |
| **Authorization server** | Authenticates/evaluates flow conditions and issues appropriate access tokens |
| **Resource server** | API receiving the access token, verifying it, and enforcing access rights |

Each role does not have to be a separate physical server. A system may consolidate services or split across clusters. Nor does the resource server role turn every request into a direct call to the authorization server: verification can use keys/signatures, session data, or token introspection depending on design.

### 2.1. Example HTTP journey

```mermaid
sequenceDiagram
    participant U as User / Resource owner
    participant C as HTTP client
    participant AS as Authorization server
    participant RS as Orders API / Resource server
    U->>C: Authorize operation per appropriate flow
    C->>AS: Request token per grant/protocol
    AS-->>C: Access token + metadata
    C->>RS: GET /v1/orders/812 + Authorization: Bearer token
    Note over RS: Verify token for orders-api
    Note over RS: Check orders:read, tenant, ownership
    RS-->>C: 200 / 401 / 403 / 404 per outcome
```

The diagram depicts only a **conceptual flow**. OAuth 2.0 defines grants/flows with many specific steps; never assume clients always collect passwords directly from users to exchange for tokens. A service-to-service client using **client credentials** can receive a token **not representing any end user**.

### 2.2. An access token does not mean “a user logged in”

A Bearer access token may be issued to:

- An application acting on behalf of a user after a valid delegation flow.
- A service account or workload with no interactive user.
- A batch job holding system-scoped permissions.

Thus, if a token carries `orders:read`, the API must still identify **which subject and audience** it was issued for, whether it represents a user or just a client, and whether policy allows that subject type to access the resource.

**OAuth 2.0** is a framework for delegation and access token usage. **OpenID Connect (OIDC)** adds an identity layer proving login events, typically issuing an **ID token** intended for the client. Never use an ID token as an API access token merely because both can be JWTs.

## 3. Structure of Authorization: Bearer per RFC 6750

Bearer Token Usage (RFC 6750) specifies that the standard method is sending the token in the **HTTP Authorization request header**:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Here the token is **a single credential string**; do not wrap it in JSON quotes or prefix `token=` after `Bearer` when the contract follows RFC 6750 header syntax.

### 3.1. Scheme name and token value must not be handled identically

Under the HTTP framework, the auth-scheme name is **case-insensitive**; however, the **token value is data** and must be preserved verbatim:

```text
authorization: Bearer <ACCESS_TOKEN>   # lowercase header name in HTTP/2
Authorization: Bearer <ACCESS_TOKEN>   # common header name casing in HTTP/1.1
```

Do not lowercase the token, strip whitespace inside it, arbitrarily URL-decode it, or apply a Basic Base64 decoder.

RFC 6750 describes Bearer token syntax as a restricted character set (letters, digits, `-`, `.`, `_`, `~`, `+`, `/`, and trailing `=` when used). This syntax **does not mean tokens are always Base64, JWTs, or self-decodable**. A token outside the syntax supported by the resource server must be handled as an invalid credential per policy.

### 3.2. Do not send the token in multiple places at once

RFC 6750 also describes passing tokens in a **form-encoded request body** for constrained contexts and a URI query parameter method. However, for ordinary APIs:

- **Prefer `Authorization: Bearer <token>`**.
- **Do not put access tokens in URL queries** like `?access_token=...`: URLs easily end up in browser history, proxy/CDN access logs, analytics, telemetry, copies, and shared links.
- Do not send the same token simultaneously in both header and query/body; using multiple methods in one request can violate the protocol, confuse credential sources, and increase leakage risk.
- Do not hide tokens inside arbitrary JSON body fields expecting standard Bearer semantics unless the API defines an entirely different contract.

### 3.3. Authorization is a request header; WWW-Authenticate is a response header

The client presents the token in the request; the resource server issues a challenge in the response when valid credentials are absent:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

A client that already holds a token may send Authorization on the **very first request**, without waiting for a 401. Yet it must target the **right HTTPS origin and audience**, rather than attaching credentials to every host.

### 3.4. Realm is not a permission

In the challenge:

```http
WWW-Authenticate: Bearer realm="orders"
```

`realm="orders"` describes the **protection space** under HTTP authentication. It does not grant the `orders:read` scope, is not a database role name, and does not validate an access token.

## 4. Understanding permissions from tokens: scope, audience, subject, tenant, and context

An access token typically represents **limited delegated access**, though exact boundaries are determined by the authorization server, resource server, and contract. A token is not an “all-access pass” simply because it was validly issued.

### 4.1. Scope: a limit on actions

Example token with scope:

```text
orders:read
```

Under an illustrative API contract:

- `GET /v1/orders/812` may require `orders:read`.
- `POST /v1/orders` may require `orders:create`.
- `PATCH /v1/orders/812` may require `orders:write`.
- `DELETE /v1/orders/812` may require `orders:delete`.

**Scope names are not standardized by HTTP or RFC 6750**. The string `orders:read` is a convention published by the API/authorization server. Never guess that `read` always means GET or `write` always means POST across systems; consult the specific contract.

### 4.2. Audience: the token must be intended for the receiving API

If the authorization server issues an access token for `payments-api`, `orders-api` **must not accept that token merely because its signature is valid**. Where the format/protocol uses audience restrictions, the resource server must check the matching `aud` (or equivalent audience info via introspection).

```text
Token A: audience = orders-api
Token B: audience = payments-api

Request: GET /v1/orders/812
Token A: may proceed to check scope and policy
Token B: rejected for wrong audience, even if unexpired
```

Audience checking limits the risk of **tokens issued for service A being replayed against service B**. Systems allowing multiple audiences must explicitly specify so in the contract rather than implicitly accepting any API.

### 4.3. Issuer, lifetime, and identity metadata

Depending on token format and system, the resource server may need to verify:

| Field | Role | Risk if skipped |
|---|---|---|
| **Issuer** (e.g., `iss` in JWT) | Token issued by a trusted authority | Accepting tokens from spoofed/wrong environments |
| **Audience** (`aud`) | Which resource server the token targets | Accepting tokens meant for another API |
| **Expiration** (`exp`) | Time when the token ceases to be valid | Accepting expired tokens |
| **Not-before** (`nbf` if present) | Time when the token becomes valid | Accepting tokens prematurely |
| **Subject** (`sub` if present) | Principal described by the token per contract | Confusing an end user with a client/service |
| **Client ID / authorized party** | Client that was issued the token, if present | Bypassing application-level policies |
| **Scope/permissions** | Granted or constrained actions | Accessing beyond delegated permissions |
| **Tenant/organization** | Data scope, if specified in token/contract | Cross-tenant data leakage |
| **Revocation/state** | Whether the token was revoked/disabled | Reusing disallowed credentials |

Not every token carries all these fields. For example, an opaque token may just be an unreadable ID; the server verifies it via introspection or a state store. **Token format and contract dictate verification methods**, not client wishes.

### 4.4. A token with valid scope still needs object-level authorization

Scenario:

```text
Principal: alice
Verified scope: orders:read
Principal tenant: shop-a

Order 812: owner=alice, tenant=shop-a
Order 813: owner=bob, tenant=shop-b

GET /v1/orders/812 -> allowed if other policies match
GET /v1/orders/813 -> denied
```

If the server only checks `orders:read` and returns any order matching the URL ID, it suffers from **Broken Object Level Authorization (BOLA)**, or **IDOR** in related contexts.

### 4.5. JWT claims are untrusted data prior to verification

A JWT access token might carry a JSON payload looking like:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "exp": 1796092800
}
```

This is solely an **illustration of claim contents**, not a valid JWT or proof that a token was ever issued. Base64URL-decoding the payload **does not verify** the issuer, signature, or claims. **Do not trust a claim like `"role":"admin"` simply because JSON parsed cleanly**.

The `exp` value is an example Unix timestamp, not meant to represent current time or construct real tokens.

## 5. JWT access tokens and opaque access tokens differ in how they are verified

| Token type | What client typically sees | What resource server typically does |
|---|---|---|
| **Opaque access token** | Unstructured string opaque to client | Looks up token / runs introspection per design to obtain trusted status and metadata |
| **JWT access token** | JWT-structured string per contract | Verifies signature/protection, issuer, audience, lifetime, and policy |
| **Sender-constrained access token** (when used) | Token bound to a key/certificate | Beyond checking the token, verifies proof of key/certificate possession per protocol |

### 5.1. Opaque token: do not infer permissions from the string

Illustrative example only:

```text
Authorization: Bearer qx8SyL4mA92... 
```

The client should not try to “decode” this opaque string to inspect scopes. The resource server or authoritative authentication system must provide status/permission data, commonly via introspection or an internal token store depending on the model.

With introspection, the resource server must properly authenticate/authorize against the introspection endpoint, protect the response, and cache results (if at all) according to lifecycle policy. Stale introspection caches might fail to reflect a recently revoked token if cached too long.

### 5.2. JWT: validate, do not merely decode

A resource server accepting JWT access tokens must:

1. **Verify signature/token protection** using trusted key sources, with configured allowed algorithms and token types.
2. **Check issuer** matches the trusted environment and organization.
3. **Check audience** targets the current API; do not accept client ID tokens as API access tokens.
4. **Check timestamps** such as `exp` and `nbf` if present; apply small, controlled clock skew.
5. **Check permissions** via scope, client identity, subject, tenant, state, and object policies.
6. **Check revocation/suspension** if required by the system; locally verified JWTs do not automatically reflect locked users.
7. **Reject malformed tokens** or tokens failing profile contracts rather than allowing them by default.

Never blindly select a verification algorithm from the token header, never accept `alg=none` when the contract requires signatures, and never fetch signing keys from a URL proposed by the token without verifying the source. Never use a JWT library solely to parse claims while skipping verification.

### 5.3. Why does an access token differ from an ID token?

In OpenID Connect, an **ID token** enables a client to authenticate login/user details with the issuer per protocol; an **access token** targets a protected resource. Both may be represented as JWTs yet have **different purposes and audiences**.

Do not take an ID token received at login and attach it to `Authorization: Bearer ...` when calling an API if the API expects an access token. A resource server mistakenly accepting an ID token is a **token purpose/audience validation bug**, potentially opening a path to token misuse.

### 5.4. Bearer differs from proof-of-possession

In pure Bearer, **token possession** is the core proof for using the token within server-accepted permissions and conditions; anyone stealing the token can replay it.

Some systems aiming to mitigate replay risks use **sender-constrained tokens**, such as binding access tokens to an mTLS certificate or using DPoP (Demonstrating Proof of Possession). These protocols require additional key/certificate proof; **never deploy a plain Bearer token as though it inherently possessed proof-of-possession**.

Even with bound tokens, clients and servers must still check resource permissions and protect private keys.

## 6. From token to authorization decision: resource server flow

An API protecting `GET /v1/orders/{id}` can process requests in this order:

```mermaid
flowchart TD
    A["Receive method, URI, headers"] --> B{"Endpoint requires authentication?"}
    B -- "No" --> P["Public resource policy"]
    B -- "Yes" --> C{"Valid Bearer credential format?"}
    C -- "No" --> R["401 + WWW-Authenticate: Bearer"]
    C -- "Yes" --> D["Verify token: issuer, audience, expiry, protection"]
    D --> E{"Token valid for API?"}
    E -- "No" --> R
    E -- "Yes" --> F["Establish trusted principal and metadata"]
    F --> G{"Scope/permission sufficient for action?"}
    G -- "No" --> S["403; optionally Bearer insufficient_scope"]
    G -- "Yes" --> H["Find resource within tenant scope"]
    H --> I{"Object exists and accessible?"}
    I -- "No" --> N["404 or 403 per disclosure policy"]
    I -- "Yes" --> J["Check owner/state/context/field policy"]
    J --> K{"Allowed?"}
    K -- "No" --> N
    K -- "Yes" --> L["Execute processing, return HTTP response"]
    P --> L
```

The diagram is *illustrative logic*, not a rigid query sequence. An application might need to load resource metadata before deciding a specific permission, yet **must never send a representation or perform an unauthorized mutation before authorization completes**.

### 6.1. Server pseudocode

```text
handle GET /v1/orders/{orderId}:
    authorization = readSingleAuthorizationHeader(request)
    if absent or not valid Bearer syntax:
        return 401 + WWW-Authenticate: Bearer realm="orders"

    tokenResult = tokenVerifier.verify(
        authorization.token,
        acceptedIssuer = configuredIssuer,
        expectedAudience = "orders-api"
    )
    if tokenResult is invalid:
        return 401 + valid Bearer challenge

    principal = tokenResult.principal
    if not tokenResult.permissions.includes("orders:read"):
        return 403 + Bearer insufficient_scope

    order = repository.findWithinTenant(
        request.orderId, principal.tenantId
    )
    if order not visible:
        return 404       # per disclosure policy

    if not policy.canRead(principal, order, request.context):
        return 403       # or masked 404

    return 200 + serializeAllowedFields(order)
```

The pseudocode only illustrates separating the three responsibilities: **parse header → verify credential → authorize action/resource**. Production systems must define exact condition ordering, audit logs, race conditions, ownership data, field-level permissions, and revocation handling.

## 7. Status and challenge: 401, 403, and 404 do not replace one another

When processing Bearer access tokens, the **HTTP status** expresses the protocol-level outcome; `WWW-Authenticate` parameters can clarify Bearer-specific issues. A JSON body, if any, does not override the actual received status.

| Situation | Typical suitable status | Header/notes |
|---|---|---|
| Endpoint requires auth, **no token sent** | `401 Unauthorized` | `WWW-Authenticate: Bearer realm="orders"` |
| Bearer token expired, revoked, or invalid | `401 Unauthorized` | Can add `error="invalid_token"` |
| Malformed Bearer request or multiple token methods | Often `400 Bad Request` for Bearer `invalid_request` per RFC 6750, case-dependent | Do not mask structural errors as resource permission errors |
| Token valid, **missing required scope** | `403 Forbidden` | Can use `error="insufficient_scope"` with required scope |
| Token has scope, **not permitted on object** | `403 Forbidden` or `404 Not Found` | Resource-existence concealment policy |
| Token valid, action permitted, resource exists | `200`/`201`/`204` or fitting result status | Authentication does not dictate business outcome status |
| Client goes through forward proxy demanding auth | `407 Proxy Authentication Required` | `Proxy-Authenticate`, not origin Bearer challenge |
| API rejects due to rate limit | `429 Too Many Requests` | May include `Retry-After`; does not mean invalid token |
| Gateway fails to reach upstream in time | `504 Gateway Timeout` | Uncertain whether origin executed operation |

### 7.1. Missing token: 401 and WWW-Authenticate

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Because this is a **protected resource**, the server informs the client that authentication is required. Under the HTTP framework, a `401` response **must** include at least one appropriate `WWW-Authenticate` challenge.

When the request supplies no authentication info, the Bearer challenge can **omit error codes**. Do not emit `invalid_token` simply because the client sent no token at all.

### 7.2. Token sent but invalid: 401 invalid_token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DA_HET_HAN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

`invalid_token` is a **Bearer error code** inside the challenge header. It can correspond to an expired, revoked, unaccepted, wrong-audience, or other verification failure. Avoid exposing details like signing key names, internal info, or user data in `error_description`.

`application/problem+json` is a structured error body option (RFC 9457). Even if the response **has no body** or a gateway returns text/HTML, the client must understand `401` and the challenge.

### 7.3. Valid token but lacking scope: 403 insufficient_scope

Client tries to edit an order using a read-only token:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CHI_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Deliver in the afternoon"}
```

The server may respond:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

Assuming the token is valid, this is an **authorization failure**, not an error where “logging in again automatically grants higher permissions.” Clients must respect permission-granting policies and avoid infinitely retrying with an under-scoped token.

`scope="orders:write"` is published by the illustrative API, not a global scope standardized by RFC 6750 for every app. Servers may refrain from exposing detailed required scopes if that info is sensitive.

### 7.4. Another Bearer error type: invalid_request

A request containing a syntactically invalid Bearer credential or simultaneously supplying credentials via multiple methods can trigger Bearer `invalid_request`. Under the RFC 6750 error model, `400 Bad Request` is the status typically recommended for this error:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Content-Length: 0

```

Do not lump every Authorization parsing error into `invalid_token` or `insufficient_scope`. Status choices should reflect error semantics and contract; always include safe fallback handling on the client.

### 7.5. 403 or 404 when the resource is outside the tenant?

Suppose Alice holds a valid token with `orders:read` yet order 913 belongs to Bob in a different tenant. The server can return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

HTTP permits servers to **conceal the existence** of forbidden resources using `404`. This is a disclosure policy, not an excuse to skip authorization. Keep status/body/logging consistent and guard against side-channel leaks.

### 7.6. Body containing a status different from response status

If the client receives:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"type":"about:blank","title":"Service Unavailable","status":500}
```

the client handles the **actual received HTTP status 503**, rather than letting `"status":500` in the body override the protocol status. Such mismatches can come from intermediaries modifying responses or implementation bugs, and should be logged for investigation.

### 7.7. Not all 2xx responses have bodies and not all 401s have JSON

- `HEAD` carries no response content, even when status is `401`.
- `204 No Content` and `304 Not Modified` carry no content to parse.
- `200 OK` signals HTTP-level outcome per endpoint semantics; data like `{"eligible":false}` can be a valid business outcome.
- `401` may or may not have an error body; `WWW-Authenticate` matters more than guessing JSON.
- `403` from a WAF may be HTML; clients must inspect the actual received `Content-Type`.

## 8. Token lifecycle: issuance, usage, expiration, revocation, and re-issuance

An access token should not be treated like a “permanent password.” Systems typically constrain **scope, audience, lifetime, and re-issuance** per the security contract.

### 8.1. Access tokens are typically shorter-lived than underlying credentials

An illustrative flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant API as Resource server
    C->>AS: Request valid access token per OAuth flow
    AS-->>C: Access token with lifetime/scope/audience
    C->>API: GET + Bearer token
    API-->>C: 200 OK
    Note over C,API: Time passes, token expires
    C->>API: GET + old token
    API-->>C: 401 + Bearer invalid_token
    Note over C: May execute allowed refresh/grant if supported
    C->>AS: Request new token per authorized mechanism
    AS-->>C: New token or denial
    C->>API: GET + new token (if issued)
```

This is a **conceptual workflow**, not a claim that every client holds a refresh token or that every `401` triggers an automatic refresh. The authorization server may require re-login, deny the grant, revoke the session, or require MFA.

### 8.2. Access tokens differ from refresh tokens

| Criterion | Access token | Refresh token |
|---|---|---|
| Purpose | Access protected resources | Request new access tokens at the authorization server when allowed |
| Primary recipient | Resource server / API | Authorization server / token endpoint |
| Normally sent via `Authorization: Bearer` to business APIs? | Yes, per Bearer token usage | **No** |
| Leakage risk | Used to call APIs within token scope | Can mint additional tokens, often longer-lasting impact |

**Never send a refresh token to a resource API** to “retry when the access token expires.” Refresh tokens must be protected and used according to dedicated protocols, rotation, and policies.

### 8.3. Token revocation is not always instantaneous

An opaque token can be checked online against a state store or introspection, helping detect invalidation promptly. A locally verified JWT may still pass signature/expiry checks if the server lacks extra mechanisms to check revocation or principal status.

Choosing **short token lifetimes, revocation mechanisms, introspection caching, sync intervals, and required permissions** is an architectural decision. Never promise “clicking logout invalidates every JWT instantly across all resource servers” unless the system actually implements that.

### 8.4. Divergence between an old token and current permissions

Suppose a token was issued with scope `orders:write` while Alice was a support agent. Later, Alice's permissions are revoked. If the resource server relies solely on old claims without checking current status/permissions as security requires, requests might still be accepted while the token remains unexpired.

Design must explicitly define **acceptable permission-revocation latency**, via short token lifetimes, policy lookups, or invalidation mechanisms. **A cryptographically valid token does not guarantee policy still allows access at call time**.

### 8.5. When a client receives 401 after a request with side effects

If a **complete HTTP 401 response** is received, per contract the request was rejected due to authentication, yet write operations still should not loop endlessly. Limit token re-acquisition and retries based on idempotency/endpoint design.

If the client **receives no response** due to a timeout or dropped connection after sending `POST`, the situation is completely different: you cannot assume the server skipped the operation. Use an **idempotency key** or query status per API contract before retrying.

## 9. Bearer security: possessing the token means capability to access

With pure Bearer tokens, protecting **token secrecy** is central. Common threats go beyond the network link between client and server.

| Threat | Scenario | Foundational mitigation |
|---|---|---|
| **In-transit eavesdropping** | Bearer token crosses plaintext HTTP | HTTPS/TLS with proper hostname/certificate verification |
| **Log leakage** | Logging full `Authorization` in proxy/app/CI logs | Redact or omit sensitive headers |
| **Token in URL** | `?access_token=...` enters history, access logs, telemetry | Use the Authorization header |
| **XSS** | Malicious script reads token accessible to JavaScript | CSP, XSS defenses, suitable token/session storage architecture |
| **Over-scoped token** | Token grants unneeded read/delete across many APIs | Least privilege, tight scope/audience |
| **Overly long-lived token** | Stolen credential stays usable long-term | Reasonable lifetime, rotation/revocation |
| **Replay** | Attacker reuses a leaked token | Protect secret; consider sender constraints when needed |
| **Wrong audience** | Token for API A accepted by API B | Verify audience/purpose |
| **Spoofed identity header** | Client sends `X-User-ID: admin` and gateway/origin trusts it | Strip/overwrite untrusted context |
| **BOLA flaw** | `orders:read` retrieves another user's order | Enforce owner, tenant, and object-level policies |

### 9.1. TLS is necessary, but does not eliminate all risks

TLS protects **confidentiality and integrity** of HTTP messages over the encrypted hop and authenticates the server if certificates/hostnames are properly checked. Never disable TLS verification to bypass certificate errors.

However, when a request reaches a TLS-terminating reverse proxy, the proxy can read the Bearer header. If the proxy forwards the request to the origin over another hop, **that hop must also be protected** per the trust model. TLS also does not protect tokens when:

- Written into logs/traces after decryption.
- Committed to source repositories or public configs.
- Extracted from a browser via XSS or malicious extensions.
- Forwarded over a redirect to an untrusted origin.
- Stolen from compromised credential storage.

### 9.2. Choosing token storage by client type

- **Backend/confidential clients:** store tokens and client secrets in a secrets manager or protected memory; avoid exposing them to frontends unnecessarily.
- **Mobile/native apps:** use platform secure storage mechanisms where appropriate; do not hard-code tokens in binaries.
- **Browser frontends:** evaluate in-memory tokens, backend-for-frontend (BFF), HttpOnly/Secure/SameSite session cookies, and XSS/CSRF mitigations by architecture. Do not treat `localStorage` as a secure vault against scripts running in the same origin.
- **CI/service workloads:** prefer short-lived credentials and managed workload identities where supported; never print tokens into build logs or artifacts.

No single token-storage approach fits every application. What matters is **reducing the number of parties able to read the token and limiting the blast radius if leaked**.

### 9.3. Bearer in browsers and CORS

If a page at `https://app.example.test` calls a cross-origin API at `https://api.example.test` and explicitly sets an Authorization header, the browser typically sends a **CORS preflight**:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

The gateway/server can return matching CORS headers, e.g.:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Preflight **only queries cross-origin policy**; it does not authenticate the user and does not authorize reading orders. The actual GET request, if sent, must still verify the token and enforce object-level authorization.

**CORS is not authorization**: cURL and many non-browser clients are not governed by CORS. When using session cookies instead of Bearer headers, evaluate CSRF because browsers may automatically attach matching cookies; HttpOnly and SameSite are distinct protective layers, not replacements for policy.

### 9.4. Do not put token details in error messages

Error responses should not contain:

```json
{
  "detail": "JWT signature check failed with secret key from config-... ",
  "token": "<ACCESS_TOKEN>"
}
```

A safer body might state only:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Internal logs can retain an incident code or technical reason under access control, yet must **redact credentials**; never log raw tokens even in debug mode.

## 10. Bearer across gateways, caches, and redirects

### 10.1. Gateways can verify before the origin

```text
Client -- HTTPS + Bearer --> API Gateway --> Orders API --> Database
                  |
                  +-- 401 if credential is invalid
                  +-- 429 if gateway rate limit triggers
                  +-- forward trusted principal/context when token is valid
```

A token-verifying gateway can emit `401` before the application receives the request. Conversely, the origin can emit `403` when the token is valid yet the order belongs to another tenant. **The same status can come from multiple layers**, so use request IDs and per-hop logs when diagnosing.

If the gateway passes context like `X-Authenticated-User`/`X-Tenant-ID` to services, it must **strip/overwrite matching headers sent by the client** and protect the gateway–origin connection. The origin must never accept identity headers from untrusted networks.

### 10.2. Caching of requests with Authorization

A response containing personal data might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
Connection: close

{"orderId":812,"customerId":"alice","state":"PAID"}
```

`private, no-store` is an example strict policy preventing private data from being stored/served by shared caches. Which directives to use depends on application requirements.

Under **HTTP caching (RFC 9111)**, shared caches obey special rules for responses to requests containing `Authorization`. Certain responses may be reused by a shared cache only when standard-compliant permissive cache directives are present. Never assume “sending Authorization means every CDN is automatically safe” or “adding `Vary: Authorization` solves everything.”

With `304 Not Modified`, caches must still enforce relevant conditions and permission policies; an ETag does not replace authentication or stop a cache from serving Alice's body to Bob if cache keys/policies are misconfigured.

### 10.3. Redirects must not leak Bearer tokens

Client is calling:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The request to `other.example.test` targets a **different origin**. The client must not automatically forward the Bearer credential there. Some libraries strip Authorization on cross-origin redirects, yet implementations vary; sensitive apps should define explicit policies and may **disable auto-redirect**.

When following `301`/`302`/`303`/`307`/`308`, method preservation/switching and body replay must also be considered, especially for `POST`. Never resend tokens and sensitive payloads to unapproved schemes/hosts/ports.

### 10.4. Proxy-Authorization is not Authorization

When a **forward proxy** demands its own credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

The client header for the proxy is `Proxy-Authorization` per the appropriate challenge, **distinct** from the resource API's `Authorization: Bearer ...`. Do not forward the resource server's access token to the proxy just because a `407` appeared; likewise, do not let proxy credentials reach the origin.

## 11. HTTP versions, framing, and transport errors

Bearer retains the same semantics across HTTP/1.1, HTTP/2, and HTTP/3 despite differences in how headers/statuses are framed:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request credential | `Authorization: Bearer ...` | `authorization: Bearer ...` in header block | Same header semantics over QUIC |
| Response status | Status line, e.g., `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| Body framing | Content-Length/chunked/connection-close per rules | HTTP/2 DATA/END_STREAM | HTTP/3 stream completion |
| Does it mean tokens are always safe? | No | No | No |

HTTP/2/3 **does not carry HTTP/1.1 reason phrases on the wire**; clients must rely on the status code. HTTP version translation at a proxy also does not alter the meaning of `Authorization`, `WWW-Authenticate`, or token scopes.

### 11.1. Transport errors differ from token errors

| Client observation | Classification |
|---|---|
| Complete response `401` + `WWW-Authenticate: Bearer` | HTTP authentication failure/challenge |
| Complete response `403` + `insufficient_scope` | HTTP authorization failure per Bearer |
| Timeout before headers arrive | Transport/timeout error, **no confirmed HTTP status** |
| Invalid TLS certificate | Secure connection setup failure, **not 401** |
| Status `200` arrived yet body was truncated | Incomplete response/stream error; payload cannot be treated as complete |
| Complete `502` or `504` response from gateway | Upstream hop error; cannot be inferred as expired token |

**Response bodies must be released** in both success and error branches according to the HTTP client used. With Java streaming handlers, close or drain the stream; with fetch, read/cancel the stream appropriately. Never read `401` and leave bodies unclosed, exhausting the connection pool.

### 11.2. Retries must distinguish authentication from idempotency

- **401 invalid_token:** may execute an allowed token-acquisition flow and retry within limits; never loop infinitely with the same token.
- **403 insufficient_scope:** proper permissions must be granted before continuing; never swap in a higher-privileged account's token to bypass policy.
- **429:** honor `Retry-After` if present, apply backoff, and cap total retries.
- **503:** may be transient; retry per contract, never assuming guaranteed success.
- **504 or timeout after POST:** the origin may have already executed the operation; require an idempotency key or status lookup before retrying.

**A valid token does not fix network failures or duplicate requests.** Authentication and idempotency are two distinct responsibilities.

## 12. Java 11+: sending Bearer tokens and reading status/challenge

The following example uses `java.net.http.HttpClient`, reading an access token **from a test environment variable**, without printing the token to console, without auto-following redirects, and consuming bodies via `BodyHandlers.discarding()`. The exercise focuses on **sending headers and interpreting outcomes**, not illustrating real token-issuance flows.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class CallApiWithBearerToken {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Test ACCESS_TOKEN is not configured.");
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
                System.out.println("Authentication challenge: " + challenges);
                System.out.println("Token missing, expired, or not accepted.");
                // Only request a new token via supported mechanism; limit retries.
            } else if (status == 403) {
                System.out.println("Request lacks appropriate permission.");
                // May be missing scope or object-level permission.
            } else if (status == 404) {
                System.out.println("Resource does not exist or is masked.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect Location/cache status.");
                // Do not automatically forward Bearer token to another host.
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP request succeeded.");
            } else {
                System.out.println("Handle per status and API contract.");
            }
        } catch (IOException e) {
            System.err.println("Connection/transport error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
        // Do not print Authorization, do not log full request headers.
    }
}
```

**Learning points:**

1. `"Bearer " + token` builds the scheme header; it does **not** verify the token on the client. The API is responsible for verification.
2. `send()` normally returns an `HttpResponse` with status `401`/`403` rather than throwing an exception just because the HTTP code is non-2xx.
3. `WWW-Authenticate` may have multiple challenges; production authentication handling needs a compliant parser, not naive comma splitting.
4. `BodyHandlers.discarding()` consumes and discards the body. It works well when only status/headers are needed for finite responses, yet **is unsuitable for draining infinite streams**.
5. `Redirect.NEVER` gives the application a chance to inspect 3xx/Location responses rather than blindly sending credentials to the next URI.
6. An environment token is still a **secret**; production requires suitable token storage/retrieval mechanisms without hard-coding real tokens.

### 12.1. When Problem Details must be parsed

If you need to read `title`, `type`, or error extensions, use a **bounded** body handler and then check:

1. Actual received HTTP status.
2. `Content-Type: application/problem+json` matching the contract.
3. Complete body and valid JSON.
4. Standard members and extensions published by the API.

Do not log raw `detail` or `requestId` alongside tokens if data could contain sensitive info. Do not rely on `detail` having fixed wording: that field can be translated/abbreviated; business logic should rely on **status, problem type, and stable error codes**.

### 12.2. JavaScript fetch example

A frontend that has been issued a token via an appropriate mechanism can call:

```javascript
async function fetchOrder(orderId, accessToken) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Valid access token required");
  }
  if (response.status === 403) {
    throw new Error("Token or principal lacks access permission");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const type = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (type !== "application/json") {
    throw new Error("Response is not JSON per contract");
  }
  return await response.json();
}
```

Standard `fetch` **does not reject merely for `401`/`403`/`500` statuses**; it resolves a response for the application to branch on. Conversely, when DNS/TLS/network fails or a redirect is blocked under `redirect:"error"`, fetch may reject with no HTTP response to read. Never label all such rejections `401`.

This is only a syntax illustration. Browsers are exposed to XSS stealing any token readable by JavaScript; **how tokens are stored and issued in browsers** must be chosen according to your threat model—never copy sample code and default to storing real tokens in `localStorage`.

## 13. cURL practice: observing Bearer and WWW-Authenticate

URLs with `example.test` are hypothetical and will not work automatically. Test only against an API/environment you are authorized to control, using test credentials.

```bash
# No token: inspect status and WWW-Authenticate.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# Send token from test environment variable.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# Same token, yet a PATCH request may demand higher permission.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Deliver in the afternoon"}' \
  https://api.example.test/v1/orders/812

# Print HTTP status only; body is still received and discarded on Unix systems.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# Inspect HEAD: no content body, yet authentication may still be required.
curl --http1.1 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

When reviewing results:

- Missing token: may receive `401` with Bearer challenge.
- Expired/wrong-audience token: may receive `401` with `invalid_token`.
- Valid token lacking scope: may receive `403` with `insufficient_scope`.
- Token has scope yet object belongs to another tenant: API may return `403` or `404` per disclosure policy.
- Valid and sufficiently privileged token: request may receive `2xx`, depending on method and business result.
- Timeout or TLS error: cURL may fail **without receiving an HTTP status**; do not treat as an invalid token.

**Note:** cURL `-v` or traces can expose the Authorization header, so never share raw logs. Do not put real tokens directly in shell commands saved to history. `$ACCESS_TOKEN` and `/dev/null` are Unix syntax; on Windows PowerShell, use the corresponding environment variable/path syntax.

### 13.1. Why not use query strings?

Avoid:

```http
GET /v1/orders/812?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: api.example.test

```

Tokens in URLs can be recorded across many log/cache/history layers or shared when links are copied. This is not a security-equivalent alternative to the Authorization header. RFC 6750 documents this method with strict warnings, yet it **should not be used in ordinary API designs**.

## 14. Common mistakes

| Confusion/mistake | Why wrong or dangerous | How to fix |
|---|---|---|
| Having `Authorization: Bearer` means authorized | Header only carries a credential, which may be invalid/expired | Verify token, then check permissions |
| All Bearer tokens are JWTs | Many tokens are opaque | Handle per profile/issuer contract |
| Decoding a JWT verifies it | Payload is unverified | Check signature/issuer/audience/expiry/type |
| Access token equals OIDC ID token | Different purpose and audience | Use the proper token for the API |
| Scope `orders:read` grants access to all orders | Scope does not check owner/tenant | Object-level authorization |
| Checking signature only while skipping audience | Tokens from another API could be accepted | Resource server checks audience |
| Unexpired token means unrevoked | Could be revoked/disabled | Design lifecycle/revocation policy |
| Sending refresh tokens to business APIs | Wrong token role | Refresh at authorization server per protocol |
| Sending tokens in URL query | Leaks easily via logs/history/analytics | Use Authorization header |
| Sending same token in query and header | Ambiguous and misuses Bearer | One method matching the contract |
| Assuming tokens in localStorage are safe from XSS | In-origin scripts can read them | Evaluate threat model, BFF/cookie/memory, and XSS defenses |
| Using CORS as permission enforcement | Non-browser clients ignore CORS | Enforce AuthN/AuthZ on the server |
| Trusting client-sent identity headers | Headers can be spoofed | Gateway strips/overwrites; origin verifies trust |
| Auto-forwarding Authorization across cross-host redirects | Token leaks to unfamiliar parties | Check Location/origin, configure redirects |
| Caching private responses as public | Leaks data between users | Proper Cache-Control, cache keys, and policies |
| `401` error missing WWW-Authenticate | Violates HTTP authentication framework semantics | Return an appropriate challenge |
| Treating every `403` as needing re-login | May be missing permission, not missing identity | Separate authorization from authentication |
| Treating `504` after POST as unexecuted | Origin may have already processed it | Idempotency/status check |
| Infinite retries after `401`/`429` | Increases load without fixing the cause | Conditional, bounded retries with backoff |

## 15. Self-check exercises

**Scenario A — No access token**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Question: What is the server asking for? Why can't you yet conclude the user lacks permission to edit orders?

**Scenario B — Expired token**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Question: Should this be handled at the authentication layer or by infinitely resending the exact same request?

**Scenario C — Valid token, lacking scope**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Question: Is this an Authorization syntax error or insufficient permission policy?

**Scenario D — Wrong audience**

```text
JWT has a valid signature, is unexpired, scope=orders:read.
aud=payments-api.
Request to orders-api: GET /v1/orders/812.
```

Question: Can orders-api trust the token just because the signature is valid?

**Scenario E — Valid scope, order belongs to another tenant**

```text
Alice has a valid access token with orders:read.
GET /v1/orders/812 in tenant shop-a -> 200.
GET /v1/orders/913 in tenant shop-b -> server returns 200 containing Bob's info.
```

Question: Which step failed? Did the token need to be forged to leak data?

**Scenario F — Token placed in URL**

```http
GET /v1/orders/812?access_token=TOKEN_TEST HTTP/1.1
Host: api.example.test

```

Question: Why is this a security risk even when the request runs over HTTPS?

**Scenario G — Payment POST timed out**

```text
Client sends POST /v1/payments with a valid Bearer token.
Gateway returns 504 after forwarding the request to the origin.
```

Question: Can you conclude the payment has not occurred? What role does the token play when retrying?

**Scenario H — Preflight succeeded**

```text
Browser sends OPTIONS with Access-Control-Request-Headers: authorization.
Gateway returns 204 and Access-Control-Allow-Headers: Authorization.
```

Question: Has it been proven that the subsequent GET request is permitted to read the order?

**Scenario I — Client holds an OIDC ID token**

```text
App logs in via OIDC and receives an ID token with aud set to the client app.
App sends the ID token via Authorization: Bearer to the orders API.
```

Question: Why should the resource API not accept that token as an access token?

**Answers and explanations:**

1. **A:** This is an authentication challenge for a protected resource. There is no principal/token yet to decide permissions on a specific order.
2. **B:** `invalid_token` indicates the credential is rejected. Only obtain a new token through a supported flow if available; cap retries.
3. **C:** `403`/`insufficient_scope` describes insufficient token permissions per contract. Do not simply fix header syntax or resend the old token.
4. **D:** No. A wrong-audience token must be rejected even with a valid signature because it was not issued for orders-api.
5. **E:** **Object-level authorization/BOLA** failed. No token forgery is needed if the backend skips tenant/ownership checks.
6. **F:** URLs are easily recorded in access logs, history, analytics, and elsewhere; TLS does not protect the token once the URL is logged. Prefer the Authorization header.
7. **G:** You cannot be sure whether the payment executed. Bearer handles authentication/permissions; **idempotency keys and status checks** enable safe retries.
8. **H:** No. CORS preflight is solely a cross-origin policy check, not an AuthN/AuthZ decision for the GET request.
9. **I:** ID tokens have an audience/purpose intended for the client to verify login, not by default as an access token for orders-api.

## 16. Checklist when using Bearer tokens

1. **Identify protected resource and action:** method/URL, principal type, and required policy.
2. **Use the right credential:** access token intended for the resource server—never substitute Basic passwords, ID tokens, or refresh tokens.
3. **Send per the proper scheme:** `Authorization: Bearer <ACCESS_TOKEN>` over a secure connection, never in query URLs.
4. **Verify before trusting:** signature/token state, issuer, audience, expiration, purpose/type, and required constraints.
5. **Do not trust a JWT merely because JSON parses:** unverified claims are not a trusted permission source.
6. **Evaluate scope and object policy:** tenant, owner, state, action-level and field-level permissions.
7. **Choose the right status:** `401` with `WWW-Authenticate`, `403` when lacking permission, `404` when hiding resource existence.
8. **Interpret challenges accurately:** `invalid_token` differs from `insufficient_scope`; never parse by naively splitting on commas.
9. **Bound token lifecycles:** lifetime, refresh/revocation, secret storage, least privilege, and audience restriction.
10. **Guard tokens against leaks:** TLS verification, never log Authorization, never hard-code, defend against XSS and client risks.
11. **Maintain gateway/proxy trust boundaries:** strip/overwrite self-declared identity headers; separate origin Authorization from Proxy-Authorization.
12. **Control redirects:** never blindly send tokens to new origins or downgrade HTTPS.
13. **Design caching properly:** private responses must never be served to the wrong users; follow cache directives and Authorization rules.
14. **Understand CORS/preflight:** cross-origin policy does not replace resource permission checks.
15. **Distinguish HTTP failures from transport failures:** timeouts/TLS errors may lack status codes; 502/504 do not prove an invalid token.
16. **Retry safely and boundedly:** new tokens via allowed flows, `Retry-After` where applicable, idempotency for write requests.
17. **Handle bodies properly:** `HEAD`/`204`/`304` have no content, error bodies may be JSON/HTML/empty; release response streams properly.
18. **Test authorization:** missing/invalid/expired/wrong-audience tokens, missing scopes, same token across tenants/objects, gateways/redirects/caches, and revoked tokens.

**Conclusion:** A Bearer token is a **credential presented by possession**, typically via `Authorization: Bearer ...` per RFC 6750. A valid token does not grant unlimited permissions: the resource server must verify **issuer, audience, lifetime, scope, and resource policies**. Final decisions depend on **subject + action + object + tenant + context**, while HTTP statuses/challenges communicate outcomes to the client. Protecting tokens via TLS, storage/logs, gateways, caches, and redirects is essential because **anyone who captures a Bearer token can exercise the permissions within that token's scope**.
