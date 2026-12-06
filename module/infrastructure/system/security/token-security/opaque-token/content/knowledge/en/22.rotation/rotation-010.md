# Testing Rotation

**Rotation** is the process of replacing a credential/token/key currently in use with a new value according to a controlled policy. However, **testing rotation** does not merely check that "the new value is different from the old value." Proper testing must prove that: **the old one is invalidated according to the exact scope**, the new one only has the granted permissions, **there are no two valid branches outside the policy under concurrent requests**, replay is detected, tokens are not resurrected after errors/rollbacks, and the Resource Server (RS) enforces the new state within the committed timeframe.

The lesson **"Testing Rotation"** belongs to the **Rotation** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. In OAuth 2.0 using **opaque access tokens**, the Authorization Server (AS) issues tokens and manages state; the RS typically verifies via **RFC 7662 introspection**. This lesson connects rotation with scope, audience, expiration, revocation, caching, multi-region deployment, and fault tolerance. Extended cases include **refresh token rotation**, **client secret/private key/certificate rotation**, **opaque token lookup HMAC keys**, and **encryption keys for stored data**.

> **Core point:** For **strict refresh token rotation**, each successful refresh issues a new refresh token and makes the old refresh token no longer usable for refreshing. **Replay of an already-used refresh token must be detected according to the security policy**, typically leading to revocation of the active refresh token in the same grant/family. However, **refresh token rotation does not automatically require revoking the old access token**: these are two different credentials, two different policies, and two different tests.

## 1. Why must rotation have dedicated tests?

Standard unit tests may only check HTTP 200 when calling the token endpoint, yet still miss critical security flaws:

- Two refresh requests using the same old refresh token **both succeed**, producing two concurrently valid refresh token branches.
- The AS returns a new refresh token but forgets to mark the old token as used.
- A refresh request commits, but the response is lost; the client retries, causing the AS to mistake it for replay and terminate the entire session, or the AS re-issues the old token without a safe mechanism.
- The token family is revoked, yet another AS replica still issues a new refresh token.
- The access token receives a broader scope/audience than the initial grant after refresh.
- A new client secret key is accepted, yet the old secret **never stops being accepted**.
- The opaque token lookup HMAC key changes, causing all old tokens to **fail introspection** even though they have not expired.
- The RS keeps `active:true` in cache past the deadline, thus continuing to accept a token after it has been revoked.

**Testing rotation** means testing a **protocol that changes security state over time**, not just testing a single HTTP request.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish rotation types and the **state that must change** at the AS, client/BFF, and RS.
2. Build invariants for refresh-token family, replay, concurrent refresh, and revocation.
3. Write tests using a **fake clock**, controllable state backend, and fault injection.
4. Verify **OAuth error semantics** separately from HTTP/network timeouts and introspection.
5. Test key/credential rotation with overlap periods and rollback plans.
6. Define release criteria, propagation SLOs, logs/metrics, and side-effect-free checks.

## 2. Rotation of what? Do not conflate concepts

| Rotation Type | What Is Replaced | Performing Party | What Usually Must Be Tested |
|---|---|---|---|
| **Refresh token rotation** | Refresh token `RT_n` → `RT_n+1` | AS and OAuth client/BFF | Old token cannot be reused, anti-replay, preservation of grant/scopes |
| **Access token renewal** | Access token `AT_n` → `AT_n+1` | Issued by AS, used by client | New token valid, correct audience/scope/expiry; old token per policy |
| **Client secret rotation** | `secret-A` → `secret-B` | AS registry + confidential client | Rollout, finite overlap, invalidation of old secret |
| **`private_key_jwt` key rotation** | Client's assertion signing key | Client + AS registry/JWKS | Signature, `kid`, alg allowlist, claims, and revoking old key |
| **mTLS certificate rotation** | Client's TLS certificate/key | PKI/client/AS/RS | Auth handshake, identity mapping, token binding if applicable |
| **HMAC lookup key rotation** | Key generating token fingerprint | AS token store | Looking up old tokens via key version, timely retirement |
| **AEAD/KMS key rotation** | DEK/KEK protecting stored tokens | BFF/AS/KMS | Decrypting old records, rewrap/re-encrypt, key errors |
| **Session ID rotation** | Session cookie identifier | BFF/session service | Anti-fixation, no leakage of OAuth tokens |
| **JWT issuer signing-key rotation** | AS key signing JWT access tokens (if used) | AS/JWKS + RS | JWKS cache, old/new signatures, `kid`, retirement after TTL |

**Do not confuse** refresh token rotation with client secret rotation. A refresh token is issued within an **authorization grant**; a client secret is authentication proof for a **confidential client** at the AS. Changing the client secret does not by default revoke old refresh/access tokens.

## 3. Standards and scope of application

- **RFC 6749** describes the refresh token grant, token response structure, and scope limits during refresh. The AS may issue a new refresh token; if so, the client must replace the old refresh token with the new one per applicable rules.
- **RFC 9700 (OAuth 2.0 Security Best Current Practice)** addresses protecting refresh tokens against replay, especially for **public clients**: the AS must use **sender-constrained refresh tokens or refresh token rotation** to detect abuse. The two approaches do not always have to be used together.
- **RFC 7009** defines the **token revocation** endpoint, not a general endpoint for rotating client secrets/keys.
- **RFC 7662** defines **introspection** so the RS obtains token state from the AS. `active` is a required boolean in a successful response; other metadata is optional.
- **RFC 6750** describes Bearer access token usage at the RS and the `invalid_token`, `insufficient_scope` errors.
- **RFC 7523** provides the JWT client assertion profile; **RFC 8705** describes mTLS/certificate-bound tokens; **RFC 9449** describes DPoP.
- **RFC 7591/7592** relate to dynamic client registration and management when supported by the AS.

**Note:** Models such as **token family**, `rotation_epoch`, CAS tables, grace periods, and event invalidation in this lesson are **design choices**, not all mandated by standards to be implemented with the exact same schema.

## 4. Define the rotation contract before writing tests

A test cannot prove pass/fail without knowing the AS's committed policy. At minimum, fill in these decisions:

| Question | Example Contract for Hypothetical System |
|---|---|
| How do public clients protect refresh tokens? | Strict rotation, with replay detection |
| Does a confidential BFF have refresh tokens? | Yes, stored server-side, with rotation applied |
| Does every successful refresh issue a new RT? | Yes |
| Is the old RT accepted again? | No under strict policy |
| What if a used RT is replayed? | Revoke the active RT in the family, return `invalid_grant` |
| Is there a grace window/idempotency? | No in the example policy; if yes, must be specified separately |
| How is an expired RT handled? | `invalid_grant`; no new token issued |
| Does refresh invalidate the old AT? | **Not by default**; old AT expires/is revoked separately |
| What is the scope when omitted on refresh? | Limited by the original grant scope per RFC 6749 `6 |
| Is narrowing scope on refresh allowed? | Yes, within the granted scope |
| How is the new token's audience selected? | Only authorized resources, matching grant/policy |
| Maximum introspection cache? | Per policy, not exceeding `exp` and revocation SLO |
| How are post-commit timeout errors retried? | Do not arbitrarily issue a token a second time; handle via reauth/single-flight/contract |

**The policies in this table are testing examples**, not the default for every AS. Tests must distinguish standard-mandated conditions from product-specific behavioral choices.

## 5. Defining a refresh-token family

With rotation, a grant typically forms a **lineage chain** of refresh tokens:

```text
Authorization grant G
  family_id = F-123
  RT1 (đã cấp) --refresh--> RT2 (đang hoạt động)
  RT2 (đã dùng) --refresh--> RT3 (đang hoạt động)
  RT3 (bị phát lại sau khi dùng) -> replay detection -> khóa family F-123
```

A token family helps the AS link old refresh tokens to new generations in order to **detect reuse**. The AS does not need to store raw refresh tokens; it can store an HMAC fingerprint and metadata, as long as the required state/relationships can still be looked up.

An illustrative record:

```yaml
refresh_token_record:
  token_fingerprint: "HMAC-SHA256-output"
  family_id: "family-123"
  grant_id: "grant-456"
  client_id: "orders-bff"
  tenant_id: "tenant-a"
  generation: 3
  status: "ACTIVE"
  parent_generation: 2
  issued_at: 1924988400
  expires_at: 1927590400
  scopes: ["orders:read"]
  allowed_audiences: ["https://api.example.com/orders"]
  sender_binding_ref: null

family:
  family_id: "family-123"
  state: "ACTIVE"
  current_generation: 3
  current_token_fingerprint: "HMAC-of-RT3"
  revocation_epoch: 0
