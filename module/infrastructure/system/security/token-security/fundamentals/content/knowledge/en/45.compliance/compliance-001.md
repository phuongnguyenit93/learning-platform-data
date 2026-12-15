# Data Minimization in Tokens

Access tokens typically pass through multiple components: clients, API gateways, service meshes, backends, and resource servers. Every component that receives a token can read or use a portion of the data inside it. If a token contains an email address, phone number, full name, date of birth, home address, a large list of groups, or unnecessary business information, personal data is disseminated more broadly than required for authentication and authorization purposes.

**Data minimization in tokens** is the principle of including in a token only the claims genuinely required for the resource server to make a defined security decision. A token must carry enough information to verify the issuer, audience, lifetime, and required permissions, while limiting data that can identify, link, or expose users.

This lesson belongs to the **Compliance** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The topic connects to the trust model and token lifecycle: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; understanding issuance, claims validation, scope, audience, storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

After this lesson, you can:

- Determine which data is truly needed in an access token and which data should be looked up on the backend.
- Distinguish direct identifiers, pseudonymous identifiers, authorization data, and business data.
- Choose between JWTs and opaque tokens based on verification, revocation, privacy, and operational needs.
- Reduce redundant claims and avoid leaking PII through tokens, logs, traces, URLs, and caches.
- Use audience-specific tokens, token exchange, and scopes to limit exposed data.
- Build processes for validation, retention, revocation, and compliance evidence across the token lifecycle.

## 1. Why Do Tokens Need Data Minimization?

