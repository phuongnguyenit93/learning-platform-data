# Introspection Metadata Privacy

> **Chapter:** Privacy  
> **Lesson:** Introspection Metadata Privacy  
> **Context:** OAuth 2.0 with opaque access tokens, Authorization Server (AS), Resource Server (RS), Token Introspection per RFC 7662, and requirements for checking scope, audience, expiration, revocation, caching, and fault tolerance.  
> **Objective:** Understand what information introspection metadata reveals; control **who can query which token**, **which RS can see which fields**, how to use per-service pseudonymous identifiers, reduce user-linkage leakage across APIs, protect logs/caches, and maintain secure authorization decisions.

## 1. What is introspection metadata?

**Token introspection** is the mechanism by which an authorized component, typically a Resource Server, queries the Authorization Server for the status and information associated with an OAuth token. [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) defines an endpoint that receives a token and returns a JSON object containing the required `active` field along with optional metadata.

In an **opaque access token** system, the token string usually does not contain claims that a client or RS can read directly. The AS stores token/grant state and returns necessary metadata when the RS introspects. Example:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "subject-for-orders-7c4",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

The RS uses these facts to decide whether the request can proceed. **However, that response also exposes information about the authorization context**, such as the subject, the client issued the token, the resource, approved privileges, and activity timing.

The privacy problem is: **An RS needs to know whether a token has permission to call its API; the RS does not necessarily need to know the full identity, all scopes, or other services the token was issued for.**

> **Principle:** Opaque tokens separate token contents from clients and parties observing the token string, but **do not automatically make introspection metadata private**. Permission to view metadata must be controlled separately by the AS.

## 2. Three data layers to distinguish

In an API access request, there are at least three types of information:

| Layer | Examples | Who should see it? |
| --- | --- | --- |
| **Raw access token** | Opaque string `T` | Client holding the token, RS receiving the token, AS receiving it on introspection; never put in logs |
| **Token metadata** | `active`, `sub`, `client_id`, `scope`, `aud`, `exp` | Only authorized RSs/callers, and only the fields needed for the task |
| **Business data** | Orders, invoices, balances, transaction history | Components permitted by business authorization |

A system can protect raw tokens well yet still leak data via introspection if it returns usernames, emails, or all scopes to every RS.

Undesirable example:

```json
{
  "active": true,
  "username": "alice@example.com",
  "sub": "global-person-42",
  "scope": "orders:read billing:read health:read",
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing",
    "https://api.example.com/health"
  ],
  "customer_tier": "sensitive-internal-category"
}
```

Even if the Orders RS never calls the Health API, this response allows it to infer **the existence of other privileges/relationships** and potentially link the user with data from other systems.

Good design must rely on **need-to-know**: the AS returns only information the RS actually needs to verify the token and enforce authorization.

## 3. Introspection flow and trust boundaries

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token / Grant State

    C->>O: GET /orders/123 + Bearer opaque T
    O->>AS: POST /introspect(token=T) + credential của Orders RS
    AS->>AS: Xác thực Orders RS và quyền introspect
    AS->>S: Tra T, grant, expiry, revocation, audience
    S-->>AS: Token record và các metadata nội bộ
    AS->>AS: Lọc claim theo Orders RS + policy
    AS-->>O: active=true, scope=orders:read, sub giả danh
    O->>O: Kiểm audience, scope, owner, tenant, ACL
    O-->>C: Response nếu được phép
```

**The party performing introspection is the RS**, not the OAuth client that received the access token. If an RS uses client credentials or a dedicated access token to call the AS, that credential is an **introspection query credential**, never to be treated as the user's token.

Boundaries:

1. The Client holds the token and sends it to the RS over a protected channel.
2. The RS knows only the token it just received and the necessary business information.
3. The AS is the authoritative data source for looking up token/grant/authorization context.
4. The AS verifies the RS's **identity and query permissions** before returning metadata.
5. The AS filters the response based on **which RS is asking** and **which token is being queried**.
6. The RS uses only the metadata it is permitted to see; it never spreads the full response to browsers or downstream services.

**Introspection is not a user profile API.** Allowing an RS to ask `active` does not automatically grant it permission to read the subject's email, phone number, customer tier, login history, or all internal roles.

## 4. RFC 7662 fields: which ones are required?

[RFC 7662 Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) defines `active` as **required**; many remaining fields are **optional**.

| Field | Status per RFC 7662 | Meaning | Privacy risk |
| --- | --- | --- | --- |
| `active` | REQUIRED | Whether the token is considered usable per AS and context | Reveals existence/validity status if callers are unrestricted |
| `scope` | OPTIONAL | Space-separated list of token permissions | Reveals business functions, systems, or roles |
| `client_id` | OPTIONAL | OAuth client that requested the token | Reveals which integration/partner the user uses |
| `username` | OPTIONAL | Human-readable identifier of the resource owner | May be email/username, easily linked to a person |
| `token_type` | OPTIONAL | Token type, e.g. Bearer | Part of the token-type verification contract |
| `exp` | OPTIONAL | Expiration Unix timestamp | Reveals lifetime/session behavior |
| `iat` | OPTIONAL | Issuance Unix timestamp | Reveals activity timing |
| `nbf` | OPTIONAL | Time when token becomes usable | Reveals activation schedule |
| `sub` | OPTIONAL | Identifier of subject associated with token | May be a global ID, enabling multi-service tracking |
| `aud` | OPTIONAL | Intended recipients of the token | Reveals protected resources |
| `iss` | OPTIONAL | Authorization Server/issuer | May relate to trust/tenant structure |
| `jti` | OPTIONAL | Token identifier | Allows correlating logs/queries across services if shared |
| Extension fields | Per profile/extension | `cnf`, tenant, roles, or other metadata | Can expose information beyond RS needs |

**OPTIONAL does not mean "should return everything if it exists in the DB."** An RS needing `aud` and `scope` for authorization does not mean it needs `username`, `iat`, and `jti`.

Conversely, **minimization must not strip security facts required by the contract**. If an RS can only authorize after verifying audience/scope/binding, missing evidence is not a reason to skip verification.

## 5. `active` is a status-check result, not a blanket grant for all permissions

A token may be active according to the AS yet still **lack sufficient permission** for a specific endpoint.

Example:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

This result **does not** allow every action at the Orders API:

- `POST /orders` may require `orders:write`.
- `GET /orders/other-user` requires owner/tenant checks.
- Some operations demand consent or additional business policies.
- The RS must still check issuer, timestamps, token type, and sender binding if configured.

**`active:true` does not equate to authenticating the user's identity with all metadata held by the AS.** Nor does it replace matching the access token against the **current RS**.

On privacy, limiting metadata does not weaken authorization when AS and RS separate responsibilities clearly: the AS checks token/grant and introspection permissions; the RS checks API-specific permissions using the minimum required fields.

## 6. `active:false` and the principle of not revealing reasons

Under RFC 7662, if an **introspection request is authorized** but:

- The token does not exist.
- The token has expired.
- The token has been revoked.
- The token is invalid in context.
- The RS **is not permitted to introspect that specific token**.

The AS must return an introspection result with `active:false`.

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RFC 7662 states the response **SHOULD NOT** include additional metadata about inactive tokens, including the reason for inactivity. This reduces leakage of internal state.

**Do not return public responses like:**

```json
{
  "active": false,
  "reason": "revoked_by_customer",
  "sub": "customer-42",
  "revoked_at": "2030-01-01T10:15:00Z",
  "last_used_ip": "203.0.113.19"
}
```

An RS without permission to view a specific token should not learn who it belonged to or why it was revoked. Internal audits can retain reason codes under separate access control; public introspection responses should be minimal.

**Exact note on requirement levels:** `active:false` is a **MUST** for authorized introspection requests where the token is unusable/undisclosed; omitting additional claims is a **SHOULD NOT**, not an absolute `MUST NOT` wording in the RFC.

## 7. Distinguishing unauthenticated callers from rejected token introspection

Two situations must not be conflated:

| Situation | Example | Response per RFC 7662 |
| --- | --- | --- |
| RS sends wrong introspection credentials / lacks endpoint permission | RS `Authorization` is wrong | Endpoint authentication/authorization error, e.g., HTTP `401` |
| RS is authorized for introspection, token does not exist | Queries string T absent from AS | HTTP `200 {"active":false}` |
| RS is authorized for introspection but cannot view specific T | Billing RS queries a token meant only for Orders | HTTP `200 {"active":false}` |
| Token is revoked/expired | Token T was once valid but is now inactive | HTTP `200 {"active":false}` |
| RS is authorized and token is valid for that RS | Metadata filtered by AS | HTTP `200 {"active":true,...}` |

If the AS returns `401` because the RS credentials are wrong, **the RS must not log "user token revoked"** or treat it as evidence that the user's token is inactive. That is an infrastructure/credential error between the RS and AS.

If the AS returns `200 {"active":false}`, the RS rejects the access token without needing to know whether it was revoked, non-existent, or hidden by AS policy.

This distinction helps reduce **token enumeration** and limits the information the AS reveals to callers.

## 8. Authenticating RSs and authorizing introspection queries

The introspection endpoint is a **security API**, not a public endpoint where anyone holding a token can fetch user info.

[RFC 7662 Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) requires the AS to **authenticate protected resources** needing introspection access and states it **should** only allow specifically authorized protected resources to call the endpoint.

Methods usable depending on implementation:

- OAuth client authentication for the RS, such as `client_secret_basic`, `private_key_jwt`, or mTLS.
- A **separate** access token issued for calling introspection, with appropriate privileges.
- Other HTTP authentication/transport identities accepted by the AS.

Regardless of method, determine:

1. **Who** is calling? Which RS instance or OAuth client granted introspection permission?
2. Which **token types** may the caller inspect?
3. Tokens of which **audiences/resources/tenants** may the caller inspect?
4. Which **metadata fields** may the caller view?
5. At what **rate** and quota may the caller query?
6. Can the AS **revoke/rotate** the caller's credentials?
7. Are introspection permissions separated from permissions to obtain tokens for the caller itself?

**`client_id` in the response** is the client the access token was issued to; it is **not** automatically the ID of the RS performing introspection. Mixing these two identifiers can break access controls and leak metadata to other clients.

## 9. Two authorization layers are needed: permission to query the token and permission to view fields

A privacy-preserving design must check two independent questions:

**A. Is the caller permitted to introspect token T?**

For example, Orders RS is only permitted to introspect tokens with the Orders audience, belonging to permitted issuers and tenants.

**B. Which fields is the caller permitted to see?**

For example, Orders RS may need a pseudonymous `sub`, Orders `scope`, Orders `aud`, and `exp`. It does not need real `username`, Health scopes, or `last_login_location`.

```mermaid
flowchart TD
    R[RS request introspection] --> AUTH{Caller authenticated + authorized?}
    AUTH -->|Không| E[401 hoặc lỗi endpoint phù hợp]
    AUTH -->|Có| T{Token exists, usable, allowed for caller?}
    T -->|Không| F[200 active=false]
    T -->|Có| P[Project metadata theo RS + tenant + policy]
    P --> M[200 active=true + minimum needed fields]
