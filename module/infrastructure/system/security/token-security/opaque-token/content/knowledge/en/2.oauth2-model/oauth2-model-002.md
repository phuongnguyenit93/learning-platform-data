# Resource Owner

When an application wants to read a user's protected photos, work calendar, or documents, that application needs a mechanism to be **granted limited access** without having to receive the user's password. In OAuth 2.0, the **resource owner** is the entity with the authority to grant access to a protected resource. Understanding this role properly is the foundation for designing authorization flows, managing access scopes, and verifying access tokens, especially when a system uses **opaque access tokens**.

## 1. Who is the resource owner?

According to the OAuth 2.0 role model (RFC 6749), a *resource owner* is an entity capable of granting access to a protected resource. If that entity is a person, the OAuth specification refers to them as an *end-user*.

Examples:

- A user allows a photo editing application to read the photos they have permission to manage.
- An employee allows a meeting calendar application to view their work schedule, within organizational policy limits.
- An administrator authorized by an organization grants an application access to certain work data.

The word **owner** emphasizes **the authority to grant access**, not necessarily legal ownership of the data or administrative rights over the server storing the data. A user may only have permission to manage a subset of resources; the permissions they can grant to an application are correspondingly limited. In enterprise systems, organizational policy may restrict or replace direct approval by individual users.

### Distinguishing the four roles

| OAuth 2.0 Role | Main function | Example in a photo system |
| --- | --- | --- |
| **Resource owner** | Has authority to grant access to resources | User who has a photo library |
| **Client** | Application requesting and using access permissions | Photo editing application |
| **Authorization server (AS)** | Authenticates when needed, evaluates policy, and issues tokens | `auth.example` |
| **Resource server (RS)** | Stores/serves protected APIs and checks request permissions | `api.photos.example` |

These are **logical roles**. One product may perform multiple roles, yet responsibilities must still be distinguished. In particular, **the resource owner is not the resource server**: the user decides or holds authority over granting permissions; the API is where access control is enforced.

## 2. How does the resource owner participate in the authorization process?

Consider a third-party photo editing application needing to read a photo collection:

1. **The Client requests a specific permission**, such as `photos.read`, and specifies the intended API if the authorization server supports audience binding.
2. **The resource owner is directed to the authorization server** via a browser or supported authorization interface. The authorization server authenticates the user if needed and evaluates relevant policies.
3. **The resource owner approves or denies** the request if the flow requires interactive consent. The authorization server may apply previously granted permissions or administrative policies, so a consent screen is not shown every time.
4. When the request is valid, **the authorization server issues a short-lived authorization code** to the client in the Authorization Code flow.
5. **The Client exchanges the code for an access token** by proving the right to use the code; public clients use PKCE to bind the transaction. The authorization server decides which permissions, lifetime, and target audience the issued token carries.
6. **The Client sends the access token to the resource server**. The resource server checks the token and decides whether the request for the specific resource is allowed.

```mermaid
sequenceDiagram
    autonumber
    actor RO as Resource owner
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>B: Điều hướng yêu cầu ủy quyền
    B->>AS: client_id, scope, state, PKCE challenge
    AS->>RO: Xác thực / xin chấp thuận nếu cần
    RO-->>AS: Chấp thuận hoặc từ chối
    alt Được phép
        AS-->>B: Chuyển hướng kèm authorization code
        B-->>C: Callback chứa code và state
        C->>AS: Đổi code + code_verifier
        AS-->>C: Opaque access token
        C->>RS: Yêu cầu API + Bearer token
        RS->>AS: Introspection của token
        AS-->>RS: active, scope, sub, aud, exp (nếu có)
        RS-->>C: Dữ liệu nếu đủ quyền
    else Bị từ chối
        AS-->>B: Phản hồi lỗi access_denied
    end
```

In this flow, **the resource owner grants or serves as the basis for determining permissions**, but **does not issue access tokens themselves and does not directly check every API call**. Those two tasks belong to the authorization server and the resource server. The final decision is always bound by system policies.

### Authorization, authentication, and consent are three different concepts

- **Authentication:** identifying who the user interacting with the authorization server is. Authentication can use a password, passkey, MFA, or an existing login session.
- **Authorization:** deciding what a client is allowed to do on which resources, according to system policy and the resource owner's authority.
- **Consent:** the user's act of agreeing to a specific request, when required. Consent is one factor in an authorization decision, **not automatically sufficient to override other policies**.

OAuth 2.0 focuses on **access delegation**. An access token is not by default proof of user login for the client. If the client needs to authenticate user identity in a standard way, **OpenID Connect (OIDC)** is typically used with an ID token and corresponding checks.

## 3. Example: resource owner grants permission to read photos

Suppose:

- User `user-42` is the resource owner for photo `photo-001` in the system.
- Client `photo-editor` wants to **read** that photo, without needing to edit or delete it.
- The authorization server is `https://auth.example`.
- The resource server serves the API `https://api.photos.example`.

