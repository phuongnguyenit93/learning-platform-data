# Reuse Detection

## 1. The Problem: A Refresh Token Used a Second Time

A mobile application has **refresh token R1** and **access token A1**. When A1 is about to expire, the application sends R1 to the **Authorization Server (AS)** to receive **access token A2** and **refresh token R2**. Under the **refresh token rotation** policy, R1 is consumed and can no longer be used to request a new token.

Later, the AS receives another request containing **R1**. There are two possibilities:

- An attacker copied R1 and is trying to exchange it for a token.
- The legitimate Client resent R1 because the previous request timed out, the response was lost on the network, or two refresh processes ran concurrently.

The AS **cannot always determine with certainty** which party is the attacker merely from seeing R1 used again. However, presenting a **refresh token that has already been rotated/consumed** is an important signal: an old credential copy is still being used. The **reuse detection** mechanism helps the AS detect this signal and take mitigation measures according to policy.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this topic is in the **Rotation** chapter. The reuse detection mechanism is part of protecting the **refresh token lifecycle** and relates to **opaque access tokens, RFC 7662 introspection, scope, audience, revocation, caching, and fault tolerance**. Protecting refresh tokens helps reduce the attacker's ability to continuously obtain new access tokens; the RS must still validate existing access tokens according to policy.

> **Key takeaway:** Reuse detection in refresh token rotation is **detecting that a refresh token that has already been replaced or consumed appears in a new refresh request**, and then invalidating the remaining token issuance chain according to policy. It does **not** mean that every repeated use of an **access token** is an attack.

## 2. Concepts That Must Be Distinguished

| Concept | Meaning | Is it inherently dangerous behavior? |
| --- | --- | --- |
| **Access token reuse** | The Client uses the same access token to call an API multiple times before expiration | **No**; a Bearer access token is typically used across multiple requests |
| **Refresh token reuse after rotation** | Refresh token R1 has already been replaced by R2 but is presented again at the token endpoint | **Abnormal signal**; must be handled according to policy |
| **Refresh token replay** | A copy of a refresh token is used by an unauthorized party | Dangerous; can be detected when both parties share the same rotation lineage |
| **Concurrent refresh** | Two legitimate requests send R1 nearly simultaneously | Can produce a replay-like signal if the Client does not coordinate |
| **Lost response / retry** | The AS committed the rotation, but the Client did not receive R2 and retries R1 | Can cause a false positive regarding the origin of an attack |
| **Refresh token family** | The sequence of successive refresh tokens belonging to one grant/session | Used to identify the current token and the scope of action upon reuse |
| **Token revocation** | Making a token/grant no longer accepted | Enforcement measure after detection or upon an explicit request |
| **Sender-constrained token** | A token bound to the key or certificate of the presenting party | Can prevent a copied token from being used without a valid proof |

In an implementation, status names such as `ACTIVE`, `ROTATED`, or `COMPROMISED` are **internal conventions**, not standard OAuth 2.0 enums. Nor should a **refresh token family** be equated with all of a user's grants; a single account can have multiple independent Clients, devices, and sessions.

## 3. Why Does a Refresh Token Need Stronger Protection Than a Random String?

A valid refresh token can usually be used to obtain **new access tokens** without requiring the user to re-enter their password each time. Therefore, if stolen, it can maintain access longer than a short-lived access token.

Example:

```text
Access token A1:
  scope = "orders.read"
  audience = "orders-api"
  expires_in = 900 seconds

Refresh token R1:
  tied_to = "client:orders-mobile / grant:G7"
  allowed_scope = "orders.read"
  refresh policy = rotating
```

If an attacker only obtains A1, it cannot inherently exchange A1 for a new access token. If it obtains R1 and can satisfy the token endpoint's constraints, it can attempt to refresh to receive a new token. **Rotation** ensures each refresh token has only one successful consumption under policy; **reuse detection** helps recognize when an old token is presented again.

However, **rotation alone does not guarantee that an attacker has never obtained a token**. If the attacker uses R1 before the legitimate Client, it may receive R2. When the legitimate Client later uses R1, the AS will recognize reuse; **the mitigation must block the still-valid token lineage**, not merely reject the second request.

**Do not grant new scope permissions just because a refresh succeeds.** The AS must still validate the Client, grant, scope, audience, expiration, and current policy; a refresh request must not exceed the permissions of the original grant.

## 4. Relationship with RFC 9700 and Related RFCs

**OAuth 2.0 Security Best Current Practice (RFC 9700)** describes requirements for mitigating the risk of **refresh token replay**. For refresh tokens issued to **public Clients**, the AS must use replay detection mechanisms such as **sender-constrained refresh tokens** or **refresh token rotation**.

With rotation, the AS issues a new refresh token on each appropriate refresh, invalidates the previous token, and **maintains the relationship between the tokens**. If an old token reappears, the AS detects the possibility that two parties are using the same token lineage. When it cannot determine the legitimate party, one model-described mitigation is to **invalidate the currently active refresh token in that chain**, forcing the parties to complete a new authorization grant to continue.

Related standards:

| Standard | Role regarding the reuse problem |
| --- | --- |
| **RFC 6749** | Refresh Token Grant at the token endpoint, validating Client and grant, returning token/error responses |
| **RFC 9700** | OAuth 2.0 Security BCP: replay prevention and refresh token protection |
| **RFC 7009** | Token revocation endpoint; distinguishing explicit revoke requests from AS-internal reuse detection |
| **RFC 7662** | Token introspection; RS verifies opaque access tokens via `active` and metadata |
| **RFC 8705** | mTLS client authentication and certificate-bound access tokens in relevant profiles |
| **RFC 9449** | DPoP: proves sender key possession, supporting sender-constraining in supported contexts |

**Do not infer that RFC 6749 requires every refresh token to rotate**, or that RFC 9700 defines a JSON API `reuse_detected` that any RS can call. The mechanisms for marking a family, handling alerts, tombstone retention duration, and re-login experience are **AS/system design choices**.

## 5. State Model of Refresh Token Rotation

An easy-to-understand model uses four internal state groups:

| State | Meaning | Can it be used to request a new token? |
| --- | --- | --- |
| **ACTIVE** | The current refresh token of a family, unexpired and valid | Yes, if Client/grant/policy are all valid |
| **ROTATED / CONSUMED** | An old refresh token already exchanged for a successor | **No**; using it again can trigger reuse detection |
| **REVOKED** | Token/family invalidated by policy or upon request | No |
| **EXPIRED** | Past the expiration allowed by the AS | No |