```

An AS that checks only "valid client secret" and returns the entire token record to every RS easily creates **metadata overexposure**.

**Filter query permission first, filter metadata second.** Never use field filtering to legitimize an RS that is not supposed to know the token exists.

## 10. Classifying metadata by sensitivity and purpose

A reference classification table:

| Data | Typically valid purpose | Risk level if shared broadly |
| --- | --- | --- |
| `active` | Decide whether token is usable | Can be used to probe tokens if endpoint is exposed |
| RS-filtered `scope` | Check permissions of current API | Can infer business actions/relationships |
| Current RS `aud` | Prevent token misuse across resources | Full audience list can expose topology |
| `exp` | Bound lifetime/caching | Reveals session expiration time |
| `iss` | Verify trust source and tenant issuer | Can expose domains/tenants/AS topology |
| `client_id` | Apply policy per issued client | Can reveal apps/partners the user uses |
| Per-RS pseudonymous `sub` | Bind to owner/tenant/ACL | Still a persistent identifier, linkable within the RS |
| `username` / email | Display or look up user when truly needed | Direct identifier, easily combined with other data |
| `iat` / `nbf` | Time/event checks depending on policy | Reveals activity timestamps |
| `jti` | Dedupe/audit when needed | Correlates token logs across services if shared |
| `tenant_id` | Tenant boundary if mandatory | Can reveal customer structure/organizational relationships |
| `roles` / `groups` | Authorization decisions if API truly needs them | Exposes permission structure or internal info |
| Email/phone/address | Usually unnecessary for token validity | Direct personal data, high risk |
| IP/location/device | Contextual risk if governed by policy | Behavioral tracking, localization, or personal inference |

There is no mandatory "standard classification" for every application. The table helps answer: **What is necessary for this RS? Who approved sharing it? Is there a less sensitive alternative?**

A field that is "not direct PII" can still be sensitive when combined with timestamps, scopes, or tenants.

## 11. `sub` can track users across multiple services

Suppose the AS uses the same `sub` for Orders, Billing, and Health:

```text
Orders introspection: sub = global-user-42
Billing introspection: sub = global-user-42
Health introspection:  sub = global-user-42
```

If multiple RSs or log-processing units can share data, `global-user-42` becomes a **data-joining key** across services. Even a random ID revealing no real name can create linkability.

Therefore RFC 7662 Section 5 mentions **opaque service-specific strings**, allowing the AS to return **different identifiers for each protected resource**.

A more privacy-preserving example:

```text
AS internal subject: internal-person-42

Orders RS sees:
  sub = orders-sub-68cf

Billing RS sees:
  sub = billing-sub-901a

Health RS sees:
  sub = health-sub-b2e1
```

It is the same user inside the AS, yet each RS sees a distinct pseudonymous identifier. Without a mapping table or appropriate secret, Orders RS cannot connect `orders-sub-68cf` with `health-sub-b2e1`.

**Pseudonymous does not mean strictly anonymous.** The AS can still map back to the real user; the RS can also associate the pseudonymous ID with personal data it holds. Access controls, retention, and data-usage permissions remain necessary.

## 12. Designing pairwise subject identifiers

One implementation maps `internal_subject_id` stably to `sub` per RS:

```text
input:
  issuer:             https://auth.example.com
  tenant:             tenant-A
  resource_server_id: orders-api
  subject_internal:   person-42

output:
  pseudonymous_sub:   opaque string specific to orders-api + tenant-A
```

Two options exist:

**A. Random mapping table**

The AS generates a random string for each `(issuer, tenant, RS, subject)` tuple and stores the protected mapping. Pros: supports key management and policy-driven ID rotation. Cons: must maintain mapping state, backups, and access controls.

**B. Domain-separated HMAC**

The AS computes an HMAC from the identity components using an internal secret never exported to RSs. Pros: deterministically reproducible. Cons: key management, versioning, re-keying, and correlation risk if context is misconfigured.

### Node.js pseudocode for HMAC pseudonyms

```javascript
import { createHmac } from "node:crypto";

