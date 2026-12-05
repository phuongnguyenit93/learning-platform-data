# Token Store Rotation

In the **Rotation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson presents **Token store rotation**: the controlled changing of the **storage system, lookup keys, access configuration, or data generation** used for issuing and verifying opaque access tokens, while preserving the exact validity of already issued tokens.

The module focuses on **OAuth 2.0 opaque access tokens**: the Authorization Server (AS) issues hard-to-guess token strings and manages metadata/state; the Resource Server (RS) queries the state via **RFC 7662 Token Introspection** and checks **issuer, audience, scope, expiration, revocation, and resource permissions**. When a token store is rotated or migrated, those guarantees must not disappear simply because the storage infrastructure changed.

A bad transition can cause two opposite failures:

- **Falsely rejecting valid tokens:** records were not copied, the keyring was retired too early, or introspection reads from the wrong store.
- **Falsely accepting revoked tokens:** the revoked state has not synced yet, an old cache still shows active, or an old snapshot overwrites a newer decision.

**Learning objectives:**

1. Distinguish **token store rotation**, **token lookup-key rotation**, **refresh token rotation**, and **AS credential rotation**.
2. Identify the safety invariants that must be upheld during migration/cutover.
3. Design opaque token storage without writing raw bearer tokens to the database, backups, or logs.
4. Understand why changing the HMAC lookup key requires **dual lookup/keyring** or an appropriate reissuance mechanism.
5. Plan a store migration using snapshots, change data capture (CDC), a consistency barrier, cutover, and conditional rollback.
6. Ensure revocation, expiry, grant state, and introspection remain consistent across storage versions.
7. Design tests and monitoring for replica lag, lost events, failover, key retirement, and AS outage.

## 1. What does “Token store rotation” mean?

The **Token store** is where the AS stores or accesses authoritative data needed to decide whether an access token or refresh token is still valid. It can be a relational database, a key–value store, a distributed datastore, or a multi-layered combination with a grant store and a policy store.

**Token store rotation** may include:

- Migrating from **database cluster A to cluster B**.
- Changing schema generation, partitions, shards, or token storage domains.
- Moving the primary/writer to another cluster or region.
- Rotating the **HMAC secret used to derive lookup keys** from raw opaque tokens.
- Rotating the **encryption key** protecting token store data at rest.
- Decommissioning old replicas/keys after related data and tokens have expired.
- Changing how introspection routes to the authoritative state store.

A system may perform **one or more** of these activities. It is necessary to specify exactly what is being rotated before writing a plan.

### 1.1. Table distinguishing rotation types

| Activity | What changes | Does the token held by the client change? | What must be preserved |
| --- | --- | --- | --- |
| **Token store migration/rotation** | Database, cluster, shard, data version | Usually **not required** | Unexpired old tokens and revoked state |
| **Lookup-key rotation** | HMAC/hash key for looking up opaque tokens | Not necessarily | Ability to find tokens issued under the old key |
| **Encryption-key rotation** | Encryption key for data at rest | Usually no | Ability to decrypt/retrieve data during transition |
| **Refresh-token rotation** | Refresh token value issued to the client on refresh | **Yes**, per AS flow | Reuse detection, protecting token family/grant |
| **Access-token replacement** | Issuing a new access token | **Yes** | Scope/audience and validity of each token |
| **Client credential rotation** | Client secret, mTLS cert, private key assertion | Old access tokens **do not automatically change** | Client authentication, token issuance, and revoke policy |
| **JWT signing-key rotation** | Signing key for JWT access tokens | Old JWTs usually do not change | JWKS and signature verification; not equivalent to rotating an opaque token store |

**This lesson focuses on the token store and its related keys/versions**, not a guide to replacing refresh tokens on every refresh. However, refresh tokens may still be stored in the same store, so rotation must respect their lifecycle.

## 2. Why do systems need to rotate the token store?

Common reasons:

1. **Security:** lookup/encryption keys risk exposure, requiring rotation of storage access credentials or isolation of data domains.
2. **Infrastructure lifecycle:** upgrading database versions, changing backup/HA mechanisms, migrating to a managed service.
3. **Scalability:** splitting shards or partitions as token volume and introspection queries grow.
4. **Availability:** changing primary/active regions to improve failover and RTO/RPO.
5. **Compliance:** changing data residency, encryption standards, retention periods, and access governance mechanisms.
6. **Architecture:** separating token state from the grant/consent/policy store or moving to an event-driven model.

However, operational reasons do not change OAuth semantics: **a token is only accepted when the AS has sufficient evidence that it is still active**. “Not found in the new store” cannot be treated as a reason to skip verification.

### A brief example

The AS is storing 2 million opaque access tokens with a maximum TTL of 15 minutes in PostgreSQL A and wants to migrate to PostgreSQL B.

- If you only change the connection string to an empty B, introspection for all tokens issued in A may return `active:false`.
- If you keep reading A indefinitely to avoid errors, revoked/expired records may be misread or operational dependencies prolonged.
- If you copy a snapshot and switch to B without **syncing revoke/issuance operations that occurred after the snapshot**, B may accept a token that should have been inactive.

Therefore, **a state plan** is needed, not just a configuration change.

## 3. Source-of-truth architecture before and after rotation

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Bearer opaque token"| RS["Resource Server"]
    RS -->|"Introspection qua TLS"| AS["Authorization Server"]
    AS --> ROUTER["Token state access layer"]
    ROUTER --> OLD[("Store A - thế hệ cũ")]
    ROUTER --> NEW[("Store B - thế hệ mới")]
    AS --> GRANT[("Grant / client / policy store")]
    AS --> CACHE[("AS state cache có TTL")]
    RS --> RC[("RS introspection cache")]
    OLD -.-> CDC["Snapshot / CDC / outbox"]
    CDC -.-> NEW
```

**Key point:** in each phase, you must know **which store is the authoritative read/write source**, which replicas are for checking only, and what conditions permit switching roles. Two stores coexisting does not mean both are allowed to independently conclude `active:true`.

### 3.1. What data does the token verification decision depend on?

A conceptual model:

```text
token_is_active(now, token, caller_context) =
    token_was_issued_by_trusted_AS
    AND token_record_or_equivalent_authoritative_state_exists
    AND now >= not_before_if_any
    AND now < expires_at_if_applicable
    AND token_not_revoked
    AND relevant_grant_client_subject_policy_allows
    AND introspection_caller_is_authorized_for_token
