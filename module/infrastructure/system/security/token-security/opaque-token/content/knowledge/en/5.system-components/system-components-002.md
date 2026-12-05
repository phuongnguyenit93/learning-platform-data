# Authorization Server Role in Architecture

## 1. Which Component Is the Authorization Server?

In OAuth 2.0 architecture, the **authorization server** (**AS**) is the component that receives and processes authorization flows, **issues access tokens** to clients, and enforces authorization policies. In a system using **opaque access tokens**, the AS also typically maintains token state and provides a **token introspection** service so Resource Servers can check whether a token is currently active.

For example, the inventory management application `inventory-web` needs to call the API `GET /api/items`. The AS authenticates the parties according to the grant used, determines the `inventory.read` permission, the Inventory API audience, and the lifetime, and then returns an access token. The Inventory API is the **Resource Server (RS)**: it cannot read permissions from the opaque string and must check the token via introspection or a trusted stateful mechanism agreed upon with the AS.

Distinguishing roles in a request:

| Component | Primary Responsibility | What Should Not Be Assumed |
| --- | --- | --- |
| **Resource Owner** | The subject that owns or has authority to grant access to the resource, usually a user | Not every grant involves an end user |
| **Client** | Requests and presents the access token to the API | The Client does not verify on its own that a token is valid in place of the RS |
| **Authorization Server** | Processes authorization and issues tokens, applies policies, manages issuance state | The AS does not implicitly decide permissions on individual business records |
| **Resource Server** | Verifies the token and enforces access policies at the API | `active: true` does not mean access to all data is permitted |
| **Identity Provider (if any)** | Assists in authenticating user identity | The IdP is not necessarily in the same process/system as the AS |

OAuth 2.0 defines **delegated resource access authorization**; when a client needs to authenticate a user and obtain login information in a standard way, **OpenID Connect (OIDC)** adds mechanisms such as the ID token. An access token does not replace an ID token.

In this lesson of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, the focus is on how the authorization server operates so that opaque tokens are issued, introspected, scope/audience-restricted, expired, and revoked securely, while reducing system latency and failure points.

## 2. Placing the AS in the Architecture Diagram

~~~mermaid
flowchart LR
    U[Người dùng / dịch vụ]
    C[OAuth Client]
    A[Authorization Server]
    I[Identity Provider, nếu có]
    S[(Token / Grant Store)]
    R[Resource Server: Inventory API]
    B[(Dữ liệu nghiệp vụ)]

    U --> C
    C -->|Xin quyền / lấy token| A
    A <-->|Xác thực người dùng khi cần| I
    A <-->|Lưu và tra trạng thái| S
    C -->|Bearer opaque token| R
    R -->|Introspection qua kênh đáng tin cậy| A
    R -->|Kiểm tra quyền trên dữ liệu| B
~~~

There are **two communication paths** to distinguish:

1. **Issuance path:** the client communicates with the AS to be issued an access token according to a valid grant, such as Authorization Code + PKCE or Client Credentials.
2. **Resource path (usage and verification):** the client sends the token to the RS; the RS queries the AS via introspection if needed and then decides whether the request is permitted.

Whether the AS, IdP, and Token Store reside within the same application or are separated into multiple services is a deployment decision. The boundary of responsibility still needs to remain clear: **the AS states the status and granted permissions of a token; the RS enforces permissions on specific endpoints and data objects**.

### Trust Boundaries

- The client and data provided by the client must not be trusted by default. The AS must verify `client_id`, the client authentication method if required, the grant, redirect URI, scope, and other constraints.
- The RS only queries **the configured introspection endpoint of a trusted AS**; it does not take the introspection URL from the token or from the client's request.
- Introspection is **server-to-server communication over HTTPS**; the AS must authenticate and authorize the caller querying the token.
- The AS may trust an IdP for identity authentication, but must determine the token issuance policy and appropriate grant bindings. Do not use unverified login data as the basis for granting permissions.
- Introspection results must be restricted to the appropriate RS and must not disclose more sensitive metadata than needed for access.

## 3. Logical Components Inside the AS

An authorization server implemented for opaque tokens can be divided into the following functional parts:

~~~mermaid
flowchart TD
    AE[Authorization endpoint] --> PE[Policy và consent]
    AE --> CS[Authorization code store]
    TE[Token endpoint] --> CV[Grant + client validator]
    TE --> TS[Token service]
    CV --> PE
    CS --> CV
    TS --> DS[(Token / Grant Store)]
    IE[Introspection endpoint] --> RV[RS authenticator / authorizer]
    RV --> DS
    RE[Revocation endpoint, nếu hỗ trợ] --> RCV[Client / token validator]
    RCV --> DS
    CR[(Client Registry)] --> AE
    CR --> CV
    CR --> RV
    CR --> RCV
~~~

| Logical Component | Main Task | Key Security Points |
| --- | --- | --- |
| **Client Registry** | Stores clients, redirect URIs, grants, maximum scopes, allowed authentication methods | Do not accept arbitrary redirect URIs; manage client credential lifecycles |
| **Authorization endpoint** | Handles authorization requests, login/consent if needed, issues authorization codes | Protect `state`, redirect URI, one-time codes, and PKCE |
| **Policy/Consent** | Computes the actually granted permissions from request, user, client, and organizational policy | Do not automatically grant all scopes requested by the client |
| **Token endpoint** | Exchanges codes/refresh tokens or processes other grants to issue tokens | Authenticate the client when appropriate; verify grant bindings |
| **Token service** | Generates unpredictable opaque tokens, sets scope, audience, lifetime, subject | Use a CSPRNG; restrict scope and lifetime |
| **Token/Grant Store** | Looks up tokens, revocation/expiration status, related grants and sessions | Consistency, data protection, backup control |
| **Introspection endpoint** | Returns token status and necessary metadata per RFC 7662 | Serve only authorized RSes; do not disclose excessive data |
| **Revocation endpoint** | Receives token revocation requests per RFC 7009 when supported | Verify the client, handle state consistently |
| **Audit/Monitoring** | Logs issuance, verification, revocation, and system error events | Do not write raw bearer tokens/secrets to logs |

This is a **design model**, not a list of physical services or mandatory endpoints of every Authorization Server. For example, OAuth 2.0 does not require all ASes to support introspection, revocation, or a single way of storing tokens.

## 4. Endpoints an Authorization Server Commonly Provides

The paths below are **examples**. OAuth 2.0 specifies protocol behavior and does not require endpoints to have fixed path names.

| Endpoint / Capability | Who uses it? | Purpose | Protocol Basis |
| --- | --- | --- | --- |
| `/oauth2/authorize` | Browser via client | User performs the authorization step; issues an authorization code | OAuth 2.0, RFC 6749 |
| `/oauth2/token` | Client | Exchanges code, uses client credentials, or refresh token to obtain a token | OAuth 2.0, RFC 6749 |
| `/oauth2/introspect` | RS or authorized caller | Queries the AS about token validity and metadata | RFC 7662, **optional extension** |
| `/oauth2/revoke` | Authorized client | Revokes a token according to policy | RFC 7009, **optional extension** |
| `/.well-known/oauth-authorization-server` | Client/RS or trusted configuration tools | Publishes AS metadata, endpoints, and supported capabilities | RFC 8414, **if implemented** |

For an RS using opaque tokens, it is necessary to know the exact introspection address, RS authentication method, metadata fields provided by the AS, and error behavior. These values must come from **trusted configuration or a verified metadata discovery mechanism**, not arbitrary data controlled by the token sender.

### Distinguishing Client Authentication from RS Authentication

A client can be a **public client** (such as a browser/mobile app) unable to keep a secret, or a **confidential client** (such as a backend service) with a reliable authentication method. Meanwhile, **a Resource Server calling introspection is a separate caller**, typically requiring credentials and permissions dedicated strictly to introspection.

Do not place `introspection_client_secret` in the browser. Do not indiscriminately reuse a single credential for all RSes; issuing separate credentials helps control query permissions, limit blast radius upon exposure, and support auditing.

## 5. How the AS Processes Opaque Access Token Issuance Requests

