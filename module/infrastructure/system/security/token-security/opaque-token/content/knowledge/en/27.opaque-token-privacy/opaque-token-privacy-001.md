# Identifying Data in Tokens

## 1. Why can a token become identifying data?

A client application calls an API with an **opaque access token**:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_8mZ2
Accept: application/json
```

Looking at the string `otk_example_8mZ2`, an observer does not immediately know the account owner's name, email, or phone number. However, that **does not mean the token is unrelated to identity or carries no privacy risk**. The Authorization Server (AS) can map that string to a **subject**, Client, tenant, grant, scope, audience, and usage history. The Resource Server (RS) can receive corresponding metadata via **OAuth 2.0 Token Introspection (RFC 7662)**.

If a token appears in logs for many days, someone with log read access can **correlate actions** even without knowing the real name. If the introspection response returns email, phone number, username, and permission groups, an RS that does not need those attributes may inadvertently receive and store an unnecessary amount of personal data.

In the **Privacy** chapter, the lesson **"Identifying Data in Tokens"** in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module aims to understand how to design secure **opaque access tokens**, how they differ from **JWTs**, and how an RS verifies tokens using introspection while still limiting the collection, disclosure, correlation, and retention of identifying data. Decisions regarding **scope, audience, expiration, revocation, caching, and fault tolerance** all affect privacy.

> **Principle:** An opaque token is a **credential representation**, not automatically an anonymization mechanism. Reduce identifying data starting from the **token value**, **token store**, **introspection response**, **cache**, **audit**, and **business APIs**. Each party should only see the data truly needed for the decision it is permitted to make.

## 2. Types of data to distinguish

| Data type | Examples | Risk |
| --- | --- | --- |
| **Direct identifiers** | Email, phone number, full name, government ID number | Easy personal identification; exposed if token/metadata leaks |
| **Indirect identifiers** | `sub`, internal ID, tenant ID, device ID | Can be linked to a specific person through other systems |
| **Secret credentials** | Raw access token, refresh token, authorization code | Can be used to access resources or obtain new credentials |
| **Authorization metadata** | `scope`, `aud`, role, permission | Reveals permission structure, roles, services, or processing purpose |
| **Behavioral data** | Access time/route, Client, IP, token fingerprint | Tracking and correlating activity over time |
| **Security data** | `auth_time`, `amr`, revocation events, risk score | Reveals authentication state or security investigations |
| **System secrets** | Client secret, private key, HMAC key | If leaked, attackers can impersonate parties or expand attacks |

**Personal data is not just names and emails**. A pseudonymous identifier can still be data relating to a person who can be identified through additional information. Leaving names out of a token **does not turn all related traces into strictly anonymous data**.

In particular, **a raw bearer token is both sensitive data and a usable credential**. You cannot simply apply a "mask PII" rule and allow logging the raw `Authorization` header.

## 3. Three key questions for privacy design

Before choosing a token format, answer:

1. **Who can see the data?** Client, browser, mobile SDK, reverse proxy, RS, AS, log platform, SIEM, data processors, operators?
2. **What data do they actually need?** An RS reading orders needs to know whether a principal has permission for a specific order, not necessarily date of birth or phone number.
3. **For how long and across which places can the data be correlated?** A stable `sub` across ten RSs, combined with IP/timestamp, can build an activity profile broader than the original goal.

A privacy assessment should examine both **the token itself** and **every surface that can map a token to an identity**. Merely moving PII from a JWT into an introspection database while still letting all RSs read all the information **does not achieve data minimization**.

## 4. How opaque tokens differ from JWTs in exposing identifying data

Two commonly used access token formats:

| Criterion | **Opaque access token** | **JWS-format JWT access token** |
| --- | --- | --- |
| Token value | Usually a random reference string with no public structure | Structured header/payload/signature |
| Client/RS reading claims from token | Should not infer claims by parsing the value | Can read header/payload after Base64URL decoding |
| Claims exposed to anyone holding a copy of the token | Not displayed by default, **if the token is designed without embedded data** | JWS claims are **not encrypted** just because they are signed |
| Validity verification | Usually via AS introspection or another verification contract | RS usually verifies signature and claims locally |
| Revocation before `exp` | AS can return `active:false` if RS checks fresh state | Needs state/denylist or equivalent mechanism to block early |
| Primary privacy risk | Token–identity mapping, introspection, logs/cache | Claims exposed from token, token copy, logs, overly broad claims |
| Privacy by default | **Not automatic** | **Not automatic** |

Example of a **signed but unencrypted** JWT access token payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "https://orders-api.example.test",
  "scope": "orders.read",
  "email": "user@example.test",
  "exp": 1893456000
}
```

Anyone with a copy of a JWS token can **read the claims without knowing the signing key**, because Base64URL is **encoding, not encryption**. The signature helps verify **integrity and issuer authenticity** when performed properly by the verifier, but **does not keep the payload confidential**.

**JWE** can encrypt JWT contents under an appropriate profile; therefore one must not say "all JWTs are readable." Conversely, an opaque token designed as `user-123|tenant-17|secret` or `Base64(email:random)` still **leaks identifiers** even when called "opaque."

**Important:** The JWT format does not decide access rights. The RS must still validate the signature, issuer, audience, expiration, scope, and business authorization; never trust an unverified JSON payload.

## 5. An opaque token should be an unpredictable reference string, not a miniature user record

An ideal opaque access token for protecting identifiers is an **unpredictable string** that does not reveal name, email, subject, tenant, scope, or expiration from inspecting its structure.

```text
Không nên:
  "user@example.test|orders.read|2030-01-01|secret"
  "tenant-17:user-123:session-456"
  BASE64("user@example.test|random")

Tốt hơn về mặt nguyên tắc:
  CSPRNG -> giá trị tham chiếu ngẫu nhiên đủ entropy
  AS lưu trạng thái và metadata ở phía server
  RS tra hiệu lực qua introspection tin cậy
```

**Do not confuse "unreadable" with "encrypted."** A string is only opaque to external parties if the design has no parts that can be decoded or reverse-engineered into identifiers. Token classification prefixes such as format versions may be used per policy, but **readable user IDs, emails, phone numbers, or tenant IDs** should not be put into the prefix.

If fast token lookup is needed, the AS can use an **HMAC/digest of the token for lookup** instead of attaching user identifiers directly to the token string.

## 6. Data exposure surfaces in the opaque token lifecycle

