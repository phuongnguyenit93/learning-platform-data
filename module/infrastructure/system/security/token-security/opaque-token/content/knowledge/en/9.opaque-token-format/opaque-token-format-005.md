# Token Identifier

## Lesson objectives

After this lesson, you will be able to:

- Explain the **token identifier** in an **opaque access token** system and distinguish **the token value used as a Bearer credential**, **an internal record identifier**, and **a JWT's `jti` claim**.
- Describe how an Authorization Server (AS) generates unpredictable tokens using a **cryptographically secure pseudorandom number generator (CSPRNG)** and maps tokens to server-managed state.
- Distinguish **string length**, **encoding**, and **bits of entropy**; evaluate risks of sequential, predictable, or colliding tokens.
- Design how to store a **keyed lookup digest (HMAC)** and metadata supporting token issuance, introspection, expiration, and revocation without storing plaintext Bearer tokens.
- Understand the flow in which a Resource Server (RS) queries the AS via **OAuth 2.0 Token Introspection** per RFC 7662, as well as the roles of scope, audience, lifetime, caching, and error handling.
- Recognize the risks of confusing an identifier with access permissions or leaking tokens in URLs, logs, databases, and operational telemetry.

## 1. What is a "token identifier"?

In the **Opaque Token Format** chapter, the phrase *token identifier* typically refers to a **value identifying a specific token** so the issuing system can look up that token's state and metadata. However, **three distinct concepts** must be separated:

| Concept | Who uses it? | Can it be a secret? | Role |
|---|---|---|---|
| **Opaque access token / token handle** | AS issues to Client; Client presents to RS. | **Yes.** If it is a Bearer token, the string itself is a credential needing protection. | Value representing granted access and usually the input for the AS to look up the record. |
| **Internal token record ID** | Data store, business logic, and audit inside the AS. | Not necessarily; disclosure should be restricted. | Identifies the token record server-side and can be completely separate from the Bearer value. |
| **`jti` (JWT ID)** | JWT issuer/recipient if specified. | Typically not treated as an independent secret. | Unique identifier claim of a JWT, useful for auditing, replay prevention in suitable contexts, or revocation lists. |

Example:

~~~text
Giá trị gửi cho Client:
    opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE

Bản ghi trong AS:
    internal_record_id = rec-92071
    token_lookup_key   = HMAC_SHA256(server_lookup_key, token_value)
    client_id          = shopping-web
    subject            = user-42
    audience           = orders-api
    scope              = orders:read
    state              = active
~~~

This is **illustrative data**, not a token template or schema mandated by OAuth 2.0.

**Crucial point:** If the identifier value *itself is the Bearer access token*, knowing the identifier means one can **attempt to use that credential**. Conversely, knowing `internal_record_id` or `jti` is usually **not enough** to call an API; systems must not be designed to allow using those internal identifiers in place of an access token.

### Opaque does not mean "must have one specific format"

**Opaque** means the Client and RS **do not rely on the token structure to interpret claims**. A common system uses a **random string as a lookup key**, yet the AS can also issue an internally structured value that the Client/RS must still treat as opaque.

Therefore, a token identifier may carry a prefix or convenient representation format, yet those parts **are not proof of a valid token**. The RS must not grant access merely because a token starts with `opq_`, has the expected character count, or looks like an AS-generated value.

## 2. Why does an opaque token need an identifier?

Suppose the application **shopping-web** is issued an access token to read data at **orders-api**. The Resource Server needs to determine:

- Does the token exist and is it **active**?
- Which **Client** or subject does the token belong to?
- Is the token still within its lifetime, or has it been **revoked**?
- Does the token have **scope `orders:read`** and audience **`orders-api`**?
- Is the subject authorized to read the **specific order**?

