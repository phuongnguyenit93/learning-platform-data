# Core Terminology

## 1. The Big Picture

In **OAuth 2.0**, an application calling an API typically sends an **access token** to prove that it has been granted permission to access a specific resource. With an **opaque access token**, the token string does not carry a structure that the application or API can read on its own to extract permission information. The API usually has to ask the **Authorization Server** via **token introspection** to find out whether the token is still valid and within what scope it is allowed to be used.

For example, a task management app receives the token `opq_R4x8...` and calls `GET /v1/tasks`. The API does not infer permissions from the characters `R4x8`; the API verifies the token, checks the `tasks:read` permission, and only then returns data.

Points to distinguish right from the start:

- **Opaque** describes how the token string is viewed: the recipient does not decode or interpret token content to decide access rights on its own.
- **Bearer** describes how the token is used: anyone possessing the token can present it for access, within the limits of applicable policies. An opaque token is often a bearer token, though the two concepts are not synonymous.
- **JWT** is a token format with a structured claims layout. A JWT access token can be verified locally by the API if sufficient information and appropriate policies exist; an opaque access token usually requires a verification mechanism on the token-issuing server side.

## 2. Participants in OAuth 2.0

| Term | Meaning | Example in a task management system |
|---|---|---|
| **Resource Owner** | The entity authorized to grant access to a protected resource; usually a user, though not every OAuth flow directly involves a user. | The user who owns the task list. |
| **Client** | The application requesting authorization and using an access token to call resources. The word “client” in OAuth refers to a role, not necessarily a browser. | Web application or backend service. |
| **Authorization Server (AS)** | Server that authenticates/authorizes via an appropriate flow, issues tokens, and may provide introspection and revocation. | `https://auth.example.com`. |
| **Resource Server (RS)** | Server hosting resources and checking access tokens before serving requests. | API `https://api.example.com`. |
| **Protected Resource** | Data or functionality requiring valid permissions to access. | `GET /v1/tasks`, `POST /v1/tasks`. |

A system may combine AS and RS in the same product, yet **token-issuing responsibility** and **API-protecting responsibility** remain distinct. In the `client_credentials` flow, a client can request a token representing the application itself; in that case, do not assume `sub` is always an end-user ID.

## 3. Terminology on Tokens and Token Issuance

| Term | Definition and key notes |
|---|---|
| **Access Token** | Authorization credential presented by the client to the RS. It can be constrained by time, permission scope, target resource, and other policies. |
| **Opaque Token** | A token whose content/format is not interpreted by the party using it. Can be a random string used to look up an AS-side record or a proprietary format understood by the AS. **Does not mean by default that the token is encrypted**. |
| **Reference Token** | One implementation of an opaque token: the token string acts as a reference key to state and metadata held by the token-issuing system. Not every opaque token must be implemented via a reference token storage table. |
| **Bearer Token** | A token whose mere presentation suffices as proof of possession under the Bearer mechanism (RFC 6750). Therefore, it must be protected against theft, exposure in logs, and transmission over insecure channels. |
| **JWT (JSON Web Token)** | A JSON claims format protected by signature or encryption per configuration. Signed JWTs in JWS form typically have three dot-separated parts; having three parts does not automatically guarantee the token is valid. |
| **ID Token** | An OpenID Connect token representing information about the authentication event and user for the client. **Do not use an ID token instead of an access token to call APIs**. |
| **Refresh Token** | A token used by the client at the AS to request a new access token when permitted. Do not send refresh tokens to the RS as access tokens. |
| **Authorization Grant** | The mechanism a client uses to obtain an access token, such as Authorization Code with PKCE or Client Credentials. The grant determines *how to request a token*, not whether the token must be opaque or JWT. |
| **Token Endpoint** | The AS endpoint receiving token issuance/exchange requests, typically via `POST` and requiring client authentication if appropriate for the client type and flow. |
| **Token Lifetime / TTL** | The duration for which a token can be accepted. An expired token is no longer valid, though a token **can be revoked before expiration**. |

**Two independent axes:** opaque/JWT speaks to **format and interpretability**; bearer/sender-constrained speaks to **how token possession is proven**. Thus one may encounter JWT bearer tokens, opaque bearer tokens, and tokens bound to clients, such as via mTLS or DPoP.

## 4. Introspection: Asking the AS About Token Status

**Token introspection** (RFC 7662) is an interface for the RS or an AS-authorized party to send a token to the AS and receive metadata about the token. This is the common verification method for opaque access tokens.