function makeResourceSpecificSubject({
  issuer,
  tenantId,
  resourceId,
  internalSubjectId,
  secretKey
}) {
  // Prefix và length-prefix giúp tách ngữ cảnh / tránh nhập nhằng.
  const values = [
    "oauth-sub-pseudonym-v1",
    issuer,
    tenantId,
    resourceId,
    internalSubjectId
  ];

  const payload = values
    .map(value => String(Buffer.byteLength(value, "utf8")) + ":" + value)
    .join("|");

  const digest = createHmac("sha256", secretKey)
    .update(payload, "utf8")
    .digest("base64url");

  return "psub-v1-" + digest;
}
```

This example is **illustrative**; production applications need proper key management, key versioning, identifier migration, domain separation, tenant locks, and issuer isolation.

Never use `SHA256(email)` with email as input without a secret: emails come from a guessable space, and identical hashes across services can be probed/matched. Never use an HMAC input missing `resourceId` across all RSs if the goal is reducing cross-service linkage.

### Caution when rotating keys

If you change the HMAC secret immediately without a plan, the same user's `sub` at Orders will change, breaking owner/ACL records stored at Orders. You need a key-versioning plan, migration, or evaluated stable mapping. **Privacy and identifier stability must be designed together.**

## 13. `username` is usually unnecessary for API authorization

RFC 7662 includes `username` as a human-readable identifier. Many systems populate it with email:

```json
{
  "active": true,
  "username": "alice@example.com",
  "sub": "customer-42",
  "scope": "orders:read"
}
```

At Orders API, checking "does the caller own order 123?" usually requires only a `sub` or pseudonymous ID mapped to the owner. Emails can change and are not necessarily safe authorization keys.

Principles:

- Never put email, full name, or phone number into introspection just because "the SDK has a slot for it."
- If an RS needs to display the user's name, consider a **separate profile API** with appropriate scope, consent/policy, and auditing.
- If business logic genuinely requires a personal attribute, return that attribute only to the RS with permission and a clear justification.
- Never use `username` as a surrogate secret or higher-trust identity proof than the token.
- Never stuff sensitive attributes into extension fields just for "debugging convenience."

Avoid copying full user profiles from the identity store into every token record. The opaque token store should hold only necessary **minimum authorization metadata** and appropriate references.

## 14. `client_id` also carries service-relationship exposure risks

`client_id` indicates which OAuth client was issued the token, not who is performing introspection.

Example:

```text
client_id = insurance-partner-app
client_id = employee-assistance-app
client_id = patient-portal
```

An unrelated RS can infer which apps/partners a user relies on if every response returns `client_id`. Even though `client_id` is not a secret, information about customer–service relationships can be sensitive.

Controls:

- Return `client_id` only if the RS needs it for client allowlist policies, anti-fraud, or a specific contract.
- Consider mapping to a less granular **client category**/policy flag if sufficient.
- Never use `client_id` as a substitute for `sub`/user identity.
- Never conclude "client_id is not a secret, so it can be logged/broadcast everywhere."
- Enforce authorization by issuer, tenant, and caller identity, not merely string matching.

If an RS requires exact client ID denylisting/allowlisting, **do not drop the field and assume the client is valid**. That field must exist in that specific RS's minimal contract.

## 15. `scope` can expose activity outside the RS's scope

For example, the AS holds a token granted multiple privileges:

```text
scope (internal full set):
  orders:read
  billing:read
  reports:export
```

Orders RS only needs `orders:read`. If the AS returns all scopes, Orders can learn the subject has relationships with Billing/Reports without any business need.

RFC 7662 Section 2.2 permits the AS to **return different responses for different RSs**, such as limiting scopes returned to each protected resource.

A projection:

```text
Orders introspection:
  scope = "orders:read"

Billing introspection:
  scope = "billing:read"

Reports introspection:
  scope = "reports:export"
```

**Important point:** filtering scopes does not mean "creating new permissions." The AS may return only the **intersection of permissions actually granted and permissions permitted to be disclosed/used at the current RS**.

If the token never had `orders:read`, the AS must not infer/fill in that scope just because Orders RS requests it. If an RS needs to verify an `orders:write` endpoint while the response has only `orders:read`, the RS must reject.

## 16. `aud` and boundaries against topology exposure

`aud` helps an RS verify which protected resource a token was issued for. It can also expose infrastructure details:

```json
{
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing",
    "https://internal.example.com/risk-engine"
  ]
}
```

If Orders RS has no need to know Risk Engine exists, the AS can provide only the relevant audience portion or an AS-verified indicator.

However, **proper audience verification must occur at the AS or RS**. If RS policy mandates `aud` metadata for self-verification, return the appropriate audience so it can match. **Never allow an RS lacking `aud` to skip audience checks altogether.**

One design approach:

- The AS determines whether the token is valid **for the calling Orders RS**.
- If not, return `active:false` instead of returning all audiences.
- If yes, return the minimal `aud` used by the RS to verify the exact audience.
- Metadata of other RSs must not be exposed if unnecessary.

Avoid internal domain names or internal routes in responses when only a registered, protected stable resource identifier is needed.

## 17. `iat`, `nbf`, `exp`, and `jti` are behavior-linkable metadata

Time fields are used for security:

- `exp`: when the token expires.
- `nbf`: from what time the token may be used.
- `iat`: when the token was issued.
- `jti`: token identifier, potentially stable across requests.

Although not directly an email or full name, they can enable inferences:

- When the user just logged in or refreshed a token.
- Whether requests at two services originated from the same token.
- How long the token lives and what session type issued it.
- Temporal activity patterns when combined with access logs.

To protect privacy:

- If the RS needs `exp` to bound caching, return `exp`.
- If `iat` is unneeded, do not include it merely because it is available.
- If `jti` serves only AS internal auditing, it is not mandatory for RSs.
- If an RS needs a token identifier to enforce a policy, consider a per-RS token reference or internal fingerprint that does not expose raw credentials.
- Do not forward timestamps/`jti` to analytics without clear purpose and retention.

Never arbitrarily degrade timestamp precision if the RS must enforce exact time windows; balance privacy with authorization correctness.

## 18. Different responses for the same token: an RFC-permitted capability

A token **authorized for more than one resource** can receive different introspection responses depending on the calling RS's identity.

For example, token T is validly issued by AS for both Orders and Billing:

```text
T internal record:
  client_id = storefront-web
  subject_internal = person-42
  audience = [Orders, Billing]
  scope = [orders:read, billing:read]
  expires_at = 10:30
