# Rolling Back Rotation

**Rollback rotation** is the process of handling a failed **rotation** rollout—for example, refresh-token rotation failing during state write, a new software version failing to read old HMAC fingerprints, or a client failing to update Authorization Server (AS) credentials in time. "Rollback" sounds like **reverting everything to its previous state**, but for **security tokens**, doing so can lead to **reusing consumed refresh tokens, accepting revoked tokens, or reopening compromised credentials**.

For the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, it is necessary to understand how **opaque access tokens** have their state, scope, audience, and expiration metadata stored by the AS; how the **Resource Server (RS)** uses introspection to verify validity; and how to recover service after rotation without invalidating authentication decisions. Rotation may apply to **refresh tokens**, **HMAC keys for looking up opaque tokens**, **client secrets**, **keys used to sign JWTs**, or **routing/deployment version infrastructure**. **Each object has different rollback rules.**

> **Security principle:** **rolling back software or configuration does not mean rolling back token usage and revocation history**. Once a refresh token has been consumed, an access token has been revoked, or a credential has been confirmed leaked, do not restore it to "valid" just to get the system running again.

## 1. What do rotation and rollback actually change?

Three concepts to distinguish:

- **Rotate**: replace a credential or key material with a new generation, e.g., `R1 → R2`; may transition the old state to `consumed` or `retired`.
- **Rollback deployment/configuration**: revert to a code version, routing rule, feature flag, or configuration *known to be safe and still compatible*.
- **Rollback security state**: attempt to make consumed/revoked tokens or retired secrets valid again. This is generally **not** a permitted action, especially when leakage is suspected.

| Rotation target | State after rotation | What can be rolled back? | What must not be automatically restored |
| --- | --- | --- | --- |
| **Refresh token** | R1 consumed, new R2 active | Abort transaction **before commit**; fix token-issuance flow; recover via a new grant if needed | **Already consumed R1**, or family revoked due to reuse |
| **Opaque access token** | May issue new T2 and revoke T1 per policy | Restore verification/routing code | **Already revoked/expired T1** |
| **HMAC lookup/routing key** | K2 used for new tokens, K1 serves old tokens during transition | Revert to an allowed key version if **K1 is still safe**, keep dual-read/version mapping | Re-enabling a **compromised/revoked** key |
| **Client secret** | Secret S2 active, S1 preparing to retire | Switch back to old credential **only when S1 is still accepted and not leaked**, via a controlled change | Secret invalidated due to compromise |
| **JWT signing key** | Sign new JWTs with K2, verifiers accept key set per policy | Temporarily revert to signing with safe K1 if approved; keep verifying valid old JWTs | Accepting signatures from a compromised key, or skipping `iss/aud/exp` checks |
| **Shard map/DB migration** | Bucket moved from shard A to B | Revert routing to A after reconciling state and revoke events | Restoring an old snapshot that brings revoked tokens back to life |

**Opaque tokens do not have to be rotated on every API request.** Usually refresh tokens are replaced when used at the token endpoint, while access tokens have short TTLs and are reissued per grant/refresh. **Do not treat access-token issuance, refresh-token rotation, and key rotation as a single operation.**

## 2. Why is rolling back rotation dangerous?

Suppose the client holds refresh token **R1**. The AS processes a refresh:

```text
Trước refresh:
  refresh family F: R1 = active

Sau refresh thành công:
  refresh family F: R1 = consumed, R2 = active
  access token mới: T2

Rollback sai:
  R1 = active, R2 = active  // CẤM: hai credential có thể sử dụng đồng thời
```

If an attacker already stole R1, **making R1 active again** creates a replay opportunity. If the AS is performing **refresh-token rotation to detect token reuse**, rolling back old state also destroys evidence of reuse.

Situations commonly mistaken for a need to roll back:

1. **Client did not receive the response** due to network loss after the AS already committed R2.
2. **Two concurrent refresh requests** with the same R1; one succeeds, one is rejected.
3. **AS just deployed new logic** yet the old version does not understand the `consumed` state or version field.
4. **Token lookup HMAC just changed**, causing the AS to miss unexpired opaque tokens.
5. **Revocation event was written on the new shard**, yet rolling back routing makes the system read an old snapshot.
6. **Client secret S2 was not rolled out everywhere yet**, yet S1 was already disabled.

All show `401/invalid_grant` or `active: false` errors, yet **their causes and fixes differ**. Never use a single "Rollback all tokens" button for every case.

## 3. Refresh token rotation lifecycle: states that cannot be arbitrarily reversed

With opaque refresh tokens, the AS can manage a **token family** and each refresh issues a new generation:

```mermaid
stateDiagram-v2
    [*] --> R1_Active: Grant hợp lệ, cấp R1
    R1_Active --> R1_Consumed: Refresh hợp lệ, commit R2
    R1_Consumed --> R2_Active: R2 là token hiện hành
    R2_Active --> R2_Consumed: Refresh hợp lệ, commit R3
    R1_Consumed --> Family_Revoked: R1 bị replay, policy phát hiện reuse
    R2_Active --> Family_Revoked: User revoke / phát hiện rủi ro
    R2_Consumed --> R3_Active: R3 là token hiện hành
    R3_Active --> Family_Revoked: Thu hồi grant/family
    Family_Revoked --> [*]
```

The diagram only illustrates one **implementation model**. Replaying a consumed refresh token may lead to revoking the **active refresh token** in the family under the reuse-detection policy. In many systems, the AS **cannot tell** whether a second request using R1 is a legitimate client retry or an attacker replay; therefore it must prioritize safety and use the designed session/authorization recovery procedure.

**Core invariants:**

- Within a single-use rotating refresh-token family, only the **current generation is accepted** per policy; do not accept R1 and R2 in parallel due to rollback.
- An old **consumed** generation does not automatically return to active when the system errors or rolls back binaries.
- A **revoked** token family must not be resurrected simply by toggling a flag; issue a new grant/refresh token after authentication/authorization when appropriate.
- New scope must not exceed granted permissions; audience and binding are not expanded after an incident.
- Expired tokens remain expired; rollback **does not shift `exp`** or erase revocation history.

### Distinguishing operational errors from security state

| Phenomenon | Correct classification | Action |
| --- | --- | --- |
| Refresh transaction fails **before commit** | No successful rotation occurred | Roll back DB transaction; R1 remains in its prior state if no other event occurred |
| Transaction **committed**, response lost | R1 is consumed, R2 was issued yet client may not have received it | **Do not activate R1**; handle recovery/re-login per design |
| R1 replayed after R2 | Sign of reuse | Apply reuse-detection policy; usually revoke family and require new authorization |
| AS cannot reach store | Refresh state unverified | Dependency error; do not treat refresh token as valid or invalid on its own |
| User revoked grant | Underlying permission withdrawn | Block refresh/token exchange and related token introspection; do not "roll back" grant |

## 4. Before commit and after commit are two completely different boundaries

**Rollback before commit** can be the right behavior in an ACID transaction: no new token was durably issued by the AS, so the client can retry per policy.

**Rollback after commit** is no longer simple transaction undoing. Token R2 may already have appeared outside the system (client received response), token T2 may already have been used at the API, or a revoke event may already have been written. Restoring from an old snapshot without reconciling will corrupt history.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant AS as Authorization Server
    participant DB as Refresh family store
    participant RS as Resource Server
    C->>AS: POST /token, grant_type=refresh_token, R1
    AS->>DB: Transaction: kiểm R1 active, tạo R2, mark R1 consumed
    DB-->>AS: COMMIT
    AS--xC: Response chứa R2/T2 bị mất mạng
    Note over C: Client có thể chỉ giữ R1
    C->>AS: Retry dùng lại R1
    AS->>DB: R1 đã consumed
    DB-->>AS: Reuse / duplicate refresh detected
    AS-->>C: Từ chối theo chính sách; không kích hoạt R1
    Note over AS,RS: Nếu nghi compromise, revoke family và access token liên quan
```

Subtle point: **an HTTP timeout does not tell you whether the transaction committed or not**. Thus the client cannot conclude "AS did not receive the request" and safely reuse R1 without an AS-supported retry/recovery protocol. Conversely, the AS should not respond `invalid_grant` while quietly resurrecting R1 to "fix the error".

## 5. Designing a safe refresh-token rotation transaction

An internal data model (not a mandatory OAuth schema):

```text
refresh_token_records
  token_ref (khóa tra cứu HMAC, không phải raw token)
  family_id, grant_id, client_id, generation
  status = active | consumed | revoked
  created_at, expires_at, consumed_at, revoked_at
  version, sender_binding_ref

refresh_families
  family_id, grant_id, current_generation
  status = active | revoked
  version, last_rotation_at, reuse_detected_at

access_token_records
  token_ref, grant_id, family_id, aud, scope
  expires_at, revoked_at, state_version
```

SQL transaction example **illustrating conditions**, not production-ready code:

```sql
BEGIN;

-- Khóa family để refresh và revoke có thứ tự nhất quán.
SELECT family_id, status, current_generation, version
FROM refresh_families
WHERE family_id = :trusted_family_id
FOR UPDATE;

-- Kiểm tra family active, grant/client/binding/expiry
-- và R1 có status='active' với generation=current_generation.

