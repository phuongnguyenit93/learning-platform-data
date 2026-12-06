# Avoiding Embedded Sensitive Data

## 1. Why is this an important principle?

In OAuth 2.0, an **access token** is the information a Client uses to access an API at a **Resource Server (RS)**. When a token is a **bearer token**, any party that obtains the token value can attempt to use it within its valid scope of permissions, unless the system enforces additional sender constraints. Therefore, the token must be protected as a **credential**.

A common mistake is creating an "opaque token" by concatenating user details, roles, and expiration time, then Base64-encoding them:

```text
Ví dụ KHÔNG AN TOÀN:
payload = "user=alice@example.test;role=admin;tenant=company-a;expires=..."
token   = base64url(payload)

Hệ quả:
- Người nhận token có thể giải mã và đọc dữ liệu nhạy cảm.
- Thông tin người dùng/vai trò bị sao chép tới nhiều ứng dụng, proxy và log.
- Nếu RS tin vào payload không có cơ chế kiểm chứng thích hợp,
  Client có thể sửa token để mạo nhận quyền cao hơn.
```

**Base64 and Base64URL are data representations, not security encryption.** Changing the alphabet, compressing the data, or adding a prefix like `otk_` does not make the content secret.

A design generally suited for **opaque access tokens** is: the AS issues the Client **a string that reveals no meaningful information about the user or permissions**, while managing token metadata in a trusted state store. When the RS needs to verify, it uses **token introspection (RFC 7662)** or another trusted lookup mechanism.

This principle reduces *data leakage through the token format itself*, limits tight coupling of the Client to internal data structures, and lets the AS adjust validity upon expiration or revocation. **However, an opaque token is not automatically safe**: if the token value is stolen, an attacker can still use it as a bearer credential while it remains valid.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson focuses on how to create an opaque token value **without embedding sensitive data**, while still letting the RS receive accurate **scope, audience, lifetime, and revocation status** through a protected verification channel.

## 2. What does "opaque" describe?

Opaque means the recipient **must not rely on the appearance/string of the token to interpret authorization attributes on its own**. Depending on the chosen architecture, that string can be:

- **Reference token:** a random reference value pointing to a record or state managed by the AS. This is the primary model of this lesson.
- **A value protected by an AS-specific mechanism:** may contain data understood only by the AS, such as ciphertext or an unpublished internal structure. The RS still must not interpret it directly if the contract requires checking via the AS.

Therefore, **do not equate "opaque" with "always just a database ID"**, nor equate "opaque" with "already securely encrypted". Token generation mechanics, cryptographic secrets, storage locations, and verification methods must each be evaluated separately.

| Property | Well-designed reference opaque token | Standard signed JWT access token |
| --- | --- | --- |
| Value seen by Client | Unpredictable string, cannot infer authorization info | Three parts `header.payload.signature` |
| User/permission data inside token value | No need to embed, AS keeps metadata separately | Claims may sit in payload and be read after Base64URL decode |
| Common RS verification method | Introspection or trusted state lookup | Verify signature and claims at RS with trusted keys |
| State changes / revocation | AS can update state and reflect when RS rechecks | Locally signed JWT is typically still accepted until expiry without separate revocation checks |
| Risk when token value is exposed | Used as a bearer token if still valid | Also used as a bearer token if still valid; payload may expose additional claims |

**A JWS-signed JWT does not mean the payload is encrypted**; the signature protects integrity and issuer authenticity under proper verification, without hiding content. An encrypted JWT using JWE is a different case, with its own overhead and key management requirements. One should not generalize "JWTs always expose data publicly" to every JWT or "opaque protects against all leakage risks".

## 3. Which data should not be embedded in a token?

There is no need to place business data or personal information into an **opaque reference token value**. For example:

| Data category | Examples | Risk if present in token string |
| --- | --- | --- |
| Personally identifiable information | Email, phone number, name, address, ID numbers | Leaks directly when token appears in logs, technical support, proxies, or memory |
| Credentials and keys | Passwords, refresh tokens, API keys, client secrets, signing keys | One token leak can expose many other credentials |
| Financial/health information | Card numbers, account numbers, medical records | Expands scope of sensitive data needing protection and unauthorized access risk |
| Internal organizational data | Internal tenant, privileged groups, secret policies, predictable business IDs | Exposes system structure, enables tracking or targeting |
| Detailed permission data | Roles, groups, full permission lists | Exposes authorization model and easily becomes stale when permissions change |
| Session state data | IP, location, device fingerprint, lock reason | Increases ability to correlate behavior/identity and leaks data beyond purpose |

Certain attributes such as `scope`, `sub`, `aud`, `client_id`, and `exp` **may need to be stored by the AS and selectively provided to the RS**; the principle is **not to embed them in the opaque reference token string** and not to disclose them beyond verification needs. They are not always treated as independent "secrets", yet are usually information needing restricted access.

### Distinguishing token data from business data

The AS only needs to manage information serving authorization; order details or user profiles belong in the corresponding business system. For instance, the RS may receive `sub=user-123` over an authenticated channel and then look up read permission for order 42 in a separate system. **There is no need to put shipping addresses or full order history into the access token.**

This also ensures that changes to business data **do not force reissuing tokens** just to update a field unrelated to authorization.

## 4. Model separating token secret from metadata at the Authorization Server

```mermaid
flowchart LR
    C[Client nhận opaque access token] -->|Bearer token| R[Resource Server]
    R -->|POST introspection qua TLS| A[Authorization Server]
    A -->|Tra cứu theo fingerprint token| S[(Kho trạng thái token)]
    S -->|Scope, audience, exp, revocation| A
    A -->|active và metadata tối thiểu được phép| R
    R -->|Kiểm tra quyền trên dữ liệu| B[(Kho dữ liệu nghiệp vụ)]
```

The AS issues a random token, while metadata is a protected record. Example of an **illustrative internal model**:

```json
{
  "token_lookup_key": "protected-digest-example",
  "issuer": "https://auth.example.test",
  "client_id": "dashboard-client",
  "subject_ref": "user-123",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:15:00Z",
  "revoked_at": null,
  "grant_ref": "grant-456"
}
```

This record is **not a mandatory schema** of OAuth 2.0 or RFC 7662. `token_lookup_key` is a protected lookup identifier on the AS side, **not the access token value issued to the Client**. Internal fields, including `subject_ref` and `grant_ref`, must have appropriate access controls and retention limits; "not inside the token" does not automatically mean "safe inside the database".

For a **reference token**, the RS only receives the unpredictable string. To learn whether the token is still valid, the RS contacts a trusted configured AS; the AS uses current state to answer. The AS can change `revoked_at` or grant policy **without having to reissue existing tokens**.

### Why not use user IDs or incrementing numbers as tokens?

For example, `access_token=user-123` or `access_token=10000042` makes tokens predictable and/or exposes identifiers. Simply knowing the token generation pattern lets an attacker try other users' values. **Opaque tokens must be unpredictable**, even when all downstream authorization logic is implemented properly.

Unpredictability must come from a **cryptographic random source**, not from a reversible transformation of email, user ID, or timestamp.

## 5. Creating sufficiently unpredictable opaque reference tokens

In common implementations, the AS uses a **cryptographically secure pseudorandom number generator (CSPRNG)** to generate a sufficiently long random value. The example below generates **32 random bytes (256 bits)**, then **Base64URL**-encodes them for easy transport in HTTP headers:

```javascript
// Ví dụ Node.js dùng để minh họa nguyên tắc sinh token.
import { randomBytes } from "node:crypto";

function generateOpaqueAccessToken() {
  const randomPart = randomBytes(32).toString("base64url");
  return `otk_${randomPart}`;
}

// Giá trị trả về chỉ là credential, không chứa email, user ID hay role.
const token = generateOpaqueAccessToken();
// AS lưu metadata tương ứng bằng khóa tra cứu được bảo vệ,
// và chỉ gửi token tới Client qua kênh HTTPS đã kiểm soát.
```