```

This is an illustrative internal schema. Note that **`family_id` must not be chosen by the client** to evade replay detection; it is AS-managed state and should not be exposed unnecessarily.

## 6. State machine for testing refresh token rotation

A convenient model:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Refresh thành công
    ISSUED --> REVOKED: Logout / grant revoke / compromise
    ISSUED --> EXPIRED: Đạt expiration
    CONSUMED --> REPLAY_DETECTED: RT cũ được dùng lại
    REPLAY_DETECTED --> FAMILY_REVOKED: Cascade theo policy
    CONSUMED --> [*]: Retention/cleanup về sau
    EXPIRED --> [*]: Retention/cleanup về sau
    REVOKED --> [*]: Retention/cleanup về sau
```

**The `CONSUMED` state** must be distinguished from `REVOKED` and `EXPIRED`:

- **Consumed:** The token has already been exchanged successfully; reusing it is a replay signal under a strict policy.
- **Revoked:** The AS actively invalidated the token/grant/family, e.g., logout or incident.
- **Expired:** The token passed the AS's acceptable lifetime.
- **Replay detected:** Evidence that a token previously used validly is being submitted again, requiring anti-abuse policy enforcement.

Not every request with an inactive token is a replay. For example, a **random token string never issued by the AS** has no family record, so no family can be inferred to revoke.

### Invariants that should be written as tests

**I1 — Single current token:**

```text
For strict rotation:
  active_refresh_tokens_per_family <= 1
```

**I2 — Single successful transition:**

```text
Given current RT_n:
  at most one refresh exchange with RT_n may commit successfully
```

**I3 — No privilege escalation:**

```text
granted_scopes(new_AT) subset_of grant_allowed_scopes
new_audience must be authorized for client + grant + resource
```

**I4 — No resurrection:**

```text
Once family is revoked:
  no old/current/future RT in that family may authorize a new token
  unless a separately approved new authorization grant is created
```

**I5 — Opaque token validation remains separate:**

```text
refresh_rotation_success does not imply RS trusts a Bearer token
RS must still verify active, issuer, aud, scope, exp and resource ACL
```

**I6 — Atomicity:**

```text
Old RT must not be irrevocably consumed without
a consistent committed successor state according to the AS contract.
```

The invariants above describe a **strict refresh rotation policy**. If the system supports a protected grace/idempotent retry, the invariants need to be extended according to the contract, while still preventing **two independent branches from continuing in use simultaneously**.

## 7. Happy path: a valid refresh

A confidential BFF may call:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-bff>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_generation_1
```

The AS authenticates the client, checks the grant/refresh token, and if successful may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_AT2",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "rft_generation_2",
  "scope": "orders:read"
}
```

**Token values are placeholders only.** In production-like tests, use unpredictable strings generated by a CSPRNG; do not use names like `rft_generation_1` as real credentials.

### Required assertions

1. The response includes a new access token and a new refresh token per policy.
2. `RT2 != RT1` and `AT2` is a valid access token value according to the AS.
3. The AS stores RT1 in the consumed state; RT2 in the current state.
4. There are no **two current RTs** in the same family.
5. The old refresh token **cannot be used to refresh again** under strict policy.
6. AT2's scope does not exceed the initial grant; audience corresponds to the target API.
7. AT2/RT2 expiration and expiry policy are enforced properly.
8. The response contains `Cache-Control: no-store`/no-cache measures per the token endpoint contract.
9. Raw RT/AT are not placed in logs or traces.
10. The client/BFF **replaces the stored RT value** with RT2 via a safe commit.

### Sequence diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client/BFF
    participant A as Authorization Server
    participant D as Grant/Token Store
    C->>A: Refresh với RT1 + client authentication nếu cần
    A->>D: Lookup RT1, family F, grant và trạng thái
    D-->>A: RT1 current, family active
    A->>D: Atomic consume RT1 + create RT2 + issue AT2
    D-->>A: Committed generation n+1
    A-->>C: AT2, RT2
    C->>C: Atomic replace RT1 bằng RT2
    Note over C,D: RT1 không còn hợp lệ cho refresh lần hai
```

**Note:** The AS may issue new tokens using various implementation details, but tests must ensure **persistent state is consistent with the response** and tokens are not left unlinked.

## 8. Reuse/replay test: the most important scenario

After RT1 has already been exchanged for RT2, another party attempts to resend RT1:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_generation_1
```

Under a strict rotation policy with replay detection, the AS should:

1. Recognize that RT1's fingerprint belongs to family F and **has already been used**.
2. Not issue a new AT/RT from RT1.
3. Classify **reuse/replay** in internal audit logs.
4. Per the security policy, **revoke the active RT of the same family** because it cannot be certain which party holding RT1 is legitimate.
5. Return **`invalid_grant`** or an appropriate error at the token endpoint without leaking token family details.
6. Block RT2 and revoked descendants on subsequent refresh requests.

### Illustrative timeline

```text
T0:    Client nhận RT1.
T1:    Client refresh RT1 -> nhận RT2, RT1=CONSUMED.
T2:    Attacker gửi RT1 -> AS phát hiện replay.
T3:    AS đánh dấu family=REVOKED theo policy.
T4:    Client thử RT2 -> invalid_grant, phải reauthorize.
```

Do not assert that refreshing RT2 will always succeed after RT1 replay. If the family has been revoked, **RT2 must also be blocked** under a strict replay policy.

### Why is simply "rejecting RT1" not enough?

If both the attacker and the client hold copies of an RT, the AS does not know which party is legitimate when seeing two different uses. If the AS only blocks the consumed value while letting the current RT keep working, the attacker might be the one holding the current RT in another scenario. **Revoking the active family** terminates the token issuance chain from the suspected compromised grant.

### Things not to test mistakenly

- **Non-existent tokens** must not by default be attached to a family and revoke an arbitrary family.
- **An expired token that was never used** is different from **a consumed token that is replayed**.
- **An HTTP client timeout error** is not proof that a token has been consumed by the AS.
- **A token endpoint `invalid_grant` error** can have many causes; do not conclude replay with certainty solely from the client-side error body.

## 9. Concurrent refresh: two requests simultaneously using the current RT

A very common bug in BFFs: two API requests arrive simultaneously, both see the access token nearing expiration, and both refresh using RT1.

```text
Request A: đọc RT1 -> POST /token
Request B: đọc RT1 -> POST /token

AS A-worker: RT1 ACTIVE
AS B-worker: RT1 ACTIVE

Nếu cả hai tạo RT2a và RT2b -> lỗi double-issue.
```

### Expectations under strict rotation

- **At most one request** commits the `RT1 → RT2` transition.
- The other request **must not create a usable RT2b branch**.
- If the second request reuses RT1 after RT1 is already consumed, the AS may trigger **family revocation** per policy.
- The BFF should use **single-flight** or a bounded lock to reduce self-inflicted incidents. However, **server-side atomicity remains mandatory** because a client lock is not a security boundary.

### How to test

```text
1. Tạo một grant G, family F, RT1.
2. Đồng thời gửi 20 refresh requests với cùng RT1, cùng client.
3. Dùng barrier để các worker tới bước lookup gần nhau.
4. Thu toàn bộ responses và commit events.
5. Kiểm tra:
   - không hơn một atomic transition thành công;
   - không có hai refresh token sibling current;
   - không có access token được cấp từ transition không commit;
   - kết quả replay/family revoke theo chính sách;
   - không có token current sống sót trái policy.
```

**Do not test solely by looking at the HTTP 200 count.** An AS may return a network error after commit, or retries may be duplicated by a proxy. It is necessary to observe **authoritative state and which tokens are actually still usable**.

## 10. Atomic compare-and-swap / optimistic concurrency

One implementation option is using **CAS** to advance the refresh token generation under an atomic condition:

```sql
-- SQL minh họa; chi tiết transaction và dialect tùy DB.
BEGIN;

SELECT generation, state, current_token_fingerprint
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

-- Chỉ tiếp tục nếu family ACTIVE, generation hiện tại đúng,
-- fingerprint RT được gửi khớp token CURRENT.

UPDATE refresh_families
SET generation = generation + 1,
    current_token_fingerprint = :rt2_fingerprint
WHERE family_id = :family_id
  AND generation = :expected_generation
  AND state = 'ACTIVE'
  AND current_token_fingerprint = :rt1_fingerprint;

-- Chỉ khi affected_rows = 1:
-- đánh dấu RT1 consumed, ghi RT2 active, ghi issuance AT2,
-- cùng trong một transaction có ràng buộc cần thiết.

COMMIT;
```

The goal is not to use this exact SQL statement, but to verify **a linearizable atomic commit point**.

### Key assertions

| Failure point | Required outcome |
|---|---|
| CAS returns `affected_rows=0` | No usable successor token issued from the losing request |
| DB rollback before commit | RT1 is not permanently consumed when successor has not committed |
| Connection lost after commit | Clear state, retry handled per replay/idempotency contract |
| Commit retried by network library | Does not create an extra token generation |
| AS process crashes between token generation and DB commit | No usable token exists without a record |
| AS process crashes after commit but before response | Successor state exists; client must handle lost response safely |
| Two regions write concurrently | No two current tokens despite replication lag |