Suppose an application issues the following JWT:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api", "inventory-api", "payments-api"],
  "email": "alice@example.com",
  "phone_number": "+84901234567",
  "full_name": "Alice Nguyen",
  "date_of_birth": "1995-04-12",
  "home_address": "12 Example Street",
  "groups": ["employee", "finance", "warehouse", "support"],
  "tenant_id": "tenant-acme",
  "scope": "orders:read orders:create inventory:reserve payments:charge",
  "exp": 1795509000
}
```

If this token is sent to all three APIs, each API can receive the email, phone number, date of birth, address, and groups unrelated to its function. A service that only needs to check inventory reservation permissions still sees the user's personal information and financial permissions.

The risks include:

- **Broad data exposure:** every proxy, gateway, middleware, or service can read a signed but unencrypted JWT payload.
- **Increased linkability:** the same identifier or attribute repeated across multiple APIs allows systems to correlate a person's activities.
- **Leakage via logs/traces:** tokens get recorded in header dumps, exceptions, APM tools, or support bundles.
- **Stale data:** information in a JWT is typically a snapshot at issuance time; changes to email, role, or membership can cause old claims to persist until the token expires or is revoked.
- **Expanded incident blast radius:** a stolen token can expose data and permissions beyond what an attacker needs for a single operation.
- **Increased operational cost:** large tokens increase bandwidth, header size, memory, cache usage, and parsing time.

A token is not a miniature user profile. It is an access credential with a defined scope, lifetime, and recipient.

## 2. Data Minimization as a Design Principle

In data protection frameworks, principles commonly directly relevant to tokens include:

- **Purpose limitation:** process data only for specified and legitimate purposes.
- **Data minimization:** data must be adequate, relevant, and limited to what is necessary for the purpose.
- **Storage limitation:** do not keep data longer than necessary.
- **Integrity and confidentiality:** protect data against unauthorized access, use, or disclosure.
- **Data protection by design/default:** embed data protection into system design and process only the necessary amount of data by default.

For example, GDPR Article 5(1)(c) describes the principle of data minimisation; Article 25 addresses data protection by design and by default; Article 32 addresses security of processing. The application of specific laws also depends on organizational role, processing scope, jurisdiction, and relevant regulations. This lesson presents technical principles and does not replace legal evaluation for an organization.

For tokens, ask these questions before adding a claim:

1. Which resource servers will receive the claim?
2. Which authentication, authorization, or business decision does the claim serve?
3. Can the decision be made using a scope, a pseudonymous identifier, or a backend lookup instead?
4. Does the claim expose personal data or allow linking users across services?
5. How long does the claim live, and will it be cached, logged, or passed through third parties?
6. When the data changes or is revoked, how are existing tokens handled?

Add a claim to a token only when there are clear answers to these questions.

## 3. Classifying Data Before Designing Claims

Not all claims carry the same level of risk. Classify them by purpose and identifiability:

| Data Category | Examples | Should It Be Put in an Access Token? |
|---|---|---|
| **Token verification information** | `iss`, `aud`, `exp`, `iat` | Usually required per the token profile |
| **Subject identifier** | `sub` | Usually required, but prefer a scoped pseudonymous identifier |
| **Access permissions** | `scope` | Include only permissions needed by the receiving API |
| **Client identifier** | `client_id` | May be needed so the resource server can apply caller policy |
| **Tenant context** | `tenant_id` | Include only if the API needs it and the AS has verified membership |
| **Contact data** | email, phone | Usually not needed for authorization; look up via a dedicated API |
| **Demographic information** | date of birth, gender, address | Do not include unless the API has a clear purpose requiring that attribute |
| **Business profile** | balance, order history, payment profile | Look up from the service that owns the data |
| **Secret data** | password, API key, private key | Never include in a token |
| **Large group lists** | all groups/roles in the organization | Avoid; use minimal scopes/permissions or policy lookup |
| **Operational information** | debug flag, stack trace, internal hostname | Do not include in user tokens |

A claim that is not direct PII can still be personal data if it can be linked to a specific individual. For example, `sub`, `jti`, tenant membership, or an employee ID can be pseudonymous identifiers while still allowing an organization to correlate activities to a person.

### 3.1. Using a Claim-Purpose Matrix

Before issuing a token, build a table:

| Claim | Purpose | Receiving API | Needed on Every Request? | Lower-Data Alternative |
|---|---|---|---|---|
| `sub` | Link principal to permissions | `orders-api` | Yes, if the API needs to identify the subject | Pairwise/pseudonymous subject |
| `aud` | Restrict recipients | One API or an approved set of APIs | Yes | Resource-specific audience |
| `scope` | Check action | Token-receiving API | Yes, if policy uses scope | Only scopes for required actions |
| `tenant_id` | Bind active tenant | Multi-tenant API | Yes, if the API needs tenant context | Active-tenant token or server-side context |
| `email` | Display contact address | `profile-api` or notification service | Usually no | Look up when needed via an authorized API |
| `full_name` | Display name | UI/profile service | Usually no | Fetch from profile service |
| `groups` | Internal policy | Specific API | Usually not the entire list | Minimal scope/action or entitlement |

If a claim has no specific receiving API, no clear purpose, and no security decision tied to it, remove that claim.

## 4. JWT Does Not Mean Encrypted Data

JWTs are commonly transmitted as signed JWS tokens. The header and payload are Base64URL-encoded for transport; **Base64URL is not security encryption**. Anyone holding the token can decode the payload and read the claims without the signing key.

```text
JWS compact:
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)