**256 bits is a high-randomness design example, not a fixed length mandated by RFC 6749 for opaque access tokens.** Length needs to consider the threat model, randomness generation capability, storage method, and system limits. In the example, the `otk_` prefix only aids classification or operations; it **is not proof of issuer, token type, or valid permissions**.

Keep in mind:

- Never use `Math.random()`, timestamps, auto-increment IDs, time-based UUID versions, or a predictable generator to create bearer token secrets.
- Never create tokens by encoding email/user ID plus a predictable string, even with Base64URL.
- Never allow raw tokens to appear in AS debug logs, telemetry, or crash reports.
- Collision checking and consistent issuance/state persistence are needed when the system uses a lookup store.
- Ensure encoding suits the protocol and HTTP handling components; avoid characters that cause transmission bugs or unintended transformations.

### Generating unpredictable tokens does not replace access control

A random token does not guarantee it has the right scope or audience. If the AS issues an opaque token with `admin.write` permission to a Client allowed only to read reports, the token value may still be unpredictable yet **the authorization decision was wrong**. Security needs both: **unpredictable token values** and **policy-compliant issuance/verification workflows**.

## 6. Storing token lookup keys without writing raw tokens everywhere

The AS can store a **protected fingerprint** to find token records. One design approach is using HMAC with an AS-private key:

```javascript
// Ví dụ về khóa tra cứu nội bộ; không phải thư viện token đầy đủ.
import { createHmac } from "node:crypto";

function tokenLookupKey(rawToken, secretLookupKey) {
  return createHmac("sha256", secretLookupKey)
    .update(rawToken, "utf8")
    .digest("hex");
}

// secretLookupKey được quản lý trong kho bí mật chuyên dụng.
// Database lưu kết quả HMAC làm khóa tra cứu và metadata,
// thay vì bắt buộc lưu rawToken ở mọi bản ghi.
```

The AS computes the same fingerprint when introspection requests a token lookup. This helps reduce the risk of exposing **values usable directly to access APIs** from a plain database copy. Even so:

- The HMAC key is a secret that must be protected, access-controlled, and have a rotation/migration plan.
- The fingerprint may still be an **identifier capable of correlating events**, so it should not be placed on public dashboards or broadly accessible logs.
- Database metadata still requires encryption, access controls, auditing, and risk-based retention limits.
- With sufficiently high-entropy random tokens, a strong cryptographic digest can also be used as the lookup key depending on the threat model. HMAC adds a keyed protection layer; it is not the sole requirement of OAuth standards.

If the AS must check equality of secrets outside a key lookup, an appropriate safe comparison mechanism is needed so response timing does not leak secrets via exploitable differences. Do not use token prefix, length, or fingerprint value in place of checking `active`, expiration, and policy.

## 7. Introspection: delivering required metadata over a controlled channel

An opaque reference token has no `scope` or `exp` readable from the string itself. Upon receiving a bearer token, the RS uses **OAuth 2.0 Token Introspection (RFC 7662)** if the architecture selects that mechanism.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_only&token_type_hint=access_token
```

The AS checks the token, state, grant, lifetime, constraints, and permissions of **the introspecting party itself**. A response might be:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Or, if the token is inactive for the querying party:

```json
{
  "active": false
}
```

These are **illustrative** responses. Per RFC 7662, `active` is the core attribute and must be present in a successful introspection response; the remaining attributes are not necessarily always present. The AS can restrict returned information by token type, target audience, and RS permissions. **Just because the token contains no PII does not mean the AS can expose all metadata publicly via introspection.**

### Designing on the principle of least disclosure

| RS need | Metadata that may be needed | Do not send |
| --- | --- | --- |
| Verify token is still active | `active`, `exp` when required by contract | Address, phone number, personal email |
| Verify token is meant for the right RS | `aud`, `iss`, or equivalent constraint per contract | List of all APIs/users in the system |
| Check operation permissions | `scope`, needed subject attributes | Unrelated internal roles, every organizational policy |
| Record-level authorization | Subject/Client identifier sufficient to query RS policy | Passwords, refresh tokens, API keys, full business records |

The RS must be **authenticated and authorized** when calling introspection; the endpoint needs TLS, rate/abuse controls, and avoidance of returning sensitive data beyond what is necessary. If the AS returns too much information to an RS, the introspection response itself becomes a data leak path, even though the original opaque token string contained none of it.

## 8. The Resource Server verifies the token without reading "permissions" from the opaque string

After introspection, the RS must still run checks specific to the current request. Example `GET /orders/42`:

```text
token = extract_bearer_token(request)
metadata = trusted_introspection_or_unexpired_cache(token)

