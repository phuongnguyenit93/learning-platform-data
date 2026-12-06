# Token Metadata Overview

## 1. What is token metadata?

In OAuth 2.0, an **access token** is the credential that a Client uses to call a **Resource Server (RS)**. The access token string is not the whole story: to decide whether a request is allowed, the system also needs data describing **who issued the token, whom and which API the token was issued for, what it is allowed to do, when it expires, and whether it has been revoked**. Together, those pieces of data are called **token metadata**.

For example, the Client sends:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_n4R7_demo
```

`opq_n4R7_demo` is only an **illustrative opaque access token**. Looking at this string, the RS cannot conclude on its own who the user is, what the scope is, or whether the token has expired. The Authorization Server (AS) may associate the token with metadata:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The RS receives that metadata from an **authenticated and trusted** source, typically via **token introspection** under RFC 7662, and then checks whether the called API matches the audience, has sufficient scope, and has sufficient permissions on the specific resource.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, metadata is the bridge between **token issuance, introspection, authorization, expiration, revocation, caching, and fault tolerance**. Failing to properly distinguish the source and meaning of metadata can cause an RS to accept a token issued for another API, trust a permission that is no longer valid, or mistake an introspection error for a valid token.

> **Principle:** Metadata is useful for security only when it comes from a trusted source, is interpreted according to the contract, and is sufficiently fresh. Knowing `scope`, `aud`, or `exp` does not mean a request is allowed if the full access policy has not been checked.

## 2. Metadata is not the same as the token value

Three objects must be separated:

| Object | Example | Who uses it? |
|---|---|---|
| **Access token value** | `opq_n4R7_demo` | The Client holds and sends it to the RS; it is a secret to protect if the token is of type Bearer. |
| **Metadata about the token** | `scope`, `aud`, `client_id`, `exp`, revocation status | The AS manages it; the RS receives the portion permitted for disclosure for verification and authorization. |
| **Token usage policy** | `GET /tasks` requires `tasks:read` and permission on the project | The AS decides grant limits; the RS enforces policy by route, subject, tenant, and object. |

**Opaque** describes a representation property: the RS should not infer metadata from the structure of the token string. An AS may implement opaque tokens as a **reference token** linked to a server-side record, though not every opaque token is required to be stored as a database row.

**JWT** is a token format with structured claims. If a JWT is signed, the payload is normally **readable**, but the RS may trust the claims only after verifying the signature, issuer, audience, lifetime, and token profile. A JWT access token is not an ID token, even though both can be represented as JWTs.

**Bearer** is a token usage type: the party possessing the string can present it for access if the remaining conditions hold. Opaque or JWT **does not by itself guarantee** protection against a token being copied and reused.

### 2.1. Where metadata exists in the system

Token metadata can appear in **four places**, with different levels of trust and access rights:

1. **Internal AS/token store data:** status and grant linkage, which may contain `grant_id`, `revoked_at`, risk level, and audit metadata.
2. **Token response to the Client:** fields such as `token_type`, `expires_in`, `scope` per the OAuth contract; not a copy of the entire token store.
3. **Introspection response to the RS:** `active` and the fields the AS permits to be disclosed under RFC 7662.
4. **JWT access token claims:** a set of metadata issued by the AS inside a signed token and verified by the RS according to a profile, for example RFC 9068.

These four forms should not be conflated. For example, `revoked_at` may be an **internal** AS field while standard introspection only needs to return `{"active":false}`; there is no need to disclose revocation time and reason to every RS.

## 3. Overview of important metadata fields

| Field / concept | Primary semantics | Example | What the RS must watch out for |
|---|---|---|---|
| **`active`** | The AS evaluates the token as active. | `true` | Required Boolean in an **introspection response**, not a sufficient condition to allow an API call. |
| **`iss`** | The Issuer/AS that issued the token. | `https://auth.example.com` | Only accept trusted issuers per configuration/contract. |
| **`aud`** | The target API/resource permitted to receive the token. | `https://tasks-api.example.com` | Compare against the **RS's expected audience**; may be a string or a list of strings depending on the profile. |
| **`scope`** | OAuth permissions granted to the token. | `tasks:read tasks:write` | Parse into a set of exact elements; do not do substring matching. |
| **`sub`** | Subject associated with the token. | `user-42` | Semantics depend on grant/profile; not always an end user. |
| **`client_id`** | The Client receiving the token. | `tasks-web` | Distinct from subject; supports per-Client authorization and investigation. |
| **`token_type`** | How the token is used, e.g., Bearer. | `Bearer` | Must be compatible with the mechanism the RS accepts. |
| **`exp`** | Absolute expiration timestamp. | `1893456000` | Usually Unix epoch **seconds**; do not cache positive state past the deadline. |
| **`iat`** | Issuance timestamp. | `1893455700` | Does not replace `exp`. |
| **`nbf`** | Not accepted before this timestamp. | `1893455700` | If present, check timestamp with bounded clock skew. |
| **`jti`** | Token identifier when provided by the AS. | `token-id-42` | Not by default the Bearer string itself; does not create a revocation mechanism on its own. |
| **`username`** | Human-readable name/identifier per the AS. | `alice` | Do not use as a trusted identity key without a contract. |
| **`grant_id` / `revoked_at`** | Internal AS grant/status linkage. | `grant-17` / timestamp | Not required fields of RFC 7662; avoid leaking operational data. |
| **Tenant / permission version** | Additional application constraints. | `tenant-17`, `8` | Trust only when source, schema, updates, and meaning are agreed between AS and RS. |
| **Sender binding** | Metadata binding the token to a key/certificate when the profile supports it. | `cnf` per profile | The RS must also verify **proof of key possession** (mTLS/DPoP), not just read the claim. |