```

This is not a mandatory RFC formula; an AS may have a different state model. However, **rotation must not drop any condition that is already mandatory**.

### 3.2. Two decisions that must always remain separate

- **The AS verifies whether a token is active/inactive** based on authoritative state.
- **The RS authorizes the request** based on the verification result plus issuer, audience, scope, sender constraint, and object/tenant permissions.

A token may be active in the new store yet still be rejected by the RS due to a wrong audience; that is correct behavior, not a migration bug.

## 4. Mandatory invariants during rotation

Below are the **safety invariants** that must become acceptance criteria:

| Invariant | Meaning |
| --- | --- |
| **Do not issue “invisible” tokens** | A token returned as succeeded must be verifiable per the consistency contract |
| **Do not resurrect revoked tokens** | Revoked state is not overwritten by a snapshot, replica, or rollback |
| **Do not extend expiry** | `expires_at` of old tokens is not arbitrarily increased |
| **Preserve issuer/client/grant** | Do not make tokens from another issuer or client valid |
| **Preserve audience/scope** | Migration does not broaden permissions already granted by the AS |
| **Preserve token binding** | mTLS/DPoP metadata continues to be verified by the RS |
| **Revoke operations take effect** | After a revoke commits, read paths converge within the committed bound |
| **Do not accept when unknown** | Storage/keyring/AS failures do not turn into `active:true` |
| **Do not leak credentials** | Raw tokens, lookup secrets, and client credentials do not enter logs/CDC/debug output |
| **Conditional rollback** | Do not revert to the old store once it has lost new data or revoke state |

**Do not try to optimize availability by violating these invariants.** If an online migration cannot be guaranteed safely, a controlled maintenance window may be safer than inconsistent dual-write.

## 5. What should a token store store?

An opaque access token is usually a random string issued by the AS. The RS must not infer claims from that string; it uses introspection.

An illustrative schema:

```sql
CREATE TABLE oauth_token_state (
    issuer_id          TEXT NOT NULL,
    lookup_key_version TEXT NOT NULL,
    token_lookup_id    BYTEA NOT NULL,
    token_kind         TEXT NOT NULL,
    client_id          TEXT NOT NULL,
    subject_id         TEXT,
    grant_id           TEXT,
    scope              TEXT[] NOT NULL,
    audience           TEXT[] NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    not_before         TIMESTAMPTZ,
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    state_version      BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (issuer_id, lookup_key_version, token_lookup_id)
);

CREATE INDEX oauth_token_state_by_grant
    ON oauth_token_state (issuer_id, grant_id);

CREATE INDEX oauth_token_state_by_expiry
    ON oauth_token_state (expires_at);
```

This is a **training schema**, not a standard schema from RFC 6749. Depending on storage, the AS may store scope as a standard OAuth string, join tables, or another structure.

Fields to pay attention to:

- `issuer_id` binds the token to the correct issuing domain.
- `lookup_key_version` indicates which key generated the lookup identifier, **not the version of a JWT token**.
- `token_lookup_id` enables lookup without storing the raw bearer token.
- `token_kind` distinguishes `access_token` and `refresh_token` for lifecycle/grant handling.
- `expires_at` bounds validity independently of cleanup.
- `revoked_at` and `state_version` support monotonic state transitions and synchronization.
- `scope`, `audience`, and client/grant/subject are policy data that must not be lost during migration.

If the system issues **sender-constrained access tokens**, binding metadata (for example mTLS `cnf.x5t#S256` or a DPoP key) must also be stored and migrated per contract, even though the example schema does not expand dedicated columns.

### Auxiliary data can also affect state

The grant store, consent store, client registry, and policy engine may reside outside the token store. If the AS decides `active` based on these sources, rotation must ensure **read paths to them remain sufficiently consistent**. Copying the token table accurately while dropping the grant link can still lead to incorrect authorization.

## 6. Protecting opaque strings and lookup keys

One approach is to generate tokens with sufficiently high entropy from a CSPRNG and store an **HMAC lookup ID**:

```text
raw_token = BASE64URL_NO_PADDING(CSPRNG(32 bytes))

lookup_id = HMAC_SHA256(
    secret_lookup_key_version_v1,
    issuer_namespace || raw_token
)
```

This approach avoids storing raw bearer tokens directly as database keys. HMAC and namespace are **design choices**, not OAuth requirements.

### Why is an HMAC key version needed?

When changing from secret `K1` to `K2`:

```text
HMAC(K1, raw_token) != HMAC(K2, raw_token)
```

A token stored under `HMAC(K1, T)` cannot be found using `HMAC(K2, T)`. If the AS only knows the new key, **unexpired old tokens may be treated as non-existent**.

Crucial point: if the store only saves `HMAC(K1, T)` and **does not retain raw token T**, you **cannot accurately compute `HMAC(K2, T)` from the old digest alone**. You cannot “rehash offline” a one-way HMAC without the raw input or another token/reference design that carries the needed information.

This determines the migration choices:

1. **Dual lookup:** keep `K1` in read mode while old tokens remain valid, and use `K2` for new tokens.
2. **Graceful expiry/reissue:** stop issuing under the old key, wait for old tokens to expire or proactively revoke/reissue per policy, then retire `K1`.
3. **Another design with a routable token reference/version:** if the AS built a protected identifier mechanism from the start, verify that it does not leak credentials or create a forgery path.

**Do not use `HMAC(K2, HMAC(K1, T))` as a substitute for `HMAC(K2, T)`.** The two values are different and do not solve the problem of finding old tokens without changing the entire lookup protocol.

## 7. Safe HMAC lookup-key rotation workflow

Suppose the AS currently uses key `K1` to look up opaque tokens and wants to switch to `K2` without invalidating all tokens in use.

### 7.1. Preparation phase

- Inventory the maximum TTL of **access tokens and refresh tokens**, since both may be stored in the same store.
- Check the keyring currently in use across **all AS instances/regions**.
- Create key `K2` via KMS/HSM/secret manager; protect access permissions and auditing.
- Verify how the lookup ID version is stored and retrieved.
- Define a rollback plan, conditions for invalidating old tokens, and the retirement time for `K1`.
- Test on data that **does not contain raw production tokens**.

### 7.2. Keyring states

| Phase | Key issuing new tokens | Allowed lookup keys | Outcome |
| --- | --- | --- | --- |
| Initial | `K1` | `K1` | Old tokens work normally |
| Compatibility rollout | `K1` | `K1`, `K2` | Every instance can read both versions |
| Issuance cutover | `K2` | `K1`, `K2` | New tokens use K2; old tokens still use K1 |
| K1 tokens expired | `K2` | `K2`; K1 awaits retirement per policy | No valid tokens remain that require lookup via K1 |
| Retirement complete | `K2` | `K2` | K1 is removed from the active keyring and handled in KMS |

**Deployment order matters:** you must ensure every AS instance **can read K2 before any instance starts issuing tokens stored under K2**. Otherwise, new tokens may appear inactive depending on which instance serves introspection.

### 7.3. Long-lived refresh tokens

If refresh tokens remain valid for months, you cannot simply wait 15 minutes and destroy `K1` based on the access token TTL.

Options include:

- Keep `K1` read-only until all related refresh tokens expire or are replaced.
- Use controlled **refresh token rotation** to gradually replace old credentials in supported flows.
- Proactively revoke old families/grants/tokens with an appropriate notification and reauthorization plan when fast key removal is mandatory.
- Separate the store/lookup-key lifecycle of access tokens and refresh tokens if the design allows.