A **token family** can be represented as:

```text
Family F7, thuộc Client C1, Grant G7

R1 (ROTATED) --> R2 (ROTATED) --> R3 (ACTIVE)

Khi nhận R1 hoặc R2 lần nữa:
  detected_reuse = true (nếu trạng thái và policy xác nhận)
  hành động: revoke token ACTIVE / family / grant theo quy định

Khi nhận R3:
  nếu hợp lệ -> consume R3, sinh R4, cập nhật family một cách nguyên tử
```

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Rotated: Refresh thành công, tạo successor
    Active --> Revoked: Thu hồi/family compromise
    Active --> Expired: Hết hạn
    Rotated --> ReuseDetected: Trình token cũ lần nữa
    ReuseDetected --> FamilyRevoked: Chặn dòng token active
    Rotated --> [*]: Dọn tombstone sau retention
    FamilyRevoked --> [*]
    Revoked --> [*]
    Expired --> [*]
```

A **tombstone** is a minimal record preserving evidence that R1 previously existed and was rotated. If all traces of R1 are deleted immediately, the AS may only know "token does not exist", making it difficult to distinguish reuse from an invalid random string.

However, a **long-expired token** does not necessarily have to trigger revocation of the current family. The AS needs clear retention rules, family state, and a detection window; do not retain data indefinitely or treat every unknown token as definitive proof of an attack.

## 6. Valid Rotation Flow: Using R1 Exactly Once

In a confidential Client, the request may include Client authentication. For a public Client, the authentication method and refresh token binding must match its registration and policy, **never assuming a public Client can keep a client secret**.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_R1&scope=orders.read
```

The AS verifies R1, the grant, and the Client, then returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_A2",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read",
  "refresh_token": "rt_example_R2"
}
```

The token values above are **placeholders** only, not a structure mandated by OAuth 2.0. With rotation, the states of R1 and R2 must be updated **in an appropriately atomic operation**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant S as Kho refresh family
    C->>A: POST /token với R1
    A->>A: Xác thực Client và kiểm tra grant/policy
    A->>S: Khóa/kiểm tra family F7 + R1 ACTIVE
    S-->>A: R1 hiện hành, hợp lệ
    A->>S: Transaction: consume R1, tạo digest R2, set current=R2
    S-->>A: Commit thành công
    A-->>C: Access A2 và refresh R2
    Note over C: Client thay R1 bằng R2 an toàn
```

**Do not return R2 to the Client before the replacement state is durably committed.** If the AS sends the new token and crashes before saving the record, the Client may receive a token that the AS cannot verify.

## 7. Attacker Uses R1 Before the Legitimate Client

The dangerous case is when the attacker arrives **first**:

```mermaid
sequenceDiagram
    autonumber
    participant X as Attacker giữ R1 bị lộ
    participant A as Authorization Server
    participant S as Refresh family F7
    participant C as Client hợp lệ
    X->>A: Refresh bằng R1
    A->>S: R1 hiện ACTIVE?
    S-->>A: Có
    A->>S: Consume R1, tạo R2, current=R2
    A-->>X: A2 + R2 nếu attacker đáp ứng mọi ràng buộc
    C->>A: Refresh bằng R1
    A->>S: R1 hiện ROTATED?
    S-->>A: Có, family active với R2
    A->>S: Đánh dấu reuse, revoke R2/family
    A-->>C: invalid_grant
    Note over A: Không thể chỉ từ lần reuse xác định bên nào hợp lệ
```

If the AS only returns `invalid_grant` to the legitimate Client while **leaving the attacker's R2 active**, reuse detection barely prevents the goal of maintaining access. Policy must **handle the still-active refresh token in the family**, in line with RFC 9700 and the threat model.

In this model, the attacker may have already received **A2**, a still-valid access token. A decision must be made on **whether to also revoke access tokens issued from the family/compromised grant**; if only refresh tokens are revoked, A2 may continue to be accepted by the RS until expiration or until the AS marks it inactive. With opaque access tokens, the AS can check grant/family state during introspection.

An important limitation: if only **one** party uses R1 and there is never a subsequent use, rotation **does not by itself detect** that it was stolen. Sender-constraining, Client storage protection, and issuance monitoring remain necessary.

## 8. Attacker Uses R1 After the Legitimate Client

The reverse case:

1. The legitimate Client uses R1; the AS commits R1 → R2 and issues A2.
2. The attacker uses a copy of R1 afterward.
3. The AS sees R1 is already `ROTATED`, marks reuse, and revokes the family or the active refresh token R2 according to policy.
4. The legitimate Client can no longer refresh using R2 and must reauthorize/reauthenticate.

Impact: the legitimate user may also be forced to log in again. That is an **intentional trade-off** to prevent a potentially cloned refresh credential lineage from continuing to live.

**Do not automatically send R2 to a request that reuses R1.** Doing so could hand the active successor to the attacker, rendering rotation ineffective against replay. Any retry/idempotency mechanism must be explicitly designed with the threat model and sufficiently strong bindings, not simply returning an old token from cache to anyone who knows R1.

## 9. Which Conditions Count as Reuse?

**Not every failed refresh is reuse.** The AS must classify accurately:

| State / condition | Meaning | Illustrative action |
| --- | --- | --- |
| Token does not exist in store | Unknown string or token cleaned up per retention | Reject; do not arbitrarily search for a random family to revoke |
| Token is ACTIVE, correct Client/grant, and unexpired | Valid refresh if other constraints pass | Rotate atomically |
| Token is ROTATED, family still active | **Replay/reuse signal** | Mark compromised and revoke active family per policy |
| Token is ROTATED, family already REVOKED | Old credential already invalidated | Reject, audit appropriately, avoid repeated processing causing side effects |
| Token is EXPIRED | Already expired | Reject; check policy on whether additional alerting is needed |
| Token is ACTIVE but belongs to another Client | Token/client binding mismatch | Reject; do not allow another Client to exchange the token |
| Token is ACTIVE but sender proof is invalid | Sender failed to prove binding | Reject; audit/suspicious event per policy |
| Token is ACTIVE but grant/security epoch is revoked | Grant no longer has permission | Reject, do not issue successor |
| Token already rotated but legitimate retry due to lost response | Can look like reuse | Must choose network-error / false-positive handling policy in advance |

**Classification reliability depends on the state store and retention.** `ROTATED` tokens must be retained with their family relationship for at least the duration needed to detect replay, within approved storage limits.