```mermaid
flowchart LR
    C[OAuth Client] -->|Token request| A[Authorization Server]
    A -->|Opaque access token| C
    C -->|Authorization header| R[Resource Server]
    R -->|Authenticated introspection| A
    A -->|Token / grant lookup| D[(State store)]
    A -->|Minimal metadata| R
    C -. Debug/error/log leak .-> L[Log / APM / SIEM]
    R -. Request log / cache .-> L
    A -. Audit / operational telemetry .-> L
    R --> P[Business data / object authorization]
```

**A token string without email** solves only **one** leak path. Other leak sources:

- Raw token in **Client storage** or crash reports.
- `Authorization` header logged by reverse proxies, API gateways, APM.
- AS token store mapping tokens to `sub`/Client/grant.
- Introspection responses containing unnecessary metadata.
- RS caching entire responses with excessive PII and unbounded TTL.
- SIEM and audit logs keeping token fingerprints alongside route, IP, and timestamp for a long time.
- Business APIs relying on `sub` to return data and potentially storing user profile links.

Every one of these paths must be evaluated by **role, purpose of use, and retention duration**.

## 7. Identifying fields that may appear in RFC 7662 introspection

Under **OAuth 2.0 Token Introspection (RFC 7662)**, a successful response has **`active` as the required field**. Other metadata fields are **optional per the standard** and may be separately required by the AS–RS contract:

| Field | Common meaning | Privacy assessment |
| --- | --- | --- |
| `active` | Whether the token is active in the AS/caller context | Not a direct identifier, but reveals credential state |
| `sub` | Subject bound to the token | Pseudonymous identifier; can be linked to real identity |
| `username` | Human-readable identifier for the resource owner | May be email/account name; avoid if unnecessary |
| `client_id` | OAuth Client to which the token was issued | Reveals involved Client/app; may support authorization |
| `scope` | Granted permissions/scopes | May reveal sensitive roles or functions |
| `aud` | Intended token recipient | Reveals granted API/resource |
| `iss` | Token issuer | Exposes trust domain; needed for validation when required by contract |
| `exp` | Expiration time | Security metadata, supports TTL |
| `iat` | Issuance time | Can correlate with activity timing |
| `nbf` | Time when token becomes usable | Can support time-based policies |
| `jti` | Token identifier when provided by profile | Can act as a request/token correlation ID |
| `token_type` | Token type per metadata | Needed to prevent token type confusion when applicable |

**There is no RFC 7662 requirement to return `email`, `phone_number`, `birthdate`, or address**. If an application profile chooses to provide these extension fields, that is a **design decision** requiring assessment of data, authorization, purpose, and retention.

**`sub` and `username` are not synonyms.** `sub` is typically a subject ID within the issuer's namespace; `username` can be more human-readable and identifiable. Do not treat `sub` as an email, nor treat `username` as a safe identifier to share with every RS.

## 8. Introspection is not a "fetch full user profile" endpoint

An RS handling `GET /orders/42` may only need:

- Token `active:true`.
- Issuer and audience matching the contract.
- Scope `orders.read`.
- A properly namespaced subject reference to apply object authorization.
- An appropriate `exp` lifetime or TTL mechanism.

It **does not necessarily need** `email`, `address`, `date_of_birth`, phone number, or the full list of user groups.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authorized-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_access&token_type_hint=access_token
```

A data-minimized response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-ref-8b27",
  "exp": 1893456000
}
```

If `orders-api` does not use `username` or email, **the AS should not return them just for debugging convenience**. Returned metadata should adhere to the contract, **not automatically expose all data available in the user store**.

The example is an illustrative design: `orders-user-ref-8b27` is a hypothetical application identifier, **not an OAuth-mandated `sub` format**.

## 9. Why can `sub` cause activity correlation?

Suppose the AS issues two access tokens for the same user:

```text
Token T1 -> orders-api
  sub = user-global-123

Token T2 -> billing-api
  sub = user-global-123
```

If two RSs share logs or send telemetry to a third party, that party can link **order-reading** activity with **billing** activity via the same `sub` — even without knowing the real name. If another store has a `user-global-123 → email` table, joining the data can reveal the identity.

**Stable identifiers help systems function, but also create correlation capability.** Ask:

- Do two RSs truly need to know this is **the same person**?
- Is a **per-RS subject reference** needed?
- When is cross-service linking needed, and who is authorized to perform it?
- Can different data-processing organizations see the same ID?

Avoid using `email` as `sub` because email can change, is easily identifiable, and creates broad linkage. A random ID that does not reveal email is usually better, but **if it is stable across the entire system, it remains linkable**.

## 10. Per-audience subject: reducing linkability

An architecture can use a **per-Resource-Server pseudonymous subject**:

```text
AS user_internal_id = 8fd5... (chỉ AS biết)

orders-api:
  sub = orders-user-p89a

billing-api:
  sub = billing-user-k42z

AS có mapping được bảo vệ:
  user_internal_id -> orders-sub
  user_internal_id -> billing-sub
```

Benefit: if someone only has logs from one RS, the reader **cannot easily link** activity with another RS via an identical `sub`. However, note:

1. **This is a profile/architectural decision**, not an automatic feature of every OAuth AS.
2. The AS must maintain reliable mappings for **object authorization**, revocation, incident response, and account lifecycle.
3. Do not randomly change the subject on every request if an RS needs a **stable identifier within its own scope**.
4. If multiple RSs belong to the same **privacy sector** and need to share identity, one pseudonym can be used within the approved sector scope.
5. Different pseudonyms **do not guarantee absolute unlinkability**: IP, timing, Client, behavior, and business data can still allow linking.

In **OpenID Connect**, the **pairwise subject identifier** concept is defined for OIDC relying parties/sector identifiers. You can learn the **correlation-reduction** principle from it, but do not assume OAuth 2.0 opaque introspection automatically applies pairwise `sub` to every RS.

## 11. OAuth access tokens differ from OpenID Connect ID tokens

A common architectural mistake: using an **ID token** as an **API access token**, or stuffing user profile claims into an access token just because the Client wants to display UI elements.

| Artifact | Primary recipient | Purpose | Privacy notes |
| --- | --- | --- | --- |
| **OAuth access token** | Resource Server | Resource access authorization | Provide only information needed for authorization at RS |
| **OpenID Connect ID token** | OpenID Connect Client/Relying Party | Conveys identity authentication event information per OIDC | Has `sub` and profile claims; not a token for calling arbitrary APIs |
| **OIDC UserInfo response** | Client authorized to call the UserInfo Endpoint | Fetches user claims per scope/consent/policy | Explicit authorization and data minimization |
| **Refresh token** | Authorization Server | Issues new access tokens per grant | Do not use as a public identifier or send to RS |