With an opaque token, the RS does not read the answers from the string itself. It typically sends the token to the AS's **introspection endpoint**; the AS uses the token as an **identifying key** to locate state and metadata.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Store as Token Store

    C->>RS: Authorization: Bearer <opaque-token>
    RS->>AS: POST /introspect với token + xác thực RS
    AS->>AS: Tạo lookup key từ token
    AS->>Store: Tra cứu bản ghi theo lookup key
    Store-->>AS: Metadata và trạng thái token
    AS->>AS: Đánh giá hiệu lực, thời hạn và chính sách
    AS-->>RS: active + metadata được phép tiết lộ
    RS->>RS: Kiểm tra scope, audience và quyền nghiệp vụ
    RS-->>C: Dữ liệu hoặc lỗi phù hợp
~~~

In a **reference token** design, the token value serves as a "reference" to server-side metadata. The system does not have to put `sub`, `aud`, `scope`, or `exp` directly into the string the Client sees. That lets the AS change state or revoke tokens server-side, though it **does not make RS checks happen instantaneously on their own**; that still depends on caching, synchronization, and failure policies.

## 3. Required properties of an identifier used as a Bearer token

A secure opaque access token needs to meet the goals below.

### 3.1. Unpredictability: entropy must come from a CSPRNG

**Entropy** measures how hard a value is to predict. If a system uses a random token with **256 bits of entropy**, an attacker cannot feasibly brute-force all values given the huge keyspace alone, assuming the CSPRNG and implementation have no bugs.

Example using **32 random bytes** from a CSPRNG:

~~~text
32 bytes ngẫu nhiên = 256 bits entropy
Base64URL không padding ≈ 43 ký tự
Hexadecimal             = 64 ký tự
~~~

These are **two ways of representing the same 32 bytes**, not two different security levels. Visible token length does not prove entropy on its own: a 64-character string generated from a timestamp, counter, or email hash can still be guessed.

**Practical rule:** For new systems, use the platform's CSPRNG library to draw a sufficiently large number of random bytes (e.g., **32 bytes**) and encode them using unpadded Base64URL. The final minimum entropy level must follow the organization's security standards and threat model.

**Do not use:**

- Incrementing counters: `token-10001`, `token-10002`.
- Timestamps, user IDs, or emails as tokens.
- Ordinary random functions meant for simulation, like `Math.random()`, instead of a CSPRNG.
- Hashing predictable data and assuming a "long and unreadable" result is secure enough.
- Fixed token patterns or test tokens left active in production environments.

A **UUID v4** identifier has a large random portion and can suit some identification problems, yet must be distinguished from a **Bearer credential** goal: UUIDs of different versions have different structures/entropies. Never use sequential or timestamp-based UUID versions as access secrets just because they look like UUIDs. Unless special compatibility is required, generating 256 random bits directly and encoding them is a clearer choice for opaque access tokens.

### 3.2. Uniqueness: do not confuse with unpredictability

Two tokens should not accidentally share the same value, as that could overlap state and access permissions. For random values with **b bits of entropy** uniformly distributed, the collision probability after **n issuances** can be estimated by the birthday problem:

`P(collision) ≈ n(n−1) / 2^(b+1)`

For example, with 128 bits of entropy and one billion issued tokens, the ideal collision probability is tiny (around `10^-21`). Using 256 bits provides an even wider safety margin. However, **the data store design still needs a unique constraint** on the lookup key and regeneration handling if a collision occurs.

**Uniqueness** only stops two tokens from colliding; **unpredictability** is what resists attackers crafting valid credentials by guessing. Do not substitute one requirement for the other.

### 3.3. Protected as a credential

A Bearer token is a **secret that can be used to call APIs**. Even a high-entropy token can be used without authorization if leaked via logs, network transit, URLs, devices, or data stores.

Clients typically present the token as follows:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE
~~~

Always use **HTTPS/TLS**, never put tokens in query strings, never log `Authorization` values, and keep tokens out of analytics or error reports. For APIs needing strong protection against stolen tokens, consider **sender-constrained access tokens** (mTLS or DPoP) if all parties support them per standard.

### 3.4. Contains no semantics the RS is allowed to trust

