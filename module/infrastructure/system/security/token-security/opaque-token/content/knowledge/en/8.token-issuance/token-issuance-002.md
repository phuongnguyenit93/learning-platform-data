# Token Endpoint

> **Chapter:** Token issuance  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Lesson objectives:** Understand the function of the Authorization Server's **token endpoint** in OAuth 2.0, how a Client requests an access token, and how the server verifies the grant before issuing an **opaque access token**. After this lesson, learners can explain requests/responses, error handling, scope/audience/lifetime constraints, and relationships with introspection, revocation, and caching, while identifying points that require protection when designing systems.

## 1. What is the token endpoint?

The **token endpoint** is the **Authorization Server (AS)** interface that an OAuth Client calls to request an access token based on a valid **authorization grant** or based on Client authentication credentials for an allowed grant. This is the point where the AS turns an authorization decision into an access token usable at a Resource Server (RS).

According to [RFC 6749, section 3.2](https://www.rfc-editor.org/rfc/rfc6749#section-3.2), the token endpoint is used to obtain an access token and may be used to obtain a refresh token. In OAuth 2.0, the Client sends a token request using **HTTP POST**. Standard parameters are encoded as **application/x-www-form-urlencoded** in the request body; some extension grants have additional specific parameters.

Conceptual example:

~~~text
Client --(POST grant + Client authentication nếu cần)--> Token endpoint / AS
Client <--(access_token, token_type, expires_in, scope...)-- Token endpoint / AS

Client --(Authorization: Bearer opaque-token)--> Resource API / RS
RS --(introspection nếu cần)--> Authorization Server
~~~

Three distinct responsibilities must be distinguished:

| Role | Responsibility |
|---|---|
| **Client** | Proves the right to request a token, receives the token, and uses it within the granted scope |
| **Token endpoint / AS** | Verifies Client, grant, and policy; generates token; persists state; returns issuance response |
| **Resource Server** | Verifies token when receiving API requests, checks scope/audience and permissions on resources |

**Do not send an access token to the token endpoint to ask an RS to serve resources.** Access tokens are used to call Resource APIs; the token endpoint handles **issuing or replacing tokens** under the corresponding grant. The token endpoint is also **not the introspection endpoint**: introspection serves authorized parties checking token status, typically an RS.

### 1.1. Why is the token endpoint especially critical for opaque tokens?

An opaque access token is a value whose internal structure the RS must not read on its own to determine validity or permissions. The token endpoint at the AS must ensure that after issuance:

- The token value is sufficiently unpredictable and protected as a credential.
- Granted permissions (scope), target API (audience), associated Client/subject, and lifetime are recorded consistently.
- The AS has a trusted source of state so **introspection** can verify the token.
- Revocation or expiration events can cause the token to be rejected per policy.
- The RS does not receive broader permissions than what the AS issued, including during caching or when the AS experiences errors.

If the token endpoint returns success before the AS has persisted token state, the RS may be unable to verify the newly issued access token. Therefore, token issuance decisions, state persistence, and post-issuance lookup capability must be designed together.

## 2. The token endpoint in OAuth 2.0 flows

Depending on the grant, the Client may go through the authorization endpoint flow before calling the token endpoint. A typical example with **Authorization Code + PKCE**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server

    U->>C: Yêu cầu truy cập chức năng
    C->>A: Authorization request (scope, resource, PKCE challenge)
    A->>U: Xác thực và lấy ủy quyền khi cần
    U-->>A: Cho phép theo chính sách
    A-->>C: Authorization code qua redirect đã đăng ký
    C->>A: POST token endpoint: code + code_verifier
    A->>A: Xác minh Client, code, PKCE, policy
    A-->>C: Opaque access token và thông tin cấp token
    C->>R: API request + Bearer access token
    R->>A: Introspection (cache miss)
    A-->>R: active, scope, audience, exp...
    R->>R: Xác minh token và quyền tài nguyên
    R-->>C: Dữ liệu hoặc lỗi phù hợp
~~~

In the **client_credentials** flow, the Client can call the token endpoint directly without an authorization code and without a user consent step on each issuance. With **refresh_token**, the Client uses a previously AS-issued refresh token to request a new access token.

**The token endpoint does not authenticate the user itself in every grant.** How the Client obtains the right to request a token depends on the specific authorization mechanism; for example, an authorization code reflects a prior authentication/authorization process, whereas client_credentials relies on the application's identity and permissions.

## 3. Endpoint address, HTTP method, and format

### 3.1. Discovering the token endpoint via trusted configuration

An AS may publish metadata through **OAuth 2.0 Authorization Server Metadata** per [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414). Example illustrative fields:

~~~json
{
  "issuer": "https://auth.example.vn",
  "authorization_endpoint": "https://auth.example.vn/oauth2/authorize",
  "token_endpoint": "https://auth.example.vn/oauth2/token",
  "introspection_endpoint": "https://auth.example.vn/oauth2/introspect",
  "revocation_endpoint": "https://auth.example.vn/oauth2/revoke",
  "grant_types_supported": [
    "authorization_code",
    "refresh_token",
    "client_credentials"
  ],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

This is only an example; supported methods depend on the AS. The Client must know and trust the **issuer** as well as how metadata is retrieved. **Do not select a token endpoint from a URL specified arbitrarily by an untrusted request**, as this could lead to sending an authorization code, refresh token, or Client secret to an attacker's server.

Typically, the endpoint is deployed over HTTPS. **TLS** is critical because the token endpoint handles data that can be directly abused: authorization codes, refresh tokens, Client authentication credentials, and new access tokens.

### 3.2. Structure of a token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread
~~~

This is a condensed example to show how the body is sent; an actual **confidential** Client must authenticate to the AS using its registered method, such as Basic, private_key_jwt, or mTLS. Do not deploy client_credentials with only an unauthenticated client_id.

HTTP notes:

- Use **POST**; do not place grants, codes, or refresh tokens in the query string.
- For standard grants, the body is normally **application/x-www-form-urlencoded** per protocol requirements.
- Authenticate the Client using a registered mechanism; avoid placing the Client secret in the body when a safer method is available and supported by the AS.
- Limit request size, processing time, and retry attempts.
- Use JSON in successful token responses per OAuth 2.0; do not require the Resource Server to decode an opaque token to understand this data.
- Protect token responses from unintended caching and from logs containing credentials.

### 3.3. Core parameters

| Parameter | Meaning | Notes |
|---|---|---|
| **grant_type** | Identifies the grant being used | Value must be supported by the AS and allowed for the Client |
| **code** | Authorization code of the authorization_code grant | Code must be unexpired, unused, and bound to the right Client |
| **redirect_uri** | Redirect URI associated with the authorization code | Must satisfy matching constraints with the code issuance request when applicable |
| **code_verifier** | PKCE secret used at the code exchange step | AS must verify it against the recorded code_challenge |
| **refresh_token** | Credential to request a new access token | Only used in refresh_token grant; bound to the right Client/grant |
| **scope** | Requested scope or restriction on permissions requested | Must not self-expand already authorized permissions |
| **resource** | Target resource in the RFC 8707 extension | AS must verify the resource is permitted for the Client and grant |
| **Client authentication** | Proof of Client authentication | Depends on Client type and registered method |

Not every grant uses every parameter. For instance, client_credentials has no **code** or **code_verifier**, while refresh_token does not use the old authorization code.

## 4. Authorization Code + PKCE at the token endpoint

Authorization Code is typically used with applications having an interactive user. **PKCE** per [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) protects the authorization code from being exchanged for a token by a party lacking the corresponding **code_verifier**.

### 4.1. Before calling the token endpoint

The Client has initiated the authorization request and sent **code_challenge** along with its method (typically **S256**) to the authorization endpoint. The AS authenticates/authorizes per policy and returns an authorization code via a valid redirect URI.

An authorization code is **not an access token**. It is a short-lived credential bound to the Client, redirect URI, PKCE, and authorization context. The code must have a short lifetime and be single-use only.

### 4.2. Code exchange request

Example public Client sending a request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE_ONCE&
redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&
client_id=order-web&
code_verifier=VERIFIER_EXAMPLE_NOT_A_REAL_SECRET
~~~

Line breaks are added purely for readability; the actual body is a valid form-encoded string. The **code_verifier** in the example is only a placeholder and does not satisfy PKCE length and entropy descriptions for real execution.

If the Client is **confidential**, it must perform Client authentication according to its registered method. **PKCE does not by itself replace Client authentication** when Client authentication is required.

### 4.3. Checks that must occur at the AS

1. **Grant permitted:** Client registered authorization_code and is not locked.
2. **Valid code:** code was issued by the AS, is unexpired, unused, and bound to the right Client.
3. **Redirect URI:** satisfies required checks per authorization request and registration.
4. **PKCE:** AS computes and compares the value from code_verifier against the original code_challenge, using an allowed method.
5. **Consent and permissions:** code reflects allowed permissions; do not issue scope or audience exceeding the authorization context.
6. **Policy state:** user/Client/grant has not been disabled during the transition between steps.
7. **Single-use:** successful code exchange prevents the code from being reused; concurrent processing must protect this.

Example: an attacker intercepts the authorization code but lacks the right code_verifier. The token endpoint must reject the code exchange request rather than treating a seemingly valid code as sufficient.

**Do not reuse a code** once a previous request has already exchanged it successfully. If the Client times out after the server completes the code exchange, do not design an “always-succeed retry” mechanism that breaks the single-use guarantee.

## 5. Client Credentials at the token endpoint

The **Client Credentials grant** is appropriate when an application or service accesses an API using its own identity and permissions. No end user is assumed in each request.

Example of a **reporting-service** permitted to read aggregated data from **orders-api**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

Here:

- The Client must be of an eligible type to use client_credentials and **be authenticated**.
- The AS determines whether the Client is permitted to request **orders:read:aggregate** and the **orders-api** resource.
- The token may attach the corresponding **client_id**; it does not always have a **sub** that is a user ID.
- Lifetime is set per policy, e.g. 5 minutes; the Client can request a new token via client_credentials when needed.
- In this grant, the AS normally **does not issue a refresh token**; RFC 6749 recommends not including refresh_token in a client_credentials response.

If the Client requests **payments:execute** while the registry only permits reading reports, the AS must reject or issue an appropriate subset of permissions per policy, **never self-escalating permissions based on input**.

Do not issue a token with a system-wide audience just so a service can easily call multiple APIs. With multiple RSs, issuing separate tokens per resource/scope limits damage if a token is leaked.

## 6. Refresh Token grant at the token endpoint

An access token has a usage lifetime. If the Client was issued a **refresh token** by the AS, it can use the refresh token to request a new access token without repeating the entire interactive authorization step, within policy limits.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_PLACEHOLDER&
client_id=order-web
~~~

Line breaks are for presentation; actual requests must follow the registered submission method and Client authentication. **Client ID in the request does not replace Client authentication** for a confidential Client.

The AS must verify:

- The refresh token exists, is still valid, is unrevoked, and is permitted for use at the token endpoint.
- The refresh token was issued to the **right Client** and cannot be used cross-Client.
- Grant/subject/session and security constraints continue to meet policy.
- The new token's scope/audience **does not exceed previously authorized permissions**; any further restricting requests must be valid.
- If **refresh token rotation** applies, the old token is invalidated per rules and the new token is issued consistently.
- For sender-constrained tokens, binding proof must be verified according to the corresponding mechanism.

A response may include both a new access token and a new refresh token:

~~~json
{
  "access_token": "n5Q9v1D8r6L3w2A7p4E",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "NEW_REFRESH_TOKEN_IF_ISSUED"
}
~~~

**Not every refresh returns a new refresh_token**; that depends on the AS and policy. If rotation is active, the Client must store the new value securely and not reuse the old refresh token.

In applications with many concurrent requests, **single-flight/locking during refresh** should be used: if 20 requests all detect that the access token is about to expire, only one flow requests a new token, and the remaining flows use the valid shared result. This avoids racing with refresh token reuse detection mechanisms.

**A refresh token must not be sent to a Resource API** in the role of an access token. It is a token re-issuance credential, typically having different protection requirements and lifecycle from an access token.

## 7. What does a successful token response contain?

Sample response for an opaque access token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "R7x9mQ3p2V6aT4wK8sN5",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

According to [RFC 6749, section 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1):

| Field | Meaning |
|---|---|
| **access_token** | Credential the Client uses to access the Resource Server; required in a successful issuance response |
| **token_type** | Token type indicating how to present the token; required, e.g. Bearer |
| **expires_in** | Expected lifetime in seconds of the access token; recommended |
| **refresh_token** | Credential to request a new token when the AS decides to issue it; optional and not present in every grant |
| **scope** | Granted scope; required to be returned when the granted scope differs from the requested scope per OAuth 2.0 standard |

**Bearer** is how the Client uses the token per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), not an assertion that the token is a JWT. The **access_token** string can be an opaque reference token.

The response body is **not** where the Resource Server obtains metadata directly: the Client can see expires_in or scope, but the Resource Server must verify the token via a trusted source, such as introspection. Do not trust expiration/scope data sent alongside an API request by the Client.

With **sender-constrained tokens**, the token type and presentation method may differ. For instance, the DPoP profile per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) uses token type **DPoP** for DPoP-bound access tokens. Do not hardcode that every token is presented as Bearer when the AS has enabled this binding mechanism.