If the UI needs a display name/email, the application should use an **explicitly authorized profile-retrieval flow** (such as OIDC UserInfo when applicable), instead of forcing RSs to receive email in every API access token.

**OIDC is an identity layer built on top of OAuth**, which does not mean every OAuth access token contains a user profile. A `client_credentials` flow may **not represent an end user at all**.

## 12. Separating three identities: subject, Client, and Resource Server

An OAuth token can describe:

- **`sub`**: the subject associated with the token, depending on grant/profile.
- **`client_id`**: the Client issued the token.
- **`aud`**: the Resource Server or resource the token is intended for.

Example:

```json
{
  "active": true,
  "sub": "orders-user-p89a",
  "client_id": "orders-dashboard",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read"
}
```

**Do not infer `sub=client_id` or `client_id=user_id`.** User-bound access tokens can originate from multiple Clients; Client Credentials tokens may bind to the service principal itself or have no user subject depending on the profile.

When storing analytics, do not blindly model `Client -> one User`. A B2B Client may represent hundreds of users, while one user may use multiple Clients. Mixing these axes causes **misidentification, false correlation, and authorization bugs**.

## 13. Issuer and tenant create a namespace for identifiers

A `sub` is a value within an **issuer/trust domain context**. Example:

```text
Issuer A:
  iss = https://auth-a.example.test
  sub = user-123

Issuer B:
  iss = https://auth-b.example.test
  sub = user-123

Không suy ra đây là cùng một người.
```

For multi-tenant systems:

| Flawed design | Consequence |
| --- | --- |
| Keying users solely by `sub` | Mixes identities across issuers/tenants |
| Logging only `user_id` without issuer context | Falsely links events from independent sources |
| Caching introspection using only `sub` | May reuse metadata for another token/context |
| Using readable tenant ID directly as a token prefix | May expose organization, environment, or customer traits |
| Sharing a common pseudonym across tenants unnecessarily | Expands correlation capability |

Better: treat identity references by **issuer + tenant scope + subject pseudonym** based on the contract, and keep only the dimensions required. **Never use `sub` alone as cross-issuer authorization proof**.

## 14. Scope and audience can also reveal sensitive information

Even without `sub`, metadata can expose organizational activities:

```text
scope = "medical.records.read billing.refund hr.payroll.read"
aud   = "https://internal-payroll-api.example.test"
client_id = "employee-benefits-mobile"
```

The strings above **do not necessarily contain a person's name**, but can reveal sensitive APIs, workflow types, granted privileges, or partner relationships.

Reducing exposure:

1. **Audience restriction:** Issue tokens only for necessary resources; do not issue a token usable across all APIs if not needed.
2. **Minimum scope:** Grant only permissions matching the request, grant, and policy.
3. **Caller-scoped introspection:** An RS should only see metadata needed for that RS's authorization decisions.
4. **Do not expose an organization-wide permission list** in a token used solely to read orders.
5. **Enforce scope and audience genuinely at the RS**; do not skip authorization just to hide metadata.

**Privacy and authorization support each other**: fewer scopes/audiences generally reduce both abused access rights and exposed metadata.

## 15. Per-Resource-Server introspection and metadata viewing permissions

The AS must protect the **introspection endpoint** with caller authentication and authorization. Not every Client or RS that knows a token string should receive full metadata.

A minimal sharing approach:

| Authenticated caller at AS | Token targeted at | Metadata AS may disclose per policy |
| --- | --- | --- |
| `orders-api` | Audience contains `orders-api` | `active`, `iss`, `aud`, `scope`, `exp`, orders-specific subject reference if needed |
| `billing-api` | Audience only `orders-api` | Do not expose unnecessary private info; may return `active:false` per policy |
| `profile-api` | Token issued for profile resource | Only claims approved for the profile operation |
| Client unauthorized to introspect | Any | Reject caller, do not provide a metadata oracle |
| Security analytics pipeline | Processed/redacted events | No automatic right to read raw tokens or user profiles |

RFC 7662 allows the AS to apply **introspection authorization** policies and disclose appropriate metadata. **It does not require every RS to receive the same response** or a full user profile. However, each RS must have a contract with enough information to **properly verify audience, scope, token type, and required permissions**.

### Avoiding a token enumeration oracle

If an unauthorized party can submit arbitrary tokens and receive the token owner's `username`/email when the token exists, introspection becomes an **identity lookup service**. Required controls:

- Authenticate and authorize callers.
- Rate limit, audit, and validate token types properly.
- Return minimal metadata; do not reveal why a token is inactive to callers that do not need to know.
- Do not put token values in GET URL paths, query parameters, or logs.

**`active:false` does not necessarily mean the token does not exist**: per AS policy, it can indicate the token is inactive or its status is not disclosed in the caller's context. Do not infer sensitive information from that result.

## 16. Opaque token verification flow with minimal metadata

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api Resource Server
    participant A as Authorization Server
    participant D as Token/grant state
    C->>R: GET /orders/42 + Bearer opaque T1
    R->>A: POST /introspect T1, RS được xác thực
    A->>D: Lookup token digest, grant, audience
    D-->>A: Token state + subject mapping nội bộ
    A->>A: Kiểm caller được xem metadata nào
    A-->>R: active, iss, aud, scope, exp, orders-specific sub
    R->>R: Validate issuer, audience, scope, expiry
    R->>R: Kiểm principal có quyền đơn hàng 42?
    R-->>C: API result hoặc từ chối