A token can be represented as:

~~~text
opq_v1_<random-base64url>
~~~

- `opq`: system-defined prefix for convenient classification.
- `v1`: system-managed version.
- Random part: value acting as the **Bearer credential**.

**No OAuth 2.0 RFC requires this prefix.** It does not replace token validation, should not contain sensitive information, and must not create a bypass where "a token looks right so allow it".

If there are multiple Authorization Servers or tenants, the RS must use a **trusted mapping configuration** to select where to verify. Never let the Client pass an arbitrary AS URL or trust a self-declared prefix to make uncontrolled network queries.

## 4. Are token identifier, token handle, and `jti` the same?

Not necessarily. This is an easy point of confusion when comparing opaque tokens with JWTs.

| Aspect | Opaque access token | JWT access token |
|---|---|---|
| Value Client sends to RS | String treated as uninterpretable; usually a random handle. | Full JWT (e.g., signed JWS), usually header.payload.signature. |
| Common RS verification method | Query AS via introspection or an equivalent trusted state lookup mechanism. | Verify signature, issuer, audience, lifetime, and signed claims; may combine with state checks. |
| Where is the "token identifier"? | Can be the handle itself; the AS may have a separate internal record ID. | Can be the **`jti`** claim if the token contains it. |
| Can the identifier be used to call APIs? | **If the handle itself is the Bearer token, it can be presented as a credential.** | **A standalone `jti` is not a Bearer credential**; the RS needs the full valid access token. |
| Early revocation | AS changes state, RS observes on re-lookup; subject to cache delay. | Local JWT verification does not learn of revocation automatically; can add `iss`+`jti` denylist, introspection, or session state. |

According to [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), **`jti` (JWT ID)** is an optional claim used to assign an identifier to a JWT. Never treat `jti` as an access token. A JWT having `jti` also does not guarantee `jti`-based revocation exists if the RS does not check a revocation list.

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), an introspection response must include **`active`**; **`jti`** is an optional field that may be provided. **RFC 7662 does not require a generic `token_id` field for all opaque tokens.** If the AS sends `jti` or a separate ID, the RS uses it only according to the defined contract and policy.

## 5. How is a token identifier generated and linked to metadata?

Let's design an Authorization Server issuing opaque tokens for **shopping-web** to call **orders-api**. One feasible model:

~~~mermaid
flowchart TD
    A["Client hoàn tất grant OAuth hợp lệ"] --> B["AS kiểm tra Client, scope, audience"]
    B --> C["CSPRNG sinh 32 byte ngẫu nhiên"]
    C --> D["Base64URL -> opaque access token"]
    D --> E["Tính lookup key bằng HMAC"]
    E --> F["Lưu bản ghi: lookup key + metadata + trạng thái"]
    F --> G["AS trả access_token cho Client"]
    G --> H["Client gửi Bearer token tới RS"]
    H --> I["RS introspect; AS tra cứu trạng thái"]
~~~

### 5.1. Generating the token

~~~text
function issueOpaqueAccessToken(grantContext):
    verifyGrantAndClient(grantContext)

    randomBytes = CSPRNG.generateBytes(32)
    accessToken = "opq_v1_" + base64urlWithoutPadding(randomBytes)

    lookupKey = HMAC_SHA256(
        key = secureServerLookupKey,
        data = "oauth2:access-token:v1:" || accessToken
    )

    record = {
        internalId: generateSeparateRecordId(),
        lookupKey: lookupKey,
        clientId: grantContext.clientId,
        subject: grantContext.subjectIfAny,
        scopes: approvedScopes(grantContext),
        audiences: approvedAudiences(grantContext),
        expiresAt: approvedExpiration(grantContext),
        status: "active"
    }

    insertWithUniqueLookupKey(record)
    return {access_token: accessToken,
            token_type: "Bearer",
            expires_in: secondsUntil(record.expiresAt)}
~~~