Do not return messages to the Client such as "R1 was used by an attacker at 10:00 from address X" without proper authorization and verification procedures; this can leak security data or identity information.

## 10. Why Checking `if active` Then `update` Is Not Enough

Consider two refresh requests for R1 arriving at two AS instances simultaneously:

```text
AS-1: SELECT R1 -> ACTIVE
AS-2: SELECT R1 -> ACTIVE

AS-1: tạo R2, UPDATE R1 -> ROTATED
AS-2: tạo R3, UPDATE R1 -> ROTATED

Kết quả nguy hiểm:
  hai request đều được cấp successor,
  family có hai nhánh,
  reuse detection không kích hoạt đúng.
```

This is a **time-of-check/time-of-use (TOCTOU)** race. An **atomic decision point** is required so that only one request consumes R1:

- A transaction with a row lock and family state constraints;
- Conditional compare-and-swap with an exact check on the number of updated rows;
- Appropriate consensus/serializable transaction mechanisms when spanning multiple regions;
- Unique constraints/indexes and a store with consistency guarantees for `current_token`.

An **in-memory lock** on a single AS instance is insufficient when there are multiple instances or regions. A Redis lock does not automatically guarantee safety if the state store and the lock have different failure modes; the actual atomicity of the storage layer and partitions must be evaluated.

## 11. Designing Token Families and Records for Reuse Detection

An **illustrative PostgreSQL** schema example, not a standard OAuth structure:

```sql
CREATE TABLE oauth_refresh_families (
  family_id UUID PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  grant_id TEXT NOT NULL,
  subject_ref TEXT,
  current_token_id UUID,
  state TEXT NOT NULL CHECK (state IN ('ACTIVE', 'REVOKED', 'COMPROMISED')),
  security_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE oauth_refresh_tokens (
  token_id UUID PRIMARY KEY,
  family_id UUID NOT NULL REFERENCES oauth_refresh_families(family_id),
  token_digest BYTEA NOT NULL UNIQUE,
  parent_token_id UUID,
  successor_token_id UUID,
  state TEXT NOT NULL CHECK (
    state IN ('ACTIVE', 'ROTATED', 'REVOKED', 'EXPIRED')
  ),
  issued_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  consumed_at TIMESTAMPTZ,
  last_reuse_seen_at TIMESTAMPTZ
);

CREATE INDEX oauth_refresh_tokens_family_idx
  ON oauth_refresh_tokens(family_id);
```

Key points:

1. **`token_digest` is not the raw refresh token.** The AS generates a random refresh token using a CSPRNG, stores a lookup digest/HMAC, and returns the raw value to the Client only at issuance time.
2. **`family_id`** links successive tokens to the same rotation stream, making it possible to find the active successor and determine the response scope.
3. **`current_token_id`** points to the current token when the family is ACTIVE; in practice, integrity constraints are needed to prevent two current tokens.
4. **`parent_token_id`/`successor_token_id`** serve bounded auditing and lineage tracking; they must not be used to grant permissions without verifying the token.
5. **`security_version`** can support concurrency/epoch; its meaning must be clearly defined.
6. **Tenant, token type, key version, audience/resource, scope, and grant/security state** must be added in the appropriate places according to the architecture.
7. Establish a **retention policy** for ROTATED/tombstone records, audits, and PII protection. Do not keep raw bearer credentials in audits or events.

To avoid token type confusion, **separate the lookup domains between access and refresh tokens**, for example by using different HMAC keys or purpose prefixes. Do not accept an access token at the refresh endpoint merely because it has the same opaque string format.

## 12. Atomic Rotation Algorithm and Handling Consumed Tokens

A logical design:

```text
refresh(raw_refresh, authenticated_client, proof):
  1. Xác thực caller theo client type/phương thức đăng ký.
  2. Validate cấu trúc, giới hạn kích thước; tính digest để lookup.
  3. Bắt đầu transaction có consistency phù hợp.
  4. Lock bản ghi refresh token và family liên quan theo thứ tự cố định.
  5. Đối chiếu issuer, client_id, grant, sender-binding,
     expires_at, family state và security epoch.
  6. Nếu token ACTIVE và là current:
       - Tạo raw successor bằng CSPRNG.
       - Lưu digest successor, liên kết parent/child.
       - Đánh dấu token cũ ROTATED/consumed_at.
       - Trỏ family.current_token_id sang successor.
       - Phát access token mới với scope/audience hợp lệ.
       - Commit; sau commit mới trả raw successor.
  7. Nếu token ROTATED và family ACTIVE:
       - Ghi reuse event/compromise và revoke family/current.
       - Commit; trả lỗi generic.
  8. Nếu token lạ/expired/revoked:
       - Từ chối theo policy; không tự cấp successor.
```

**The new access token also needs verifiable state**, especially when it is an opaque reference token. If a single database transaction does not cover the new access token's state, consistency/issuance commitments must be designed so the Client does not receive a token that does not yet exist at the AS for introspection.

**Recording both the state and the intent to emit a reuse event** in a transactional outbox can prevent losing alerts if a process crashes after commit. Abnormal events must include internal identifiers, without containing raw refresh tokens.

## 13. AS Implementation Pseudocode

The following JavaScript example is **pseudocode for store interfaces and policy**, not a complete implementation; functions such as `withSerializableTransaction`, `lock...`, and `commit...` must guarantee real atomicity.

