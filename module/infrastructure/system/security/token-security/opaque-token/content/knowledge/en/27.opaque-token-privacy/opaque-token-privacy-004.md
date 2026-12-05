# Minimizing Responses

In the **Privacy** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the lesson **Minimizing Responses** focuses on the principle: **return only the information needed for the right recipient, for the right purpose, and at the right time** in OAuth 2.0 flows using **opaque access tokens**.

In the module's context, the Authorization Server (AS) manages token lifecycle, scope, audience, expiration, and revocation state; the Resource Server (RS) typically sends the token to **RFC 7662 Token Introspection** to learn whether the token is `active` and receive metadata for API protection. Opaque tokens spare the RS from parsing claims out of the token string, yet **do not automatically guarantee privacy**: an overly verbose introspection response can still reveal identity, customer relationships, access rights, or identifiers used to track users across services.

**Practical definition:**

> *Minimize response* means designing the AS–RS interface so that **each authorized caller sees only the fields truly needed to make its authentication/authorization decisions**, and does not see metadata of unrelated tokens, users, clients, or resources.

Minimization does not mean returning so little that the RS has to skip checks. **Privacy by design must go hand in hand with authorization correctness**.

**Lesson objectives:**

1. Understand RFC 7662 requirements for `active` and optional introspection fields.
2. Distinguish responses for **active tokens**, **inactive tokens**, **unauthorized callers**, and **infrastructure errors**.
3. Design field allowlists by **RS identity, audience, tenant, token profile, and purpose**.
4. Reduce disclosure of `sub`, `username`, `client_id`, `jti`, email/PII, scopes, and grant metadata while preserving authorization correctness.
5. Build responses for opaque bearer tokens, mTLS-bound tokens, and DPoP-bound tokens without dropping required `cnf`.
6. Protect tokens and metadata across transport, HTTP caches, AS/RS caches, logs, APM, and dashboards.
7. Write code, contract tests, multi-RS scenarios, and data-leak prevention test matrices.
8. Manage schema/policy changes with versioning, owners, test evidence, and risk reviews.

---

## 1. Why does response minimization matter for opaque tokens?

An opaque access token is typically a **string that does not self-carry claims the RS can rely on to understand permissions**. Upon receiving a token, the RS asks the AS:

```text
Resource Server
    -- POST /introspect + opaque token -->
Authorization Server
    -- JSON: active, aud, scope, exp, ... -->
Resource Server
```

The advantage is that the AS can keep validity, expiration, revocation, and policy decisions inside an authoritative system. However, **the introspection response becomes a source of sensitive metadata**.

An uncontrolled response might contain:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-global-28317",
  "username": "internal-user-name",
  "email": "user@example.test",
  "client_id": "payroll-admin-client",
  "aud": ["orders-api", "billing-api", "payroll-api"],
  "scope": "orders:read billing:write payroll:admin",
  "exp": 1893456900,
  "jti": "traceable-token-identifier",
  "department": "finance",
  "region": "example-region",
  "internal_risk_score": 93
}
```

This is an **anti-example**, not a mandatory RFC 7662 response. If Orders API only needs to know whether the token is permitted to read orders, does it really need email, username, payroll scopes, internal risk scores, or the list of all other APIs?

**Every unnecessary data field increases the leakage surface** across RS caches, debug logs, tracing, incident tickets, memory dumps, and operations staff permissions.

### 1.1. Two opposing risks

| Design | Risk |
| --- | --- |
| Returning **too much** metadata | Leaks PII, linkable identifiers, scopes of other APIs, internal structure |
| Returning **too little** metadata | RS cannot verify audience/scope/expiry/binding; if code fails open, privilege escalation occurs |

The goal is **minimum sufficient evidence**: the minimum amount of evidence that is still sufficient for the RS to perform every mandatory check.

## 2. Who sees the introspection response?

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer/DPoP token"| GW["API Gateway"]
    GW --> RS["Resource Server"]
    RS -->|"POST introspection"| AS["Authorization Server"]
    AS --> TS[("Token / Grant State")]
    TS --> AS
    AS -->|"active + metadata tối thiểu"| RS
    RS -->|"Authorization decision"| DATA[("Business Data")]

    RS -.->|"Logs / traces / cache"| OBS[("Observability")]
    AS -.->|"Logs / traces / cache"| OBS
    GW -.->|"Metrics"| OBS
```

**Trust boundaries:**

1. **Client → Gateway/RS:** carries raw token; needs TLS, verification of the right bearer/DPoP/mTLS profile, and zero leakage into URLs/logs.
2. **RS → AS:** raw token in form body and RS caller credentials; the AS must authenticate and authorize the caller.
3. **AS → RS:** metadata from AS; only the right RS is allowed to receive needed data.
4. **AS/RS → Cache:** copies of metadata with TTL, key isolation, access permissions, and retention limits.
5. **AS/RS/Gateway → Observability:** logs/traces must be minimized independently of API responses.
6. **RS → Business handler:** the principal received from metadata must only be used within policy scope, never implicitly granting access to every object.

**An RS permitted to introspect does not automatically have the right to know every attribute of every user/token on the AS.**

## 3. Which fields does RFC 7662 actually require returning?

**RFC 7662, Section 2.2**, describes a JSON introspection response. The **`active` field is required**, of type **boolean**. Other familiar fields are **optional metadata** per the standard and per actual contract/needs.

| Field | Role | Required by RFC 7662? | Privacy note |
| --- | --- | --- | --- |
| `active` | Is the token currently active per AS and verification context? | **Yes** | Does not itself reveal whether the token ever existed |
| `scope` | Space-separated scope string granted | No | Can expose privileges of other systems |
| `client_id` | OAuth client tied to the token | No | Linkable identifier across requests |
| `username` | Convenience human-readable username | No | Easily PII or internal account name |
| `token_type` | Token type per RFC 6749, e.g. `Bearer` | No | Useful if RS must check profile |
| `exp` | Expiration Unix timestamp | No | Used to bound caches and reject expired tokens per contract |
| `iat` | Issuance Unix timestamp | No | Can help infer session behavior |
| `nbf` | Unix timestamp before which token is invalid | No | Needed if policy checks not-before |
| `sub` | Subject/principal identifier | No | Stable ID linkable across services |
| `aud` | Intended audience of the token | No | Need not necessarily reveal every audience |
| `iss` | Issuer | No | Needed in many trust/multi-issuer models |
| `jti` | Token identifier | No | Easily becomes an unnecessary correlation key |
| `cnf` | Confirmation/binding metadata from extension profiles | Per profile, not a required base RFC 7662 field | Needed for mTLS/DPoP; avoid extra non-binding info |

**There is no rule saying "active tokens must return the entire table above."** On the contrary, the AS must apply authorization, privacy, and data minimization per recipient.

### 3.1. Do not confuse `active` with HTTP status

A valid response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

This means **the AS processed the introspection request successfully**, yet **the token is not active** for that caller/context.

Conversely, HTTP `401`/`403` from the introspection endpoint indicates a **caller authentication/authorization issue**; HTTP `429` or `503` indicates throttling/outage. **Never turn an infrastructure error into `active:true` or a guessed response**.

### 3.2. Minimal responses do not replace endpoint security

Even if the AS returns only `{"active":true}`, an endpoint without caller controls can still become a **token-probing oracle**. The AS must authenticate/authorize callers and enforce anti-abuse measures. **Reducing field count does not replace client authentication, access control, rate limiting, and TLS**.

## 4. Inactive token case: return only `active:false`

A core principle of RFC 7662 is: **when a token is inactive, does not exist on the AS, or the caller is not allowed to introspect that specific token, the AS returns `active:false`** for a properly processed and authorized introspection request. The standard states responses **SHOULD NOT** include additional information beyond `active` for inactive tokens.

Recommended example:

```json
{
  "active": false
}
```

### 4.1. Do not distinguish causes in public responses

| Internal cause | Minimal response for processed caller |
| --- | --- |
| Token string does not exist | `{"active":false}` |
| Token has expired | `{"active":false}` |
| Token has been revoked | `{"active":false}` |
| Token is not yet valid at check time | `{"active":false}` |
| Token belongs to an audience/domain caller cannot introspect | `{"active":false}` |
| Token has wrong issuer in endpoint's trust context | `{"active":false}` per AS contract |

**Never return sensitive attributes even for inactive tokens**:

```json
{
  "active": false,
  "reason": "revoked_by_admin",
  "username": "user@example.test",
  "client_id": "high-privilege-client",
  "revoked_at": "2030-01-01T00:00:00Z",
  "previously_valid": true
}
```

This is an **anti-example on public introspection interfaces** because it lets callers infer prior token existence, associated users, and internal policies. If operations need causes, use a **separate audit/diagnostic interface** with strict permissions and no raw token leakage.

