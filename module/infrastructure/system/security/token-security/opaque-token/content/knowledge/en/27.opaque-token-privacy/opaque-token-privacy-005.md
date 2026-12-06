# Hiding Usernames

**Chapter:** Privacy  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, an **opaque access token** is a value that a Resource Server (RS) typically cannot decode on its own to read identity or permission info. The Authorization Server (AS) issues the token and can store metadata such as Client, subject, scope, audience, expiration, and revocation state. When the RS needs to verify a token, it typically sends the credential to the **token introspection endpoint (RFC 7662)**. This design creates a privacy opportunity: **there is no need to place the username inside the access token string**.

However, **hiding the username in the token does not equate to user anonymity**. An RS authorized for introspection may still receive `username`, `sub`, or other metadata from the AS; URLs, logs, analytics, caches, and API responses can also expose identity. Furthermore, the **opaque token string itself** is a stable identifier over its lifecycle, so it can be used to correlate requests if exposed. Moreover, the RS may need a **stable subject identifier** to enforce authorization without needing the real username.

The lesson **"Hiding Usernames"** explains how to apply **data minimization, pseudonymous subjects, least-privilege introspection, and metadata path controls**. The goal is to reduce username/email exposure and cross-service identity correlation while the system still accurately verifies `active`, scope, audience, expiration, revocation, and per-resource permissions.

## 1. What does "hiding usernames" mean?

Before designing, define **hidden from whom, at which layer, and under what circumstances**. The same user may have a login username, display email, internal ID, and multiple pseudonymous identifiers across different RSs.

| Potential observer | Usually reasonable privacy goal | Limits to accept |
|---|---|---|
| **Viewer of access token string** | Cannot infer username/email or user ID from token contents. | If holding an active Bearer token, they can attempt to use it; privacy does not replace credential security. |
| **Resource Server needing only authorization** | Receives only required metadata, e.g., audience-scoped pseudonymous `sub`, not real username. | RS can still recognize the same pseudonym across its own requests if needed for authorization. |
| **API Gateway** | Processes only metadata needed for routing, authorization, and status checks. | Gateway is a trusted component that may see requests, tokens, or identity if authorized. |
| **Log/telemetry observers** | No raw tokens, usernames/emails, identity-bearing URLs, or unnecessary identifiers. | Some internal audits still need protected tracing data. |
| **Resource Server of another audience** | Cannot deduce that two pseudonyms belong to the same person from token metadata. | Linkage may still happen via business data, IP, device, or access to other systems. |
| **Authorization Server** | Stores and uses identity mappings only within permitted scope, authorization, and retention policies. | AS usually still knows or can resolve the real account for authentication, governance, and revocation. |

**"Hiding usernames" is a requirement to reduce identifier exposure, not automatically "complete anonymity."** If an application returns email, shipping address, or personal profile details, the RS can still identify the user through business data even when the token carries no `username`.

### Sample scenario

Suppose a user logs in with:

```text
username đăng nhập:       linh.nguyen
user ID nội bộ của AS:    usr-internal-00123

orders-api cần:           biết chủ thể được phép đọc đơn hàng
reports-api cần:          biết chủ thể được phép xem báo cáo
gateway cần:              token active, audience, scope, hạn và binding
observability cần:        request ID để điều tra lỗi, không cần username
```

Low-privacy design: every component receives the same `username=linh.nguyen` and writes it to logs. Minimized design: `orders-api` and `reports-api` receive only **appropriately scoped pseudonymous identifiers**; reverse mapping to the real account sits inside a service managed by the AS or trusted identity system.

## 2. Distinguishing username, `sub`, `client_id`, and opaque tokens

These fields are often conflated, yet have distinct meanings:

| Value | What does it identify? | Can it expose username? |
|---|---|---|
| **`username`** | User name / human-readable identifier, typically used for login or display. | **Directly**, if the field holds the real username. |
| **`sub`** | Subject identifier of the token. | **Possibly** if email/username/internal ID is used as `sub`; **less directly** if a pseudonymous ID is used. |
| **`client_id`** | OAuth Client issued the token or participating in the grant. | Usually not a username; sometimes Client/tenant names still reveal organizational info. |
| **`scope`** | Permissions granted to the token, e.g., `orders:read`. | Not a username; overly specific scopes can still reveal personal roles/status. |
| **`aud`** | Audience/Resource Server the token is intended for. | Not a username; can reveal which services the user accesses. |
| **Opaque access token** | Secret credential requiring AS lookup/status check. | If generated randomly appropriately, **does not encode username into readable text**. Still copyable/linkable across requests. |
| **Internal token ID** | Identifier of token record in Token Store. | Can act as a sensitive data-linking key; should not be exposed/logged freely. |
| **Email/phone/display name** | Contact or display info. | Usually personal data and unneeded for checking `active` or scopes. |

### `client_id` is not a username

For example, `client_id=orders-mobile` means the application Client `orders-mobile`, **not proof of the username of the person holding the device**. With a **client credentials** grant, the token can represent the Client itself with **no individual resource owner**. Never fabricate a fake `username` from `client_id` and record it as a user.

### `sub` does not automatically protect privacy

`sub="linh.nguyen@example.test"` can still leak nearly as much as `username`. `sub="usr-internal-00123"` is less obvious yet can be a **global linkable identifier** across many services. To reduce cross-RS linkage, design **contextual pseudonyms** rather than merely renaming a field.

### An opaque token is not an "encrypted username"

A common design uses a **CSPRNG** to generate high-entropy values:

```text
raw_token = Base64URL(CSPRNG(32 bytes))
AS stores: lookup_tag -> token metadata / state
Client receives: raw_token only
RS sees: raw_token, then asks trusted AS to introspect
```

This is an illustrative model, not the mandatory issuance method of every AS. **Never wrap a username in Base64 and call it an opaque token**. Encoding is reversible, not cryptography, and can expose identity.