### 7.1. Granted scope can be smaller than requested scope

A Client might request **orders:read orders:write**, while the AS only allows **orders:read**. When policy allows issuing a smaller permission set, the response must inform the Client of the **actual granted scope**. The Client must not infer that scopes in the request were automatically granted.

Similarly, the **resource** parameter is only a request regarding where the token will be used. The AS must verify and bind audience based on Client/grant permissions; do not issue tokens for all APIs simply because the Client requested it.

### 7.2. Why not cache token responses?

The response contains an access token and possibly a refresh token, both of which are credentials that can be abused if exposed. RFC 6749 requires responses containing tokens and sensitive information to carry **Cache-Control: no-store**, along with **Pragma: no-cache** to protect across compatible caching mechanisms.

Reverse proxies, API gateways, browser logs, APM, error reporting, and monitoring systems must be prevented from recording raw tokens, Client secrets, or refresh tokens. You can log **request ID, verified Client ID, grant_type, error type, and processing duration**, but do not log token values.

## 8. How does the token endpoint issue an opaque token?

The **opaque** format does not mandate a single byte layout. A common design is a **random reference token**: the AS generates an unpredictable string, stores state information in a trusted store, and then returns this string to the Client.

### 8.1. Internal decision flow inside the AS

~~~mermaid
flowchart TB
    A["POST /token"] --> B["Xác thực Client khi yêu cầu"]
    B --> C{"Grant hợp lệ, được phép?"}
    C -->|"Không"| E["Trả lỗi OAuth"]
    C -->|"Có"| D["Kiểm tra subject/consent/grant policy"]
    D --> F{"Scope và audience được phép?"}
    F -->|"Không"| E
    F -->|"Có"| G["Chọn TTL và sender-binding nếu cần"]
    G --> H["Sinh opaque token khó đoán"]
    H --> I["Lưu trạng thái nhất quán, chống cấp trùng"]
    I --> J{"Lưu thành công?"}
    J -->|"Không"| E
    J -->|"Có"| K["200 + access_token + token_type + expires_in"]