**Standard boundary:** Under RFC 7662, only `active` is a **required** field in an introspection response. The remaining metadata fields are **optional under the standard**. However, an RS may **require** `aud`, `scope`, `exp`, or `iss` under the system's own integration contract. If a policy-required field is missing, deny or flag an integration error rather than widening permissions on your own.

## 4. Grouping metadata by responsibility

### 4.1. Identity and issuer metadata

Values such as `iss`, `client_id`, and `sub` help answer:

- Which AS issued the token?
- Which OAuth Client was issued it?
- What user, service, or principal is represented as the subject?
- Which tenant/realm does the token belong to per the contract?

**Issuer does not replace audience:** two APIs can trust the same AS yet must not accept each other's tokens. **Client ID does not replace subject:** a confidential Client can act on behalf of a user via Authorization Code, whereas with Client Credentials, permissions usually belong to the service.

Example:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "batch-reporter",
  "scope": "reports:read",
  "aud": "https://reports-api.example.com"
}
```

A response without `sub` can still satisfy a specific introspection contract. The RS should not invent `sub=user-unknown` and apply user permissions; it needs a separate policy for services if the token represents a Client.

### 4.2. Authorization metadata

- **`scope`:** the action scope granted by the AS to the Client.
- **`aud`:** the target resource/API.
- **Tenant/organization context:** business boundaries by organization if contracted.
- **Grant context:** grant, consent, or delegation status; usually kept internal to the AS if the RS does not need it.

For example, `scope=tasks:read` does not automatically allow reading **every** task. The RS must also evaluate permissions on the task, project, and tenant.

### 4.3. Time and lifecycle metadata

- `iat`: time when the AS issued the token.
- `nbf`: cannot be used before the permitted time.
- `exp`: natural expiration time.
- Revocation/grant status: causes the token to be rejected **before `exp`**.
- Introspection cache timestamp: when the RS received verification evidence; **not the token's `iat`**.

Do not use `iat` to calculate on your own that "the token is still alive" when the AS has returned `active=false`. A token within its expiration window may have been revoked or may not be permitted at the called audience.

### 4.4. Operational and tracing metadata

Fields such as `jti`, internal token ID, grant family ID, policy version, issuer partition, and audit reason help the AS revoke, audit, and handle incidents. **Not every operational field should be given to the Client or RS**.

For example, internally `revocation_reason=compromised_client` may be needed, whereas the introspection response for an inactive token is only `{"active":false}` to avoid disclosing sensitive security state.

## 5. How metadata is formed at token issuance

The AS must issue tokens based on an **authenticated authorization decision**, not trust the parameters proposed by the Client as-is.

An authorization request may contain:

```text
client_id = tasks-web
requested_scope = tasks:read tasks:write
resource = https://tasks-api.example.com
```

But if the AS only grants the Client read permission, the token metadata must reflect the actual **granted scope**:

```text
granted_scope = tasks:read
approved_audience = https://tasks-api.example.com
issued_at = trusted AS time
expires_at = issued_at + policy lifetime
```

Restrictions can come from: client registration, grant type, user consent, tenant policy, account state, approved audience, and sensitive scope limits.

### 5.1. Metadata lifecycle from AS to RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant TS as Token state/store
    participant RS as Resource Server
    C->>AS: OAuth grant + requested scope/resource
    AS->>AS: Xác minh grant, Client và quyết định cấp quyền
    AS->>TS: Liên kết token với granted scope/aud/exp/trạng thái
    AS-->>C: Opaque access token + token response metadata
    C->>RS: Gọi API với Bearer opaque token
    RS->>AS: Introspection qua TLS, RS được xác thực
    AS->>TS: Đánh giá hạn, revocation, grant và quyền tiết lộ
    TS-->>AS: Trạng thái/token metadata nội bộ
    AS-->>RS: active, scope, aud, iss, exp... theo policy
    RS->>RS: Kiểm token và quyền trên request
    RS-->>C: 2xx / 401 / 403 / lỗi dịch vụ
```

The AS must ensure that a token just returned to the Client can be verified by the RS per the contract. If a token is issued before its state is committed in the Token Store, the RS may receive `active=false` for a brief window even though the Client just obtained the token successfully.

### 5.2. Internal AS data sample

Illustrative record, **not a schema specified by an RFC**:

```yaml
tokenRecord:
  token_digest: "<secure-digest-not-raw-token>"
  token_kind: access_token
  client_id: tasks-web
  subject_id: user-42
  issuer: https://auth.example.com
  audiences:
    - https://tasks-api.example.com
  granted_scopes:
    - tasks:read
  issued_at: 1893455700
  not_before: 1893455700
  expires_at: 1893456000
  revoked_at: null
  grant_id: grant-17
  tenant_id: tenant-17
  policy_version: 8
```

Here `token_digest`, `grant_id`, `tenant_id`, and `policy_version` are **system-designed** details. An opaque token can be stored as a reference token or another implementation. If choosing to store a hash/HMAC to avoid keeping raw tokens, design appropriate entropy, keys, matching, and key rotation capability.

**Do not infer scope from the Client name** during introspection: `client_id=tasks-web` only identifies the Client, whereas `granted_scopes` reflects the permissions of **that specific token issuance**. The same Client can receive multiple tokens with different scopes/audiences.

## 6. Metadata in the token endpoint response to the Client