```javascript
async function rotateRefreshToken(presentedRawToken, caller, ctx) {
  const client = await ctx.authenticateAndValidateClient(caller);
  const proof = await ctx.validateSenderProofIfRequired(caller);
  const digest = await ctx.hashRefreshTokenForLookup(presentedRawToken);

  const outcome = await ctx.store.withSerializableTransaction(async tx => {
    const candidate = await tx.findRefreshTokenByDigestForUpdate(digest);
    if (!candidate) return { kind: "INVALID" };

    const family = await tx.lockFamily(candidate.familyId);
    if (!ctx.matchesIssuerClientAndBinding(candidate, family, client, proof)) {
      return { kind: "INVALID" };
    }

    if (candidate.state === "ROTATED" && family.state === "ACTIVE") {
      await tx.revokeFamilyAndActiveSuccessor(family.familyId, "REUSE");
      await tx.insertOutboxEvent({
        type: "oauth.refresh_token_reuse_detected",
        familyId: family.familyId,
        clientId: client.id
      });
      return { kind: "REUSE" };
    }

    if (family.state !== "ACTIVE" ||
        candidate.state !== "ACTIVE" ||
        family.currentTokenId !== candidate.tokenId ||
        ctx.isExpired(candidate) ||
        !(await tx.grantAndSecurityStateAllowsRefresh(family))) {
      return { kind: "INVALID" };
    }

    // Chỉ tạo successor nếu tất cả điều kiện đã được kiểm tra
    // trong phạm vi transaction có bảo đảm nhất quán.
    const nextRaw = ctx.generateRandomRefreshToken();
    const nextDigest = await ctx.hashRefreshTokenForLookup(nextRaw);
    const access = await ctx.prepareNewAccessToken(family, client, tx);

    await tx.consumeAndLinkSuccessor({
      oldTokenId: candidate.tokenId,
      familyId: family.familyId,
      nextDigest,
      newAccessTokenRecord: access.record,
      allowedScope: access.scope,
      allowedAudience: access.audience
    });

    return {
      kind: "ISSUED",
      accessRaw: access.rawToken,
      refreshRaw: nextRaw,
      scope: access.scope,
      expiresIn: access.expiresIn
    };
  });

  if (outcome.kind !== "ISSUED") {
    // Không phân biệt publicly INVALID và REUSE nếu policy không yêu cầu.
    return { status: 400, body: { error: "invalid_grant" } };
  }

  // Chỉ trả credential sau khi commit thành công.
  return {
    status: 200,
    body: {
      access_token: outcome.accessRaw,
      token_type: "Bearer",
      expires_in: outcome.expiresIn,
      refresh_token: outcome.refreshRaw,
      scope: outcome.scope
    }
  };
}
```

**Note on the pseudocode:** Methods for validating Client, sender proof, grant, lock ordering, uniqueness, and rollback on transaction retry must be implemented for real. If the transaction library **re-invokes the callback** after a conflict, generating and returning raw tokens must be controlled so that only credentials belonging to the **actually committed transaction** are emitted; results from a rolled-back callback invocation must not be used.

Checking `candidate.state === "ROTATED"` only takes place **after verifying binding/Client according to the appropriate policy**. An unauthorized request or one failing sender proof must not arbitrarily use any picked-up token string to **trigger revocation** of someone else's family.

## 14. Two Concurrent Legitimate Refresh Requests: Race and False Positives

An SPA may send three API requests near access token expiration. Each request starts its own refresh flow:

```text
Tab A -> refresh(R1)
Tab B -> refresh(R1)
Service worker -> refresh(R1)
```

If the AS guarantees atomic rotation, **only one** request succeeds. The other two may be treated as reuse. Under a strict policy, the AS will revoke the family, causing the Client to "kick" itself out of the session.

### Client-side prevention: single-flight

Requests within the same Client instance should share a common refresh promise/lock:

```javascript
let refreshInFlight = null;

function refreshOnce(refreshFunction) {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = Promise.resolve()
    .then(refreshFunction)
    .finally(() => {
      refreshInFlight = null;
    });

  return refreshInFlight;
}

// Tất cả API callers dùng cùng refreshOnce(...);
// token store phải được cập nhật an toàn sau khi refresh thành công.
```

The code above only synchronizes **within a single JavaScript runtime**. Multiple tabs, workers, devices, or backend instances require an appropriate coordination mechanism/token store. If Client instances **intentionally share the same refresh token**, this design is inherently race-prone; consider issuing separate grants/token families per session/device when appropriate.

**Do not fix races by removing atomicity at the AS.** The AS must continue preventing two token branches from being active simultaneously; the Client is the side that should avoid sending duplicate requests caused by its own concurrency.

## 15. Lost Response After the AS Commits Rotation

A difficult scenario:

1. The Client sends R1 to the AS.
2. The AS commits R1 → R2 and sends HTTP 200 containing A2/R2.
3. The connection drops before the Client receives the response.
4. The Client still has only R1 and retries.
5. The AS sees R1 is already ROTATED and may mark reuse.

This is a **false positive for token theft**, but **not an error in recognizing that token R1 was used again**. The AS cannot infer solely from R1's contents whether the retry belongs to the original request or to an attacker.

### Design Options

| Strategy | Pros | Risks / trade-offs |
| --- | --- | --- |
| **Strict rotation, reuse → revoke family** | Strong protection against replay | May force re-login due to timeout or race |
| **Client single-flight, controlled timeout/retry** | Reduces duplicates from legitimate Clients | Does not eliminate network response loss |
| **Bounded grace window** | Can reduce false positives | A copied refresh token can be reused within the window; weakens detection |
| **Request-level idempotency with sufficiently strong bindings** | Can return the result for a truly equivalent retry | Hard to prove the same caller/proof; safely storing/returning credential responses is complex |
| **Require new authorization when state is uncertain** | Does not reopen a suspected family | Increases user experience friction |

**Do not default to a "5-second grace" across all systems.** RFC 9700 does not prescribe a universal grace window. For a public Client holding a bearer refresh token, anyone with R1 could try within the allowed window, weakening replay detection properties.

A safe idempotency mechanism must protect **request identity, client/sender binding, replay boundary, and how new credentials are stored/returned**. If the AS only stores a hash of R2, it **cannot recover raw R2** to return it again without a very short-lived encrypted escrow design or another vetted approach. Do not "solve" this by storing raw refresh tokens indefinitely in the database.

## 16. Scope of a Token Family: How Far Should Revocation Go?

When reuse is detected, the **blast radius** must be defined:

1. **Only reject the old refresh token R1:** *Insufficient* if R2 has fallen into an attacker's hands.
2. **Revoke the currently active refresh token in the same family:** Prevents the attacker/Client from continuing to obtain tokens via that lineage; this is the primary model for rotation replay detection.
3. **Revoke the grant containing the family:** May be appropriate if the same grant has multiple related credentials that need to be blocked.
4. **Revoke access tokens issued from the family/grant:** Reduces the attacker's access window with a still-valid A2.
5. **Revoke all sessions/tokens of the user:** May be reasonable when severe account takeover is confirmed, though not always necessary.

**Do not automatically revoke refresh tokens of all devices, all Clients, or all users in the same tenant** simply because an old token in one family was repeated. The revocation level must be determined by risk policy and grant/session relationships, with accurate target verification.

Conversely, **do not ignore active access tokens** when an incident risks sensitive data access. With opaque access tokens, the AS can mark the token/grant/family as compromised and have introspection return `active:false` for affected tokens. If the RS caches results, TTL/invalidation is also needed.