```

If Orders introspects T, the AS can return:

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

If Billing introspects the same T, the AS can return:

```json
{
  "active": true,
  "sub": "billing-sub-901a",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

**This is a design choice grounded in RFC 7662**, not a requirement that every system must pseudonymize. Required fields must be defined by the AS–RS profile.

If Analytics RS is not in the audience and not permitted to know about T:

```json
{"active":false}
```

**Do not return `active:true` to Analytics just because the token is unexpired**, hoping Analytics will notice the mismatched `aud`. The AS already knows the caller is unauthorized to introspect that specific token and must enforce its query boundary.

## 19. Metadata permission matrix per Resource Server

An illustrative policy:

| Field | Orders RS | Billing RS | Analytics RS |
| --- | --- | --- | --- |
| `active` | Yes | Yes | Yes if caller is permitted to query token |
| `scope` | Only relevant `orders:*` | Only relevant `billing:*` | No if unnecessary |
| `aud` | Orders ID | Billing ID | Only Analytics audience if valid |
| `sub` | Orders pseudonym | Billing pseudonym | No, unless approved use case |
| `client_id` | When client allowlist exists | When policy requires | Usually no |
| `exp` | Yes for time/cache | Yes for time/cache | If truly needed |
| `iat` | Not by default | Not by default | No |
| `username` | No | No | No |
| `jti` | Not by default | Not by default | No |
| `tenant_id` | If tenant isolation needed | If tenant isolation needed | If permitted and needed |
| `cnf` | If token is sender-constrained | If token is sender-constrained | If token is sender-constrained and caller is permitted |

The matrix must be implemented via **explicit policy**, never just a service name self-declared by the client in the request. The RS's identity must be proven using trusted credentials/mTLS/authorization.

**The `active` row in the table is not a blanket right for all tokens:** if the RS lacks permission to introspect a specific token, the response to an endpoint-authorized query remains `active:false`.

## 20. HTTP introspection example with caller identity

Per RFC 7662, the RS calls using HTTP POST form URL-encoded:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-RS-authentication-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token-T>&token_type_hint=access_token
```

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "sub": "orders-sub-68cf",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

**Having `Cache-Control: no-store` in the example reflects a configuration disallowing HTTP caches from storing the response.** RFC 7662 still allows an RS to **cache introspection by policy**, yet when the server sends `no-store`, HTTP-compliant caching layers must not store it as an ordinary cache. If the system intentionally uses a security cache, there must be a cache policy/contract consistent with HTTP directives, data partitioning, and guarantees against reusing responses across different RSs.

Key points:

- `token` in the form body is a raw bearer credential; strictly never put it in URL queries or body logs.
- `token_type_hint` is a **token type hint**, not authentication or metadata authorization. The AS must handle hints per RFC 7662 and never skip searching supported token types due to a wrong hint.
- The RS's `Authorization` header is the introspection caller credential, not the user token being queried.
- HTTPS/TLS and proper server certificate verification are mandatory for the channel.
- The AS does not automatically return PII just because the caller sent `Accept: application/json`.

## 21. AS request-handling principle: authentication first, policy second

A secure pipeline:

```mermaid
flowchart TD
    START[POST /introspect] --> A[Authenticate RS caller]
    A -->|Fail| E[401 endpoint authentication error]
    A -->|Pass| P[Authorize RS for introspection]
    P -->|Fail| D[Endpoint access denied theo policy]
    P -->|Pass| L[Lookup token + verify AS state]
    L --> V{Token valid AND usable for caller?}
    V -->|No| INACTIVE[200 active=false only]
    V -->|Yes| F[Filter metadata by RS/tenant/purpose]
    F --> ACTIVE[200 active=true + minimum claims]
```

**Never skip OAuth client authentication and simply read `token` from the body to return a profile.** Doing so turns the endpoint into a token-probing/data-harvesting tool.

**Never wait until the field-filtering step to decide whether the caller is allowed to know the token exists.** The condition "RS is authorized to introspect token T" must be evaluated before returning `active:true`.

A caller being authorized to **use the endpoint** yet unauthorized to **view a specific token** results in `active:false` per RFC. Meanwhile, a caller failing authentication gets an endpoint error (e.g., `401`). The branches in the diagram do not conflict because they belong to two different authorization scopes.

## 22. Policy projection model at the Authorization Server

A JavaScript **pseudocode** example:

```javascript
async function introspectForResourceServer(request, deps) {
  // 1. Xác thực RS bằng credential riêng; failure ở đây
  //    là lỗi caller auth, không phải token người dùng inactive.
  const caller = await deps.authenticateIntrospectionCaller(request);
  if (!caller) {
    return { status: 401, body: null };
  }

  if (!deps.callerCanUseIntrospectionEndpoint(caller)) {
    return { status: 403, body: null };
  }

  const rawToken = request.form?.token;
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    return { status: 400, body: { error: "invalid_request" } };
  }

  // 2. Tra opaque token trong store bằng HMAC lookup.
  const tokenRecord = await deps.loadTokenByLookup(
    deps.hmacTokenLookup(rawToken)
  );

  // 3. Caller được dùng endpoint, nhưng không được biết token này
  //    hoặc token không active -> chỉ tiết lộ active=false.
  if (
    !tokenRecord ||
    !deps.isTokenUsableNow(tokenRecord) ||
    !deps.isTokenAllowedForThisResource(tokenRecord, caller)
  ) {
    return { status: 200, body: { active: false } };
  }

  // 4. Đưa ra response TỐI THIỂU theo quyền field của RS.
  const policy = await deps.fieldPolicyFor(caller, tokenRecord);
  const body = {
    active: true,
    scope: deps.allowedScopeForCaller(tokenRecord, caller)
  };

  if (policy.includeAudience) {
    body.aud = [deps.audienceIdentifierFor(caller)];
  }

  if (policy.includeExpiration) {
    body.exp = tokenRecord.expiresAtUnixSeconds;
  }

  if (policy.includeIssuer) {
    body.iss = tokenRecord.issuer;
  }

  if (policy.includeSubject) {
    body.sub = await deps.subjectPseudonymFor(
      tokenRecord.subjectInternalId,
      caller.resourceServerId,
      caller.tenantId
    );
  }

  if (policy.includeClientId) {
    body.client_id = tokenRecord.oauthClientId;
  }

  // cnf chỉ nếu token sender-constrained và RS cần proof binding.
  if (policy.includeConfirmation && tokenRecord.confirmation) {
    body.cnf = deps.projectConfirmationForCaller(
      tokenRecord.confirmation,
      caller
    );
  }

  return { status: 200, body };
}
```

**This is pseudocode**, not a complete RFC implementation:

- Every `deps.*` function is a hypothetical abstraction, not a built-in OAuth API.
- `isTokenUsableNow` must check expiry, `nbf`, revocation, grant/client policy, and applicable conditions.
- `isTokenAllowedForThisResource` must validate issuer/tenant/audience/entitlement, not merely `client_id` or a self-declared `resourceId` string in the request.
- `allowedScopeForCaller` returns only scopes **actually granted** and relevant to the caller.
- If an RS needs a field for authorization yet the projection omits it, **the RS must reject the request**; never treat a missing field as permitted.
- If there is an endpoint authorization failure, never confuse it with `active:false` for a specific token.
- `cnf` is only a profile extension, not a required field in every RFC 7662 response.

Important: **The AS must verify caller and policy using authenticated data**, not a self-declared `X-Resource-Server: Orders` header.

## 23. How can a projection bug escalate privileges?

Suppose policy code reads:

```javascript
const filteredScopes = tokenScopes.filter(scope =>
  scope.startsWith(resourcePrefix)
);
```

If `resourcePrefix` comes from the RS request or is misconfigured with overlaps, filtering can produce wrong results. Example:

```text
Resource Orders allowed scope prefix = "orders:"
Request caller tự khai prefix = ""
=> Mọi scope đều startsWith("").
=> Response tiết lộ toàn bộ scope.
```

Sound design must:

- Derive resource identity from the RS's authenticated credential.
- Use explicit scope ID allowlists instead of arbitrary prefixes.
- If formal wildcards exist, define matchers/namespaces carefully.
- Ensure returned scopes are the intersection of **granted scopes** and **allowed scopes** for the caller.
- Test field-level authorization separately from token validity tests.

A faulty filter can cause **two issues**: exposing another RS's metadata and causing the RS to misread granted permissions. Therefore privacy projection is **part of authorization correctness**, not just cosmetic redaction.

## 24. How should a Resource Server handle missing metadata?

Data minimization does not mean the RS can skip authorization checks.

For example, Orders RS receives:

```json
{
  "active": true,
  "scope": "orders:read",
  "exp": 1893492900
}
```

If Orders policy **mandates** matching audience, yet the AS omits `aud` or has no AS-enforced per-RS audience binding in the introspection contract, the RS must **fail closed**. Never assume `active:true` on a token with unclear audience suffices for every API.

A solid contract specifies:

| Decision | Enforced by | Required metadata |
| --- | --- | --- |
| Token belongs to trusted issuer | AS and/or RS | `iss` or issuer bound via endpoint/config |
| Token has Orders audience | AS/RS per contract | `aud` or trusted AS per-RS policy enforcement |
| Token unexpired, unrevoked | AS | `active`; RS can also apply `exp` |
| Token has `orders:read` | RS | `scope` or permissions explicitly confirmed by AS |
| Token is sender-constrained | RS | `cnf` and trustworthy proof/certificate when needed |
| Caller has access to order 123 | Orders RS | `sub`/tenant/owner mapping and ACL |
| No unnecessary email/PII leaked | AS + RS | Only approved fields |

**Never "minimize" by stripping all claims while returning active true to every RS and trusting APIs to sort it out.** Privacy and security must be designed together.

## 25. Introspection caching: boosts performance but adds sensitive data

RFC 7662 allows RSs to cache introspection responses, trading off stale data after revocation. However, caching also introduces privacy concerns:

- Caches store `sub`, `scope`, `client_id`, and timestamps in multiple copies.
- Shared caches can let Orders' responses be read/reused by Billing.
- Overly broad cache keys can return tenant A metadata to tenant B.
- Cache snapshots/backups can retain identifiers past needed lifetimes.
- Incident response can miss metadata copies inside Redis/edge caches.
- Cache hit logs can indirectly track activity of the same token.

**Ask not only "what is the cache TTL?" but also "which cache holds whose metadata, for what decision is it used, who can read it, and when is the data deleted?"**

Sensitive RSs may choose not to cache introspection responses at all. If caching is needed, enforce access controls and TTLs aligned with both token security and data minimization.

## 26. Partitioning caches by caller, tenant, and issuer

A cache key based solely on the raw token or a global hash is insufficient:

```text
BAD cache key:
  HMAC(T) -> full introspection JSON for whoever asked first