The OAuth 2.0 token response and the introspection response are **two different interfaces**. The AS may return to the Client:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_n4R7_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_Y8_demo"
}
```

Meaning:

- **`access_token`:** the value the Client uses to call the RS; must be protected.
- **`token_type`:** token usage type; `Bearer` is a common example.
- **`expires_in`:** validity duration communicated to the Client in **seconds**, not an epoch timestamp.
- **`scope`:** **granted** scope. Under RFC 6749, when it differs from the scope the Client requested, the AS must include `scope` in the token response.
- **`refresh_token`:** if issued, used at the token endpoint to request a new access token; not sent to the RS.

**Do not include all internal metadata** such as `revoked_at`, security risk score, token digest, or permission audit in the token response. The Client typically only needs information for how to use the token and schedule refreshes.

### 6.1. `expires_in` differs from `exp`

| Field | Typical location | Example | How to interpret |
|---|---|---|---|
| `expires_in` | Token response | `300` | Duration: number of **seconds** the AS reports to the Client. |
| `exp` | Introspection/JWT claims | `1893456000` | Absolute time: Unix epoch **seconds**. |
| `iat` | Metadata/claims | `1893455700` | Issuance time in epoch seconds. |

In the example, `exp - iat = 300` seconds, but **this subtraction must not be used as an always-true rule**: the AS can revoke the token early, use `nbf`, have a custom policy, or omit `iat`.

The Client cannot extend a token by altering `expires_in` in memory, a cookie, or a header sent to the RS. **The AS is the source of truth for validity**, and the RS enforces verification per the contract.

## 7. Metadata in the token introspection response

**Token introspection** (RFC 7662) is the standard way for an RS to check an opaque access token. The RS sends the token to the AS over HTTPS and authenticates to the endpoint using a mechanism supported by the AS.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_n4R7_demo&token_type_hint=access_token
```

`token_type_hint` is a **hint** for the AS to optimize processing, not proof that the token is of that type. The Basic value in the example is a placeholder, with no real credentials.

The AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

This response contains **metadata the AS permits to be disclosed at the time of inspection**, not necessarily the entire token record.

### 7.1. `active` is a required field

Under RFC 7662, an introspection response must include a **Boolean `active`**:

- `active=true`: the AS evaluates the token as active according to policy and the introspection caller's information-access rights.
- `active=false`: the token is not accepted from the perspective of the AS/that caller. Do not infer with certainty whether it expired, was revoked, never existed, or was hidden by policy.

Example:

```json
{
  "active": false
}
```

**HTTP 200 together with `active=false` is a valid introspection result**, not an infrastructure error. An AS often omits other fields when `active=false` to avoid leaking information.

**Wrong data type:** `{"active":"true"}`, `{"active":1}`, or missing `active` does not satisfy the schema; the RS must fail closed. Do not coerce strings or numbers to Boolean to "improve compatibility."

### 7.2. Other metadata fields are optional under the RFC

`scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, and `jti` are typical metadata fields that an AS **may** return. The system needs to define its **own contract**: which fields the RS requires to protect the API, value types, matching rules, and handling of missing data.

For example, the Tasks API RS always requires audience and scope:

```yaml
# Contract nội bộ minh họa, không phải schema RFC 7662
introspectionContract:
  trustedAS: https://auth.example.com
  expectedAudience: https://tasks-api.example.com
  requireActiveBoolean: true
  requireAudience: true
  requireScope: true
  requireExpiration: true
  acceptedTokenType: Bearer