## 3. Introspection metadata: which fields are actually required?

**RFC 7662** defines an endpoint for an authorized party to query the AS for access token status. A valid introspection response has the required Boolean **`active` field**; fields such as `username`, `sub`, `client_id`, `scope`, `aud`, and `exp` are **optional per the RFC**, though a separate AS–RS contract may require certain fields for secure authorization.

Example response **leaking username**:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-mobile",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Here, the opaque access token string reveals no username, yet **the introspection response exposes** both username and email.

Example **disclosure-minimized** response for `orders-api`:

```json
{
  "active": true,
  "sub": "ord_sub_T2eU9k7FhQp6s1",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

The identifier `ord_sub_T2eU9k7FhQp6s1` is merely an **illustrative pseudonym**, not a real hash or token. The AS **omits `username`**, and includes `client_id` only if the RS genuinely needs it to enforce policy.

**Do not conclude the second response is "anonymous":** the RS can use `sub` to tie activities of the same person within `orders-api`. The goal is **limiting direct identifying information and reducing cross-domain linkability**.

### Can `sub` be omitted altogether?

**Yes, in some contracts**, if the RS only needs to know the token is active and holds general permissions without needing identity. However, for per-user data, the RS typically needs a **trusted subject identifier** to check ownership or ACLs. Dropping `sub` and letting everyone with `orders:read` read every order is an **authorization bug**, not a privacy improvement.

### When should `username` not be returned?

- The RS checks only `active`, audience, scope, expiration, or sender binding.
- The RS needs a stable identifier to enforce object authorization without needing the real login name.
- The gateway performs only token validation/routing; username serves no purpose there.
- The token was issued via client credentials and has **no user resource owner**.
- The AS wants to limit identity disclosure across independent RSs or third parties.

Return username only in **explicitly purposed flows**, such as a profile service granted access to display info, verifying appropriate consent/authorization mechanisms rather than returning it by default in every introspection.

## 4. Threat model: at which boundaries can usernames leak?

```mermaid
flowchart LR
    U["Người dùng đăng nhập"] --> AS["Authorization Server"]
    AS -->|"opaque token ngẫu nhiên"| C["OAuth Client"]
    C -->|"Bearer token"| G["Gateway / Resource Server"]
    G -->|"Introspection"| AS
    AS -->|"active, scope, aud, pseudonymous sub"| G
    AS --> M["Identity mapping có phân quyền"]
    G --> O["orders-api"]
    G --> R["reports-api"]
    G -.-> L["Audit / log / telemetry"]
    C -.-> B["URL / browser history / analytics"]
    M -.->|"Chỉ luồng được phép"| P["Profile / account service"]
```

### Boundaries and questions

| Boundary | Assets/metadata that may leak | Questions to answer |
|---|---|---|
| **User → AS** | Username, authentication credentials, user/session identifiers. | Does AS prevent username enumeration and avoid logging passwords/PII? |
| **AS → Client** | Access token, refresh token, ID token if present. | Does token response include extra unnecessary username? Does Client put token/identity in URLs? |
| **Client → RS/Gateway** | Raw token, IP/User-Agent, request path. | Does token travel over HTTPS; are headers or URL/history logged? |
| **RS/Gateway → AS** | Token in introspection request, RS credentials, metadata response. | Is caller authenticated/authorized; does AS filter data by audience? |
| **AS → Token Store** | Internal IDs, username ↔ subject mappings, grant/token state. | Who can reverse-lookup pseudonyms? How are encryption/access controls/retention configured? |
| **Gateway → Backend** | Subject, scopes, tenant, verified headers. | Can backend be bypassed or accept Client-declared identity headers? |
| **RS → Log/Cache/Analytics** | Pseudonymous sub, raw token, resource access, errors. | Is metadata used for cross-service correlation? Are retention and redaction enforced? |

**No trust boundary is protected merely because a token is opaque.** A random access token remains a bearer credential; post-introspection metadata still needs authorization and privacy governance.

## 5. Designing identity layers: internal ID, pseudonym, and display name

A useful design splits information into layers:

```text
AS / Identity service:
    internal_user_id = usr-00123
    login_username   = linh.nguyen
    email            = linh.nguyen@example.test

Alias dành cho orders-api:
    subject_alias    = ord_sub_T2eU9k7FhQp6s1

Alias dành cho reports-api:
    subject_alias    = rpt_sub_V6mX3zQp5e7d2

Resource Server:
    Nhận đúng subject_alias theo audience,
    không cần login_username hoặc email để kiểm quyền.
```

A **pseudonym** allows an authorized system to **link back** to the user via a mapping or secret key, so it is not anonymous data. A pseudonym can still be considered information relating to an individual when linkable to that person. Protecting the mapping and restricting usage is critical.

### Two ways to generate pseudonyms

| Method | Approach | Pros | Risks/costs |
|---|---|---|---|
| **Stored random alias** | AS/Identity Service generates a separate random ID per `(issuer, tenant, audience, user_internal_id)` tuple and stores the mapping. | Independent of login name; easy separation across audiences; policy-based rotation. | Must protect mapping table and maintain consistency, migration, and retention. |
| **HMAC-derived deterministic pseudonym** | Uses a secret key and audience context to derive an alias from an **immutable internal ID**. | No need to store alias mappings for every audience if AS can resolve users properly. | Must protect key, handle key rotation and domain separation; same alias remains linkable within one domain. |

For systems requiring lifecycle governance with an existing identity DB, **stored random aliases** are often easier to reason about for mapping, deletion/rotation, and auditing. For large architectures, HMAC can fit well but needs clear key procedures.

### Never use SHA-256(username) as a public pseudonym

```text
# SAI cho privacy:
sub = SHA256("linh.nguyen")