This is **architectural pseudocode**, not runnable API code. In a real implementation, the AS must handle errors when writing the token record, resolve unique-key collisions, avoid returning a token that has not been persisted successfully, and ensure proper clocks/lifetimes.

Prepending **`"oauth2:access-token:v1:"`** in the HMAC is an example of **domain separation**: separating access token lookup keys from other purposes when a system has multiple token types. The `opq_v1_` prefix is likewise an internal choice with no standardized security meaning.

### 5.2. Storing metadata at the AS

Example logical record, not a mandatory schema:

~~~text
internal_id           = rec_92071
token_lookup_hmac     = <32-byte-digest>
issuer                = https://auth.example.test
client_id             = shopping-web
subject               = user-42
scopes                = ["orders:read"]
audiences             = ["orders-api"]
issued_at             = 10:00:00
expires_at            = 10:10:00
status                = active
revoked_at            = null
~~~

**There is no need to store raw Bearer tokens** once secure lookup via HMAC digest is designed. The data store should have a unique index on the lookup key and appropriate internal constraints to prevent mis-issuance or cross-tenant queries.

**HMAC is used to create a lookup key, not to turn the token into a JWT** and not as a signature that the Client/RS verifies on its own. The Client still holds the original access token value; the AS takes that value from introspection, recomputes the HMAC, and looks up the record.

### 5.3. Why consider HMAC instead of storing raw tokens?

If the database is read without authorization, a column containing **plaintext Bearer tokens** can immediately be used to call APIs. Storing a **cryptographic lookup digest** reduces this risk, provided the AS does not keep copies of plaintext tokens elsewhere.

- **HMAC-SHA-256** uses an AS-side secret key; someone who only reads stored records cannot compute the HMAC digest of an arbitrary token of their choice without the key.
- With random tokens of sufficient entropy, **unkeyed SHA-256** also does not allow easily reversing tokens. However, HMAC separates lookup/verification capability from someone holding only stored data and is a useful defense-in-depth choice.
- HMAC **cannot rescue** a low-entropy token, one leaked via logs, or one predicted from a counter; tokens must be generated securely from the start.
- The HMAC key must be protected and have a rotation strategy. When changing keys, the AS must have a mechanism to look up/migrate already-issued records (e.g., lookup key versioning, a bounded old-key support window). Changing keys arbitrarily can render all existing tokens unfindable.

Never use the HMAC digest of an access token as a new credential for the Client. Audit metadata, caches, and logs themselves must also have access controls so they do not create another leak path.

## 6. How does the AS use the token identifier for introspection?

When the Client calls an API with a Bearer opaque token, the **RS** usually sends the token to the AS via [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). The introspection endpoint must be protected with caller authentication and authorization; it is not a public lookup API.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE&token_type_hint=access_token
~~~

**`token`** is the required parameter; **`token_type_hint`** is an optional hint. The token value in the actual request must be **properly form URL-encoded**. Basic authentication is only one example of RS-to-AS authentication; the actual method must be configured by AS and RS, always over TLS.

At the AS, one lookup implementation:

~~~text
function introspectToken(token, authenticatedCaller):
    requireAuthorizedIntrospectionCaller(authenticatedCaller)

    lookupKey = HMAC_SHA256(
        secureServerLookupKey,
        "oauth2:access-token:v1:" || token
    )

    record = tokenStore.findByLookupKey(lookupKey)

    if record missing:
        return {active: false}

    if record.status != "active":
        return {active: false}

    if now >= record.expiresAt:
        return {active: false}

    if not mayDiscloseTokenToCaller(record, authenticatedCaller):
        return {active: false}

    return {
        active: true,
        client_id: record.clientId,
        sub: record.subjectIfPermitted,
        scope: joinApprovedScopes(record),
        aud: allowedAudiencesForCaller(record, authenticatedCaller),
        exp: toUnixSeconds(record.expiresAt)
    }
~~~

This is **simplified pseudocode**: the AS may also need to check session policy, not-before time, grant status, token type, sender constraints, and other security conditions. Which fields are returned depends on the token type and the permissions of the Resource Server calling introspection.