UPDATE refresh_token_records
SET status = 'consumed',
    consumed_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE token_ref = :r1_lookup_ref
  AND family_id = :trusted_family_id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP;

-- Chỉ khi rows_affected = 1 và mọi policy đạt:
INSERT INTO refresh_token_records (
    token_ref, family_id, grant_id, client_id,
    generation, status, created_at, expires_at, version
)
VALUES (
    :r2_lookup_ref, :trusted_family_id, :grant_id,
    :authenticated_client_id, :next_generation,
    'active', CURRENT_TIMESTAMP, :r2_expires_at, 1
);

UPDATE refresh_families
SET current_generation = :next_generation,
    version = version + 1,
    last_rotation_at = CURRENT_TIMESTAMP
WHERE family_id = :trusted_family_id
  AND status = 'active'
  AND current_generation = :previous_generation;

-- Ghi issuance/audit/outbox và metadata T2 một cách nhất quán
-- trước khi cho phép trả raw R2/T2.
COMMIT;
```

**Mandatory in real implementation:** check the result of every statement and **roll back the transaction if any condition fails**; foreign keys/unique constraints for family/generation; client authentication; valid grant; no expansion of scope/audience; refresh token binding/rotation rules; anti-reuse and access token issuance transaction. The AS must generate new credentials using a **CSPRNG** and only return raw tokens **after a successful commit**.

The SQL example cannot guarantee atomicity if the refresh family, access token, and outbox live in **multiple databases/shards**. In that case a consistent architecture with verified recovery/idempotency is required; do not call it a "transaction" if the steps actually commit separately without a safe compensating mechanism.

## 6. Deployment rollback must not roll back refresh-token state data

Scenario: AS version v2 adds a `consumed_at` field and reuse detection. After rollout, an old client hits errors. Operations wants to revert to AS v1.

**Wrong way:** restore the pre-rollout DB backup, drop the `consumed_at` field, or update all `consumed` records to `active`. Then R1 used before rollout could become valid again; anyone holding R1 could request more tokens, or even bypass revocation traces.

**Right way:** design migrations to be **backward-compatible** from the start:

1. **Expand schema** before shipping new code: new fields/tables do not cause old code to misread.
2. **Dual-read or compatibility adapter** for old and new generation states when truly needed, while always preserving the consumed/revoked invariant.
3. Deploy new logic behind a **feature flag**, with a safe off-state, without silently changing the meaning of existing columns.
4. If v2 errors, **roll back the binary/feature flag** to a version **that still understands committed state**.
5. Only **contract/remove** old fields after old token generations expire or migration is fully proven.
6. Test rollback against **data that has actually undergone rotation**, not just an empty database.

### Example decision table when reverting binaries

| Record after v2 | What must v1 code do? | What must it not do? |
| --- | --- | --- |
| R1 = consumed | Reject R1; if v1 does not understand it, do not serve refresh on that family | Interpret an unknown state as active |
| R2 = active | Continue processing if v1 can verify full policy/binding | Accept R1 in parallel with R2 |
| Family = revoked | Reject refresh, regardless of version | Ignore new column and issue R3 |
| Token/record missing metadata required by v1 | Do not issue token or route to compatible version | Skip validation |
| Grant revoked by user | Disallow refresh or token exchange | Restore permissions due to deploy rollback |

If the old version **cannot operate safely** on new data, the right choice is to **keep the refresh endpoint temporarily unavailable or move to a compatible version**, not lower protections.

## 7. Idempotency, duplicate refreshes, and lost-response requests

**Network retries** should be distinguished from **token reuse** without making dangerous assumptions. In single-use rotation, the same R1 appearing a second time can come from:

- Client sending duplicate requests due to timeouts, races, or queues.
- Device having two workers sharing one refresh token.
- An attacker holding a copy of R1 and replaying it after the client already rotated.

When the AS only sees R1, it usually **cannot know the cause for sure**. Therefore, a "grace period" allowing R1 to keep exchanging for multiple R2s is a **significant risk** that can weaken replay detection.

Some systems consider an **idempotency key** and a **response recovery channel** for a very short duration. If used, it must be bound by **client identity, family, binding, request ID, anti-replay policy**, time limits, logs/audits, and **must not create multiple active successors**. Storing raw R2 for replay must be carefully evaluated because **refresh tokens are sensitive credentials**; they must not be stored in unprotected logs/queues/caches. This is a **custom design**, not an automatic OAuth-defined mechanism.

**Safe default behavior when no evaluated recovery mechanism exists:** do not re-enable R1; require the client to perform **new authorization** or an AS-supported session recovery procedure. That may be a less convenient UX, yet it preserves the security boundary.

### What should the Client do?

- Allow only **one refresh request** in flight at a time for the same family, via mutex/single-flight when components can share state.
- Store new tokens **safely and atomically** on the client within platform capabilities, avoiding overwriting R2 with R1 due to a late old response.
- Do not infinitely retry `invalid_grant`; distinguish authorization errors from timeouts/503 and indeterminate states.
- Never put R1/R2 into URLs, analytics, crash reports, or metric labels.
- When the client is unsure whether the AS committed rotation, follow the official recovery mechanism; **do not assume the old token is still valid**.

## 8. Rolling back rotation of an HMAC key for an opaque token store

In an opaque token system, the AS can store a **lookup fingerprint** instead of the raw bearer token:

```text
lookup_key(K1, T) = HMAC-SHA256(K1, issuer || separator || T)
lookup_key(K2, T) = HMAC-SHA256(K2, issuer || separator || T)
```

If **switching K1 → K2**, the same raw token T produces a **different** fingerprint. An AS v2 that only tries K2 may fail to look up an unexpired token T issued while K1 was active. If the AS returns `active: false` for all old-style tokens, users are logged out en masse even though their tokens have not expired. If to fix the outage it skips token checks altogether, the AS will **fail-open**.

The solution is **key versioning and a pre-designed transition period**, for example:

| Period | Key for new tokens | Keys permitted to look up unexpired tokens | Rule |
| --- | --- | --- | --- |
| **Before rotation** | K1 | K1 | T1 is stored with K1/version 1 |
| **Transition period** | K2 | K2 and K1 **only for valid old tokens** | Version/routing clearly defined; still check exp/revoked/aud/scope |
| **After K1 tokens expire** | K2 | K2 | Retire K1 after retention/verification, do not extend indefinitely |
| **Rollback due to deploy bug** | Can temporarily use K1 if K1 **is not compromised** | Accept both K1/K2 records appropriately per policy | Do not delete tokens issued with K2; do not reopen revoked tokens |
| **K1 compromised** | Safe K2 or K3 | **Do not** revert to trusting K1 | Revoke/reissue per incident response |

### Two rotation bugs to test

1. **Lookup key version:** old token T1 still finds the right record, yet do not confuse `not found` due to wrong key with `revoked`.
2. **Routing key version:** if bucket/shard is computed from HMAC, changing the routing key changes the token's location; rolling back the key can route to an old shard **missing the revocation update**. A versioned shard map, replication/reconciliation, and tombstones are needed to avoid resurrecting tokens.

Do not use client-provided `kid`, `issuer`, or `tenant` as trusted token proof. A version prefix inside an opaque token, if self-issued by the AS, is only a **routing hint**; the bearer secret, audience, scope, expiration, and state must still be looked up and verified.

## 9. Rolling back rotation of client secrets and operational credentials

A confidential OAuth client can have its secret changed from **S1 → S2**:

```text
T0: AS chấp nhận S1
T1: AS tạm chấp nhận S1 và S2 trong cửa sổ luân chuyển có kiểm soát
T2: Client đã dùng S2
T3: AS ngừng chấp nhận S1
```

If the client rollout fails **at T1 or T2**, the client can revert to S1 **only when S1 is still permitted and not leaked**. If S1 already retired at T3, "rolling back code" does not make S1 valid again. Do not re-activate an old secret because of a production incident without evaluating **the reason for retirement**.

| Rotation reason | Can S1 be restored? | Handling |
| --- | --- | --- |
| Scheduled rotation, S1 not leaked and overlap window still active | **Yes**, with time limit/approval | Roll back client config, finish migration, and disable S1 afterwards |
| S2 misconfigured hostname/secret manager | Restore **client config** or fix S2 distribution | Do not send secrets to logs or URLs |
| S1 suspected stolen | **No** | Disable S1, issue new credential, investigate issued tokens |
| S1 already revoked by AS per policy | **Not automatically** | Use new credential or block token endpoint until fixed |
| Introspection caller credential broken | Restore trusted credential if still safe | Do not disable authentication on the introspection endpoint |

Similarly, rotation of the **secret used to authenticate the RS to the introspection endpoint** is independent of access tokens. Do not return `active: true` from the AS or skip caller authentication to stay up just because the RS credential is wrong.

### JWT signing keys differ from opaque token HMAC keys

JWT access tokens carry signatures and `kid`/JWKS per the applicable profile; signing-key rollback must consider the verification key set **for unexpired JWTs** and the impact of key compromise. **Opaque tokens do not require JWT signing keys** for the RS to check metadata via introspection. Do not apply the "change JWKS and read `kid` from JWT" workflow as a way to look up an opaque token store.

## 10. Rollback after shard migration or database restore failure

When a token store uses sharding, rolling back routing can be a severe vector for **token resurrection**:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant A as Shard A (old)
    participant B as Shard B (new)
    participant RS as Resource Server
    AS->>A: T1 đang active ở A
    AS->>B: Backfill T1 sang B
    AS->>B: Revoke T1, state_version=9
    Note over A: A có bản sao T1 state_version=8 (active)
    AS->>A: Rollback routing về A nếu không reconcile
    A-->>AS: T1 active (STALE)
    AS-->>RS: Nguy cơ trả active=true
```