```

**In the diagram, the AS does not need to send email, phone number, address, or global internal subject**. When an RS needs extra information for an authorization decision, the system must design an **authorized data source**, rather than fetching a full profile from introspection by default.

For an invalid token, the AS can return:

```json
{
  "active": false
}
```

**Do not return `sub` or email alongside `active:false` to a caller that does not need to know**. The RS must reject the request and must not reuse previously cached `scope`/`sub` to grant access when the current authoritative state is inactive.

## 17. Minimum data by use case: there is no single template

| Use case | Fields typically sufficient per contract | Should not be returned by default |
| --- | --- | --- |
| User-bound order-reading API | `active`, `iss`, `aud`, `scope`, `exp`, orders-specific subject reference | Email, full name, phone number, login history |
| Service-to-service batch job | `active`, Client/service identity, `aud`, `scope`, `exp` | Non-existent end-user information |
| Payment management API | Above + sufficient principal reference/verification method | Full customer profile from AS |
| Technical token-verification-only API | `active`, audience, token type, expiry, and policy fields | `sub` if the route truly does not use it |
| OIDC UserInfo | Claims per endpoint's scope/consent/policy | Do not treat as universal permission for all RSs |
| Security incident investigation | Token fingerprint, issuer/Client/RS, necessary events | Raw tokens, full user profile, permanent data |

A token can be used across multiple endpoints within the **same RS**; the API needs a **consistent authorization contract**. If one endpoint needs email for a business purpose, it can retrieve it via a field-authorized identity API, rather than making every introspection response always contain email.

## 18. Do not turn tokens into a "PII transport channel" for coding convenience

An anti-pattern:

```text
AS phát token/metadata:
  email
  phone_number
  full_address
  birthdate
  customer_tier
  internal_staff_notes
  all_roles
  granted_scopes

RS lưu toàn bộ metadata vào session cache
RS gửi tiếp tất cả trường vào downstream service
```

Consequences:

- A compromised RS can expose **more data than its operational scope**.
- Metadata may become **stale** when a user changes email or profile details.
- The same information is replicated across multiple caches/logs/data lakes.
- Handling data deletion/correction requests becomes harder due to multiple copies.

Better design:

1. Token/introspection contains **minimal authorization evidence**.
2. Profile data is fetched from an **authoritative source** with business-level authorization.
3. Each service receives only **sufficient fields**, with a reasonably short retention period.
4. Profile access permissions and API usage permissions are **checked separately**.
5. Avoid creating a "shadow profile database" solely from replicated claims.

You do not always have to call the profile service on every request; minimal fields can be cached with appropriate authorization/TTL. The point is **purpose separation and data limitation**, not "every lookup must be online."

## 19. Generating random opaque tokens with sufficient entropy

**A token that reveals no identifiers can still be insecure if predictable.** For example, a token built from `user_id + timestamp` may not contain an email, yet lacks entropy, increasing token-guessing risk.

An illustrative option in Node.js:

```javascript
import { randomBytes } from "node:crypto";

function issueOpaqueReference() {
  // 32 bytes = 256 random bits nếu CSPRNG hoạt động đúng.
  // Base64url chỉ là cách biểu diễn an toàn cho token, không mã hóa dữ liệu.
  return randomBytes(32).toString("base64url");
}

const rawAccessToken = issueOpaqueReference();
// Chỉ trả rawAccessToken cho Client qua token endpoint được bảo vệ.
// KHÔNG log token, không đưa vào URL, không lưu vào analytics.
```

The AS must also enforce:

- **TLS** and rules ensuring responses do not cache credentials in unauthorized places.
- Token **binding** to Client, grant, audience, scope, and lifetime.
- State/lookup protecting integrity, expiry, and revocation.
- Token length limits, malformed input handling, and protection against token type confusion.
- Never allow random tokens from one environment to be accepted in another merely due to shared keys/stores.

**A PII-free token is one requirement; a high-entropy unpredictable token is a separate credential-security requirement.** Both are needed.

## 20. Hashing/HMACing tokens at rest: privacy and limitations

The AS can store a **lookup digest** instead of the raw opaque token:

```text
raw_token = CSPRNG()
lookup_digest = HMAC_SHA256(
  lookup_secret,
  domain_separation || raw_token
)

AS lưu:
  lookup_digest, client_id, subject_reference,
  scope, audience, expires_at, revoked_at, grant_id

Không lưu:
  raw_token ở database/log/backup nếu không cần thiết
```

Example:

```javascript
import { createHmac, randomBytes } from "node:crypto";