Example for an application with a user using **Authorization Code + PKCE**, a common grant in modern OAuth 2.0:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant ST as Token Store
    C->>C: Sinh state, code_verifier, code_challenge
    C->>AS: /authorize + client_id + scope + PKCE
    AS->>U: Xác thực và xin consent nếu cần
    U-->>AS: Hoàn thành bước ủy quyền
    AS-->>C: Authorization code (qua redirect URI hợp lệ)
    C->>AS: /token + code + code_verifier
    AS->>AS: Kiểm tra code, PKCE, client, grant và quyền
    AS->>ST: Lưu token, grant, scope, audience, exp
    AS-->>C: Opaque access token + expires_in
~~~

The AS must confirm the authorization code is unexpired, **used only once**, bound to the right client/redirect URI, and verify PKCE. For a confidential client, PKCE does not replace client authentication when the AS requires client authentication.

Request to exchange an authorization code for a token (illustrating a public client):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<one-time-code>&
client_id=inventory-web&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=<original-verifier>
~~~

Illustrative response:

~~~json
{
  "access_token": "ot_Z62m...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "inventory.read"
}
~~~

The strings in the example **are not valid credentials**. `expires_in: 900` is a 900-second lifetime in the example, not a fixed value mandated by the standard. The AS may issue a refresh token depending on the grant type, client, and policy.

### Client Credentials: Not Every Token Represents a User

A backend using `client_credentials` can request a token to call the Inventory API on behalf of **the service itself**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

The AS needs to authenticate the client and verify the client is allowed to use that grant/scope/resource. The RS should not assume every opaque token has a `sub` representing an end user; the caller identity can be a service.

## 6. Generating and Storing Opaque Reference Tokens

In a **reference token** implementation, the AS generates an unpredictable string and keeps the corresponding state in the Token Store. That string **contains no claims that the RS can verify on its own**, nor is it necessarily encrypted data.

Pseudocode:

~~~text
raw_token    = BASE64URL(CSPRNG(32 bytes))
lookup_index = HMAC_SHA256(server_lookup_secret, raw_token)