```

If the AS returns `active=true` but **omits `aud`** when the RS requires audience, the RS must **deny per policy and report an integration contract violation**; do not assume the token works at every API.

### 7.3. Introspection HTTP errors are a different state

If the AS returns HTTP 5xx, times out, has a TLS error, returns HTTP 401 due to wrong RS credentials, or returns HTML or unparseable JSON, the RS **does not yet have trustworthy metadata to evaluate the token**.

| Situation | Meaning | RS handling |
|---|---|---|
| HTTP succeeded, `active=true` and sufficient metadata | Data available to verify and authorize. | Check issuer, audience, expiration, scope, and business permissions. |
| HTTP succeeded, `active=false` | Token not accepted by the AS. | Reject the token, typically `401`. |
| Timeout/5xx/TLS error | Cannot verify the token at that time. | **Fail closed**; use still-valid cache if policy allows, otherwise return a service error such as `503`. |
| HTTP 401 at the introspection endpoint | The RS may not be authenticating properly to the AS. | Report configuration/credential error; **do not conclude on your own that the Client's token was revoked**. |
| JSON missing `active` or wrong type | Response does not satisfy the schema. | Fail closed, monitor contract errors. |

## 8. Scope: metadata defining permissions without replacing business policy

`scope` in introspection is typically a string of scope tokens **separated by spaces**:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

The RS should parse it into a **set of scopes** and match **exact elements**. Do not use `scope.includes("tasks:read")` because it can falsely match `tasks:read-all`.

| API | Required scope | Token metadata | Scope conclusion |
|---|---|---|---|
| `GET /v1/tasks` | `tasks:read` | `tasks:read` | Sufficient scope. |
| `POST /v1/tasks` | `tasks:write` | `tasks:read` | Missing scope. |
| `DELETE /v1/tasks/{id}` | `tasks:delete` | `tasks:read tasks:write` | Missing scope. |
| `GET /v1/tasks` | `tasks:read` | `tasks:read-all` | Does not match unless an explicit subsumption rule exists. |

**Scope is not a role, permission, or ownership**. A token with `tasks:read` does not prove the user has permission to read another project's task. The RS must additionally check policies on the object.

**Requested scope is not granted scope.** A Client may request `tasks:read tasks:write`, while the AS only grants `tasks:read`. Token metadata must reflect the **granted** permissions, not merely the list the Client once requested.

## 9. Audience: metadata defining where the token may be used

**Audience (`aud`)** indicates the target API/resource of the token; **issuer (`iss`)** indicates who issued the token. Do not substitute one concept for the other.

Suppose the same AS issues tokens for Tasks API and Billing API:

```text
trusted_issuer       = https://auth.example.com
tasks_expected_aud   = https://tasks-api.example.com
billing_expected_aud = https://billing-api.example.com
```

If introspection returns:

```json
{
  "active": true,
  "scope": "tasks:read",
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com"
}
```

Tasks API **must reject** the token, even though `active=true` and the scope is named `tasks:read`.

### 9.1. `aud` values as a string or array

Depending on the profile/contract, `aud` may be a string or an array of strings:

```json
{
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

The RS must choose an approved rule: either accept when **one element matches** the expected audience, or require a **single-audience** to reduce risk surface. Do not use substring/prefix matching, and do not coerce objects/null into a valid audience.

`https://tasks-api.example.com.evil.test` **does not match** `https://tasks-api.example.com`. Similarly, a trailing `/` or different path is treated as an alias only when explicitly configured.

### 9.2. Resource Indicators and audience metadata issuance

If the AS supports **RFC 8707**, the Client can send a `resource` parameter when requesting a token to propose the target resource. The AS must check Client registration and policy before approving the audience. The RS must not trust `resource` or `X-Expected-Audience` sent directly by the Client to the API to "fix" a wrong-audience token.

For downstream APIs, a token meant for Tasks API does not automatically become a token meant for Billing API. If delegation is needed, consider **Token Exchange (RFC 8693)** when supported by the AS, or request a token matching the resource/scope via an allowed grant.

## 10. Lifetime: metadata on issuance time and expiration time

The fields `iat`, `nbf`, and `exp` typically use **NumericDate** (Unix epoch in **seconds**, not milliseconds).

Illustrative example:

```json
{
  "active": true,
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000
}
```

`exp - iat = 300` seconds in the example. However:

- `iat` does not replace `exp`.
- `nbf` can delay validity.
- The AS can revoke the token **before `exp`**.
- Some ASs do not return `exp`/`iat` in introspection.
- RS cache must not be used to **extend an expired lifetime**.

Example of a time-unit bug:

```javascript
// Chỉ minh họa cách so sánh đơn vị, không thay token validator.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);
const expired = nowSeconds >= expSeconds;
```

Do not compare `expSeconds` directly against `Date.now()` because JavaScript returns **milliseconds**. Synchronize AS/RS clocks and use bounded leeway if supported by the profile, without letting tokens live beyond policy limits.

**If `exp` is missing:** this condition depends on the contract. An RS requiring expiration metadata must reject; an RS that lets the AS decide entirely via `active` must still set a conservative cache TTL rather than holding `active=true` indefinitely.

## 11. Metadata changes across the token lifecycle

Token metadata can be created, used, and changed across multiple events:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát token và metadata
    Issued --> Active: Bắt đầu có hiệu lực
    Active --> Expired: Đến expiration
    Active --> Revoked: AS thu hồi hoặc chặn grant
    Issued --> Revoked: Thu hồi trước khi dùng
    Expired --> Retained: Giữ metadata tối thiểu theo policy
    Revoked --> Retained: Giữ tombstone/audit cần thiết
    Retained --> Cleaned: Dọn vật lý theo retention
    Cleaned --> [*]
```

The diagram is a **logical model**, not prescribing a database schema or requiring each stored state to exist separately.

### 11.1. Early revocation

When the AS revokes a token, the internal record may change `revoked_at` from null to a timestamp or add a `REVOKED` state. A **new introspection response** may simply return:

```json
{
  "active": false
}
```

The RS should not infer sensitive additional metadata from a negative response. The AS may decide not to disclose the revocation reason.

### 11.2. Scope metadata changing between two issuances

One Client can hold multiple tokens:

```text
token A: client=tasks-web, scope=tasks:read, aud=tasks-api
token B: client=tasks-web, scope=tasks:write, aud=tasks-api
```

Do not take scope metadata from the current registration of `tasks-web` to infer that **every older token now has the new scope**.

If user permissions are removed, the AS can revoke the token/grant or apply dynamic policy checks. With an opaque reference token, the AS **has the technical ability** to alter server-side metadata, though it should not expand granted scopes without a valid grant/consent. Reducing permissions can affect caching and audit; a clear policy is needed, and in many cases **revoking the old token and issuing a new token** is easier to audit.

### 11.3. Refresh tokens and linked metadata

A refresh token, if issued by the AS, helps the Client obtain a new access token within grant and policy limits. Refresh token metadata can be tied to client, subject, grant, absolute/inactivity lifetime, and rotation family.

**Do not use a refresh token to call an RS**, and do not assume deleting an access token prevents the refresh token from obtaining a new access token. On logout or credential compromise detection, determine whether the related refresh token/grant must be revoked.

### 11.4. Physical deletion is not expiration of validity

An expired token must be rejected **as soon as it expires**, without waiting for a cleanup job. Deleting database rows after expiration is a retention/operational task. If restoring a backup, ensure previously revoked tokens do not accidentally become active again due to old state.

## 12. Internal metadata vs. information permitted for disclosure

Not all metadata the AS holds should be returned to the Client or RS.

| Data | Internal AS | Token response to Client | Introspection to RS |
|---|---|---|---|
| Access token value | May be needed for secure generation/matching | **Yes**, so Client can call RS | RS sends token back in the request; AS does not need to repeat it in response. |
| Actually granted scope | Yes | May be present, especially when differing from requested scope | May be present if AS and RS policy permit. |
| Audience | Yes | Depends on profile/token contract | May be present; RS should usually require it if preventing API misuse. |
| Expiration | Yes | `expires_in` is usually returned | `exp` depends on AS and policy. |
| Revocation status | Yes | Usually not disclosed directly | Interpreted via `active=false` instead of revealing detailed reasons. |
| Grant/refresh family ID | May be present | Usually unnecessary | Only when a sufficiently secure dedicated contract exists. |
| Subject/username | Present per grant | Depends on profile, usually unnecessary for Client calling RS | Disclose only when RS is authorized and needs it. |
| Client ID | Yes | Client already knows its identity | May be returned to authorized RS for policy enforcement. |
| Audit/risk/internal policy version | Depends on design | Restricted | Disclose only contracted fields needed, not everything. |

**Apply data minimization:** the AS sends only data genuinely needed by the recipient. Metadata such as `username`, `sub`, tenant, or special permissions can be sensitive information. An RS permitted to introspect one token is not necessarily entitled to know metadata of every token meant for other RSs.

### 12.1. Protecting endpoints and cache

- **TLS** is required by security design; the RS authenticates the exact AS server identity.
- The introspection endpoint needs **caller authentication and authorization**; RS credentials must not be passed to the Client.
- Do not take the introspection URL from Client input, unverified token headers, or an arbitrary URL pointed to by JWT `jku`; prevent SSRF and trust-source confusion.
- Do not log raw Bearer tokens, refresh tokens, HTTP `Authorization` headers, or full sensitive metadata.
- Control cache read permissions, TTL, keys, and log data by tenant/issuer.
- Limit response size, JSON depth, timeouts, and retries; do not coerce mismatched field types to continue granting access.
- For sender-constrained tokens, the RS must enforce possession/binding checks under the corresponding profile; **having `cnf` alone is not enough**.

## 13. Metadata when the AS issues JWT access tokens

If the AS issues a **JWT access token** following a profile like RFC 9068, metadata can reside directly in the signed JWT claims. Example **illustrative payload, not a token with a valid signature**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "token-id-42"
}
```

To trust JWT metadata, the RS must verify the signature using the **trusted issuer's key**, allow only configured algorithms, and check `typ`/token profile, `iss`, `aud`, `exp`, and required constraints. Do not accept an ID token as an access token merely because the payload has `sub`.

| Aspect | Opaque + introspection | Locally verified JWT access token |
|---|---|---|
| Where does the RS read metadata from? | AS returns it via introspection (or trusted cache). | Claims after verifying signature/profile. |
| Is metadata inside the bearer string? | RS must not infer from opaque string structure. | JWT payload is structured, usually readable if only signed. |
| Metadata disclosure control | AS can restrict fields per introspecting party. | Claims are usually visible to the token holder; sensitive data must be limited at issuance. |
| Revocation before expiration | AS can return `active=false` on a new introspection; RS cache still causes delay. | Old claims persist until `exp` unless RS performs additional state checks. |
| Availability | Depends on AS introspection/cache on API calls. | Can reduce AS round-trips, but depends on key management and policy. |
| Business authorization | Always check scope, audience, and object permissions. | Always check scope, audience, and object permissions. |

**There is no rule** that JWT is always better than opaque or opaque is always safer than JWT. Choosing how to manage metadata must balance revocation requirements, latency, data confidentiality, and fault tolerance.

## 14. Security context model the RS is allowed to trust

An RS should transform **verified metadata** into an internal context with an explicit schema:

```text
VerifiedAccessTokenContext {
    trustedIssuer
    approvedAudiences
    grantedScopes
    clientId
    subjectOrService
    expiresAtIfAvailable
    verifiedAt
    tokenProfile
    tenantContextIfContracted
    senderBindingIfRequired
}
```

This context **is not JSON sent by the Client**. It is created only when:

1. The opaque token was successfully introspected at a trusted AS (or a still-valid cache entry built from that result was used).
2. Metadata satisfies the schema and required constraints.
3. The JWT (if used) has had its signature, issuer, audience, time, and profile verified before normalization.
4. The RS has checked audience and has valid scope/validity data for policy evaluation.

The context can be passed internally between an API Gateway and a service **only when origin and integrity are protected**. Do not trust `X-Verified-User`, `X-Verified-Scope`, or `X-Verified-Audience` headers set by Internet users.

### 14.1. Pseudocode for checking metadata from introspection

```text
function verifyMetadataFromIntrospection(token, policy):
    result = introspectViaTrustedTlsAndRsAuth(
        policy.introspectionEndpoint, token
    )

    if result.transportError or result.httpFailure:
        return INDETERMINATE  // Không có kết quả xác minh

    data = parseBoundedJsonObject(result.body)
    if data parsing failed or data.active is not Boolean:
        return INDETERMINATE  // Sai hợp đồng response

    if data.active == false:
        return REJECTED

    if not metadataHasRequiredFieldsWithCorrectTypes(data, policy):
        return REJECTED_OR_INTEGRATION_ERROR  // Không PERMIT

    if not matchesTrustedIssuerContract(data.iss, policy):
        return REJECTED

    if not exactAudienceMatches(data.aud, policy.expectedAudience):
        return REJECTED

    if not timeAndTokenTypeValid(data, policy):
        return REJECTED

    context = normalizeVerifiedContext(data)

    if not hasExactRequiredScope(context.scopes, policy.action):
        return DENY_INSUFFICIENT_SCOPE

    if not hasPermissionOnRequestedObject(context, policy.resource):
        return DENY_RESOURCE_POLICY

    return PERMIT
```

The pseudocode illustrates how to separate **verification error**, **unacceptable token**, **insufficient scope**, and **business permissions**. In real applications, error classification and HTTP mapping must align with the AS/API profile. When required metadata is missing, the outcome is **never PERMIT**.

## 15. Caching introspection metadata: trading freshness for speed

The RS can cache introspection results to reduce round-trips to the AS. But caching metadata is not reissuing a token or extending permissions.

### 15.1. Choosing a bounded positive TTL

If a valid `exp` is provided by the AS:

```text
remaining_seconds = exp - now

positive_cache_ttl = max(
  0,
  min(policy_max_cache_ttl, remaining_seconds - safety_margin_seconds)
)
```

`policy_max_cache_ttl` and `safety_margin_seconds` are internal values. If the AS does not return `exp` and the contract still permits using `active`, the RS needs a **conservative dedicated TTL** instead of caching forever.

**Example:** RS introspects at 10:00:00, caches `active=true` for 15 seconds; AS revokes the token at 10:00:05. Without invalidation, the RS may keep trusting stale metadata until about 10:00:15. This is **revocation latency**, which must be factored into security commitments.

### 15.2. Caching metadata is not caching `allowed=true`

Avoid caching a blanket conclusion `token → allowed=true` because a token may be used across multiple routes and tenants. Instead cache **trusted metadata**, then check audience/scope and resource permissions **on every request**.

```text
cache_key:
    secure_digest(token)
    + trusted_AS_or_issuer_partition
    + introspection_client_visibility_context

cache_value:
    verified_active
    issuer
    audience_set
    scope_set
    expires_at
    fetched_at
    valid_until
    policy_version_if_applicable

on_each_request:
    require entry not expired
    require correct audience for this API
    require required scopes for this route
    require permission on current object/tenant
```

If the AS discloses different metadata depending on the introspection client, the cache must partition by the **introspecting party's permissions**. Do not put the raw bearer token into a cache key exposed in logs, metrics, or dashboards.

### 15.3. Negative caching and AS errors

`active=false` may be cached briefly per policy to reduce junk-token load. However, **HTTP timeout, 5xx, or RS authentication errors** are not `active=false`: do not turn an AS outage into a default negative cache entry.

When no valid cached result exists and introspection is unavailable, the RS must **fail closed**. Returning HTTP `503` may be more appropriate than `401 invalid_token` to accurately reflect an infrastructure failure.

### 15.4. Invalidation and races

In a distributed system:

1. RS calls introspection and AS sees the token is still active.
2. AS revokes the token and emits an invalidation event.
3. RS deletes the cache entry.
4. An `active=true` introspection response from the older request arrives after the event.
5. If RS writes the stale response into cache without version/generation, the token may continue to be trusted.

You can use cache generation, version/epoch, durable event delivery, short TTLs, and race testing. **Do not promise "instant revocation" merely because the AS marked it revoked**; the system must measure when RSs actually stop accepting it.

## 16. Metadata in multi-tenant and multi-Authorization Server systems

When an RS serves multiple tenants or multiple issuers, metadata must **bind to the right trust domain**.

Example:

```text
Tenant A:
  trusted_issuer = https://auth-a.example.com
  audience = https://tasks-api.example.com

Tenant B:
  trusted_issuer = https://auth-b.example.com
  audience = https://tasks-api.example.com
```

Two tenants may share the same audience and `tasks:read` scope, yet a token from issuer A is not automatically valid for tenant B. The RS needs a trusted tenant/issuer mapping, not relying on a Client-asserted `X-Tenant-ID` as the sole source.

**Cross-tenant cache risk:** cache for a token belonging to issuer A must not be used as metadata from issuer B. Keys need to be partitioned by issuer/AS and allowed introspection context. The security context must include tenant binding if policy requires, and the RS still enforces permissions on that tenant's data.

**Risk of using the wrong AS:** do not pick an introspection endpoint on your own from the opaque string or a URL in the Client's request. Trusted endpoints must come from verified configuration/routing. An opaque token has no trustworthy issuer field for the RS to decode and choose an AS safely.

## 17. Schema management and metadata changes

The AS and RS are software components that can be deployed at different times. Therefore metadata needs a **stable contract** on field names, data types, representations, and semantics.

### 17.1. Compatible and incompatible changes

| Change | Risk | How to handle |
|---|---|---|
| Adding an optional field like `policy_version` | Older RSs can ignore it if not required. | Document it; ensure existing field meanings do not change. |
| Changing `scope` from string to array | RSs following RFC 7662 may parse it wrongly. | Do not change arbitrarily; use a new profile/version and migrate in a controlled manner. |
| Changing `exp` from seconds to milliseconds | Tokens may have their expiration misjudged. | Keep standard NumericDate; unit test and test expiration boundaries. |
| Removing `aud` required by an RS | RS must reject or hit integration errors. | Change only after updating the contract and safely deploying RSs. |
| Changing audience identifier | In-flight tokens hold the old audience. | Rollout/canary, bounded alias list, monitor until old tokens expire. |
| Adding privileged default scope to a Client | May elevate new token permissions beyond initial consent. | Review client registration, consent, and authorization. |
| Changing issuer or JWT key selection | RS may accept the wrong source or reject valid tokens. | Explicit trust configuration, phased rollout, testing. |

**Do not "fix data errors" by defaulting to full scope, every audience, or infinite lifetime.** When a required field is missing, fix the AS/contract or perform a migration with clear constraints.

### 17.2. Metadata must be tested like an API contract

Fields required by the RS should have schema tests: Boolean `active`, string `scope`, contract-accepted string/string-array `aud`, NumericDate number `exp`, correct source `iss`, and `client_id` as needed. The AS should have tests proving the same token yields consistent metadata across the token store and introspection.

Not every RS needs to read all internal AS metadata; test disclosure permissions of each introspection client to ensure security.

## 18. Token metadata test matrix

| Scenario | Data/condition | Expected result |
|---|---|---|
| Valid opaque token | `active=true`, matching audience/scope/time. | RS may allow **after** object permission check. |
| Revoked token | AS returns `active=false` on a new introspection. | RS rejects, within committed cache latency. |
| Expired token | `exp` has passed or AS returns `active=false`. | Do not accept the token. |
| Wrong `active` type | `{"active":"true"}`. | Reject schema-invalid response; do not coerce to Boolean. |
| Missing `active` | Response only has `scope`. | Fail closed. |
| Missing required `aud` | `active=true` but no audience. | Reject and report integration error. |
| Look-alike spoofed audience | `aud=https://tasks-api.example.com.evil.test`. | Does not match Tasks API. |
| Multi-valued audience | `aud=[tasks-api,reports-api]` per profile. | Apply RS's multi-audience policy, do not blindly accept everywhere. |
| Missing required `scope` | Token active but RS requires `tasks:write`. | Must not perform write operation. |
| Scope substring | Has `tasks:read-all`, requires `tasks:read`. | Does not match without transparent mapping. |
| Client Credentials | `client_id=batch-service`, no user subject. | RS applies service policy, does not infer a user subject. |
| Wrong `exp` unit | Millisecond timestamp instead of seconds. | Detect schema/policy anomaly, do not inadvertently extend lifetime. |
| Unverified JWT claims | Payload contains valid `aud` and `scope`, bad signature. | Do not trust metadata; reject JWT. |
| ID token used as access token | Has `sub`, `aud` intended for Client. | RS rejects incorrect profile/token type. |
| Introspection timeout | No valid cached entry. | Fail closed, return appropriate service error. |
| HTTP 401 from introspection | Wrong RS credentials. | Do not conclude Bearer token is revoked; alert on configuration. |
| Cache used at wrong RS | Tasks active metadata tried at Billing. | Billing still checks audience and rejects. |
| Cross-tenant cache | Issuer A metadata used for tenant B. | Do not accept due to wrong partition/trust binding. |
| Token revoked while cache is live | AS changed state, RS has not seen it yet. | Rejection latency stays within SLO and does not exceed expiration. |
| Old introspection response arrives after invalidation | Cache update race. | Do not recreate `active=true` entry beyond policy. |
| Data permissions changed | Token still has `tasks:read`, user loses project membership. | RS enforces current policy or approved freshness bound. |
| Schema change | AS adds optional field / changes important field type. | Accept compatible new fields; reject violations of required contract. |

Beyond parser unit tests, real integration tests with a test AS are needed to check **metadata source, optional field handling, lifetime, revocation, scope, and audience**. Do not use production tokens or real secrets in test fixtures and logs.

## 19. Case study: metadata for a task management platform

### 19.1. Context

A hypothetical system has:

- **AS:** `https://auth.example.com`.
- **RS Tasks:** `https://tasks-api.example.com`.
- **RS Billing:** `https://billing-api.example.com`.
- **Client Web:** `tasks-web` with Authorization Code + PKCE.
- **Client Batch:** `reports-batch` with Client Credentials.
- AS issues opaque access tokens; RS uses introspection and caches positive metadata for up to 10 seconds per example config.

### 19.2. AS issues a token for Client Web

User `user-42` grants permission to read tasks. The AS creates a token with metadata:

```text
client_id     = tasks-web
subject       = user-42
scope         = tasks:read
audience      = https://tasks-api.example.com
expires_at    = issued_at + 300 seconds
revoked_at    = null
```

The Client receives the token and `expires_in=300`. RS Tasks introspects `active=true`, matching `aud` and `scope`. When the user reads task `t1` in an allowed project, the RS allows it after checking ownership.

### 19.3. Four different failures from the same metadata

**Error A — wrong token used at Billing:** AS may still return `active=true` for the token, but `aud` only points to Tasks. Billing RS rejects for wrong audience, regardless of both APIs trusting the same issuer.

**Error B — Client tries to write data:** token has `scope=tasks:read`, API `POST /tasks` requires `tasks:write`. The token can be verified, yet the request lacks scope so RS returns `403 insufficient_scope`.

**Error C — user loses project permission:** token metadata may still say `scope=tasks:read`, but the user no longer has membership. RS must check current business permissions or an approved permission-cache policy. Scope does not prove ownership on its own.

**Error D — AS revokes the token:** at 10:00:04 AS records revoke, while RS cached `active=true` from 10:00:00 with a 10-second TTL. Without invalidation, RS may keep trusting the metadata until about 10:00:10. If the product requires revocation to take effect within 3 seconds, this configuration **fails**.

### 19.4. Metadata for Client Batch

`reports-batch` has `scope=tasks:read` but does not represent an end user. If the RS needs to read tasks under service permissions, it must check explicit service permission. Do not take `client_id=reports-batch` as `sub=user-42` or apply permissions without a trusted source.

## 20. Operational observability and protecting metadata

A system should measure:

- Ratio of `active=true` vs. `active=false` introspections, broken down by issuer/RS/Client according to permitted sensitivity.
- Rate of responses missing required fields, or wrong types for `active`, `aud`, `scope`, or `exp`.
- Rate of `401` due to invalid token/wrong issuer/audience and `403` due to insufficient scope/business permissions.
- Introspection latency p50/p95/p99, timeouts, 4xx/5xx, and RS authentication errors.
- Cache hit/miss, entry age, effective TTL, and invalidation delay.
- Time from AS revoke until RS actually rejects the token in tests.
- Share of Clients still using old scope/audience/metadata schemas during rollout.
- Errors across service-to-service, multi-tenant, and JWT key rotation if supported alongside.

Logs **should not** contain raw bearer tokens, refresh tokens, introspection credentials, or full sensitive JSON. If correlation by token is needed, use an AS-authorized identifier or keyed digest per policy, with restricted log read access and data retention limits. Metric labels should have bounded cardinality, avoiding per-`jti`/`sub` high-cardinality labels.

**Do not assume every `active=false` is due to revocation**: it could be an expired token, random token, token not meant for the RS, or a disclosure-limiting policy. Root-cause analysis must rely on protected internal audits at the AS.

## 21. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Opaque tokens have no metadata." | Metadata can be associated with the token by the AS and partially returned via introspection. |
| "Having `active=true` means the API must allow it." | Must check issuer/audience/scope/lifetime and permissions on data. |
| "`scope` on the token equals the scope the Client requested." | It must be the **actual scope granted by the AS**, which may be narrower. |
| "`client_id` is the user ID." | Client and subject differ; the grant determines the context. |
| "`aud` is unnecessary if tokens come from the same AS." | Issuer only identifies the source; audience restricts which API may receive the token. |
| "`exp` is in milliseconds." | Normally NumericDate **seconds** in introspection/JWT; `expires_in` is duration in seconds. |
| "`jti` is the bearer string and comes with revocation built in." | `jti` is an ID when issued; revocation requires separate state and policy. |
| "The RS needs to see the entire token store." | Disclose only minimal metadata per the RS's permissions. |
| "HTTP 200 from introspection means the token is active." | The response can be `{"active":false}`. |
| "On AS timeout, treat the token as active to keep SLA." | Without valid evidence, fail closed; cache is used only while valid per policy. |
| "An `active=true` cache entry can live longer than `exp`." | Cache must not extend token lifetime. |
| "If JWT metadata can be read, the metadata is trustworthy." | Must verify signature, issuer, audience, time, and token profile first. |
| "Changing scope metadata in the database updates every RS automatically." | Cache/replication can lag; scopes must not be elevated beyond the authorization grant. |
| "Different tenants with the same scope/audience share tokens." | Need issuer/tenant binding and data permissions in the right trust domain. |

## 22. Self-check questions

**1.** An RS receives opaque token `opq_XYZ`. Can it read `scope` directly from the string?  
**Answer:** No. The RS must obtain metadata from a trusted AS source, typically via introspection, or another controlled verification contract.

**2.** Introspection returns `{"active":true,"scope":"tasks:read"}` without `aud`, while the RS requires audience. Can `aud` be inferred from the API hostname?  
**Answer:** No. Missing required metadata is a policy/contract failure; reject and fix the integration.

**3.** A token has `aud=tasks-api`, `scope=tasks:read`, but the user is not allowed to view task `t42`. May the API return the data?  
**Answer:** No. Scope specifies the action category, whereas object-level permissions must be checked separately.

**4.** Is `expires_in=300` in the token response the same as `exp=300` in introspection?  
**Answer:** No. `expires_in` is a 300-second duration; `exp` is a Unix epoch seconds timestamp.

**5.** The AS returns `active=false`. Can the RS assert with certainty that the user revoked the token?  
**Answer:** No. There are multiple reasons an AS returns false and it does not necessarily disclose the cause.

**6.** The RS cached token metadata from issuer A. Another request for tenant B uses a look-alike token with the same scope. Can the cache be reused?  
**Answer:** No. Cache and validation must bind to the exact token, AS/issuer, tenant, introspection visibility, and RS policy.

**7.** The AS changes scope `tasks:read` to `tasks:write` in the registry. Do older tokens automatically gain write permission?  
**Answer:** No. Permissions of an issued token depend on the authorization grant and granted metadata; elevating privileges requires a valid authorization decision, not inference from a new registry entry.

**8.** Introspection metadata returns HTTP 200 but `active="true"` (string). Can it be coerced to Boolean to permit access?  
**Answer:** No. That is a schema-invalid response; must fail closed.

## 23. Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, token response, scope, `token_type`, and `expires_in`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending Bearer tokens, `invalid_token` and `insufficient_scope` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` and optional metadata fields in an introspection response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation status and related token authority.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definitions of `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): metadata in JWT access tokens and verification constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): indicating target resource/audience when requesting a token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens when downstream requires appropriate audience/scope.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, limiting privileges, and replay protection.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): avoiding profile, algorithm, and trust-source confusion when verifying JWTs.

**Key takeaway:** Token metadata is not merely fields in a JSON object. It is **information and state managed by the Authorization Server**, disclosed in a controlled manner to the Client/Resource Server or embedded in a JWT per a profile. For opaque access tokens, the RS should trust only metadata received through **introspection from a trusted AS** (or a still-valid cache), then check **issuer, audience, scope, lifetime, and object permissions**. Metadata can change or expire; **revocation, caching, schema contract, tenant partitioning, and fail-closed on error** determine whether the system is truly secure.