**There is no general way to immediately destroy the old lookup key while keeping all tokens that can only be looked up by that key working, unless alternative verification data/paths exist.**

## 8. Keyring lookup in TypeScript: illustrative example

This is illustrative code showing how an AS generates **multiple lookup candidates from the same raw token** when it needs to find records issued under multiple HMAC versions.

```typescript
import { createHmac } from "node:crypto";

type LookupKey = {
  version: string;
  secret: Buffer; // Lấy từ KMS/secret manager, không hardcode
};

type LookupCandidate = {
  issuerId: string;
  version: string;
  lookupIdHex: string;
};

function lookupCandidates(
  rawToken: string,
  issuerId: string,
  readKeys: readonly LookupKey[]
): LookupCandidate[] {
  if (rawToken.length === 0 || rawToken.length > 4096) {
    throw new Error("Invalid token size");
  }

  if (readKeys.length === 0 || readKeys.length > 3) {
    throw new Error("Invalid configured keyring");
  }

  return readKeys.map(({ version, secret }) => {
    if (secret.length < 32) {
      throw new Error("Lookup key configuration invalid");
    }

    const digest = createHmac("sha256", secret)
      .update("oauth-opaque-lookup-v1:", "utf8")
      .update(issuerId, "utf8")
      .update(":", "utf8")
      .update(rawToken, "utf8")
      .digest("hex");

    return {
      issuerId,
      version,
      lookupIdHex: digest
    };
  });
}
```

At the lookup step:

```text
candidates = lookupCandidates(raw_token, trusted_issuer, active_read_keys)
matches = tokenStore.lookupByCandidates(candidates)

if tokenStore unavailable:
    return VERIFICATION_UNAVAILABLE  # Không trả active=true

if matches contain conflicting records/state:
    alert security inconsistency
    return VERIFICATION_UNAVAILABLE  # Không đoán bản đúng

if no match:
    return VERIFIED_INACTIVE

record = the single trusted matching record
return evaluate_expiry_revocation_grant_and_policy(record)
```

**Important notes:**

- `trusted_issuer` comes from **AS configuration**, not self-declared by the bearer token.
- Only use **key versions still permitted for reading**. Do not fall back to retired or compromised keys.
- In practice, guard input size, locks, execution time, query plans, and protect against garbage-token abuse.
- An HMAC match is not proof that a token is active; **expiry, revocation, and grant state** must be checked.
- Do not log `rawToken`, `secret`, the candidate list, or the entire request object.
- If a key is severely compromised, keeping it around to read old tokens may violate incident response requirements; in that case **revoke/reissue** may be the safer choice.

This is an **illustrative example**, not a complete AS implementation. Do not use this code to replace a vetted OAuth/TLS library.

## 9. Encryption-key rotation differs from lookup-key rotation

A token store may use two groups of keys:

1. **Lookup HMAC key:** computes an ID to find a record from the raw opaque token.
2. **Encryption key:** encrypts data stored in the store, backups, or certain sensitive fields.

When changing the **encryption key**, the system can use **envelope encryption**: a data encryption key (DEK) protects the data, and a key encryption key (KEK) in KMS protects the DEK.

A rotation strategy may:

- Create a new KEK and **rewrap** the DEK per policy.
- Or re-encrypt data with a new DEK if the threat model requires it.
- Record the key version/metadata and try decrypting using still-allowed versions.
- Test backup and restore, then remove access to the old key once dependencies are gone.

**Do not equate rewrapping a DEK with replacing an HMAC lookup key.** Rewrapping can be done without knowing the raw bearer token, whereas HMAC lookup rotation has the problem that you cannot rehash from the old digest alone.

If the old key is compromised, evaluate whether rewrapping alone is sufficient or whether you need to **replace the DEK and re-encrypt data**, revoke credentials, and investigate. The decision must be based on the actual scope of exposure.

## 10. Migrating from store A to store B: a phased plan

A common migration approach is **snapshot + change synchronization (CDC/outbox) + fenced writer handoff**, rather than letting two databases independently make decisions.

### P0 — Inventory and completion criteria

Define:

- How many active, expired, and revoked tokens, refresh tokens, and grant metadata need to be migrated?
- What maximum TTL and retention/tombstones must be preserved across the migration?
- Which issuers, RSs, and deployment regions read/write the store?
- Which fields are required to verify `active`, `aud`, `scope`, `exp`, and `cnf`?
- What are the desired read-after-write, revoke propagation, downtime, and RTO/RPO bounds?
- On failure, is **temporary disruption** acceptable instead of the risk of over-granting access?

Set criteria based on correctness, not merely “copied the same number of rows”.

### P1 — Prepare store B

- Create compatible schemas/indexes; verify UTF-8 data, timestamps, nullability, and token kinds.
- Configure encryption, access control, network segmentation, and backup/restore.
- Verify lookup/encryption keys remain accessible and version mappings are exact.
- Enable metrics, audit, and tracing **without raw tokens**.
- Block write queries from unauthorized instances.

### P2 — Data backfill

```mermaid
flowchart LR
    A[("Store A - writer hiện tại")] --> SNAP["Snapshot nhất quán"]
    SNAP --> B[("Store B - chưa authoritative")]
    A --> CDC["CDC / outbox theo thứ tự"]
    CDC --> B
    B --> VERIFY["So sánh dữ liệu + version + trạng thái"]
```

A snapshot is taken at a consistent point in time. Changes occurring **after the snapshot** must be synced to B before switching write/read authority.

You must copy **revoked_at/tombstones** and required grant/policy metadata, not only active tokens. Omitting revoked records can cause a fallback/restore mechanism to mistake a token as not revoked.

### P3 — Shadow-read to detect drift

The AS continues **making decisions from A**, while querying B on a **non-authorizing check path** and comparing:

- Are the token record and version identical?
- Are `expires_at`, `revoked_at`, `audience`, and `scope` preserved?
- Is there a mismatch for newly issued or revoked tokens?
- Is B receiving events in the right order?
- Verify related object/tenant policies have not lost metadata.

**Shadow-read must not silently use B's `active:true` result to allow API access** before B becomes authoritative. Shadow results are strictly for monitoring/migration QA.

### P4 — Fenced cutover

A safer approach than arbitrary dual-write:

1. Temporarily pause or coordinate old writers via **fencing/leader epoch**.
2. Wait for all writes committed in A to be applied to B up to a verified checkpoint.
3. Confirm critical issuance and revoke states are present in B.
4. Switch **writer authority** to B via atomically controlled configuration/consensus.
5. Switch the introspection read path to read B with sufficiently strong consistency.
6. Re-enable issuance/revocation only after **all AS instances receive the new epoch** or old instances are fenced off.