**Distinguish single-table atomicity from atomicity of the entire token issuance process.** If the AS writes the family to DB A and the access token to DB B without a cross-store transaction, an appropriate design must be used and intermediate states must be tested.

## 11. Lost response after commit: the easiest test to get wrong

Suppose the AS performed a valid rotation, but the response is lost over the network:

```mermaid
sequenceDiagram
    participant C as Client/BFF
    participant A as AS
    participant D as Token Store
    C->>A: Refresh RT1
    A->>D: Consume RT1; tạo RT2
    D-->>A: Commit thành công
    A--xC: Response AT2 + RT2 bị mất
    Note over C: Client chỉ còn RT1, không biết RT2
    C->>A: Retry RT1
    A->>D: RT1 đã CONSUMED
    D-->>A: Used token / replay signal
    A-->>C: invalid_grant; có thể revoke family
```

This is a situation that **cannot be solved by infinite retries**. If strict rotation design has no idempotency/grace, the client may be forced to **reauthorize** after a lost response. That reduces availability, but does not allow an already-consumed token to be reused.

### Two different policies requiring separate tests

**Policy A — Strict, no grace:**

- Retrying RT1 after commit is treated as reuse.
- The AS does not arbitrarily return RT2.
- It may revoke the current RT in the family.
- The client receives `invalid_grant`, stops retrying RT1, and requests a new authorization.

**Policy B — Protected retry handling mechanism:**

- The contract may support an **idempotency key**, bounded replay window, sender proof, or sufficiently strong transaction binding.
- If returning the same response, it must ensure an attacker holding the old RT cannot **obtain the successor RT** merely by knowing the old token.
- Do not turn a "60-second grace" into allowing anyone using RT1 to continue refreshing indefinitely.
- Tests must prove **there are no two independent chains** and replay attacks are still handled properly.

**Do not assume a grace window exists in OAuth 2.0.** This is an implementation trade-off that requires its own threat model and safety evaluation.

## 12. BFF-side tests: single-flight and atomic token updates

If multiple requests simultaneously see the AT nearing expiry, the BFF should have only **one in-flight refresh per session/grant**:

```text
get_access_token(session):
    if cached_access_token has enough remaining_time:
        return cached_access_token

    acquire_single_flight_lock(session.grant_id)

    try:
        reload latest token state from shared store

        if another request already refreshed:
            return newly stored access token

        response = call_token_endpoint_with_current_RT()

        if response contains a new refresh token:
            atomically_replace_stored_RT_with_successor(response)
        else:
            apply explicit AS contract for missing refresh_token

        store access token and expiry coherently
        return new access token
    finally:
        release_lock()
```

### Multi-instance scenarios to test

- Two browser requests on the **same BFF instance**.
- Two requests hitting **two different BFF replicas**.
- One instance loses the lock while refreshing; the lock lease expires.
- Lock lost due to Redis failover.
- An old request overwrites RT2 with RT1 after another instance already refreshed.
- An RT2 response arrives late after another request's RT3 response.
- BFF restarts immediately after AS rotation commits.
- New token cached in one place while the old refresh token remains in the DB.

**CAS in BFF storage** helps prevent a stale writer from overwriting a newer generation. However, BFF CAS **does not replace AS replay detection**, because an attacker could send the RT directly to the AS if possessing the credentials and other conditions.

## 13. Scope during refresh: testing no privilege escalation

Per RFC 6749 section 6, if the client requests `scope` in a refresh token request, it must not include scopes not originally granted; if omitted, the scope is treated as equal to the original grant's scope.

Suppose the original grant has:

```text
granted scopes = {"orders:read", "orders:write"}
allowed audience = Orders API
```

Cases:

| Refresh request | Expectation |
|---|---|
| `scope` omitted | Does not exceed initial grant; per refresh contract |
| `scope=orders:read` | Can issue subset `orders:read` |
| `scope=orders:write` | Can issue subset `orders:write` when policy permits |
| `scope=orders:admin` | Do not issue ungranted scope |
| `scope=orders:read invoices:write` | Do not grant permissions for Billing API contrary to grant |
| Empty `scope=` | Handle per parser/contract; do not automatically grant all permissions |

**Do not use the client's new default scopes to expand a grant during refresh.** Rotation does not automatically increase privileges either; it is a security credential replacement mechanism.

### Scope across multiple generations

```text
RT1 family grant scopes: read, write
Refresh RT1 xin read -> AT2 scope read, RT2 được cấp
Refresh RT2 không có scope -> AS áp grant/RT binding theo hợp đồng
```

One point must be specified: **does the AS bind scopes to the whole grant or narrow the constraint of the successor refresh token?** Do not guess. Tests must confirm the actual policy, especially to prevent unexpected "narrow once, then a later request regains broader privileges."

## 14. Audience/resource and tenant across rotation

Rotation does not allow using a token at a different API.

Introspection after refresh might return:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

The RS must verify:

1. AS/issuer is a trusted registered source.
2. `active` is strictly boolean `true`.
3. Token audience matches the endpoint.
4. Scope satisfies the action.
5. Subject/tenant has permission on the specific record.
6. Token lifetime is still valid.
7. Sender binding, if the token was issued that way, is verified.

### Negative tests to include

- New token for Orders API sent to Billing API.
- Token from issuer B having the same `client_id` as issuer A.
- Refresh token of tenant A sent in tenant B's context.
- Token has `orders:read` scope, but user tries to view another user's order.
- Changing `resource` or audience after refresh to expand outside the grant.
- Metadata missing `scope`/`aud` required by RS: do not infer defaults.
- Token has `active:true` but is past trusted `exp`: do not allow.

**Successful refresh rotation does not prove a token is valid for every Resource Server.** The RS must verify permissions independently.

## 15. Old access token after refresh: avoid testing the wrong policy

A commonly written test:

```text
refresh RT1 -> AT2
assert AT1 inactive immediately
```

**This assertion is not true for every OAuth AS.** A new refresh token response **does not inherently revoke AT1**. AT1 may remain usable until expiration or be revoked under a separate policy.

Distinguish two configurations:

| Configuration | AT1 after refresh | What must be tested |
|---|---|---|
| **Independent access-token lifetime** | AT1 may stay active until `exp` | Do not assume AT1 invalid; RS still checks scope/aud/exp |
| **Rotate-and-revoke previous AT** | AS marks AT1 inactive per policy | New introspection returns inactive; measure RS cache |
| **Sender-constrained AT** | AT1 may stay active but requires proof from original sender | RS blocks replay lacking proof |
| **Grant/family compromise** | AS may revoke related ATs per policy | Verify accurate cascade and propagation time |

**The new access token** must have an unpredictable value and correct AS state. Do not assume a new token is "secure" merely because its string differs from the old token.

## 16. Expiration tests: do not turn rotation into infinite extension

A refresh token family may have an **absolute grant/family lifetime** or idle timeout per policy. Rotation on each use **does not automatically extend a refresh token indefinitely**.

Deadlines to distinguish:

| Deadline | Belongs to | Expectation |
|---|---|---|
| `access_token.exp` | Specific AT | RS rejects at/after `exp` |
| `refresh_token.exp` | Specific RT or grant policy | AS rejects expired RT |
| **Absolute family expiry** | Grant/RT family | Do not issue successor RT past absolute limit per policy |
| **Idle timeout** | Grant/family inactivity duration | May stop refresh per policy |
| `client_secret.valid_until` | Confidential client credential | AS rejects expired secret |
| **KMS key retirement** | Token storage keyring | Still-live records must be handled per migration policy |
| **Introspection cache TTL** | RS cache | Must not extend lifetime or state after revocation |

### Testing with a fake clock

```text
Given:
  AT1 expires at time 1000
  RT family absolute expiry is time 2000

When:
  refresh succeeds at time 1900

Then:
  RT successor must not bypass family absolute-expiry policy
  AT successor must satisfy its own expiration policy

When:
  clock advances to 2000

Then:
  refresh must fail if policy uses strict family expiry at 2000
  no new valid family is created from the expired grant
```

**Do not use `sleep(60)` to wait for a real token to expire in unit tests.** Use an injected clock; integration tests may use short TTLs in a test environment to verify real behavior.

## 17. Client secret rotation: testing two credential versions

A confidential client may have to replace `secret-A` with `secret-B`. This is rotation in **client authentication**, distinct from a refresh token family.

### Scenario without compromise incident

```text
T0: AS chấp nhận secret-A
T1: Đăng ký secret-B, có overlap khi sản phẩm hỗ trợ
T2: BFF/service instances chuyển sang secret-B
T3: Kiểm tra tất cả instances đã dùng B
T4: AS ngừng chấp nhận secret-A
T5: Theo dõi lỗi invalid_client, loại bản sao A
```

Tests:

- Within the valid overlap window, B works; A may still be accepted **strictly per contract**.
- After the deadline, **secret-A is rejected** (typically `invalid_client`).
- `client_id`, grant types, allowed scopes, and audiences do not escalate.
- Tokens issued prior to rotation do not automatically become inactive.
- No instance retains secret-A after rollout; AS failover incidents do not bring A back to life.
- Secrets are not logged in HTTP Basic, form body, config dumps, or traces.

### When a secret is compromised

Do not keep a wide overlap just to make rollout easy. Test the incident runbook with an **emergency cutover**, disable secret A immediately, and consider revoking grants/access tokens according to risk level.

**Do not use both `client_secret_basic` and `client_secret_post` in the same request as a "fallback."** OAuth requires clients not to use more than one authentication method in the same request.

## 18. `private_key_jwt` and mTLS rotation

### `private_key_jwt`

The client signs a JWT assertion with a private key; the AS checks the **registered** public key/JWKS.

An illustrative assertion:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1924988400,
  "exp": 1924988460,
  "jti": "assertion-unique-id"
}
```

Key tests:

- `kid=new` points to the newly registered public key; signature is valid.
- `kid=old` is only accepted within the published window.
- After retirement, signatures with the old key **no longer authenticate the client**.
- `alg=none` or algorithms outside the allowlist are rejected.
- Wrong `aud` for the endpoint/AS per profile is rejected.
- Expired `exp`, wrong `iss`/`sub`, and assertion replay per `jti` policy are rejected.
- Do not trust arbitrary `jku`/URLs supplied in a client assertion to fetch keys outside registration.
- When AS JWKS cache is stale, test key update latency and appropriate fail-closed behavior.

### mTLS

For mTLS client authentication per RFC 8705:

- A new certificate belonging to the registered client is accepted by the AS per policy.
- The old certificate stops being accepted after cutover or revocation.
- The TLS gateway does not trust self-asserted certificate headers from Internet callers.
- Rotating certificates does not arbitrarily alter `client_id`, scope, or grant.
- If the access token is **certificate-bound**, the RS must verify token binding against the actual certificate.
- A token bound to the old certificate may not be usable with the new certificate; **a process to issue a new token/binding** is needed, rather than simply swapping the cert and assuming all tokens survive.

**mTLS client authentication** and **mTLS certificate-bound access tokens** must be tested separately. The AS accepting a cert to issue a new token does not mean the RS automatically accepts an old token with a different cert.

## 19. Sender-constrained refresh token: a different testing branch

RFC 9700 describes **sender constraint** as a replay-protection mechanism that can serve as an alternative to rotation for public clients under BCP requirements.

For example, with DPoP or mTLS sender constraint:

- The token is bound to a trusted key/certificate.
- A party that only obtains the token string **without the private key** must not be allowed to use the token as the legitimate holder.
- Verify proof, signature, timestamp, `jti`, nonce when applicable, and token binding per profile.
- Rotating the sender key may require a process to issue a new token; do not arbitrarily allow an old token to use a different key.

### Differentiation matrix

| Refresh token model | What must be tested |
|---|---|
| **Rotation-only** | Old RT reused, replay detected and family revoked |
| **Sender-constrained-only** | RT copied without proof → rejected |
| **Rotation + sender constraint** | Both one-time state transition and proof binding must pass |
| **Neither mechanism** on public client | Does not meet BCP replay protection requirement, needs design fix assessment |

**Do not write tests that always require a new RT** for an AS using **non-rotating sender-constrained refresh tokens** if the profile/policy permits this option. The test suite must recognize the chosen mechanism.

## 20. HMAC lookup-key rotation for opaque tokens

Opaque reference tokens are usually random handles. The AS may store:

```text
token_fingerprint = HMAC_SHA256(lookup_key, raw_token)
```

When changing `lookup_key` from K1 to K2, the AS **cannot compute the K2 fingerprint solely from the K1 fingerprint** without the raw token.

### Compatibility approaches

- Each record stores a **key version**, or the AS maintains a set of valid key versions during the transition window.
- The lookup path receives the raw token provided by the caller and can try HMAC against trusted keys per policy.
- The AS knows the corresponding record/issuer/tenant and still verifies expiry, revoked, scope/aud.
- Once all tokens using K1 have expired/been revoked and retention allows, remove K1 from lookup.
- Do not add a raw bearer token column just to "make rehashing easy" if the AS previously intentionally avoided storing raw tokens.

### Mandatory tests

| Case | Expectation |
|---|---|
| Token T1 issued while K1 is active | Introspection finds T1 before rotation |
| Enable K2 for new issuance | Token T2 is looked up using K2 |
| T1 not yet expired during transition window | AS still looks up T1 via K1 when policy allows |
| T1 revoked | Even while K1 remains in lookup, T1 returns inactive |
| Remove K1 after old tokens expire | No valid tokens remain dependent on K1 |
| AS region A has K2 but region B has not received it | Test failover/replication without false conclusions |
| Key K1 compromised | Block/revoke per incident policy, do not blindly keep a long overlap |
| Lookup with fingerprint from different issuer | Do not map wrong record or grant cross-issuer access |

**Key rotation is not by itself token rotation.** A token T1 remains the same bearer credential throughout its lifetime, even though the AS changes how it indexes it with HMAC.

## 21. KMS/AEAD encryption-key rotation in the token store

The BFF may store **encrypted** refresh tokens (needing to recover the original value when refreshing). The AS may encrypt sensitive metadata or secrets that must be persisted. Testing **envelope encryption** must distinguish:

- **DEK:** data encryption key.
- **KEK:** key protecting/wrapping the DEK, usually managed by KMS/HSM.
- **Nonce/IV:** value that must satisfy AEAD uniqueness; in particular, AES-GCM must never reuse the same nonce with the same key.
- **AAD:** authenticated contextual data, which may bind tenant, record ID, and purpose.
- **Key version:** indicates which key is permitted to decrypt old records.

### Required tests

1. Records encrypted with an old DEK/KEK version still decrypt during the approved transition window.
2. New records use the new version.
3. Rewrapping the KEK does not alter the plaintext token.
4. Re-encrypting with a new DEK produces valid AEAD ciphertext/nonce/tag without improper nonce reuse.
5. Tampering with ciphertext/tag/AAD/tenant causes decryption failure, **not garbage plaintext**.
6. Premature deletion of the old key is caught by tests before rollout.
7. KMS timeout/403 must not turn into "allow using an undecryptable token."
8. Metadata encryption keys are not conflated with HMAC lookup keys and JWT signing keys.
9. Backup/restore is verified with the required key versions.
10. Do not log raw tokens, plaintext DEKs, or KMS responses containing secrets.

**Rewrapping a KEK differs from re-encrypting data with a DEK.** Tests must reflect the real key hierarchy rather than using a single "rotation passed" label for every key tier.

## 22. Introspection before, during, and after rotation

Even when refresh tokens and credentials are rotated properly, the **opaque access token** sent to the RS still needs verification.

Example request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_AT2&token_type_hint=access_token
```

Valid response in context:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

### What to verify

| Condition | Expected |
|---|---|
| AT2 unexpired, unrevoked, matches policy | AS can return `active:true` |
| AT2 revoked | AS returns `active:false` in caller context |
| Old AT1 still unexpired, no AT cascade policy | May remain active |
| AT1 revoked due to rotate-and-revoke policy | AS returns inactive |
| AS timeout or token DB unreadable | Do not return false active; RS fails closed if no unexpired cache exists |
| `active` as a string instead of boolean | RS rejects invalid response |
| Scope/audience not provided but required by RS | RS does not grant permissions on its own |
| Issuer outside RS's trust domain | RS rejects |
| Caller not authorized to introspect token | AS returns result per RFC 7662/policy without leaking metadata |
| Token is sender-constrained but proof does not match | RS rejects even if `active:true` |

**Do not use a self-declared client ID from a request header to infer which client a token belongs to.** Rely on AS-verified metadata or an equivalent trusted mechanism.

## 23. Introspection cache and revocation propagation time

A token revoked by the AS may still remain in a **positive cache** at the RS. This is a dedicated check alongside rotation:

```text
10:00:00  AS phát AT1, RS introspect -> active:true, cache 30s
10:00:08  AS revoke AT1 (theo policy)
10:00:15  RS còn cache AT1 -> có thể còn cho phép
10:00:30  Cache hết TTL
10:00:31  RS introspect AT1 -> active:false
```

**Do not assume every RS denies immediately just because the revocation endpoint returned HTTP 200.** An SLO measuring `t_rs_deny - t_revoke_commit` and an invalidation mechanism are needed if business requirements demand a window shorter than the cache TTL.

### Calculating TTL with a trusted `exp`

```text
remaining_seconds = token_exp - trusted_now
effective_ttl = max(0, min(policy_max_ttl,
                           remaining_seconds - safety_margin))
```