## 17. Sender-Constrained Refresh Tokens: How They Differ from Rotation

A **sender-constrained refresh token** binds token usage to proof of possessing an additional key or credential. A copy of the token value alone may not suffice to refresh if the attacker lacks the correct proof.

Related mechanisms:

- **mTLS**: Client authentication using certificates and token binding mechanisms where supported by the profile.
- **DPoP (RFC 9449)**: The Client proves key possession with a DPoP proof at supported endpoints; tokens can be bound to the key according to profile mechanisms.
- **Refresh token rotation**: Each valid refresh creates a new refresh token and invalidates the previous token to detect reused copies.

**Sender-constraining and rotation can complement each other** if the architecture requires a high security level. However:

- If an attacker obtains **both the refresh token and the private key/proof material** from a compromised device, sender-constraining may not prevent unauthorized use.
- If the Client is public and cannot keep a shared secret confidential, **a client secret embedded in the app is not a trustworthy sender constraint**.
- If a DPoP proof has exceeded its freshness window or a `jti` is replayed, the AS must reject the proof per DPoP policy; that is a different issue from detecting that R1 is already ROTATED.

Do not label a reused DPoP `jti` as "refresh token reuse" if no old refresh token is involved in the event. The two replay types may be related but require **separate telemetry and handling**.

## 18. Client Binding and Grant Permissions Must Not Be Skipped

The AS must verify that the refresh token belongs to the **correct Client and grant**. Example:

```text
Refresh token R1:
  issuer = https://auth.example.test
  client_id = orders-mobile
  family_id = F7
  grant_id = G7
  allowed_scope = orders.read
  allowed_resource = orders-api
```

If `billing-worker` sends R1 to the token endpoint, the AS must reject it due to **Client/token binding or grant mismatch**, and not issue a new access token for billing. For a confidential Client, Client authentication must follow the registered method. For a public Client, binding and other protections must fit the profile; keeping `client_secret` confidential must not be assumed.

**Reuse detection must not become a DoS primitive**: a party knowing an old token or sending an unauthorized request should not arbitrarily revoke someone else's family without passing necessary verification conditions. At the same time, Client mismatch rejections must not be used to silently ignore confirmed theft indicators in secure audit channels.

A policy can classify `client_binding_violation` events separately from `rotated_token_reuse`; how signals are combined to decide family revocation must be threat-modeled and tested.

## 19. Hashing Refresh Tokens at Storage and Identifying Old Tokens

Refresh tokens are sensitive bearer credentials. The AS can use **random opaque tokens with sufficient entropy** and only store a **digest/HMAC** as the lookup key:

```text
raw_refresh = CSPRNG(32 bytes)
digest = HMAC-SHA-256(refresh_lookup_key, "refresh:v1:" || raw_refresh)

Lưu:
  token_id, family_id, digest, state,
  issued_at, expires_at, consumed_at, successor_id

Không lưu:
  raw_refresh trong database/log/event bus/URL
```

Upon refresh, the AS receives `raw_refresh` over the HTTPS token endpoint, recomputes the digest, and looks up the record. Once R1 is ROTATED, **keep the digest/tombstone along with its lineage within the designed retention period** to recognize a re-presentation of R1.

HMAC can help reduce the risk of a database copy containing usable bearer tokens, but **does not prevent reuse when the raw token has already leaked at the Client or in logs**. Do not use a SHA-256 of a user ID, timestamp, or counter as the refresh token; the base token must be unpredictable.

When rotating HMAC keys, the AS must know how to look up old tokens within their validity window. Having only a digest under key v1 does not allow computing a v2 digest of the same raw token without the raw token. There must be an appropriate versioning strategy and key retention/reissue period.

## 20. Multiple AS Instances, Multi-Region, and Consistency Requirements

With two AS instances in different regions, if each region reads a stale replica and independently allows refreshing R1, the system may inadvertently issue **R2 and R3**:

```mermaid
flowchart LR
    C1[Request refresh R1] --> A1[AS vùng A]
    C2[Request refresh R1] --> A2[AS vùng B]
    A1 --> D1[(Replica vùng A)]
    A2 --> D2[(Replica vùng B)]
    D1 -. Replication lag .- D2
    A1 --> X[Nguy cơ: R2 được cấp]
    A2 --> Y[Nguy cơ: R3 cũng được cấp]
```

**Refresh rotation requires strong consistency at the point of token consumption**, not merely eventual consistency between two replicas. Possible approaches:

- Route all refresh transactions of a family to a leader/shard with appropriate consistency;
- Use transactions with appropriate isolation and atomic update conditions on a store with suitable guarantees;
- Use fencing/versioning and handle failover so that two writers cannot simultaneously commit a successor;
- When quorum is lost or the current state cannot be confirmed, **do not issue a new token**.

A `SELECT` from an eventually replicated replica followed by an `UPDATE` on a local node **is not sufficient to guarantee single-use**. Atomicity cannot be sacrificed under the rationale of preserving refresh availability at all costs.

### If the AS commits, but an introspection replica does not yet see the new access token

Beyond the refresh family, the AS must also ensure the new token A2 can be verified according to the **read-after-issue contract**. When the access token is opaque, the RS may immediately call introspection through an AS in another region. Do not let the Client receive an access token that is not yet visible under the contract and expect the RS to let it pass.

## 21. Reuse Events and Transactional Outbox

When a transaction detects reuse and revokes a family, the AS may need to emit:

- A **reuse detected** event for security systems;
- A **grant/family revoked** event for cache/invalidation systems;
- An audit record supporting investigation;
- A signal to the Client or session management system to require reauthentication.

A **transactional outbox** helps store **both the state change and the intent to emit the event within the same transaction**, avoiding committing a revoke and then crashing before publishing.

An internal event example, **not a standard OAuth schema**:

```json
{
  "event_id": "evt-reuse-731",
  "type": "oauth.refresh_token_reuse_detected",
  "issuer": "https://auth.example.test",
  "client_id": "orders-mobile",
  "family_ref": "family-7",
  "grant_ref": "grant-42",
  "family_state": "COMPROMISED",
  "detected_at": "2030-03-07T11:22:00Z",
  "correlation_id": "req-12ad"
}
```

Do not include **raw refresh tokens, raw access tokens, passwords, client secrets, or private keys**. Events must have source authentication, ACLs, idempotency, versioning, and replay/reconciliation when consumers lose connectivity.