### 4.2. Reducing token-state oracles

Unifying on `active:false` reduces callers' ability to probe the endpoint to ask:

- "Did this token previously exist?"
- "Was this token revoked or merely expired?"
- "Which user/client does this token belong to?"
- "How much time remains before this token expires?"
- "Which audience does this token belong to?"

This does not guarantee zero side channels. **Timing, status codes, error sizes, differing rate limits, or lookup paths** must still be checked.

### 4.3. When caller authentication fails

If the RS caller **fails to authenticate at the introspection endpoint**, the AS must handle the caller error per protocol/credential profile. It is **not required** to return `{"active":false}` as if the token were inactive.

Distinguish clearly:

- **Caller authorized to call, yet token inactive/unauthorized for that caller:** return `active:false` per RFC 7662 semantics.
- **Caller unauthenticated to use endpoint:** appropriate authentication/authorization error; disclose no token metadata.
- **AS unable to verify due to DB/replica outage:** infrastructure/transient error; do not fabricate an inactive-token conclusion.

## 5. Active token case: return "just enough for the RS to verify"

No single JSON shape is optimal for every RS.

### 5.1. Machine-to-machine RS needing only scope, audience, expiry

Suppose **Inventory Worker** uses Client Credentials to call Reports API. Reports API needs to confirm the token is active, matches issuer, audience, scope, and is unexpired.

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

This response **does not need** `username`, `email`, a human `sub`, or `jti` if Reports API has no requirement to use them.

**Note:** if the API needs client identity for quotas/authorization, `client_id` may genuinely be required. The goal is to **justify every field**, not delete every identifier at all costs.

### 5.2. APIs operating on user data may need subject

For example, Orders API must bind queries to user/tenant:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "subject-scoped-to-orders",
  "exp": 1893456900
}
```

Here `sub` is a **proxy identifier issued/mapped by the AS per contract**, not necessarily email, login username, or a global internal database primary key.

If Orders API must map the principal to an internal account, use a **mapping managed by a trusted backend**, rather than returning full user profiles in introspection.

### 5.3. Tokens with mandatory sender binding

For mTLS certificate-bound opaque tokens:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CERT"
  }
}
```

For DPoP-bound opaque tokens:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"
  }
}
```

`cnf` is not typical PII, yet remains **key/certificate-linking metadata** and can assist correlation. Send only the binding type matching the RS/profile. **Never omit `cnf` when the RS needs it to prevent token replay**.

### 5.4. Minimal does not mean "only active=true"

An RS receiving only:

```json
{"active": true}
```

may **lack sufficient evidence** to know which API the token is for, what scopes it holds, whether it expired, or whether DPoP/mTLS is mandatory. If those checks are policy requirements, the RS must:

- Receive necessary metadata in introspection; **or**
- Have another clearly designed and tested authoritative evidence source.

**Never infer that `active:true` means all permissions**, nor assume the AS "already checked all audiences/scopes on the RS's behalf" unless the contract specifies so.

## 6. Authorization principle by caller and purpose

The AS should not have a single serializer returning the entire token record to every authenticated caller.

A minimal policy must answer:

1. **Which caller?** RS A, RS B, or another introspection client, authenticated via which mechanism?
2. **Why does the caller need to introspect?** To make API access decisions for which audience?
3. **Which tokens is the caller allowed to inspect?** By issuer, audience, client/grant, tenant, and resource policy.
4. **Which fields does the caller need?** Scope, audience, expiry, subject, sender binding, or token type?
5. **Which info is unneeded?** Email, username, full grants, internal risk scores, token families.
6. **For how long?** What TTL/retention apply to caches and logs?
7. **Who reviews this policy?** IAM/security reviewers, tests, and data stewards.

### 6.1. A field allowlist matrix

| Metadata | Orders API | Billing API | Reports API |
| --- | --- | --- | --- |
| `active` | Required | Required | Required |
| `iss` | Yes | Yes | Yes |
| `aud` | Yes | Yes | Yes |
| `scope` | Yes | Yes | Yes |
| `exp` | Yes per contract | Yes per contract | Yes per contract |
| `sub` | Yes if user ownership needed | Per business contract | No for machine-to-machine workloads |
| `client_id` | If needed for quota/service policy | If needed for anti-abuse | If needed for caller-level policy |
| `username` | Not by default | Not by default | No |
| `email` | Not via introspection | Not via introspection | No |
| `jti` | Not by default | Not by default | No |
| `cnf` | Only if required by binding profile | If mTLS/DPoP mandatory | If DPoP mandatory |
| Token family/refresh token | No | No | No |
| Internal risk score | No | No | No |

This is a **policy example**, not a mandatory standard; whichever RS truly needs metadata must be assessed by business needs and risk model.

### 6.2. Allowlist is better than blacklist

**Blacklist:**

```typescript
// RỦI RO: mọi trường mới của token record mặc định bị lộ.
const { password, clientSecret, ...response } = databaseTokenRow;
```

If the database later adds `email`, `device_fingerprint`, or `internal_flags`, new fields can automatically leak into responses.

**Allowlist:**

```typescript
const response = {
  active: true,
  iss: trustedIssuer,
  aud: [authorizedAudience],
  scope: resourceRelevantScopes.join(" "),
  exp: authoritativeExpiry
};
```

Only contract-approved fields appear. **Storage schema changes must never automatically alter introspection schemas**.

## 7. "Must know" vs. "might be useful"

A field may help with debugging yet still not belong in runtime API responses.

| Field | Why developers want to return it | Minimization question |
| --- | --- | --- |
| `username` | Show name in logs/UI | Can scoped/pseudonymous `sub` and a separate profile API be used? |
| `email` | Send emails from RS | Can it be fetched from a user-profile API with separate consent/permissions? |
| `client_id` | Per-client rate limiting | Is the raw ID needed or a scoped client reference? |
| `jti` | Per-token debugging | Can a request ID/audit ID not exposed to RS be used? |
| `iat` | Analyze token age | Does the RS genuinely need it to enforce max age? |
| Full `aud` | See everywhere token works | Does the RS only need to know it is in audience; can single-audience tokens be issued? |
| Full `scope` | Debug grants | Does the RS only need scopes relevant to its routes/resources? |
| `authorization_details` | Rich authorization business logic | Can only the relevant resource/actions subset be supplied? |
| `cnf` | Verify mTLS/DPoP keys | Mandatory per profile? If yes, must not be removed |
| `exp` | TTL and expiry checks | If RS contract needs it, keep it; do not strip just because timestamp is metadata |

**Principle:** a field being "convenient for debugging" does not justify distributing it to **every RS on every request**.

## 8. Scope and audience: minimal without distorting meaning

`scope` and `aud` are access-control metadata, not necessarily PII. Yet they can reveal **system structure, roles, and privilege levels**.

### 8.1. Prefer issuing tokens with the right audience

Instead of issuing one token:

```text
aud = [orders-api, billing-api, payroll-api]
scope = orders:read billing:write payroll:admin
```

for a workload needing only Reports API, consider requiring a **resource-specific audience** at token issuance, e.g., via **RFC 8707 Resource Indicators**, or an equivalent AS authorization mechanism:

```text
aud = [reports-api]
scope = reports:read
```

This is **minimization at the source**: reducing granted privileges and metadata, rather than merely trimming fields in responses.

### 8.2. If a token is genuinely multi-audience

The AS can apply **resource-specific introspection projection** for authorized callers if the profile is clearly defined, but must preserve semantics and avoid misleading conclusions.

Two strategies to distinguish:

- **Full authorized view:** return original `aud` only to callers authorized to see that list.
- **Scoped attestation:** return a statement **accurate and sufficient for the current resource** under an agreed contract, without pretending it is a verbatim copy of all audiences if it is not.

**Never replace `aud` with a value self-declared by the caller**. The AS must verify the token was truly issued for that resource before returning corresponding active metadata.

If reducing information without distorting contract meaning is impractical, **issuing narrow-audience tokens upfront** is usually easier to reason about.

### 8.3. Scope is also contextual

For example, Orders API needs only `orders:read` and `orders:write`; it does not need to see `payroll:admin` belonging to another resource. The AS can choose per-Orders grants/scopes or a scoped projection **that is strictly a subset of actually granted scopes** per policy.

Never add scopes requested by the caller that the token lacks. If a response omits a scope the RS needs, the RS must **deny the corresponding operation**, never assuming "missing scope field means full access."

### 8.4. RS still enforces object-level permissions

Even with a minimal response containing:

```json
{"active":true,"aud":["orders-api"],"scope":"orders:read","sub":"user-oid-7"}
```

the RS must still verify whether `user-oid-7` has permission to read **the specific order**. Introspection does not replace Broken Object Level Authorization defenses.

## 9. Minimizing `sub`, `username`, and easily linkable identifiers

Identity fields can expose or enable linking behavior across contexts.

### 9.1. `sub` is not necessarily direct PII, yet remains sensitive

`sub` can be a UUID/opaque subject ID instead of an email. However, if the same `sub` appears across multiple RSs, recipients can link requests of the same user or service.

Options:

- **Omit `sub`** for RSs not needing user identity (e.g., Client Credentials workloads needing only scope checks).
- Use **resource-scoped/pairwise subject references** managed by the AS if the model supports it.
- Keep mappings from pseudonyms to real accounts in a tightly authorized service.
- Use identifiers stable enough to enforce object authorization, not changing randomly per request so the RS loses authorization capability.

**Pseudonymization reduces identifiability/linkability; it does not automatically make data strictly anonymous.**

### 9.2. `username`, email, and real names

These fields can be clear PII. If an RS only needs to verify authorization, there is usually no reason to receive `username` or email via introspection.

If an API genuinely needs to display user details, consider a **dedicated user profile endpoint** with its own scopes, authorization, retention, and purpose. Never turn introspection into a free user-profile lookup API.

### 9.3. `client_id` may still be necessary

With Client Credentials, `client_id` can be the required principal for:

- Workload rate limits/quotas.
- Machine-to-machine authorization.
- Appropriate business auditing.
- Policy binding against a client authenticated by the AS.

In that case, stripping `client_id` without a replacement identifier can **break authorization**. Evaluate whether an **RS-scoped client reference** can remain both stable and accurate.

## 10. `jti`, token fingerprints, and trackability

`jti` is an optional token identifier in introspection metadata. Distributing the same token identifier across multiple RSs can turn it into a **correlation handle**.

### When is `jti` needed?

- A profile requires token IDs for a specific policy, backed by a design and threat model.
- AS and RS share an authoritative revocation/denylist protocol requiring the identifier.
- An internal investigation task with elevated privileges and bounded retention.

### When is it unneeded?

- RS uses only `active`, `aud`, `scope`, and `exp` to protect endpoints.
- Purpose is merely "logging which token called" in business logs.
- Using `jti` as a metric label or trace tag on every request.

If introspection caching is needed, an **HMAC of the raw access token** can serve as an **internal cache key**, but **never return the fingerprint in responses** just to tell the RS, and never use fingerprints as metric labels.

```text
internal_cache_key =
    trusted_issuer_id + ":" +
    authenticated_resource_server_id + ":" +
    validation_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))