tokenStore[lookup_index] = {
    grant_id: "grant-781",
    client_id: "inventory-web",
    subject_id: "user-42",
    scopes: ["inventory.read"],
    audience: ["https://api.example.com/inventory"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null,
    token_type: "Bearer"
}

return { access_token: raw_token, token_type: "Bearer", expires_in: 900 }
~~~

- **CSPRNG** creates high-entropy tokens so they cannot be guessed from user IDs, timestamps, or sequential codes. For example, 32 random bytes provide roughly 256 bits of entropy before Base64url encoding.
- Storing a **keyed HMAC/digest** as the lookup index can reduce the risk of immediately usable tokens being exposed if storage data is accessed unauthorizedly; the HMAC key, backups, and metadata still must be protected.
- Linking tokens to a **grant** supports revoking individual tokens or entire sessions/grants per policy.
- **Scope** expresses granted operation permissions. **Audience** restricts which RS the token is issued for. A token is not automatically accepted at another API in the same organization.
- Records should contain **expiration**, information supporting revocation, and minimal audit trails; store only genuinely necessary personal data.

This is an **illustrative internal model**, not a schema mandated by OAuth 2.0. An actual AS can use Redis, SQL, a distributed store, or a dedicated token management service; the choice must meet the system's consistency and security needs.

### Token Issuance Ordering and Consistency

In the issuance flow, the token needs to be stored successfully before being returned to the client. If the AS returns a token when state persistence fails, the RS may always see `active: false`, causing hard-to-trace errors. In distributed infrastructure, an appropriate level of consistency must be established between the **token write** path and the **introspection** path; for example, replication lag can cause a newly issued token to be temporarily unfound in another region.

Conversely, do not create an active token based on a request that has not completed authentication/authorization. Atomicity of one-time authorization code usage must be protected to avoid issuing multiple tokens due to out-of-policy code replay.

## 7. Introspection: The AS Responding to the Resource Server

Upon receiving an opaque token, the RS typically calls the **introspection endpoint per RFC 7662** so the AS returns the status and a set of metadata permitted for disclosure.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Inventory API
    participant AS as Authorization Server
    participant TS as Token Store
    C->>RS: GET /api/items + Bearer token
    RS->>AS: POST /introspect + token + xác thực RS
    AS->>AS: Xác thực và phân quyền RS
    AS->>TS: Tra cứu hiệu lực, exp, revoked, grant
    TS-->>AS: Token metadata
    AS-->>RS: active + scope + aud + sub/client...
    RS->>RS: Kiểm tra audience, scope và quyền dữ liệu
    RS-->>C: 200 / 401 / 403
~~~

Illustrative introspection request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is only an **optional hint**. The AS must not treat it as proof of token type or validity. The RS must use TLS and appropriate credentials; do not give introspection secrets to external clients.

Positive introspection result:

~~~json
{
  "active": true,
  "client_id": "inventory-web",
  "sub": "user-42",
  "scope": "inventory.read",
  "aud": ["https://api.example.com/inventory"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

In RFC 7662, **`active` is the core Boolean field**. Fields such as `scope`, `sub`, `client_id`, `aud`, `iss`, and `exp` are optional metadata and may not be returned by the AS if data is unavailable or policy does not permit disclosure. In the example, `iat` and `exp` are **Unix timestamps in seconds**; `scope` is a space-separated string of scope names if multiple permissions exist.

If the token does not exist, has expired, has been revoked, or its status is not permitted to be disclosed to the caller, the response may be:

~~~json
{
  "active": false
}
~~~

**HTTP 200 does not prove the token is valid:** introspection can succeed at the HTTP level while returning `active: false`. Conversely, a timeout, TLS error, 5xx, or caller authentication error is a **verification/endpoint error**, not synonymous with the token having been evaluated as invalid.

### What Rules Should the AS Apply When Processing Introspection?

An illustrative internal algorithm:

~~~text
function introspect(token, rs_identity):
    require valid_resource_server_authentication(rs_identity)
    require rs_identity.is_allowed_to_introspect

    record = tokenStore.find(HMAC_SHA256(server_lookup_secret, token))
    if record does_not_exist:
        return {active: false}
    if record.revoked_at != null:
        return {active: false}
    if now >= record.expires_at:
        return {active: false}
    if record.grant_or_client_is_disabled:
        return {active: false}
    if not rs_identity.may_see_this_token(record):
        return {active: false}

    return policy_filtered_metadata(record, rs_identity, active=true)
~~~

The AS needs to **authenticate the RS** and restrict callers authorized to query the corresponding metadata. The `may_see_this_token` rule can be tied to audience, tenant, client, or data-sharing policy. Do not disclose email, phone number, or data beyond verification purposes if the RS only needs `active`, `sub`, `scope`, and `aud`.

RFC 7662 does not prescribe a mandatory internal algorithm. The example above illustrates commonly used criteria, helping control state, query permissions, and data disclosure levels.

### What the RS Must Do After Introspection

An AS returning `active: true` **does not authorize every request**. The RS must still:

1. Trust the right AS and connection/response source; if policy requires `iss`, verify the issuer.
2. Check that the token is intended for this exact API via **audience** or a trust binding mechanism agreed upon with the AS.
3. Check the **scope** required for the endpoint, e.g., `inventory.read` differs from `inventory.write`.
4. Check expiration and other applicable constraints, including `exp` if present and sender-constraining when deployed.
5. Check **business permissions** for the specific resource, e.g., whether the user has permission to view warehouse number 12.

In practice, **401** is usually returned when a token is missing/unacceptable, **403** when the token is verified but permissions are insufficient; if the AS temporarily cannot verify the token, the RS can return **503** or an appropriate infrastructure error. Business errors, authentication errors, and infrastructure errors must be distinguished to avoid distorting retry and monitoring mechanisms.

## 8. Scope, Audience, and Authorization Policy at the AS

The AS is where **issued permissions are restricted**, rather than simply copying every scope the client requests.

Example:

~~~text
Client yêu cầu:       "inventory.read inventory.write"
Quyền client cho phép: "inventory.read inventory.write"
Quyền người dùng cấp: "inventory.read"
Chính sách tổ chức:   "inventory.read"

Access token được cấp:
  scope = "inventory.read"
  aud   = ["https://api.example.com/inventory"]
~~~

| Rule | Reason | Result |
| --- | --- | --- |
| **Restrict to minimum scope** | Avoid granting unnecessary operation capabilities | An inventory-read token does not automatically permit modifying inventory |
| **Bind specific audience** | Prevent a token issued for API A from being accepted at API B | An Inventory token is invalid for the Billing API |
| **Client/grant binding** | Prevent a client from requesting permissions outside registration or bypassing consent | The AS checks policy before issuance |
| **Do not confuse token permissions with record permissions** | Scope describes general capabilities and cannot express every object's full ACL | The RS verifies ownership/role on the data |
| **Minimize metadata in tokens and introspection** | Limit information leakage, especially with multiple RSes | Disclose only data needed by the API |

RFC 8707 introduces **resource indicators** allowing a client to specify the intended target resource using the `resource` parameter, if supported by the AS. The AS must apply a consistent policy across requested resources, issued token audiences, and accepted RS permissions.

Do not use scope names in place of caller authentication or infer audience from the hostname of the request the client sent to the AS. The RS must verify the exact **token contract** configured with the AS.

## 9. Lifetime, Refresh, and Revocation Managed by the AS

An authorization server can manage tokens through several logical states:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp phát hợp lệ
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant / client không còn được phép
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Expiration:** the AS stores or computes `expires_at`. Once the deadline has passed, introspection must reflect that the token is no longer active, even if the physical record has not yet been cleaned up.

**Refresh token:** if the AS issues a refresh token and the grant permits it, the client can request a new access token without repeating the full user interaction. The AS needs to verify client binding, grant status, and permission limits of the newly issued token. For public clients, modern recommendations require measures against refresh token replay such as **rotation** or **sender-constrained refresh tokens**; a reuse-handling policy must be defined.

**Revocation:** RFC 7009 defines an endpoint for clients to request invalidating a token, when supported by the AS. The AS can revoke a single token, tokens sharing a grant, or an entire session depending on policy. Do not infer that revoking one access token automatically revokes all related refresh tokens.

Illustrative revocation request for a confidential client:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Per RFC 7009, the endpoint typically responds with success in the same way whether the token was already revoked or does not exist, to avoid disclosing information about the token. Access token revocation capability and its effect on related tokens must be published by the AS according to its capabilities and policy.

### Why Might a Revoked Status Not Take Effect Immediately at the RS?

If an RS **caches an `active: true` introspection result**, it may continue using that result for the cache TTL. The AS changing state in the Token Store immediately does not necessarily clear caches across all RSes. Therefore, the system needs to agree on a **revocation latency bound** and how to achieve that bound via short TTLs, cache-invalidation notifications, or other mechanisms.

For systems requiring near-instantaneous access termination, it is necessary to design a revocation event pipeline, more frequent state verification, or sender-constrained tokens per policy; "instant revocation" must not be claimed if RSes still use long caches.

## 10. How Does an AS with Opaque Tokens Differ from an AS Issuing JWTs?

Both opaque and JWT can be **access tokens** in OAuth 2.0; the difference affects the operational responsibilities of the AS and how the RS verifies them.

| Aspect | Opaque reference access token | Digitally signed JWT access token |
| --- | --- | --- |
| **Issuance at AS** | Generate random string, store state record | Construct claims, sign token; manage signing keys |
| **Information in string** | RS cannot read metadata from the string on its own | JWS JWT payload is usually readable via Base64url; signing does not encrypt content |
| **Verification at RS** | Typically requires introspection or trusted state lookup | Typically verifies signature, issuer, audience, and claims offline |
| **Early revocation** | AS changes status; RS learns via introspection or updated cache | RS verifying offline does not automatically know a token was just revoked; needs additional mechanisms |
| **Operational dependencies** | Token Store, AS–RS network, introspection endpoint, cache | Signing key management/distribution, claim and expiration checks |
| **Privacy** | Token usually does not directly expose `sub`/`scope`; introspection still needs protection | Unencrypted claims are readable by token holders; data minimization is needed |

A JWT can also **be introspected**; there is no rule forcing all JWTs to be verified offline. Conversely, an opaque token can use a custom state mechanism outside RFC 7662. When integrating, both sides must agree on **token format and verification contract**, avoiding an RS decoding an opaque token on its own or accepting a JWT without verifying its signature.

An encrypted JWT (JWE) is a different case: its content is hidden from parties without the decryption key, but it requires key and recipient-policy management; it is not synonymous with an opaque reference token.

## 11. Caching and Fault Tolerance of the Introspection Service

If an RS calls the AS for **every request**, AS load and latency grow with the number of API requests. Caching can reduce load but trades off against **state freshness**.

Suppose the AS/RS agree on a maximum positive cache TTL of **30 seconds**, a clock safety margin of **3 seconds**, and the AS returns `exp`:

~~~text
ttl = max(0, min(
    30 seconds,
    exp - current_unix_time - 3 seconds
))
~~~

These are **example parameters**, not limits mandated by OAuth 2.0. If the token only has 10 seconds left until expiration, the RS may cache it for at most 7 seconds under the illustrative formula. If the response lacks `exp`, caching must follow a clear AS–RS policy contract (potentially no caching).

| Event | Safe AS Behavior | Appropriate RS Behavior |
| --- | --- | --- |
| Token exists, unexpired, unrevoked | Return `active: true` and necessary metadata | Check audience/scope/permissions; may cache within valid TTL |
| Token does not exist, expired, revoked | Return `active: false` for a valid introspection request | Reject token, typically HTTP 401 |
| Introspection overloaded or 5xx | Return infrastructure error, improve resilience and shed load | Do not infer `active: true`; apply bounded timeouts and retries |
| AS unreachable, RS has valid cache | Restore service; monitor revocation latency | May use remaining TTL cache **per policy** |
| AS unreachable, RS has no valid cache | Monitor and restore service | **Fail closed**: deny access; may return 503 |
| Token revoked but RS still has positive cache | Update Token Store; emit invalidation if design supports it | Accept at most within the agreed TTL/revocation latency bound |

### Operational Measures

- **AS HA:** multiple stateless instances if appropriate, backed by a consistent state backend and safe region failover. Consider replication lag because a new token might return `active: false` if a replica has not updated yet.
- **Load limiting:** per-caller rate limits, connection pooling, timeouts, circuit breakers, and protection against bulk invalid queries; do not let one RS cause a system-wide outage.
- **RS cache:** cache by token **and issuer/RS/audience context** if introspection results depend on the caller; do not reuse Inventory API results at the Billing API. Restrict cache read access.
- **Negative caching:** `active: false` can be cached very briefly per policy, but timeouts/5xx errors must **not** be treated as negative results. Avoid caching too long and causing false rejections during slow data synchronization.
- **Observability:** monitor p95/p99 latency, token/introspection error rates, `active: false` ratio, throughput, cache hits, sync time, and revocation latency. Separate client errors from infrastructure errors.
- **Log protection:** mask or strip bearer tokens and client secrets; log event IDs or safe fingerprints, and do not log raw responses containing personal information.

The AS is often a **critical dependency** of an opaque token system. Fault tolerance comes from the design of both the AS and RS; one cannot merely scale AS replicas while ignoring the Token Store, cache, and state consistency.

## 12. Protecting the Authorization Server

An AS needs not only protocol correctness but also tight operational boundaries.

### Configuration and Secrets

Do not store client secrets, signing keys, HMAC keys used for token indexing, or introspection credentials in plaintext inside repositories or logs. Use an appropriate secret manager; restrict read permissions, define key rotation lifecycles, and establish procedures for revoking exposed credentials.

The Client Registry must distinguish client types, allowed grants, registered redirect URIs, PKCE policy, and grantable scopes and resources/audiences. Do not share one client secret across all applications and Resource Servers.

### Protecting Endpoints and Transport

Use HTTPS for token, introspection, and revocation endpoints; authenticate callers per capability and policy. Protect the authorization endpoint against CSRF, verify redirect URIs, use `state` when appropriate, and use Authorization Code + PKCE S256. Do not put access tokens in query strings; prevent tokens from leaking via URL history, referrers, gateway logs, or analytics.

The AS must standardize OAuth 2.0 errors by context without disclosing excessive information. It should not return "token belongs to user X" to a caller without introspection permission; `{"active": false}` is generally appropriate when a token is inactive or unauthorized for disclosure.

### Data Minimization and Preventing Information Leakage

The AS stores substantial metadata centrally, so it needs data minimization, RBAC/ABAC access control, encryption at rest and for backups, purposeful log retention limits, and auditing of administrative operations. Do not issue tokens or introspection responses containing email, phone number, internal roles, or personal attributes when the RS does not need them.

If tokens use the Bearer scheme, **stealing an opaque token can still lead to unauthorized access** even though the token cannot be decoded. Consider short-lived tokens, anomaly detection, and sender-constrained tokens such as mTLS/DPoP when supported across the system.

## 13. Practical Design Example: One AS Serving Two APIs

Suppose an organization has:

- `https://auth.example.com`: AS managing clients, grants, and opaque tokens.
- `https://api.example.com/inventory`: Inventory API requiring `inventory.read` or `inventory.write`.
- `https://api.example.com/billing`: Billing API requiring `billing.read` or `billing.write`.
- `inventory-web`: a web app with logged-in users, using Authorization Code + PKCE.

A successful request goes through these steps:

1. The Client requests `inventory.read` for the Inventory API; the AS checks the grant, user/client, and restricts scopes.
2. The AS generates opaque token `A`, stores the Inventory audience, scope `inventory.read`, a 15-minute lifetime, and active status.
3. The Client sends `A` to the Inventory API over HTTPS.
4. The Inventory API queries the AS via introspection; the AS authenticates the Inventory API and returns `active: true` with appropriate metadata.
5. The Inventory API verifies the right audience, scope, and subject permissions for the target resource; only then does the API return data.
6. If the Client uses `A` to call the Billing API, the Billing API **must reject** it due to an audience mismatch, even though the token is still `active: true` at the AS.
7. When the grant is revoked, the AS changes the status; new introspection calls respond with `active: false`. RSes must adhere to the agreed cache TTL bounds.

### Test Suite Scenarios

| Scenario | Expected Result |
| --- | --- |
| Client requests scopes exceeding policy | AS rejects or grants a narrowed set of scopes per contract and OAuth rules |
| Public client exchanges authorization code with wrong `code_verifier` | AS rejects code exchange |
| Guessed or nonexistent opaque token | AS returns `active: false` on a valid introspection request |
| Expired or revoked token | AS returns `active: false`; RS rejects |
| RS not authorized to introspect | AS rejects or withholds metadata per policy |
| Inventory token sent to Billing API | Billing API rejects due to audience mismatch |
| Token has `inventory.read` but endpoint requires `inventory.write` | RS rejects, typically HTTP 403 |
| Token has right scope/audience but user lacks permission on the record | RS rejects per business authorization |
| AS just issued token in region A, introspection in region B | Token must be visible consistently per commitment; monitor lag if eventual consistency |
| AS times out, RS has no valid cache | RS fails closed, returns appropriate infrastructure error; does not grant access |
| AS revokes token while RS is caching `active:true` | Remaining acceptance does not exceed TTL/revocation policy limits |

### Architectural Decisions to Document as a Contract

The AS team and API teams should agree via a configuration document on: trusted issuer, endpoint URLs, RS authentication method, access token format, scopes, audiences, lifetimes, mandatory introspection fields, cache policy, revocation latency requirements, error behavior, and operational metrics.

For an opaque token system, **the AS is the source of truth for token state**; the Resource Server is where resource access is decided and enforced. This boundary enables centralized token management while keeping business permission rules close to the protected data.

## Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): role of the Authorization Server, endpoints, grants, and tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how Bearer access tokens are used at the Resource Server.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS querying the AS about token validity and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens via a standard endpoint.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): publishing AS endpoint metadata and capabilities.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying the target resource when requesting a token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security guidance and restricting OAuth flows that are no longer suitable.