# Vẫn không đủ bảo đảm privacy nếu username dễ đoán:
sub = SHA256("linh.nguyen@example.test")
```

Usernames/emails typically have **low entropy and may appear in dictionaries**. An observer can hash batches of common usernames and match results. Unkeyed hashing **does not protect against identity guessing**. For protected pseudonyms, use **random aliases** or **keyed HMAC** with sound management; even better, use a **stable internal ID** as input rather than a mutable username.

## 6. Per-audience pseudonyms to reduce cross-RS linkability

A user calling `orders-api` and `reports-api` can receive **two different subject identifiers**. Thus, if two RSs improperly exchange log tables, **they cannot link records merely by comparing `sub`** when aliases are independently derived.

### Illustrative example

```text
Issuer: https://auth.example.test
Tenant: enterprise-A
Internal user ID: 1c6d6b8a-... (ổn định bên AS)

Audience: api://orders
    sub = "ord_sub_T2eU9k7FhQp6s1"

Audience: api://reports
    sub = "rpt_sub_V6mX3zQp5e7d2"
```

**No RFC 7662 rule forces the AS to return per-audience pseudonyms.** This is a **system privacy policy**. If a token has **multiple audiences**, the AS must clarify:

1. Which introspection caller represents which RS?
2. Does the AS support **filtered responses per authenticated RS**?
3. If `sub` is per-audience, which alias does the AS pick when a token targets multiple RSs?
4. Is the gateway an independent RS or merely verifying on behalf of backends? Does it pass the right domain alias?
5. If RSs genuinely need to share an identifier, there must be an **explicit purpose/permission** instead of reusing a global user ID by default.

One way to cut complexity is **issuing narrow-audience tokens per RS**. When the AS provides responses per authenticated RS, it can select the right audience pseudonym. Yet **never accept an `audience` parameter self-declared by the caller** and return mappings for other RSs; enforce permissions and bind context sources.

### Per-audience pseudonyms can still be linked

Different aliases **do not prevent** linkage through other signals: phone numbers, emails in API payloads, transaction characteristics, device fingerprints, IPs, timestamps, shared correlation IDs, or an insider with mapping privileges. The accurate statement is **reducing one direct linking path**, not guaranteeing the user cannot be identified.

## 7. Keyed pseudonym derivation: principles and limits

An illustrative HMAC design:

```text
key = privacy_pseudonym_key_version_3
input = length_prefixed_encode(
    "oauth-rs-subject-v1",
    trusted_issuer_id,
    trusted_tenant_id,
    trusted_resource_audience,
    immutable_internal_user_id
)
sub = "psub_" + base64url(HMAC_SHA256(key, input))
```

This is **pseudocode illustrating the principle**, not an algorithm mandated by OAuth/RFC 7662. Minimum conditions:

- **Domain separation:** distinguish RS pseudonyms from token lookup tags, refresh tokens, and other HMAC purposes; never reuse the same key/context arbitrarily.
- **Unambiguous serialization:** use length-prefixing or fixed-schema encoding, avoiding separator collisions in `issuer|tenant|audience|user`.
- **Stable input:** use an immutable authoritative user ID; usernames/emails can change or be recycled.
- **Strong key protection:** restrict who can compute HMAC; use KMS/HSM/secret manager per threat model, never log keys or internal inputs.
- **Never expose reverse mapping:** RSs can use pseudonyms, without having an API to look up usernames solely from `sub`.
- **Key rotation and migration plan:** changing keys can change aliases; ACLs, business data, and account links need controlled migration.
- **Never take audience/tenant inputs from untrusted headers** to trick the AS into minting wrong-domain pseudonyms.

### HMAC does not turn data into anonymous data

A deterministic alias can still link **all requests of one person within the same audience**. Anyone holding the key or mapping can identify the subject. If the alias appears in logs/URLs and API responses, linkability risk remains. Furthermore, if the HMAC key leaks and the user ID space is enumerable, an attacker can test mappings offline.

**Avoid confusing "cannot read username immediately" with "cannot link data back to the user."**

## 8. Data stores: separating usernames and mappings from the Token Store

Multiple physical databases are not mandatory, yet **purposes and permissions must be separated**:

| Data group | Typical fields | Who actually needs it? |
|---|---|---|
| **Identity records** | `internal_user_id`, `username`, email, account status. | Authorized identity/AS service, permissioned authentication support workflows. |
| **Subject aliases** | `issuer`, `tenant`, `audience`, `subject_alias`, `internal_user_id`. | Component managing identity mappings; RSs typically know only their own aliases. |
| **Opaque token state** | `lookup_tag`, `client_id`, internal subject ID, scope, aud, exp, revoked, binding. | AS/token services needing to issue, introspect, revoke. |
| **RS authorization state** | Per-audience `subject_alias`, object ownership/ACLs. | Specific RS per business permissions. |
| **Audit metadata** | Request ID, authorization decision, timestamp, safe internal reference. | Staff/software authorized for investigations. |

### Illustrative schema with random aliases

```sql
-- Schema minh họa PostgreSQL, không phải schema OAuth tiêu chuẩn.
CREATE TABLE user_subject_aliases (
    issuer_id        TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    resource_audience TEXT NOT NULL,
    internal_user_id UUID NOT NULL,
    alias_id         UUID NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (
        issuer_id, tenant_id, resource_audience, internal_user_id
    ),
    UNIQUE (
        issuer_id, tenant_id, resource_audience, alias_id
    )
);