A duplicated event should not cause a family to be "revoked a second time" in a way that creates erroneous side effects; out-of-order events must not revert `COMPROMISED` back to `ACTIVE`. **Only use events for authoritative invalidation/state updates**, never granting access from an arbitrary `active:true` event.

## 22. How Does Reuse Detection Affect Opaque Access Tokens?

After detecting R1 reuse, the AS may invalidate refresh family F7. However, the Client or attacker may still hold **access token A2**, which carries the previously granted scope and audience.

If policy also requires revoking related access tokens, the AS can:

1. Associate A2 with the grant/family so the introspection function checks the compromised status;
2. Mark related access tokens with `revoked_at` or mark the grant revoked;
3. Return `active:false` when the RS introspects A2 after the new state becomes visible;
4. Push cache invalidation if needed to shorten the blocking delay;
5. Bound positive introspection caching by TTL, `exp`, and the revocation budget.

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên giữ access A2
    participant R as orders-api / Resource Server
    participant A as Authorization Server
    participant S as Token/grant store
    Note over A,S: Phát hiện refresh R1 reuse và revoke family F7
    X->>R: GET /orders với Bearer A2
    R->>A: Introspect A2 khi cache miss/hết hạn
    A->>S: Kiểm tra A2, family/grant và thời hạn
    S-->>A: Family F7 compromised
    A-->>R: active=false nếu policy revoke access liên quan
    R-->>X: 401 invalid_token
```

**Do not assume every AS automatically revokes access tokens when a refresh family is marked compromised.** This is a policy decision and depends on how the AS links access–refresh–grant. Without revocation, A2 may remain usable until `exp` or until another control blocks it.

With **locally verified JWT access tokens**, changing family state at the AS **does not automatically modify an already-signed JWT**. Blocking before `exp` requires a denylist, session/grant status lookup, introspection, or an equivalent mechanism.

## 23. Caching, TTL, and Revocation Latency After Reuse

With opaque access tokens, the RS may cache an `active:true` introspection result. If the token family is revoked at 10:00:05, a cache entry created at 10:00:00 with a 30-second TTL could cause the RS to continue accepting A2 during that interval unless it receives invalidation.

Define three milestones:

- `t_commit`: The AS commits the `family=COMPROMISED` / grant revoked state.
- `t_visible`: All required introspection read paths see the new state.
- `t_enforced`: The RS stops allowing affected access tokens.

An illustrative TTL policy:

```text
positive_cache_ttl = min(
  configured_max_ttl,
  remaining_access_token_lifetime_if_known,
  maximum_revocation_staleness_budget,
  other_security_limits
)

if cache_expired and introspection_unavailable:
  do_not_authorize()