Positive cache **must not exceed `exp`**; the RS must still check the deadline on authorization rather than trusting Redis eviction alone.

### Test cases

- Token just revoked while RS positive cache is still valid.
- Invalidation event arrives at RS before and after a new introspection.
- Events duplicated, arriving out of order, or lost.
- Cache key missing issuer/tenant/RS identity.
- RS restarts, loses cache, reloads state.
- AS returns 503 on cache miss; RS denies without causing business side effects.
- Positive cache expired past TTL yet used due to uncontrolled `stale-if-error`.
- Negative cache `active:false` retained too long in a model with issuance races.
- Cached metadata from RS-A used at RS-B despite differing introspection permissions.
- Token missing `exp` when the contract requires a deadline; RS does not infer a default lifetime.

## 24. Fault injection: testing errors at every rotation point

A reliability test suite needs to **actively break the system** at critical state-transition points.

| Fault injection point | Risk | Expectation |
|---|---|---|
| Before RT lookup | AS has no token proof | Do not issue a new token |
| After lookup, before CAS | State may be changed by another request | CAS/transaction prevents lost update |
| Inside DB transaction | Half-commit | Proper rollback; do not emit an orphaned usable token |
| After commit, before serializing response | Client lacks the new RT | Retry behavior per contract, no second branch created |
| Token response interrupted mid-stream | Client receives incomplete data | Do not save partial token, do not retry infinitely |
| BFF fails to write new RT to DB | BFF only retains old RT | Do not continue refreshing arbitrarily; recovery/reauth per policy |
| BFF process crashes after receiving response | New RT may be lost | Do not resurrect old RT; audit and recovery plan |
| AS instance restarts | Local cache lost | State comes from authoritative store |
| Region partition | Two instances may think RT is current | Do not create two successors per consistency requirement |
| Invalidation event lost | RS continues caching active | TTL is the final bound; measure lag |
| KMS unavailable | Cannot decrypt original RT | Do not grant access, dependency error |
| Client secret rotation not fully rolled out | Some instances get `invalid_client` | Alerting, rollback within proper window |
| AS clock skewed/reversed | Wrong `exp`/`nbf` | Security time controlled, fake-clock tests |
| Debug logging enabled | Raw token/secret leaks into traces | Redaction, no leaks |

**Checkpoints to verify:** "no credential leaked" and "no resource access granted when verification fails" are just as important as the HTTP response.

## 25. Distributed testing: multi-region and split-brain

When the AS runs across multiple regions, token rotation can be broken by **eventual consistency** on family records.

```mermaid
flowchart TD
    C["Client refresh RT1"] --> A["AS region A"]
    C2["Replay/concurrent refresh RT1"] --> B["AS region B"]
    A --> S1[("Replicated store A")]
    B --> S2[("Replicated store B")]
    S1 <-->|"Replication lag"| S2
    A --> X["RT2-A?"]
    B --> Y["RT2-B?"]
    X --> Z{"Có hai successor current?"}
    Y --> Z
    Z -- Có --> F["FAIL: Vi phạm invariant"]
    Z -- Không --> P["PASS nếu state và replay policy đúng"]
```

### Technical test

1. Stand up two AS instances with the same client/family.
2. Intentionally increase replication lag between the two regions or simulate a partition.
3. Send **the same RT1** to both regions in parallel.
4. Observe the committed version/generation at the authoritative source.
5. Verify there are no two independent usable successors.
6. Restore connectivity and verify state converges **without resurrecting the old RT**.
7. Try refreshing again with every token obtained from the responses.
8. Check introspection/access-token state results after reconciliation.

If the DB does not support cross-region atomic consistency, a strategy must be chosen: **routing the family to a single writer**, a consensus/linearizable store, fencing, or restricting failover behavior. **Do not rely solely on "eventual consistency will eventually sort it out"** when it allows two refresh tokens to remain valid simultaneously.

### Failover and rotating keys

At the same time, HMAC lookup-key rotation or client secret rotation may be occurring. Test an AS in region B that does not yet know the new key version:

- Must not grant access by falling back to an untrusted key.
- Must not report a token as non-existent if the real cause is **missing key material/replication state** required by policy.
- Have health/readiness gates before shifting traffic to a new region.
- Have metrics for replication lag and key version skew.

## 26. OAuth error scenarios to classify properly

| Scenario | Where it occurs | Appropriate outcome |
|---|---|---|
| Refresh token expired/revoked/consumed | AS token endpoint | Typically `invalid_grant` |
| Wrong client secret/private key/cert | AS token endpoint | `invalid_client` |
| Valid client but not authorized for grant | AS token endpoint | `unauthorized_client` |
| Refresh request asks for scope exceeding grant | AS token endpoint | Do not grant expanded permissions; `invalid_scope` or appropriate error |
| AS timeout/DB error before/after commit | Client ↔ AS | Network/5xx/unknown, **do not assume RT is unused** |
| Access token already inactive at AS | RS | 401 `invalid_token` per RFC 6750 |
| Access token active but missing scope | RS | 403 `insufficient_scope` |
| Access token active but different tenant/ACL | RS | 403/404 per policy |
| AS introspection timeout, RS cache miss | RS | Fail closed; possibly 503 |
| Client receives HTTP 200 but fails to save new RT | Client/BFF | Internal state storage error; **do not restore old RT** |
| mTLS certificate rotation and bound token lacks proof | RS | Reject token per sender-constraint profile |

### Illustrative token endpoint response

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Do not include internal causes like `family_id`, `current_generation`, or raw tokens in client error responses** unnecessarily. The AS can log the reason internally (with secrets redacted) for investigation.

### When the client receives `invalid_grant`

Do not retry continuously using the **same RT**. The BFF should stop refreshing, mark the session/grant as needing reauthorization per contract, protect remaining stored tokens, and avoid creating a login loop.

## 27. Designing the test harness: fast, reproducible, independent of wall-clock time

A **test harness** should allow:

- Standing up an AS with a mock token store or an isolated test database.
- Creating clients/tenants/grants/RT families via **fixtures**.
- Injecting a **clock** into the AS and BFF to advance time in a controlled way.
- Setting barriers for concurrent requests.
- Swapping the transport to inject timeouts **before commit, after commit, and during response**.
- Observing state transitions at the authoritative store, not just HTTP.
- Simulating RS introspection/cache and business authorization.
- Recording test metrics **without raw RT/AT/secrets**.
- Cleaning up test data after runs; never using production clients.

### Sample fixture structure

```yaml
test_fixture:
  issuer: "https://auth.test.example"
  client:
    id: "orders-bff-test"
    type: "confidential"
    allowed_grants: ["authorization_code", "refresh_token"]
    allowed_scopes: ["orders:read", "orders:write"]
  grant:
    id: "grant-test-1"
    subject: "test-user-1"
    tenant: "tenant-a"
    scopes: ["orders:read"]
    audiences: ["https://api.test.example/orders"]
  refresh_family:
    id: "family-test-1"
    generation: 1
    state: "ACTIVE"
  fake_clock:
    now_epoch_seconds: 1924988400
  policy:
    strict_rotation: true
    replay_revokes_family: true
    grace_seconds: 0
    introspection_cache_max_seconds: 30
```

**This fixture is an illustrative configuration**, not a standard OAuth AS YAML format.

### Tests must clean up data by ownership

Each test creates its own issuer/client/grant/tenant or namespace to ensure isolation. If 100 tests share the same family, one replay test can revoke the family and cause other tests to fail intermittently.

## 28. Strict refresh rotation test pseudocode

Goal: prove **the old RT is consumed** and **replay causes the family, per policy, to no longer grant refreshes**.

```typescript
// Pseudocode TypeScript; những hàm testHarness.* là giả định.
test("rotates and detects reuse", async () => {
  const fx = await testHarness.createGrant({
    scopes: ["orders:read"],
    audience: "orders-api",
    strictRotation: true,
    replayRevokesFamily: true,
  });

  const first = await fx.client.refresh(fx.rt1);
  expect(first.status).toBe(200);
  expect(first.body.refresh_token).toBeDefined();
  expect(first.body.refresh_token).not.toBe(fx.rt1);

  const rt2 = first.body.refresh_token;
  const snapshot1 = await fx.inspectFamily();
  expect(snapshot1.currentGeneration).toBe(2);
  expect(snapshot1.activeRefreshTokenCount).toBe(1);
  expect(snapshot1.statusOfRt1).toBe("CONSUMED");

  const replay = await fx.client.refresh(fx.rt1);
  expect(replay.body.error).toBe("invalid_grant");

  const snapshot2 = await fx.inspectFamily();
  expect(snapshot2.familyStatus).toBe("REVOKED");

  const afterReplay = await fx.client.refresh(rt2);
  expect(afterReplay.body.error).toBe("invalid_grant");

  await fx.assertNoUnauthorizedTokenIssued();
  await fx.assertNoRawSecretsInLogs();
});
```