A **proper rollback** must reconcile `state_version`, replay revoke events/outbox, or use the authoritative state source per design. Before reopening introspection, the old shard must have state **at least fresh enough** to reject tokens revoked during the migration.

### Shard rollback runbook

1. Mark the bucket/shard in a safe transition state, preventing routes from reading from a stale source.
2. Identify the **watermark/version** of revokes and issuances on the new shard.
3. Copy/replay necessary mutations (especially **revoked**, **consumed**, user grant revoked) to the shard that will receive traffic.
4. Verify no **old active** overwrites **new revoked** using monotonic version/state rules.
5. Switch the routing map per approved version, probe introspection on revoked/expired tokens and newly issued tokens.
6. Monitor p95/p99, route misses, caches, and AS errors; continue rolling back or remain fail-closed if data correctness is unconfirmed.

Restoring a snapshot from before the revocation time **is not a safe rollback** unless changes are replayed/reconciled. A backup that restores data is not enough; it must restore **security decision history**.

## 11. Introspection during rollback: distinguishing active, invalid, and unavailable

Opaque tokens must be verified by the AS via RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-gia>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T2&token_type_hint=access_token
```

`Basic` only illustrates the placement of RS authentication; this credential **is not usable**. The AS must protect the endpoint with TLS, caller authentication, and authorization. `token_type_hint` is only a hint.

When T2 is active, the AS may return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

For tokens that are revoked, expired, or unrecognized per policy:

```json
{"active": false}
```

Per RFC 7662, `active` is the core field; `scope`, `aud`, and `exp` are optional per the AS–RS contract. **HTTP 200 from introspection is not enough** to permit a request. The RS must still check **audience, scope per route/method, and object/tenant permissions**.

**When rollback leads to lookup errors or the AS cannot reach a shard**, this is **unavailable/unknown verification**, not a trustworthy `active: false` result. The AS must return a dependency error; the RS **does not grant access** unless it has valid metadata/cache per policy.

| Observation | Meaning | Common RS behavior |
| --- | --- | --- |
| AS returns trustworthy `active: false` | Token is not recognized | `401 invalid_token` |
| AS returns `active: true`, right `aud`, sufficient scope | Token passes validity step | Continue checking business permissions |
| AS returns `active: true` yet wrong `aud` | Token is not intended for this RS | Usually `401 invalid_token` |
| Insufficient scope despite right audience | Token lacks permission | `403 insufficient_scope` |
| AS routing/DB/timeout error, no valid cache | Verification undetermined | Do not grant access; possibly `503 Service Unavailable` |
| RS still has valid cache within approved TTL | Prior verification state exists | Use exact TTL, do not extend silently; still check aud/scope/permissions |

## 12. Cache, revocation, and lag during rollback

The AS completing a rollback does not mean every RS updates immediately. There are caching layers to manage:

- **AS internal cache:** lookup fingerprints, grant state, revocation denylist, or routing map.
- **RS introspection cache:** previously returned `active: true` or `active: false` responses from the AS.
- **JWKS/config cache** if the same system also issues JWTs (does not replace opaque token checks).
- **Client local token storage:** the client may hold old R1, new R2, T1, or T2; server rollback does not automatically synchronize the client.

Timeline example:

| Mark | Event | Risk |
| --- | --- | --- |
| 10:00:00 | AS issues T1 and RS caches `active: true` until 10:00:15 | Result has valid TTL |
| 10:00:04 | AS revokes T1 during rotation/fix | RS may not have received invalidation yet |
| 10:00:06 | Operations rolls back v2 → v1 | v1 may read old cache/shard |
| 10:00:09 | RS receives T1 | If old cache remains, may accept per policy; needs clear SLO |
| 10:00:15 | Cache TTL expires or is invalidated | RS must obtain fresh verification; revoked T1 must not be active |

A **15-second TTL is illustrative only**, not a universal recommendation. The **actual revocation SLO** must be measured from revocation commit to the last time an RS can accept the token, including replication lag, AS cache, RS cache, event delivery, and failover time.

**Negative caching also matters:** if rollback causes a lookup error and the AS accidentally caches `active: false` for a legitimately active token, clients can be rejected long after the error is fixed. Do not store "not found due to shard error" as a **negative token state**.

## 13. Controlled rotation rollback procedure

A practical runbook should define **entry conditions, stop steps, recovery criteria, and audit evidence**:

### Step 1 — Classify the incident

Identify the **target** being rotated: refresh family, access token lifecycle, client secret, lookup/routing HMAC, shard map, or signing key. Distinguish:

- **Availability regression:** new deployment has bugs while old keys are still safe.
- **Security incident:** old credential leaked, reuse detection triggered, or grant revoked by user.
- **Data integrity issue:** token records/replicas/versions are inconsistent.

If this is a **security incident**, do not pick "reopen old credentials" as the recovery option.

### Step 2 — Scope the change

Identify issuer, client, token family, key version, region, shard, cutover time, and affected cohort. Do not put raw tokens/refresh tokens or client secrets into tickets/chats/logs. Use **correlation IDs, event IDs, protected internal fingerprints/IDs**.

### Step 3 — Halt further changes if needed

Pause the **cutover/reshard/rotation job** or shift traffic to a **compatible version**, without turning off mandatory checks such as **client authentication, grant checks, reuse detection, revocation, audience, and scope**.

If no safe compatible version remains, temporarily **reject refreshes/introspection when evidence is lacking** instead of serving incorrectly.

### Step 4 — Choose a verified rollback target

The rollback target must satisfy:

- Reads records from all still-valid key/schema versions.
- Understands consumed/revoked/expired states and tokens issued during rollout.
- Has a plan for handling outbox/revocation/replicas before opening traffic.
- Does not use compromised keys/secrets.
- Can resume rollout after fixing.

### Step 5 — Execute the switch with version control

Update **feature flags/configs/code** in a consistent order, with canarying and metric comparisons. If changing the shard map, ensure event/revoke state is reconciled. Never bulk-update `revoked_at=NULL` or `consumed_at=NULL` to "fix login".

### Step 6 — Test before expanding

At minimum:

1. Consumed R1 still **cannot** refresh.
2. Active R2 (if valid) is still handled properly, or recovered per approved plan.
3. Revoked grants/families are still rejected.
4. Unexpired opaque access token T2 introspects with accurate `aud`/`scope`.
5. Revoked/expired tokens remain `active: false`.
6. AS timeouts/shard errors do not become `active: true`.
7. Logs/traces contain no raw secrets and metrics classify errors.

### Step 7 — Confirm SLOs and close

Monitor refresh success rate, `invalid_grant`, reuse detections, `active:false`, `5xx`, cache hit/miss, replication lag, p95/p99, revoke lag, and the number of clients forced to re-authorize. Close the rollback with a **decision record**, deployed version, impact scope, and plan for the next rotation.

## 14. Rollback after detecting refresh token or key leakage: no safe "undo"

Suppose R1 was stolen. The AS detects **reuse** after the client already received R2. In that case:

1. Identify the related family/grant from the trusted state source.
2. Apply the policy to **revoke the active refresh token/family**, and handle related access tokens per threat model.
3. Block further refreshes/token exchanges based on the revoked grant/family.
4. Require re-authentication/re-authorization when appropriate; step-up or session reset may apply.
5. Check introspection caches, replication, and RSs with relevant audiences.
6. Investigate audits/telemetry **without raw bearer credentials**.

**Do not roll back by restoring R1 or R2.** Technically either token could "work" once re-enabled, yet there is **no basis that the holder is the legitimate client**.

Similarly, if an old HMAC key/secret **is compromised**, rolling back to that key to fix an outage can keep letting attackers access or forge. The solution must be a **new rotation/incident response** with safe materials and corresponding revoke/reissue plans.

## 15. APIs and errors to distinguish during rollback

| Context | Cause | Usable response | Interpretation |
| --- | --- | --- | --- |
| AS token endpoint | Refresh token consumed/expired/revoked | `invalid_grant` | Do not automatically retry R1 |
| AS token endpoint | Client secret unsynchronized or wrong | `invalid_client` | Client auth error, not RS permissions |
| AS token endpoint | Grant/client not allowed to use flow | `unauthorized_client` | Do not work around by disabling validation |
| AS token endpoint | DB/shard dependency error | Appropriate `5xx` | Commit state uncertain if response lost; recover per design |
| RS protected API | Token rejected by AS after introspection | `401 invalid_token` | Token no longer recognized |
| RS protected API | Token active yet wrong audience | Usually `401 invalid_token` | Token not meant for this RS |
| RS protected API | Token active, right audience, missing scope | `403 insufficient_scope` | Operation authorization error |
| RS protected API | AS introspection unavailable, no valid cache | Possibly `503` | Cannot verify; do not fail-open |

Example error for an already-used refresh token:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error": "invalid_grant"}
```