```

The HMAC key is a protected, purpose-separated secret; caches must have TTLs/eviction and bounded cardinality. Raw bearer tokens must never appear in readable Redis keys or logs.

## 11. Sender-binding metadata: return just enough to verify the key

Sender-constrained tokens curb abuse when **only the token string** is copied.

### 11.1. mTLS — RFC 8705

The AS can return `cnf.x5t#S256`, the SHA-256 thumbprint of the DER leaf client certificate bound to the token.

The RS needs it to compare against the **verified TLS client certificate on the current request**. Do not return:

- Private keys (the AS should not even possess them).
- Full certificate chains if only the thumbprint is needed and the TLS adapter already verified the chain.
- Unrelated X.509 attributes such as full subject DN/SAN if unnecessary.
- Identities of other client certificates in the token store.

### 11.2. DPoP — RFC 9449

The AS can return `cnf.jkt`, the RFC 7638 JWK thumbprint of the key bound to the token. The RS must still verify the **current request's DPoP proof**: signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required.

**Never omit `cnf.jkt` just to make responses shorter** on DPoP-mandatory endpoints. Never return private JWKs or unrelated keys.

### 11.3. Do not cache proof verification per token

An introspection cache may store `cnf` metadata. Yet if request 1 uses valid cert A and request 2 uses wrong cert B, **request 2 must be rejected**, even while the token state sits `active:true` in cache.

Similarly, DPoP proofs require per-request `jti` replay checks; caching token state does not replace proof verification.

## 12. Designing API field allowlists on least-privilege principles

An easily governable mechanism is a **versioned policy profile** per authorized caller.

```yaml
# Policy minh họa, không phải cấu hình chuẩn RFC.
resource_server: "orders-api"
issuer: "https://auth.example.test"
token_profile: "opaque-bearer"
response_schema_version: 3

mandatory_for_active:
  - active
  - iss
  - aud
  - scope
  - exp

optional_on_approved_need:
  - sub
  - client_id

never_return:
  - username
  - email
  - raw_access_token
  - refresh_token
  - jti
  - internal_risk_score
  - authorization_grant_internal_id

inactive_shape:
  active: false
```

This document is a **configuration example in the lesson**, not a file in a project. Evaluate real token profiles, business needs, and trust models.

### 12.1. Criteria for adding a new field

Every metadata addition request should state:

1. **Purpose**: which API decision requires the field?
2. **Caller**: which RS, with what introspection permissions?
3. **Lower-data alternatives**: scoped ID, boolean attestation, or a separate API?
4. **Impact**: does it leak identity/permissions across other resources?
5. **Retention**: how long is the field cached/logged?
6. **Testing**: what test proves the field is accurate and stays within scope?
7. **Owner**: who approves and reviews when contracts change?

Without a concrete purpose, default to **not adding the field**.

## 13. Authorization of introspection callers must happen before returning metadata

**RFC 7662** requires the introspection endpoint to have authorization mechanisms to avoid leaking token state. Implementations may use client authentication, a dedicated introspection access token, or an appropriate profile.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_ACCESS_TOKEN>&token_type_hint=access_token
```

**Two types of secrets here:**

- Raw token sent in the `token` form parameter for the AS to inspect.
- Client authentication credential of the RS caller for the AS to check **who is asking**.

Both must travel over TLS and never be logged or forwarded to untrusted endpoints.

### 13.1. Never use unverified token info as caller identity

Wrong:

```text
caller_rs_id = request.form["resource_server"]
caller_tenant = request.header["X-Tenant"]
allow_introspection(token, caller_rs_id, caller_tenant)
```

Right in principle:

```text
caller = authenticateAndAuthorizeIntrospectionClient(request)
token_state = lookupTokenByOpaqueValue(token)
response = projectByPolicy(token_state, caller.trustedRsIdentity)
```

`token_type_hint` is also only a **lookup hint** supplied by the caller, not proof of token type or caller identity.

### 13.2. Not every RS has rights to every token

Suppose a token is meant for Billing API, and Orders API sends this token to the AS:

- The AS can return `active:false` to Orders if Orders is unauthorized to introspect that token.
- If the AS returns metadata per profile requirements, Orders must still reject because `aud` mismatches.
- The AS should not return `sub`, Billing scopes, client names, or expiry when Orders has no right to know.

**Permission to call the endpoint differs from permission to learn information about a specific token.**

## 14. Multi-tenant and cross-resource leakage

In a multi-tenant AS, the same RS or gateway may process requests from multiple organizations. Response minimization must prevent cross-tenant leaks.

### Dangerous scenario

```text
RS caller = reporting-service của tenant A
token thật = token thuộc tenant B
AS xác thực reporting-service A
AS trả active=true, sub/email/scope của tenant B
RS dùng metadata để ghi vào dashboard tenant A
```

This is an **introspection authorization** flaw, not merely an overly long JSON payload.

### Controls

- Bind **issuer/tenant** in request context from verified sources.
- Reject or return `active:false` when the caller is unauthorized to introspect that token.
- Partition caches by issuer, tenant, RS caller, and policy version.
- Use subject references that do not auto-link system-wide when unnecessary.
- Never treat identically named `client_id` values across two issuers as proof of the same principal.
- Test tenant B tokens against tenant A callers asserting **zero tenant B metadata**.
- Never let an RS retrieve "full metadata" profiles simply via query parameters.

**Never treat a tenant parsed from an opaque token prefix without verifying via authoritative AS/state.**

## 15. Classifying responses: token state, policy, and infrastructure errors

A minimal state machine:

```mermaid
flowchart TD
    A["POST /introspect"] --> AUTH{"Caller xác thực/được phép dùng endpoint?"}
    AUTH -->|Không| ERR["Lỗi caller authentication/authorization"]
    AUTH -->|Có| STORE{"Có thể đọc state có thẩm quyền?"}
    STORE -->|Không| OUT["5xx / unavailable, không giả token state"]
    STORE -->|Có| VALID{"Token active và caller được phép thấy token?"}
    VALID -->|Không| OFF["HTTP 200 + active=false"]
    VALID -->|Có| POLICY["Chọn policy theo RS/audience/profile"]
    POLICY --> MIN["HTTP 200 + active=true + allowlisted fields"]