function issueAndDigestToken(lookupSecret) {
  const rawToken = randomBytes(32).toString("base64url");
  const lookupDigest = createHmac("sha256", lookupSecret)
    .update("oauth:opaque-access:v1:", "utf8")
    .update(rawToken, "ascii")
    .digest("hex");

  return {
    // rawToken chỉ được trả ở token issuance response qua HTTPS.
    rawToken,
    // lookupDigest dùng làm khóa tra nội bộ AS.
    lookupDigest
  };
}
```

**Do not equate HMAC with two-way encryption**: having only the digest and secret does not reconstruct the raw token in one direction. HMAC does not automatically protect **PII metadata** such as `subject_reference` if the database is read; access controls, encryption at rest where appropriate, and data minimization are still required.

**The HMAC lookup key must be protected** from unnecessary applications. When rotating keys, you cannot compute a new digest for an old token from the old digest alone without the raw token; a key-version strategy, reissue/revocation, or safe transition is required.

## 21. Audit fingerprints are still linkable data

Raw access tokens should not be logged, but during incident investigation you may need to know **whether two requests used the same credential**. A system can compute a **separate HMAC fingerprint for telemetry**, distinct from the AS lookup key:

```text
token_ref = HMAC(
  telemetry_key,
  "audit:v1" || issuer || tenant || token_type || raw_token
)
```

**Design conditions**:

- Use a domain-separated key managed in a secret manager.
- Compute the fingerprint only inside a trusted process, with token length/syntax validation.
- Restrict who can view/query fingerprints, processing purpose, and retention period.
- Do not put per-token fingerprints into **unbounded-cardinality metric labels**.
- If multiple RSs do not need to correlate each other's events, **separate fingerprints per RS/trust domain**.
- Do not expose fingerprints publicly in error responses or client-side analytics unnecessarily.

A long-lived fingerprint that is stable across all RSs can create a very strong **activity-tracking identifier**. That is why **pseudonymization reduces credential leakage, not all privacy risk**.

## 22. Logging, tracing, and APM: the easiest places to leak data

Sources that frequently log credentials or identifiers unintentionally:

| Surface | Common mistake | Control |
| --- | --- | --- |
| Reverse proxy access log | Logging the entire `Authorization` header | Redact header, logging allowlist, access control |
| Error logger | Logging request body/query containing tokens | Sanitize before logging, do not dump sensitive inputs |
| APM tracing | Auto-capturing headers/cookies | Disable secret capture, configure sampling/field allowlist |
| Browser analytics | Sending token/user ID as an event property | Do not send credentials, limit identity mapping |
| Mobile crash reports | Attaching full session/request state | Redact, keep only needed stack/signals |
| Support tickets | Copying `curl` commands with real tokens | Use fake tokens, provide request IDs |
| SQL/debug logs | Printing `token_digest` and subject mappings | Restrict metadata, IAM, retention |
| SIEM/export | Storing full introspection responses | Log decision/reason code, do not log full PII |

Example of a minimized event:

```json
{
  "event_id": "evt-314a",
  "time": "2030-05-01T10:00:00Z",
  "issuer_ref": "primary-issuer",
  "rs_ref": "orders-api",
  "client_ref": "orders-mobile",
  "token_ref": "hmac-fingerprint-internal-only",
  "route_template": "/orders/{id}",
  "decision": "authorized",
  "reason_code": "ACTIVE_SCOPE_AND_OBJECT_ALLOWED",
  "correlation_id": "req-c3d2"
}
```

Avoid logging full URLs like **`/orders/42?email=user@example.test`** if the system can record PII in paths/queries. Use **route templates** and aggregated data when sufficient.

## 23. Never send bearer tokens in URLs, Referer, or redirects

Bearer tokens in URLs are a major risk:

```http
GET /orders?access_token=otk_example_secret HTTP/1.1
Host: orders-api.example.test
```

They can enter browser history, reverse proxy logs, analytics, crash reports, or leak via **Referer** in some flows. Under **RFC 6750**, passing bearer tokens in URI queries is discouraged and should only be considered under restricted profile conditions; modern API design should prefer the **`Authorization` header over TLS**, along with log redaction.

In the **authorization code flow**, the `code` parameter appears in redirects by protocol design; it is a **different** type of credential from an access token and must be protected with **redirect URIs, PKCE, and single-use policies**. Never assume that because an access token is "opaque," OAuth-related codes/strings can be exposed in logs.

When an application needs to carry state to the browser, use properly designed **state/nonce** rather than stuffing tokens or emails into URLs arbitrarily. Do not use `state` as an unprotected user profile store.

## 24. Cookies, browser storage, and mobile storage

Opaque tokens can be stored in many places. Privacy/security decisions depend on Client type and architecture:

- **Browser JavaScript:** Tokens in `localStorage` can be read by origin scripts if XSS occurs; `sessionStorage` does not automatically prevent XSS either.
- **HttpOnly cookie/BFF:** Can reduce direct JS access to access tokens when the backend holds the tokens; still requires protection against CSRF, session fixation, cookie scope, SameSite/Secure, and backend storage security.
- **Native mobile:** Platform Keychain/Keystore or secure credential storage; do not log tokens into crash reports.
- **Server-side confidential Client:** Secret manager/encrypted store with least privilege, egress limits, and audit; do not leave tokens in source code or environment dumps.

There is no one-line answer saying "opaque tokens must always be stored in X." What matters is **who can read the raw token**, whether an attacker can use the token if it leaks, and whether **identifying metadata is replicated alongside the token**.

If a token is **DPoP/mTLS-bound**, a single leaked token copy can be harder to use, but **the private key, proof, browser origin, and introspection data must still be protected**.

## 25. Introspection caching: minimal metadata, TTL, and linkability

An RS can cache introspection responses to reduce latency and AS load. However, caching a response containing `sub`, email, scope, and audience across many RS instances creates **multiple copies of identifying data**.

Principles:

1. **Cache only fields needed for authorization**, not the entire JSON if unnecessary.
2. **Cache key** includes a secure token fingerprint and issuer/RS/tenant/trust context when they affect the result.
3. **Positive TTL** must be bounded by `exp` if present, revocation staleness budget, and clock policy.
4. **Cache is protected at rest/in transit**, with restricted read permissions and no dumping to logs.
5. **Do not extend TTL on AS timeout**; if verification fails after cache expiry, the RS must not grant access.
6. **Invalidation** upon token revocation/issuer suspension; avoid keeping old subject references unnecessarily.
7. **A positive cache hit does not bypass object-level authorization** on every request.

```text
positive_ttl = min(
  configured_max_positive_ttl,
  remaining_token_lifetime_if_known,
  allowed_revocation_staleness,
  privacy_retention_budget,
  other_security_limits
)

if positive_ttl <= 0:
  do_not_cache_positive()
```

**`exp` is optional in RFC 7662**, though an RS contract may require it. If `exp` is absent, the RS uses a conservative TTL policy agreed with the AS or **does not cache**; never treat Client-declared times as an authoritative source.

Short TTLs **reduce retention duration**, but do not replace deleting data from logs/backups per retention policies. It also depends on encryption, snapshots, replication, and observability systems.

## 26. How do revocation, expiration, and privacy relate?

When an access token is revoked:

- **AS** marks the token/grant inactive per policy.
- **RS** must stop accepting the token when introspection or state checks reflect the change, depending on cache TTL.
- **Client** should no longer use that token and may need to request new credentials via a valid flow.
- **Token records, caches, audits, and logs** may still retain data for investigation and retention compliance.

**Revocation does not automatically erase personal data everywhere.** It stops the token from being usable, while **identity records, audits, and backups** must have separate policies on access, retention, and deletion.

Conversely, when handling personal data deletion/correction requests, **do not blindly delete token state still needed for verification** without considering security, anti-replay, revocation, and authorization integrity requirements. Map all copies and seek to achieve both goals: **reduce unnecessary PII retention** and **maintain minimal required security state**.

### Do expired tokens still need records kept?

A **minimal tombstone/digest/metadata** may be kept within limits for audit, anti-replay, investigation, or compliance obligations, rather than keeping the full user profile. Specific durations are **organizational policy and applicable requirements**, not a single universal number mandated by RFC 7662.

## 27. DPoP/mTLS protects credentials but does not solve privacy on its own

**DPoP (RFC 9449)** binds a token to a public key thumbprint (`cnf.jkt`) and requires the Client to sign a proof for the current request. **mTLS certificate-bound tokens (RFC 8705)** bind a token to a Client certificate (typically via `cnf["x5t#S256"]`).

Benefit: if an attacker only obtains the **raw sender-bound token**, reuse can be blocked without the corresponding key/certificate.

Privacy limitations:

- RS/AS can still learn `sub`, Client, scope, and audience via introspection.
- Public key thumbprints and cert metadata can become **linking signals** if used stably over a broad scope.
- DPoP `jti`/`iat`/`htu` along with telemetry can reveal activity details if over-logged.
- If a Client is compromised for **both the token and the private key**, sender-binding cannot prevent all abuse.
- A DPoP proof does not mean encrypting introspection contents or user profiles.

Therefore **sender-constraining is an anti-credential-abuse layer**, while **data minimization, metadata disclosure policies, and retention** address privacy. Both are needed when the threat model demands them.

## 28. Scope/consent is not a license for unlimited collection

A Client granted the `orders.read` scope only has rights according to the **scope definition, audience, grant, and AS/RS policy**. One cannot infer:

- The RS may fetch email, phone number, or medical records from the AS if unnecessary.
- The log platform may store every `sub` and IP address indefinitely.
- A partner holding a token for RS A has the right to read metadata for RS B.
- Security analytics may repurpose user data for arbitrary non-security purposes.

**OAuth scope is an authorization tool**, and does not automatically replace all applicable legal bases, notices, consent, or data protection policies. Specific legal requirements depend on the system, jurisdiction, and data type; separate assessment is required, and one must avoid claiming that a scope means "consented for all purposes."

## 29. Permissions and object-level authorization should not rely on raw PII

To decide `GET /orders/42`, an RS usually does not need an email. A design:

```text
Introspection:
  active = true
  iss = configured issuer
  aud = orders-api
  scope = orders.read
  sub = orders-user-p89a