if metadata không xác minh được:
    không cấp quyền; báo lỗi hạ tầng khi phù hợp
if metadata.active != true:
    từ chối 401
if exp đã hết hạn hoặc trường bắt buộc bị thiếu:
    từ chối 401
if issuer/audience không khớp yêu cầu RS:
    từ chối 401
if "orders.read" không có trong tập scope:
    từ chối 403
if chủ thể/Client không được đọc đơn hàng số 42:
    từ chối 403 hoặc 404 theo chính sách

trả dữ liệu đơn hàng được phép
```

**Never infer permissions from string patterns** like `otk_admin_*` or `otk_user123_*`. Beyond data disclosure risk, doing so creates an unprotected contract between AS and RS and makes tokens easy to spoof if the RS skips checking with the AS.

Scope denotes operation type, whereas **per-resource permissions** must be checked by the RS per policy: a user with `orders.read` must not automatically read orders of another organization.

If `aud`, `iss`, or `exp` are required attributes under the RS–AS contract and introspection omits them, the RS **must not grant access on its own**; it must reject per policy. An `active: true` does not prove the token is suitable for *every* API and *every* operation.

## 9. Protecting tokens in URLs, logs, traces, caches, and monitoring tools

"Avoiding embedded sensitive data" reduces leakage of **metadata content**, yet **the bearer token value itself remains a secret**. A perfectly random token placed in logs can still be copied and used by an attacker.

| Surface | Risk | Recommended measure |
| --- | --- | --- |
| **URL/query parameter** | Stored in history, access logs, proxies, referrers, or analytics tools | Send access tokens in the `Authorization` header as Bearer over HTTPS |
| **Application log** | Debug middleware logs the entire `Authorization` header | Redact sensitive headers and request bodies before logging |
| **HTTP tracing/APM** | Spans automatically collect headers, token endpoint form bodies | Configure filters/sanitization at the source, separate correlation IDs |
| **Metrics** | Using token, email, or fingerprint as labels creates leaks and high cardinality | Record safe counts and error buckets; never use tokens as labels |
| **Browser storage** | XSS or third-party scripts read stored tokens | Reduce token permissions and lifetime; consider BFF, proper browser/XSS policies |
| **Mobile/client storage** | Compromised device, backups containing tokens | Use platform-supported secure storage and restrict access |
| **RS introspection cache** | Exposing user metadata or raw tokens via cache | Strict TTL, protected cache keys, encryption/access controls where appropriate |
| **Technical support/screenshots** | Copying tokens in bug templates, screenshots, or tickets | Mask tokens and avoid asking users to supply real tokens |
| **AS database/backups** | Exposing lookup keys, metadata, or credentials | Access controls, encryption, store fingerprints, protect backups, audit, and retention |

Logging example:

```text
SAI:
INFO GET /orders/42 Authorization: Bearer otk_secret_value

TỐT HƠN:
INFO request_id=req-8a21 endpoint=/orders/{id}
     auth_result=invalid_token issuer=auth-primary latency_ms=8
