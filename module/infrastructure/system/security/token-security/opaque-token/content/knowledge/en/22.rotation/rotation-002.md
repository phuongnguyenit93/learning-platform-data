# Refresh Token Rotation

> **Chapter:** Rotation  
> **Lesson:** Refresh token rotation  
> **Scope:** OAuth 2.0, opaque access token, refresh token, Authorization Server (AS), OAuth client/BFF, and Resource Server (RS).  
> **Goal:** Understand the mechanism of replacing a refresh token after each use, how to detect reuse of an old token, managing refresh token families and grants, while implementing atomic rotation, secure storage, concurrency handling, and network errors without expanding access permissions.

## 1. What is refresh token rotation?

**Refresh token rotation** is a mechanism in which, when a client uses a valid refresh token to request a new access token, the Authorization Server **issues a new refresh token and invalidates the refresh token just used**. Subsequent refreshes must use the **latest value**.

Suppose a client logs in for the first time and receives:

```text
Access token A1:  hiệu lực tới 10:15.
Refresh token R1: dùng để yêu cầu token mới khi A1 sắp hết hạn.
```

At 10:14, the client sends R1 to the AS:

```text
Client -- R1 --> AS
AS xác minh R1 và trạng thái grant.
AS đánh dấu R1 đã được sử dụng.
AS cấp access token A2 và refresh token R2.

Sau đó:
  R1: không được sử dụng lại
  R2: refresh token hiện hành
  A2: access token client sẽ trình tới RS
```

On the next refresh, the client sends **R2** to receive **R3**, not R1 again.

A rotation chain:

```text
R1 (used) -> R2 (used) -> R3 (current) -> R4 (future)
                    |
                    +-- Chỉ R3 đang được quyền refresh
                        nếu grant/family vẫn hợp lệ.
```

**Rotation is not extending the lifetime of the old refresh token value.** It is **credential replacement**, so the client must replace its stored copy. The system may use opaque access tokens; the access token format and refresh token rotation are **two separate choices**.

## 2. Why rotate instead of reusing one refresh token forever?

Refresh tokens typically live longer than access tokens and can allow requesting many access tokens. If a static refresh token is stolen, an attacker can attempt to use that credential repeatedly over a long period without knowing the user's password.

Consider two options:

| Property | Static refresh token | Refresh token rotation |
| --- | --- | --- |
| Value used for next refresh | Can keep R1 | Must replace R1 with R2, then R3 |
| When the credential is copied | Both parties can continue using the same secret | The party using the **old value** can be detected |
| Replay detection capability | Requires additional mechanisms | Can detect **reuse** of a consumed token |
| AS state storage requirements | Needs grant/token state | Also needs lineage/version and consumed/revoked state |
| Multi-replica complexity | Relatively lower | Must avoid concurrent use of the same token |
| Lost response error after refresh | Can retry old token depending on policy | Very sensitive: old token may already be invalidated |

The standout security benefit is **reuse detection**. When the AS sees a previously validly used refresh token appear again, this may be a sign that a copy of the refresh token was leaked.

However, **the AS usually cannot determine with certainty** whether the second request came from an attacker or from a legitimate client experiencing a race/retry. Therefore, it is necessary to simultaneously design the application to send refresh requests properly and design the AS policy to respond safely.

## 3. Distinguishing access token, refresh token, and grant

| Component | Where is it sent? | Role | Is it directly affected by rotation? |
| --- | --- | --- | --- |
| **Access token** | Resource Server | Request API access with granted audience/scope | Newly **issued** on refresh, but old access tokens are not implicitly revoked |
| **Refresh token** | Authorization Server token endpoint | Request a new access token without repeating the full authorization flow | **Yes**: the old value is replaced by a new value |
| **Authorization grant** | Held/evaluated by AS | Permission basis from which tokens originate | May be revoked upon reuse/risk per policy |
| **Client authentication credential** | AS at token endpoint | Authenticate confidential OAuth client | **Does not** automatically change just because of refresh rotation |
| **AS login session** | AS / IdP | Login session with the identity provider | Not identical to the refresh family |
| **BFF application session** | Backend/browser | Maps app session to server-stored tokens | Needs synchronization if refresh fails or family is revoked |

**Refresh tokens must not be presented to the Resource Server as a Bearer access token.** The RS receives an opaque access token and may introspect it per RFC 7662; rotation takes place between the **client and the Authorization Server**, not as an RS operation.

An OAuth client may keep access token A1 until expiration or per policy. Refresh token rotation **does not implicitly** invalidate access token A1. When compromise is detected, the AS may choose to revoke related access tokens if that state is supported, though this must be clearly defined.

## 4. Role of each component in rotation

```mermaid
flowchart LR
    U[Resource Owner / User] -->|Đăng nhập và cấp quyền| C[OAuth Client / BFF]
    C -->|Authorization code exchange| AS[Authorization Server]
    AS -->|A1 + R1| C
    C -->|Bearer A1| RS[Resource Server]
    C -->|R1 tại token endpoint| AS
    AS -->|Atomic consume R1, create R2| DB[(Refresh Family Store)]
    AS -->|A2 + R2| C
    RS -->|Introspect opaque A2| AS
```

The **Client** must protect the current refresh token, allow only one meaningful refresh request at a time for the same session/family, and store new tokens securely.

The **AS** must authenticate/authorize the client, verify the grant, verify that the refresh token has the right type and has not been used, perform **atomic** rotation, and detect reuse per policy.

The **Token state store** must retain sufficient lineage/consumed/version information so it does not forget that an old token was already used, even when multiple AS instances process concurrently.

The **RS** only checks new/old access tokens for state, time, issuer, audience, scope, and business permissions. The RS must not treat an access token as valid just because the client recently refreshed successfully.

## 5. Relevant OAuth standards

### RFC 6749 — Refreshing an Access Token

[RFC 6749, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6) describes how a client presents a refresh token at the token endpoint to request a new access token. The AS verifies the client when required, checks that the refresh token was issued to that client, and then may issue a **new refresh token**. If the AS issues a new refresh token, the client must **discard the old refresh token and replace it with the new value**.

### RFC 9700 — OAuth 2.0 Security Best Current Practice

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) updates modern OAuth security practices. For **public clients issued refresh tokens**, the AS must use replay-detection measures such as **sender-constrained refresh tokens** or **refresh token rotation**. These mechanisms can be combined when required by the threat model.

Rotation is a mechanism for detecting refresh token reuse: the AS stores relationship information between issued tokens and invalidates the previous token when issuing the next; when an old token is presented again, the AS can detect the risk and **revoke the current refresh token** of the family.

### RFC 7009 — Token Revocation

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) describes how a client requests token revocation. **Rotation** is typically a normal part of the refresh flow; **revocation** is proactively invalidating a credential/grant per policy. When refresh token reuse is detected, the AS may apply revocation to the related family/grant.

### RFC 7662 — Token Introspection

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) helps the RS check an opaque **access token** via `active` and metadata. This is not a refresh token rotation protocol. The token endpoint refresh and the introspection endpoint are two different interfaces.

**Key takeaway:** RFC 6749 allows issuing a new refresh token; RFC 9700 establishes appropriate replay-protection requirements in the cases above. One cannot simply look at an old RFC 6749 example and assume static refresh tokens are a safe choice for every public client today.

## 6. When does a client have a refresh token?