```

### Table of errors and non-disclosed data

| Situation | Illustrative response | What must not be inferred/disclosed |
| --- | --- | --- |
| Inactive/non-existent token | `200 {"active":false}` | Do not distinguish expired/revoked/unknown |
| Caller lacks permission to introspect specific token | `200 {"active":false}` per RFC 7662 | Do not leak metadata of that token |
| Wrong caller authentication | Endpoint authentication error | Do not return token metadata |
| AS rate-limits introspection caller | `429` depending on implementation | Do not return fabricated `active` |
| AS/DB timeout, inconclusive | `503`/5xx | Do not infer token active or inactive |
| Active token, authorized caller | `200` + allowlisted metadata | Do not attach unrelated profile/grant data |
| AS response invalid JSON/schema | Protocol error at RS | RS fails closed, never guesses |

### Never use the same error for every situation

Privacy does not mean **masking infrastructure errors** with `{"active":false}`. If the AS times out and the RS records the token as inactive, it could falsely negative-cache and force clients to repeatedly mint new tokens. Conversely, if the RS fails open to dodge an availability incident, that is a severe security flaw.

**Distinguishing "verified inactive" from "verification unavailable" is essential for safety and operations.**

## 16. HTTP response headers and cache limits

Introspection responses are sensitive data. The AS can use:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"active":true,"aud":["reports-api"],"scope":"reports:read","exp":1893456900}
```

**Meaning:**

- `Cache-Control: no-store` instructs compliant HTTP caches not to store the response.
- `Pragma: no-cache` is a compatibility header for some legacy clients/proxies; it does not replace modern security policies.
- Use TLS and certificate verification to prevent eavesdropping/rogue endpoints.
- Never let shared proxies/CDNs cache introspection responses across callers.

### 16.1. Conflict with RS introspection caches?

Not necessarily. **RFC 7662 allows protected resources to cache introspection responses** per their policies; an **intentional, managed, protected** application cache differs from uncontrolled HTTP intermediary caches.

If a deployment sets `no-store`, clarify that it is a **contract forbidding HTTP-layer caching**; the RS should not arbitrarily ignore the directive and cache outside the contract. Some systems separate transport responses from an **approved private in-process validation cache** governed by AS–RS policy, TTL, and retention.

**Never assume `no-store` makes "all copies vanish"**: loggers, tracing, and memory dumps can still retain data if code misbehaves.

### 16.2. TTL and `exp`

If the RS is permitted to hold introspection evidence, positive cache TTL must never exceed token expiration when `exp` is present:

```text
remaining = exp - trusted_now - clock_safety_margin

effective_ttl =
  max(0, min(configured_cache_ttl, remaining))
```

If `exp` is absent, the RS needs a **clear, short TTL policy**, or must reject if the contract mandates `exp`. Never assume tokens never expire.

### 16.3. Revocation lag

A token can be revoked by the AS **after the RS cached `active:true`**. Even a policy-compliant RS cache creates a window where revoked tokens may be accepted. Response minimization does not remove this risk; balance TTL, cache invalidation, replica consistency, and route risk.

## 17. Cache keys and metadata isolation

Because the AS can return **different metadata per RS caller**, introspection caches cannot key solely on the token.

Wrong:

```text
cache[raw_opaque_token] = full_introspection_response
# Orders, Payroll và Billing đều đọc cùng metadata
```

Safer structure:

```text
cache_key =
    trusted_issuer_id + ":" +
    authenticated_rs_client_id + ":" +
    expected_audience + ":" +
    tenant_context + ":" +
    response_policy_version + ":" +
    HEX(HMAC_SHA256(cache_key_secret, raw_token))
```

**Every component must come from configuration or verified identity**, never arbitrary user headers.

### 17.1. Separate caches for AS and RS

- **AS token state cache:** may hold richer internal data, yet must never serialize raw state directly over the network. Projection must run with caller policy **before returning the response**.
- **RS introspection cache:** stores only metadata that caller is permitted to see and needs for token validity decisions.
- **Gateway cache:** if present, must be an authorized component aware of tenant/RS policies, TTLs, and never mixing metadata.
- **Negative cache:** may hold `active:false` briefly per policy; never cache `429`/`503` as inactive conclusions.

### 17.2. Never cache unboundedly by random tokens

Attackers can send millions of random tokens to bloat the negative-cache keyspace. Bound size, use eviction, keep TTLs short, rate-limit before introspection, and monitor cardinality. **Minimization also covers minimizing metadata stored in caches**, not merely trimming outbound JSON.

## 18. Logs, APM, tracing, and analytics: one response copied many times

Even minimal introspection JSON can proliferate:

```text
AS -> RS
      -> application logger
      -> HTTP client debug
      -> distributed tracer
      -> APM collector
      -> SIEM/search index
      -> vendor export / backup
```

If the AS also returns email, username, and admin scopes, all these copy points carry even more sensitive data.

### 18.1. Never log raw tokens

Do not record:

- `Authorization: Bearer <TOKEN>` or `Authorization: DPoP <TOKEN>`.
- Form body `token=<OPAQUE_TOKEN>` during introspection.
- Refresh tokens or client secrets.
- Full DPoP proof JWTs or private keys.
- Full introspection responses if containing sensitive subject/client metadata.
- Query strings/URLs if credentials stray there.

### 18.2. Structured logging by allowlist

Example:

```json
{
  "event": "oauth.introspection_completed",
  "request_id": "req-727",
  "rs_client_ref": "orders-api-service",
  "outcome": "inactive",
  "duration_ms": 18,
  "http_status": 200
}
```

No `sub`, `username`, email, raw token, system-wide `scope`, or `cnf`.

If Security Operations must investigate a credential, use a **controlled, retention-bounded audit reference/HMAC fingerprint**. Never place token fingerprints into high-cardinality metric labels.

### 18.3. Only counts are needed, not lists of identifiers

To measure inactive introspection rates:

```text
oauth_introspection_total{rs="orders",outcome="inactive"} 472
```

Not:

```text
oauth_introspection_total{
  token="eyOrOpaqueSecret...",
  username="alice@example.test",
  scope="billing:admin",
  outcome="inactive"
}
```

Metric labels should have **low cardinality** and expose no credentials/PII.

## 19. Business API responses also need minimization

The lesson focuses on introspection, yet **privacy breaks down if the RS echoes credentials/metadata inside business API responses**.

Wrong:

```json
{
  "order_id": "ord-101",
  "status": "paid",
  "debug_auth": {
    "authorization_header": "Bearer <RAW_TOKEN>",
    "introspection": {
      "sub": "internal-user-id",
      "scope": "orders:read payroll:admin",
      "client_id": "payroll-worker"
    }
  }
}
```

Better:

```json
{
  "order_id": "ord-101",
  "status": "paid"
}
```

Never echo raw tokens, client secrets, introspection responses, or policy internals to callers. Authorization errors should also return minimal info matching the API contract.

### 19.1. Distinguishing responses of endpoints

| Endpoint | Minimal response by purpose |
| --- | --- |
| **Token endpoint** | Credentials and metadata needed for client to use tokens properly per RFC 6749/profile; no off-purpose user profiles |
| **Introspection endpoint** | `active` + metadata needed and permitted for the RS caller |
| **Revocation endpoint** | Typically `200 OK` without details of token existence, per RFC 7009 |
| **Business API** | Only business data the caller is authorized to receive; no echoing internal security info |

**Never apply the same response schema across endpoints with different purposes.**

## 20. Response length and shape are also data

Response minimization is not just field names. These traits can aid inference:

- Large response sizes when a token carries many special privileges.
- Metadata arrays containing many internal resource names.
- Repeated stable `username` or `sub` across multiple RSs.
- Distinct error codes for previously existing vs. non-existent tokens.
- Varying lookup timings by token state.
- Headers/tracing baggage accidentally carrying issuer/tenant/account.
- Optional fields appearing predictably by user type.

### 20.1. No need to force identical sizes for every response

There is no general OAuth requirement mandating **constant-size introspection responses**. What is required:

- Inactive responses **disclose no detailed state**.
- Callers are authenticated/authorized and rate-limited.
- Out-of-policy fields are never disclosed.
- Examine side channels/timing when required by the threat model.

Do not pad JSON with fake metadata, as that can confuse RSs or expand schema-error surfaces.

### 20.2. Bounding response sizes

The RS should enforce response body size limits and schema validation when receiving data from the AS. If the AS returns JSON with thousands of fields/arrays, the RS should not parse unboundedly or cache all of it into memory.

**Minimizing AS responses and bounding RS ingestion support both privacy and fault tolerance.**

## 21. TypeScript: building responses with a per-caller allowlist