The client sends the user to an authorization endpoint, using Authorization Code and PKCE:

```http
GET /authorize?response_type=code&client_id=photo-editor&redirect_uri=https%3A%2F%2Feditor.example%2Fcallback&scope=photos.read&state=RANDOM_STATE&code_challenge=PKCE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

Here, `state` helps the client correlate the response with the initial transaction and defend against request forgery attacks; `code_challenge` is a value derived from `code_verifier` according to PKCE. The values above are illustrative only; in practice they must be generated and verified properly according to the standard.

After the user consents and all policies permit it, the authorization server redirects back to `redirect_uri` with `code` and `state`. The client checks `state`, then sends `code` and `code_verifier` to the token endpoint. An example response:

```json
{
  "access_token": "Kp7rP4v8xQ...opaque...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "photos.read"
}
```

This access token string is **opaque**: the client and resource server must not infer `user-42`, `photos.read`, or expiration from the characters inside it. The token value must be kept secret because a **Bearer** token can be used by any party holding it, as long as the token remains valid and accepted by the API.

The client calls the API:

```http
GET /v1/photos/photo-001 HTTP/1.1
Host: api.photos.example
Authorization: Bearer Kp7rP4v8xQ...opaque...
```

The resource server performs introspection to the authorization server over a protected channel, using an authentication method accepted by the authorization server. An illustrative request per RFC 7662:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic BASE64_RS_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=Kp7rP4v8xQ...opaque...
```

Illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "photo-editor",
  "sub": "user-42",
  "scope": "photos.read",
  "aud": "https://api.photos.example",
  "exp": 1893456000
}
```

Fields other than `active` depend on the authorization server configuration and the contract between systems; they are not guaranteed to always appear in every introspection response. `exp` is the expiration timestamp in Unix seconds, not remaining seconds. The example above depicts a structurally valid response, not a real token.

The resource server needs to verify:

1. The result comes from a **trusted authorization server** over a valid connection and authentication method; `active` must be `true`.
2. The token was issued **specifically for this API** (e.g., `aud` matches `https://api.photos.example`) per the system's audience verification contract. A token intended for another API must not be treated as valid just because it is `active`.
3. Scope contains the required permission, such as `photos.read` for a read operation.
4. The principal represented by `sub` and other authorization information **is allowed to read the specific photo `photo-001`** according to resource-level authorization policy.
5. The token has not expired, has not been revoked, and additional API constraints are satisfied. The authorization server may already reflect expiration or revocation via `active`, but the resource server must still enforce the constraints it is responsible for checking.

Important point: **`active: true` does not mean "allow every request"**. A valid token with `photos.read` issued for a different user or different API must still be rejected at the corresponding resource. If the response lacks metadata needed for verification, the API must have an equivalent verification mechanism per the designed contract; it must not allow by default.

## 4. Scope, audience, and actual permissions of the resource owner

Three concepts are often confused:

| Concept | Question it answers | Illustration |
| --- | --- | --- |
| **Resource owner's permissions** | Which resources is this principal allowed to manage? | `user-42` has permission to view `photo-001` but not private photos of `user-99` |
| **Scope of access token** | What types of actions is the client authorized to perform? | `photos.read` allows reading, not deleting |
| **Audience of access token** | At which service is the token intended to be used? | `https://api.photos.example` |

The permission decision can be envisioned as the intersection of conditions:

```text
Cho phép đọc ảnh =
    token còn hiệu lực
    AND token dành cho API ảnh
    AND token có scope photos.read
    AND chủ thể có quyền đối với ảnh cụ thể
    AND chính sách bổ sung đều thỏa mãn
```

Scope is a **limit on delegated permissions**, not a license to access every record in the system. A user cannot grant an application more permissions than the authority they hold. Conversely, a user might have permission to edit photos yet only consent to granting `photos.read`; the client still cannot edit.

When multiple users or organizations coexist (*multi-tenant*), the resource server must also verify tenant, ownership relationships, sharing, admin roles, and object-level permissions. Avoid assuming that every request carrying the same `sub` or same scope has permission on every resource within a tenant.

## 5. Are resource owner, subject, and client always the same?

**No.** The three concepts answer three different questions:

- **Resource owner:** who has the authority to grant access?
- **Subject (`sub`):** which identity/principal does the token describe, according to the semantics defined by the authorization server?
- **Client (`client_id`):** which application received the authorization and is using the token?

In flows where a user grants permissions to a third-party application, `sub` usually represents that user. However, one cannot assume `sub` is always the legal owner of every record, or that `client_id` is the resource owner. Cases where an administrator grants permissions per organizational policy, tokens represent a service, or multi-level delegation relationships exist require clearly defining **who performs the action, on whose behalf, and which object is accessed**.

In the **Client Credentials** flow, the client typically accesses resources under its own control or according to a pre-existing agreement with the authorization server; there is no interactive consent step from a user for each token issuance. Therefore, one should not try to force a "user who clicked consent" onto every OAuth 2.0 access token.