```

**Do not extend expired caches during an AS outage.** If `exp` is present in the metadata, TTL must be calculated conservatively; if this field is missing, the RS applies the AS–RS contract (potentially no caching). The fields `scope`, `aud`, `iss`, and `exp` are optional under RFC 7662, but may be mandatory under the RS contract.

**Reuse detection does not mean access tokens are blocked instantaneously.** Actual response time depends on AS consistency, event invalidation, RS cache, and failure handling. Measure from `t_commit` to `t_enforced`, not merely by confirming that the DB row changed.

## 24. HTTP Errors and Client Experience After Reuse

For a rejected refresh token, the token endpoint typically returns an OAuth error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

`invalid_grant` can occur because the refresh token expired, was revoked, does not belong to the right Client, was already rotated, or the grant is no longer valid. **It is unnecessary and generally unwise to disclose the full reuse reason to an unauthorized Client.**

Distinguish:

| Situation | Result / meaning |
| --- | --- |
| Wrong confidential Client credentials | `invalid_client` per the Client authentication mechanism |
| Invalid / revoked / reused refresh token | Usually `invalid_grant` |
| Client not permitted to use refresh grant | `unauthorized_client` when appropriate |
| Requested refresh scope exceeds granted permissions | `invalid_scope` or error per appropriate standard/contract |
| AS token endpoint timeout / `5xx` | Infrastructure error, **does not by itself prove** whether R1 was consumed |
| RS sees access token inactive | `401` with Bearer `invalid_token` when appropriate |
| RS sees access token active but missing scope | `403`, `insufficient_scope` when appropriate |

When a Client encounters `invalid_grant` due to reuse/compromise:

1. Stop retrying indefinitely with the same refresh token.
2. Delete / stop using the failed refresh token according to policy.
3. Initiate an appropriate authorization/reauthentication flow when user interaction is available.
4. Do not send raw tokens into telemetry, crash reports, or support tickets.

**Do not grant API access using an access token determined to be inactive**, even if the Client is "in the middle of refreshing". Network failures should be represented as inability to verify, not silently turned into `invalid_grant` or `active:true`.

## 25. Preventing Reuse Detection from Becoming a Denial-of-Service Tool

**An exposed raw token is already a sensitive credential.** Still, one must consider that an attacker might use a known **old token** to cause **family revocation** and force the user to log in again.

Layers of protection:

- **Client binding:** Verify the token belongs to the right Client/issuer/grant; confidential Clients must authenticate.
- **Sender constraint when supported:** Verify the proof before letting a caller alter family state per policy.
- **Rate limit:** Limit token attempts on the token endpoint and telemetry per Client/trust domain.
- **Limit family scope:** Do not revoke an entire user/tenant from a single unknown token string.
- **Idempotent state transition:** An already compromised family should not repeat unnecessary side effects.
- **Do not expose a lookup oracle:** Avoid returning information that helps guess whether a digest/token exists, belongs to a client, or its lineage.
- **Protect logs/audits:** Do not let any log reader easily extract raw tokens to launch replays.

**Do not remove reuse detection to avoid DoS**; instead, design appropriate **authorization bindings and revocation scope**. If a request with a Client mismatch is enough to terminate someone else's session, that is a point to revisit in the threat model.

## 26. Logging and Investigating Reuse Without Leaking Credentials

Incident investigation needs to know **which family, which Client, when, and how it was handled**, but raw refresh tokens should not be stored:

| Log / metric | Useful data | What to avoid |
| --- | --- | --- |
| `refresh_reuse_detected_total` | Issuer, Client type, environment, grouped reason | Raw refresh/access tokens in labels |
| `refresh_family_revoked_total` | Revocation scope, policy version | List of all raw tokens |
| `refresh_rotation_conflicts_total` | Conflict/race between transactions | `refresh_token` body in logs |
| `refresh_invalid_grant_rate` | Grant error trends, broken client | Using email/`sub` as metric labels |
| `refresh_response_lost_suspected_total` | Client-reported retry/timeout signals verified by operations | Assuming "retry" is definitive proof of no attack |
| `token_endpoint_latency_ms` | p50/p95/p99, timeouts, rate limits | Logging form body or Basic client credentials |
| `reuse_to_access_revocation_ms` | From family commit to RS blocking related access tokens | Only measuring DB state and assuming RS has blocked |
| `outbox_delivery_lag_ms` | Revoke/invalidation events reaching consumers | Uncontrolled exposure of user–token links |

Audits may retain **family reference, token record ID, issuer/client ID, policy version, transaction ID, and request correlation ID** under restricted access control and an appropriate retention period. If a token fingerprint is needed, use an internal key-managed HMAC/digest and do not expose it to public analytics systems.

Signals such as IP, user agent, or geographic location can aid investigation, but **are not absolute proof**: NAT, VPNs, roaming, proxies, and an attacker using the same device can make them look identical. A matching IP alone should not be relied upon to allow retrying an already-rotated refresh token.

## 27. Testing Reuse Detection: From Simple to Distributed

| Scenario | Condition | Expected result |
| --- | --- | --- |
| First refresh | R1 ACTIVE, valid Client/grant | A2/R2 issued; R1 ROTATED |
| Refresh with successor | Use R2 after successful rotation | Creates A3/R3; R2 ROTATED |
| Reuse R1 | Family still ACTIVE with R2 | Reuse detected, current family revoked per policy |
| Use R1 after family compromised | Family already revoked | Rejected, idempotent audit, not restored |
| R1 never existed | Random raw token | Rejected, no other family revoked |
| R1 long expired | Token EXPIRED, family/tombstone per retention | Rejected and handled per policy, no false compromise report |
| Two concurrent refreshes with same R1 | Two AS instances receive requests | At most one successor commits; no two family branches |
| Request retried after timeout | AS committed R1→R2, response lost | Behavior per strict/grace/idempotency policy, no arbitrary token return |
| Grace window exploited by attacker | Reuse R1 within allowed interval | Evaluate detection/mitigation, do not open access beyond threat budget |
| Client A uses Client B's refresh | Binding mismatch | No token issued, family B not needlessly revoked |
| Wrong sender proof | Token bound to another key/certificate | AS rejects, logs per policy |
| DPoP proof replay | Same `jti`/proof resent | AS enforces separate DPoP replay policy |
| Public Client without client secret | Authorization Code + PKCE and appropriate refresh policy | Does not rely on embedded secret as replay protection |
| Family grant revoked | R2 still in token state but grant inactive | No successor issued |
| User changes password | User's security epoch increments per policy | Old refresh does not issue new access tokens |
| Expanded scope | R1 allowed `orders.read`, requests additional `orders.delete` | Does not grant scope exceeding grant |
| Unauthorized audience change | Refresh requests invalid resource | AS rejects / does not issue token for another API |
| AS database unavailable | Cannot verify family state | No token issued; infrastructure error |
| Multi-region replica lag | Two regions use pre-commit R1 state | No double-spend; consistency tested |
| Crash before commit | Process dies after creating R2 in memory | No usable uncommitted successor |
| Crash after commit, before response | R2 already active but Client did not receive | Do not let R1 retry open access; handle recovery per policy |
| Outbox event delayed | Reuse committed but notification not yet published | Outbox retries; TTL/RS policy still bounds access |
| Access token A2 still unexpired | Family compromised; policy revokes access | New introspection returns inactive if related access was revoked |
| RS caches `active:true` | Cache still present before revoke | Blocking time within SLO and expired cache not extended |
| RS wrong audience/issuer | Token belongs to another API/AS | RS rejects regardless of reuse state |
| Logs/telemetry | Execute successful/failed refresh/reuse | Contains no raw refresh/access tokens or client secrets |

**Unit tests** need fake clocks and state models to verify transitions; **integration tests** need real DB transactions, unique constraints, and a secret manager; **end-to-end tests** need Client → AS token endpoint → RS introspection, including caching and multiple regions.

In particular, **in-memory mocks do not prove transactions prevent two real writers**. Run concurrency tests across multiple AS instances/connections and verify that two active successors belonging to the same family do not exist.

## 28. Case Study: Mobile App Over an Unstable Network

A mobile app `orders-mobile` has:

- Access token A1 with a 15-minute lifetime, used at `orders-api`.
- Refresh token family F7 with R1 currently ACTIVE.
- 3 AS instances and a DB supporting consistent transactions per family.
- RS positive introspection cache of at most 5 seconds.
- Policy: reusing a `ROTATED` token revokes the refresh family and related access tokens when necessary.

### Scenario A: Poorly Designed Client

The user enters a dead-signal zone. Three API requests simultaneously detect A1 is about to expire, and all three concurrently refresh R1. One request receives A2/R2; the later requests arrive, see R1 ROTATED, and trigger family revocation. The user is forced to log in again even though there is no attacker.

**Improvement:** The Client uses single-flight / a synchronized token store instead of refreshing R1 three times; if multiple tabs or background workers must coordinate, an appropriate state-sharing mechanism is needed. The AS must still protect against races using atomic transactions.

### Scenario B: Attacker Copied R1

The attacker uses R1 first and receives A2/R2, then the legitimate Client uses R1. The AS detects reuse and revokes the family. If A2 is also marked inactive per policy, the next RS introspection will return `active:false`; if the RS has a cache, there remains a bounded stale window.

**Assessment:** Rotation helps detect when two copies of a token are both used, though the user may have to reauthorize; the attacker may have already accessed the API before reuse was detected. Additional storage protection, sender-constraining where appropriate, and monitoring are needed.

### Scenario C: Response R2 Is Lost

The AS commits successfully, but the network drops before the Client receives R2. The Client only has R1 left; a retry may trigger revocation. Either a **strict policy** or a **vetted idempotency** mechanism must be clearly chosen. Do not simply add an unrestricted "30-second grace" for all Clients, because an attacker with R1 could exploit that window.

### Scenario D: AS Regions A and B Process R1 Simultaneously

If two regions only use eventually consistent replicas, they could both see R1 as ACTIVE and issue two successors. A **single authoritative consume operation** with appropriate transaction/leader/quorum must be ensured; if verification capability is unavailable, the AS refuses to issue a new token until recovered.

## 29. Design Exercise: Determining the Commit Point and Reaction

Design a system with **2 million mobile sessions**, refresh token rotation, opaque access tokens, a multi-region AS, and an API with sensitive data.

### Problem Requirements

1. Each family may have only **one current refresh token** at a time.
2. Refresh requests using a `ROTATED` token must be safely recorded and handled according to security policy.
3. When reuse is confirmed, do not let the attacker continue renewing access tokens with the active successor.
4. The system must distinguish **re-exchanging R1 due to timeout** from a **real attacker** to the extent possible; when indistinguishable, prioritize the published policy.
5. Raw tokens must not appear in database logs, APM, or the event bus.
6. Every RS using opaque tokens must apply cache TTL, audience, scope, and revocation policies.
7. Measure the time from reuse commit to when the RS actually stops accepting affected access tokens.

### Design Decisions to Document

| Question | What must be decided |
| --- | --- |
| How is a token family partitioned? | User, Client, grant, device/session, issuer, and tenant |
| Where is the atomic consume point? | Primary/quorum/transaction; failover and retry handling |
| How is the reuse signal identified? | ROTATED state, lineage/tombstone, client/sender-binding |
| What scope is revoked after reuse? | Active family, grant, related access tokens, other sessions |
| How are lost responses handled? | Strict revoke or vetted idempotency/grace |
| How long are ROTATED tombstones kept? | Detection scope, retention, sensitive data, and cost |
| How does the RS know an access token was revoked? | Introspection, TTL/invalidation, AS consistency |
| Who receives alerts? | Security operations, audit, authenticated user notification when appropriate |

A design that merely draws two APIs `/token` and `/introspect` without **describing consistency, races, and recovery** is insufficient for rotation with reuse detection.

## 30. Misconceptions to Avoid

1. **"Using the same access token twice means refresh token reuse."** False: bearer access tokens are normally used across multiple requests.
2. **"Refresh token rotation means every refresh token in the system always rotates automatically per RFC 6749."** No; an AS policy and appropriate profile are required.
3. **"Just check that R1 is ROTATED and return `invalid_grant`, no need to revoke R2."** Dangerous: R2 may already belong to an attacker.
4. **"Reuse detection always distinguishes a legitimate user from an attacker."** No; both can present the same copy of R1.
5. **"If a refresh succeeds, the token could not have been stolen."** False: the attacker could have arrived first.
6. **"Client-side single-flight is enough to prevent double-spend."** False: the AS still needs atomic transactions, especially across multiple instances.
7. **"Allowing two requests using R1 to succeed within a grace window is always safer."** No: that window can mask replay.
8. **"Retrying R1 after a timeout is definitely harmless."** Not if the AS has already committed the rotation.
9. **"Using a client secret in the browser will prevent refresh token replay."** False: public Clients do not keep shared secrets confidential.
10. **"DPoP replay and refresh token reuse are the same event."** No; they have different mechanisms/states.
11. **"Having a token family removes the need to keep tombstones of old tokens."** Not if you want to identify a ROTATED R1 when it is presented again.
12. **"Hashing refresh tokens at the AS prevents tokens from being stolen from the Client."** False: hashing at rest does not protect credentials exposed elsewhere.
13. **"A two-region eventually consistent AS can still issue two successors and fix it via events."** Does not meet safe single-use requirements.
14. **"Revoking a refresh family makes all old access tokens get rejected by the RS immediately."** Not automatically; it depends on policy and caching.
15. **"Every reuse must log out all Clients of the entire tenant."** No: blast radius must be scoped.
16. **"`invalid_grant` is always proof of being hacked."** No; it could be expiration, revocation, binding mismatch, or retry.
17. **"Once the RS has `active:true`, it does not need to check scope or audience."** False: API permissions must still be evaluated per request.
18. **"Reuse cannot be detected if the AS only stores token digests."** False: retaining digests + state/lineage enables lookup of consumed tokens.

## 31. Self-Check Questions

1. How does refresh token reuse after rotation differ from repeated use of an access token?
2. Why is reusing an already ROTATED R1 a dangerous signal?
3. According to RFC 9700, what replay protection mechanisms does a public Client using refresh tokens need?
4. If an attacker uses R1 first and receives R2, is simply rejecting the second R1 request sufficient?
5. What relationships and states must a refresh token family store to detect reuse?
6. Why can `SELECT active` followed by `UPDATE rotated` in two unsynchronized transactions create two successors?
7. What is the difference between row locks, compare-and-swap, and eventual replication in the single-use problem?
8. Why does the Client need single-flight, and does it protect against cross-device/AS races?
9. The AS commits R1→R2, but the Client loses the response: why can retrying R1 be treated as reuse?
10. What benefit does a grace window offer, and how does it weaken replay protection?
11. For safe idempotent retries, what request/proof bindings and credential escrow considerations must be examined?
12. Why should ROTATED/tombstone tokens not be deleted immediately while the family is still active?
13. How does a sender-constrained refresh token differ from refresh token rotation in preventing or detecting replay?
14. Should a request from a different Client presenting the right R1 be allowed to arbitrarily revoke a family? Why or why not?
15. When a family is compromised, how should already-issued access tokens be considered?
16. With opaque access tokens, how does an RS detect that a grant/family has been revoked?
17. Why can introspection cache TTL delay blocking access tokens after reuse?
18. What must a multi-region AS guarantee when two refresh requests arrive at two regions simultaneously?
19. What types of metrics/audits prove rotation is secure without logging raw refresh tokens?
20. Which tests prove there are no two current successors and that no token is returned before commit?

**Remember:** **Reuse detection** in **refresh token rotation** is detecting that a **consumed/replaced refresh token** has been presented to the AS again. Under the **RFC 9700** replay-mitigation rotation model, when the legitimate party and the attacker cannot be distinguished, the system must **invalidate active refresh tokens in the family** per policy to prevent continued token issuance, accepting that the user may have to reauthenticate. Success conditions are **atomically handling every refresh**, having clear token family/tombstone relationships, proper Client binding, designed handling for lost responses and concurrent refreshes, and **not storing raw tokens in logs/state stores**. For **opaque access tokens**, blocking related access tokens requires additionally designing **revocation + RFC 7662 introspection, RS cache TTL, and propagation SLOs**; the RS still validates `active`, issuer, audience, scope, expiration, and data permissions. **Rotation detects one form of replay, does not replace overall token security, and does not guarantee automatic instantaneous revocation.**