Orders asks T:
  caches Orders projection.

Billing asks same T:
  cache hit returns Orders projection.

=> Lộ identity/scope sai RS, thậm chí sai authorization.
```

Keys should incorporate **authenticated authorization context**, for example:

```text
cache_partition_key =
  issuer_id
  + caller_resource_id
  + tenant_id
  + policy_version
  + HMAC(K_cache, raw_access_token)
```

`HMAC` replaces the raw token in the key, yet the cache key remains sensitive data needing access control. The HMAC key must be protected; avoid writing raw tokens into cache logs or metrics tools.

Notes:

- **Policy version** changes when field projection/permissions change, invalidating stale caches.
- **Audience context** must be enforced, not just concatenating self-declared strings into the key.
- **Issuer** must come from trusted config, not arbitrary client data.
- For caches shared by multiple RSs, isolate namespaces and read permissions; it is usually safer for each RS to maintain its own cache.
- Cache TTL must be ≤ `exp - now` if the AS supplies `exp`, and also bounded by revocation, tenant policy, and data sensitivity requirements.
- If active tokens can be revoked immediately, long TTLs widen the stale window.
- Inactive entries also follow different cache policies; never keep a result forever since a pending token may later reach `nbf` in some systems.

## 27. Cache TTL, revocation, and privacy retention

Suppose:

```text
10:00  Orders RS introspects T, active=true, sub=orders-sub-68cf.
10:01  AS revoke T.
10:02  Orders RS còn cache active=true.
10:05  Cache hết TTL và RS introspect lại, active=false.
```

Two impacts arise:

**Security:** The RS can continue accepting T within a window after revocation if cache policy allows.

**Privacy:** Old `sub` and metadata remain in cache until evicted/retention expires, or even longer if retained in backups/snapshots.

An illustrative TTL formula:

```text
ttl = max(0,
  min(configured_max_cache_ttl,
      token_expiry - now - safety_margin,
      privacy_max_retention_for_this_cache))
```

This is a **policy-illustrative formula**, not an RFC-mandated formula. Even with revocation events and cache invalidation, maintain a finite TTL to guard against lost events.

When the introspection profile switches to pairwise `sub` or stricter field filtering, old caches must be purged/migrated. **Never have the AS stop returning email while stale Redis entries still serve email to the RS.**

## 28. Logging and tracing: avoid turning metadata into a centralized dossier

Even when the AS projects properly, an RS might log the entire response:

```text
BAD:
  logger.info("introspection", introspectionResponse)

BAD:
  metric_labels = {
    user: introspectionResponse.sub,
    client: introspectionResponse.client_id,
    scopes: introspectionResponse.scope
  }
```

Consequences:

- Metadata gets copied into logs, SIEM, APM, and dashboards with many readers.
- Services sharing `sub` or `jti` can correlate behavior.
- Metrics suffer extremely high cardinality and long retention.
- Data restricted by the AS on the API call leaks through operational systems.
- Security incidents have to clean up far more copies of information.

Replace with minimal structured events:

```json
{
  "event": "introspection_authorization_decision",
  "resource_ref": "orders-api",
  "result": "accepted",
  "reason_category": "policy_pass",
  "cache_hit": false,
  "latency_ms": 18,
  "correlation_id": "req-41bd"
}
```

**Never log raw tokens, `Authorization` headers, `token` form bodies, or full `sub`/`scope`/`aud` by default.** If an investigation genuinely needs event correlation, use internal IDs or keyed HMAC fingerprints with tight bounds, specific read rights, and short retention.

## 29. Token enumeration and metadata oracles

If `/introspect` is unauthenticated or responses are overly verbose, an attacker can probe token strings to discover:

- Which tokens are active.
- Which tokens were revoked.
- Which user owns a token.
- Which app/RS a token belongs to.
- Which sensitive scopes a token carries.

RFC 7662 requires endpoint protection mechanisms and recommends minimizing information leaked from inactive tokens. Controls:

1. **Authenticate callers** and permit only authorized RSs to query.
2. **Authorize at token level:** RS cannot introspect tokens outside its permitted audience/resource/tenant.
3. **Minimize fields** for active tokens.
4. **Minimal `active:false`** for non-existent/inactive/out-of-scope tokens.
5. Rate limits, quotas, and scanning detection.
6. Never pass tokens in HTTP GET/query strings.
7. Do not use response timing/size/error descriptions as avoidable state-disclosure channels.
8. Never let public browsers/clients call the endpoint arbitrarily with just a raw access token.

Opaque tokens need high enough entropy to resist guessing, yet **entropy does not replace endpoint authentication and rate limiting**. An endpoint returning user profiles for any submitted token remains a risky design.

## 30. HTTP transport, POST, and network access rights

An introspection request contains a raw access token. The request itself is sensitive data.

Do:

- Use only HTTPS/TLS with proper trust/hostname validation.
- Use a POST `application/x-www-form-urlencoded` body per RFC 7662.
- Avoid GET `/introspect?token=T` since URLs easily enter logs, caches, analytics, or referrers.
- Prohibit logging form bodies and Authorization credentials.
- Restrict RS IPs/identities where feasible, without treating IP allowlists as the sole auth control.
- Never redirect raw-token POSTs to untrusted hosts.
- Protect ingress/service mesh, certificates/private keys, and secret rotation.
- Return JSON responses only to authorized callers; never configure public CORS for browsers to read introspection.

Request example **to avoid**:

```http
GET /oauth/introspect?token=<opaque-secret-T> HTTP/1.1
Host: auth.example.com
```

Better example:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-secret-T>
```

**POST does not automatically stop body logging.** Proxies, APMs, and debug middleware must be configured not to capture credentials. And HTTP 200 introspection does not prove a token is active: the RS must still read `active`.

## 31. Contextual introspection: adding IP/device can raise privacy risks

RFC 7662 allows extension parameters on introspection requests, such as info about the client's request to the RS. The AS might want the client's IP for risk scoring.

An extended request **not mandated by base RFC**:

```text
POST /introspect
  token = T
  client_ip = 203.0.113.19
  device_signal = "platform-X"
  resource_action = "orders:read"
```

The benefit may be risk-based policy. Yet the AS will receive **extensive information about user activity at the RS**, beyond what it knew at token issuance.

Risks:

- The AS accumulates chains of IPs, timestamps, and resources accessed by the user.
- IP addresses/devices can relate to location or identify users.
- The AS can infer detailed behavior if called on every request.
- Parameters self-declared by RS/client can be spoofed if trust boundaries are unclear.
- New data flows into logs, analytics, caches, or third-party anti-fraud systems.