## 6. Revoking permissions: what can the resource owner do?

When a user stops trusting the `photo-editor` application, they can withdraw permissions on the connected-applications management page, if the system provides this feature. From a design perspective, distinguish:

| Action | Meaning | Impact the system must handle |
| --- | --- | --- |
| Deny an authorization request | Do not create a new authorization for that request | Client receives an appropriate error response, e.g., `access_denied` |
| Revoke a granted delegation | Client can no longer continue accessing under those permissions | Authorization server invalidates related tokens/grants per policy; refuses issuing new tokens if no permissions remain |
| Access token expires | Current token is no longer valid after `exp` | Resource server rejects expired token; client needs a flow to obtain a new token when permitted |
| Revoke/change permission on a photo | User is no longer allowed to read a specific photo | Resource server must check current resource permissions, even when the token has not expired |

**It cannot be assumed that deleting the application on a device will automatically revoke all tokens.** Revocation must be performed in the authorization system, such as through a permissions management UI or token revocation mechanism if supported (RFC 7009). If the authorization server marks a token as inactive, introspection typically returns:

```json
{
  "active": false
}
```

The authorization server may not provide further details for an invalid token to avoid information disclosure. The resource server must deny access in this case.

### Introspection caching introduces revocation latency

Calling introspection on every request checks fresh status, but increases latency and creates dependency on the authorization server. Caching `active: true` results reduces load, but allows a revoked token to **continue being accepted until the cache entry expires**.

A practical design needs to:

- Bound cache TTL by **token expiration time** and an internal maximum threshold: `TTL <= min(exp - now, maxCacheTTL)` when `exp` is present, while also accounting for clock skew. If `exp` is missing, explicit rules must be used rather than caching indefinitely.
- Consider shorter TTLs or cache invalidation mechanisms when near-real-time revocation is required; sensitive operations may introspect directly.
- If introspection errors or times out, **do not guess that the token is valid**. Only use valid unexpired cached results when policy permits; when no valid proof exists, deny access (fail closed) for protected APIs.
- Design timeouts, connection pools, retry limits, and monitoring so an authorization server incident does not create a request storm or bottleneck the entire API.

Caching is a trade-off between performance and freshness of revocation state. The resource owner has the right to withdraw delegation, but **when the resource server stops accepting the token depends on the state distribution and verification mechanism**.

## 7. Common design mistakes

| Mistake | Why it is dangerous | How to handle it |
| --- | --- | --- |
| Client asks for the resource owner's password | Exposes credentials and breaks authorization boundaries | Use Authorization Code + PKCE; avoid the Resource Owner Password Credentials grant (ROPC), which is prohibited under OAuth 2.0 Security BCP (RFC 9700) |
| Treating "clicked consent" as permission to access all data | Consent does not override organizational policies or ACLs | Check permissions on each individual resource |
| Checking only `active` | A valid token may be for another API or lack scope | Check audience, scope, principal, and specific conditions |
| Treating opaque tokens like JWTs or inferring from the token string | Opaque strings have no reliable public claim format | Use introspection or lookup/verification mechanisms provided by the AS |
| Using one user's token for another user's request | Leads to cross-user or cross-tenant access | Bind tokens to context and resource policies |
| Caching introspection results for too long | Permission revocation takes effect with delay | Bounded TTL and appropriate invalidation mechanism |
| Logging Bearer tokens or putting them in URLs | Anyone reading the token can forge requests | Transmit via `Authorization` header over HTTPS; mask tokens in logs |
| Granting overly broad scopes upfront | High impact if token leaks or client is compromised | Request least privilege, display clear purpose, only grant needed scopes |

Using PKCE, matching `state`, strictly validating redirect URIs, and using HTTPS help protect the authorization flow. These measures **do not replace** the resource server checking resource access permissions.

## 8. Points to keep consistent when designing the system

In a system using opaque access tokens, **the contract between the authorization server and resource server** should be clearly defined: introspection endpoint and authentication method, required fields (e.g., `sub`, `scope`, `aud`, `exp`), how to identify the principal, how to check resource permissions, caching policy, and behavior when introspection is unavailable.

At the same time, the consent interface needs to clearly present **which application is requesting what permissions, what types of resources are accessed, and where permissions can be withdrawn**. Organizational authorization policies and the resource owner's permissions must align with what the access token actually allows.

From there, responsibilities can be cleanly separated: **the resource owner is the basis of authority**, the authorization server establishes and issues delegated permissions, and the resource server **verifies tokens and enforces permissions on each request**. This is the core relationship between the resource owner role in OAuth 2.0 and using opaque tokens with introspection.

### Related standard documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** defines the four roles and authorization flows.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** PKCE mechanism protecting authorization code exchange.
- **RFC 7662 — OAuth 2.0 Token Introspection:** interface for checking token status and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** mechanism for requesting token revocation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current security guidelines, including not using ROPC.