Not every OAuth grant and client receives a refresh token.

| Client type or flow | Can it have a refresh token? | Notes |
| --- | --- | --- |
| Authorization code flow with confidential backend/BFF | Possible, per AS/policy | Tokens are stored server-side and protected |
| Native app with authorization code + PKCE | Possible, when allowed by AS | App must not be treated as a trusted holder of a static client secret |
| SPA public client | Possible per AS policy | Must pay special attention to protecting tokens from malware/XSS; rotation or sender constraint per BCP |
| Client credentials grant | Usually **should not** issue refresh tokens | RFC 6749 states a refresh token **SHOULD NOT** be included in a client credentials response |
| Legacy Implicit flow | Should not be a new design for this problem | See modern security practices, prefer code + PKCE |
| Token exchange per RFC 8693 | Depends on specific response/permission | Do not infer that every exchanged token comes with a refresh token |

**Rotation only applies when a refresh token is issued by the AS.** If a `client_credentials` backend has no refresh token, it can request a new access token using appropriate client authentication; that is **issuing a new token**, not refresh token rotation.

For public clients, do not embed a static client secret into the browser/mobile app and treat it as strong client authentication. PKCE protects the authorization code flow but does not replace refresh token replay-prevention measures.

## 7. What is a refresh token family?

A **refresh token family** is an implementation concept representing the lineage of refresh tokens arising from the same authorization/session context, in order to track the current token and consumed tokens.

Example:

```text
Family F-42:
  Grant G-91
  Client storefront-bff
  Subject customer-42
  Device laptop

R1 (generation 1) --consumed--> R2 (generation 2)
                                  |
                                  +--consumed--> R3 (generation 3, CURRENT)
```

A storage model may include:

| Attribute | Example | Role |
| --- | --- | --- |
| `family_id` | `F-42` | Groups related refresh tokens |
| `grant_id` | `G-91` | Permitted authorization grant |
| `client_id` | `storefront-bff` | Client authorized to use the family |
| `subject_id` | `customer-42` or null | Subject if applicable |
| `current_token_id` | `R3-internal` | Latest member |
| `generation` | 3 | Linear version |
| `family_revoked_at` | null | Whole-family revocation if any |
| `absolute_expires_at` | timestamp | Maximum family lifetime per policy |
| `idle_expires_at` | timestamp or nullable | Inactivity limit if applied |
| `version` | 3 | Optimistic locking / concurrency |
| `last_rotated_at` | timestamp | Operational observability |

Each refresh token record also has `lookup_key`, `issued_at`, `consumed_at`, `revoked_at`, `parent_token_id`, `expires_at` if required by policy.

**Family is a governance model**, not a mandatory field in a standard OAuth response. A normal client only needs to hold the **latest refresh_token**; it does not need to know the internal family ID or generation.

## 8. State machine of a refresh token

```mermaid
stateDiagram-v2
    [*] --> Issued: Cấp refresh token
    Issued --> Current: Được chọn là token hiện hành
    Current --> Consumed: Refresh thành công và được thay
    Current --> Revoked: Logout, compromise, family revoked
    Current --> Expired: Tới hạn hoặc quá idle window
    Consumed --> ReuseDetected: Bị trình lại
    Consumed --> Purged: Hết retention
    ReuseDetected --> FamilyRevoked: Chính sách xử lý replay
    Revoked --> Purged: Hết retention
    Expired --> Purged: Hết retention
    FamilyRevoked --> Purged: Theo retention
    Purged --> [*]
```

The diagram is a **logical model**, not a requirement that the AS store the exact enum shown.

Several important **design invariants**:

1. At any point in time, a linearly designed family has only **one current refresh token**.
2. A **consumed** refresh token must not return to the current state.
3. A successful refresh **does not automatically elevate scope/audience** beyond the approved grant.
4. If the grant/client/family is revoked, subsequent refreshes must not issue new tokens.
5. Do not resurrect old refresh tokens from cache or backups.
6. Do not rely on a replica reading stale state to accept an already-used token.

A refresh token family revoked due to reuse should generally require **new authorization** per policy, rather than minting R4 from old R1/R2.

## 9. End-to-end refresh token rotation flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant S as Token/Family Store
    participant RS as Resource Server

    C->>AS: Authorization code exchange hợp lệ
    AS->>S: Lưu grant, access A1, refresh R1
    AS-->>C: A1 + R1
    C->>RS: Bearer A1
    Note over C: A1 sắp hết hạn
    C->>AS: POST /token, grant_type=refresh_token, R1
    AS->>S: Kiểm R1 CURRENT, grant/client active
    AS->>S: Atomic consume R1 + issue R2 (+ A2)
    S-->>AS: Commit thành công
    AS-->>C: access_token=A2, refresh_token=R2
    C->>C: Thay R1 bằng R2, lưu an toàn
    C->>RS: Bearer A2
    RS->>AS: Introspect A2 nếu opaque
    AS-->>RS: active và metadata hợp lệ theo policy
```

The critical step at the AS is **atomic consume-and-replace**. If two requests both use R1, only one valid path is permitted to become the next rotation result; the other path must be handled as a **replay/concurrency event** per policy.

The client must update **both the access token and the refresh token** consistently. If the client saves A2 yet forgets R2, it can continue calling the API during A2's lifetime, and then fail to refresh once A2 expires.

**Do not send refresh tokens to the RS.** The RS only needs to receive the access token and verify the request's audience/scope/permissions; refresh tokens always go to the AS token endpoint.

## 10. HTTP example: using R1 to obtain A2 and R2

Example for a confidential client registered with `client_secret_basic`:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<R1-secret>
```

The AS authenticates the client and checks that the refresh token was issued to that client, the family/grant is not revoked, the expiration is valid, and R1 is not consumed.

Illustrative successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<A2-opaque>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<R2-opaque>",
  "scope": "orders:read"
}
```

In rotation, **the client must replace R1 with R2**. Values in angle brackets are placeholders, not real tokens.

Points to distinguish:

- `expires_in` describes the lifetime of the issued **access token**, not automatically the refresh token/family lifetime.
- Standard OAuth responses are not required to expose `family_id`, `generation`, `consumed_at`, or `idle_expires_at`.
- The token endpoint may use another client authentication method (mTLS, `private_key_jwt`) per registration; HTTP Basic is not mandatory.
- The AS must not grant a broader scope than already approved simply because the client refreshed; if the client requests a new scope, scope-restriction rules must be followed.
- If a request repeats R1 after success, it **is not a new valid refresh**.

## 11. Data the AS needs to store to detect reuse

If the AS **immediately deletes R1 after issuing R2**, a reappearance of R1 may simply look like "token does not exist". The AS loses the ability to distinguish an unknown token from a **consumed token in a valid family**.

To detect reuse, the AS typically keeps information about old tokens for a sufficiently long window:

```text
refresh_token_lookup:
  HMAC(K, R1) -> record { family=F42, consumed_at=10:14, generation=1 }
  HMAC(K, R2) -> record { family=F42, consumed_at=null, generation=2 }

refresh_family:
  id=F42, current_token_id=R2, revoked_at=null, version=2