A brief, controlled interruption may be acceptable if it guarantees no two writers are simultaneously active causing **split brain**.

### P5 — Monitor and decommission store A

- Measure the rate of newly issued tokens abnormally returning inactive.
- Measure revocation propagation and introspection latency by issuer/region.
- Reconcile cache invalidation, grant state, and expiry.
- Keep A in **read-only/restricted** mode for policy-governed rollback purposes; do not use it as an active authoritative fallback.
- Delete A only after data, retention, backups, and recovery plans have been verified.

Do not use an outdated copy from A as a source to conclude `active:true` after B has already received newer revocations/new issuances.

## 11. Why is naive dual-write dangerous?

A flawed example:

```text
AS nhận revoke T
  -> ghi Store A: revoked=true        (thành công)
  -> ghi Store B: revoked=true        (timeout)
AS vẫn trả 200 OK

Sau cutover:
  Store B chưa có revoked=true
  -> introspection có thể trả active=true   (SAI)
```

Similarly during issuance:

```text
AS cấp token N
  -> ghi B thành công
  -> ghi A thất bại
AS trả N cho client

Một số AS instance cũ vẫn đọc A:
  -> token N bị kết luận inactive
```

**Dual-write without atomicity across two storages** easily creates inconsistent state. If the architecture must use dual-write for zero downtime, it needs:

- Explicitly specify **which source is the authoritative commit source**.
- Have a transactional outbox/idempotent CDC or appropriate transaction coordination mechanism.
- Monotonic versioning and protection against old events overwriting newer state.
- Guaranteed retry/reconciliation; critical write failures must never be ignored.
- Cutover only when checkpoints and consistency conditions are met.
- Fencing of old writers, handling partitions and split brain.

**Do not use “succeeded in writing to at least one store” as the sole condition for returning revocation success** if the store serving introspection may still show active.

## 12. Revocation must be preserved across rotation

The AS may receive an **RFC 7009 revocation request**:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_TOKEN>&token_type_hint=access_token
```

The AS authenticates the caller, checks revocation authorization, and updates authoritative state. A committed revocation must take effect per contract in the new store and across all introspection paths.

### 12.1. Monotonic revoked state transition

SQL example:

```sql
UPDATE oauth_token_state
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version +
      CASE WHEN revoked_at IS NULL THEN 1 ELSE 0 END
WHERE issuer_id = :issuer_id
  AND lookup_key_version = :key_version
  AND token_lookup_id = :lookup_id
RETURNING revoked_at, state_version;
```

This is an example state update that **never reverts `revoked_at` back to NULL**. A real system must also verify client/grant authorization, transaction semantics, token type, and cascade policy before executing.

**Do not turn a token-not-found or request timeout into “definitely revoked”** if the AS has not obtained a processing result per contract.

### 12.2. Old snapshots must not overwrite new revocations

Suppose:

```text
Snapshot từ A: token T active, state_version=6
Thời điểm sau: T bị revoke, state_version=7
CDC đưa version 7 đến B
Một batch snapshot đến muộn muốn ghi lại version 6

Yêu cầu: B phải giữ version 7 revoked.
```

Upsert operations in B need to check the **authoritative version/sequence** and reject stale updates. Additionally, delete/tombstone rules must be defined for replicas and recovery.

A schema that has `state_version` but **does not perform proper comparison/ordering** can still overwrite newer state with stale state.

### 12.3. Grant and refresh token cascade

If the store holds refresh tokens alongside access tokens, revocation may affect multiple records per AS policy. **RFC 7009** describes SHOULD/MAY rules for revoking related tokens.

Rotation must preserve:

- Relationships of `grant_id`, client, subject, and token family.
- Used/revoked refresh token state (if the AS performs refresh-token rotation).
- Reuse detection and grant revocation rules.
- Epochs/policies changing permissions of clients, users, and resources.

If token–grant relationships are lost, the AS may **fail to revoke the right group of tokens** or confuse tokens belonging to another grant.

## 13. Introspection with two stores: choosing the read source

Resource Servers usually call introspection per **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

The AS must evaluate the token against the **authoritative source at the time the request is received**.

Example response when a token is still valid:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

After the token is expired or revoked:

```json
{
  "active": false
}
```

**`active` is a required field in RFC 7662; `exp`, `aud`, `iss`, and other metadata depend on the contract.**

### 13.1. Avoid “fallback active” via the old store

Dangerous design:

```text
B là nguồn state mới:
    T bị revoke ở B

Introspection query B:
    lỗi mạng / timeout

AS tự fallback sang A:
    A còn record T active

AS trả active=true     # Hạ thấp bảo mật
```

If B is authoritative, a failure in B **does not permit using old A as a source to conclude active**, unless A is a synchronous replica with proven consistency matching the contract, not an arbitrary copy.

### 13.2. HMAC dual lookup differs from dual authoritative stores

**K1/K2 dual lookup** can be a strategy for **finding a record within the same authoritative store** during HMAC key rotation.

Whereas **dual authoritative stores A/B** is a **distributed state consistency** problem. You cannot use the phrase “dual-read” and assume any active result is acceptable.

When rolling out key rotation and store migration together, separate the change waves if possible to reduce state combinations and simplify rollback.

## 14. Consistency: newly issued tokens, revoked tokens, and stale state

### 14.1. Read-after-write for new tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant A as Old Store A
    participant B as New Store B
    participant RS as Resource Server

    C->>AS: Xin token N
    AS->>A: Commit record N
    A-->>AS: Success
    AS-->>C: Opaque token N
    A-->>B: Replication (có độ trễ)
    C->>RS: Gửi N tới API
    RS->>AS: Introspect N
    AS->>B: Đọc từ B quá sớm
    B-->>AS: Chưa thấy N
    AS-->>RS: active=false (sai với state đã commit)
```

**Do not switch introspection to B before B satisfies the consistency contract.** If the AS returns a new token based on A, the RS must have a verification path sufficiently consistent with that issuance decision.

### 14.2. Revocation propagation

```text
Commit revoke tại authoritative store
    -> CDC/replica propagation
    -> AS state cache
    -> RS introspection cache
    -> API request enforcement
```

Effective revocation latency depends on this entire path. **Do not measure only the time from when the AS receives `POST /revoke` to when it returns `200`.**

### 14.3. Bounding latency via architectural conditions

Options include:

- Read primary/quorum for sensitive revocation states.
- Short introspection cache TTL bounded by `exp`.
- Invalidation events with outbox/retry/versioning.
- Shadow reads and canaries before cutover.
- Fencing/leader epochs against dual writers.
- Short token lifetimes to reduce the exposure window of leaked tokens.
- Accepting temporary outages rather than using stale state when verification is impossible.

Each choice has latency and availability costs. Specify **measurable bounds** instead of saying “near-instant sync” without an SLO.

## 15. Introspection cache during rotation

The RS may cache `active:true` responses returned by the AS. When the token store changes source or revoked state changes, the cache may not yet know the new decision.