Header and payload: readable
Signature: used to verify integrity and issuer
```

Signing helps detect token tampering and verify the issuer against a trusted key; it does not hide data in the payload. Therefore:

- Do not place email addresses, phone numbers, home addresses, or sensitive data in a JWT just because the token is signed.
- Do not assume HTTPS makes a JWT payload secret everywhere; TLS-terminating endpoints, proxies, and services can still read the token.
- Do not use `kid`, `iss`, or `aud` from a token as an arbitrary key-fetching URL.
- Do not put secrets in the JWT header or custom claims.

JWE can encrypt JWT contents for an intended recipient, but it still requires key management, audience restriction, access control, logging controls, and lifetime limits. Encryption does not eliminate the need for minimization: the token can still be decrypted at the recipient, retained too long, or misused. Prioritize not issuing unnecessary data in the first place.

## 5. Designing a Minimal Access Token

A JWT access token for `orders-api` might only need:

```json
{
  "iss": "https://id.example.com",
  "sub": "usr-pairwise-7f2",
  "aud": ["orders-api"],
  "client_id": "web-bff",
  "scope": "orders:read",
  "jti": "at-orders-91a",
  "iat": 1795507200,
  "exp": 1795507500
}
```

Each claim has a clear role:

- `iss`: the issuer trusted by the API.
- `sub`: the subject identifier per the issuer's contract; it does not need to be an email or username.
- `aud`: the resource server permitted to receive the token.
- `client_id`: the identifier of the application requesting the token; this claim is required if applying the RFC 9068 JWT access token profile, while other profiles should define it per the AS/API contract.
- `scope`: actions granted for the token-receiving API.
- `iat`, `exp`: issuance and expiration timestamps.

If using a JWT access token per RFC 9068, the header requires token type `at+jwt` and the `jti` claim is a required part of the profile. For other profiles, add `jti` only when a token identifier is needed for audit or replay policies. The `cnf` claim is only needed for sender-constrained tokens; `tenant_id` is only needed when a multi-tenant API requires tenant binding.

### 5.1. Do Not Stuff All Roles/Groups into the Token

A user may belong to many groups:

```json
{
  "groups": [
    "employees",
    "finance",
    "warehouse",
    "support",
    "regional-approvers",
    "legacy-system-users"
  ]
}
```

If `orders-api` only needs to know whether the user can read orders, the entire group list is redundant data and can reveal organizational structure. Issue a narrow scope instead:

```json
{
  "scope": "orders:read"
}
```

If decisions depend on frequently changing permissions, complex policies, or sensitive data, the API can look up entitlements from an authorization service. Do not turn access tokens into replicas of a directory or IAM database.

### 5.2. Avoid Duplicating Information

Do not include multiple variants with the same meaning if the resource server does not use them:

```json
{
  "sub": "usr-42",
  "user_id": "usr-42",
  "username": "alice",
  "preferred_username": "alice",
  "email": "alice@example.com",
  "employee_number": "E-1042"
}
```

Choose one subject claim according to the token profile. If an API needs to display a name or email, query the profile service with separate permissions. Do not infer `sub` from an email address because email addresses can change and are typically direct identifying data.

## 6. Pseudonymous Subjects and Limiting Linkability

Resource servers often need a stable identifier to look up permissions or audit events. However, using a single global user ID across every system allows services to link the activities of the same person, even when they have no need to share data.

Options include:

- **Pairwise subject identifier:** the issuer generates a different `sub` per client/sector or configured scope, reducing cross-party linkability.
- **Opaque internal identifier:** the token carries a code with no direct meaning; only authorized services map it back to the underlying profile.
- **Subject-scoped mapping:** each resource server maintains its own mapping if the business domain allows it.

Example:

```text
OIDC client A -> sub = pairwise-91a
OIDC client B -> sub = pairwise-4bd

Internal identity service:
pairwise-91a -> user-42
pairwise-4bd -> user-42
```

This mapping must be protected and used only for legitimate purposes. A pairwise ID does not automatically make data anonymous: an organization holding the mapping can still re-identify the user. Pseudonymization reduces linkability; it does not replace access control, retention limits, or data protection obligations.

Do not use email addresses, phone numbers, or employee IDs as `sub` without a clear compatibility reason. Such identifiers easily leak into logs, URLs, and third-party systems.

## 7. Audience-Specific Tokens: Disclose Only to the Right API

A token with multiple audiences and many claims can be forwarded to multiple resource servers. If APIs serve different purposes, issue separate tokens:

| Token | Audience | Scope | Additional Claims |
|---|---|---|---|
| `T_orders` | `orders-api` | `orders:read` | Minimal subject |
| `T_inventory` | `inventory-api` | `inventory:reserve` | Service/tenant context if needed |
| `T_payments` | `payments-api` | `payments:charge` | Actor/transaction context if required by policy |
| `T_profile` | `profile-api` | `profile:contact:read` | Minimal subject; profile API returns permitted data |

`orders-api` does not need to see a phone number just because `notification-api` needs to send notifications. `inventory-api` does not need to know the buyer's email address to reserve stock. Each API receives only the set of claims matching its function.

Separate audiences also reduce blast radius if a token is leaked: a token issued for `orders-api` is rejected at `payments-api` when the API validates `aud` properly.

## 8. Token Exchange to Narrow Claims and Permissions

OAuth 2.0 Token Exchange (RFC 8693) enables a service to exchange an incoming token for a new token intended for a downstream service. The AS verifies the source token, client/actor, audience/resource, and policy before issuing the target token.

For example, `portal-api` receives a token intended for itself and then needs to call `orders-api`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/BFF
    participant P as portal-api
    participant A as Authorization Server
    participant O as orders-api
    C->>P: T1 (aud=portal-api)
    P->>A: Exchange T1, aud=orders-api, scope=orders:read
    Note over A: Verify subject, actor, and policy
    A-->>P: T2 (aud=orders-api, minimal claims)
    P->>O: GET /orders + T2
    Note over O: Verify T2 and resource permissions
    O-->>P: Permitted result
```