Example RS after a token is revoked:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Do not leak** token family state, shard topology, secret key versions, raw access/refresh tokens, or detailed reuse-detection reasons to public callers. If user support is needed, use a correlation ID and approved UX messaging.

## 16. Audits and metrics to verify rollback is truly safe

An internal rotation rollback event might look like:

```json
{
  "event_id": "evt_rotation_rb_019",
  "event_type": "security.rotation_rollback",
  "timestamp": "2026-12-05T09:42:00Z",
  "component": "oauth-authorization-server",
  "rotation_type": "lookup_hmac_key",
  "from_version": "v2",
  "to_version": "v1-compatible",
  "reason_code": "lookup_regression",
  "security_review": "approved",
  "revoked_state_preserved": true,
  "correlation_id": "change_demo_117",
  "outcome": "completed"
}
```

Values are examples. **Must not contain key material, client secrets, raw access tokens, refresh tokens, or lookup HMACs.** Audit viewing permissions must be restricted; events must link to the actual change request and approver rather than taking a client-supplied `security_review=approved` string as proof.

Useful metrics:

- `refresh_rotation_attempts_total`: success, consumed, reuse_detected, invalid_grant, dependency_error.
- `rotation_rollback_events_total`: by target type and environment (never use raw token/key as label).
- `active_refresh_tokens_per_family`: detect invariant violations when multiple generations are active.
- `opaque_lookup_miss_total` and `lookup_key_version_usage`: identify unexpired tokens "lost" when changing HMAC.
- `introspection_latency_seconds`, `active_false_total`, `unavailable_total`: distinguish invalid tokens from AS outages.
- `revocation_propagation_delay_seconds`: from revoke commit to the last time an RS accepts the token.
- `shard_map_version_mismatch_total`, replica lag, and outbox lag during routing rollback.
- Rate of clients forced to re-authorize after an incident, to evaluate UX impact.