```

A token lineage table, token hash+status, or equivalent state storage mechanism can be used. What matters is that the AS can identify **which token was previously issued/consumed**, not that it needs to keep the raw refresh token.

Several principles:

- Refresh tokens are generated from a **CSPRNG with sufficient entropy**; do not use sequential IDs.
- With opaque tokens, the AS can store an **HMAC/digest lookup** instead of the raw bearer credential.
- Retain the consumed marker at least for a **detection horizon** matching family lifetime/retention; do not purge immediately at random.
- Bind lookups by client/grant/tenant and use a lookup key with key versioning.
- Protect family metadata because it can reveal sessions, devices, and security history.
- When a family is revoked, all paths issuing access/refresh tokens from the family must check fresh state.

Do not rely on `token_type_hint` or a string prefix to determine credential type without storage/policy verification.

## 12. Example PostgreSQL schema for a rotation family

A relational model for study:

```sql
CREATE TABLE refresh_families (
  family_id            UUID PRIMARY KEY,
  grant_id             UUID NOT NULL,
  client_id            TEXT NOT NULL,
  subject_id           TEXT NULL,
  current_token_id     UUID NULL,
  generation           BIGINT NOT NULL DEFAULT 0,
  version              BIGINT NOT NULL DEFAULT 0,
  revoked_at           TIMESTAMPTZ NULL,
  absolute_expires_at  TIMESTAMPTZ NOT NULL,
  idle_expires_at      TIMESTAMPTZ NULL,
  last_rotated_at      TIMESTAMPTZ NULL
);

CREATE TABLE refresh_tokens (
  token_id             UUID PRIMARY KEY,
  family_id            UUID NOT NULL
                       REFERENCES refresh_families(family_id),
  parent_token_id      UUID NULL,
  lookup_key           BYTEA NOT NULL UNIQUE,
  lookup_key_version   SMALLINT NOT NULL,
  generation           BIGINT NOT NULL,
  issued_at            TIMESTAMPTZ NOT NULL,
  expires_at           TIMESTAMPTZ NOT NULL,
  consumed_at          TIMESTAMPTZ NULL,
  revoked_at           TIMESTAMPTZ NULL,
  UNIQUE (family_id, generation)
);

CREATE INDEX refresh_tokens_family_idx
  ON refresh_tokens(family_id);
```

This is an **illustrative schema**, not yet including all foreign keys, tenant scoping, constraints on `current_token_id`, client configuration, sender binding, audit, partitioning, migration, and retention.

`family.current_token_id` is an internal pointer to the current member. It must be ensured that the token row and family row are updated **in the same transaction** or an equivalent linearizable mechanism. If token R2 is inserted without yet marking R1 used or updating the family, two tokens could both be considered current.

**Do not use a unique index based on user ID** to assume each person has only one refresh token. One user can have multiple clients, grants, devices, and independently authorized sessions.

## 13. How to perform atomic rotation updates

A PostgreSQL strategy typically uses **row-level locking by family** and updates tokens in the same transaction.

Transaction pseudocode:

```sql
BEGIN;

-- 1. Tìm family của refresh token qua HMAC lookup bên ngoài transaction
--    chỉ để xác định candidate family_id; dữ liệu quyết định phải đọc lại
--    dưới transaction/lock có tính nhất quán.
SELECT family_id
FROM refresh_tokens
WHERE lookup_key = :presented_lookup_key;

-- 2. Serial hóa tất cả refresh trên family.
SELECT family_id, current_token_id, version, revoked_at,
       absolute_expires_at, idle_expires_at
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

-- 3. Đọc lại refresh record và grant/client policy đáng tin.
SELECT token_id, generation, consumed_at, revoked_at, expires_at
FROM refresh_tokens
WHERE lookup_key = :presented_lookup_key;

-- 4. Nếu token CURRENT và hợp lệ:
UPDATE refresh_tokens
SET consumed_at = :now
WHERE token_id = :current_token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

INSERT INTO refresh_tokens (
  token_id, family_id, parent_token_id, lookup_key,
  lookup_key_version, generation, issued_at, expires_at
) VALUES (
  :new_token_id, :family_id, :current_token_id, :new_lookup_key,
  :key_version, :next_generation, :now, :new_refresh_exp
);

UPDATE refresh_families
SET current_token_id = :new_token_id,
    generation = :next_generation,
    version = version + 1,
    last_rotated_at = :now
WHERE family_id = :family_id;