### TTL bounded by expiry

If introspection includes `exp`:

```text
seconds_left = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, seconds_left))
```

If `exp` is missing, an AS–RS contract TTL is required; **never assume a token never expires**.

### Cache key by issuer, RS, and policy

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

- Do not let raw tokens appear in Redis keys, logs, or APM.
- Do not reuse an Orders audience decision for Billing.
- Do not use issuer A to verify a token issued by issuer B.
- When policy, trust config, keyring, or mapping changes, have a cache invalidation plan.

**It is not strictly required to put the token store generation in every cache key**, but an invalidation/namespace mechanism is needed to evict stale results when changing verification sources has security significance.

### Active cache does not automatically invalidate on revoke

If the AS revokes T at 10:01:05 but the RS cached `active:true` at 10:01:00 with a 20-second TTL, the RS may continue accepting T during the remaining window per policy. Store cutover must not extend that TTL; do not enable unbounded “stale-if-error” to rescue availability.

### Negative caching

Introspection `active:false` may be cached very briefly to reduce garbage-token load. However, newly issued tokens may be temporarily false inactive if the AS uses an unsynced replica. **Do not cache storage/HTTP 5xx errors as reliable negative evidence**; distinguish “inactive” from “unable to verify”.

## 16. Rollback and failover: when must you not revert to the old store?

Rolling back after B has started receiving **new token issuance or revocation** is the hardest scenario.

### 16.1. Before cutover

If A is still authoritative and B only receives snapshots/CDC and shadow reads, you can disable the migration and continue using A on error. No new issuance/revocation source exists solely in B.

### 16.2. After cutover

If B has already received new token N or revocation T that A has not seen:

- Reverting to A may cause N to be rejected even though it is active.
- More dangerously, A may accept T even though B already revoked it.
- New grant/policy states may also be lost.
- RS caches may be tied to generation B.

**Do not roll back by flipping a single environment variable if A does not have all the new state.**

Safe handling approaches:

1. Pause issuance/revocation if needed to preserve consistency, accepting controlled availability impact.
2. Reverse-sync committed events from B back to A, verifying checkpoints and revoked state.
3. Perform a controlled failback only once A qualifies to serve as the authoritative source.
4. If unrecoverable, **do not authorize using uncertain data**; perform recovery, potentially forcing planned reauthorization/reissuance of tokens.
5. Have leader epoch/fencing to prevent old writers from writing on their own after rollback.

**Rollback is a data protocol**, not merely a deployment operation.

## 17. Planning timeouts, outages, and fail closed

When the new token store fails, the AS may not know whether a token is still active or revoked. The system must distinguish three outcomes:

| Outcome | Meaning | What the RS should do |
| --- | --- | --- |
| **Verified active** | AS has sufficient evidence of `active:true` per authoritative state | Check audience/scope/resource permissions |
| **Verified inactive** | AS verifies token is invalid, expired, or revoked | Reject the token |
| **Unavailable/indeterminate** | Store/AS timeout, bad checkpoint, missing keyring, or error response | Do not authorize based on guesswork |

When introspection fails and the RS has no valid cache:

```text
GET /v1/reports
Authorization: Bearer <OPAQUE_TOKEN>

RS -> AS introspection: timeout
RS -> Client: HTTP 503 (theo API contract)
# Không có bước “tạm chấp nhận token vì AS đang migration”.
```

### Reasonable fault tolerance

- AS introspection HA across instances with identical configuration and the same authoritative state generation.
- Finite timeouts, bounded retry/backoff, and circuit breakers.
- Introspection cache that is **unexpired and matches scope/audience/issuer/policy** may be used within accepted risk.
- Do not use expired cache or tokens past `exp`.
- Early monitoring when the token store shows replica lag, lost CDC, keyring mismatch, or abnormal failover.
- Load-shedding runbooks instead of falling back to an untrustworthy old store.

**Fail closed does not mean returning `401 invalid_token` for every infrastructure error.** When verification is impossible, `503` may be more appropriate so clients and operations can distinguish transient errors from truly inactive tokens.

## 18. Opaque access tokens, refresh tokens, and lifetime differences

A system often stores **access tokens** and **refresh tokens** with different lifecycles in the same or different stores.

| Attribute | Opaque access token | Refresh token |
| --- | --- | --- |
| Intended target | RS/API | AS token endpoint |
| Typical lifetime | Relatively short per policy | Can be longer; depends on grant and client |
| Verification | RS via introspection or AS-approved method | AS checks during refresh flow |
| Revocation | Directly per RFC 7009 | Can be revoked/rotated, affecting the grant |
| When rotating lookup HMAC key | Keep ability to look up old tokens until expiry/revoke | Must account for tokens that may live very long |
| When migrating store | Preserve audience/scope/exp/revoke/subject | Preserve token family, grant/reuse detection, and refresh-policy |
| Should raw token be logged? | No | No |

**Refresh-token rotation** is a separate measure: the AS may issue a new refresh token on each refresh and invalidate the old one, sometimes with reuse detection. **Token store rotation** does not do this automatically.

For example, wanting to delete K1 after 20 minutes just because access tokens have a 15-minute maximum is wrong if refresh tokens share K1 and remain valid for 30 days. You must calculate the **longest lifetime of all related credentials** or have an approved revocation/reissuance plan.

## 19. The authorization check chain at the RS must not change

A token's presence in the new store does not mean the RS is allowed to skip the remaining checks.

```mermaid
flowchart TD
    A["Client trình bày opaque access token"] --> B["RS parse một bearer credential"]
    B --> C["Introspect AS tin cậy hoặc dùng cache còn hạn"]
    C --> D{"Có bằng chứng xác minh hợp lệ?"}
    D -->|Không| E["Không cấp quyền / lỗi tạm thời"]
    D -->|Có| F{"active=true?"}
    F -->|Không| G["401 invalid_token"]
    F -->|Có| H{"Issuer + audience phù hợp?"}
    H -->|Không| G
    H -->|Có| I{"Scope đủ cho endpoint?"}
    I -->|Không| J["403 insufficient_scope"]
    I -->|Có| K{"Sender proof nếu yêu cầu?"}
    K -->|Không| G
    K -->|Có| L{"Quyền trên object / tenant?"}
    L -->|Không| J
    L -->|Có| M["Xử lý request nghiệp vụ"]
```

**The RS should not directly access the token store to “rescue” a failing AS introspection** if the architecture lacks an equivalent trust/authorization contract. The token store is an AS-managed component; exposing it directly can widen the attack surface and create inconsistent verification paths.

### Typical HTTP statuses

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
```

Used when the token is genuinely invalid/expired/revoked according to trusted verification.

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
```

Used when the token is valid but lacks scope. For a backend state outage with no fresh evidence, HTTP `503` per contract may be more suitable; do not conflate infrastructure errors with authentication failure.

## 20. PostgreSQL A → B migration example with Orders API