The following code exemplifies an **AS metadata projection layer** (*response projection*). It takes **authoritative token state** and an **authenticated introspection caller**. The code supports only **single-audience** tokens per the example's contract; a real AS can extend to multi-audience by policy without distorting `aud` semantics.

### 21.1. Data types

```typescript
type Binding = "none" | "mtls" | "dpop";

type TrustedCaller = {
  // Caller được xác thực/ủy quyền ở tầng trước, không lấy từ form body.
  resourceServerId: string;
  expectedIssuer: string;
  expectedAudience: string;
  visibleScopes: ReadonlySet<string>;
  needsSubject: boolean;
  needsClientId: boolean;
  binding: Binding;
};

type AuthoritativeTokenState = {
  active: boolean;
  issuer: string;
  audiences: readonly string[];
  grantedScopes: readonly string[];
  expiresAtSeconds: number;
  revokedAtSeconds?: number;
  subjectReference?: string;
  clientId?: string;
  username?: string;
  email?: string;
  tokenId?: string;
  mtlsThumbprint?: string;
  dpopJwkThumbprint?: string;
};

type MinimalIntrospection = {
  active: boolean;
  iss?: string;
  aud?: string[];
  scope?: string;
  exp?: number;
  sub?: string;
  client_id?: string;
  cnf?: { "x5t#S256": string } | { jkt: string };
};
```

Fields `username`, `email`, and `tokenId` in state illustrate info that **may exist at the AS yet must not be emitted automatically into responses**.

### 21.2. Projection function

```typescript
function projectIntrospection(
  token: AuthoritativeTokenState | null,
  caller: TrustedCaller,
  nowSeconds: number
): MinimalIntrospection {
  // Precondition: caller đã được AS xác thực và ủy quyền dùng
  // introspection endpoint; nếu chưa, phải từ chối ở tầng trước.
  if (!Number.isFinite(nowSeconds)) {
    throw new Error("Invalid trusted clock");
  }

  if (
    !token ||
    token.active !== true ||
    token.revokedAtSeconds !== undefined ||
    !Number.isFinite(token.expiresAtSeconds) ||
    nowSeconds >= token.expiresAtSeconds ||
    token.issuer !== caller.expectedIssuer
  ) {
    return { active: false };
  }

  // Hợp đồng bài này chỉ chấp nhận token cho một audience.
  // Không suy phép từ client-supplied hint hoặc token prefix.
  if (
    token.audiences.length !== 1 ||
    token.audiences[0] !== caller.expectedAudience
  ) {
    return { active: false };
  }

  if (caller.binding === "mtls" && !token.mtlsThumbprint) {
    return { active: false }; // Không hạ cấp token bound thành Bearer.
  }

  if (caller.binding === "dpop" && !token.dpopJwkThumbprint) {
    return { active: false };
  }

  if (
    caller.binding === "none" &&
    (token.mtlsThumbprint || token.dpopJwkThumbprint)
  ) {
    // Ví dụ dùng route/profile tách biệt, không chấp nhận downgrade.
    return { active: false };
  }

  const response: MinimalIntrospection = {
    active: true,
    iss: token.issuer,
    aud: [token.audiences[0]],
    exp: token.expiresAtSeconds
  };

  // Chỉ scope thật sự được cấp VÀ được phép tiết lộ cho RS này.
  const visibleGrantedScopes = token.grantedScopes.filter(
    (scope) => caller.visibleScopes.has(scope)
  );

  // Trường vắng mặt không được RS tự coi là "mọi quyền".
  if (visibleGrantedScopes.length > 0) {
    response.scope = [...new Set(visibleGrantedScopes)].join(" ");
  }

  if (caller.needsSubject && token.subjectReference) {
    response.sub = token.subjectReference;
  }

  if (caller.needsClientId && token.clientId) {
    response.client_id = token.clientId;
  }

  if (caller.binding === "mtls") {
    response.cnf = { "x5t#S256": token.mtlsThumbprint! };
  }

  if (caller.binding === "dpop") {
    response.cnf = { jkt: token.dpopJwkThumbprint! };
  }

  return response;
}
```

### 21.3. What the code intentionally omits

- Does not authenticate introspection client credentials, mTLS, or JWT assertions.
- Does not query the token store, verify grant/client state, `nbf`, or AS replica consistency.
- Does not check business object/tenant authorization.
- Does not verify request certificates/DPoP proofs at the RS.
- Does not handle multi-audience tokens, complex profile permissions, or consent.
- Does not validate thumbprint/subject format/length; production must validate schemas.
- Does not define HTTP errors for AS outages, rate limits, or caller authentication.
- Does not classify personal data under any specific regional law.

**This is an illustrative policy projection**, not a full production Authorization Server. In real systems, whether a token is "active" or caller "authorized" requires authoritative logic in preceding layers.

### 21.4. Never use the output to skip RS checks

Even when the response has `active:true`, the RS must still verify:

- Matching AS/issuer trust configuration.
- `aud` intended for the RS.
- `scope` sufficient for the route.
- `exp`, `nbf` when required by profile.
- `cnf` and sender proof if needed.
- Principal has rights on the object/tenant.
- Cached metadata is still unexpired.

Never infer that missing `scope` means "unlimited privileges." If an endpoint needs a missing scope, deny.

## 22. Unit testing policy projection with Vitest

### 22.1. Test fixtures

```typescript
import { describe, expect, it } from "vitest";

const ordersCaller: TrustedCaller = {
  resourceServerId: "orders-api-instance",
  expectedIssuer: "https://auth.example.test",
  expectedAudience: "orders-api",
  visibleScopes: new Set(["orders:read", "orders:write"]),
  needsSubject: true,
  needsClientId: false,
  binding: "none"
};

const tokenState: AuthoritativeTokenState = {
  active: true,
  issuer: "https://auth.example.test",
  audiences: ["orders-api"],
  grantedScopes: ["orders:read", "payroll:admin"],
  expiresAtSeconds: 1893456900,
  subjectReference: "orders-subject-7",
  clientId: "confidential-orders-client",
  username: "internal-username",
  email: "test@example.test",
  tokenId: "internal-jti-293"
};

const nowSeconds = 1893456030;
```

### 22.2. Key assertions

```typescript
describe("minimal OAuth introspection response", () => {
  it("returns only fields allowed for Orders API", () => {
    const result = projectIntrospection(
      tokenState, ordersCaller, nowSeconds
    );

    expect(result).toEqual({
      active: true,
      iss: "https://auth.example.test",
      aud: ["orders-api"],
      scope: "orders:read",
      exp: 1893456900,
      sub: "orders-subject-7"
    });
  });

  it("never exposes username, email or token ID", () => {
    const result = projectIntrospection(
      tokenState, ordersCaller, nowSeconds
    );

    expect(result).not.toHaveProperty("username");
    expect(result).not.toHaveProperty("email");
    expect(result).not.toHaveProperty("jti");
    expect(result).not.toHaveProperty("internal_risk_score");
  });

  it("returns only active=false when revoked", () => {
    const result = projectIntrospection(
      { ...tokenState, revokedAtSeconds: nowSeconds - 1 },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("does not disclose token from another audience", () => {
    const result = projectIntrospection(
      { ...tokenState, audiences: ["billing-api"] },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("rejects token expired exactly at exp", () => {
    const result = projectIntrospection(
      tokenState,
      ordersCaller,
      tokenState.expiresAtSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("does not downgrade sender-bound token", () => {
    const result = projectIntrospection(
      { ...tokenState, dpopJwkThumbprint: "test-key-jkt" },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });
});
```

These tests verify only the **projection function**. Integration tests are also needed to verify caller authentication, HTTP serialization, AS permissions, caching, proxies, and TLS. Never use unit-test placeholder thumbprint strings in place of real cryptographic outputs.

## 23. Contract testing at the HTTP layer

A contract test should verify **body shape, headers, errors, response size, and caller separation**.

### 23.1. Active token matching audience

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ORDER_TOKEN>
```

Expected per example contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "sub": "orders-subject-7"
}
```

### 23.2. Same token with a different RS caller

Suppose Billing API is not permitted to introspect Orders tokens:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BILLING_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ORDER_TOKEN>
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

No `sub`, Orders scopes, unauthorized-domain issuer, token lifetime, or `wrong_audience` reason in the body.

### 23.3. Invalid caller credentials

Expect the endpoint's appropriate authentication/authorization error; **return no token metadata**, even when the token is genuinely active.

### 23.4. Unintended expansion of response schema

If the serializer begins returning `email` or `jti` after a database upgrade, **contract tests must fail** instead of only asserting that required fields are present.

Use **exact key allowlist assertions**:

```typescript
const allowedKeys = new Set([
  "active", "iss", "aud", "scope", "exp", "sub"
]);

for (const key of Object.keys(result)) {
  if (!allowedKeys.has(key)) {
    throw new Error("Unexpected introspection field");
  }
}
```