A valid response when the token is active could be:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

When a token is expired, revoked, nonexistent, or the AS does not permit the caller to learn token details, the AS may return:

~~~json
{"active": false}
~~~

**HTTP 200 from the introspection endpoint does not mean the token is still valid**: that is expressed by **`active`**. The Resource Server does not infer the exact reason from `active: false`.

## 7. Token identifier does not replace scope, audience, and authorization

Even when the AS finds a record from the token identifier and returns **`active: true`**, the RS must still check access constraints.

| Check | Question | Example |
|---|---|---|
| **active** | Is the token active according to the AS? | `active: true`. |
| **audience** | Which RS is the token intended for? | `orders-api`, not `payments-api`. |
| **scope** | Which operations was the token granted? | `orders:read`, not `orders:delete`. |
| **Lifetime** | Is the token expired or not yet valid? | `exp`, `nbf` if any; cache never extends past `exp`. |
| **Client/subject** | Which application/subject is behind the token? | `client_id`, `sub` per grant type. |
| **Data permissions** | Does the subject have permission on the specific object? | `user-42` may only read authorized orders. |

If the AS does not return a field required by policy, the RS must use a **pre-designed trusted constraint** or deny the request; never default **absent scope/audience** to unrestricted permissions.

Pseudocode for the RS:

~~~text
handleRequest(request):
    token = extractBearerFromAuthorizationHeader(request)
    if token missing:
        return 401

    try:
        metadata = introspectOrReadValidCache(token, trustedASContext)
    catch timeout_or_untrusted_response:
        return 503  // Không có xác minh tin cậy: không cấp quyền

    if metadata.active is not exactly true:
        return 401

    if not audienceMatches(metadata, "orders-api"):
        return 401

    if not containsScope(metadata.scope, "orders:read"):
        return 403

    if not canReadOrder(metadata.sub, request.orderId):
        return 403

    return processRequest()
~~~

The RS does **not** need to know how the AS generates token identifiers or lookup HMAC keys. Token generation details, lookup keys, state, and data stores are the AS's responsibility; the RS trusts only the protocol and secure introspection configuration.

## 8. How does the identifier participate in the token lifecycle?

A sufficiently unique identifier/handle helps the AS find **the exact token record** when checking, expiring, revoking, or auditing.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS tạo identifier và bản ghi
    Issued --> Active: Token được phép sử dụng
    Active --> Expired: Hết thời hạn
    Active --> Revoked: Bị thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]: Lưu/xóa theo retention policy
~~~

The diagram shows a common logical model, **not a mandatory OAuth state machine**. A token may also have `nbf` so it is not usable immediately; some ASs manage validity per session rather than an independent record per token.

### 8.1. Revoking tokens

If the AS supports the **Token Revocation Endpoint per RFC 7009**, an authorized party can submit the token requesting revocation:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-client-duoc-phep>
Content-Type: application/x-www-form-urlencoded

token=opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE&token_type_hint=access_token
~~~

The AS receives the token value, looks it up, and marks the record inactive per policy. **HTTP 200** from the revocation endpoint does not guarantee all RSs have immediately stopped accepting the token; RFC 7009 also uses success responses for invalid tokens to limit information disclosure.

**Do not confuse revoking a refresh token with revoking an access token.** Revoking a refresh token prevents issuing new access tokens, yet whether existing access tokens are immediately revoked still depends on AS/RS design.

### 8.2. Introspection caching

The RS can cache **`active: true`** results to reduce AS load. If cached for 30 seconds and the token is revoked after 1 second, the RS may still accept the old token for nearly 29 seconds on that instance, assuming all other conditions pass.

When introspection returns `exp`, the minimum TTL bound must be:

~~~text
remainingLifetime = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

If the AS does not return `exp`, the RS needs a finite TTL defined by the trust contract. Never cache indefinitely. With multiple RSs, tenants, or ASs, the cache key must reflect the exact **issuer/caller/permission context** so metadata from one token is never reused in the wrong place.