**Context:**

- AS: `https://auth.example.test`.
- OAuth client: `commerce-worker` using Client Credentials.
- RS: Orders API, audience `orders-api`, scope `orders:read`.
- Opaque access token maximum TTL is 900 seconds.
- Token store A currently serves issuance, revocation, and introspection.
- The organization wants to migrate to token store B to upgrade HA/backup.
- RS caches introspection for at most 10 seconds, capped by `exp`.

### 20.1. Planned timeline

| Milestone | Action | Safety condition |
| --- | --- | --- |
| T0 | Snapshot A to B | Consistent snapshot, preserving token/grant/revoke metadata |
| T1 | B receives CDC from A | Event ordering, checkpoints, and versions are verified |
| T2 | Shadow-read B | AS still makes decisions from A, only comparing drift |
| T3 | Token N is issued in A | B must receive N before cutover |
| T4 | Token T is revoked in A | B must receive tombstone/new version |
| T5 | B reaches consistency barrier | No committed issuance/revocation events remain unapplied |
| T6 | Fence A, cutover writer/reader to B | No two authoritative writers exist |
| T7 | AS uses B for issuance and introspection | New/active tokens verify accurately |
| T8 | Monitor canary and revoke lag | No false active due to stale state |
| T9 | Decommission A per policy | After backups, retention, and rollback are handled |

### 20.2. Situation that must be blocked

At T4, token T is revoked, but B still holds the snapshot `revoked_at=NULL`.

If T6 cuts over before CDC completes, the AS reading B may return `active:true` for T. This error is **more severe than downtime** because it can reopen access for a revoked credential.

### 20.3. A checkpoint rule

```text
cutover_allowed =
    old_writer_is_fenced
    AND new_store_has_applied_all_committed_events_through_barrier
    AND revoked_tombstones_are_consistent
    AND new_store_schema_and_lookup_keyring_are_ready
    AND new_read_path_passes_issuance_and_revocation_probes
    AND all_active_AS_instances_use_the_new_epoch
```

This is **criteria pseudocode**, not a standard formula. A real system needs to define what a committed event is and verify the barrier according to the specific storage/CDC engine.

### 20.4. Post-cutover smoke tests

- Unexpired tokens issued before cutover still introspect as active if unrevoked.
- Tokens revoked before cutover return `active:false`.
- Tokens newly issued after cutover introspect immediately per contract.
- Expired tokens are no longer active even if the row remains.
- Tokens with wrong audience are rejected by Orders API.
- Tokens lacking scope are rejected.
- Tokens of locked clients/grants are handled per policy.
- AS outage/unavailable keyring does not produce `active:true` results.
- No raw tokens/secrets appear in CDC, logs, or dashboards.

## 21. Protecting the token store throughout the migration lifecycle

Migration sometimes requires broader read/write permissions than day-to-day operations. This is a risk surface that needs control.

### 21.1. Least privilege for service accounts

- The CDC account only has the permissions required to read the change log/source and write to the destination.
- Token issuer and introspection permissions are separated when architecture allows.
- Do not grant database admin privileges to every AS instance.
- Avoid storing source/destination credentials in CI logs, public manifests, or shell commands that print full connection strings.
- Rotate storage credentials after migration according to an approved plan.

### 21.2. Encryption and data copies

- Protect data in transit using appropriate encrypted/authenticated channels.
- Encryption at rest, key management, and backup retention are verified on store B.
- Snapshots, CDC streams, staging object storage, and temporary files are all inside the trust boundary.
- Audit/user/client/grant data can be sensitive even without containing raw tokens.
- Do not export raw bearer tokens to CSV for “manual inspection”.

### 21.3. Cleanup and retention

Cleaning up expired records after rotation is an operational task. **Expiry must be evaluated accurately before cleanup**, rather than waiting for row deletion to make a token inactive.

When retiring store A or an old HMAC key, you must check:

1. No valid tokens remain that can only be verified via that store/key.
2. No revocation tombstones/events needed for recovery remain.
3. Restoring from backup with the corresponding key and schema has been tested.
4. All AS/RS instances no longer have old dependencies.
5. Retention/legal hold is handled per policy.
6. Old secrets have been retired and access permissions revoked per procedure.

## 22. Testing rotation under failure

A dry run needs to inject faults into **sensitive transition intervals**, not only test a successful copy.

### 22.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Token active in A before snapshot | Remains active in B if unexpired and unrevoked |
| Token expired while row remains in A | Introspection on B returns inactive |
| Token revoked before snapshot | Does not resurrect in B |
| Token revoked **after** snapshot | CDC/tombstone is applied before cutover |
| Stale-version event arrives after newer version | Does not overwrite revoked state |
| New token issued near cutover | Introspected per read-after-write contract |
| An AS instance has not received the new epoch | Fenced or stops improper writes/reads |
| Both writers A/B active due to partition | Split brain prevented; does not proceed arbitrarily |
| CDC drops a revocation event | Cutover is blocked or reconciliation fails |
| CDC lags, shadow-read mismatch | No cutover before consistency barrier |
| Rollback before cutover | A remains authoritative, no state lost |
| Rollback after B already has new writes | Failback forbidden unless A is reverse-synced |
| Key K2 starts issuing, AS instance only has K1 | Deployment must prevent this situation |
| Old HMAC K1 token after K2 is active | K1/K2 dual lookup verifies accurately |
| Key K1 retired while valid tokens remain | Caught by test; revoke/expiry plan exists |
| K1 compromised | Do not keep K1 for normal-mode reading if it violates incident policy |
| Attempting to rehash `HMAC(K1,T)` with K2 | Not treated as equivalent to `HMAC(K2,T)` |
| Refresh token TTL longer than access token | K1 retirement accounts for refresh tokens as well |
| Token with wrong issuer/audience | Rejected after migration |
| Token with right audience but missing scope | Rejected by RS |
| Token with right scope but wrong tenant/object | Rejected by RS |
| mTLS/DPoP-bound token loses `cnf` during migration | Test fails; never downgraded to bearer |
| Store B introspection times out | No active fallback from stale A |
| RS caches `active:true` after revoke | Remains within designed TTL/invalidation bounds |
| RS cache TTL exceeds `exp` | Caught by test and rejected |
| Negative cache on newly issued token | Does not prolong read-after-write false inactive |
| Token issuance when commit to B fails | Does not return an unverifiable token |
| Token revocation when state write fails | Does not confirm revocation succeeded |
| Snapshot or CDC contains raw bearer tokens | Security policy violation |
| Backup of B cannot restore with KMS key | Do not decommission A |
| Canary has few sample tokens but large data volume | Tests must cover state/grant/partition cases |
| Primary change after failover | Does not lose revoked tombstones or revive tokens |

### 22.2. Given–When–Then