Do not log the entire `result` in test failure messages, since real test data may contain PII.

## 24. Per-RS response projection across multiple issuers and tenants

One AS may serve multiple issuers/tenants or span regions. Avoid letting **one introspection caller use a token to learn about another tenant**.

### 24.1. Never self-route by opaque string

Opaque strings contain no trustworthy claims for the RS to parse. Even if a technical prefix exists for routing, it should never be treated as proof of issuer, user, or tenant.

**Trusted issuer/AS endpoints must come from configuration or verified discovery** (e.g., metadata per RFC 8414), never from unverified tokens or caller-set headers.

### 24.2. Caller-scoped caches

```text
same raw token T
    Orders caller -> authorized scoped response
    Billing caller -> active=false
```

If the AS internally caches `active:true` per token, **the response projection layer must still run for each authenticated caller**. Never grab "Orders' cached full response" and return it verbatim to Billing.

### 24.3. Cross-tenant tests

- Tenant A tokens must not expose `sub`/scopes to tenant B callers.
- Issuer X tokens must not be introspected by clients authorized only for issuer Y.
- Identically named `client_id`s across two issuers must not merge identities.
- Cache keys include issuer, caller, tenant, and policy version.
- AS tenant-lookup errors must never turn into `active:true`.
- Orders' subject-scoped pseudonym must not appear in another RS's response if policies separate them.
- Policy updates must invalidate cached projections per defined conditions.

## 25. Response minimization and revocation/expiry

**A short response can still be wrong if the token state is inaccurate**.

Example:

```text
10:00:00  AS cấp token T, exp=10:15:00
10:01:00  RS introspect, nhận active=true
10:01:10  AS revoke T thành công
10:01:12  RS còn cache active (TTL 30 giây)
10:01:30  Cache RS hết hạn, introspect lại -> active=false
```

Privacy/authorization risks do not lie solely in PII fields; **leaked tokens still accepted after revocation** remain a data risk.

### Invariants

1. AS must evaluate expiry/revocation from authoritative state sources.
2. Inactive introspection includes no sensitive reasons.
3. RS never uses cached `active:true` past TTL and `exp`.
4. AS replica lag/invalidation loss must be measured; never assume instant revocation.
5. Profile metadata `cnf` is never stripped from caches when RS must verify binding.
6. When introspection is unavailable and no trusted cache remains, RS grants no access.
7. Never retain response snapshots longer than operational need just because "there is no email in the data."

**Privacy minimization does not replace token lifecycle correctness**.

## 26. Minimizing responses with rich authorization and contextual data

Some systems use **rich authorization details** per **RFC 9396** or supplemental info for resource decisions.

For example, a grant might carry:

```json
{
  "authorization_details": [
    {
      "type": "payment_initiation",
      "locations": ["https://payments.example.test"],
      "instructedAmount": {
        "currency": "EUR",
        "amount": "100.00"
      },
      "creditorName": "Test Merchant"
    }
  ]
}
```

This is an example of metadata that can be **especially sensitive**, not a required base RFC 7662 field.

### Principles when systems require rich authorization data

- Return only **authorization details belonging to the resource** the RS is authorized to process.
- Preserve grant semantics and transaction terms; never alter amount/payee for privacy convenience.
- Never send the entire grant document or info from other transactions.
- Consider sending an **opaque reference** to an authoritative policy store if suitable, while ensuring the RS has enough data to decide accurately.
- Manage retention, logging, caching, and auditing of transaction data under separate policies.
- Run contract tests: other callers cannot see payment metadata.

Never turn introspection into a channel transmitting entire **user profiles, grant histories, or payment histories**.

## 27. Data minimization at AS, RS, and storage

There are three distinct layers of minimization:

| Layer | Key question | Example |
| --- | --- | --- |
| **Collection minimization** | Does the AS need to collect/store this data? | Do not store email in token records if only subject reference is needed |
| **Disclosure minimization** | Does the RS caller need to receive this field? | Do not return username/email if only checking scope |
| **Retention minimization** | How long must data copies be kept? | RS caches 10 seconds instead of logging bodies forever |

Trimming JSON responses while still **storing raw tokens across numerous backups and debug dumps** will not resolve overall privacy risks.

### 27.1. AS token store

One architectural option is storing an **HMAC lookup ID** instead of raw bearer tokens, along with issuance/expiry/revocation state and required metadata. This is not mandated by RFC, yet can reduce credential exposure if storage is read.

### 27.2. RS principal context

The RS need not pass the entire introspection JSON through every layer. After verification, construct a minimal context:

```typescript
type AuthorizedRequestContext = {
  trustedIssuer: string;
  scopedSubject?: string;
  authenticatedClientReference?: string;
  grantedScopes: ReadonlySet<string>;
  resourceServerId: string;
};
```

Do not put raw tokens, usernames, emails, or scopes of other resources into the context if handlers do not need them. If per-request sender proofs are required, verify them at the security boundary before creating the context.

### 27.3. Avoid reflecting data via exceptions

```typescript
// RỦI RO:
throw new Error("Invalid introspection response: " + rawResponseBody);
```

This can write raw PII and token metadata into logs. Replace with reason enums and request IDs, without attaching bodies:

```typescript
throw new Error("INTROSPECTION_SCHEMA_INVALID");
```

Investigative details belong in secure channels with appropriate RBAC and retention, never printed in full JSON by default.

## 28. Privacy vs. observability: what to measure without knowing identity?

Useful operational metrics without adding PII:

- `introspection_requests_total` by RS caller and outcome enum.
- `active:false` rate, schema errors, caller authentication failures.
- `introspection_latency_seconds` p50/p95/p99.
- `introspection_response_bytes` by policy profile, catching sudden response bloat.
- `introspection_unexpected_field_total` by strictly defined field name.
- `rs_cache_hit_ratio` and cache TTL distributions.
- `revocation_enforcement_lag_seconds` from revocation commit until RS stops accepting.
- `privacy_policy_version` distribution across AS/RS instances.
- Count of secret-redaction failures in trace/log tests using markers.
- Count of callers receiving out-of-allowlist metadata (must equal 0 in tests/monitors).

### 28.1. Never give metrics unbounded cardinality

Avoid labels for `sub`, `jti`, raw tokens, username, email, DPoP proof `jti`, or full request URLs.

Even HMAC fingerprints can create millions of labels and still link per-token activity. **Metrics should represent trends, not become personal tracking databases**.

### 28.2. When one request must be investigated

Use `request_id` to correlate audits between RS and AS for a bounded period. Logs must have appropriate access controls, retention, and redaction; never paste raw bearer tokens into tickets.

**Minimization does not mean losing all investigative capability**, rather providing evidence under **least privilege**.

## 29. Realistic scenario: Orders, Billing, and Reports sharing an AS

**Context:**

- AS `https://auth.example.test` serves three RSs.
- Orders API needs scoped subject, audience, scope, expiry.
- Billing API mandates mTLS-bound access tokens and needs certificate thumbprints.
- Reports API handles only Client Credentials, with no user profile.
- All clients use opaque access tokens.
- RSs have different introspection cache TTLs by risk profile.

### 29.1. Unminimized design

The AS returns the same response to every RS:

```json
{
  "active": true,
  "client_id": "workload-123",
  "sub": "global-user-id",
  "username": "internal-user",
  "email": "user@example.test",
  "aud": ["orders-api", "billing-api", "reports-api"],
  "scope": "orders:read billing:write reports:read",
  "exp": 1893456900,
  "jti": "trace-token-1234",
  "cnf": {
    "x5t#S256": "CERT_THUMBPRINT"
  },
  "billing_customer_ref": "internal-account-777"
}
```

Risks:

1. Reports API sees user identity and Billing data even though unnecessary.
2. Every RS cache/log holds off-purpose metadata copies.
3. `jti` and `sub` enable linking activities across services.
4. Easy to mistakenly treat `cnf` as optional and skip it at Billing.
5. Overly broad audience/scope widens blast radius if the token leaks.

### 29.2. Recommended design

**Orders API — narrow-audience user-flow token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-scoped-subject",
  "exp": 1893456900
}
```

**Billing API — mTLS-bound token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BILLING_CERT_THUMBPRINT"
  }
}
```

**Reports API — machine-to-machine:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

These are **three separate token/authorization contexts** in the recommended design, not a recipe for arbitrarily slicing one multi-audience token into new grants. When Reports API needs identity for workload quotas, `client_id` can be added under control.

### 29.3. Testing metadata permissions