-- 5. Ghi opaque access-token state/outbox nếu mô hình yêu cầu.
COMMIT;
```

**This is not standalone runnable SQL.** Client/grant checks, token/family status, `expires_at`, `current_token_id`, verifying `UPDATE` affected exactly one row, unique constraints, and reuse decisions must be executed in application code and the transaction. The `INSERT`/`UPDATE` part must not run after any mandatory check fails.

### Core checks inside the transaction

```text
presented_token exists
AND presented_token.family == locked_family.id
AND family.revoked_at IS NULL
AND grant/client policy valid
AND now < min(token.expires_at, family.absolute_expires_at)
AND (idle deadline absent OR now < idle deadline)
AND presented_token.consumed_at IS NULL
AND presented_token.revoked_at IS NULL
AND presented_token.id == family.current_token_id
```

The time/idle limits are **implementation policies**, not a list of mandatory fields in RFC 6749. If the AS has a sender constraint, the proof matching the token/client under that method must be verified before issuing new tokens.

### The atomic access token issue

If the access token is an **opaque reference token**, issuing A2 may require writing access token state in the **same transaction or same safe commit mechanism** as R2. Do not return A2/R2 to the client before the AS has a reliable basis to store and look them up.

## 14. AS pseudocode: rotating a refresh token and detecting reuse

The following example only illustrates logic, not a complete OAuth library:

```javascript
async function rotateRefreshToken(req, deps) {
  const caller = await deps.authenticateOrIdentifyClient(req);
  const presented = req.refreshToken;

  if (typeof presented !== "string" || presented.length === 0) {
    throw deps.oauthError("invalid_request");
  }

  const lookup = deps.hmacLookupRefresh(presented);
  const candidate = await deps.findRefreshCandidate(lookup);

  // Không tiết lộ token không tồn tại hay thuộc client khác.
  if (!candidate) throw deps.oauthError("invalid_grant");

  return deps.transaction(async tx => {
    // Serial hóa thao tác trong một family trên writer authoritative.
    const family = await tx.lockRefreshFamily(candidate.familyId);
    const token = await tx.getRefreshTokenForUpdate(lookup);
    const grant = await tx.getGrantAndClientPolicy(family.grantId);

    if (!token || token.familyId !== family.id) {
      throw deps.oauthError("invalid_grant");
    }

    if (!deps.clientMayUseFamily(caller, family, grant)) {
      throw deps.oauthError("invalid_grant");
    }

    // Đọc trạng thái mới sau khi khóa: candidate có thể đã stale.
    if (token.consumedAt != null || token.id !== family.currentTokenId) {
      // Ghi revocation/compromise event và commit trước khi trả lỗi.
      // Cần cơ chế chuyển trạng thái không bị rollback do exception.
      await tx.markFamilyCompromised(family.id, "refresh_reuse");
      return { outcome: "reuse_detected" };
    }

    const now = deps.nowSeconds();

    if (
      family.revokedAt != null ||
      token.revokedAt != null ||
      now >= token.expiresAt ||
      now >= family.absoluteExpiresAt ||
      (family.idleExpiresAt != null && now >= family.idleExpiresAt) ||
      !grant.usable
    ) {
      return { outcome: "invalid_grant" };
    }

    await deps.verifySenderConstraintIfRequired(req, token, family);

    const nextRefresh = deps.createRandomRefreshToken();
    const nextRefreshId = deps.createInternalRefreshTokenId();
    const nextAccess = deps.createRandomOpaqueAccessToken();

    await tx.markRefreshConsumed(token.id, now);
    await tx.insertRefreshToken({
      tokenId: nextRefreshId,
      familyId: family.id,
      parentTokenId: token.id,
      generation: family.generation + 1,
      lookupKey: deps.hmacLookupRefresh(nextRefresh),
      expiresAt: deps.calculateNewRefreshExpiry(family, now)
    });
    await tx.updateFamilyCurrentToken(
      family.id, nextRefreshId, family.generation + 1, now
    );
    await tx.insertAccessTokenMetadata(nextAccess, grant, caller, now);
    await tx.enqueueRotationAuditEvent(family.id);

    return {
      outcome: "rotated",
      accessToken: nextAccess,
      refreshToken: nextRefresh,
      expiresIn: deps.accessTokenTtlSeconds
    };
  });
}
```

**Important:** `current_token_id` in the family only stores the **internal ID `nextRefreshId`**, not the raw refresh token. `nextRefresh` only exists on the protected token-issuance path so the AS can create the HMAC lookup and return the secret to the client after the transaction commits. The APIs here are all illustrative.

### How to handle the outcome?

After the transaction **commits**:

```javascript
async function refreshEndpoint(req, deps) {
  const result = await rotateRefreshToken(req, deps);

  if (result.outcome === "reuse_detected") {
    throw deps.oauthError("invalid_grant");
  }
  if (result.outcome === "invalid_grant") {
    throw deps.oauthError("invalid_grant");
  }

  return {
    access_token: result.accessToken,
    token_type: "Bearer",
    expires_in: result.expiresIn,
    refresh_token: result.refreshToken
  };
}
```

The pseudocode must be implemented with a transaction API that **commits state changes before throwing an OAuth error**. If a transaction callback automatically rolls back on exception, throwing `invalid_grant` **immediately after** `markFamilyCompromised` would inadvertently erase the compromise marker. Hence the example returns an outcome so the controller translates it into an HTTP error **after commit**.

The code does not include a credential parser, auth method, BFF session CSRF, DPoP/mTLS proof anti-replay, grant consent, rate limiting, audit privacy, keyring rotation, or multi-region concurrency. Those components must be verified in real implementation.

## 15. How does reuse detection work?

An attacker has a copy of R1 and the legitimate client also holds R1. Whichever uses R1 first may receive R2. The other party using R1 afterwards will present a token that is **already consumed**.

```mermaid
sequenceDiagram
    autonumber
    participant Legit as Client hợp lệ
    participant Att as Attacker có bản sao R1
    participant AS as Authorization Server
    participant S as Family Store

    Att->>AS: Refresh với R1 bị đánh cắp
    AS->>S: R1 current -> consume + cấp R2
    AS-->>Att: A2 + R2
    Legit->>AS: Refresh bằng R1 cũ
    AS->>S: R1 consumed; reuse detected
    S-->>AS: Family F bị đánh dấu compromised/revoked
    AS-->>Legit: invalid_grant
    Note over Att,Legit: R2 không được tiếp tục refresh theo policy
```

The reverse order can also happen: the legitimate client refreshes first, and the attacker uses R1 afterwards; the AS detects reuse when the attacker sends the request.

**The AS cannot know for sure who the attacker is just from seeing R1 reused.** Therefore, a typical response is to **revoke the current refresh token** or the entire family, requiring the client to perform new authorization. This limits the time an attacker can continue obtaining access tokens.

Things to keep in mind:

- Access tokens issued before the family was revoked **may still be active** until expiration or until policy revokes them; faster blocking requires linking to grant/introspection.
- Reuse detection does not prevent the **attacker's first use** if the attacker possesses R1 and there is no sender constraint.
- If the attacker continuously steals the **latest refresh token value** from the same compromised process, rotation alone does not replace runtime protection measures.
- The AS needs to retain history of consumed tokens to recognize reuse, rather than storing only a single current R pointer.
- Do not reveal via public responses which family a token belongs to or how many devices exist.

## 16. How does reuse differ from duplicate legitimate requests?

This is the most painful scenario during implementation:

```text
Client có R1.
Request A dùng R1 -> AS cấp R2 và consume R1.
Request B gần như đồng thời cũng dùng R1.
AS nhận B sau A -> R1 đã consumed -> reuse detected.
```

Request B can be caused by:

- Two tabs both needing to refresh.
- Two HTTP requests in the same tab both encountering an expired access token.
- Two BFF replicas handling requests for the same session.
- Automatic retry by an HTTP client after timeout.
- A worker job and a user request sharing the same refresh token.
- An attacker having a copy of the token.

**The AS cannot assume by default that "the second request is definitely harmless"**, because that could allow an attacker to evade reuse detection. On the other hand, the client needs to be designed to **avoid sending multiple refresh requests with the same token**.

A classification table:

| Source of second use | Definitely an attacker? | Suggested policy |
| --- | --- | --- |
| Two BFF replicas sending R1 concurrently | No | Fix concurrency on client; AS keeps detection mechanism |
| Browser retrying R1 due to lost response | No | Redesign retry, avoid blind replay |
| R1 sent from a context failing sender binding | Evidence of wrong constraint | Reject, log event, and handle per policy |
| Consumed token re-presented after a long time | Strong signal of replay/client bug | Revoke family/current token per policy |
| Old R1 sent because session restore rolled back data | May be a DR error | Do not reopen R1; handle session/re-authorize |

**Family revocation may disrupt legitimate sessions**, but this is a known security trade-off in replay detection.

## 17. Client single-flight: one refresh at a time

In a JavaScript client running within a single process, requests needing a refresh can be coalesced into **one Promise**:

```javascript
class TokenRefreshCoordinator {
  constructor(refreshTransport, tokenStore) {
    this.refreshTransport = refreshTransport;
    this.tokenStore = tokenStore;
    this.inFlight = null;
  }

  async getFreshAccessToken() {
    const current = await this.tokenStore.read();
    if (current && !current.accessTokenNeedsRefresh()) {
      return current.accessToken;
    }

    if (!this.inFlight) {
      this.inFlight = this.rotateAndPersist();
    }

    try {
      return await this.inFlight;
    } finally {
      this.inFlight = null;
    }
  }