**Send contextual attributes only with a specific security purpose, privacy review, retention limits, and AS–RS contract.** Never turn introspection into default user-activity tracking.

## 32. Introspection frequency itself is behavioral information

Even when responses contain only `active`, the AS can observe:

```text
09:01  Orders RS asks about token T.
09:02  Orders RS asks about token T.
09:04  Billing RS asks about token T.
09:05  Orders RS asks about token T.
```

If the AS keeps a stable token lookup key, it can infer **when** and **which RS** processed that token. This is a distinct privacy consideration from the fields returned in responses.

Balancing measures:

- Store introspection access logs only when needed for security/operations.
- Apply appropriate retention and access controls.
- Reduce logging of raw tokens or per-user granularity.
- If caching is allowed, consider reducing AS call frequency while respecting revocation limits.
- Monitor using aggregates/counters instead of building user timelines by default.
- Avoid sharing introspection access logs with unauthorized/unneeded parties.

**Caching to call the AS less can reduce AS observation of API frequency**, yet increases revocation lag and creates metadata copies at the RS. This is a real trade-off with no single absolute optimum.

## 33. Multi-tenant and partner RSs: stricter privacy boundaries

When multiple organizations/partners share one AS, linkability reduction and authorization are especially critical.

Example:

```text
Tenant A:
  Orders RS identity = orders-A
  User internal subject = person-42

Tenant B:
  Orders RS identity = orders-B
  User internal subject = person-42
```

Even if the same individual exists in both tenants, the AS should not automatically share the same `sub` if tenant separation is the goal. Pairwise pseudonyms need the **authenticated tenant ID** inside derivation scope.

Checks:

- Tenant A RSs cannot introspect tenant B tokens.
- Callers cannot self-select `tenant_id` in the form body to gain new rights.
- Partner scopes/audiences are filtered to exact resources.
- Responses omit global username/email/client list/health attributes when unnecessary.
- Caches and logs are partitioned by tenant and RS.
- Contracts and retention policies are clear for external partners.
- Pseudonym keys or mappings are never shared with RSs/partners.
- Credential revocation plans exist when a partner is compromised.

**A multi-tenant bug can be a privacy breach even when an attacker cannot bypass OAuth authorization to read business data.** Merely letting a partner see another tenant's `client_id`, `sub`, or scopes is already metadata exposure.

## 34. DPoP/mTLS confirmation metadata also needs minimization