The target token should carry the exact subject context, actor context when needed for audit/delegation, audience `orders-api`, and scope `orders:read`. Do not copy all claims from T1 into T2. The AS can strip email, profile attributes, unrelated groups, and permissions belonging to the source API.

Token exchange is not a privilege-escalation mechanism. The AS must grant permissions based on the intersection of subject, actor/client, resource, and policy. If the subject token has no authorization basis for `payments:charge`, an exchange request for that scope must be rejected.

### 8.1. Example Exchange Request

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: <client-authentication>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<T1>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&audience=orders-api&scope=orders%3Aread
```

This example only illustrates RFC 8693; the AS must support the corresponding grant and parameters. The client must authenticate to the AS using its registered method. Do not forward the source token to the target resource server and do not manually modify `aud` inside a JWT.

## 9. JWT vs. Opaque Token When Minimization Is Required

Neither format automatically guarantees privacy. Both can carry personal data if poorly designed.

| Criterion | JWT Access Token | Opaque Access Token |
|---|---|---|
| Token content | Claims are usually decodable by recipients | Reference string that does not expose claims in the JWT manner |
| Verification | Usually offline signature and claims checks | Usually introspection call or state lookup |
| Data exposed if token is read | Can expose the entire payload | Minimally exposes claim structure from the token string; AS still holds data |
| Revocation | Offline JWTs may remain valid until `exp` without extra state | Can reflect status via introspection, depending on caching |
| Dependencies | JWKS/issuer metadata and key rotation | AS introspection availability/latency |
| Token size | Depends on claim count and length | Usually small and constant |
| Best fit | APIs needing distributed verification with few, clear claims | Need to hide token contents from clients/resource servers and centralized state |

Opaque tokens do not automatically solve all privacy issues: resource servers allowed to introspect can still receive claims; the AS still stores data; and logs and databases still need protection. Conversely, minimal JWTs with narrow audiences and pseudonymous subjects can significantly reduce disclosure.

Choose based on:

- Which APIs need which claims and whether server-side lookups are feasible.
- Acceptable dependency level on the AS.
- Revocation requirements and how quickly permission changes must take effect.
- Ability to protect tokens in clients, proxies, caches, and logs.
- Token size, latency, and deployment architecture.

## 10. Access Tokens, ID Tokens, and Refresh Tokens Have Different Purposes

### 10.1. Access Token

An access token is a credential for calling a resource server. Its claims need only be sufficient for the API to verify issuer, audience, expiration, subject/client, and required permissions. Do not pack profile data for UI display.

### 10.2. ID Token

An ID token in OpenID Connect provides authentication information to an OIDC client. It may contain user claims according to requested scopes/claims and consent configuration. **Do not use an ID token as an access token to call APIs**; their audiences and purposes differ.

Even when an ID token contains an email or name for display, do not copy all those claims into the access token if the resource server does not need them.

### 10.3. Refresh Token

A refresh token is used with the AS to obtain new access tokens under permitted grants. It does not need to contain user profiles or scope-readable claims for resource servers. Treat refresh tokens as sensitive credentials:

- Send them only to the AS token endpoint.
- Store them in protected storage with restricted read access.
- Use rotation/reuse detection according to AS capabilities.
- Revoke them on logout, compromise, or permission changes per policy.
- Do not log refresh tokens in logs, traces, URLs, or metrics.

Do not send a refresh token in `Authorization: Bearer` when calling business APIs.

## 11. Dynamic Claims and Frequently Changing Data

A claim can be accurate at issuance time and wrong minutes later:

- The user is removed from a tenant.
- A role is downgraded from approver to viewer.
- Email or phone number changes.
- The account is locked.
- A merchant is suspended.
- Consent or delegation is revoked.

If tokens contain many fast-changing attributes, APIs may rely on stale snapshots until token expiration. Options include:

1. **Keep dynamic claims out of tokens:** look up entitlements/membership on the backend when needed.
2. **Short token lifetimes:** reduce the window during which stale data is accepted.
3. **Introspection/revocation:** check centralized token status when rapid revocation is required.
4. **Token exchange:** issue short-lived tokens for specific resources/actions.
5. **Version claim or policy version:** use only if a reliable version update/check mechanism exists; do not add a version claim just to decorate the payload.

Do not cache authorization decisions beyond token expiry or revocation SLAs. Cache keys should bind to subject/client, audience, scope, and tenant context if those factors affect the decision.

## 12. Keep Excess Data Out of Logs and Telemetry

Even a minimal access token can be sensitive data. An exposed bearer token can be replayed until it expires or is revoked. Never log:

- `Authorization` headers or cookies containing tokens.
- Raw JWTs, opaque tokens, refresh tokens, or ID tokens.
- Full claims in exceptions, debug logs, or trace attributes.
- Email/phone/tenant/user IDs in high-cardinality metric labels.
- Tokens in URL query strings or analytics events.

Audit logs should record the information needed for investigation without exposing credentials:

```json
{
  "event": "access_decision",
  "resource_server": "orders-api",
  "action": "orders:read",
  "issuer_alias": "company-idp",
  "subject_ref": "pairwise-7f2",
  "decision": "allow",
  "request_id": "req-8321"
}
```

`subject_ref` can still be linkable pseudonymous data; restrict who can view it, its usage purpose, and its retention period. If subject identification is unnecessary for a given log type, log only aggregated outcomes or a correlation ID.

### 12.1. Metrics and Traces

Metrics should use bounded labels such as `token_format`, `outcome`, `reason`, `issuer_alias`, and `resource_server`. Avoid `sub`, `jti`, token fingerprints, emails, arbitrary tenant IDs, and URLs with dynamic IDs.

Traces can carry correlation IDs but should not attach full claims. When event correlation is needed, use a managed reference ID and store the mapping in a controlled audit system.

## 13. Storage, Transmission, and Retention

Data minimization does not end when a token is issued. Consider every place a token appears throughout its lifecycle:

| Location | Risk | Controls |
|---|---|---|
| Browser/client | Token stolen by malicious scripts or extensions | Choose an appropriate client model, protect sessions, shorten lifetime |
| BFF/server session | Token read by unauthorized processes or backups | Secret/session store, access policy, encryption at rest |
| API gateway/proxy | Headers logged or traced | Authorization redaction, limit header capture |
| Service-to-service | Token relayed to the wrong service | Narrow audience, TLS/mTLS, minimal scope |
| Cache | Stale token persists after expiry/revocation | Absolute TTL, security-context keys, invalidation |
| Database | Refresh token or token reference exposed | Encryption, restricted access, rotation/revocation |
| Logs/backups | Credentials remain in long-term storage | Never log tokens, retention and deletion policies |
| Monitoring/support bundles | Claims/PII collected beyond purpose | Redaction and export controls |

Access tokens have lifetimes suited to risk; refresh tokens have separate lifecycles and rotation. Do not use one shared lifetime for every token type. When a token expires, caches or session stores should delete or mark it unusable according to policy.

Log/audit retention should not automatically equal token lifetime. Logs can persist longer than tokens, so minimize logged fields and define a separate purpose and retention period.

## 14. Pre-Issuance Claim Review Process

A practical process may include:

1. **Identify recipients:** list every resource server that will receive the token.
2. **Identify actions:** define scopes by API/action; avoid broad permissions.
3. **Inventory claims:** record name, type, source, purpose, data classification, and recipient.
4. **Assess necessity:** does the API truly need the claim on every request, or can it look it up server-side?
5. **Assess linkability:** does the claim allow correlating users across services, tenants, or clients?
6. **Choose identifiers:** prefer scoped pseudonymous subjects where appropriate; protect mappings.
7. **Choose token format:** JWT or opaque based on privacy, latency, revocation, and architecture.
8. **Limit lifetime:** token duration should reflect sensitivity and permission change rate.
9. **Check logging/caching:** confirm no raw tokens or PII appear in logs, traces, metrics, or cache keys.
10. **Negative testing:** excess claims, wrong audience claims, tenant mismatch claims, replayed tokens, revoked memberships.
11. **Document decisions:** claim owner, justification, receiving API, retention, and review date.

### Illustrative Claim Inventory

| Claim | Source | Purpose | Recipient | Decision |
|---|---|---|---|---|
| `iss` | AS | Identify issuer | `orders-api` | Keep |
| `sub` | AS | Identify subject | `orders-api` | Keep as pairwise |
| `aud` | AS | Restrict recipient | `orders-api` | Keep |
| `exp`, `iat` | AS | Time control | `orders-api` | Keep |
| `scope` | AS/policy | Order read permission | `orders-api` | Only `orders:read` |
| `email` | User directory | Display contact | Not needed at `orders-api` | Remove |
| `phone_number` | User directory | Contact/SMS | Not needed at `orders-api` | Remove |
| `groups` | Directory/IAM | Organizational groups | Full list not needed | Remove; use scope/policy |
| `tenant_id` | AS after membership check | Tenant binding | `orders-api` | Keep only if API requires it |

## 15. Testing Data Minimization and Compliance

Testing must not only verify valid tokens; it must prove tokens do not contain excess data and data does not leak through side channels.

| Test Case | Method | Expected Result |
|---|---|---|
| Minimal token | Decode test JWT payload | Contains only claims in the profile/API allowlist |
| Unnecessary PII | Check email, phone_number, address, date_of_birth | Absent from access token |
| Excess groups | Issue token for `orders-api` | Does not carry all directory groups |
| Separate audience | Use `T_orders` to call `payments-api` | Rejected |
| Narrow scope | Token with only `orders:read` calls create action | Authorization denied |
| Pseudonymous subject | Compare tokens across two clients/sectors | No cross-linking if pairwise policy requires |
| Token exchange | Exchange T1 for downstream audience | T2 contains only claims and scopes needed for target API |
| Tenant binding | Tenant A token accesses tenant B data | Rejected |
| Log redaction | Send token marker in request | Marker does not appear in logs/traces |
| Metric cardinality | Send many different subjects/jti values | Does not create per-subject/per-token labels |
| Cache isolation | Same user with different audience/scope/tenant | Does not reuse wrong token or decision |
| Token expiry | Use expired fixture | Rejected; cache does not extend validity |
| Revocation | Revoke token/session/client | Behavior matches revocation SLA |
| Refresh rotation | Reuse old refresh token | AS detects/rejects per policy |
| Backup/retention | Inspect backups/logs for tokens/credentials | No raw tokens outside permitted stores |

### 15.1. Checking Claim Allowlists

An allowlist can be maintained per resource server:

```yaml
accessTokenProfiles:
  orders-api:
    requiredClaims:
      - iss
      - sub
      - aud
      - exp
      - iat
      - scope
    optionalClaims:
      - client_id
      - tenant_id
    forbiddenClaims:
      - email
      - phone_number
      - home_address
      - date_of_birth

  inventory-api:
    requiredClaims:
      - iss
      - sub
      - aud
      - exp
      - scope
    optionalClaims:
      - client_id
      - tenant_id
    forbiddenClaims:
      - email
      - phone_number
      - groups