```gherkin
Feature: Rotation token store cho opaque access token

  Scenario: Token bị revoke trong lúc đồng bộ dữ liệu
    Given Store A là nguồn có thẩm quyền
    And token T đã active trong snapshot sang Store B
    When AS revoke T và commit trạng thái mới tại A
    And CDC chuyển event revocation tới B
    Then B giữ revoked state và version mới nhất
    And cutover chỉ được phép sau consistency barrier
    And introspection mới không trả active=true cho T sau hội tụ

  Scenario: Xoay HMAC lookup key nhưng giữ token cũ
    Given token T được lưu bằng lookup key K1
    And AS đã triển khai read keyring gồm K1 và K2
    When hệ thống bắt đầu cấp token mới bằng K2
    Then token T còn hạn vẫn được tìm bằng K1
    And token mới được tìm bằng K2
    And AS không loại K1 trước khi phụ thuộc đã hết

  Scenario: Store B timeout sau cutover
    Given B đã trở thành authoritative store
    And A có một bản sao trạng thái cũ
    When introspection không thể đọc B
    Then AS không tự trả active=true dựa trên A stale
    And RS chỉ dùng bằng chứng cache còn hạn theo policy
    And nếu không có bằng chứng thì không cấp quyền

  Scenario: Rollback sau khi B đã ghi revocation mới
    Given B đã nhận quyết định revoke T
    And A chưa nhận quyết định đó
    When operator yêu cầu rollback sang A
    Then hệ thống từ chối failback không an toàn
    And chỉ cho phép failback sau khi trạng thái hội tụ và writer được fence
```

Illustrative scenarios; specific consistency levels and fencing techniques depend on the engine and implementation.

## 23. Monitoring, auditing, and SLO criteria

You must monitor **token state correctness**, not just storage CPU and latency.

### 23.1. Data metrics

- Snapshot progress and record counts by `token_kind`/issuer/partition.
- CDC checkpoint, replication lag, and dropped/duplicate/out-of-order events.
- Version mismatches between A/B, especially **revoked vs active**.
- Discrepancies in issued/revoked/expired token counts by phase.
- Lookup counts via K1 and K2; count of tokens still depending on the old key.
- Shadow-read mismatch rate and read-after-write visibility lag.
- Count of newly issued tokens returning false inactive during canary.
- Grant family/reuse-detection state mismatches.

### 23.2. OAuth/RS metrics

- Token endpoint success/failure and p95/p99 latency.
- Revocation endpoint latency, errors, and commit rate.
- Introspection `active:true`/`active:false` and timeouts/5xx.
- RS `401 invalid_token`, `403 insufficient_scope`, `503 verification_unavailable`.
- End-to-end revocation enforcement lag across regions/RSs.
- Cache hit/miss, TTL, and invalidation delay.
- Keyring configuration mismatches across AS instance versions.
- Abnormal issuer/audience/scope/subject states.

### 23.3. Auditing without leaking tokens

An illustrative event:

```json
{
  "event": "opaque_token_store_cutover_completed",
  "request_id": "change-184",
  "from_store": "store-a",
  "to_store": "store-b",
  "cutover_epoch": 23,
  "cdc_checkpoint_verified": true,
  "revocation_consistency_verified": true
}
```

Do not log:

- Raw bearer/refresh tokens or client secrets.
- HMAC lookup keys, encryption keys, or full KMS secrets.
- Entire introspection request form bodies.
- Connection strings containing passwords.
- Raw tokens as cache keys or metric labels.

**HMAC lookup IDs can also be sensitive linkable identifiers.** Include them in audits only with clear purpose, access control, and retention.

### 23.4. Sample SLOs

```text
SLO minh họa (không phải yêu cầu OAuth):
- Introspection p99 <= 150 ms sau cutover trong cùng vùng.
- 100% event revoke trước barrier đã đến store B.
- 0 trường hợp revoked token được AS trả active do rollback/snapshot cũ.
- Trong canary, tỷ lệ false inactive của token mới <= giới hạn chấp nhận.
- End-to-end revoke enforcement lag <= ngưỡng theo rủi ro API.
```

These targets must be replaced with actual measurements and concrete test criteria; you cannot simply declare a KPI without testing all read paths.

## 24. Short runbook for post-cutover incidents

### Symptom A — Many old tokens return 401 simultaneously

**Suspected causes:** missing data in B, K1 missing from keyring, wrong issuer routing, negative cache, or unconverged replicas.

**Mitigation:** check key versions/config, shadow-read mismatches, token lifetimes, and read paths; **do not force `active=true`** for missing tokens. If rollback is needed, verify pre/post-cutover conditions.

### Symptom B — Revoked tokens are still accepted

**Suspected causes:** snapshot overwrote tombstones, CDC lag, AS reading stale replica, RS cache too long, lost invalidation events.

**Mitigation:** reduce risk by blocking routes/clients per policy if needed; inspect authoritative revoke state, checkpoints, epochs, and cache TTLs; do not use the old source to grant access. This is a **high-priority security incident**, not merely a latency bug.

### Symptom C — Newly issued tokens return inactive

**Suspected causes:** writer on B while introspection still reads A, index not ready, an AS instance lacks K2, or read-after-write inconsistency.

**Mitigation:** verify write/read routing by epoch, keyring rollout, and consistency. Do not ask the RS to bypass introspection.

### Symptom D — Token endpoint/revoke endpoint returns 5xx

**Suspected causes:** invalid B/KMS connection permissions, broken index, fenced writer with no leader, commit timeout.

**Mitigation:** remain fail closed; distinguish uncertain commit states, use bounded retries, and do not confirm issuance/revoke success without evidence. Restore infrastructure, then reconcile state.

## 25. Comparing token store rotation with JWT signing-key rotation

| Criterion | Opaque token store rotation | JWT signing-key rotation |
| --- | --- | --- |
| What changes | State store/lookup key/replica/introspection path | Issuer's JWT signing key and JWKS |
| What does the RS usually need to verify? | AS introspection or valid cache | JWT signature and claims verification via JWKS |
| Can old tokens still be used? | Yes, if old state/lookup key still verifies properly | Yes, if the RS still accepts the old public key per policy |
| Early revocation | Token store/grant state at the AS | Requires extra denylist/state/introspection if RS verifies offline |
| Common migration failures | False inactive or revoked false active | Signature verification failure or trusting wrong key |
| Does changing the key change the raw token? | Changing the HMAC lookup key **does not necessarily** change the raw token | Old JWT signatures do not change; new tokens are signed with the new key |
| Caches to watch | RS introspection TTL and AS state cache | JWKS cache and denylist if any |

**Both opaque tokens and JWTs require issuer, audience, scope, and expiration policies.** However, state store rotation and signing-key rotation are different problems; you must not reuse one checklist wholesale for the other.