- Orders caller credentials introspecting a Reports token → `active:false` or policy-authorized response, with no user profile.
- Reports caller credentials introspecting a Billing token → no Billing certificate/client data if unauthorized.
- Billing rejects tokens missing `cnf` when policy mandates mTLS.
- Reports receives no `email`, `username`, `jti`, or internal account refs.
- AS/RS logs contain no raw tokens or full introspection JSON.
- Cache keys differ across RSs.
- Revoked/expired tokens return `active:false` per authoritative state.
- RS does not treat missing `scope` as full permission.

## 30. Response minimization test matrix

| # | Scenario | Expected outcome |
| ---: | --- | --- |
| 1 | Non-existent token | `{"active":false}`, no extra metadata |
| 2 | Expired token | `{"active":false}`, no `exp`/`sub` |
| 3 | Revoked token | `{"active":false}`, no `revoked_at` |
| 4 | Not-yet-valid token | `{"active":false}` per time policy |
| 5 | Authenticated caller unauthorized to introspect token | `{"active":false}`, no token disclosure |
| 6 | Wrong caller authentication | Caller auth error, no metadata disclosure |
| 7 | AS token store unavailable | 5xx/unavailable, never fake `active:false` |
| 8 | AS rate limiting | 429, RS does not parse as inactive token |
| 9 | HTTP 200 with wrong type for `active` | RS fails closed |
| 10 | HTTP 200 missing `active` | RS fails closed |
| 11 | HTTP 200 valid active token | Only allowlisted fields matching profile |
| 12 | AS adds `email` column to token store | Introspection does not automatically emit `email` |
| 13 | AS adds `internal_risk_score` column | Not leaked through serialization |
| 14 | Orders caller needs only scope/aud/exp | Does not return username/email/jti |
| 15 | Billing caller mandates mTLS binding | Returns exact `cnf.x5t#S256` per policy |
| 16 | Reports caller mandates DPoP binding | Returns exact `cnf.jkt` per policy |
| 17 | Caller unauthorized to view `sub` | Does not return `sub` |
| 18 | Caller needs object-level authorization | Receives appropriate scoped subject reference |
| 19 | Caller does not need `client_id` | Does not return `client_id` |
| 20 | Caller needs `client_id` for quotas | Can be returned after policy approval |
| 21 | Unrelated resource scopes not meant to be seen | Not exposed per grant/projection policy |
| 22 | Token lacks route-required scope | RS rejects, never assumes full access |
| 23 | Wrong-audience token | Not authorized to proceed at RS |
| 24 | Multi-audience token | Projection never fabricates audience or grants extra rights |
| 25 | Different issuer or different tenant | Does not leak another domain's subject/scope |
| 26 | AS cache returns RS A's full metadata to RS B | Cross-caller isolation test must fail |
| 27 | Cache key contains only raw token | Catches design flaw/credential exposure |
| 28 | Cache TTL exceeds `exp` | RS rejects usage |
| 29 | Cache hit yet wrong sender proof | RS rejects per binding |
| 30 | Cache hit yet token revoked, still inside TTL | Measure revocation lag, never extend TTL |
| 31 | AS response omits `exp` in mandatory profile | RS rejects/flags protocol error |
| 32 | Introspection response sent over HTTP without TLS | Reject insecure configuration |
| 33 | Proxy/cache shares responses across callers | Must never happen |
| 34 | HTTP `Cache-Control: no-store` | HTTP intermediaries do not retain response |
| 35 | APM auto-logs introspection request body | Secret redaction test fails if leaked |
| 36 | RS logger records full introspection JSON | Must be removed or safely allowlisted |
| 37 | RS echoes introspection JSON in business response | API contract test fails |
| 38 | Exception includes raw response body | Log/trace privacy test fails |
| 39 | Metric label contains `sub`/`jti` | Telemetry policy test fails |
| 40 | Token fingerprint in metric label | Cardinality/privacy test fails |
| 41 | User-flow token needs scoped subject | RS checks object/tenant properly |
| 42 | Client Credentials token has no user subject | RS does not fabricate user identity |
| 43 | DPoP token `cnf.jkt` omitted | DPoP-mandatory route rejects |
| 44 | mTLS token missing `cnf` | mTLS-mandatory route rejects |
| 45 | Profile field allowlist drifts across AS instances | Canary/contract catches schema mismatch |
| 46 | Response schema version changes before old cache expires | Never use projection violating current policy |
| 47 | Caller passes query `fields=all` | AS never widens fields beyond permissions |
| 48 | Caller self-declares `X-RS-Id=payroll` | Never overrides authenticated identity |
| 49 | Wrong `token_type_hint` | AS does not treat hint as proof of rights |
| 50 | Rich authorization details of another resource | No unauthorized payment/grant disclosure |
| 51 | Inactive response contains `reason=revoked` | Contract test fails |
| 52 | Revoke token, RS introspects again | Does not disclose revocation reason/actor |
| 53 | Cache keyspace flooded with random tokens | TTL/size bounds/eviction/limits hold |
| 54 | RS lacks business object policy despite minimal response | BOLA test must still reject |
| 55 | Caller lacks introspection permission | Receives no PII/token metadata |
| 56 | Upgrade serialization library | Exact-key allowlist tests prevent new fields from leaking |

### Sample Gherkin

```gherkin
Feature: Minimize OAuth opaque token introspection response

  Scenario: Token không hoạt động không làm lộ danh tính
    Given AS đã xác thực introspection caller
    And token T đã bị thu hồi
    When caller introspect T
    Then response HTTP là 200
    And JSON body chính xác là {"active": false}
    And response không có sub, username, email, exp hoặc reason

  Scenario: Orders chỉ nhận metadata cần thiết
    Given token T active cho orders-api
    And token state có email, username, jti và payroll scope
    And Orders caller chỉ được phép dùng orders:read và scoped sub
    When Orders introspect T
    Then response có active, iss, aud, scope, exp và scoped sub
    And response không có email, username, jti hoặc payroll scope

  Scenario: Caller không được phép introspect token resource khác
    Given Billing token B còn active
    And Orders caller không có quyền biết metadata của B
    When Orders caller introspect B
    Then response là {"active": false}
    And không có subject, client_id hoặc cnf của B

  Scenario: Không xóa metadata bắt buộc cho DPoP
    Given route Reports bắt buộc DPoP-bound access token
    And AS đã cấp token T với cnf.jkt của key K
    When Reports caller introspect T
    Then response chứa cnf.jkt theo hợp đồng
    And RS xác minh proof dùng K trên từng request

  Scenario: AS outage không được coi là token inactive
    Given RS không có introspection cache còn hạn
    And AS không thể truy vấn token store
    When RS yêu cầu introspection
    Then AS trả lỗi hạ tầng hoặc timeout
    And RS không tự suy active=true hoặc active=false có thẩm quyền
    And RS không cho request vào business handler

  Scenario: Schema mới không làm lộ trường mới
    Given token store được bổ sung cột internal_risk_score
    When AS serialize introspection response cho Orders
    Then result chỉ có những key nằm trong field allowlist đã duyệt
    And internal_risk_score không xuất hiện
```

These scenarios are **test specifications**, not a ready-to-run executable test suite.

## 31. Schema changes and safe rollout

Minimization is a policy spanning both AS and RS. A schema change should go through:

1. **Purpose review:** which specific decision does the new field serve?
2. **Risk review:** does it expose PII, linkable identifiers, or permissions at other RSs?
3. **Contract versioning:** which profile/schema changes?
4. **RS compatibility:** do older RSs lacking the field fail closed or silently allow?
5. **Canary:** roll out to a few callers, measure unexpected fields/schema errors.
6. **Cache invalidation:** avoid using stale projections violating policy after changes.
7. **Security tests:** other callers, inactive tokens, AS errors, bindings.
8. **Observability:** response size, unexpected field counters, logs.
9. **Rollback:** never fall back to serializing full token state when metadata is missing.
10. **Owner approval:** record evidence and review dates.

### 31.1. Running shadow mode without leaking metadata

To evaluate "if we drop a field, will the RS lack needed data?", the AS can compare **key lists** required by profiles, instead of emitting both full and minimized responses to the RS.

```text
current_internal_metadata_keys:
    [active, iss, aud, scope, exp, sub, email, username, jti]

approved_rs_projection_keys:
    [active, iss, aud, scope, exp, sub]

shadow_check:
    - Kiểm field bắt buộc của RS có đủ không?
    - Ghi metric số unexpected/missing fields (không ghi giá trị)
    - Không xuất full response sang logs hoặc RS khác
```

**Shadow mode must preserve trust boundaries**: the full data used for comparison remains sensitive and must never pass into an under-privileged pipeline.

## 32. Common mistakes