  async rotateAndPersist() {
    const current = await this.tokenStore.read();

    const result = await this.refreshTransport.exchange({
      grant_type: "refresh_token",
      refresh_token: current.refreshToken
    });

    // Cần ghi A2/R2 nhất quán; không lưu A2 rồi quên R2.
    await this.tokenStore.replaceAtomically(current.version, {
      accessToken: result.access_token,
      refreshToken: result.refresh_token,
      accessExpiresAt: result.accessExpiresAt
    });

    return result.access_token;
  }
}
```

**Very important limitation:** `inFlight` only protects **a single JavaScript instance**. Two different pods/replicas can still send R1 at the same time. Additionally, the example assumes the client actually receives a new refresh token; if the AS does not return a new refresh token, this is not the rotation flow described.

With multiple replicas, a **distributed lock/lease or single-flight per session/family** is needed before sending a request to the AS. The lock must be tied to the current token version; after acquiring the lock, the process must **re-read** the latest token copy.

## 18. Race condition in a multi-replica BFF

Example of two BFF instances handling the same session:

```mermaid
sequenceDiagram
    autonumber
    participant A as BFF Replica A
    participant B as BFF Replica B
    participant DB as Encrypted Session Store
    participant AS as Authorization Server

    A->>DB: Đọc R1 và session version=3
    B->>DB: Đọc R1 và session version=3
    A->>DB: Acquire lock session
    DB-->>A: Lock granted
    B->>DB: Acquire lock session
    Note over B: Chờ, không gọi AS với R1
    A->>AS: Refresh R1
    AS-->>A: A2 + R2
    A->>DB: Atomic replace R1->R2; version=4
    A->>DB: Release lock
    DB-->>B: Lock granted
    B->>DB: Đọc lại session version=4, R2
    B->>B: Sử dụng A2 hoặc quyết định refresh tiếp nếu cần
```

A safe implementation usually needs:

1. **Lock before calling the AS**, not only after receiving the response.
2. Use a **fencing token/lease version** so an instance that lost its lease cannot overwrite the new token.
3. After entering the critical section, re-read the current state.
4. If the access token was already refreshed by another replica, use the new token instead of refreshing again.
5. Write access+refresh tokens+version **atomically**.
6. Clean up the lock in all branches while avoiding releasing another owner's lock.
7. Monitor lock hold duration, crashes between refresh and commit, timeouts, and unknown states.
8. If storage rolled back or consistency is insufficient, **do not** use old R1 to "fix" it by repeatedly refreshing.

### Why is CAS after the response not enough?

Suppose A and B both send R1 to the AS and only then do `compare-and-swap` when writing to the DB. Even if only A saves R2 successfully, the AS already received B reusing R1 and may treat it as a replay and revoke the family. **CAS must accompany pre-request coordination**, and cannot replace it.

## 19. Lost response error after the AS has rotated

Scenario:

```text
10:00:00  BFF gửi refresh R1.
10:00:01  AS commit: R1 consumed, R2 current.
10:00:02  Response A2/R2 bị mất do mạng timeout.
10:00:03  BFF chỉ còn R1.
```

The BFF **does not know for sure** whether the AS committed or not. If it resends R1 blindly, the AS may detect reuse and revoke the family, causing the user to lose their session.

Design choices:

- **Conservative, simple:** treat the refresh outcome as uncertain, invalidate the session/send the user back to the authorization flow when no valid refresh token remains.
- **AS-supported idempotent refresh mechanism:** only use when an extended protocol has proof bound to the same caller, anti-replay, short lifetime, and clear rules. Do not invent a mechanism allowing R1 to keep refreshing multiple times.
- **Sender-constrained refresh token** when appropriate: reduces the risk of an attacker presenting the token, though it does not by itself completely solve lost responses.
- **BFF designed with queue/lease and recovery policy:** check session state to see whether a new token was already saved by another replica before concluding.

**Do not arbitrarily enable a "30-second grace period allowing R1 reuse"**. A window accepting old tokens can weaken replay detection; consider it only when the AS has a security design thoroughly reviewed for caller binding, replay, identity, and idempotency. Even when a bounded exception exists, check whether it complies with the system's RFC 9700 requirements.

### Client HTTP retry

Many SDKs automatically retry idempotent requests on timeout. However, `POST /token` with refresh token rotation **cannot be assumed idempotent**. HTTP retry policies must recognize request types and uncertain commit states.

If the client receives `invalid_grant` after sending R1, do not repeat the request infinitely. Categorize possible reuse, revoked family, expired, or other policy without probing state via detailed messages.

## 20. Storing tokens safely on the client/backend

Refresh tokens are **high-sensitivity credentials**. In an opaque-token system, both access tokens and refresh tokens can be random strings; being "opaque" does not make plaintext storage safe.

| Storage location | Approach | Risks to address |
| --- | --- | --- |
| **Confidential backend** | Memory cache or encrypted token store | Memory, log, DB, backup leaks; refresh concurrency |
| **BFF** | Encrypted refresh token bound to session ID | Session fixation, CSRF, cookie leaks, tenant mix-up |
| **Native app** | Platform secure storage/OS keystore | Compromised device, OS backups |
| **SPA browser** | Limit refresh tokens if unnecessary; use appropriate flows/defenses | XSS and same-origin malware can steal tokens |
| **Authorization Server** | Hash/HMAC lookup, family metadata, and consumed markers | DB exposure, key rotation, consistency |
| **Resource Server** | Do not store client refresh tokens | Do not accept refresh tokens as access tokens |

For a backend that needs to send R2 again, **storing only a hash of R2 is not enough**: it must be able to recover the raw token to present to the AS. If persisted, use **authenticated encryption** with keys protected via KMS/secret manager, tenant/session binding, versioning, and audit. An AS that only needs to verify tokens can store a one-way HMAC/digest.

Do not log `refresh_token` in `POST /token` bodies, HTTP logs, traces, APM, crash dumps, or analytics. Refresh tokens in browser `localStorage` are vulnerable if same-origin scripts are compromised; a BFF can avoid exposing tokens directly to the browser, though the BFF must still protect session cookies, CSRF, and backend permissions.

## 21. New and old access tokens after rotation

The R1 -> R2 refresh typically issues A2. However, **A1 is not automatically revoked** just because the AS rotated the refresh token.

```text
A1: exp=10:15, aud=Orders, scope=orders:read
R1: consumed tại 10:14
A2: exp=10:29, aud=Orders, scope=orders:read
R2: current

10:14:30:
  A1 có thể còn active cho tới 10:15 (nếu không bị revoke).
  A2 có thể active nếu grant/policy đã phê duyệt.
  R1 không được dùng để refresh nữa.
```

If the AS detects R1 reuse at 10:16, policy may:

- Revoke R2 or the entire refresh family.
- Revoke the authorization grant if risk is sufficiently high.
- Revoke access tokens already issued from the grant if the system supports state checking.
- Force the user to perform reauthentication/reauthorization.
- Emit alerts and review anomalous events by session.

**The impact on old access tokens must be explicitly documented**. If the RS uses opaque tokens via introspection, the AS can make A1/A2 `active:false` when the grant is revoked; however, an RS caching `active:true` may not see the change immediately.

Do not use "R1 is consumed" as a reason to automatically return `active:false` for all access tokens if that is not the policy. Also do not allow issuing A3 from a revoked family just because R2 is still in the database.

## 22. Preserving or narrowing scope and audience on refresh

The refresh flow **is not an opportunity for privilege escalation**. The AS must bind the refresh token to the approved client/grant and scope/resource.

Example:

```text
Grant G:
  client_id = storefront-bff
  scope     = orders:read
  audience  = Orders API

Refresh R1:
  thuộc G, chỉ xin token phù hợp G.

Không được:
  dùng R1 để xin payments:write cho Payments API
  nếu không có grant/approval mới.