Business authorization:
  order 42 belongs_to = orders-user-p89a
  AND tenant policy allows access
```

If orders store a different internal user ID, the RS can use an **authorized mapping service** rather than passing emails through every microservice.

**Do not treat `sub` as completely harmless data**: it still relates to identity and must be processed according to purpose. However, using a **minimal subject reference** can reduce exposure compared to email/phone numbers and support accurate authorization.

**Object-level authorization remains mandatory**: `active:true` and `orders.read` do not automatically permit reading **every** order of every tenant. A privacy breach can arise from object-level access bugs even when tokens contain no PII.

## 30. AS design: authorizing introspection metadata per caller

JavaScript pseudocode illustrating how the **AS** discloses only contract metadata to an authenticated RS. The example does not replace a full RFC 7662 implementation.

```javascript
async function buildIntrospectionResponse(rawToken, caller, deps) {
  const rs = await deps.authenticateAndAuthorizeIntrospectionCaller(caller);
  if (!rs) {
    throw new Error("unauthorized_introspection_caller");
  }

  // Lookup trong kho state bằng digest/HMAC, không phải parse opaque token.
  const token = await deps.lookupOpaqueToken(rawToken);
  if (!token || !(await deps.isEffectivelyActive(token))) {
    return { active: false };
  }

  // AS có thể quyết định không tiết lộ token state cho RS này,
  // kể cả khi token đang hoạt động cho một audience khác.
  if (!deps.isIntrospectionVisibleToResourceServer(token, rs)) {
    return { active: false };
  }

  const response = {
    active: true,
    iss: token.issuer,
    aud: deps.allowedAudienceMetadata(token, rs),
    scope: deps.allowedScopeMetadata(token, rs),
    exp: token.expiresAtUnixSeconds
  };

  // Chỉ trả subject reference nếu RS cần xử lý quyền theo user.
  if (rs.needsSubjectReference && token.subjectInternalId) {
    response.sub = await deps.pseudonymForResourceServer({
      issuer: token.issuer,
      subjectInternalId: token.subjectInternalId,
      resourceServerId: rs.id
    });
  }

  // Không mặc định đưa email, username, phone, address...
  return response;
}
```

**Points to verify in real implementations:**

- RS caller auth and introspection permission must be enforced before returning metadata.
- `isEffectivelyActive` must check expiry, revocation, grant/Client state, and required token constraints.
- Returned `aud`/`scope` must be **truthful and sufficient** for RS verification; do not "filter" in a way that makes a token appear issued for a different audience.
- Per-RS `sub` identifiers must have stable, secure mappings for object authorization workflows.
- If the RS requires `cnf` sender-binding per profile, the AS must provide sufficient metadata; **never hide binding and cause the RS to fall back to bearer**.
- If the contract mandates `iss`, `aud`, `exp`, do not omit them for privacy reasons and break RS verification.
- State store failures/introspection outages **must never silently turn into `active:true`**.

The pseudocode illustrates only **metadata minimization**; a production AS also needs rate limits, token type validation, client policies, failure handling, caching/versioning, and privacy testing.

## 31. RS design: validation and minimal data retention

The RS needs sufficient metadata to make authorization decisions, but does not need to keep the entire introspection response in logs/sessions.

```javascript
async function authorizeOrderRead(rawToken, orderId, deps) {
  const meta = await deps.introspectWithTrustedAS(rawToken);

  if (meta?.active !== true ||
      meta.iss !== deps.expectedIssuer ||
      !deps.audienceContains(meta.aud, deps.expectedAudience) ||
      !deps.hasScope(meta.scope, "orders.read") ||
      !deps.withinLifetime(meta)) {
    return { allowed: false, reason: "token_invalid_or_insufficient" };
  }

  // Nếu subject reference là bắt buộc để xác minh đơn hàng,
  // không cho qua khi field bị thiếu.
  if (typeof meta.sub !== "string" || meta.sub.length === 0) {
    return { allowed: false, reason: "subject_reference_missing" };
  }

  const allowed = await deps.orderPolicyCanRead({
    issuer: meta.iss,
    subjectRef: meta.sub,
    orderId
  });

  // Audit chỉ ghi mã quyết định, Client/RS reference và request ID
  // theo policy; không dump meta, rawToken hay email.
  deps.auditMinimalDecision({ allowed, operation: "orders.read" });
  return { allowed, reason: allowed ? "allowed" : "object_forbidden" };
}
```

**Do not use a `meta.sub` sent by the Client in the request body** in place of the subject from a trusted AS. Nor should you trust `sub` from a JWT without verifying signature/claims.

The example does not depict introspection caller authentication, sender-binding, caching, timeouts, and rate limits; those steps must be enforced by `introspectWithTrustedAS` and surrounding middleware. Real systems must distinguish **`active:false`** from an **AS outage**, rather than automatically responding with 401 for all infrastructure failures.

## 32. Storage and retention: data minimization does not stop at token issuance

A system should maintain a **data inventory**:

| Storage location | Possible identifying data | Governance direction |
| --- | --- | --- |
| AS token/grant store | Subject mapping, Client, scope, audience, exp | Only data needed for validation/revocation, IAM, retention |
| AS backup | Snapshot of token metadata and related keys/config | Encrypt, access control, backup retention, recovery procedure |
| RS introspection cache | Subject pseudonym, scope, exp, `cnf` binding | Short TTL, field allowlist, invalidation |
| Reverse proxy logs | Route, IP, header/request metadata | Redact auth headers, restrict PII in path/query |
| APM/SIEM | Token fingerprint, subject refs, event context | Pseudonymize, purpose limit, retention and audit |
| Client local storage | Raw access/refresh token or session cookie | Secret storage, XSS/CSRF controls per Client type |
| Business database | Mapping subject ↔ record/customer | Object authorization, data minimization, separate lifecycle |
| Data warehouse | Event aggregates, multiple joinable IDs | Restrict joins, access permissions, aggregation |

**There is no universal 7-, 30-, or 90-day retention rule applicable to all tokens and logs.** Classification is needed based on threat model, business needs, legal obligations, investigation capability, and identifiability.

Removing `sub` from introspection **does not automatically remove** `sub` from old copies, data lakes, or backups. Inventory, retention/deletion procedures, and effectiveness verification are required.

## 33. Privacy threat model: who can link what?

A privacy model must consider **identifiability** and **linkability** alongside credential exposure risks.

```mermaid
flowchart TD
    T[Opaque token T1]
    T --> A[AS mapping: subject/client/grant]
    T --> R[RS introspection metadata]
    T --> L[Token fingerprint in logs]
    A --> I[Internal identity record]
    R --> O[Business object access]
    L --> H[Timestamp/IP/route history]
    I --> P[Direct identity if mapping is available]
    O --> Q[Activity by pseudonymous principal]
    H --> Q
    P -. Additional data joins .-> Q