Sender-constrained tokens can use confirmation metadata:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<thumbprint-of-client-public-key>"
  }
}
```

or mTLS-bound tokens:

```json
{
  "active": true,
  "scope": "payments:create",
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

This information is essential for the RS to **verify sender constraints**, not decorative data. **If the RS needs `cnf` to protect the token and the AS strips `cnf` for data minimization, the RS must fail closed**.

On the other hand, public key/certificate thumbprints can create **cross-request or device linkability** if used stably across multiple services. Never deliver `cnf` to callers that do not need or lack permission to verify that token. Never send the full client certificate or private key material in introspection when only a defined thumbprint is needed.

**DPoP proofs/HTTP signing do not make an opaque token automatically privacy-safe.** The AS still sees metadata and the RS must still govern response visibility.

## 35. Comparing introspection metadata with JWT access tokens

| Aspect | Opaque token + introspection | Claim-bearing JWT access token |
| --- | --- | --- |
| Who can initially read claims? | RS must call trusted AS/lookup | Anyone holding the JWT can read payload if unencrypted |
| Per-RS field control | AS can return different projections per RS | Claims sit inside token; hard to vary per RS without issuing separate tokens |
| Revocation state | AS can return inactive per fresh state | Offline RS verification does not see revocations without extra state |
| How often AS sees token usage | AS can see introspection calls and callers | RS can verify offline; AS sees fewer requests |
| Metadata copies at RS | Response caches/logs can retain info | JWT copies/caches/logs can also expose claims |
| Ability to revoke exposed claims | Can stop returning more, though cached/logged copies remain | Already-issued JWT containing claims cannot be clawed back from copies |
| Data minimization | Dynamic per-caller/policy field filtering | Requires issuing tokens with tight audience/claim sets upfront |

**Never conclude "opaque is always more private than JWT."** Opaque tokens hide claims from parties seeing only the token string, yet introspection metadata can leak via endpoints/caches. Conversely, a JWT issued with **minimal claims, specific audience, and short lifetime** can satisfy privacy requirements better than an overly verbose introspection system.

What matters is **designing disclosure and trust boundaries**, not merely the token format.

## 36. Privacy and audit traceability

Security operations sometimes need to know who issued a token, why it was revoked, or which grant it belongs to. That is a valid need in **internal audit channels**. However, an RS does not necessarily need all that information in introspection responses.

Separate two channels:

**RS runtime channel**

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

**Strictly authorized audit channel**

```json
{
  "event": "oauth_token_introspected",
  "internal_token_ref": "tok-issuer-907",
  "resource_ref": "orders-api",
  "reason_code": "accepted",
  "policy_version": 12,
  "correlation_id": "req-41bd",
  "occurred_at": "2030-01-01T10:00:00Z"
}
```

Audit records use internal IDs, **never raw tokens**. If an investigation requires accessing subject mappings, it can be done through a dedicated internal service with RBAC, approval, purpose/retention controls, and access auditing.

**Never use `introspection` as a debug endpoint dumping the entire AS token store.** Investigative needs must be served through protected channels without inflating data sent to every RS during normal operations.

## 37. Handling policy changes and data deletion/reduction requests

Suppose the AS used to return email in `username` to Orders, then changes policy:

```text
Before:
  active=true, username=alice@example.com

After:
  active=true, sub=orders-sub-68cf
  username omitted
```

The entire lifecycle must be addressed:

1. Change response projection at the AS.
2. Update the RS contract to use pseudonymous `sub` instead of email.
3. Migrate owner/tenant/ACL permissions previously keyed on email if needed.
4. Invalidate old introspection caches holding email.
5. Inspect logs/APM/analytics that stored email and apply retention/remediation.
6. Adjust audit/observability so the old field is no longer recorded.
7. Check whether downstream systems copied metadata.
8. Restrict access to subject mappings and keyrings.
9. Test field omission and compatibility against older client/RS versions.

You cannot "remove email from AS responses" and expect every RS copy to vanish automatically. Privacy policies must cover **copies, backups, logs, and vendor processors**, not just new API responses.

Laws and retention requirements vary across organizations/jurisdictions; verify against applicable data policies rather than assigning one universal legal period to all systems.

## 38. Incident response when introspection leaks metadata

Incident indicators:

- An RS introspects tokens belonging to another tenant/resource.
- A public HTTP endpoint returns `active:true` and `username` for arbitrary tokens.
- Logs/metrics contain full introspection responses.
- A global `sub` was shared with an unauthorized partner.
- Orders' cache returns scopes/subjects belonging to Billing.
- A caller credential leaked and can bulk-query tokens.

Playbook:

1. **Stop the leak:** disable/protect the endpoint, revoke compromised caller credentials, fix caller/token-level policies.
2. **Preserve controlled evidence:** request IDs, timestamps, affected token/tenant/RS scope, without copying raw tokens into ordinary tickets/chats.
3. **Identify exposed data:** which fields, how many RSs/callers, over what time window.
4. **Minimize:** strip excess fields, switch to pairwise `sub`, block cross-tenant queries.
5. **Purge caches:** flush per-RS namespaces/policy versions, check backups and log retention.
6. **Assess credential impact:** if raw access/refresh tokens also leaked, revoke appropriate tokens/grants/families.
7. **Verify security continuity:** RS still enforces audience/scope/ACL and does not fail open after projection changes.
8. **Notify/investigate:** follow internal procedures and applicable legal obligations.
9. **Regression tests:** endpoint auth, field minimization, inactive responses, and cache isolation.
10. **Monitor:** anomalies in query volume, metadata access, and denied introspection.

**Metadata leaks and bearer-token leaks are two potentially overlapping incident types.** If only `sub`/`scope` leaked, do not assume attackers already possess access tokens. If raw tokens leaked, do not just remove `username` and consider the incident closed.

## 39. Realistic scenario: Orders, Billing, and partner Analytics

Suppose the AS serves a customer using Orders and Billing, while Analytics belongs to an external partner.

```text
Issuer:  https://auth.example.com
Tenant:  tenant-A

RS Orders:
  audience = https://api.example.com/orders
  scope    = orders:read
  policy   = cần subject pseudonym để kiểm owner

RS Billing:
  audience = https://api.example.com/billing
  scope    = billing:read
  policy   = cần subject pseudonym riêng để kiểm invoice owner

RS Analytics:
  audience = https://api.partner.example/analytics
  scope    = analytics:write
  policy   = chỉ cần biết token allowed; không cần identity người dùng
```

### Step A — Client calls Orders

The Client sends token T1 to Orders. Orders introspects using Orders RS's dedicated credential.

The AS verifies T1 is valid for Orders and returns:

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Orders verifies `orders:read`, audience, and ownership of `order-123`. No email or Billing/Analytics lists appear in the response.

### Step B — Billing queries a token outside its audience

Billing attempts to introspect T1, yet T1 **is meant only for Orders**. Billing RS calls the endpoint with valid credentials; the AS still withholds token T1 from Billing.

```json
{"active":false}
```

Do not return `"reason":"audience_is_orders"` because that discloses the token belongs to Orders.

### Step C — Valid token T2 for Billing

When the client presents token T2 meant for Billing, the AS returns separate metadata:

```json
{
  "active": true,
  "sub": "billing-sub-901a",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "exp": 1893492900
}
```

Billing uses that pseudonym to verify invoice ownership. It cannot link it to `orders-sub-68cf` without an authorized mapping.

### Step D — Analytics is valid yet needs no subject

For a token T3 genuinely issued for Analytics, the AS can return:

```json
{
  "active": true,
  "scope": "analytics:write",
  "aud": ["https://api.partner.example/analytics"],
  "exp": 1893492900
}
```

**No `sub`, `username`, `client_id`, or Orders/Billing scopes** if Analytics does not need them. The partner receives enough data to verify the token, without automatically gaining the ability to build personal profiles.

If Analytics genuinely needs real user identity for an approved use case, a separate contract/authorization/minimal-data flow is needed; never add email into introspection as a shortcut.

### Step E — Privacy and validity assessment

| Test | Expected result |
| --- | --- |
| Orders queries T1 | Only necessary Orders metadata |
| Billing queries Orders-only T1 | `active:false` |
| Billing queries T2 | Only necessary Billing metadata |
| Analytics queries T3 | No unnecessary subject/PII returned |
| Analytics queries T1 | `active:false` |
| Same subject at Orders/Billing | Distinct `sub` per RS/tenant policy |
| T1 is revoked | AS returns inactive per policy; RS cache invalidated/TTL |
| Orders lacks required scope | RS rejects; never assume active implies sufficient rights |

## 40. Introspection privacy test matrix

| Test case | Expected result |
| --- | --- |
| Unauthenticated RS calls endpoint | HTTP `401` or appropriate endpoint error, no token metadata returned |
| Wrong RS credentials | HTTP `401`, never confused with inactive token |
| Valid RS credentials not authorized for endpoint | Endpoint permission denied per policy |
| Authorized RS, non-existent token | `200 {"active":false}` |
| Authorized RS, revoked token | `200 {"active":false}` |
| Authorized RS, expired token | `200 {"active":false}` |
| Authorized RS, token belongs to another RS | `200 {"active":false}` |
| Inactive response includes `sub`, `reason`, `revoked_at` | Test detects improper disclosure; strip fields |
| Active Orders token | Response contains only fields needed for Orders |
| Active Billing token | Response contains only fields needed for Billing |
| Multi-audience token introspected by two valid RSs | Projections differ per RS |
| RS self-sends `resource_server_id=Admin` | AS ignores untrusted value |
| RS sends tenant A while credentials belong to tenant B | Cannot bypass tenant policy |
| `scope` includes Health permissions while Orders needs only Orders | Health scope not exposed |
| `aud` lists unrelated Risk Engine | Not disclosed if contract does not require |
| `username` is email while RS does not need it | Omitted |
| `client_id` unnecessary for RS | Omitted |
| `jti` unnecessary for RS | Omitted |
| Pairwise `sub` for same user across different RSs | Not equal |
| Pairwise `sub` for two users at same RS | No collision by design |
| HMAC pseudonym missing tenant/resource context | Test detects correlation capability |
| HMAC key rotation | Owner mappings/ACLs migrated safely |
| Opaque token looked up via AS | Raw token not leaked into logs/metrics |
| Introspection request via HTTP GET query | Blocked by deployment policy |
| Body logging in proxy/APM | Raw token not recorded |
| Response logging at RS | `sub`/scope not logged indiscriminately |
| Cache keyed only by raw token | Test detects cross-RS metadata reuse |
| Cache partitioned by RS/tenant/issuer/policy | No response mix-up |
| Cache TTL exceeds `exp` | Prevented |
| Cache stays active after revocation | Window measured per SLA, appropriate invalidation/TTL |
| Projection drops fields while old cache not purged | Regression detects stale metadata |
| Introspection timeout | RS fails closed; never fabricates `active:true` |
| Response `active:true` lacks audience contract | RS rejects per policy |
| RS requires `cnf` yet AS omits it | RS fails closed, never drops sender binding |
| Extension sends IP/device data | Verify authorization, purpose, and retention |
| Same token introspected at high QPS | Rate limiting, detection, and privacy logging |
| Partner Analytics receives valid token | Minimal claims only, no PII leakage |
| Partner loses introspection credentials | Revoke/rotate caller credentials, limit blast radius |
| Raw token leaked alongside metadata | Handle separate revocation/incident workflow |
| Metadata leaked without raw token leakage | Assess privacy impact; do not assume token compromise without basis |

Tests should include at least **two RS identities, two tenants, multi-audience tokens, out-of-audience tokens, revoked tokens, and a real cache**. Unit tests asserting only one JSON object with `active:true` miss most privacy risks.

## 41. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Every RS receives the raw token record | Leaks PII, scopes, and topology | Per-RS field-level projection |
| Every `sub` is a global user ID | Enables cross-service data joining | Per-RS/tenant pseudonyms when appropriate |
| Returning `username=email` by default | Unnecessarily exposes direct identifier | Omit or use dedicated profile API |
| Endpoint does not authenticate callers | Enables token scanning/metadata lookup | Introspection caller authn/authz |
| Wrong caller auth returns `active:false` | Masks RS credential failures, wrong semantics | HTTP `401` or endpoint error |
| Token for another RS returns `active:true` | Leaks token existence/metadata | `active:false` for out-of-scope authorized queries |
| Inactive response includes `reason`/`sub` | Exposes internal state | Only `active:false` |
| Caller self-sends RS/tenant name to pick projection | Can retrieve another RS's metadata | Bind policy to authenticated caller |
| Uncontrolled prefix-based scope filtering | Can leak scopes or escalate privileges | Explicit allowlists and permission intersections |
| Drop `aud`/`scope` while RS still lets traffic through | Privacy traded for authorization bugs | Clear contracts, fail closed if missing |
| Cache keyed solely by token string | Metadata mixes across RSs/tenants | Partition cache by caller/issuer/tenant |
| Put raw token into cache keys/logs | Exposes bearer credential | HMAC fingerprint + key protection |
| Indefinite caching | Slow revocation and prolonged data retention | TTL, invalidation, and retention |
| Log entire introspection JSON | Replicates PII across many systems | Minimal structured logging |
| Send IP/device on every request without review | AS can track users | Context minimization and purpose control |
| Assume opaque tokens automatically guarantee privacy | Metadata can leak via endpoints/caches | Govern fields and callers separately |
| Assume `active:true` replaces ACL checks | Enables unauthorized resource access | RS verifies owner/tenant/authorization |
| Assume pseudonymous identifiers are anonymous | Still linkable with RS data | Data minimization, access control, retention |
| Strip `cnf` just to shorten claims | Sender constraint can be bypassed | Return minimum binding data needed |
| AS changes projection without purging cache | RS still sees stale metadata | Policy version + cache invalidation |
| Use introspection as a user profile API | Conflates purposes, increases PII | Separate profile endpoint with clear permissions |

## 42. Secure implementation checklist

### Authorization Server

- [ ] Introspection endpoint is protected by TLS/HTTPS and caller authentication.
- [ ] Callers must be authorized both to call the endpoint and to introspect the specific token.
- [ ] Tokens outside the RS's audience/tenant/permissions return `active:false`.
- [ ] Inactive responses do not expose reasons/`sub`/`client_id`.
- [ ] Field-level policies exist per authenticated RS and purpose.
- [ ] `scope`/`aud` projection never fabricates new rights and never exposes other resources.
- [ ] `sub` uses service-specific pseudonyms when anti-correlation is needed.
- [ ] Never return `username`/email/PII if the RS does not need them.
- [ ] Return `client_id`, `jti`, `iat`, and tenant fields only with a clear purpose.
- [ ] If the token is bound, `cnf` is returned accurately to RSs needing verification.
- [ ] Rate limits, audits, and token-enumeration detection are in place.
- [ ] Raw tokens and full introspection responses are never logged.
- [ ] Policy versioning and rollout processes exist for projection changes.

### Resource Server

- [ ] Send introspection only over trusted AS channels using the RS's own credentials.
- [ ] Check `active` is a true boolean; never treat HTTP `200` as an active token.
- [ ] If required audience/scope/binding is missing, fail closed.
- [ ] Check expiry, issuer, token type, scope, owner/tenant/ACL per contract.
- [ ] Never forward raw introspection responses to browsers/partners/downstream services.
- [ ] Never use introspection as an email/user-profile lookup API.
- [ ] Cache minimal metadata, partitioned by RS, issuer, tenant, and policy.
- [ ] Cache TTL is bounded by `exp` and revocation/privacy policies.
- [ ] Logs/metrics omit raw tokens, `sub`, and full scopes by default.
- [ ] Tests cover out-of-scope tokens and invalid introspection credentials.

### Operations/Privacy

- [ ] Inventory of fields and purposes exists for each RS.
- [ ] Secure pseudonymous identifier mappings and key lifecycles exist.
- [ ] Retention policies exist for caches, logs, audits, and backups holding metadata.
- [ ] Extensions sending IP/device/context are separately assessed.
- [ ] Multi-tenant/partner access is authorized and namespace-isolated.
- [ ] Incident response distinguishes metadata leaks from token leaks.
- [ ] When reducing response fields, purge caches/address stale copies.
- [ ] End-to-end testing covers field privacy, replay/caching, revocation, and caller auth.

## 43. Self-check questions

**1. What is introspection metadata?**  
Information returned by the AS to an authorized caller about token status/authorization context via RFC 7662.

**2. Which field is REQUIRED in an RFC 7662 response?**  
`active`; fields such as `sub`, `scope`, `client_id`, `username`, `aud`, and `exp` are OPTIONAL.

**3. Do opaque tokens guarantee the AS will not leak metadata?**  
No. Opaque tokens hide data from people seeing only the string, yet introspection can still disclose metadata.

**4. Why can `username` in introspection be a risk?**  
It may be an email or direct identifier even when the RS needs only a pseudonymous owner ID.

**5. If an RS lacks permission to introspect a specific token T, what does the AS return?**  
For a caller authorized to invoke the endpoint, RFC 7662 requires `{"active":false}`.

**6. If the RS's introspection credentials are wrong, should the response be `active:false`?**  
No. That is an endpoint caller authentication/authorization error, such as HTTP `401`.

**7. Why should `reason=revoked_by_user` not be returned in an inactive response?**  
It exposes internal state and can aid token enumeration.

**8. Is `client_id` in the response the RS that called introspection?**  
No. It is the OAuth client issued/requesting the token, not automatically the calling RS.

**9. Does RFC 7662 allow the AS to return different responses per RS?**  
Yes. The AS can reduce disclosed scopes and metadata per protected resource.

**10. What does a pairwise `sub` help with?**  
Reduces the ability of different RSs to join the same user's data using a global identifier.

**11. Does a pairwise `sub` make data completely anonymous?**  
No. The AS can map back to the user, and the RS can tie the pseudonym to business data.

**12. Why is `scope` privacy-sensitive metadata?**  
It can reveal business functions, services, and privileges granted to the user beyond the RS's needs.

**13. If the AS omits `aud` while the RS needs an audience check, what does the RS do?**  
Fail closed or rely on a contract where the AS enforces audience per caller; never skip audience verification.

**14. What is wrong with caching introspection solely by raw token?**  
Projections can mix across RSs/tenants, leaking metadata and causing authorization bugs.

**15. Why must caches be purged when the AS stops returning email?**  
Caches can continue holding/exposing old responses even after the AS reduces fields.

**16. Should the RS send the user's IP/device to the AS on every introspection?**  
Not by default. Only with a justified use case, trust boundary, purpose/retention, and privacy assessment.

**17. Do DPoP or mTLS eliminate the need for privacy filtering?**  
No. Sender constraints curb bearer token replay, yet introspection metadata must still be minimized per caller.

**18. Why is `active:true` insufficient to permit reading an order?**  
The RS must also verify scope, audience, owner/tenant, and the order's ACL.

**19. What can introspection frequency reveal even when responses are minimal?**  
The AS can infer which RS used the token and when.

**20. If the raw token did not leak, yet the full response containing email/sub/scope was logged, is it a security incident?**  
It can be a **metadata privacy incident**; assess data scope, readers, and retention rather than assuming the raw token itself leaked.

## 44. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): primary source; Section 2.2 describes per-caller fields/responses, Section 4 covers endpoint/cache protection, Section 5 covers Privacy Considerations and service-specific subject identifiers.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, access token, grant, client authentication, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer tokens and credential protection requirements over HTTP.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation and its impact on introspection state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): best practices for protecting access/refresh tokens, sender constraints, scope/resource, and OAuth system risks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens, `cnf.jkt`, and proof binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS certificate binding and `cnf.x5t#S256`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): comparing claim exposure of JWT access tokens versus opaque/reference tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): `sub`, `aud`, `iss`, `jti`, and timestamp claims.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding unnecessary logging of PII/credentials and managing retention.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): implementing OAuth security, token handling, and audience/scope.

> **Remember:** **Introspection metadata is a data-exposure surface, not merely an `active` check.** RFC 7662 lets the AS return different metadata per RS; `active` is the required field, while others must be selected by **caller purpose and permission**. An RS not allowed to view a specific token must receive `active:false` following an authorized query; wrong introspection credentials are a separate endpoint error. **Reduce linkability with per-RS/tenant pseudonymous `sub`, filter `scope`/`aud`, omit `username` and unneeded claims, verify audience and owner/ACL, partition caches properly by caller/issuer/tenant, and restrict logs/retention.** Opaque tokens help by hiding claims inside the string, yet only an **end-to-end disclosure policy across AS–RS–cache–logs** truly protects privacy.