**Do not log `first.body.refresh_token` or `rt2` in assertion failure output.** Test frameworks sometimes print full expected/actual values on failure; redaction or test-only secret wrappers are needed.

## 29. Concurrency test pseudocode with barrier

A concurrency test should ensure requests collide in the **same read/commit window**:

```typescript
test("only one refresh transition commits", async () => {
  const fx = await testHarness.createStrictRotationGrant();
  const requests = 20;

  // Cản các worker ngay trước thao tác commit/CAS.
  fx.asFaultHooks.pauseAt("before_family_cas");

  const calls = Array.from({ length: requests }, () =>
    fx.client.refresh(fx.rt1)
  );

  await fx.asFaultHooks.waitUntilAtLeastTwoPaused();
  fx.asFaultHooks.releaseAll();

  const results = await Promise.allSettled(calls);
  const history = await fx.getCommittedTransitionHistory();

  expect(
    history.filter((x) => x.fromGeneration === 1).length
  ).toBe(1);

  expect(await fx.countCurrentRefreshTokens()).toBeLessThanOrEqual(1);
  expect(await fx.countIndependentSuccessorBranches()).toBe(0);
  await fx.assertNoTokenFromUncommittedTransitionIsUsable();

  // Không assert rằng family nhất thiết còn ACTIVE:
  // request thua có thể kích hoạt replay-family revocation theo policy.
});
```

**Subtlety:** With 20 concurrent requests, one wins and the others become reuse. Under a strict policy, the family may be revoked. Therefore, the test **should not simultaneously require "one succeeds" and "the family remains active."** The core point is no multiple commits and no usable branches outside policy.

### Linearizability testing

Record an event history:

```text
call RT1 request A at t1
call RT1 request B at t2
commit rotate RT1 -> RT2 at t3
reject RT1 request B at t4
return RT2 to A at t5
```

Check that **successful committed operations** can be ordered validly under the **single-use per RT** contract. The system must distinguish `commit` from `HTTP response delivered`.

## 30. Fake clock and deadline test pseudocode

```typescript
test("rotation never bypasses absolute family expiry", async () => {
  const clock = testHarness.fakeClock(1000);
  const fx = await testHarness.createGrant({
    clock,
    familyExpiresAt: 2000,
    refreshTokenExpiresAt: 2000,
  });

  clock.set(1999);
  const beforeExpiry = await fx.client.refresh(fx.currentRefreshToken);
  expect(beforeExpiry.status).toBe(200);

  clock.set(2000);
  const afterExpiry = await fx.client.refresh(
    beforeExpiry.body.refresh_token
  );

  expect(afterExpiry.body.error).toBe("invalid_grant");
  await fx.assertNoTokenIssuedAfterFamilyExpiry();
});
```

Test boundaries `t = exp - 1`, `t = exp`, `t = exp + 1`, for both **when the token is used** and **when the transaction commits** per policy.

### Do not use a fake clock to "fix" system time bugs

Independent tests should verify:

- The AS uses **UTC/epoch seconds** properly.
- `expires_in` is a duration in seconds in the token response, not a Unix timestamp.
- The RS does not compare millisecond `Date.now()` directly against second-based `exp`.
- Clock skew between AS and RS has a finite policy.
- Old revoked tokens cannot be "revived" when the clock is turned backward.

## 31. Testing BFF/session cookies during refresh rotation

In a web app using a BFF, the browser typically holds only an `HttpOnly` **session ID**; the BFF stores access/refresh tokens server-side. That adds another layer of state to test.

| Scenario | Expectation |
|---|---|
| Two tabs send requests concurrently when AT is near expiry | BFF single-flight/lock avoids two unnecessary refreshes |
| Session already logged out but BFF still has RT in store | Do not refresh from a revoked session |
| Session cookie expired while RT is still valid | Do not use RT to silently resurrect session contrary to policy |
| New RT saved, API response to browser fails | BFF does not roll back RT due to business response error |
| RT rotation succeeds, session record commit fails | Classify error and recover/re-auth; do not reuse old RT indefinitely |
| CSRF request to sensitive BFF endpoint | BFF blocks per CSRF/Origin policy |
| Server-side session revoked concurrently with refresh | Do not grant access/continue session contrary to revoke decision |
| Two BFF replicas save tokens for the same session | Do not overwrite newer generation with older generation |
| New access token is for the wrong audience | Do not forward token to an RS for the wrong resource |
| BFF encounters KMS decrypt error | Do not return raw RT/ciphertext and do not call token endpoint with corrupted data |

**The refresh token must not be sent to the RS.** It belongs on the client/BFF → AS token endpoint path, not the browser → business API path.

## 32. Comprehensive test table: refresh rotation correctness and security

The tests below apply to the **strict rotation policy** defined in section 4, unless another policy case is explicitly noted.

| # | Scenario | Expectation |
|---:|---|---|
| 1 | Current RT1, valid client and grant | AS can issue AT2 + RT2 |
| 2 | RT2 equals RT1 | Test fails; token was not rotated per policy |
| 3 | RT1 reused after already consumed | Do not issue token from RT1 |
| 4 | RT1 reuse after rotation | AS detects replay/family per policy |
| 5 | RT2 after family revoked due to RT1 replay | Cannot refresh |
| 6 | Random RT never issued | `invalid_grant`; do not arbitrarily revoke another family |
| 7 | RT expired before use | Do not issue token |
| 8 | RT revoked via RFC 7009 | Cannot refresh again |
| 9 | Grant revoked | None of the related RTs issue new tokens |
| 10 | Client registration disabled | Refresh blocked per client policy |
| 11 | Wrong confidential client secret | `invalid_client` |
| 12 | RT belonging to client A used by client B | Do not issue token; do not leak metadata |
| 13 | Public client using rotation per BCP | Old RT can no longer be reused |
| 14 | Sender-constrained RT used without proof | Do not issue token per binding |
| 15 | Refresh response lacks new RT in strict mode | Contract violation; client does not silently keep RT1 |
| 16 | AT2 scope exceeds original grant | Test fails |
| 17 | AT2 audience not granted | Test fails |
| 18 | Refresh omits `scope` after default scope increased | Must not automatically escalate privileges |
| 19 | Refresh requests a subset scope | Only issue within grant/policy |
| 20 | Refresh asks for new scope outside grant | Do not grant additional permissions |
| 21 | RT2 issued, state still holds only RT1 | Atomicity violation |
| 22 | RT1 consumed without committed successor due to rollback | Commit consistency violation unless another valid outcome exists |
| 23 | 20 concurrent refreshes with same RT1 | No more than one committed transition |
| 24 | Requests to two AS regions | No two current successors |
| 25 | AT2/RT2 response lost after commit | Retry per contract, no duplicated token/family |
| 26 | Client retries RT1 infinitely | Client stops, handles reauth instead of creating a storm |
| 27 | BFF receives multiple concurrent requests | Single-flight/CAS works |
| 28 | Stale BFF overwrites RT2 with RT1 | Store blocks lost update |
| 29 | RT1 replayed after RT2 already refreshed into RT3 | No valid current RT if family revokes per policy |
| 30 | AS process crashes before commit | Do not issue orphaned usable token |
| 31 | AS process crashes after commit | No double-commit on recovery |
| 32 | DB transaction rollback | Do not leave invalid stale current state |
| 33 | AS 503/timeout | Do not assume token is definitely unconsumed |
| 34 | RT family absolute expiry reached | Do not refresh past limit |
| 35 | Idle timeout reached | Do not refresh if policy has idle timeout |
| 36 | AS clock moves backward | Does not revive consumed/expired RT |
| 37 | AS does not support grace but client expects grace | Test detects contract mismatch |
| 38 | AS supports grace with sender binding | Does not create two branches and still detects abuse per design |
| 39 | Opaque AT2 introspection active with valid metadata | RS checks aud/scope/ACL |
| 40 | AT1 unexpired, no access-token revoke policy | Do not assume inactive by default |
| 41 | AT1 already revoked per policy | AS introspection inactive, RS rejects |
| 42 | AT2 used at wrong audience | RS rejects |
| 43 | AT2 right audience, missing scope | RS rejects |
| 44 | AT2 right scope, different tenant | RS rejects ACL |
| 45 | Introspection missing `exp` when RS contract requires it | RS does not grant access |
| 46 | Introspection `active:"true"` as string | RS rejects protocol/schema |
| 47 | Introspection timeout + cache miss | RS fails closed |
| 48 | AS returns `active:false` | RS rejects `invalid_token` |
| 49 | Positive cache exceeds `exp` | Test fails |
| 50 | RS has not yet seen revocation due to cache | Measure lag and apply SLO |
| 51 | Duplicate/out-of-order invalidation events | Idempotent/version-aware |
| 52 | RS cache key missing issuer/tenant/caller | Do not reuse wrong metadata |
| 53 | Token revoked but AS replica stale | Test detects consistency lag |
| 54 | Raw RT/AT printed in failed-test logs | Redaction works |
| 55 | Public client embeds `client_secret` in JS | Do not treat that as secure auth |
| 56 | BFF logout, session cookie still saved in browser | Server rejects session |
| 57 | BFF refreshes token whose family was revoked | Do not attempt to keep refreshing |
| 58 | RT stored in plaintext in debug snapshot | Security policy test catches it |
| 59 | Token response has wrong cache headers | Test identifies token caching risk |
| 60 | AS issues RT2 for wrong client_id | Do not issue/cross-client isolation |
| 61 | Token revoked and AS/KMS fails | Do not fail-open |
| 62 | Token rotated and client re-enabled after disable | Revoked token does not revive automatically |
| 63 | Token in one tenant refreshed via another tenant | AS rejects |
| 64 | Stress 1000 concurrent families | No state/lock leakage across families |
| 65 | Same family refreshed/revoked concurrently | Outcome serializable per contract |