```

Practical questions:

1. Can **external parties** infer user/tenant from the token structure?
2. Can **RS A** inspect `sub` and link to **RS B** even when unnecessary?
3. How long can **log operators** correlate `token_ref` with IP and actions?
4. Can **third-party partners** obtain introspection metadata outside their authorized audience?
5. Can **internal staff** look up subject mappings outside their responsibilities?
6. Does an **attacker with a database dump** obtain raw tokens or only digests and metadata?
7. Is **profile data** kept in token caches after its purpose has ended?
8. **When an incident occurs**, do audits have sufficient evidence without needing raw tokens?

A system can achieve bearer token security yet still **violate privacy** if anyone can join activity histories via stable IDs. Conversely, stripping all subject references can **break record-level authorization**. Both goals must be designed together.

## 34. Case study: orders-api and billing-api sharing an Authorization Server

Suppose an architecture:

- AS `auth.example.test` issues opaque access tokens for Client `shop-mobile`.
- `orders-api` handles orders; `billing-api` handles payments.
- RSs verify tokens via introspection; audits are pushed to a centralized SIEM.
- Initially, the AS returns **`sub=user-global-123` and `email=user@example.test` to both RSs**.

### Problem

A SIEM operations team can join every request of the same user across **shopping** and **payments** via `sub`/email. If logs leak, readers can reconstruct user behavior. Worse, if the SIEM logs raw `Authorization`, an attacker can try using unexpired tokens.

### Redesign

1. **AS issues high-entropy opaque tokens**, containing no readable email/tenant ID.
2. **Audience-specific tokens** per API when flows require; do not send orders tokens to billing.
3. `orders-api` introspection returns only `active`, issuer, audience, scope, exp, and an **orders-specific subject reference**.
4. `billing-api` introspection returns only metadata needed for billing and a **billing-specific subject reference** per AS mapping.
5. Do not send email in introspection if the RS does not need it; profiles are fetched via an authorized business endpoint when required.
6. **SIEM** keeps request ID, decision, and HMAC fingerprint with clear scope/retention; avoid system-wide joins on a shared ID without a legitimate security use case.
7. RS caches minimal metadata with bounded TTL; invalidate on revocation.
8. Both RSs still **enforce object-level authorization**, never treating `orders.read`/`billing.read` as permission to read every record.

### When cross-service incident correlation is needed

The security team can use an **authorized and audited identity correlation service**, rather than exposing a global subject ID to every RS/log operator. Investigators are permitted to link cross-service activity only with approved purpose, authorization, and oversight.

**Absolute unlinkability is not promised**: behavior, timing, IP, and other business fields can still enable linking; the design reduces **trivial correlation via a shared ID**.

## 35. Privacy and token security test matrix

| Test case | Expectation |
| --- | --- |
| Opaque token issued by AS | Contains no email, name, phone, or predictable global user ID |
| Base64URL-decoded token | Yields no user profile because token embeds no PII |
| Token generated via `user_id+timestamp` | Rejected from design due to predictability/linkability |
| Token from 32-byte CSPRNG | Has suitable entropy and contains no user attributes |
| DB stores only digest/HMAC | No raw bearer token at rest by design |
| Unauthorized DB read | Assesses PII metadata still exposed even without raw tokens |
| RS does not need email | Introspection does not return email to that caller |
| RS needs `sub` for object check | Returns appropriate subject reference without exposing full profile |
| `orders-api` introspects token meant only for `billing-api` | Must not receive arbitrary data about that subject/token |
| Unauthorized introspection caller | Receives no token metadata from the endpoint |
| AS returns `active:false` | Does not expose unnecessary subject/email; RS rejects |
| Introspection lacks required `aud` per contract | RS does not guess audience to grant access |
| Introspection lacks `cnf` when route requires sender binding | RS does not fall back to bearer |
| Two issuers have the same `sub` | Do not mix identities or caches |
| Two RSs use separate IDs | Cannot easily join via global `sub` if unauthorized |
| Subject pseudonym changes unexpectedly | Mapping/authorization does not grant access to the wrong user |
| Same token sent repeatedly | Normal bearer access token is not treated as refresh replay |
| Sender-bound token copied without key | RS rejects when binding is properly enforced |
| `Authorization` header passes through gateway | Not recorded in access logs/APM |
| Token appears in URL/query | Security tests/gateway linting detect and reject |
| Client crash report | Contains no raw token/secret or full profile |
| Introspection cache | Stores only allowlisted fields, TTL, and invalidation |
| AS timeout and expired cache TTL | RS does not grant access or use stale profiles |
| RS lacks scope | Reject even if subject/email is valid |
| RS lacks object entitlement | Reject even if token is active and scope matches |
| Expired/revoked token | Must not continue granting access; privacy cache follows retention |
| Subject mapping deleted/modified | Verify consistency, do not return another user's identity |
| Metrics with many tokens | Do not use raw token/fingerprint as unbounded-cardinality label |
| Cross-tenant analytics | Do not link data across tenants unnecessarily |
| Audit export for incident | Only required fields, with RBAC and access auditing |
| Backup retention | Has deletion schedule/recovery capability matching requirements |
| Client Credentials token | Does not attach user PII when no user subject exists |
| JWT JWS containing email | Tests catch unnecessary PII claims before issuance |

**Testing is not merely "confirming the token is unreadable."** It requires **unit tests**, **AS–RS contract tests**, checking real logs/APM, inspecting caches/backups, and **testing cross-RS ID linkability**. Those results show whether identifying data is exposed or duplicated.

## 36. Common misconceptions

1. **"Opaque token means unrelated to identity."** False: the AS usually maps tokens to subjects/grants.
2. **"Signed JWTs prevent anyone from reading email in the payload."** False for JWS: signing does not encrypt the payload.
3. **"Base64 is secure encryption for PII."** False: Base64/Base64URL is merely encoding.
4. **"Omitting email while putting a global user ID in every RS is completely anonymous."** No: the ID is linkable and can be mapped back.
5. **"`sub` across all issuers can be treated as the same person."** False: issuer/trust domain is part of the namespace.
6. **"`username` and `sub` are always identical."** No, they serve different roles.
7. **"RFC 7662 requires introspection to return email and user profile."** False: `active` is required; the rest are optional/extensions per profile.
8. **"An RS permitted to introspect automatically gets to see all metadata of every token."** No: AS requires caller authorization/disclosure policy.
9. **"Scope/audience data is not a privacy concern because it lacks a person's name."** False: it can reveal sensitive privileges and activities.
10. **"Client Credentials tokens always have an end-user `sub`."** No; they can represent a service principal.
11. **"OAuth access tokens can replace ID tokens for login UIs."** Not recommended; they differ in audience/purpose.
12. **"Pairwise `sub` is applied automatically by OAuth introspection."** No: requires separate profile/mapping; OIDC defines pairwise in its own context.
13. **"HMAC token digests eliminate all PII risks in the database."** No: user metadata can still leak.
14. **"A token fingerprint is not linkable data because it contains no email."** False: it links requests.
15. **"Only avoid logging tokens at the RS; AS and proxies can log everything."** False: leaks can happen at any hop.
16. **"When a token expires or is revoked, its data automatically vanishes from caches and backups."** No: retention/invalidation is needed.
17. **"DPoP/mTLS makes the user anonymous to the RS."** No: sender binding protects token presentation, not remove identity metadata.
18. **"Adding email to introspection always makes authorization more accurate."** No: a minimal subject reference can suffice and reduce exposure.
19. **"Scope `orders.read` lets the RS read all orders without object checks."** False: tenant/ownership still apply.
20. **"Constantly changing `sub` is optimal for privacy."** Not if it breaks mapping and object authorization.
21. **"Having scope/consent means behavioral data can be stored forever."** No; purpose and retention require independent evaluation.
22. **"During an AS outage, take the Client-declared subject to keep uptime."** False: without trustworthy evidence, access must not be granted.

## 37. Self-check questions

1. How can a random opaque token containing no email still be identity-related data?
2. How do direct identifiers, indirect identifiers, and bearer credentials differ?
3. Why can a JWS JWT expose `email` despite a valid signature? How does JWE differ?
4. What kinds of PII should not be embedded into opaque token values?
5. How does a CSPRNG random token differ from a token built from user ID and timestamp in both security and privacy?
6. Which field does RFC 7662 mandate? Are `sub`, `username`, `aud`, `exp` required by the standard?
7. What metadata might an order-reading RS need, and why does it usually not need email?
8. Why can a stable `sub` across multiple RSs cause correlation even without exposing real names?
9. Design two subject pseudonyms for `orders-api` and `billing-api` pointing to the same internal user.
10. What consistency requirements does per-RS subject mapping have during revocation or record-level authorization?
11. How do OIDC pairwise subjects differ from default OAuth opaque token requirements?
12. How do `sub`, `client_id`, and `aud` serve three distinct roles?
13. Must a `client_credentials` access token have a user `sub`?
14. Why can a client ID or scope also reveal sensitive business information?
15. What does the AS do to prevent introspection from becoming a token enumeration or user lookup oracle?
16. When receiving `active:false`, is the RS allowed to use a previously cached `sub` to continue granting access?
17. How do an HMAC digest for token lookup and an HMAC fingerprint for telemetry differ in purpose?
18. Why does a stable token fingerprint still require RBAC, retention, and purpose limitation?
19. Where are `Authorization` headers commonly logged inadvertently, and how is this mitigated?
20. Why can access tokens in URLs/queries leak via logs, history, or Referer?
21. What security trade-offs exist between HttpOnly cookies/BFF and browser localStorage?
22. Which token-leak scenarios do DPoP/mTLS prevent, and which metadata privacy issues do they not solve?
23. Which fields should an introspection cache store, and what should bound its TTL?
24. Does revoking a token equate to deleting subject data from SIEM and backups?
25. For an API with valid scope but accessing the wrong tenant, what additional checks must the RS perform?
26. Build a data inventory for AS state store, RS cache, APM, and audit.
27. Design a dedicated introspection contract for an order-reading-only RS that does not expose profiles.
28. During an AS timeout, why should a Client-supplied `sub` not be accepted as a workaround?
29. How do you detect a JWT access token containing unnecessary embedded PII before release?
30. In the `orders-api` and `billing-api` case study, at which layers did privacy improve without losing object authorization?

**Key takeaway:** **Identifying data in tokens** is not just email, full name, or phone number. **`sub`, Client/tenant references, token fingerprints, scopes, audiences, and behavioral logs** can also create identifiability or linkability. An **opaque access token** should be a **random, unpredictable reference string with no embedded PII**, whereas a **JWS JWT has a readable payload if signed without encryption**. With **RFC 7662 introspection**, the AS must **authenticate and authorize the RS caller and disclose only necessary metadata**; the RS must still verify **`active`, issuer, audience, scope, lifetime, sender-binding when present, and resource permissions**. Use **appropriately scoped pseudonyms, token hashing/HMAC at rest, log redaction, cache TTL/invalidation, retention, and privacy threat modeling** to reduce exposure and linkability. **Keeping tokens secret and minimizing PII are complementary requirements, not substitutes for one another.**