Do not record raw `Authorization` headers, tokens, refresh secrets, individual credential HMAC digests, or subject IDs in **metric labels**. If a token needs correlation during an investigation, use a protected identifier in audits with separate retention and read permissions.

## 17. Rotation rollback test matrix

| Scenario | Security expectation |
| --- | --- |
| Refresh R1 fails **before commit** | No active R2 created; atomic DB rollback, no false consumed R1 |
| Refresh R1 commits R2 then response is lost | R1 remains consumed; recover/re-authorize per policy |
| Two concurrent refresh requests on R1 | No two active successors; duplicate requests handled safely |
| Client retries R1 after R2 was issued | Detect reuse/duplicate per policy; do not activate R1 |
| Token family revoked due to reuse | Binary rollback does not make family active |
| User revoked grant before rollback | No new tokens issued from old grant |
| Access token T1 revoked, DB shard rolled back | T1 remains inactive; not resurrected by old snapshot |
| Access token expired, code or clock rolled back | Token expiration remains enforced per trusted time |
| Change lookup HMAC K1 → K2 | Unexpired old tokens still look up under permitted version |
| Roll back lookup to safe K1 | Still finds needed K2 records; no lost revocation events |
| K1 compromised | Rollback to K1 disallowed |
| Client secret S1 past rotation window and disabled | Rolling client back to S1 cannot bypass authentication |
| Client secret S1 still safe within overlap window | Can roll back config with approval and clear deadline |
| JWT signing key K1 compromised | Do not re-enable K1 signature verification to fix outage |
| Shard A holds old active state, B holds new revoke | Do not route traffic back to A before reconcile/replay |
| RS cached `active:true` before rollback/revoke | Not accepted past approved TTL/invalidation SLO |
| AS introspection timeout after rollback | RS does not fail-open |
| RS receives active token with different API audience | Rejected even after rotation is restored |
| RS receives token with right audience yet missing scope | `403 insufficient_scope`; not confused with rollback error |
| Audit/outbox writes during rollback | Includes actor/approver, version, timestamp, outcome; no raw secrets |
| Restore from backup prior to revoke | Reconcile/replay events before serving tokens |
| Old/new service versions running concurrently | Do not parse unknown state as active; feature flag has safe path |
| Rollback fails | Halt expansion, keep security checks, and execute fail-closed plan |