A cache can use a **derived identifier from the token** rather than the raw token as a visible key, though keys and access controls must be managed carefully. The RS must never put raw tokens in logs/traces to "see cache hits". The primary goal of caching is optimizing performance within an **acceptable revocation window**, not replacing verification.

### 8.3. Token expiration and record deletion

When a token has expired, the AS can return **`active: false`** while keeping the record for auditing or business processing. Physical deletion can occur after an appropriate retention period. Never reuse an old identifier for a new token, because stale caches, logs, or distributed systems could misinterpret state.

## 9. Designing identifiers in multi-node, multi-tenant systems

A production AS may run multiple instances issuing tokens concurrently. Several key requirements:

1. **Secure random source on every instance:** use the OS/platform-provided CSPRNG; never seed manually with timestamp or PID.
2. **Consistent lookup store:** the token must be persisted successfully before being returned to the Client; a unique index prevents duplicates and protects integrity.
3. **Issuer and tenant are trust boundaries:** two tenants sharing infrastructure must have isolated access controls; never join records across tenants just because IDs look similar.
4. **Centrally managed/versioned HMAC keys:** all nodes needing to look up tokens must stay aligned, have access to the right keys, and use a key rotation procedure that does not break live tokens.
5. **Data sharding:** data can be sharded by digest/lookup key, yet never use predictable counters to build Bearer tokens. Hashes/prefixes used for sharding must not leak the token.
6. **Safe observability:** monitor issuance, introspection, revocation, cache hits, and errors using protected request IDs, client IDs, and internal record IDs; limit user information disclosure.
7. **Distributed state testing:** an RS might receive `active: true` from cache while the AS has revoked it in another region. Measure propagation time in the worst case.

**One token can act as both lookup identifier and access authority.** Partitioning, logging, or operational support must never turn that value into public information.

## 10. Common design mistakes

### 10.1. Using predictable identifiers as Bearer tokens

~~~text
access_token = "token-" + databaseAutoIncrementId
access_token = SHA256(email + currentDate)
access_token = username + ":" + timestamp
~~~

These examples are **insecure**: the values carry derivable information, shrink the practical search space, and make it easy to try another user's token. Hashing a predictable input **adds no entropy**. Use a CSPRNG and keep metadata on the AS.

### 10.2. Treating prefix, structure, or length as proof of validity

An RS seeing `opq_v1_` and letting it through without introspecting is a serious bug. An attacker can craft strings resembling tokens. Version prefixes are only processing hints in authoritative systems and must not replace valid lookup.

### 10.3. Exposing an internal ID to the API as an access token

If the AS uses `rec_92071` as a sequential internal identifier, letting the RS accept that identifier itself as a Bearer credential makes tokens predictable. Separate the **internal record ID** from the **secret token handle**. The RS receives only the actual access token and verifies it via a trusted mechanism.

### 10.4. Thinking "HMAC token" can save a leaked token

HMAC only reduces risk from storing plaintext tokens in the data store. If the Client, proxy, or logs expose the **original Bearer token**, an attacker can still use that token before expiration/revocation. No hashing in the data store stops replay of a stolen Bearer token on its own.

### 10.5. Using an identifier as access permission

Knowing **`jti`**, **internal ID**, `client_id`, or having an active token **does not prove sufficient scope/audience/business permission on its own**. The RS must enforce policy for the specific endpoint and resource.

### 10.6. Ignoring error handling, caching, or revocation

If introspection is unavailable, the RS must not assume the token is valid. When no sufficiently trusted cached result remains, the common safe policy is **fail closed** and return a dependency error such as **503**. Only use stale cache if there is an explicit risk decision and strict bounds.

## 11. End-to-end example: identification, authorization, revocation

Suppose:

- **Client:** `shopping-web`, has completed an OAuth grant authorized by the AS.
- **AS:** `auth.example.test`, issues opaque tokens with 256-bit entropy, stores HMAC lookup keys.
- **RS:** `orders-api`, requires `orders:read` and matching audience.
- **User:** `user-42`, may only view orders they own.

| Time | Component and action | State |
|---|---|---|
| 10:00:00 | AS generates 32 random bytes, encodes token, writes lookup key and metadata. | Token active; `exp=10:10`. |
| 10:00:10 | Client sends Bearer token to orders-api. | RS does not yet know on its own whether token is real. |
| 10:00:11 | RS introspects; AS looks up HMAC and returns `active:true`, scope, audience. | RS checks order permission and serves if eligible. |
| 10:02:00 | User requests token/session revocation. | AS updates token state accordingly. |
| 10:02:02 | Client or holder of token copy resends request. | If RS still caches `active:true`, revocation may not be seen yet. |
| After cache expires | RS introspects again, AS returns `active:false`. | RS rejects request with appropriate `401 invalid_token`. |
| 10:10:00 | Token naturally expires (if not already revoked). | No longer usable. |

The key observation is that **the token identifier is responsible for mapping to the right state**, while **actual revocation speed** also depends on AS updates, RS caching, and multi-instance synchronization.

### Testing checklist

| Test | Expectation |
|---|---|
| Generate many consecutive tokens across instances | No duplicates; every value has policy-compliant entropy; unique constraint works. |
| Self-guessed token from user ID or counter | Cannot forge a valid Bearer token from this data. |
| Token modified by one character | AS finds no matching record, returns inactive. |
| Internal record ID disclosed | Cannot use that ID alone as a Bearer credential. |
| Database leaked with HMAC lookup key only | No plaintext original access tokens in stored fields. |
| Active token with wrong audience | RS rejects. |
| Active token missing scope | RS rejects due to insufficient permissions. |
| Active token with right scope, user does not own order | RS rejects per data authorization. |
| Revoked token, RS cache expired | AS returns inactive, RS rejects. |
| RS gets introspection timeout/malformed response | Denies access, handles dependency failure. |
| HMAC lookup key rotated | Still-permitted tokens continue lookup per migration policy, without reopening expired old tokens. |
| Logs/tracing at Client, gateway, AS, RS | No original Bearer tokens or Client credentials. |

## 12. Self-check questions

1. In an opaque token system, how do a **token handle** and an **internal record ID** differ? When can a handle become a credential?
2. Why does `opq_v1_123456` having the right format not prove it is a valid token?
3. Is a 64-character string generated by hashing a timestamp as secure as 32 random bytes from a CSPRNG? Why?
4. Does encoding the same 32 bytes in hex vs. Base64URL change entropy?
5. Why might an AS choose an HMAC of the token as a lookup key instead of storing the raw token in the database?
6. When rotating the HMAC lookup key, what risk do active token records face? What designs can mitigate that risk?
7. According to RFC 7662, which field is required in an introspection response? Are **`jti`** and **`token_id`** required?
8. Why does a JWT having `jti` not automatically mean the RS can reject a JWT revoked before `exp`?
9. The RS receives `active:true` with matching scope, yet audience is meant for another API. What must the outcome be?
10. The AS just revoked a token, yet the RS caches introspection results for another 30 seconds. Does the token identifier make revocation instantaneous on its own?
11. If an attacker knows `client_id`, `jti`, and record ID, why can they still not use these values in place of a real Bearer token?
12. Propose a way to verify a nonexistent token without exposing internal state or subject details to the caller.

**Key takeaway:** In opaque access tokens, a **token identifier is usually a secret handle** helping the AS look up issued state. It must be **unpredictable, high-entropy, unique, protected as a Bearer credential**, and can be stored via an **HMAC digest** to reduce token exposure if the data store is read. **The identifier only helps locate the right token**; access permission still depends on **active, scope, audience, lifetime, and Resource Server policies**. Introspection, caching, revocation, and error handling govern how tokens are accepted across the entire system.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