```

If the client requests a narrower scope in a refresh request, the AS may issue a more restricted token according to RFC 6749 rules; it must not increase scope beyond what was originally granted. Audience/resource must also be checked against grant constraints and AS policy.

At the RS, even if A2 is an opaque token active via introspection, it still must check:

- Trusted AS issuer.
- Audience matching the current RS.
- Scope suitable for the action.
- `exp`, `nbf`, and time conditions.
- Sender binding when present.
- Owner/tenant/ACL permissions on the specific resource.

Rotation does not replace those checks.

## 23. Sender-constrained refresh tokens versus rotation

For public clients, RFC 9700 requires replay protection by **binding the token to the presenter** or **rotation** (and they can be combined).

**Sender-constrained refresh tokens** mean that merely possessing the R1 string is not enough to use it: the client must also prove possession of the appropriate key/certificate. Related mechanisms:

- **mTLS:** binding to a certificate when the client/network model fits.
- **DPoP (RFC 9449):** proof-of-possession using an asymmetric key in the application, checking method/URI/time/`jti` per the protocol.
- Equivalent mechanisms supported by the AS that satisfy security requirements.

| Mechanism | What risk does it reduce? | What limitations remain? |
| --- | --- | --- |
| Rotation | Detects when a consumed token is re-presented | First use by an attacker can succeed; prone to races |
| Sender constraint | Prevents an attacker with only the token string from using it without proof | If an attacker also compromises the key/runtime, the binding can still be abused |
| Rotation + sender constraint | Two-layer defense | Adds complexity for proofs, key lifecycle, and state |
| Short token lifetime | Reduces credential usage window | Does not stop an attacker during the valid window |
| Family/grant revocation | Stops refreshes and can block access tokens per policy | Depends on propagation/RS cache |

**Do not equate PKCE with DPoP or client authentication.** PKCE protects the authorization code exchange; it does not automatically bind all subsequent uses of the refresh token to the same device.

If sender-constrained tokens are used, the AS must ensure rotation/reuse logic does not skip proof verification; a refresh token with a valid sender binding on one client typically cannot be used elsewhere just by copying the string.

## 24. Limiting the lifetime of a refresh token/family

A refresh token should not become **permanent** access rights just because each rotation issues a new token.

A design may use:

| Lifetime | Meaning | Illustrative example |
| --- | --- | --- |
| **Absolute lifetime** | Final deadline of the family/grant, regardless of how many times refreshed | 30 days from authorization |
| **Idle timeout** | Family becomes invalid if unused for a specified period | 7 days without refresh |
| **Per-token lifetime** | Expiration of an individual refresh token member | Per AS policy |
| **Access token lifetime** | Expiration of A1, A2 accepted by RS | 15 minutes |
| **Session lifetime** | App/AS session expiration, which may differ from grant | Per product policy |

These are **illustrative choices**, not mandatory OAuth values. For a family with an absolute lifetime, rotation **must not automatically reset** the end mark to "30 days from each refresh" if policy sets an absolute cap from the start.

Example:

```text
Grant approved:          2030-01-01 10:00 UTC
Family absolute expiry:  2030-01-31 10:00 UTC
Last refresh:            2030-01-30 09:00 UTC

AS cấp R_next ngày 30/01:
  R_next không được vượt absolute expiry ngày 31/01
  nếu policy của family là absolute lifetime 30 ngày.
```

An idle window is usually updated after a successful refresh per policy. Do not count "activity" from repeated requests using a consumed token or replay attempts.

**Lifetimes can still be constrained by consent/grant/session and client policy.** When those are revoked, a refresh token must not extend access just because absolute expiry has not been reached.

## 25. Revocation, logout, and family invalidation

Rotation is typically normal operation. When a user logs out or an incident occurs, separate **revocation** may be needed.

| Event | Action the AS may need |
| --- | --- |
| User logs out from one device | Revoke that device's refresh family/session per policy |
| User logs out from all devices | Revoke multiple families/grants associated with the subject |
| Refresh token R1 is reused | Revoke active refresh token/family, require new authorization |
| Client credential leaked | Rotate client credential, evaluate issued tokens/grants |
| Grant/consent revoked | Disallow related families from continuing to refresh |
| Account locked | Check policy and invalidate related grants/tokens |
| R2 reaches absolute lifetime | Do not issue R3, client needs appropriate authorization |
| BFF deletes session cookie | End BFF session; may need to call revocation at AS separately |

**Deleting a refresh token in local storage does not automatically revoke the token at the AS.** If an attacker already has a copy, the AS may still treat it as valid until policy revokes/expires it or reuse detection triggers.

According to RFC 7009, when revoking a refresh token, an AS supporting access-token revocation **should** invalidate access tokens derived from the same authorization grant under specified conditions. Affected tokens and the lag visible to the RS must be defined in policy, especially when the AS/RS uses caching.

## 26. Distributed environments: multi-region, caching, and consistency

An AS with multiple replicas/regions easily encounters situations like:

```text
AS Region A đọc R1 CURRENT.
AS Region B đồng thời cũng đọc R1 CURRENT.
Hai region đều cố cấp R2 và R2'.
```

If the decision path relies on a **stale read replica** and then writes without atomic serialization, the same R1 can be used twice. Solutions may include:

1. **Single authoritative writer** per family or supported serializable transactions/locks.
2. **Versioned compare-and-swap**; only one valid transaction commits.
3. Read **fresh state** after locking, without relying on prior client/family caches.
4. Unique constraints on lookup key and generation/family.
5. Sufficiently fresh replication for refresh and revocation decisions.
6. Avoid split-brain: two regions must not concurrently issue tokens from the same family as two independent sources.
7. Fencing mechanisms when switching leader/primary after an incident.
8. Monitor stale reads, transaction conflicts, and token family replays.

**Do not cache "R1 valid" and allow refresh without checking the latest committed state.** Unlike the RS caching access token introspection per TTL, token endpoint refresh needs **consume-once** semantics with strong consistency at the family scope.

If there is a database outage and the AS cannot verify the family, **do not issue R2 based on untrusted cached data**. That is an infrastructure error; fail closed rather than "letting the token continue to work" by skipping rotation.

## 27. Backup/restore: never resurrect old refresh tokens

This is a special risk of rotation:

```text
10:00  Snapshot DB: R1 CURRENT.
10:05  Client refresh R1 -> R2; AS ghi R1 CONSUMED, R2 CURRENT.
10:10  DB bị sự cố; hệ thống restore snapshot 10:00.
10:11  Nếu không replay transaction 10:05:
       R1 có thể bị xem CURRENT trở lại.