~~~

The AS needs to ensure appropriate **issuance and state persistence**. If a token has been returned to the Client yet the RS cannot verify it because the data has not been written, the system will produce hard-to-diagnose errors.

### 8.2. Generating a secure opaque string

For random reference tokens:

- Use a **CSPRNG** (cryptographically secure pseudorandom number generator), avoiding sequential IDs/timestamps as tokens.
- Choose sufficiently strong entropy per the risk model; **128 bits** is a design threshold often considered for random tokens, and many systems use **256 bits**.
- Ensure records are not overwritten when a token/lookup key collision occurs.
- Do not expose the raw token in logs, URLs, metadata, or public cache keys.
- Protect the state store and consider storing a lookup value derived using **hash/HMAC** instead of plaintext tokens when appropriate.

A token that looks random does not prove it has good entropy; what matters is **the token generation source and how it is managed**.

### 8.3. Illustrative state record

~~~yaml
token_record:
  lookup_key: "<protected-token-lookup-key>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_reference: "<grant-id>"
  policy_version: "orders-v3"
~~~

This is an **illustrative schema**, not a standard OAuth schema. The AS may store data differently, yet it must still provide a trusted mechanism for the RS to verify.

The AS must handle expiration times, revocation states, and policy changes consistently; once a token expires or is revoked, subsequent introspection must yield an inactive result per contract.