-- Một user có thể có một alias riêng cho mỗi audience.
-- alias_id phải được sinh bằng CSPRNG/UUID v4 đáng tin, không suy từ username.
```

**Warning:** this table still contains re-identifiable mappings and must be protected. Do not grant `SELECT internal_user_id` on this table to every RS and claim usernames are hidden. RSs should receive only approved aliases; the AS/Identity Service retains mapping rights.

### Resolving an alias to `sub`

```text
function get_subject_for_resource(internal_user_id, trusted_context):
    audience = trusted_context.authorized_resource_audience
    alias = lookup_alias(
        issuer_id,
        tenant_id,
        audience,
        internal_user_id
    )
    if alias not found:
        alias = atomically_create_random_alias_for_namespace()
    return encode_public_alias(alias)
```

Alias creation needs **unique constraints/atomic upserts** so concurrent requests do not generate two different identifiers for the same person and audience. If alias creation fails, **never fall back to the real username** to "keep the API running."

## 9. Resource Server authorization without knowing the username

Hiding usernames **does not mean the RS skips per-user authorization**. The RS must still verify:

1. Token `active:true` from a trusted AS (or valid unexpired cached result).
2. Accepted issuer/tenant, audience **matching the target RS**.
3. Granted scope satisfies the operation, e.g., `orders:read`.
4. Lifetime, revocation, and DPoP/mTLS bindings if sender-constrained.
5. **Permissions on the specific object**, e.g., whether an order belongs to this pseudonymous subject.

### Authorization example with a pseudonym

```text
Introspection -> {
  active: true,
  sub: "ord_sub_T2eU9k7FhQp6s1",
  scope: "orders:read",
  aud: ["api://orders"]
}

orders-api:
  order_42.owner_subject_alias = "ord_sub_T2eU9k7FhQp6s1"
  => subject alias matches AND scope/audience valid -> allow

  order_99.owner_subject_alias = "ord_sub_OTHER"
  => object ownership mismatches -> deny
```

**Scope `orders:read` does not automatically allow reading all orders**. Without needing the real username, the RS can store owner aliases in its own audience or query an authorized authorization service. Business data must still enforce **tenant** boundaries and protect against **Broken Object Level Authorization (BOLA)**.

### When a user's display name is needed

An RS might need to return `display_name` on a profile screen or exported report. That is a **different purpose from token validation**. Solve it with a **Profile API carrying its own authorization and data minimization**, rather than having the AS attach username to every introspection response.

**Do not assume UserInfo (OpenID Connect) must be used to introspect access tokens.** UserInfo serves a distinct protocol and contract; accessing profile details requires appropriate scopes/authorization, rather than taking a token with `orders:read` and inferring permission to read the user's email.

## 10. Returning introspection responses per caller's permissions

Not every RS must receive the same response. An AS can implement **least-disclosure introspection**:

- Authenticate the caller via registered credentials (`client_secret`, mTLS, private key assertion, or accepted mechanism).
- **Authorize which token types and audiences the RS/gateway may introspect**.
- Filter metadata by **purpose**: `orders-api` needs pseudonymous `sub` and scope, whereas the gateway needs only routing/validation fields.
- Omit `username`/email if the caller does not need and lacks permission for them.
- For inactive, unknown, or out-of-scope tokens, **do not disclose sensitive metadata**; handle per RFC 7662 and AS policy.
- Log each metadata release decision using a **safe audit reference**, without copying raw tokens or PII-laden responses into ordinary logs.

### Per-caller response model

```mermaid
sequenceDiagram
    autonumber
    participant RS as orders-api (authenticated)
    participant AS as Authorization Server
    participant DB as Token + alias store
    RS->>AS: POST /introspect với opaque token
    AS->>AS: Authenticate + authorize introspection caller
    AS->>DB: Lookup token, active/exp/revoked/aud
    DB-->>AS: Metadata nội bộ + internal_user_id
    AS->>DB: Resolve alias cho api://orders
    DB-->>AS: orders-scoped subject alias
    AS-->>RS: active=true, sub=pseudonym, scope, aud, exp
    Note over AS,RS: Không trả username/email nếu không cần
```

### Request and response example

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_EXAMPLE_RANDOM_TOKEN&token_type_hint=access_token
```

Minimized response:

```json
{
  "active": true,
  "sub": "ord_sub_T2eU9k7FhQp6s1",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

`token_type_hint` is a **hint**, not proof that the token is of the specified type. In RFC 7662 introspection, `scope` is a **space-separated string of scopes**, not a JSON array; `aud` may be a string or array depending on standard/contract specs.

### An RS cannot query tokens of another audience

If `reports-api` uses its introspection credentials to query a token meant only for `orders-api`, the AS must not expose the username or `orders-api` alias. Per AS policy and the RFC, the result can be **`active:false`** for a party not permitted to know the token is active. The RS must still **check `aud` itself** when metadata is returned.

**Never use an unauthenticated introspection endpoint or a single credential shared across all third parties** if it returns personal info for every token.

## 11. Per-audience pseudonyms via an API Gateway: avoiding boundary confusion

An API Gateway can act as a **common introspection point** for multiple RSs:

```text
Browser / Mobile Client
  -> Gateway
     -> orders-api (audience api://orders)
     -> reports-api (audience api://reports)
```

Problem: if the AS sees only the gateway as caller, how does it pick the right pseudonym for each audience?

### Possible architectures

| Model | Handling | Risks to control |
|---|---|---|
| **Each RS introspects itself** | AS receives distinct credentials and knows the RS audience. | More AS connections; needs strong credential permissions and separate caches. |
| **Gateway authorized to introspect for RSs** | Gateway knows the authenticated route and requests/forwards only metadata needed for the target audience per AS contract. | Never let Clients pick audiences to see another RS's alias; never send all audiences' metadata to every backend. |
| **Gateway validates only; RS fetches aliases from identity/authz service** | Gateway forwards an integrity-protected internal identity assertion; RS retrieves aliases per permission if needed. | Prevent header spoofing; protect service-to-service calls and mapping results. |
| **Narrow-audience tokens per RS** | AS issues separate tokens for `orders-api` and `reports-api`. | Increases token/flow count yet reduces audience confusion and broad ID linkage. |

**Forbid trusting self-declared headers** like `X-Username`, `X-User-Id`, `X-Verified-Subject` from the Internet. When a gateway passes verified metadata to backends, it must **strip/overwrite external headers** and use authenticated internal connections or proper integrity mechanisms.

### Never use a global pseudonym just for caching convenience

An easy-to-implement cache might store:

```text
opaque_token_A -> {
   active: true,
   sub: "internal-user-00123",
   username: "linh.nguyen",
   aud: ["api://orders", "api://reports"]
}
```

Then the gateway sends this object to every backend. That **increases exposure of usernames and global identifiers**. A privacy-aware cache must separate:

- Common minimal metadata for **token validation**, protected with restricted read permissions.
- **Per-RS/audience** metadata used for authorization, with appropriate pseudonyms.
- TTL/`Cache-Control` and revocation policies; caches must never retain `active:true` past permitted expiration.

## 12. Logs, traces, token indexes, and audits: never turn usernames into public correlation keys

A common leak source is **logs and observability**, even after the AS removes `username` from introspection.

### What should not be logged by default

- Raw `Authorization: Bearer ...`, refresh tokens, DPoP proofs, or introspection credentials.
- URLs containing `username`, `email`, `access_token`, `code`, or sensitive `state`.
- Full introspection responses containing `sub`/`username`/`client_id` and unneeded metadata.
- Emails/usernames in exception messages, SQL traces, analytics payloads, session replays, or APM tags.
- Internal user IDs, alias mappings, or HMAC lookup tags as **unrestricted public trace IDs**.

### What should be logged?

| Log field | Purpose | Notes |
|---|---|---|
| **Random `request_id`** | Link logs of **a single request**. | Never reuse long-term to track users across systems. |
| **Permitted `route_id` / audience** | Know which API handled the request. | No need to attach username. |
| **Authorization outcome** | Allowed/denied with categorized reason code. | Avoid exposing tokens or PII in messages. |
| **AS/introspection latency and errors** | Operations, capacity, fault diagnosis. | Never log request bodies containing tokens. |
| **Permissioned audit subject reference** | Investigate sensitive actions when authorized. | Separate from public app logs, with distinct retention and access controls. |

### Never use `SHA256(username)` as a correlation ID

A stable hash of username/email creates an **identifier linkable across all services** and guessable via dictionaries. Instead, use **request IDs** for observability; if audits genuinely need per-user correlation, use **permissioned internal references, domain-scoped pseudonyms, or keyed HMACs** with suitable retention.

### Token lookup tags are not privacy aliases

The AS can store **HMAC(raw token)** in the Token Store for lookups without storing raw tokens. Lookup tags **differ** from pseudonymous `sub`:

```text
token lookup tag    -> một credential/token cụ thể
subject alias       -> một chủ thể trong audience / miền được phép
request correlation -> một request/trace cụ thể
```

Mixing these three IDs enables off-purpose linkage. Lookup tags can still be sensitive metadata and should not be logged/returned over APIs just because "they are not raw tokens."

## 13. Browser history, URLs, and displayed metadata

An opaque token without a readable username **does not make token-bearing URLs safe**. If an app navigates to:

```text
https://app.example.test/dashboard?access_token=opa_RANDOM_TOKEN
```

the token string remains a credential that can be copied, logged, captured by analytics, or saved in browser history. If someone obtaining the URL can use the token, **user privacy can still be breached through APIs** without ever reading a username from the token.

### URLs to avoid

```text
# Không đưa username thật vào URL của API nội bộ chỉ để định danh:
/orders?username=linh.nguyen

# Không đưa email vào query dùng như access-control selector:
/profile?email=linh.nguyen@example.test

# Không đưa token vào URL:
/callback#access_token=opa_RANDOM_TOKEN
/orders?access_token=opa_RANDOM_TOKEN

# Ưu tiên route dùng ID đối tượng không mang PII và kiểm quyền:
/orders/42
```

**Object IDs free of usernames can still be guessed or leaked**, so the RS must enforce object-level authorization. Clean URLs reduce data leakage; they are **not a sufficient condition to grant access**.

### Browser flows to adopt

For browser-based OAuth Clients, prefer **Authorization Code + PKCE** instead of returning access tokens directly in authorization responses. With a BFF, OAuth tokens can stay server-side while the browser uses a protected session cookie. However, **authorization codes** can still appear transiently in callback queries, requiring single-use handling, state/PKCE, log redaction, and clean redirects.

The `Authorization` header keeps tokens out of browser history URLs, yet tokens can still leak if the frontend suffers XSS, proxies log headers, or backends forward incorrectly. Defend the entire path.

## 14. Opaque tokens, JWTs, and privacy limits

A JWT access token typically has a **Base64URL-encoded payload, not encrypted by default**, so anyone holding the JWT can decode claims like `sub`, email, or username if the AS placed them in the payload. Opaque tokens typically prevent the RS from reading claims from the string, **yet the AS can still supply metadata via introspection**.

| Aspect | Opaque access token | Self-contained JWT access token |
|---|---|---|
| Token string seen by holder | Typically a non-self-describing value without recognizable username. | Payload claims are readable unless encrypted, even when signed. |
| How does RS learn subject? | Via introspection or an authoritative metadata channel. | Via signature-verified claims and constraints. |
| Can username be minimized? | **Yes**, by omitting username from token and filtering introspection responses. | **Yes**, by omitting username/email from JWT and using pseudonymous `sub`. |
| Revocation before expiry | AS changes state; RS must introspect or check a trusted status source. | May need revocation lists, introspection, or equivalent; does not update all RSs instantly by default. |
| Absolute privacy? | **No.** Tokens, introspection, and logs can still link. | **No.** Claims, IDs, logs, and callers can still link. |

**Privacy is not simply "choosing opaque over JWT."** Choosing opaque helps control where claims are disclosed, yet sound design also requires **minimizing data at the source, filtering per audience/RS, and controlling caches/logs**.

### Do encrypted JWTs solve everything?

Even with JWE or encrypted claims, **parties holding the decryption key** still see the metadata. Information from requests, user profiles, URLs, token replay, and logs persists. The system must decide **who is actually permitted to know the username**, rather than merely encrypting it and distributing it everywhere.

## 15. Caching, expiration, and revocation from a privacy perspective

Introspection caches usually aim to cut RS↔AS latency. Yet they also create extra **copies of metadata**.

### Cache minimization rules

1. **Cache only required fields**, never storing `username`/email if the RS is unauthorized to receive them.
2. Bind cache keys to issuer, tenant, token type, RS/audience, and proper authorization context; never let audience A's pseudonym appear in B.
3. If the AS sends **`Cache-Control: no-store`**, do not cache that response; other caches must obey the AS contract.
4. Positive cache TTL **must not exceed `exp`** if known, nor exceed revocation budgets and AS limits.
5. When a token is revoked, cached active metadata can go stale; enforce invalidation or TTLs meeting SLAs.
6. When a token expires/is revoked, do not keep PII metadata beyond approved retention merely because caches have not swept yet.
7. Access-control cache reads/writes; never put raw tokens or full introspection responses into shared metrics/logs.

### Lifecycle example

```text
T0: AS cấp token A, exp=T0+600
T1: orders-api introspect A -> active=true, sub=orders_alias
T2: orders-api cache metadata tối thiểu trong TTL được phép
T3: AS revoke A
T4: RS nhận invalidation hoặc cache hết TTL
T5: RS introspect lại -> active=false

Privacy:
  - Không copy username thật vào cache.
  - Khi inactive, không trả username/alias thừa.
  - Có thời hạn dọn cache/audit riêng, phù hợp chính sách.
```

**Token expiration and audit retention durations are different.** A token expired at 09:10 must be rejected even if audit records remain; conversely, audits have no automatic reason to store usernames/emails forever.

### A cache hit is not proof of the "current user"

A cached `active:true` confirms token status within a permitted window. For bearer tokens, **someone holding a stolen token can still use it**. If sender-constraining (DPoP/mTLS) applies, the RS must still verify the current proof/certificate, never using cached active status to skip binding.

## 16. Error messages, user enumeration, and auxiliary metadata

Usernames can leak **outside tokens**, through how AS/RS return errors:

```text
# Không nên tiết lộ thông tin tài khoản không cần thiết:
"Username linh.nguyen tồn tại nhưng tài khoản đã bị khóa."
"Token thuộc tài khoản linh.nguyen@example.test đã bị revoke."

# Thông báo tổng quát hơn ở ranh giới công khai:
"Thông tin xác thực không hợp lệ."
"Không có quyền truy cập tài nguyên này."
```

### Distinguishing denial reasons from error contents

- **HTTP 401**: missing/invalid/expired/revoked token in how the RS handles credentials; no need to announce the subject's username.
- **HTTP 403**: valid token lacking scope/permission for the resource; avoid leaking another person's permissions/username in bodies.
- **HTTP 503**: AS/DB introspection unavailable leaving the RS unable to verify when no valid cache applies; **never pretend username X's token was revoked**.
- **Introspection HTTP 200 + `active:false`**: per RFC 7662, never use this case to reveal why an unknown/inactive token is disallowed.

Overly specific messages during **login, password reset, or username lookup** can also create **user enumeration**. That is a related privacy goal distinct from whether tokens carry `username`; check **response bodies, statuses, timing, and rate limiting** against the threat model.

### Fields that can leak indirectly

`scope="admin:superuser"`, `aud="api://medical-records"`, `client_id="sensitive-tenant-app"`, or detailed error codes can expose **roles, apps, or access behavior** even when usernames are removed. Data minimization must cover all metadata, not just one field.

## 17. TypeScript example: filtering introspection by RS permissions

This snippet illustrates the **response-building layer after the AS has authenticated/authorized the caller and checked state**. It is not a complete production endpoint; token lookup, caller authentication, TLS, key management, and auditing must be implemented separately.

```typescript
type ResourceContext = {
  issuer: string;
  tenant: string;
  audience: string;
  canReadSubjectAlias: boolean;
};

type ActiveTokenState = {
  active: boolean;
  issuer: string;
  tenant: string;
  audiences: string[];
  scopes: string[];
  exp?: number;
  internalUserId?: string;
};

type MinimalIntrospection = {
  active: boolean;
  sub?: string;
  scope?: string;
  aud?: string[];
  exp?: number;
};

// resolveAlias phải dùng nguồn identity đáng tin + namespace issuer,
// tenant, audience, user và kiểm quyền. Không nhận alias từ Client.
function buildIntrospectionResponse(
  token: ActiveTokenState,
  rs: ResourceContext,
  resolveAlias: (
    internalId: string,
    context: ResourceContext
  ) => string | undefined
): MinimalIntrospection {
  if (
    token.active !== true ||
    token.issuer !== rs.issuer ||
    token.tenant !== rs.tenant ||
    !token.audiences.includes(rs.audience)
  ) {
    return { active: false };
  }

  const result: MinimalIntrospection = {
    active: true,
    scope: token.scopes.join(" "),
    aud: [rs.audience]
  };

  if (token.exp !== undefined) result.exp = token.exp;
  if (rs.canReadSubjectAlias && token.internalUserId !== undefined) {
    const alias = resolveAlias(token.internalUserId, rs);
    if (alias !== undefined) result.sub = alias;
  }

  return result;
}
```

**There is no `username` field in the response type**. However, a production implementation must add:

1. **RS authentication and authorization before calling the function**; `ResourceContext` must come from trusted config/credentials, not Client bodies.
2. **Checks for `expires_at`, `not_before`, revocation, token kind, grant/account policies** before setting `active=true`; the example assumes `ActiveTokenState` was already safely evaluated by the AS.
3. **Data validation** and distinguishing unknown/inactive tokens from DB/AS errors; never return `active:true` when metadata is missing or dependencies fail.
4. **Returning scope/exp/aud only when permitted by contract**, choosing a contract with enough data for the RS to enforce authorization.
5. **Never falling back to username/email** if an alias is not found; if the RS mandates a subject for authorization, a missing alias must result in **denying access** at the RS or an appropriate contract error.
6. **Never exposing the alias lookup function**, HMAC keys, or internal IDs in APIs/analytics.

### Testing metadata filtering

```typescript
// Pseudocode test fixture — không thay thế kiểm endpoint AS thật.
const rsOrders: ResourceContext = {
  issuer: "https://auth.example.test",
  tenant: "enterprise-A",
  audience: "api://orders",
  canReadSubjectAlias: true
};

const state: ActiveTokenState = {
  active: true,
  issuer: "https://auth.example.test",
  tenant: "enterprise-A",
  audiences: ["api://orders"],
  scopes: ["orders:read"],
  exp: 2000000600,
  internalUserId: "usr-internal-00123"
};

const reply = buildIntrospectionResponse(
  state,
  rsOrders,
  () => "ord_sub_T2eU9k7FhQp6s1"
);

if (reply.active !== true || reply.sub !== "ord_sub_T2eU9k7FhQp6s1") {
  throw new Error("Incorrect authorized pseudonym mapping");
}
if ("username" in reply || "email" in reply) {
  throw new Error("Unnecessary direct identifier exposure");
}

const wrongRs: ResourceContext = {
  ...rsOrders,
  audience: "api://reports"
};
const denied = buildIntrospectionResponse(
  state,
  wrongRs,
  () => "should-not-be-returned"
);
if (denied.active !== false || denied.sub !== undefined) {
  throw new Error("Cross-resource identity disclosure");
}
```

**Limitation of this test:** these are unit-level assertions on response filtering and cannot test caller authentication, transport, profile mapping, caching, or log contents. Real integration tests against properly configured AS/RS are required.

## 18. Opaque token privacy test matrix

| Group | Scenario | Expected outcome |
|---|---|---|
| **Token value** | Generate opaque access tokens for two different usernames. | Cannot infer username from tokens; CSPRNG/entropy meets policy. |
| **Token response** | Client receives access token from token endpoint. | No extra username/email fields; response `no-store` per OAuth. |
| **Minimal introspection** | RS needs only active, scope, aud, exp. | Does not receive `username` or unneeded `sub`. |
| **User-bound introspection** | `orders-api` needs per-user authorization. | Receives permitted pseudonymous `sub`, not real username. |
| **Unauthorized introspection** | Credentials of an RS from another audience query orders token. | Does not expose username or orders alias; AS/RS handle denial safely. |
| **Cross-audience** | Same user accesses orders and reports. | Two distinct aliases per policy; cannot match via `sub` alone. |
| **Within-audience** | Same user calls orders repeatedly. | Alias remains stable enough for business authorization if contract requires. |
| **Username change** | User changes login name/email. | Internal alias can stay stable; ACLs do not break from keying on username. |
| **Client credentials** | Token has no individual resource owner. | Does not fabricate a fake username from `client_id`. |
| **Object authorization** | Has `orders:read` scope yet order belongs to another alias. | Rejected; privacy does not weaken authorization. |
| **Gateway** | Gateway forwards identity headers to backend. | Rejects self-declared `X-Username`; sends metadata matching audience. |
| **Cache** | RS caches introspection responses. | Caches only needed fields, obeys `no-store`/`exp`/TTL and tenant boundaries. |
| **Expired/revoked** | Token expired or revoked by AS. | `active:false`; no extra username/alias returned. |
| **Logging** | Raw token or username appears in requests/responses. | Headers, URLs, and audits/traces redact; no excessive PII stored. |
| **Browser history** | Token/username placed in query/fragment. | Flows prevent credentials/PII in URLs; do not rely solely on clearing history. |
| **Pseudonym inference** | `SHA-256(username)` published. | Tests/design catch dictionary risk; replace with random alias/suitable HMAC. |
| **Key rotation** | Rotating pseudonym HMAC key. | Migration exists, ACLs do not break, old mappings do not leak. |
| **Identity deletion** | Account deleted/anonymized per policy. | Retention, alias mappings, audits, and backups follow policy rather than infinite retention. |
| **Client data leak** | UI/API responses return name/email for another purpose. | Profile authorization and purpose limitation; never confuse hiding in token with hiding everywhere. |
| **AS outage** | Introspection times out with no valid cache. | Fail closed, never grant access or leak metadata in errors. |
| **DPoP/mTLS** | Sender-bound token has raw token leaked. | RS still verifies proof/certificate; no Bearer downgrade. |

### How to test without creating extra leaks

- Use **synthetic accounts and tokens in test environments**, never putting real usernames/tokens in reports.
- Inspect **serialized JSON** responses, logs, SQL/query traces, cache records, and analytics; do not inspect only internal TypeScript objects.
- Test **multiple RSs and tenants**, including multi-audience tokens or gateways introspecting for backends.
- Use **test principals** with two different usernames under the same policy to see which fields vary; never conclude "unlinkable" merely because an alias format looks random.
- Measure latency/revocation lag without emitting raw tokens into telemetry.

## 19. Anti-patterns that defeat username hiding

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Using `Base64(username)` as an opaque token. | Reversible, directly leaks identity; token may be guessable. | Generate token via CSPRNG, keep metadata at AS. |
| Dropping `username` yet putting email into `sub`. | Still directly exposes identifier. | Use pseudonyms suited to purpose/audience. |
| Replacing `username` with `SHA256(username)`. | Low-entropy usernames can be guessed offline. | Random aliases or keyed HMAC with context scope. |
| Using the same global `sub` for all RSs not needing shared identity. | RSs can easily link users across services. | Per-audience/RS aliases when policy permits. |
| Returning all token metadata to every introspection caller. | Uninvolved RSs receive username/email/roles. | Authenticate/authorize callers and filter responses to need. |
| Filtering username yet logging full introspection JSON. | Personal data still leaks through observability. | Redact, minimize fields, and separate audit access. |
| Gateway introspects properly then sends `X-Username` to every backend. | Broadcasts username beyond purpose. | Forward only needed integrity-protected alias/context per route. |
| Trusting Client-supplied `X-Verified-Subject`. | Spoofs identity/authorization, not just a privacy violation. | Strip headers, protect service-to-service trust. |
| Dropping `sub` to "hide names" without checking object ownership. | Exposes other users' data even with active/valid-scope tokens. | Pseudonymous authorization or trusted authorization service. |
| Using raw tokens or token HMAC lookup tags as public correlation IDs. | Linkable credential, expands exposure surface. | Separate request IDs, permissioned audit references. |
| AS returns error "linh.nguyen's token was revoked." | Leaks identity and account state. | Generic messages at external boundary, permissioned internal audit. |
| Caching `active:true`/PII indefinitely. | Metadata lingers long after expiry/revocation, raising exposure risk. | TTLs, `no-store`, retention, and deletion policies. |
| Pseudonym rotation without migration. | ACLs and business data lose links or misassign users. | Controlled versioning/migration, end-to-end testing. |
| Assuming opaque tokens mean absolute anonymity. | Ignores API payloads, IPs, device fingerprints, and linkability. | Threat model entire data path, purpose-based disclosure. |
| AS returns `username=client_id` for Client Credentials. | Wrong subject model; misleading audit records. | Distinguish application principals from resource owners. |

## 20. Implementation checklist and key takeaways

Before taking a **username-hiding** solution to production:

1. **Define hidden from whom, at which boundaries, and the desired level of pseudonymization.** Never promise absolute anonymity from opaque tokens alone.
2. **Generate high-entropy access tokens**, never encoding usernames/emails into tokens, URLs, or token prefixes.
3. **Introspection complies with RFC 7662**: Boolean `active` is required, `username`/`sub` are optional; RS contracts request only truly needed fields.
4. **Distinguish `client_id`, `sub`, and username**; client credentials grants have no human resource owner.
5. **Maintain per-audience pseudonym policies** if cross-RS linkage must be reduced; use stored random aliases or keyed HMACs, never unkeyed hashes of low-entropy usernames.
6. **Protect reverse mappings**, separating permissions for identity service, Token Store, RS authorization, and audits; never emit global internal user IDs arbitrarily.
7. **RSs still enforce full authorization**: active, audience, scope, expiration, revocation, sender binding when applicable, and object ownership/tenant.
8. **Authenticate and authorize introspection callers**, preventing other RSs from viewing out-of-scope aliases/metadata and never returning usernames over open endpoints.
9. **Gateways filter/forward metadata per trusted route**, never trusting identity headers from the Internet or using shared caches that leak aliases across RSs.
10. **Logs/analytics/browser URLs contain no raw tokens or excess PII**; use request IDs and permissioned audit references, never username hashes as public trace IDs.
11. **Caches have explicit TTLs/retention**, respecting `Cache-Control`, expiration/revocation, and limiting data copies.
12. **Handle user profiles on a separate channel** with appropriate purpose/permissions; never turn introspection into a profile API.
13. **Test cross-audience/cross-tenant isolation**, username changes, account deletion, key rotation, API access control, log redaction, and AS outages.
14. **Evaluate residual linkability** via IP, behavior, payloads, access timing, or data in connected systems.

### Self-check questions

**1. Why do opaque access tokens usually hide usernames better than JWTs with email claims?**  
Because opaque strings do not self-contain readable claims for RSs/token holders; the AS decides which metadata is disclosed via introspection. However, if the AS returns `username`/`sub=email`, privacy can still break at the introspection layer.

**2. Can `username` be removed from introspection responses?**  
Yes. Under RFC 7662, `username` is optional. Keep fields sufficient for RS authorization; for per-user APIs, a pseudonymous `sub` can replace the real username.

**3. Why is `SHA256(username)` insufficient protection?**  
Because usernames/emails are guessable or enumerable; attackers can hash candidates and compare. Random aliases or keyed HMACs with domain separation lower this risk.

**4. Why might the same user have different `sub` values between orders-api and reports-api?**  
To reduce the ability of two RSs to link users solely via `sub`. This is a design policy, not an OAuth requirement. Other data channels may still allow linkage.

**5. If an RS receives neither username nor `sub`, is an active token enough to allow reading anyone's order?**  
No. The RS must enforce object-level authorization. If a principal is needed, supply a trusted alias or use an authorization service; never skip ownership checks to hide names.

**6. Does pseudonymization replace transport encryption or revoking leaked tokens?**  
No. A leaked Bearer token can still be reused. TLS, token binding when needed, expiration, revocation, cache policies, and response filtering are independent layers.

**Core takeaway:** **Hiding usernames is more than deleting the `username` field**. Opaque access tokens reduce identity exposure **directly in the credential string**, yet RSs can receive metadata from introspection and auxiliary systems can record traces. Strong privacy requires **data minimization, purpose/audience-scoped pseudonymous subjects, authorized metadata release, and protection of mappings/logs/caches**, without **weakening token validation, scope, audience, lifetime, revocation, or business authorization**.

### Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