```

Consequences can be:

- An attacker holding R1 can request new access tokens.
- The system loses the ability to detect replay of R1.
- R2 held by the legitimate client cannot be looked up; the client has to log in again.
- Grants/revocations may also be rolled back to pre-incident state.

Measures:

- **WAL/PITR** or sufficiently durable transaction logs to recover recent consume/issue events.
- **Refresh family/revocation journal** with proper ordering and durability.
- **Restore gate** checking watermarks and family versions before opening the token endpoint.
- **Family/authorization epoch** protected against rollback.
- When rotation history cannot be proven, **revoke/invalidate the affected cohort** and require new authorization per policy.
- Fence the old primary and clear stale caches before cutover.

Do not reset refresh token lifetimes on restore and do not rely on an old snapshot to confirm R1 is still valid. Being SQL-consistent on restore **is not enough** if it loses security-relevant consumed/revoked history.

## 28. OAuth errors at the token endpoint

Several cases:

| Situation | Nature | Handling |
| --- | --- | --- |
| Refresh token right, current, grant/client valid | Can rotate | Return new access + refresh after commit |
| Refresh token already consumed | Suspected reuse/race | Per policy revoke current/family, usually return `invalid_grant` |
| Refresh token expired | Cannot issue further | `invalid_grant`, may require login |
| Refresh token belongs to another client | Violates client binding | Do not issue token; appropriate error, do not leak ownership |
| Confidential client authentication wrong | Client not authenticated | `invalid_client` per OAuth mechanism |
| Grant/family revoked | Old token must not be used | `invalid_grant` |
| DPoP/mTLS sender proof invalid | No valid proof of presenter | Do not issue token; error per method/policy |
| AS token store timeout | Family validity unknown | Do not issue token; infrastructure error with controlled retry |
| AS committed yet response lost | Client does not know R2 | Do not blindly retry R1; recovery policy |
| Response has R2 yet BFF failed to save | Old client state, new AS state | Do not replay R1 on its own; resolve session safely |
| Scope/audience change exceeds grant | Privilege escalation not allowed | Reject or restrict per OAuth policy |

**`invalid_grant` is not a guaranteed signal that "an attacker reused the token".** It can be due to expired, revoked, wrong client, wrong grant, or many other reasons. The AS can write internal audits to classify; public error responses should not help an attacker infer family details.

**HTTP 200 with a token response** must only be returned when the refresh request is valid and state has committed per contract. Do not return "provisional success" while a transaction is still pending in the background.

## 29. Observability: detecting replay without logging secrets

Internal audit can record:

```json
{
  "event": "refresh_token_reuse_detected",
  "oauth_client_ref": "storefront-bff",
  "family_ref": "internal-family-f42",
  "grant_ref": "internal-grant-g91",
  "presented_generation": 1,
  "active_generation_at_detection": 2,
  "reason_code": "consumed_refresh_token_reuse",
  "family_state_version": 8,
  "occurred_at": "2030-01-01T10:16:00Z",
  "correlation_id": "req-6f18"
}
```

`family_ref` and `grant_ref` are **internal identifiers**, not raw tokens. Do not log `refresh_token`, `access_token`, client secrets, private keys, or the `Authorization` header.

Important metrics:

- Refresh success/failure rate by client/grant type.
- Reuse detected by family/client (avoid high-cardinality labels).
- Number of families revoked due to reuse.
- Number of race errors from multiple replicas/tabs.
- Token endpoint latency, transaction contention, lock wait time.
- `invalid_grant` errors after timeouts or deploying a new BFF version.
- Failures writing access/refresh tokens atomically at the AS and BFF.
- Sessions losing refresh ability due to lost responses.
- Grant/client revocations, cleanup, absolute/idle expiry.
- Cross-region state divergence, replication lag, restore rollback.

Do not expose details like "when token R1 was consumed, what the user's active R2 is" to unauthorized callers. This data helps attackers track sessions or probe credentials.

### Distinguishing real reuse from application bugs

A sudden spike in reuse detection right after a BFF deployment may be due to a **regression in lock/retry logic**. However, one must not **disable reuse detection** because of this before having a safe alternative. Investigate, fix client concurrency, and evaluate security risk separately.

## 30. End-to-end scenario: multi-replica BFF calling Orders API

Suppose:

```text
Issuer:              https://auth.example.com
Client:              storefront-bff (confidential)
Resource:            Orders API
Audience:            https://api.example.com/orders
Scope:               orders:read
Access token TTL:    15 phút
Refresh token:       Opaque, rotating
Browser session:     Cookie riêng, không chứa raw refresh token
Refresh family:      F-42 cho một phiên laptop
```

### Phase A — Login

The AS completes a valid authorization code flow and issues A1/R1. The BFF encrypts the refresh token in the token store by session, uses client authentication, and protects browser cookies.

### Phase B — Requests near expiry

Two requests to `GET /my/orders` are routed to BFF replicas A and B. Both see A1 nearing expiration. A acquires the distributed lock first and refreshes R1 → A2/R2. B **waits** and then reads the new version to use A2, without sending R1 again.

### Phase C — Access token to the RS

The BFF presents A2 to Orders API. Orders RS introspects A2 using the RS's credential if A2 is an opaque token; checks `active`, issuer, Orders audience, scope `orders:read`, expiry, and order owner/tenant. Refresh token R2 **is never sent to Orders API**.

### Phase D — Detecting a copied token

A request sends R1 after rotation from an unexpected location. The AS verifies R1 is consumed, marks family F-42 compromised per policy, and prevents R2 from continuing to refresh. The BFF is notified to require re-login via a controlled path; it does not attempt to use R1/R2 to mint R3.

### Phase E — Handling current access tokens

If policy also revokes the grant/access tokens, the AS makes A2 inactive; Orders RS stops accepting it when introspection/cache receives the new state. If policy only revokes the refresh family, A2 may remain usable until expiry. Both options need to be documented for product and security.

| Request/scenario | Expected outcome |
| --- | --- |
| BFF refreshes R1 for the first time | A2/R2 issued, R1 consumed |
| Replica B waited on lock | Uses new A2/R2 state, does not send R1 |
| R1 sent again | AS detects consumed token, handles family |
| R2 sent after family revoked | AS does not issue new tokens |
| Browser sends R2 directly to Orders API | Rejected; refresh token is not an access token |
| Orders receives A2 with right audience, scope | Can allow after owner/tenant checks |
| Orders receives A2 with wrong audience or revoked | Rejected |
| AS outage, BFF cannot verify refresh | Do not issue new tokens from old data |
| BFF loses R2 ciphertext after response | Do not blindly replay R1; session must be handled safely |

## 31. Rotation test matrix

| Test case | Expected result |
| --- | --- |
| Refresh token R1 current and valid | AS issues R2, marks R1 consumed atomically |
| Refresh R2 next time | AS issues R3, marks R2 consumed |
| R1 presented again after being consumed | Reuse detection, handles active family per policy |
| Token that never existed | Do not issue token, do not leak token existence |
| Refresh token expired | `invalid_grant` or appropriate response |
| Refresh family revoked | Do not issue access/refresh token |
| Grant revoked yet token record still active | Do not issue token |
| Another client tries using R1 | Do not issue, do not leak owner |
| Confidential client secret wrong | `invalid_client` or corresponding auth error |
| Sender-constrained proof wrong | Do not issue token |
| Scope requested larger than grant | Do not escalate permissions |
| Resource requested with wrong audience | Do not issue token for wrong target |
| Two AS instances both receive R1 | Only one valid rotation succeeds |
| Two BFF replicas both need refresh | Only one request with R1 is sent |
| Client CAS after response without prior lock | Test exposes race; must fix before production |
| BFF loses response after AS commit | Do not blindly retry R1; handle session safely |
| BFF fails to write R2 ciphertext | Do not attempt refresh from already-consumed R1 |
| AS transaction inserting R2 fails | Do not partially consume R1 or return R2 |
| AS writes R2 successfully yet has not written access A2 | Do not return a token that cannot be reliably verified |
| Old token R1 reused when family has R3 current | Revoke/compromise family per policy |
| AS only keeps current token, deletes all consumed | Test confirms insufficient replay detection |
| Refresh at exact absolute expiry | Do not issue further tokens |
| Idle timeout exceeded | Do not issue further tokens |
| Normal refresh before idle deadline | Updates idle policy properly if permitted |
| Access token A1 still unexpired after refresh | Per policy, do not assume A1 is revoked |
| Grant family revoked while RS caches A2 active | Measure lag until RS sees inactive |
| Backup from before R1→R2 restored | Do not resurrect R1; restore gate or invalidate |
| Old HMAC key rotated | Lookup still supports cohort or intentional revocation |
| Logs/metrics of refresh requests | Do not expose raw refresh/access tokens |
| Public client uses refresh token without replay defense | Blocked per security policy |
| AS multi-region split-brain | No two current tokens in the same family |
| HTTP library retries refresh request | Does not replay R1 outside allowed protocol |
| Device logout | Right device's family revoked, other devices per policy |
| Refresh occurs simultaneously with admin revoking grant | Do not issue usable token after committed revocation point |

Tests need to use **simulated clocks**, two or more concurrent transactions, restart/timeout tests, and verify actual state in storage. A "refresh succeeded once" test does not prove race/replay protection.

## 32. Production deployment checklist

### OAuth client and user experience

- [ ] Distinguish access token, refresh token, grant, and client authentication credential.
- [ ] Only request refresh tokens when genuinely needed; do not issue by default for every grant.
- [ ] Store refresh tokens in a protected location, do not log or put in URLs.
- [ ] Replace R1 with R2 immediately upon receiving response, store access+refresh atomically.
- [ ] Do not send refresh tokens to the Resource Server.
- [ ] Single-flight for one process; distributed coordination for multiple replicas.
- [ ] Have explicit handling for post-commit timeouts, lost responses, and ciphertext write failures.
- [ ] Do not blindly retry a consumed refresh token.
- [ ] Logout and session expiration have appropriate family/grant revocation policies.

### Authorization Server and token store

- [ ] Generate refresh tokens with sufficient entropy using CSPRNG.
- [ ] Bind refresh tokens to client, grant, scope, and resource per policy.
- [ ] Store one-way token lookup and sufficient lineage/consumed markers to detect reuse.
- [ ] Only one current refresh token for a linearly designed family.
- [ ] Rotation atomically updates consumed state, new token, family version, and access metadata.
- [ ] Reuse detection revokes active refresh credentials/families per policy.
- [ ] Transaction failures do not issue uncommitted tokens or leave R1 partially consumed.
- [ ] Use a sufficiently strong writer/lock/CAS when there are multiple AS replicas.
- [ ] Protect consumed state across backups, PITR, revocation journals, and restore gates.
- [ ] Do not automatically extend absolute lifetime after each rotation if policy sets an absolute cap.
- [ ] Limit idle lifetime and scope/resource per threat model.
- [ ] Public clients are protected against replay using rotation or sender constraints per RFC 9700.

### Resource Server and operations

- [ ] RS checks opaque access tokens via a trusted AS or unexpired cache.
- [ ] Verify `active`, issuer, audience, scope, expiry, sender binding, and ACLs.
- [ ] Define which access tokens are revoked when a family/grant is invalidated.
- [ ] Bound cache TTL by expiry and revocation propagation requirements.
- [ ] Distinguish `invalid_grant` on refresh from `invalid_token` on RS.
- [ ] Audit reuse/compromise using internal IDs, not raw bearer tokens.
- [ ] Monitor lock contention, lost responses, retries, and family revocations.
- [ ] Have a reauthorization runbook when a family is compromised and when DR loses state.

## 33. Self-check questions

**1. What is refresh token rotation?**

It is the AS issuing a new refresh token after a valid refresh and making the just-used refresh token unusable going forward.

**2. Why have refresh token rotation if the access token already has `exp`?**

Because a refresh token can allow requesting many new access tokens over a long period. Rotation helps detect when a copy of a refresh token is reused.

**3. Client receives A2/R2 after using R1. Next time should it send R1 or R2?**

Send **R2**. R1 must be removed from the client's storage and is already consumed at the AS.

**4. Does rotating R1→R2 automatically revoke A1?**

Not implicitly. The old access token may remain active until `exp` or until revoked by the AS per policy.

**5. Why must the AS keep history of consumed tokens?**

To recognize an old refresh token being presented again and handle replay, instead of treating it as an unknown nonexistent token.

**6. The AS sees consumed R1 sent again. Can it know for sure who the attacker is?**

No. The second request could be an attacker, a client retry, or a race between replicas. Conservative handling and fixing client concurrency logic are needed.

**7. Why is CAS after receiving the refresh response not enough?**

Because two replicas may **both have already sent R1 to the AS** before CAS. Coordination is needed before calling the AS.

**8. If the AS already issued R2 but the response was lost, should the client automatically resend R1?**

No. R1 may already be consumed. A safe recovery policy or a security-reviewed idempotent mechanism supported by the AS is needed.

**9. How must a public client's refresh token be protected against replay?**

Per RFC 9700, use **sender-constrained refresh tokens or refresh token rotation**, optionally combined with other layers per the threat model.

**10. Does `client_credentials` always receive a refresh token?**

No. RFC 6749 states that refresh tokens generally **should not be issued** in this grant's response.

**11. If a family is revoked, can the current R2 be used to request R3?**

No. The AS must check family/grant state on refresh.

**12. R1 was consumed at 10:05, yet restoring a 10:00 snapshot makes R1 current again. What is the risk?**

The system could accept R1 again, creating replay risk. Rotation history must be recovered or the affected cohort invalidated.

**13. Can a refresh token be used directly at Orders API instead of an access token?**

No. Refresh tokens are for the AS token endpoint; the RS only accepts access tokens of the right type/audience.

**14. Does rotation stop an attacker if they also control the BFF process holding R2?**

Not guaranteed. The attacker can grab new tokens or abuse the runtime; process, key, credential protection, and monitoring are required.

**15. Does `invalid_grant` always mean the token was stolen?**

No. It could be due to expired, revoked, token belonging to another client, race, or no longer valid under grant policy.

**16. Why cannot a refresh family be automatically extended forever on every rotation?**

If the system defines an absolute lifetime, rotation must not bypass the maximum limit; granted access must be time-bounded and dependent on grant/policy.

## 34. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6): refreshing access tokens, client authentication, replacing the old refresh token when a new one is issued.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): refresh token protection for public clients, rotation, sender constraints, and replay detection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking refresh/access tokens and impact on grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): verifying opaque access tokens, `active`, and metadata at the RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): protecting bearer access tokens and error responses.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): protecting authorization codes, distinguished from refresh token sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS client authentication and binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and proof-of-possession.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): limiting resource/audience of access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): issuing tokens for downstream contexts, not refresh rotation.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): security practices for clients/grants/tokens, least privilege, and OAuth pitfalls.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing and managing credentials, backups, and rotation.

> **Takeaway:** **Refresh token rotation is the mechanism of "use R1 once to receive R2, then use only R2"**, creating the ability to detect reuse of an old refresh token. A secure design requires **family lineage, consumed markers, atomic transactions, caller/grant binding, concurrency control before HTTP refresh, timeout handling without blind replay, and revocation upon detecting reuse**. Rotation directly affects only the refresh credential; opaque access tokens received by the RS must still be checked for issuer, audience, scope, expiration, introspection, sender binding, and business permissions. The correctness of rotation depends on **sufficiently fresh AS state, non-rollback data, and the client always persisting the current refresh token version**.