## 9. Scope, audience, lifetime, and binding are decided at the token endpoint

To issue tokens following the **principle of least privilege**, the AS must examine multiple constraint sources, not just read parameters sent by the Client.

| Attribute | Issuance condition | RS verification on use |
|---|---|---|
| **Client** | Registered, active, and using an allowed grant | When needed, receives trusted client_id from introspection |
| **Subject** | Derived from grant or verified identity | Uses appropriate principal to apply resource policy |
| **Audience/resource** | Within the set of RSs the Client/grant is allowed to use | Token is intended for the exact API receiving the request |
| **Scope** | Does not exceed approved request, Client limits, and RS limits | Is scope sufficient for the HTTP method/operation? |
| **TTL** | Chosen per risk, grant, Client, and token protection | Do not accept expired tokens |
| **Binding** | If using mTLS/DPoP, proof and configuration are valid | Verify the presenting party truly possesses the matching key/certificate |
| **Status** | AS marks active upon valid issuance and successful persistence | Introspection or trusted source confirms current validity |

### 9.1. Permission restriction example

Client **order-web** requests:

~~~text
requested_scope = "orders:read orders:write payments:execute"
requested_resource = "payments-api"
~~~

Yet registry and authorization only allow:

~~~text
client_allowed_scopes = ["orders:read", "orders:write"]
grant_authorized_scopes = ["orders:read"]
client_allowed_resources = ["orders-api"]
~~~

The AS **must not issue payments:execute** or a token intended for **payments-api**. For an out-of-scope resource request, the AS should reject per appropriate rules; if out-of-bounds scopes are present, the AS must likewise not expand permissions. When only scope is an issue, depending on standard and policy it may reject or issue a narrower scope set and report it accurately.

### 9.2. TTL is an AS decision