**This table is a test checklist, not a procedure for directly attacking a live system.** Run only in test/staging environments and on authorized test clients/grants.

## 33. Supplementary matrix: credential and key rotation

| # | Type | Scenario | Expectation |
|---:|---|---|---|
| 66 | Client secret | New secret B registered | Request using B succeeds if grant/policy passes |
| 67 | Client secret | Secret A within valid overlap | Accepted strictly within time/scope window |
| 68 | Client secret | Secret A after retirement | `invalid_client` |
| 69 | Client secret | AS region B has not received retirement | Do not let A revive outside SLO |
| 70 | Client secret | Secret A compromised | Emergency cutover/cascade per playbook |
| 71 | `private_key_jwt` | Assertion signed with new key matching `kid` | AS authenticates successfully |
| 72 | `private_key_jwt` | Old key after retirement | AS rejects |
| 73 | `private_key_jwt` | Wrong/replayed `aud`/`exp`/`jti` | AS rejects per policy |
| 74 | `private_key_jwt` | `alg=none`/unregistered key | AS rejects |
| 75 | mTLS | New cert matches client registration | AS authenticates successfully |
| 76 | mTLS | Old or mismatched cert | Rejected per cutover policy |
| 77 | mTLS bound AT | Old token + new cert mismatches binding | RS rejects |
| 78 | HMAC lookup | T1 issued with key K1 | Lookup before rotation succeeds |
| 79 | HMAC lookup | K2 enabled, T2 issued | New token looked up via K2 |
| 80 | HMAC lookup | T1 unexpired when K2 enabled | K1 lookup still works per policy |
| 81 | HMAC lookup | K1 retired too early | Test catches availability gap |
| 82 | HMAC lookup | K1 compromised | Emergency handling does not accept prolonged overlap |
| 83 | KMS/AEAD | Rewrap DEK with new KEK | Plaintext token unchanged |
| 84 | KMS/AEAD | Re-encrypt DEK, valid new nonce | Decrypt and tag verification succeed |
| 85 | KMS/AEAD | Ciphertext/tag/AAD tampered | Decryption fails, no access granted |
| 86 | KMS/AEAD | Old key deleted before migration | Test detects decrypt outage |
| 87 | KMS/AEAD | Backup restore of old record | Decryptable with permitted key version |
| 88 | JWT AS signing | New JWKS distributed | RS verifies new JWT with right `kid` |
| 89 | JWT AS signing | Old key retired while old JWTs remain unexpired | Only do per policy and SLO; avoid unexpected outages |
| 90 | Session ID | Rotate after login/privilege elevation | Old session cannot be reused per policy |
| 91 | All types | Raw secret/key/token in logs | Test fails, redaction mandatory |

### Priority grouping

**P0 — prevent unauthorized issuance/takeover:** RT reuse, concurrent RT, client/grant binding, scope escalation, family revocation, fail-open, token from another region.

**P1 — operational safety:** post-commit retry, BFF single-flight, key retirement, JWKS/cache propagation, KMS outage, logout/revoke SLO.

**P2 — integration quality:** headers, metrics, backup restore, expiry/rollout testing across multiple browsers/instances.

In CI, **unit + state-machine + deterministic concurrency** tests can run frequently, while chaos/multi-region/load tests run in controlled pipelines. Do not drop P0 from releases merely because multi-region tests are resource-intensive.

## 34. Property-based and state-machine testing

Writing individual case-by-case tests is helpful, yet can miss unexpected operation sequences. **Property-based testing** generates many valid sequences of actions:

```text
Actions:
  ISSUE_GRANT
  REFRESH(current_RT)
  REFRESH(old_RT)
  REVOKE_ONE_RT
  REVOKE_FAMILY
  DISABLE_CLIENT
  ENABLE_CLIENT
  ADVANCE_CLOCK
  PARTITION_REGION
  RESTORE_REGION
  ROTATE_LOOKUP_KEY
  INTROSPECT_AT
```

### Properties that must hold at every step

```text
P1: active_RT_count_per_family <= 1 (strict policy)
P2: used_RT cannot independently produce another active successor
P3: revoked_family cannot issue another token through its old grant
P4: client_disabled cannot issue tokens according to disable contract
P5: access_token authorized at RS implies trusted active, aud, scope and ACL
P6: token exp reached => no new RS authorization
P7: metadata from issuer/tenant X cannot authorize issuer/tenant Y
P8: no plaintext credential appears in logs/errors/test fixtures output
```

The test runner should save the **seed** and a token-redacted trace to reproduce failures; when a property fails, **shrink** the action sequence to a minimal case.

### Caution with the reference model

The test model must know the policy: strict rotation or sender-constrained, whether the RT family has grace, whether old access tokens are revoked. If the model assumes the wrong policy, property-based tests can "detect bugs" in valid product behavior or miss real bugs.

## 35. Load and performance tests observing security state

Running high throughput can uncover rare races, yet can also produce misleading metrics if only counting successful requests.

### Metrics to collect

| Metric | Meaning |
|---|---|
| `refresh_rotation_success_total` | Number of successful rotation transitions |
| `refresh_reuse_detected_total` | Number of detections of consumed RT resubmission |
| `refresh_family_revoked_total` | Number of revoked families, by internal reason |
| `refresh_cas_conflict_total` | Number of CAS-losing transitions, requiring concurrency classification |
| `refresh_latency_p95/p99` | Token endpoint latency |
| `refresh_state_commit_latency` | State transition latency |
| `bff_single_flight_contention_total` | Number of duplicate refreshes prevented at BFF |
| `introspection_cache_hit_ratio` | Positive cache ratio at RS |
| `revocation_detection_delay` | Delay until RS rejects a token revoked by AS |
| `jwks_or_key_version_skew` | Key disparity across regions/services |
| `token_post_exp_acceptance_total` | Requests permitted after trusted token deadline |
| `rotation_unauthorized_issuance_total` | Number of tokens issued violating invariants; **must be 0** |
| `replayed_RT_accepted_total` | Number of times an old RT was accepted outside contract; **must be 0** |

Do not use `refresh_token` or `access_token` as Prometheus/metric labels. Use controlled test operation IDs/issuer/client IDs and an **HMAC token fingerprint** if bounded correlation is needed.

### Suggested SLOs to quantify by system

For example, an organization might set:

```text
No unauthorized successor branch:             100%
No privilege escalation during refresh:        100%
No token accepted after verified expiration:   100%
Client credential old-version rejection:       within approved cutover SLO
RS revocation enforcement:                     within documented SLO
Refresh error classification quality:          measured in staging
```

Do not invent a number like "every revocation must reach every RS in 1 second" if the architecture still has a 30-second cache and AS replication delay. **Set SLOs based on the threat model and real measurements.**

## 36. Security logging and forensic assertions

Rotation involves sensitive credentials; tests can accidentally leak tokens via failure output.

### Fields that must not be logged verbatim

- Raw `access_token`, `refresh_token`, and `client_secret`.
- `Authorization` header containing Bearer/Basic.
- `client_assertion` and private keys used for `private_key_jwt`.
- Session cookies, KMS plaintext DEKs, mTLS private keys.
- Introspection request bodies containing tokens and response metadata with unnecessary PII.
- Raw tokens in URLs, test snapshots, exception traces, CI artifacts.

### Illustrative audit event

```json
{
  "event": "oauth.refresh_rotation",
  "issuer": "https://auth.example.com",
  "client_id": "orders-bff",
  "family_ref": "non_secret_family_reference",
  "old_generation": 2,
  "new_generation": 3,
  "result": "committed",
  "request_id": "req-8a1"
}
```

**No raw token needs to be recorded** to audit a state transition. In production, a token family ID may still be sensitive metadata; access permissions and retention must be restricted.

### Audit assertions