## 26. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Pointing connection string to empty B | Old tokens become false inactive | Backfill/CDC/consistency before cutover |
| Snapshot copies only active tokens | Loss of revoked/grant state | Copy authoritative invalidation decisions |
| Dual-write without checking one-sided failure | Inconsistent revoke/issuance | Single authority + outbox/consensus/fencing |
| Using shadow-read for real authorization | Accepting experimental state | Shadow is for comparison only |
| Rolling back after B has newer writes while A is stale | Revoked tokens resurrect | Reverse sync with barrier or no rollback |
| Rotating HMAC K1 → K2 and deleting K1 immediately | Cannot find old tokens | Keyring dual lookup or revoke/reissue |
| Assuming old HMAC digest can be rehashed directly | Lookup completely fails | Needs raw input or another token/reference design |
| Counting only access token TTL when retiring old key | Long-lived refresh tokens lost | Inventory all token kinds |
| Logging raw tokens in migration logs | Leaking bearer credentials | Minimal HMAC ID/audit metadata |
| Not preserving `expires_at` | Tokens may be extended or have wrong expiry | Migrate timing metadata accurately |
| Not preserving `cnf`/proof binding | Sender-bound tokens downgraded | Migrate and verify bindings |
| Using stale A as fallback when B times out | Revoked tokens can become active | Fail closed or consistency-guaranteed replica |
| Caching RS active indefinitely on store errors | Ignores revoke/expiry | Bounded TTL, no stale past expiry |
| Treating `active=true` as enough to authorize | Skips audience/scope/tenant | RS checks every layer |
| Not measuring consistency before cutover | Incidents only spotted post-rollout | Probes + checkpoints + canary |
| Removing A before testing backup restore of B | No recovery path | Test restore and retention policy |
| Combining lookup key and encryption key into one secret | Larger blast radius, harder to rotate | Separate keys by purpose/key version |
| Treating token store rotation as refresh token rotation | Confuses requirements and test coverage | Distinguish infrastructure state from token family |
| Extending old token lifetimes to avoid downtime | Widens credential exposure window | Preserve expiry; handle availability separately |

## 27. Checklist before, during, and after rotation

### Before migration

- [ ] Distinguish exact scope: DB/store migration, HMAC key, encryption key, partition, or refresh token family.
- [ ] Identify affected issuers/ASs and token kinds; inventory maximum TTLs.
- [ ] Define authoritative store, writer epoch, and introspection/issuance/revocation paths.
- [ ] Define state to copy: expiry, revoked, scope, aud, grant, client, sender binding.
- [ ] Design CDC/outbox, version ordering, tombstones, and consistency barrier.
- [ ] Configure KMS/keyring and protect secrets during migration/backup.
- [ ] Establish rollback/failback contracts for both before and after cutover.
- [ ] Prepare canary, synthetic probes, metrics, and runbooks.

### During migration

- [ ] Snapshot at exact transaction boundary; CDC catches up on events.
- [ ] Non-authoritative B is shadow-read only, never used to grant access.
- [ ] Do not lose revocations when snapshots/events arrive out of order.
- [ ] Every AS instance has a keyring able to read tokens of all still-valid versions.
- [ ] Cutover uses fencing/epoch; no split brain.
- [ ] New writes succeed only after sufficiently verified commits; revokes do not return success until state is guaranteed.
- [ ] Introspection does not use a stale store as an active fallback.
- [ ] RS caches respect TTL/expiry and bounded revoke propagation.
- [ ] Do not write raw tokens, keys, or credentials to logs/traces/CDC.

### After migration

- [ ] Unexpired old tokens work properly; expired/revoked tokens do not.
- [ ] New tokens have read-after-write consistency.
- [ ] No abnormal spike in `401`/`503` or revoked false actives.
- [ ] Audience, scope, issuer, binding, and tenant policies remain unchanged.
- [ ] Test HA, retries, AS/store outage, failover, and rollback.
- [ ] B backups restore successfully with valid keyring/KMS.
- [ ] Evidence shows no tokens/refresh tokens still depend on the old key/store before retirement.
- [ ] Migration service account permissions, temporary snapshots, and old secrets are revoked.
- [ ] Incident findings, recovery plans, and SLO measurements are documented.

## 28. Self-check questions

1. How does “token store rotation” differ from refresh-token rotation and JWT signing-key rotation?
2. Why can simply changing the database connection string cause old/new tokens to be evaluated incorrectly?
3. Can a token revoked before cutover become active again when an old snapshot overwrites it?
4. Which token metadata fields must be preserved when migrating from A to B?
5. Why can't `HMAC(K2,T)` be computed from `HMAC(K1,T)` without keeping the raw token or equivalent data?
6. What deployment order must the K1/K2 keyring follow before issuing tokens with K2?
7. Why can't K1 be retired after 15 minutes when refresh tokens based on K1 live for 30 days?
8. How does HMAC dual lookup differ from a dual authoritative token store?
9. Is shadow-read allowed to be used to decide API access?
10. Why does dual-write not guarantee atomicity if two stores commit independently?
11. Which failures do consistency barriers and writer fencing help mitigate?
12. If B has already received revoke T, why is rolling back directly to old A dangerous?
13. When B introspection times out after cutover, may the AS query stale A and return `active:true`?
14. How must RS cache TTL relate to `exp` and revocation lag?
15. Should an active token with the right scope but wrong audience be accepted by the RS?
16. What happens if migration loses `cnf` on a certificate-bound token?
17. Which metrics detect newly issued tokens returning false inactive?
18. How do you verify that revoked state is enforced across all RSs?
19. When a lookup key is compromised, why might the rotation plan have to switch to revoke/reissue?
20. What must be checked before deleting store A and destroying old keys?

## 29. Key takeaways

**Token store rotation is changing the system managing opaque token state without changing the truth about tokens.** A validly issued token must remain accurately verifiable within its allowed lifetime; an expired or revoked token **must not be resurrected** by snapshots, replicas, caches, or rollbacks.

With **HMAC lookup keys**, a new digest cannot be computed from an old digest without the raw token. Therefore, you need a **compatible keyring, dual lookup during transition, or a revoke/reissue plan**, accounting for the full lifecycle of access tokens **and refresh tokens**.

With **token store migration**, you must establish a single authoritative source, use **snapshot + CDC/outbox + consistency barrier + writer fencing**, validate with shadow-read before cutover, and manage conditional rollbacks. When verification is impossible, the AS/RS must **fail closed**, never falling back to stale data that could return a revoked token as active.

For the **Resource Server**, rotation does not replace **RFC 7662 introspection**, issuer, audience, scope, expiry, sender binding, or object/tenant authorization. Cache TTLs and revocation propagation must be measured and controlled across the entire system.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, token endpoint, client, grant, and scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` result and metadata for the Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens and impact on related grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens, `invalid_token` and `insufficient_scope` errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token metadata.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proofs.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted AS endpoint configuration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.

*The snapshot, CDC, outbox, keyring, HMAC lookup, fencing, and SLO strategies in this lesson are implementation engineering choices, not algorithms mandated by OAuth RFCs for every product.*