A token with **expires_in = 900** is understood by the Client as having a lifetime of about 900 seconds at issuance, **not a guarantee that it will definitely remain valid at every point prior**. The AS may revoke a token early due to credential exposure, permission changes, or security events.

There is no single mandatory TTL for all access tokens. A system may use shorter lifetimes for sensitive payment operations, but must measure impact on re-issuance frequency, token endpoint load, and Client experience.

## 10. How does the token endpoint differ from introspection and revocation?

All three endpoints may belong to the AS, yet serve different purposes:

| Endpoint | Typical caller | Purpose | Typical data |
|---|---|---|---|
| **Token** | OAuth Client | Request a new access token from an eligible grant | grant_type, code, refresh_token, Client authentication |
| **Introspection** | Resource Server or party authorized by AS | Query token state and metadata for verification | token; response active, scope, aud, exp... if present |
| **Revocation** | Client or party authorized per policy | Request token invalidation | token to revoke, Client authentication when required |

Introspection example per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=R7x9mQ3p2V6aT4wK8sN5&token_type_hint=access_token
~~~

The AS may return:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**active** is the required field of an RFC 7662 response; fields like **aud, scope, exp** may be optional. The RS must still verify audience/scope/resource permissions per policy, and must have a trusted contract if required fields are not returned.

**The token endpoint does not grant authority to skip checks at the RS.** A validly issued token may still lack sufficient scope, have the wrong audience, or lack permission on a specific order.

### 10.1. Role of introspection caching

The RS may cache introspection results to reduce network latency. However, caching **active = true** can retain stale state when the AS revokes a token. Therefore, token issuance and the Resource Server must agree on **maximum cache TTL, token lifetime, and revocation detection targets**.

Principle when introspection provides a trusted **exp**:

~~~text
positive_cache_ttl <= min(
    max_cache_ttl_by_policy,
    time_remaining_until_exp
)
~~~

Subtract an appropriate clock margin and check **exp** when making decisions. If the AS does not return exp, the RS must not assume the token lives forever; it must apply the agreed TTL and trust policy.

**An introspection timeout error does not mean the token has expired.** The RS must fail closed when no valid result is available, returning an appropriate infrastructure error instead of granting access on its own.

## 11. Token endpoint errors: understand accurately to handle properly

When a request is invalid or fails grant/policy checks, the AS returns an OAuth 2.0 error response. Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Common OAuth 2.0 error codes:

| Error | Typical meaning | Example |
|---|---|---|
| **invalid_request** | Missing/wrong parameter or malformed request | Missing grant_type, invalid duplicate parameter |
| **invalid_client** | Client authentication failed or Client unrecognized | Wrong Client secret, invalid assertion |
| **invalid_grant** | Grant invalid, expired, already used, or mismatched Client | Used code, revoked refresh token |
| **unauthorized_client** | Client not permitted to use the grant | Public Client requesting client_credentials when disallowed |
| **unsupported_grant_type** | AS does not support the grant_type | An unenabled extension grant |
| **invalid_scope** | Requested scope invalid, unknown, inappropriate, or out of permitted scope | Requesting out-of-policy scope |
| **invalid_target** | Requested resource/audience invalid under the relevant extension | Requesting an access token for a prohibited resource |

**invalid_target** is tied to extensions such as [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) and is not in RFC 6749's core error list. Specific implementations may have extension errors, but must maintain accurate semantics and contracts.

### 11.1. HTTP 400 and 401

Many token endpoint errors are **400 Bad Request**. For **invalid_client**, the AS may return **401 Unauthorized** and must include an appropriate **WWW-Authenticate** when the Client attempted authentication via an HTTP Authorization header per standard requirements. Do not assume all OAuth errors are 401 or treat a 401 at the token endpoint the same as a 401 when the RS receives an expired access token.

**An invalid grant is not a Resource API error.** The Client needs to fix the request, redo the authorization flow, or handle credential state according to the specific cause. Infinitely retrying a used authorization code or a revoked refresh token is both futile and creates load on the AS.

### 11.2. Distinguishing verification errors from issuance rejections

If the **policy store, token store, or data needed to verify a grant is unavailable**, the AS must not guess permissions and issue a token. The system should deny issuance following the **fail closed** principle, return an appropriate protocol/infrastructure error, and log it operationally without leaking sensitive information.

Do not return details such as “user-X has been locked” or “refresh token is exact but bound to tenant-Y” to a Client unauthorized to know. Monitoring metadata can be more detailed but must be protected.

## 12. Protecting the token endpoint from abuse

The token endpoint has the power to mint new credentials, so it requires **protocol**, **policy**, and **operational** controls.

### 12.1. Typical risks