**Tests should run as integrated flows** across AS, token store, shard map, cache, RS, gateway, and test client. Do not use production credentials to simulate replay, and do not let chaos tests disrupt outside permitted environments.

## 18. End-to-end scenario: rolling back a deployment breaking refresh

Suppose the AS of `sales-portal` issues opaque access tokens for `orders-api`, scope `orders.read`, TTL 15 minutes; refresh-token rotation is enabled.

| Illustrative mark | Event | Correct action |
| --- | --- | --- |
| **09:00** | Client holds R1 and T1 | R1 active, T1 has its own aud/scope/expiry |
| **09:05** | AS deploys v2, adds rotation state version | Canaries check schema and old/new versions |
| **09:06** | Client refreshes R1; AS commits R2/T2 | R1=consumed; R2=current; do not redo R1 |
| **09:06:01** | Response R2 lost on network | Client may not know R2; needs recovery per design |
| **09:07** | Error rate rises, operations rolls back v2 | Revert to compatible code/config; do not restore pre-09:06 state |
| **09:08** | Old version encounters consumed R1 | Reject R1, do not legitimize via active flag |
| **09:09** | Client needs continued access | Lacking safe recovery, require re-authorization/re-login and issue new family |
| **09:10** | Another token T0 revoked by user | Remains `active:false` via introspection once cache refreshes |
| **09:15** | Check SLOs and conclude rollback | Audits, metrics, tickets, and v2 fix plan |