```

This is an illustrative policy, not a standard OAuth schema. Distinguish claims explicitly forbidden by policy from extension claims that an API simply does not use. A profile may reject claims outside the allowlist to enforce minimization, but versioning and rollout must be managed so clients do not break when the AS adds claims.

### 15.2. Inspecting Beyond the Payload

Tests should observe:

- The Authorization header is not logged.
- Proxies/APMs do not capture tokens or sensitive request headers.
- Exceptions do not attach the entire JWT.
- Caches do not use raw tokens as keys unnecessarily; fingerprints must also be protected.
- Audit logs record subject references only when there is a valid purpose.
- Exports/backups have retention limits and access controls.

## 16. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating signed JWTs as secret data | Any token recipient can read the payload | Minimize claims; use JWE only when encryption is truly needed |
| Putting the full user profile in access tokens | Exposes PII to every service receiving the token | Issue only claims required by the API |
| Using email as `sub` | Easy user identification and cross-service linking | Scoped pseudonymous/stable subject |
| One token for all APIs | Audience and claims are overly broad | Resource-server-specific tokens |
| Using a global subject across all services | Increases activity linkability | Pairwise subject or controlled mapping |
| Putting all groups/roles in tokens | Bloated tokens and leaks organizational structure | Minimal scopes/actions or policy lookups |
| Putting balances/order history in claims | Data snapshots go stale quickly and leak business data | Look up from the data-owning service |
| Trusting tenant claims from headers | Clients can spoof tenants | AS verifies membership; API checks tenant |
| Copying all claims during token exchange | Downstream receives unnecessary data | Issue a new token with a claim allowlist |
| Assuming opaque tokens have no data risk | Introspection/logs/stores can still leak claims | Protect AS and minimize responses |
| Using JWE and skipping minimization | Data is still present at the recipient and in logs | Do not issue unnecessary data |
| Logging tokens for debugging | Credentials can be replayed | Redaction and reason codes |
| Keeping tokens/claims in cache indefinitely | Stale data and stale permissions persist | Absolute TTL, invalidation, and retention |
| Not reviewing new custom claims | PII spreads to multiple resource servers | Claim inventory and pre-issuance approval |

## 17. Operational Checklist

- Every claim has an owner, source, purpose, recipient, and necessity justification.
- Access tokens contain only claims required by the target resource server for validation and authorization.
- No passwords, secrets, private keys, profiles, or unnecessary business data are included.
- Subjects avoid email/phone when an appropriate pseudonymous option exists; mappings are protected.
- Audience and scope are restricted by API/action.
- Token exchange issues minimal claims for downstream services without copying the full source token.
- JWT payloads are treated as readable; JWE does not replace minimization.
- Opaque token/introspection responses also return only necessary claims.
- Access tokens, ID tokens, and refresh tokens are used for their proper purposes with separate lifetimes and storage.
- Logs, traces, metrics, caches, backups, and support bundles contain no raw tokens or unnecessary PII.
- Membership, role, consent, and rapidly changing data have appropriate refresh/revocation mechanisms.
- Tests cover allowlist/forbidden claims, audience, scope, tenant, replay, log redaction, and retention.
- Periodically review the claim inventory when adding new APIs, partners, analytics, or services.

### Reasoning Exercise

`orders-api` only needs to verify the caller, read orders in the active tenant, and check scopes. The AS is about to issue this token:

```json
{
  "iss": "https://id.example.com",
  "sub": "alice@example.com",
  "aud": ["orders-api", "payments-api", "inventory-api"],
  "email": "alice@example.com",
  "phone_number": "+84901234567",
  "groups": ["employees", "finance", "warehouse", "support"],
  "tenant_id": "tenant-acme",
  "scope": "orders:read orders:create payments:charge inventory:reserve",
  "exp": 1795509000
}
```

**Question 1:** Which claims should be kept for `orders-api`?

**Answer:** Keep `iss`, an appropriate pseudonymous subject, `aud=orders-api`, `exp`/`iat`, `scope=orders:read`, and `tenant_id` if the API requires tenant binding. Add `client_id` only if policy requires identifying the calling application.

**Question 2:** Are email, phone, and the full groups list needed?

**Answer:** No, if the API only reads orders. Profile/notification services can look up contact data under separate permissions.

**Question 3:** Should the audiences and scopes for payments/inventory be kept?

**Answer:** No. Issue separate tokens per resource server; `orders-api` does not need permissions to charge or reserve.

**Question 4:** Can email be replaced with `sub=usr-42` and the data be considered anonymous?

**Answer:** No. That is a pseudonymous identifier if the organization can still map it back to the user. It still requires protection, purpose limitation, and retention controls.

**Core Principle:** *Tokens carry only the data needed for the right resource server to verify and enforce the right permissions. All other attributes should be looked up at the data-owning service under separate authorization, rather than broadcasting them alongside the access token across the entire system.*

### Standards and References

- [Regulation (EU) 2016/679 — GDPR, Article 5](https://eur-lex.europa.eu/eli/reg/2016/679/oj) (principles relating to processing of personal data)
- [GDPR Article 25 — Data protection by design and by default](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [GDPR Article 32 — Security of processing](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Pairwise Identifier](https://openid.net/specs/openid-connect-core-1_0.html#PairwiseAlg)