| Risk | Scenario | Defense |
|---|---|---|
| **Guessing Client secret** | Trying many credentials at the token endpoint | Strong authentication, rate limiting, monitoring, secret rotation |
| **Authorization code theft** | Another party tries to exchange an intercepted code | PKCE, short-lived code, single-use, Client/redirect binding |
| **Refresh token reuse** | Old token replayed after rotation | Client binding, rotation/replay detection, or sender-constraint |
| **Overly broad permission issuance** | Client injects admin scope/another resource | Validate scope/audience against registry and grant |
| **Predictable tokens** | Generating tokens from timestamps/IDs | CSPRNG, sufficiently strong entropy, collision handling |
| **Response leakage** | Proxies/logs save access or refresh tokens | TLS, no-store, redaction, telemetry control |
| **Cross-node grant replay** | Two concurrent requests exchange one code | Persist and consume code atomically |
| **AS issues token before persisting state** | Client receives token while RS introspect sees inactive | Transaction/durable write before success response |
| **AS overload** | Clients refresh en masse simultaneously | Rate limit, demand-driven autoscaling, jitter, backoff |
| **Policy store outage** | Unknown what Client is permitted to do | Fail closed; do not issue broad permissions by default |

### 12.2. Client authentication and PKCE serve different purposes

**Client authentication** proves the Client's identity per the method required by the AS; for example, secret, private_key_jwt, or mTLS. **PKCE** binds the authorization code to the party that initiated the authorization request, helping prevent code theft.

PKCE is especially important for public Clients, where a Client secret cannot be relied upon as confidential proof. Yet a confidential Client must still perform Client authentication when required by the AS; PKCE must not be treated as a reason to skip that check.

### 12.3. Sender-constrained tokens

When the threat model carries high bearer token replay risk, the AS can issue sender-constrained access tokens:

- **mTLS** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): token can be bound to a Client certificate.
- **DPoP** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449): token is bound to a Client key and requires proof of key possession.

The Resource Server **must verify the corresponding proof/binding when the token is used**. Having the token endpoint merely record binding metadata without the RS verifying proof does not prevent replay.

## 13. Pseudocode for an opaque-token-issuing token endpoint

The code describes the processing flow at a policy level. It **is not production-ready code** and does not replace a trusted OAuth 2.0 library, database transactions, or standard grant verification mechanisms.

~~~python
def handle_token_request(req, now):
    # 1. Kiểm tra HTTP/form và xác định Client trong ngữ cảnh tin cậy.
    if req.method != "POST" or not valid_form_request(req):
        return oauth_error("invalid_request")

    client = authenticate_or_identify_client_as_required(req)
    if client is None or not client.active:
        return oauth_error("invalid_client")

    grant_type = req.form.get("grant_type")
    if not grant_type:
        return oauth_error("invalid_request")
    if grant_type not in client.allowed_grants:
        return oauth_error("unauthorized_client")

    # 2. Áp các kiểm tra chuẩn riêng cho từng grant.
    # authorization_code: code, redirect binding, PKCE, single-use
    # refresh_token: ràng buộc Client, expiry, rotation và quyền còn hiệu lực
    # client_credentials: Client auth và quyền của service
    grant_context = validate_grant_atomically(
        grant_type, req, client, now
    )
    if grant_context is None:
        return oauth_error("invalid_grant")

    # 3. Chỉ cấp resource và scope trong chính sách được chứng minh.
    audience = select_allowed_resource(
        requested_resource=req.form.get("resource"),
        client=client,
        grant=grant_context
    )
    if audience is None:
        return oauth_error("invalid_target")  # Khi hỗ trợ RFC 8707.

    scopes = compute_authorized_scopes(
        requested=req.form.get("scope"),
        client=client,
        grant=grant_context,
        audience=audience
    )
    if scopes is None:
        return oauth_error("invalid_scope")

    # 4. Thời hạn và sender-binding theo mức rủi ro.
    ttl = select_access_token_ttl(
        client=client, grant=grant_context,
        audience=audience, scopes=scopes
    )
    if ttl <= 0:
        return oauth_error("invalid_grant")

    binding = enforce_sender_constraint_if_required(
        client, req, grant_context
    )

    # 5. Sinh một opaque reference token khó đoán.
    raw_token = secure_random_token(entropy_bits=256)
    lookup_key = protected_lookup_key(raw_token)

    # 6. Lưu metadata trong giao dịch nhất quán.
    record = {
        "lookup_key": lookup_key,
        "client_id": client.id,
        "subject": grant_context.subject_if_any,
        "audience": audience,
        "scope": scopes,
        "issued_at": now,
        "expires_at": now + ttl,
        "status": "active",
        "sender_constraint": binding
    }

    persist_token_and_grant_updates_atomically(record, grant_context)

    # 7. Chỉ phản hồi khi trạng thái token đã được lưu thành công.
    return oauth_token_success(
        access_token=raw_token,
        token_type=token_type_for_binding(binding),
        expires_in=ttl,
        scope=serialize_scope(scopes),
        cache_control="no-store",
        pragma="no-cache"
    )