```

If events related to a token must be correlated during internal investigation, a **protected correlation ID** can be used, while preventing it from becoming a public user-tracking identifier. Do not put token hashes/fingerprints into URLs or widely visible metric labels just because they are "no longer raw tokens".

### Should tokens be encrypted on the Client?

Storage encryption can reduce risk in some environments, yet **does not replace XSS controls, process isolation, token lifetime, and revocation capability**. If decryption code sits in the same environment and an attacker already has code execution, data may still be read after decryption. Evaluate according to Client type and actual threat model.

## 10. Revocation, expiration, and caching do not change the no-embedded-data principle

Separating metadata from the token string has an advantage: the AS can evaluate **current state** during introspection. For example, if a user loses `orders.read` permission, the AS can revoke the token/grant or enforce policy causing subsequent introspections to return `active: false`.

Yet if the RS already cached an `active: true` response, it may not see the change immediately:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Gửi opaque token
    R->>A: Introspect
    A-->>R: active true, exp và scope
    Note over R: Cache dương TTL 20 giây
    Note over A: AS thu hồi token
    C->>R: Gửi lại token cũ
    R-->>C: Có thể chấp nhận nếu cache còn hạn và policy cho phép
    Note over R: Cache hết hạn
    R->>A: Introspect lại
    A-->>R: active false
    R-->>C: Từ chối
```

**A 20-second TTL is only an example**, not a mandatory standard. Caching must respect the remaining time before `exp`, acceptable revocation latency, and other constraints; never extend token validity on your own just because the AS lost connectivity. If the cache has expired and introspection is unavailable, the RS must **fail closed**.

Beyond revocation delay, **introspection caches can also hold metadata**: keep and share minimally, isolate issuer/tenant/audience properly, and restrict read access and retention time. Do not use "opaque doesn't leak data" as an excuse to cache metadata indefinitely.

## 11. Forms of "data hiding" that fail the goal

### 11.1. Using Base64URL or compression

```text
MẪU SAI: base64url("email=alice@example.test&role=admin")
```

Decoding encoded data is trivial. If the string contains PII or credentials, all of that information is still exposed to anyone holding the token. Using gzip, Base32, hex, or renaming fields creates no secrecy.

### 11.2. Using a hash of email or user ID

```text
MẪU RỦI RO: token = SHA256(lowercase(email))
```

Emails have a small value space and are easy to collect. An attacker can try common emails to deduce tokens, especially if tokens are generated **purely deterministically** from emails. Tokens must be generated with a CSPRNG and be unpredictable from public information. Hashing does not turn predictable inputs into strong secrets.

### 11.3. Using tokens with permission-indicating prefixes

```text
MẪU SAI: otk_admin_user123_<random>
MẪU TỐT HƠN: otk_<random-cryptographic-bytes>
```

A fixed operational prefix can help classify tokens; **never embed roles, user IDs, tenants, scopes, or mutable information** in prefixes. The RS does not authorize permissions based on prefixes.

### 11.4. Encrypting the entire user profile into the token

Encrypting a payload with an appropriate algorithm can protect content confidentiality when keys are managed properly, yet it creates operational burdens: data gets copied in many places, tokens grow large, keys must be protected/rotated, and data easily goes stale relative to current permissions. If the architecture only needs the RS to query the AS, a **random reference token** generally removes the reason to embed data in the string. Do not claim an encrypted token is a reference opaque token or risk-free.

### 11.5. "Since it's opaque, HTTPS isn't needed"

False. The opaque token value **is itself the secret for access**. TLS protects tokens in transit and is a foundational requirement for token/introspection endpoints. Avoid sending tokens to untrusted hosts and avoid forwarding authorization headers on redirects.

## 12. Complete example: an invoices API needing minimal data

A Client `invoice-dashboard` needs to view invoices of the exact organization a user is authorized to access. The AS issues an opaque access token:

```json
{
  "access_token": "otk_example_random_only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read"
}
```

**The token value does not contain** the user's email, company name, bank account number, invoice list, or detailed roles. The AS holds the token–Client–grant relationship and metadata in an access-controlled system.

When the Client calls:

```http
GET /invoices/42 HTTP/1.1
Host: invoices-api.example.test
Authorization: Bearer otk_example_random_only
```