The "quick" fix sounds like setting R1 back to active, yet doing so could let a **stolen copy of R1** work again. A re-login may be less convenient, yet it is **faithful to the security model** when no approved recovery protocol exists.

## 19. Implementation checklist before enabling rotation

- Clearly define the **rotation target**: refresh token, access token lifecycle, lookup/routing HMAC, client secret, signing key, or shard map.
- Document **invariants**: consumed/revoked/expired tokens must not reactivate simply due to code rollback.
- Ensure **issuance/consume transactions** enforce CAS/lock checks, uniqueness, and commit before returning raw credentials.
- Account for **post-commit lost responses**; client has single-flight and a safe recovery/re-authorization mechanism.
- Have a **schema expand/contract plan**, backward compatibility, and canarying on real rotated data.
- Keys have **versions**, bounded compatibility windows, and retirement procedures after old tokens expire.
- Do not roll back to **compromised keys/secrets**; have an incident plan to issue new credentials and revoke old ones.
- Shard map/restore rollbacks do not drop revoke/consume events, with watermarks, state versions, and outbox replay.
- AS–RS contract distinguishes `active:false` from **dependency unavailable**, never fail-open.
- RS always checks **audience, scope, expiry, token binding if any, and resource permissions**, regardless of deployed version.
- Introspection caching has TTLs and revocation SLOs; prevent stale cache from lingering after rollback.
- HTTP errors `invalid_grant`, `invalid_client`, `invalid_token`, `insufficient_scope`, and `503` are classified accurately.
- Have an approved runbook, blast radius, stop/rollback/roll-forward steps, audits, and metrics without leaking raw tokens/secrets.
- Have integration/negative tests for refresh races, lost responses, reuse detection, key rotation, shard migration, and backup restore.

### Self-check questions

1. What is the fundamental difference between **rolling back an uncommitted transaction** and **rolling back a committed rotation**?
2. Why should a consumed refresh token R1 not be returned to active to solve lost-response errors?
3. When the AS does not know whether a request reusing R1 is a legitimate retry or an attacker replay, which invariant should the system prioritize?
4. Why can rolling back binary v2 → v1 be dangerous if v1 does not understand the `consumed` state?
5. If lookup HMAC K1 → K2 causes old tokens not to be found, what fix is better than skipping introspection?
6. When can reverting a client from S2 back to S1 be considered, and when is it strictly forbidden?
7. Why can rolling back a shard map to an old snapshot resurrect a revoked token?
8. How do `active:false` and an AS timeout differ, and what error code should the RS return?
9. Why might a successful rotation rollback at the AS not immediately take effect at an RS caching `active:true`?
10. When a user has revoked a grant, can a deployment rollback make that grant active again?

> **Takeaway:** A safe **rotation rollback** means **restoring operational capability while preserving security history and decisions**. Code, configurations, or key routing can be rolled back when they are still safe and compatible; **never resurrect consumed refresh tokens, revoked access tokens, revoked grants, or compromised secrets**. In an opaque token architecture, the AS must keep consistent state and the RS grants access only when the token is introspected/cached reliably with the right audience, scope, expiration, and object permissions. When no safe recovery exists, **fail-closed and requiring new credentials** is better than a rollback that weakens security.

**Standards references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework* (token endpoint, refresh token, client authentication): https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage* (RS errors, bearer credential): https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security* (refresh token rotation, replay): https://www.rfc-editor.org/rfc/rfc9700.html