~~~

**Distinguish what has been simplified:** Client authentication may occur before identifying the grant; codes/refresh tokens are typically managed via transactions with differing rules; if state persistence fails, one cannot return 200 and assume the token is valid. When supporting refresh token rotation, the transaction must protect invalidating the old token and issuing the new token. Verifying mTLS/DPoP requires standards-compliant cryptographic proof checks, not just a Boolean flag.

## 14. Operating the token endpoint at high load and across regions

A token endpoint can become a bottleneck if thousands of Clients request tokens or refresh tokens at the same moment. Key operational questions:

1. **Throughput:** how many requests/second can the AS handle per grant?
2. **Latency:** what are token request p50/p95/p99 latencies and the infrastructure error rate?
3. **Re-issuance frequency:** do short token TTLs cause too many Clients to refresh simultaneously?
4. **Consistency:** can a newly issued token be introspected immediately from another node/region?
5. **Sensitive data:** do logs, proxies, and traces scrub codes, refresh tokens, Client secrets, and access tokens?
6. **Duplicate issuance:** can the same authorization code or rotated refresh token be reused across nodes?
7. **Policy version:** do AS nodes use the same registry and scope/audience limits?
8. **Store outages:** does the AS halt issuance safely if it cannot write token records?

Reduce load by having Clients **proactively rotate tokens ahead of expiration with jitter**, avoiding simultaneous refreshes, and reusing valid tokens within their granted scope. Also protect the token endpoint with timeouts, rate limits, circuit breakers for dependencies, scaling capability, and monitoring.

**Do not infinitely increase access token TTL solely to reduce token requests**, because a longer lifetime expands the window during which a stolen token can be used. Balance token lifespan, revocation capability, introspection caching, and legitimate access needs.

### 14.1. Operational signals to measure

- Requests/s, tokens successfully issued, requests rejected by **grant_type** and Client.
- Distribution of **invalid_client**, **invalid_grant**, **unauthorized_client**, **invalid_scope**, and resource/audience errors.
- Token endpoint, policy lookup, token state store, and cryptographic operation latencies.
- Refresh token rotation/reuse detection rate, frequency of authorization code replay.
- Active token count, distribution of issued TTLs, scopes, and audiences.
- Latency between token issuance and RS introspection verification readiness.
- Latency between token revocation and all RSs rejecting per target.
- TLS configuration, Client authentication, assertion signing key, or DPoP proof errors.

Logs should contain **verified Client ID, error code, grant_type, permitted audience, request ID, and processing duration** at the necessary data level. Do not log raw tokens, authorization codes, refresh tokens, or secrets verbatim.

## 15. Complete example: Client requests a token and calls a Resource API

Suppose **reporting-service** is registered with the AS using the **client_credentials** grant, permitted only to call **orders-api** and read aggregated data.

**Step 1 — Request token:**

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <reporting-service-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

**Step 2 — AS checks:** Client authentication is valid; Client is allowed to use client_credentials; scope and resource belong to the permitted set. The AS generates a random reference token, persists metadata, and sets lifetime.

**Step 3 — AS responds:**

~~~json
{
  "access_token": "g9Z3v6K2m8Q4s5T1p7X",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read:aggregate"
}
~~~

**Step 4 — Client calls API:**

~~~http
GET /reports/orders/summary HTTP/1.1
Host: api.example.vn
Authorization: Bearer g9Z3v6K2m8Q4s5T1p7X
~~~

**Step 5 — RS verifies:** orders-api calls introspection or uses a valid metadata cache, then verifies the token is active, unexpired, has the right audience, sufficient scope, and passes policy on the report data. The RS does not trust a **scope** self-attached by the Client in the API request.

**Step 6 — Outcome:** if all conditions match, the API returns aggregated data. If the token lacks scope or has the wrong audience, the RS rejects with an appropriate authentication/authorization response per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).

This scenario demonstrates the relationship: **the token endpoint decides permission issuance**, whereas **the Resource API decides acceptance and permission enforcement on a specific request**.

## 16. Token endpoint test matrix