- Every successful commit has exactly one correlation event.
- Replay is recorded as a security event without leaking the token.
- AS timeouts are not mislogged as "refresh token expired."
- Expired old credentials at the AS have a separate metric.
- An RS rejecting due to `active:false` does not guess the exact reason if the AS does not disclose it.
- Sensitive events carry `request_id` and authenticated issuer/client/tenant.

## 37. End-to-end integration test example: BFF → AS → RS

Assumptions:

- BFF `orders-web` is a confidential client.
- Browser holds only `__Host-session`, BFF stores the refresh token securely server-side.
- AS issues opaque access tokens for Orders API.
- RS introspects via RFC 7662 and checks `orders:read`.
- RT rotation is strict, replay revokes the family.
- RS uses a positive cache of at most 20 seconds, capped at `exp`.

### Test scenario

```text
Given:
  Session S is valid.
  RT1 is current for family F.
  AT1 is near expiry.
  User U can read Order 42.

When:
  Two browser requests arrive simultaneously.
  BFF single-flight executes one refresh RT1.
  AS atomically consumes RT1 and commits RT2 + AT2.
  BFF atomically stores RT2.
  BFF sends AT2 to Orders API.

Then:
  At most one AS refresh transition commits.
  No sibling refresh token is active.
  RS introspection validates AT2 active + correct issuer/aud/scope.
  RS checks U's access to Order 42.
  Both browser requests receive results according to BFF policy.
  No RT1 or RT2 is exposed to browser or logs.
```

### Retrying with actual replay

```text
When:
  A separate authorized test actor replays RT1.

Then:
  AS returns invalid_grant.
  AS triggers family revocation according to strict policy.
  Subsequent RT2 refresh fails.
  The client is driven to a safe reauthorization path.
  Existing AT behavior is verified separately according to cascade policy.
  RS does not accept revoked AT once invalidation/TTL policy takes effect.
```

**Do not merge both tests into a single assertion that "every browser request succeeds" after replay**: if replay revokes the family, the client needs to terminate/reauthorize instead of continuing as normal.

## 38. Pre-release checklist for rotation features

### Policy and model

- [ ] Distinguished RT rotation, AT renewal, client secret/key/cert rotation, and AS lookup/KMS key rotation.
- [ ] Documented strict rotation/sender constraint/grace policy and rationale for the choice.
- [ ] Have a token family/grant model sufficient to detect used RTs.
- [ ] Have invariants for current RT count and one transition/RT.
- [ ] Defined whether old access tokens are revoked upon refresh.
- [ ] Defined grant scopes, audiences, tenant, and lifetime limits during refresh.
- [ ] Do not use new default scopes to automatically expand grants.

### Refresh path

- [ ] AS uses atomic transitions or an equivalent mechanism.
- [ ] Concurrent requests do not create two usable successors.
- [ ] RT reuse is blocked; family revocation per policy has been tested.
- [ ] Unknown tokens do not mistakenly revoke a family.
- [ ] Retry behavior after commit/lost response is documented and tested.
- [ ] BFF uses single-flight, CAS storage, and does not overwrite a new RT with an old one.
- [ ] Expired/revoked RTs cannot obtain new tokens.
- [ ] Client does not send refresh tokens to the RS or to the browser when using a BFF.

### Client credentials and key rotation

- [ ] New secret/key/cert accepted after registration and identity verification.
- [ ] Old credential rejected after cutover, including failover/multi-region.
- [ ] Fast incident-response cutover supported when a credential is compromised.
- [ ] `private_key_jwt` checks signature, alg, `kid`, `aud`, `exp`, `iss`/`sub`, and replay policy.
- [ ] mTLS client authentication and certificate-bound access tokens tested separately.
- [ ] HMAC lookup key rotation preserves unexpired old tokens per policy.
- [ ] KMS DEK/KEK rotation has rewrap/re-encrypt/restore tests.

### RS, cache, and security

- [ ] Opaque tokens introspected via a trusted AS.
- [ ] RS checks `active`, issuer, audience, scope, `exp`, and ACL.
- [ ] Positive cache does not exceed token lifetime and has a revocation SLO.
- [ ] AS 5xx/timeout is neither mistaken for `active:false` nor turned into `active:true`.
- [ ] RS fails closed when no unexpired result exists.
- [ ] Sender-constrained tokens, if used, have their proof verified at the RS.
- [ ] No side effects at business endpoints when a token is rejected.
- [ ] CI/test logs, APM, and metrics do not expose raw credentials.
- [ ] Concurrency, crash, retry, partial commit, multi-region, and clock boundary tests have run.
- [ ] Have a rollback/recovery plan that **does not resurrect** revoked RTs/credentials.
- [ ] Have audit, test evidence, owner, and specific release criteria/SLOs.

## 39. Self-check questions

**1. Why is checking `RT2 != RT1` not enough to prove refresh token rotation is secure?**

Because RT1 might still be usable, two concurrent requests could create two different RT2s, or the AS might not store the token family properly. You must verify **single current, atomicity, replay detection, revocation policy, and granted scope/audience**.

**2. If RT1 was already used to obtain RT2 and an attacker reuses RT1, what should the AS do under a strict replay policy?**

Deny issuance from RT1 and flag reuse. Under strict policy, the AS revokes the active refresh token in the family because it cannot tell which party holding the RT is legitimate.

**3. Must two concurrent refresh requests both return HTTP 200?**

No. The system must prevent double-commit and two usable successors. The losing request may be rejected/trigger replay detection per policy. Clients should use single-flight to avoid self-inflicted races.

**4. The AS committed RT2, but the client did not receive the response. Can the client retry RT1 indefinitely?**

No. RT1 is already consumed. Under strict rotation, retrying may be treated as replay and revoke the family. An idempotent retry/grace mechanism is only safe if designed and proven not to enable an attacker to use an old token to obtain a new RT.

**5. Does a successful refresh automatically make AT1 inactive?**

Not always. The old access token may stay active until `exp` unless the AS has a rotate-and-revoke policy or revokes the grant/token separately. Tests must rely on the contract.

**6. Are public clients always required to rotate if they use refresh tokens?**

Not if the AS uses **sender-constrained refresh tokens** with a replay-protection mechanism meeting the BCP. For public clients, a required replay-protection mechanism is needed, but there are choices based on profile and policy.

**7. When rotating the HMAC lookup key from K1 to K2, can the K2 fingerprint be computed from the K1 fingerprint?**

No. HMAC fingerprints are one-way. A key-version lookup solution or suitable migration for unexpired tokens is needed.

**8. Does rotating a client secret revoke all already-issued access tokens?**

Not automatically. The client secret authenticates the client at the AS; access tokens have an independent lifecycle at the RS. If incident policy requires blocking old tokens, cascading must be executed and tested.

**9. Why is a cached `active:true` introspection result still dangerous after revocation?**

Because the cache may not have seen the new state yet. The RS may only use the cache within TTL/contract; it must cap by `exp` and use invalidation or short TTLs to meet the revocation SLO.

**10. Why should an AS timeout not automatically return `invalid_grant` at the client or `invalid_token` at the RS?**

A timeout is an **unknown** outcome, not proof that a token is invalid. You must fail closed, distinguish dependency failures, not grant access, and handle retry/reauth properly instead of drawing a false conclusion.

**11. If a family was revoked due to RT1 replay, does re-enabling the client registration revive RT2?**

No under a permanent revocation policy. A new grant or valid reauthorization is required; a revoked family must not be restored merely by enabling the client.

**12. Token RT2 was issued for the Orders API, but a later request uses Bearer AT2 at the Billing API. Does rotation make it valid?**

No. The RS checks **audience**; rotation does not transfer permissions across APIs. The AS must issue tokens with resource/audience matching the grant and policy.

## Key Takeaways

**Testing rotation must prove security properties over time, not just check that a token or key changed value.** For **refresh token rotation**, verify the state machine, one-time use, replay detection, family revocation, concurrency, atomicity, retry on lost response, token/grant binding, scope/audience, and expiration. If a public client uses **sender-constrained refresh tokens** instead of rotation per RFC 9700, tests must verify **proof-of-possession and replay protection** under that mechanism.

**Do not equate refresh token rotation with access token revocation.** Opaque access tokens must still be verified by the Resource Server via introspection/trusted mechanisms, checking `active`, issuer, audience, scope, lifetime, and business permissions. Caching can delay revocation detection. **Client secret/private key/mTLS certificate rotation** and **HMAC lookup/KMS key rotation** have their own risks, deadlines, and tests; rollbacks must not resurrect revoked credentials. When the AS/DB/KMS fails, **fail closed**, protect secrets in logs, and clearly measure enforcement SLOs.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication](https://www.rfc-editor.org/rfc/rfc7523); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449); [RFC 7591 — OAuth 2.0 Dynamic Client Registration](https://www.rfc-editor.org/rfc/rfc7591); [RFC 7592 — Dynamic Client Registration Management](https://www.rfc-editor.org/rfc/rfc7592).