The RS verifies with the AS and receives minimal metadata:

```json
{
  "active": true,
  "scope": "invoices.read",
  "sub": "user-123",
  "aud": ["https://invoices-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

The RS then:

1. Checks `active: true`, issuer, audience, and lifetime per contract.
2. Checks scope `invoices.read` **per element**, not relying on any token prefix.
3. Queries `user-123`'s permission on invoice 42 from the business system or established policy.
4. Returns only permitted invoice fields; never uses `sub` as proof the user has rights to all invoices.
5. Does not write the access token or full introspection response to logs.

If at 10:03 an administrator revokes invoice-reading permission, the AS updates state/grant per policy. Fresh introspection can return `active: false`; an RS caching older results must honor the revocation budget. **The token value containing no sensitive data does not remove the need for current permission checks.**

## 13. Testing the absence of embedded sensitive data

| Test | How to perform | Expectation |
| --- | --- | --- |
| **No identity inference** | Issue tokens to two users; inspect token strings | Contains no clear-meaning email, user ID, role, tenant |
| **Unpredictable tokens** | Generate many tokens in test environment, check RNG source and collision probability | Tokens are not sequential/based on timestamps or predictable identifiers |
| **No decodable data** | Verify Base64 of JSON/PII is not used as a reference token | Exposes no authorization information via string |
| **No bearer token logging** | Execute success/error/timeout calls and inspect logs, traces, proxies, APM | `Authorization` header and sensitive request bodies are masked or removed |
| **No metadata leak via introspection** | Call endpoint as unauthenticated/unauthorized party | Never returns token metadata to unauthorized callers |
| **Minimal required data** | RS introspects valid token | AS returns only metadata per contract and RS permission |
| **Scope and audience** | Token issued for another API or different permissions | RS rejects even if token format looks identical |
| **Expiration and revocation** | Update token/grant state in AS | RS stops accepting within committed bounds |
| **Cache leakage** | Audit cache access controls, keys, TTL, and logs | No exposed raw tokens; cached metadata is bounded |
| **AS/introspection failure** | Trigger timeout or HTTP `5xx` | RS never defaults to `active: true`, never uses expired cache |
| **Business data changes** | Change email/address/role before token expires | Token string needs no change since no data is embedded; RS still enforces current permission policy |

Testing **must not rely only on visually reading token strings**. A string that looks random can still be encrypted PII or generated by a weak random source. Issuance design, actual data structures, log handling, and verification contracts must all be examined.

## 14. Self-check questions

1. Why is a Base64URL string containing email and role not a way to protect sensitive data?
2. Does "opaque" necessarily mean "a random lookup key in a database"?
3. What does a 256-bit random token solve, and why must it still be protected as a bearer credential?
4. When `scope` and `aud` are not embedded in the token string, through what mechanism does the RS obtain them?
5. Why is `active: true` still insufficient to return invoice 42 to a user?
6. If the AS keeps token metadata in a database, has data leakage risk been completely eliminated?
7. What risks does hashing an email as a token carry compared with a CSPRNG?
8. Why are logs containing raw opaque access tokens still dangerous even though the token has no readable PII?
9. In what situation can introspection caching delay revocation?
10. Does a signed JWT guarantee its payload is kept secret? How does it differ from an encrypted JWT?
11. What purpose does an HMAC fingerprint serve, and why must the HMAC key, metadata, and logs still be protected?
12. How should an RS handle an introspection response missing an audience field required by the security contract?

**Key takeaway:** Good opaque access token design should keep **the token value solely as an unpredictable random credential, without embedding personal data, other credentials, or detailed permission info**. The AS manages metadata in a protected store and **discloses only necessary information** to the RS via introspection with authentication, authorization, and TLS. The RS continues checking **`active`, scope, audience, lifetime, revocation, and resource permissions**. Even when no data leaks from the token's *content*, **the bearer token itself must still be secured in storage, transit, caches, and logs**.