| Mistake | Risk | Correct approach |
| --- | --- | --- |
| Returning raw database row as JSON | New schema fields leak automatically | Use an explicit field allowlist |
| Returning `email`, `username` to every RS | PII and cross-service correlation | Return only with approved purpose/rights; prefer separate API |
| Returning `jti` for "easy debugging" | Off-purpose token tracking | Separate request IDs/audits |
| Inactive token returns `reason=revoked` | Token-state oracle | Only `active:false` |
| Wrong client credentials still return token metadata | Leaks data to unauthorized callers | Authenticate callers first |
| AS timeout faked as `active:false` | False negative caching, hides operational errors | Separate unavailable/error handling |
| AS timeout faked as `active:true` | Fail-open, privilege escalation | Deny access without evidence |
| Returning only `active:true` while RS drops scope/aud checks | Privilege escalation | Keep minimum sufficient evidence |
| Omitting `cnf` for DPoP/mTLS routes | Downgrades sender constraints | Return required binding metadata |
| Letting RS pass optional `fields=all` | Caller escalates metadata rights | Server-side policy |
| Trusting public `X-RS-Id` or `X-Tenant` | Cross-tenant disclosure | Caller identity from verified auth |
| Token cache key uses only raw bearer token | Credential leak/policy mix-up | HMAC key + caller/issuer/policy namespace |
| Caching full response for all RSs | Cross-resource metadata leak | Scoped projections/cache isolation |
| RS caches active past `exp` | Expired tokens keep working | TTL bounded by expiry |
| HTTP proxy caches introspection body | Leaks metadata across callers | TLS, cache directives, private storage policy |
| Logger records full AS response | PII spreads to SIEM/vendors | Structured allowlist logging |
| Metric labels contain `sub` or `jti` | Cardinality/tracking | Low-cardinality labels, safe enums |
| Stripping `aud` without RS knowing right resource | Cross-resource authorization risk | Proper issuer attestation/policy |
| Stripping `scope` and assuming full access | Skips authorization | Missing scope → deny if route needs it |
| Assuming pseudonym makes data anonymous | Linkability risk persists | Review linkability, retention |
| Adding fields "for future use" | Purpose-free disclosure expansion | Review each field against current needs |
| Short response containing raw token | Severe credential exposure | Strictly never echo tokens |
| Testing only field presence, not absence | Fails to catch new leaked fields | Exact schema allowlist tests |
| Ignoring data in caches/logs as "internal only" | Internal disclosure/backup leakage | Least privilege across entire pipeline |

## 33. Minimizing responses design checklist

### Authorization Server

- [ ] Introspection endpoint authenticates and authorizes callers.
- [ ] Server-controlled RS/audience/tenant/profile policies exist.
- [ ] Inactive tokens return `{"active":false}` with no sensitive metadata.
- [ ] Active tokens return only fields needed by the authorized RS caller.
- [ ] Never auto-serialize token/grant database rows.
- [ ] Never return raw tokens, refresh tokens, client secrets, or private keys.
- [ ] Never return PII/username/email if the RS has no approved purpose.
- [ ] Do not include `jti`, authorization details, or internal flags by default.
- [ ] `scope`/`aud` are returned with accurate semantics and resource scope.
- [ ] mTLS/DPoP-bound tokens include profile-accurate `cnf` when needed by RS.
- [ ] HTTP caching/transport policies are defined and verified.
- [ ] Separate inactive tokens from authentication errors, throttling, and outages.
- [ ] Logs and APM enforce structured allowlists without raw inputs/responses.
- [ ] Schema policies have versions, owners, tests, and reviews.

### Resource Server

- [ ] Trust only verified AS/introspection endpoints and caller contexts.
- [ ] Check `active===true`; never equate HTTP 200 with active.
- [ ] Check issuer, audience, scope, expiry, and object/tenant policies.
- [ ] If required metadata is missing, fail closed instead of inferring permission.
- [ ] Verify mTLS/DPoP proofs on every request when required by profile.
- [ ] Never write full introspection responses into business logs/exceptions.
- [ ] Never echo tokens/metadata in API responses.
- [ ] Isolate introspection caches by issuer, RS caller, tenant, and policy version.
- [ ] Never keep active caches past TTL or `exp`.
- [ ] Distinguish verified inactive from AS unavailable, 429, 503.
- [ ] Never put `sub`/`jti`/token fingerprints into metric labels arbitrarily.
- [ ] Maintain cross-audience and cross-tenant data isolation tests.

### Testing and operations

- [ ] Exact-key allowlist tests exist for active responses.
- [ ] Tests confirm inactive responses contain **only** `active:false`.
- [ ] Tests confirm tokens of other resources leak no metadata.
- [ ] Tests confirm schema upgrades do not auto-leak new fields.
- [ ] Tests cover AS outages/bad caller credentials/rate limits.
- [ ] Tests confirm mTLS/DPoP `cnf` is not stripped.
- [ ] Audits verify logs, traces, caches, CDNs, and vendor exports using test tokens.
- [ ] Monitoring tracks response sizes/field counts, schema errors, revocation lag.
- [ ] Periodic data retention/reviews exist for caches, logs, and backups.
- [ ] Risk owners and approval workflows exist for adding fields.

## 34. Self-check questions

1. Why does an opaque access token not automatically guarantee privacy for introspection responses?
2. Which field is required in RFC 7662 introspection JSON?
3. For an inactive token, which metadata should not appear and why?
4. Why is HTTP 200 from introspection insufficient to prove a token is active?
5. During an AS timeout, may `active:false` be returned to "reduce leakage"?
6. When a caller is unauthenticated, must the AS return `active:false` as if the token were invalid?
7. How does "minimum sufficient evidence" differ from "returning as few fields as possible"?
8. Why does Orders API not necessarily need the user's `username`/email?
9. When does an RS need `sub` to check object ownership?
10. Why can a UUID `sub` still cause cross-service correlation?
11. When should `client_id` be kept in Client Credentials flows?
12. How can audience be restricted from token issuance to reduce metadata?
13. Why must scope/audience never be added from caller input when building projections?
14. If an endpoint mandates DPoP, can `cnf.jkt` be dropped to shorten the response?
15. Why must introspection caches never pool all RSs under a single raw-token key?
16. Why does `Cache-Control: no-store` not automatically stop loggers/APMs from retaining data?
17. If an RS caches `active:true` before revocation, within what window might it still accept the token?
18. Why must negative caches never store HTTP 503 as `active:false`?
19. What test proves the AS does not leak PII when a new column is added to the database?
20. Why do projection unit tests not replace caller-authentication contract tests?
21. When can rich authorization details be sensitive data?
22. Why should `jti` or HMAC token fingerprints not be placed in metric labels?
23. What conditions permit adding a new field to an introspection response?
24. How do you reduce data while preserving checks for issuer, scope, and object authorization?
25. When changing AS/RS schemas or cache policies, which tests and owners must review?

## 35. Key takeaways

**Minimizing responses** in OAuth opaque tokens means **minimizing metadata to authorized needs**, not merely shortening JSON. The **Authorization Server** must authenticate callers, verify permission for the specific token, and return the **required `active` field** plus **only the fields the Resource Server genuinely needs to protect its API**.

For inactive tokens, **`{"active":false}`** prevents exposing reasons and identities bound to the credential. For active tokens, `iss`, `aud`, `scope`, `exp`, `sub`, `client_id`, or `cnf` **may be needed depending on the profile**, whereas `username`, email, `jti`, grant internals, and metadata of other resources should not be returned by default.

**Never sacrifice authorization correctness for a shorter response.** If an RS needs audience, scope, expiry, or sender binding and the response lacks it, the RS must fail closed per contract; never treat `active:true` as unlimited access. Introspection caches, logs, APM, business responses, and metrics must likewise follow **least disclosure**.

A sound implementation combines **per-caller field allowlists, strict schemas, tenant/audience isolation, privacy-aware cache keys, transport protection, redaction, exact-key contract tests, and periodic reviews**. Every data field must have a clear **purpose, recipient, retention period, and owner**.

### Standard references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): required `active`, optional metadata, caller authorization, inactive responses, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, access/refresh tokens, scopes, and token endpoints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, passing via Authorization header, and Resource Server errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation; responses should not become token-state oracles.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery and endpoint metadata in the trust model.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): issuing access tokens with restricted resources/audiences.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): `cnf.x5t#S256` in sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, DPoP proofs, sender binding, and replay protection.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing JWK thumbprints used for DPoP.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): authorization details that may contain sensitive business data.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): minimizing sensitive data in logs.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): protecting APIs and handling sensitive information.

*Field allowlists, timestamps, pseudonymization, TypeScript/Vitest snippets, cache keys, and retention policies in this lesson are architectural examples. Real systems must verify the AS–RS contract, caller permissions, token profile, and security/privacy requirements before adoption.*