| Term | Meaning |
|---|---|
| **Introspection Endpoint** | The AS API receiving the token to check, such as `POST /oauth2/introspect`. |
| **Introspection Request** | Request containing the `token` parameter; may send `token_type_hint` to hint the token type. This hint does not replace actual checking by the AS. |
| **Introspection Client Authentication** | Mechanism for authenticating the RS/introspection caller to the AS, e.g., Basic authentication with dedicated credentials, mTLS, or an AS-supported method. This credential **differs from the user's access token**. |
| **Introspection Response** | JSON data returned by the AS, having at least the `active` attribute. Other metadata depends on the AS and information disclosure policy. |
| **`active`** | Boolean indicating the AS evaluates the token as active at the time of checking. `false` typically covers unknown, expired, revoked tokens, or those unacceptable per AS policy. |

Illustrative example, using fictitious addresses and values:

```http
GET /v1/tasks HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R4x8_example
```

The RS calls the AS over an HTTPS connection and authenticates itself to the introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_R4x8_example&token_type_hint=access_token
```

If the token is active, the AS *may* return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "iat": 1893452400
}
```

If the token is inactive, the typical response is:

```json
{
  "active": false
}
```

The AS has the right to restrict returned information. The RS must not assume every field in the example always exists or has the same data shape across all providers; it must rely on the integration contract with the AS. In practice, introspection requests must be protected with TLS, the RS must be authorized to call the endpoint, and token/credential contents must not be written into public logs.

## 5. Decoding the Meaning of Core Metadata

| Field / term | Correct understanding and usage |
|---|---|
| **`active`** | Token status confirmed by the AS. `true` is a necessary condition for APIs using introspection, **not yet a decision permitting every operation**. |
| **`scope`** | List of granted permission scopes; in OAuth it is usually a space-separated string of items, e.g., `tasks:read tasks:write`. Scope names are defined by system convention. |
| **`aud` / Audience** | Resource or resource group the token targets; can be a string or an array depending on the AS. The RS must verify the token was issued for its API if the integration policy uses audience. |
| **`iss` / Issuer** | Identifier of the AS that issued the token. Useful when the system connects to multiple ASs or requires matching a trusted issuer. |
| **`sub` / Subject** | Identifier of the subject associated with the token. Can represent a user or another subject; avoid guessing solely from the identifier string. |
| **`client_id`** | Identifier of the OAuth client granted the token; not synonymous with `sub`. Can be used for safe-identifier logging and application-specific policies. |
| **`token_type`** | Token type announced by the AS, usually `Bearer`. The system must process according to supported token types. |
| **`exp`** | Expiration time in Unix time in **seconds**, not milliseconds. Limits token validity and usually serves as the ceiling for introspection cache duration. |
| **`iat`** | Issuance time (issued at), also typically using Unix time in seconds. |
| **`nbf`** | Time when the token begins to be accepted (not before), when the AS provides this metadata. |
| **`jti`** | Token identifier if provided by the AS; do not assume every token has `jti` or that `jti` is the opaque token string itself. |

**Scope differs from Role/Permission:** `tasks:write` is a scope label granted to the OAuth client in the token's context. `admin` might be a user's role inside the application. When the API protects a specific record, the RS may need to check **ownership and business policies** as well: having `tasks:read` does not guarantee permission to read another person's tasks.

**Audience differs from Scope:** `scope=tasks:read` indicates the granted *action/scope*; `aud=https://api.example.com` indicates *which API* the token targets. A billing API should not accept a token intended solely for the tasks API, even if a scope name overlaps.

## 6. Lifecycle and Security Concepts

| Term | Purpose / note |
|---|---|
| **Expiration / Expiry** | The token naturally expires over time. The AS usually reflects this via `active=false` when introspected after expiration. |
| **Token Revocation** | The act of making a token no longer accepted before expiration, usually through an AS-supported revocation mechanism (see RFC 7009). Effect at the RS may be delayed if the RS cached prior results. |
| **Introspection Cache** | The RS temporarily stores verification results to reduce latency and load on the AS. Caching `active=true` for too long extends the time the RS continues trusting a recently revoked token. |
| **Cache TTL** | Lifetime of cached results. Should be short, bounded by the token's remaining lifetime and the system's permission/revocation update requirements. |
| **Fail Closed** | When the RS cannot verify the token and has no still-trusted cached result, the RS refuses to process the protected request. This is the safe default behavior for sensitive APIs. |
| **Availability / Fault Tolerance** | Degree to which the API remains operational when AS/introspection experiences latency or errors. Mitigate load with bounded caches, timeouts, circuit breakers, and AS redundancy; never treat a token as valid simply because the AS errored. |
| **Replay / Token Theft** | An attacker obtaining a bearer token can try reusing it before the token loses validity. HTTPS, log restriction, short-lived tokens, minimal audience/scope, and sender-constrained tokens help reduce risk. |

When using caching, the storage duration of an active record can be bounded conceptually as:

```text
TTL_hieu_luc = min(TTL_chinh_sach_RS, exp - thoi_diem_hien_tai)
```

The formula applies only when `exp` is present and is a valid timestamp. If the AS does not return `exp`, the RS must have its own sufficiently cautious policy; never default to infinite caching. Agree on how to handle negative caching (`active=false`), scope changes, token revocation, and clock skew.

## 7. Connecting the Terms into an API Request

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Xin access token theo grant được hỗ trợ
    AS-->>C: opaque access token
    C->>RS: GET /v1/tasks + Bearer token
    RS->>AS: POST introspection (RS xác thực)
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra trạng thái và chính sách API
    alt Token hợp lệ và đủ quyền
        RS-->>C: 200 OK + dữ liệu
    else Token không hợp lệ hoặc thiếu quyền
        RS-->>C: 401 hoặc 403 phù hợp
    end
```

The diagram only summarizes the token issuance and API calling phases; user authentication, browser redirects, and PKCE steps in the Authorization Code flow are omitted.

For a `GET /v1/tasks` request, the RS can make decisions in order:

1. Receive the access token via a supported mechanism, usually from the `Authorization: Bearer ...` header. Do not accept a token just because it looks like a random string.
2. Obtain a trusted introspection result, from the AS or a cache still valid and compliant with policy.
3. Require `active=true`; verify issuer, audience, token type, and expiration per the API's security contract.
4. Check for the `tasks:read` scope; if accessing someone else's data, continue checking record-level permissions.
5. Only return data after all necessary conditions have been met.

**Distinguishing common HTTP errors:**

- `401 Unauthorized`: missing token or unacceptable token; Bearer APIs should provide an appropriate `WWW-Authenticate` header, e.g., `Bearer error="invalid_token"` for wrong/expired tokens.
- `403 Forbidden`: token was accepted but lacks permission for the operation, e.g., missing `tasks:write`; with Bearer, the `insufficient_scope` error can be used.
- `503 Service Unavailable`: a reasonable choice when the RS temporarily cannot check the token because the introspection service failed; do not interpret infrastructure errors as `active=false`. Exact behavior depends on API policy.

## 8. Misconceptions to Eliminate

| Misconception | Accurate understanding |
|---|---|
| “An opaque token is an encrypted token.” | Opaque refers to interpretability by the recipient; the string may just be a random value referencing AS-side state. |
| “Opaque tokens must always be stored in a database.” | Storing reference tokens is a common implementation style, not a mandatory requirement of the opaque definition. |
| “`active=true` means access to every API.” | The RS must still check audience, scope, and resource access policies. |
| “Having a scope guarantees permission to read all data.” | Scope is only one authorization layer; business policies and per-resource permissions still need to be checked. |
| “Access tokens are the same as ID tokens.” | Access tokens are for accessing resources; OpenID Connect ID tokens serve clients receiving authentication info. |
| “Opaque tokens are safe even if exposed.” | A stolen opaque bearer token can still be reused while valid. |
| “Once a token is revoked, every API blocks it immediately.” | Introspection caches at RSs can create lag; appropriate TTLs and invalidation mechanisms must be specified. |
| “JWTs never need to call the AS; opaque tokens must always call the AS on every request.” | Checking mechanisms depend on system design; JWTs may need extra state lookups and opaque tokens can use controlled caching of introspection results. |

## 9. Check Your Understanding

**Scenario A.** An RS receives an opaque token; introspection returns `active=true` and `scope="tasks:read"` while `aud` is intended for the billing API. Should the RS allow calling `GET /v1/tasks`? **No**, if policy requires audience for the tasks API: an active token is not enough for use on the wrong target resource.

**Scenario B.** A token grants `tasks:read`, yet the user tries calling `POST /v1/tasks` requiring `tasks:write`. What is the reasonable outcome? **403 Forbidden** with appropriate insufficient-permission details, after confirming the token is valid.

**Scenario C.** The AS just revoked a token, but the RS cached `active=true` for a few minutes. What can happen? The RS may continue accepting the token until the cache expires or is invalidated. Thus cache TTL is part of security and fault-tolerance requirements.

**Scenario D.** AS introspection does not respond, and the RS has never seen the token. Should it be allowed through to avoid disruption? **No** for protected resources: deny/handle as a temporary error and apply recovery mechanisms per design.

## 10. Standard Documents for Further Reference

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, authorization grants, and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and error handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection endpoint, and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation requests.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): one way of representing access tokens with JWT for comparison with opaque tokens.

**Point to remember:** When using opaque access tokens, the RS must verify token status via a trusted source, and then decide access rights itself based on **scope, audience, and business policies**. Status, permissions, expiration, revocation, and caching are closely related concepts with distinct responsibilities.