| Scenario | Expected outcome |
|---|---|
| Request uses GET instead of POST | Not processed as a valid token grant |
| Missing grant_type | **invalid_request** error |
| grant_type unsupported by AS | **unsupported_grant_type** |
| Client not permitted to use grant | **unauthorized_client** |
| Confidential Client authenticates incorrectly | **invalid_client**, standard-compliant HTTP/challenge |
| Authorization code nonexistent/used/expired | **invalid_grant** |
| PKCE code_verifier mismatch | Reject code exchange |
| Authorization code used concurrently on two nodes | At most one valid use per policy |
| Redirect binding mismatch | Reject code exchange |
| Refresh token bound to another Client | Reject |
| Rotated refresh token replayed | Execute reuse detection per policy |
| Requested scope exceeds granted/Client-permitted permissions | Do not issue excess scope |
| Audience/resource outside Client's range | Do not issue token for that resource |
| Client Credentials with no user | Do not assign a fake user subject |
| Issuing token with defined TTL | expires_in and stored expiry consistent |
| Newly issued token introspected immediately | AS returns appropriate trusted state |
| CSPRNG generates token colliding on lookup key | Do not overwrite record; handle collision safely |
| Token state store cannot persist | Do not return successful token |
| Client uses token at RS with wrong audience | RS rejects |
| Token revoked early | New introspection does not confirm active |
| AS/RS cache holds stale state | Within designed TTL/revocation budget |
| Token endpoint response contains credentials | Has no-store, telemetry redacted |
| Public Client lacks securely stored secret | AS enforces appropriate Client/grant mechanism, PKCE where relevant |
| DPoP/mTLS binding unproven | Reject per policy; RS must also verify binding on use |

Testing must cover concurrency, multiple regions, policy changes, and boundary times for codes/refresh tokens/expiry, because permission bugs often surface only under concurrent state changes.

## 17. Design and implementation checklist

- [ ] Token endpoint has an HTTPS address obtained by the Client from trusted issuer config/metadata.
- [ ] Only processes grants via HTTP POST with proper body formatting.
- [ ] Client is identified and authenticated per Client type/registered method.
- [ ] Each grant has its own validator: authorization code, PKCE, refresh token, client_credentials.
- [ ] Authorization codes are short-lived, single-use, and bound to the right Client/redirect/PKCE.
- [ ] Refresh tokens are bound to Client/grant, with rotation or protection mechanisms per policy.
- [ ] Issued scopes do not exceed Client, subject/grant, and resource permissions.
- [ ] Audience is selected per resource and policy; tokens usable for every API by default are not issued.
- [ ] Access token TTL fits risk level, has clear bounds, and cannot be extended by the Client.
- [ ] Reference opaque tokens are generated via CSPRNG with strong entropy, with protected lookup/storage.
- [ ] Token state is persisted consistently before returning success; introspection can verify immediately per contract.
- [ ] Token response accurately states access_token, token_type, expires_in, scope when needed, and is protected from caching/logs.
- [ ] mTLS/DPoP token binding, if enabled, is checked at both issuance and token use.
- [ ] invalid_client/invalid_grant/invalid_scope errors and infrastructure errors are properly distinguished.
- [ ] Tokens are not issued when unable to verify grant or durably write state data.
- [ ] Rate limiting, error monitoring, replay protection, retry policy, and anomalous issuance detection are in place.
- [ ] RS enforces introspection, audience, scope, expiry, revocation, and resource permissions per contract.
- [ ] End-to-end tests cover new issuance, refresh, revoke, caching, and AS outage scenarios.

## 18. Review questions

1. How does the token endpoint differ from the authorization endpoint, introspection endpoint, and revocation endpoint?
2. Why is a syntactically valid POST request insufficient for the AS to issue a token?
3. Which constraints does Authorization Code + PKCE require the AS to verify upon code exchange?
4. Do Client Credentials necessarily represent a logged-in user? Why or why not?
5. At which endpoint is a refresh token used, and may it be passed to a Resource API?
6. Why must the token endpoint not grant a scope or audience merely because the Client included them in the request?
7. Which fields belong in a successful OAuth 2.0 response and which appear only under specific conditions?
8. How must the AS persist state for a newly issued opaque access token so the RS can introspect it?
9. Why is relying solely on active=true insufficient to allow API access to every resource?
10. When the token endpoint cannot write a token record, is it safe to return the access token first and persist later?
11. How does invalid_grant differ from invalid_client and a 503 error due to AS unavailability?
12. When an active token is revoked at the AS, how does introspection caching affect the Resource Server?

**Key takeaway:** The **token endpoint** is where the Authorization Server turns **authorization proof and policies** into an access token with **bound Client, subject, scope, audience, lifetime, and state**. When issuing **opaque access tokens**, the AS must also protect the token value and maintain a trusted state source so the **Resource Server can introspect and reject tokens that are no longer valid**. Ensuring security requires connecting **proper issuance**, **proper verification**, and **proper permission enforcement on each resource**.

## Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, grants, responses, and errors.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE and code_verifier/code_challenge.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): endpoint discovery and AS metadata.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token state verification at the RS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP-bound tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access tokens at the RS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
