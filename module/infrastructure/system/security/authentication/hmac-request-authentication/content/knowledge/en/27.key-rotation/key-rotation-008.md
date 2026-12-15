# HMAC rotation rollback: reverting safely when a key change hits an incident

> **Chapter:** Key rotation  
> **Lesson:** Rollback rotation  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — designing HTTP request authentication using HMAC with a shared secret and a canonical request protecting method, URI, headers, and/or body per the signing contract. This lesson focuses on **rollback during key rotation**: distinguishing application, signer config, and verifier policy rollbacks; conditions under which reverting to the prior key is permitted; handling compromised/revoked keys; caches, proxies/gateways, timestamps/nonces, replay databases, idempotency, and authorization.

## 1. Context: what does rotation rollback actually mean?

An HMAC-SHA256 API issues two credentials for the same merchant:

```text
Prior credential: merchant-a-k1 -> K1 -> principal merchant-A
New credential:   merchant-a-k2 -> K2 -> principal merchant-A

Request:
  POST /v1/payments?orderId=42
  X-Key-Id: merchant-a-k2
  X-Timestamp: 1767225600
  X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
  Idempotency-Key: pay-order-42
  X-Signature: v1=<BASE64URL_HMAC_SHA256_TAG>
```

When switching the signer from `k1` to `k2`, a deployment defect can trigger a spike in `401`s: clients sign with `k2` while some verifiers have not been provisioned `K2`, a gateway alters signed headers, a key ID mapping is wrong, caches have not refreshed, or an SDK has a canonicalization bug.

**Rotation rollback** is a controlled decision to revert to **a previous operational state** while preserving all security invariants. It **does not mean** blindly restoring every old state, and **must never be used to revive a key that was `REVOKED` due to secret exposure**.

### Questions to answer before rolling back

- Is the incident a **software/configuration mismatch**, or are there signs **K1/K2 was exposed**?
- Do we need to roll back a **deployment**, **active signing key**, **credential registry**, or **signing protocol**?
- Is K1 still **eligible to be accepted by verifiers**, and do clients still securely hold K1?
- Is K1 currently in `VERIFY_ONLY` within its overlap window or already `REVOKED`?
- Can K2 continue verifying in-flight requests once clients revert to signing with K1?
- Do all regions/instances observe the same **rotation epoch**, revocation state, and trust boundaries?
- If a client retries a POST after a timeout, does the system keep the **`Idempotency-Key`** while generating a new nonce/timestamp/tag?
- Does authorization state change, or only which credential proves the same principal?
- If reverting to K1 is unsafe, is there a plan to **roll forward to K3** or temporarily reject rather than fail open?

**Goal of safe rollback:** restore compatibility while **never expanding the set of revoked credentials**, weakening signatures, reopening replay, duplicating transactions, or granting out-of-policy business permissions.

## 2. Distinguishing 5 types of “rollback”

| Rollback type | Component changed | Possible without reverting to old secret? | Risks |
| --- | --- | --- | --- |
| **Deployment rollback** | Revert Java service, signer SDK, or gateway config version. | Yes, if the older version supports `k2` and the current signing contract. | Old binary might lack new key ID/algorithm support, omit freshness/replay, or read stale caches. |
| **Signer selection rollback** | Client stops signing new requests with `k2` and temporarily signs with `k1`. | No, if truly choosing K1. | Permitted only when K1 is uncompromised/unrevoked and allowed. |
| **Verifier policy rollback** | Adjust list of accepted verify credentials during overlap. | Possible, yet **must never** re-accept a `REVOKED` key. | Indefinitely widens K1's acceptance window; state divergence across regions. |
| **Secret material/config rollback** | Restore key ID → bytes/path mapping or Vault record. | Usually should not be treated as standard rollback. | Confusing KV v2 versions with credential key versions, overwriting secrets, losing audit trails. |
| **Protocol version rollback** | Revert to an older canonicalization/header/signature contract. | Possible if the old version **remains allowlisted** and not deprecated due to a vulnerability. | Downgrade, signature confusion, parser differentials, and bypassing signed components. |

**Principle:** Pick the **smallest scope of change** that fixes the incident. If root cause is a gateway release normalizing queries incorrectly, fixing/rolling back the gateway after checking signing contract tests can be far safer than re-enabling K1.

### Example of rollback without changing credentials

```text
k2 is ACTIVE; K2 is uncompromised.
New gateway release drops X-Nonce.
HMAC mismatch jumps from 0.1% to 35%.

Right:
  roll back gateway release / fix forwarded-header policy;
  stay on k2 and do not reopen k1 outside overlap.

Wrong:
  automatically mark k1 ACTIVE, drop X-Nonce from signatures,
  or disable replay protection to reduce 401s.
```

## 3. Terminology and state definitions

| Term | Meaning in this lesson | Not synonymous with |
| --- | --- | --- |
| `keyId` | Client-sent credential identifier, e.g., `merchant-a-k2`. | Secret or authorization scope. |
| `K1`, `K2` | **Shared secret bytes** of two distinct credentials. | Vault “KV version 1/2”. |
| **ACTIVE** | Credential allowed to **sign new requests** per signing policy and accepted by verifiers. | Every client already switched to that key. |
| **VERIFY_ONLY** | Server temporarily accepts signatures under old key during overlap; clients **should stop signing new requests**. | `REVOKED` credential. |
| **PREPARED** | Credential provisioned but not yet open for normal traffic. | Freely usable fallback. |
| **REVOKED** | Must not authenticate new requests with this credential. | Merely “non-preferred for signing”. |
| **Rotation epoch / registry revision** | Monotonic version of the active/accepted-keys decision. | Client-sent Unix timestamp. |
| **Rollback deadline** | Time limit within which reverting to the old signer is permitted per runbook, e.g., within overlap. | Nonce TTL or Vault token TTL. |
| **Admission fence** | Mechanism ensuring requests cannot enter business execution after a revocation/epoch decision. | Reading a cache and hoping no race occurs. |
| **Idempotency-Key** | Stable ID of a business intent across multiple signing attempts. | HMAC nonce or `keyId`. |

**These states are an illustrative application model**, not built-in states of RFC 2104, JCA, or HashiCorp Vault.

## 4. Threat model: rollback must never restore attack capabilities

### 4.1. K1 is unexposed; the bug is solely in the SDK

The client cut over to `k2`, but the new SDK serializes query parameters in the wrong order. K1 is currently `VERIFY_ONLY`, its secret was guarded per policy, and overlap has not ended.

You may consider **temporarily letting clients sign with K1 again**, while keeping K2 in the verifier-accepted set to drain in-flight requests. Before proceeding:

1. Verify evidence that K1 is **not compromised/revoked**.
2. Verify deadline and authoritative security/operations approval.
3. Verify registry epoch, trust boundaries, and whether parsers/gateways handle K1 properly.
4. Bound the duration and client list for the rollback.
5. Plan the path back to K2/K3 and monitor the acceptance window.

### 4.2. K1 was exposed or REVOKED

If K1 was exposed:

```text
Attacker knows K1:
  can generate a fresh timestamp;
  generate an unused nonce;
  sign a POST request altering amount/recipient.

Rolling back k2 -> k1 restores the ability to forge requests.
```

**Never roll back signers or verifiers to K1** simply because production is broken. Instead:

- Keep K1 `REVOKED` across all verifiers.
- Choose a **software/gateway rollback** independent of K1, or
- Provision a **new K3** via CSPRNG and roll forward to K3, or
- Temporarily deny operations that cannot be safely authenticated (**fail closed**).

**Invariant:** A credential `REVOKED` due to compromise must never be restored to `ACTIVE`/`VERIFY_ONLY` via deployment rollback, backups, KV history, or config toggles.

### 4.3. K2 is also suspected exposed

If neither K1 nor K2 is trustworthy, there is no “safe old key” to revert to. Stop accepting affected credentials, handle the incident, generate fresh secrets, provision securely, re-verify the control plane, and recover customer groups incrementally. Never enable `allowUnknownKeyId`, try all keys, or disable HMAC.

### 4.4. Replay and downgrade during rollback

Rolling back to a protocol lacking `X-Nonce` or body signing lets old or tampered requests be accepted. Ensure:

- Timestamp/nonce, key ID, and fields governing method/URI/headers/body remain signed per contract.
- The verifier **never tries all signature versions/key IDs** until a tag matches.
- Each key ID maps to **one allowlisted credential and signing version**.
- The replay store never clears old nonces when switching signing keys or rolling back signers.
- Authorization uses the verified principal, not whether the client chose `k1` or `k2`.

## 5. Rotation timeline and where rollback is permitted

Consider a rotation unrelated to a key leak incident:

```text
T0  | K1 ACTIVE; K2 not yet created
T1  | K2 PREPARED; stored in Secret Manager, not yet for signing
T2  | Verifier rollout: both K1 and K2 accepted by policy in scoped domain
T3  | Client cutover: K2 ACTIVE; K1 VERIFY_ONLY, deadline D set
T4  | Compatibility defect found before D; consider signer rollback to K1
T5  | Defect fixed; client signs with K2 or K3 again
T6  | K1 REVOKED; overlap ends
T7  | K1 QUARANTINED/PURGED per separate retention
```

Rollback may be valid at **T4** while K1 remains verify-eligible and risk approval passes. After **T6**, reverting to K1 must be treated as **invalid**; to restore service, issue a new credential.

### Example timing

```text
K2 cutover epoch:  2026-01-01 10:00:00 UTC
Overlap policy:    15 minutes
Rollback deadline: 2026-01-01 10:15:00 UTC

10:07:00 UTC:  K2 hits an issue; K1 still VERIFY_ONLY
               → Rollback may be considered if uncompromised.

10:16:00 UTC:  K1 is outside the policy acceptance window
               → Do not implicitly extend deadline; require k3/roll-forward
                 or an approved plan change, never silently fail-open.
```

This is a time fixture, not a mandatory 15-minute overlap recommendation. Overlap duration must cover **clock skew, in-flight requests, retry policy, rollout lag, and operations**, without extending indefinitely.

### Right flow for signer rollback

```mermaid
sequenceDiagram
    participant Ops as Operator / Security
    participant CP as Control Plane
    participant V as Verifier cluster
    participant C as Client SDK
    participant R as Shared Replay Store
    participant B as Business
    Ops->>CP: Request rollback K2→K1 + expected epoch + approvals
    CP->>CP: Check K1 not REVOKED/compromised, within deadline
    CP->>CP: Atomic policy transition epoch E→E+1
    CP-->>V: Publish policy snapshot + deny/allow epochs
    V-->>CP: Health/coverage acknowledgement as required
    CP-->>C: Authorized client config: sign NEW attempts with K1
    C->>C: New timestamp+nonce, sign exact canonical request with K1
    C->>V: HMAC request keyId=K1
    V->>V: Check registry state + HMAC + freshness
    V->>R: Atomic nonce claim
    R-->>V: New
    V->>B: Authenticated principal → authorization/idempotency
```

**Choosing K1 to sign new requests** does not mean deleting K2 from verifiers immediately. Requests signed with K2 may still be in flight; keep K2 in `VERIFY_ONLY` for another bounded overlap to avoid falsely rejecting pre-rollback requests.

## 6. State machine: separating signer selection and verifier acceptance

```mermaid
stateDiagram-v2
    [*] --> K1_ACTIVE: Initial
    K1_ACTIVE --> K2_PREPARED: Provision K2
    K2_PREPARED --> K2_ACTIVE_K1_VERIFY_ONLY: Cutover
    K2_ACTIVE_K1_VERIFY_ONLY --> K1_ACTIVE_K2_VERIFY_ONLY: Approved rollback before deadline
    K2_ACTIVE_K1_VERIFY_ONLY --> K1_REVOKED_K2_ACTIVE: Normal retirement / incident
    K1_ACTIVE_K2_VERIFY_ONLY --> K2_ACTIVE_K1_VERIFY_ONLY: Controlled re-cutover
    K1_ACTIVE_K2_VERIFY_ONLY --> K1_REVOKED_K2_VERIFY_ONLY: Emergency revoke K1
    K1_REVOKED_K2_ACTIVE --> K1_REVOKED_K3_ACTIVE: Safe roll-forward
```

This is a conceptual state machine; **state names represent snapshots of two credentials**, not an enum for a single secret.

### 6.1. Why separate the two decisions?

A verifier endpoint may accept both `k1` and `k2`, yet **a client has only one preferred signing key** at any instant. Putting a single `active=true` flag on both blurs who signs new requests vs. who merely verifies in-flight traffic.

| Key | Before cutover | After cutover | After approved rollback |
| --- | --- | --- | --- |
| K1 | ACTIVE (sign+verify) | `VERIFY_ONLY` (verify until deadline) | ACTIVE (sign+verify), **only if eligible**. |
| K2 | PREPARED | ACTIVE (sign+verify) | `VERIFY_ONLY` (verify until new deadline). |
| K1 after compromise/revocation | REVOKED | REVOKED | **Remains REVOKED**; rollback denied. |

### 6.2. Rotation controller invariants

1. **One** preferred signing key per principal/credential group at any epoch.
2. Each key ID maps to **exactly one byte set and one credential identity**, never arbitrarily trying all Vault versions.
3. A `REVOKED` key never returns to `ACTIVE`/`VERIFY_ONLY` through automated rollback operations.
4. `VERIFY_ONLY` is accepted only when `now <= acceptUntil`; never extended indefinitely.
5. Rollback requires **expected epoch/CAS**, valid approvals, security review, and matching group/principal.
6. Select only keys with available material, allowlisted algorithm/version policy, and no compromise.
7. Rollback registry snapshots must be published **atomically**; never leave half the nodes treating different keys as default signer.
8. Revocation/deny policies must be enforced on the serving path before declaring effective.
9. If conditions cannot be proven, **deny rollback and fail closed**.
10. **Deployment rollback does not roll back credentials**; control-plane state is independent of binary version.

## 7. Preconditions: checklist for “permitted to roll back” vs. “must roll forward”

| Gate | Safety condition | If unmet |
| --- | --- | --- |
| **Compromise review** | K1 unexposed / not suspected compromised, unrevoked. | Never re-enable K1; use K3 or temporarily reject. |
| **State** | K1 still `VERIFY_ONLY` and within deadline per signed-off policy. | Reject normal rollback operation. |
| **Version** | Old signing contract has no vulnerabilities or downgrades. | Fix implementation; do not revert to weak protocol. |
| **Vault material** | K1 has exact secret bytes in trusted store and registry mapping. | Never restore KV history / probe multiple versions. |
| **Identity** | K1 and K2 share the exact intended principal/tenant business scope. | Never change principals via rollback. |
| **Approvals** | Operator has permission and security/incident approval per process. | Never execute via ad-hoc feature flag. |
| **Concurrency** | Atomic epoch transition, CAS, and clear fencing policy. | Never revert registry via stale snapshots. |
| **Coverage** | Verifiers know new policy, or stale nodes are isolated. | Do not declare rollback complete. |
| **Replay** | Nonce store retains records until freshness windows elapse. | Never wipe nonces to make old requests “valid”. |
| **Business** | Idempotency scope stable; tenant privileges unchanged. | Block rollout and fix business safety. |
| **Recovery** | Plan exists to move clients back to K2/K3 after fixing incident. | Never let rollback persist indefinitely. |

### Decision tree at incident time

```mermaid
flowchart TD
    A["K2 cutover hits errors"] --> B{"Was K1 compromised/REVOKED?"}
    B -->|Yes| N1["Never roll back to K1; fix release or roll-forward K3"]
    B -->|No| C{"Is cause purely code/gateway?"}
    C -->|Yes| D["Prefer code/config rollback while keeping credential policy"]
    C -->|No/Unclear| E{"Is K1 still VERIFY_ONLY within deadline?"}
    E -->|No| N2["Deny standard rollback; security review + K3"]
    E -->|Yes| F{"Approvals, key binding, epoch, and coverage all met?"}
    F -->|No| N3["Fail closed, resolve blockers"]
    F -->|Yes| G["CAS rollback signing preference to K1"]
    G --> H["Keep K2 VERIFY_ONLY bounded; monitor, post-incident re-cutover"]
```

**Note:** The “roll back code” arrow never means **skip checking** policy. The older version must still be secure, understand the HMAC signing contract, and not read credential state from a superseded snapshot.

## 8. Control plane: roll back via versioned snapshots, not three separate config files

If each verifier reads `activeKeyId` and `allowedKeyIds` from separate non-atomic sources:

```text
Config A: activeSigningKey=k1
Config B: allowedVerifierKeys={k2}
Config C: credentialRegistry k1.state=REVOKED
```

components can contradict one another. One solution is an **authoritative rotation snapshot**:

```json
{
  "principalId": "merchant-A",
  "rotationEpoch": 42,
  "preferredSigningKeyId": "merchant-a-k2",
  "credentials": [
    {
      "keyId": "merchant-a-k1",
      "state": "VERIFY_ONLY",
      "verifyUntil": "2026-01-01T10:15:00Z",
      "credentialIdentity": "cred-a-001"
    },
    {
      "keyId": "merchant-a-k2",
      "state": "ACTIVE",
      "verifyUntil": null,
      "credentialIdentity": "cred-a-002"
    }
  ]
}
```

A safe rollback creates **epoch 43**, rather than “restoring epoch 41's file”:

```json
{
  "principalId": "merchant-A",
  "rotationEpoch": 43,
  "preferredSigningKeyId": "merchant-a-k1",
  "credentials": [
    {
      "keyId": "merchant-a-k1",
      "state": "ACTIVE",
      "verifyUntil": null,
      "credentialIdentity": "cred-a-001"
    },
    {
      "keyId": "merchant-a-k2",
      "state": "VERIFY_ONLY",
      "verifyUntil": "2026-01-01T10:22:00Z",
      "credentialIdentity": "cred-a-002"
    }
  ]
}
```

**Never decrement `rotationEpoch`.** Monotonically increasing epochs let nodes identify newer snapshots and block old configs from being “re-pushed” by eventual replication or restores. The timestamps above are fixtures.

### 8.1. What does an admin rollback API need?

```http
POST /admin/credential-rotations/merchant-A/rollback HTTP/1.1
Authorization: Bearer <SCOPED_ADMIN_TOKEN>
If-Match: "rotation-epoch-42"
Idempotency-Key: incident-2026-001
Content-Type: application/json

{
  "fromKeyId": "merchant-a-k2",
  "toKeyId": "merchant-a-k1",
  "reason": "client_sdk_canonicalization_regression",
  "approvalId": "security-review-123",
  "requestedVerifyOnlySecondsForK2": 420
}
```

This is an **illustrative application endpoint**, not a built-in Vault API. Administration must enforce:

- Strong **admin authentication** (SSO/MFA/appropriate workload identity).
- Dedicated **`credential:rollback` authorization** scoped to tenant/principal, separate from `credential:revoke` and `credential:purge`.
- `If-Match`/expected epoch to avoid lost updates across two concurrent operators.
- Operation `Idempotency-Key` so retrying an admin command after timeout does not execute two transitions.
- Approval/risk assessment, audit retention, and permitted rollback deadlines.
- Bounded `VERIFY_ONLY` duration for the new key; never accept an arbitrary caller-requested `Long.MAX_VALUE`.
- Never allow an HMAC HTTP client to self-invoke rollback merely because it proves possession of K1.

### 8.2. SQL CAS suggestions

```sql
-- Pseudocode schema: one authority record per principal/group.
CREATE TABLE hmac_rotation_policy (
    principal_id VARCHAR(128) PRIMARY KEY,
    rotation_epoch BIGINT NOT NULL,
    preferred_signing_key_id VARCHAR(128),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE hmac_credential_state (
    credential_id VARCHAR(128) PRIMARY KEY,
    principal_id VARCHAR(128) NOT NULL,
    key_id VARCHAR(128) NOT NULL UNIQUE,
    state VARCHAR(32) NOT NULL,
    verify_until TIMESTAMPTZ,
    secret_ref VARCHAR(512) NOT NULL,
    compromised BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT ck_state CHECK (
        state IN ('PREPARED','ACTIVE','VERIFY_ONLY','REVOKED')
    )
);
```

**Do not** run two credential-state `UPDATE`s in independent transactions to roll back. Use a single transaction guarding the policy row, key states, audit/outbox, and expected epoch:

```sql
BEGIN;

SELECT rotation_epoch
FROM hmac_rotation_policy
WHERE principal_id = :principalId
FOR UPDATE;

-- Server validates expected epoch, trust state, compromise flag,
-- verifyUntil, approvals; no arbitrary values from HTTP caller.
-- Within the SAME transaction:
UPDATE hmac_credential_state
SET state = 'ACTIVE', verify_until = NULL
WHERE key_id = :previousKeyId
  AND principal_id = :principalId
  AND state = 'VERIFY_ONLY'
  AND compromised = FALSE
  AND verify_until >= clock_timestamp();

UPDATE hmac_credential_state
SET state = 'VERIFY_ONLY',
    verify_until = :newVerifyUntil
WHERE key_id = :currentKeyId
  AND principal_id = :principalId
  AND state = 'ACTIVE'
  AND compromised = FALSE;

UPDATE hmac_rotation_policy
SET preferred_signing_key_id = :previousKeyId,
    rotation_epoch = rotation_epoch + 1,
    updated_at = clock_timestamp()
WHERE principal_id = :principalId
  AND rotation_epoch = :expectedEpoch;

-- Audit + outbox event in the same transaction.
COMMIT;
```

**Warning:** `:name` above are **SQL/pseudocode placeholders**, not JDBC `?` parameters. This is an illustrative skeleton, not ready to run directly: the application must assert **each `UPDATE` affects exactly 1 row**, verify approvals/state/credential binding under the lock, and **`ROLLBACK` the entire transaction** if any check fails. If the policy update affects 0 rows, never commit the preceding two updates.

### 8.3. Distributed caches and rollback epochs

```text
Region A: rotationEpoch 43, signing k1, verifier k1/k2
Region B: rotationEpoch 42, signing k2, verifier k1/k2
Region C: rotationEpoch 39, verifier k1 only   <-- invalid
```

B may coexist during controlled rollout because it only uses permitted keys; C must be isolated if it fails freshness/deny policies. Never rely on “once enough 401s happen, caches will expire” during an urgent rollback.

### 8.4. Admission fencing, especially after revocation

Doing `registry.get()`, then `Mac.doFinal()`, then `registry.get()` again **narrows** the stale-state window, but does not provide linearizability across regions. If rollback/revocation requires **no requests admitted after a commit point**, implement a shared admission authority/fence or a proper drain/ack protocol. When freshness cannot be verified, fail closed.

## 9. Vault KV v2: key ID rollback is not restoring a secret version

A secret manager may store:

```text
kv/data/services/prod/payments/hmac/merchant-a-k1
  data.secret_b64 = Base64(K1)
  metadata.version = 7

kv/data/services/prod/payments/hmac/merchant-a-k2
  data.secret_b64 = Base64(K2)
  metadata.version = 2
```

**KV record version 7 does not mean `keyId k7`.** It is the storage revision at that path, not the HMAC credential version in client headers.

### Why not roll back by restoring an older Vault version?

- If K1 was compromised, restoring K1 **does not make it safe again**.
- If the registry marks `k1 REVOKED`, having key material present **still must not allow acceptance**.
- Probing Vault versions `1..N` until an HMAC tag matches opens an out-of-policy downgrade path.
- Overwriting `merchant-a-k2` with K1 makes key ID `k2` represent a different secret, breaking identity and audit trails.
- Vault Agent templates/caches or clients still retain copies, so restoring a version does not guarantee sync.

**Safe approach:** create a **distinct credential/key ID per secret version** and maintain trusted `keyId → stable credential identity → secretRef` mappings. **Signer selection** rollback reuses K1 only if K1 **was evaluated safe, is unrevoked, and stays within policy**; never silently point `k2`'s `secretRef` to K1.

### Vault auth/ACLs for control plane and verifiers

Verifiers need only `read` on permitted secrets. Provisioning/rotation jobs hold `create/update` on dedicated paths. Purge jobs hold separately approved destructive permissions. Never grant applications root tokens “to make rollback easy”.

### When Vault is unavailable

- If key material is not loaded and no policy-valid cache exists: **fail closed**.
- If cache is valid, secret unrevoked, and snapshot epoch/revision trusted: may verify per cache policy, **never extending hard expiry indefinitely**.
- If it cannot be confirmed whether K1 is still permitted or compromised: **do not roll back**.
- Never pass Vault tokens in queries/logs/gateways.
- Never fall back to test keys, hardcoded literal secrets, or skipping verification for availability.

## 10. HTTP signing contract must stay invariant during rollback

Illustrative example `HMAC-ROLLBACK-V1`:

```http
POST /v1/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_43_CHARS>

{"amount":100000,"currency":"VND"}
```

This is a **request fixture**; the signature is a placeholder and timestamp/nonce must never be reused in production.

### Illustrative canonical request

```text
POST
api.example.test
/v1/payments
orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-key-id:merchant-a-k1
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY_BYTES>
```

Lines use LF `\n`, with no trailing LF. Signing:

```text
bytesToSign =
    UTF8("HMAC-SHA256/HMAC-ROLLBACK-V1\n" + canonicalRequest)

rawTag =
    HMAC-SHA256(secretOfExactlySelectedKeyId, bytesToSign)

X-Signature =
    "v1=" + Base64URLNoPadding(rawTag)
```

**Never silently alter algorithm/version on rollback**. Full 32-byte HMAC-SHA256 signature → 43 unpadded Base64URL chars. Verifier compares **raw bytes** using `MessageDigest.isEqual`.

### Rollback does not make key ID a “decorative header”

When clients switch `k1→k2` or back, `X-Key-Id` must remain in the signing input. A fresh HMAC is computed using the **secret matching that exact key ID**. Never keep the `k2` tag and merely edit `X-Key-Id` to `k1`. Never try K1 when a caller declares `k2` and the K2 signature fails.

### Proxy/gateway guarantees

- Method, original target/authority, query, covered headers, and raw body must be interpreted under the same contract by client, gateway, and verifier.
- Reject duplicate `X-Key-Id`/`X-Nonce`/`X-Timestamp`/`X-Signature`/`Idempotency-Key` headers before proxies coalesce them.
- Gateways must strip/overwrite forwarded principal/tenant headers claimed by Internet callers.
- Designate **one authoritative nonce claim point** so gateway and backend do not claim the same nonce twice.
- Never use a K1 rollback to omit signed body/query fields or disable HTTP adapter validation when a proxy release misbehaves.
- Test HTTP/1.1↔HTTP/2/redirects/content encoding/JSON reserialization with golden byte vectors.

## 11. Replay and idempotency when the signer switches back and forth between K1 and K2

Suppose the first POST was:

```text
Operation: pay-order-42
Attempt 1: K2, nonce=N2a, timestamp=T2a
Outcome: payment P42 committed, HTTP response lost.
```

After signer rollback:

```text
Attempt 2:
  keyId = K1
  nonce = N1b (NEW)
  timestamp = T1b (NEW)
  signature = HMAC(K1, new canonical request)
  Idempotency-Key = pay-order-42 (UNCHANGED)
  business body = identical to Attempt 1
```

### Two stores with distinct responsibilities

| Store | Suggested key | Goal | Rollback impact |
| --- | --- | --- | --- |
| Replay database | `(stableCredentialIdentity, nonce)` per signing contract | Block **the same attempt** from replaying inside the timestamp window. | Do not delete K1/K2 records on signer switch; preserve TTL `T+P+margin`. |
| Idempotency store | `(authenticatedPrincipal, tenant, operation, Idempotency-Key)` | Prevent **the same business intent** from producing duplicate side effects. | Do not key by `keyId` K1/K2 if both map to the same principal; preserve records across rotation/rollback. |
| Credential registry | `keyId → secretRef, principal, status, epoch` | Decide which secrets may authenticate. | Update with CAS and policy; `REVOKED` is never restored. |

Retrying the **verbatim `k2` request** with the same nonce is still rejected by the replay store even while K2 is `VERIFY_ONLY`. Retrying with a fresh nonce while preserving the old idempotency key passes HMAC/replay and returns the prior P42 result from business idempotency.

### TTL must not reset on rotation

For signed timestamp `T`, past window `P`, and future window `F`:

\[
N-P\le T\le N+F
\]

The request remains fresh while:

\[
T-F\le N\le T+P
\]

The replay record must persist at least until `T+P+margin`, **not** merely 300 seconds from the earliest claim. Rolling back keys must never shorten TTLs protecting previously signed requests.

### Authorization remains independent

K1 and K2 may both map to `merchant-A`, yet the principal's **permissions** on payments/tenants are checked separately—especially after a role/scope change. Rolling back a signer **must not** roll back the permissions database or restore old privileges. A request with a valid tag can still receive `403`.

## 12. Operational runbook for rotation rollback

### Phase A — Detection and triage

1. Compare `hmac_invalid_signature`, `unknown_key_id`, `stale_timestamp`, `nonce_replay`, `forbidden`, and `vault_read_failure` by key ID/region/client version without logging secrets.
2. Use golden fixtures to determine whether canonical bytes diverge or K2/registry caches are missing.
3. Scope impacted customers: only the new `k2` cohort, everyone, or only via a specific gateway release?
4. Check for signs of exfiltration/compromise; if present, **do not revert to K1** if K1 is suspect.
5. Freeze automation that might concurrently continue rotating/revoking; **never** freeze emergency revocation or incident response.

### Phase B — Decision and approval

1. Prefer fixing/rolling back binaries or gateway config if **no credential change is required**.
2. Choose K2→K1 signer rollback only if K1 is still `VERIFY_ONLY`, uncompromised, within deadline, and policy-compliant.
3. Specify `requestedVerifyOnlySecondsForK2` within approved bounds.
4. Obtain security/operations approvals, recording operation ID and expected epoch.
5. Lock in the plan to return to K2 or roll forward to K3 once the root cause is resolved.

### Phase C — Execution

1. Control plane reads the authoritative snapshot and executes CAS transition `epoch E → E+1`.
2. Update K1 to `ACTIVE` and K2 to `VERIFY_ONLY` **in one transaction/snapshot**.
3. Write audit/outbox in the same commit, distribute the new epoch, and enforce fencing/acks per policy.
4. Do not route traffic to verifiers lacking trust/secret readiness.
5. Client SDK updates **preferred signing key**, generates fresh timestamp/nonce, and re-signs the full canonical request.
6. Keep replay/idempotency records intact, never re-enable `REVOKED` keys, and never relax authz.

### Phase D — Verification and monitoring

1. Run a canary from clients using the restored K1 and verify in-flight K2 requests remain accepted until deadline.
2. Confirm HMAC mismatches drop **for the targeted root cause**, not because of a bypass hiding 401s.
3. Confirm duplicate nonces still reject and stale timestamps still fail.
4. Confirm business transaction counts/idempotency behave normally without spikes.
5. Verify pods/regions converge on the expected epoch with no policy-violating caches.
6. Verify old revoked/compromised credentials **remain rejected** in negative probes.
7. Set a rollback expiration deadline and track moving back to K2/K3; never leave K1 indefinitely.

### Phase E — Post-incident review

- Write postmortem: root cause, first bad deploy, impacted clients/regions, rollback decision, key exposure assessment.
- Add multi-language golden vectors, gateway transform tests, and registry cache/epoch tests.
- Purge any accidentally logged secrets/tokens per incident process, rotating them if exposed.
- Update runbooks, alerts, and automation guards; **never** relax policies merely to silence alerts.
- Plan final retirement/revocation/purge of K1 per its credential lifecycle once rollback is no longer needed.

## 13. Especially dangerous bugs and anti-patterns

| Anti-pattern | Why it is wrong | Remediation |
| --- | --- | --- |
| Re-enabling `REVOKED` K1 to stop `k2` errors. | Lets an attacker holding K1 forge requests. | Roll forward to K3 or roll back software without K1. |
| Restoring KV version 1 into K2's path. | Causes `keyId` to point to mismatched material; loses provenance. | Immutable key ID/`secretRef`; issue separate credential. |
| Declaring “rollback succeeded” on DB commit before pods sync. | Serving nodes may hold stale/divergent epochs. | Acknowledgements/fencing/coverage SLAs. |
| Returning API success when admin request times out post-CAS. | Ambiguous commit state. | OperationId, status queries, idempotent reconciliation. |
| Setting both K1/K2 `ACTIVE` for all clients indefinitely. | Eliminates signing preference and retirement control. | One ACTIVE per group, bounded `VERIFY_ONLY`. |
| Retrying with old signature while changing `keyId`. | HMAC mismatch; caller did not prove possession of new key. | Re-sign the full request with the exact secret. |
| On HMAC failure, trying K1, K2, KV versions until one works. | Creates downgrade/credential confusion, breaks revocation. | `keyId` → single key and version per policy. |
| Changing canonicalization to omit path/body/nonce. | Signature no longer binds resource and anti-replay. | Fix parser/gateway; preserve security invariants. |
| Wiping the nonce store “so clients can retry”. | Exact replays of old requests become accepted. | Fresh nonce/tag; idempotency for business intent. |
| Using `keyId` as the entire idempotency namespace. | Signer rollback can duplicate payments. | Stable principal/tenant/operation scope. |
| Confusing `401` with `403`. | Swapping keys never fixes missing permissions. | Observe distinct authn/authz decisions. |
| Reading principal from caller-sent `X-Authenticated-User`. | Bypasses authorization when proxy trust boundaries fail. | Gateway strips/overwrites; secure internal identity. |
| Granting Vault wildcard root policy to restore K1. | Expands secret blast radius. | Least privilege, explicit secret references. |
| Keeping `verify-only` indefinitely after rollback. | Old key remains abusable. | Set `verify-until`, metrics, retire/revoke. |
| Decrementing epoch during backup restore. | Old config overwrites new state/deny rules. | Monotonic epochs, revocation ledger, recovery checks. |
| Failing open when control plane/cache/Vault is down. | Attackers can use invalid keys. | Fail closed, bounded cache, recovery plan. |

---

## 14. Java 17+: simulating rotation rollback with a versioned registry and HMAC

The example below runs **offline using only JDK 17+**, requiring no PostgreSQL, Vault, Redis, or HTTP server. It illustrates logic to test **before** replacing with a distributed control plane:

- A registry snapshot holds `rotationEpoch`, `preferredSigningKeyId`, and a credentials map.
- `cutover(k1,k2)` moves `k1` `ACTIVE → VERIFY_ONLY` and `k2` `PREPARED → ACTIVE`, setting a deadline on `k1`.
- `rollback(k2,k1)` executes only if `k1` is still `VERIFY_ONLY`, before deadline, **not compromised**, same principal, full approval, and matching expected epoch.
- `revoke(k1)` moves `k1` to terminal `REVOKED`. Rollback after revocation **is forbidden**.
- All registry updates use `AtomicReference.compareAndSet`; only **one** racing update on the same epoch succeeds in this JVM demo.
- The verifier selects the **exact `secretRef`** of the validated key ID, checking HMAC-SHA256, freshness, replay nonce, and separate authorization.
- Key ID and `Idempotency-Key` are inside the canonical HMAC input; business retries keep `Idempotency-Key` while using a fresh nonce.
- Fake Vault and fake replay store can fail to demonstrate fail-closed behavior.

### 14.1. Scope limits and assurance boundaries

**This is an in-memory model with no real HTTP ingress and no distributed consistency.** Assumptions:

1. `Snapshot` resembles a committed authoritative record, without a real DB, replication, network partitions, or multi-region fencing.
2. `FakeVault` holds public fixture bytes; real clients do not read the verifier's internal Vault.
3. `LocalReplayStore` is atomic only in one JVM; production requires a shared atomic store with TTL/durability.
4. `clock` in tests is fixed UTC; production must synchronize clocks and bound skew.
5. Admin rights in `Approval` are data **already verified at the admin trust boundary**, never a raw client-supplied boolean.
6. Checking the epoch before and after HMAC **reduces** stale acceptance, without providing linearizable revoke/admission guarantees in a distributed deployment.
7. Method/authority/path/query/`Content-Type` are fixed to focus on rotation; a production HTTP adapter must check actual received requests and reject duplicate security headers.

### 14.2. Program `HmacRotationRollbackDemo.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRotationRollbackDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300L;
    private static final long FUTURE = 300L;
    private static final long NONCE_MARGIN = 60L;
    private static final String PREFIX =
            "HMAC-SHA256/HMAC-ROLLBACK-V1\n";
    private static final String SIGNED_NAMES =
            "content-type;idempotency-key;x-key-id;"
            + "x-nonce;x-timestamp";

    private HmacRotationRollbackDemo() {}

    enum State { PREPARED, ACTIVE, VERIFY_ONLY, REVOKED }

    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED,
        STALE, REPLAY, FORBIDDEN, UNAVAILABLE
    }

    record Credential(
            String keyId,
            String principal,
            String secretRef,
            State state,
            boolean compromised,
            long verifyUntil) {
        Credential {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(principal);
            Objects.requireNonNull(secretRef);
            Objects.requireNonNull(state);
        }

        Credential with(
                State newState,
                boolean newCompromised,
                long newVerifyUntil) {
            return new Credential(keyId, principal, secretRef,
                    newState, newCompromised, newVerifyUntil);
        }
    }

    record Snapshot(
            long epoch, String preferredKeyId,
            Map<String, Credential> credentials) {
        Snapshot {
            Objects.requireNonNull(preferredKeyId);
            credentials = Map.copyOf(credentials);
            if (epoch <= 0) {
                throw new IllegalArgumentException("Bad epoch");
            }
        }
    }

    // Approval is already verified at the admin trust boundary.
    // Never trust a raw boolean from a client HTTP request.
    record Approval(
            boolean operatorAuthorized,
            boolean securityApproved,
            boolean noKnownCompromise,
            long validUntilEpochSeconds) {
        boolean validAt(long now) {
            return operatorAuthorized && securityApproved
                    && noKnownCompromise
                    && now <= validUntilEpochSeconds;
        }
    }

    static final class Controller {
        private final AtomicReference<Snapshot> current;
        volatile boolean unavailable;

        Controller(Snapshot initial) {
            this.current = new AtomicReference<>(
                    Objects.requireNonNull(initial));
        }

        Snapshot view() {
            if (unavailable) {
                throw new IllegalStateException(
                        "Rotation registry unavailable");
            }
            return current.get();
        }

        private Snapshot update(
                long expectedEpoch,
                Function<Snapshot, Snapshot> transform) {
            Snapshot before = view();
            if (before.epoch() != expectedEpoch) {
                throw new IllegalStateException(
                        "Stale expected rotation epoch");
            }
            Snapshot after = transform.apply(before);
            if (after.epoch() != before.epoch() + 1) {
                throw new IllegalStateException(
                        "Rotation epoch must increase by one");
            }
            if (!current.compareAndSet(before, after)) {
                throw new IllegalStateException(
                        "Concurrent rotation update");
            }
            return after;
        }

        Snapshot cutover(
                String oldKey, String newKey,
                long expectedEpoch,
                long now, long oldKeyOverlapSeconds) {
            return update(expectedEpoch, before -> {
                if (oldKeyOverlapSeconds <= 0
                        || oldKeyOverlapSeconds > 3600
                        || !oldKey.equals(before.preferredKeyId())) {
                    throw new IllegalStateException(
                            "Invalid cutover policy");
                }
                Credential old = before.credentials().get(oldKey);
                Credential fresh = before.credentials().get(newKey);
                if (old == null || fresh == null
                        || old.state() != State.ACTIVE
                        || fresh.state() != State.PREPARED
                        || old.compromised()
                        || fresh.compromised()
                        || !old.principal().equals(fresh.principal())) {
                    throw new IllegalStateException(
                            "Keys not eligible for cutover");
                }
                long expiry = Math.addExact(
                        now, oldKeyOverlapSeconds);
                Map<String, Credential> next =
                        new HashMap<>(before.credentials());
                next.put(oldKey, old.with(
                        State.VERIFY_ONLY, false, expiry));
                next.put(newKey, fresh.with(
                        State.ACTIVE, false, Long.MAX_VALUE));
                return new Snapshot(
                        before.epoch() + 1, newKey, next);
            });
        }

        Snapshot rollback(
                String currentKey, String previousKey,
                long expectedEpoch,
                long now, long currentKeyOverlapSeconds,
                Approval approval) {
            return update(expectedEpoch, before -> {
                if (approval == null || !approval.validAt(now)
                        || currentKeyOverlapSeconds <= 0
                        || currentKeyOverlapSeconds > 3600
                        || !currentKey.equals(
                                before.preferredKeyId())) {
                    throw new IllegalStateException(
                            "Rollback approval/policy invalid");
                }

                Credential currentKeyRecord =
                        before.credentials().get(currentKey);
                Credential previousKeyRecord =
                        before.credentials().get(previousKey);
                if (currentKeyRecord == null
                        || previousKeyRecord == null
                        || currentKeyRecord.state() != State.ACTIVE
                        || previousKeyRecord.state()
                            != State.VERIFY_ONLY
                        || currentKeyRecord.compromised()
                        || previousKeyRecord.compromised()
                        || now > previousKeyRecord.verifyUntil()
                        || !currentKeyRecord.principal().equals(
                                previousKeyRecord.principal())) {
                    throw new IllegalStateException(
                            "Unsafe rotation rollback");
                }

                // Snapshot swap in one CAS; no REVOKED key can revive.
                long expiry = Math.addExact(
                        now, currentKeyOverlapSeconds);
                Map<String, Credential> next =
                        new HashMap<>(before.credentials());
                next.put(previousKey, previousKeyRecord.with(
                        State.ACTIVE, false, Long.MAX_VALUE));
                next.put(currentKey, currentKeyRecord.with(
                        State.VERIFY_ONLY, false, expiry));
                return new Snapshot(
                        before.epoch() + 1, previousKey, next);
            });
        }

        Snapshot revoke(
                String keyId, long expectedEpoch,
                boolean suspectedCompromised) {
            return update(expectedEpoch, before -> {
                Credential old = before.credentials().get(keyId);
                if (old == null || old.state() == State.REVOKED) {
                    throw new IllegalStateException(
                            "Unknown or already revoked");
                }
                Map<String, Credential> next =
                        new HashMap<>(before.credentials());
                next.put(keyId, old.with(State.REVOKED,
                        old.compromised() || suspectedCompromised,
                        0L));

                String preferred = before.preferredKeyId()
                        .equals(keyId)
                        ? "" : before.preferredKeyId();

                return new Snapshot(
                        before.epoch() + 1, preferred, next);
            });
        }
    }

    record SecretRecord(String credentialKeyId, byte[] bytes) {
        SecretRecord {
            Objects.requireNonNull(credentialKeyId);
            Objects.requireNonNull(bytes);
            bytes = bytes.clone();
        }
        @Override public byte[] bytes() {
            return bytes.clone();
        }
    }

    static final class FakeVault {
        private final ConcurrentHashMap<String, SecretRecord> records =
                new ConcurrentHashMap<>();
        volatile boolean unavailable;

        void put(String trustedSecretRef, SecretRecord secret) {
            records.put(trustedSecretRef, secret);
        }

        SecretRecord read(String trustedSecretRef) {
            if (unavailable) {
                throw new IllegalStateException("Secret store unavailable");
            }
            return records.get(trustedSecretRef);
        }
    }

    interface ReplayStore {
        boolean claim(String scopedKey, long expiry, long now);
    }

    // Local-only demo. Production must use shared atomic replay store.
    static final class LocalReplayStore implements ReplayStore {
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(String scopedKey, long expiry, long now) {
            if (expiry <= now) {
                throw new IllegalStateException("Bad nonce expiry");
            }
            AtomicBoolean claimed = new AtomicBoolean(false);
            used.compute(scopedKey, (ignored, previousExpiry) -> {
                if (previousExpiry == null || previousExpiry <= now) {
                    claimed.set(true);
                    return expiry;
                }
                return previousExpiry;
            });
            return claimed.get();
        }
    }

    record Request(
            String keyId, String timestamp, String nonce,
            String idempotencyKey, byte[] rawBody, String signature) {
        Request {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    private static void validate(Request request) {
        if (!request.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !request.timestamp().matches("[1-9][0-9]{9,10}")
                || !request.nonce().matches("[0-9a-f]{32}")
                || !request.idempotencyKey()
                    .matches("[A-Za-z0-9._-]{1,64}")
                || request.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException(
                    "Malformed signed request");
        }
    }

    // Endpoint fixture, not a general HTTP canonicalizer.
    private static String canonical(Request request)
            throws GeneralSecurityException {
        validate(request);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(request.rawBody());
        return String.join("\n",
                "POST",
                "api.example.test",
                "/v1/payments",
                "orderId=42",
                "content-type:application/json",
                "idempotency-key:" + request.idempotencyKey(),
                "x-key-id:" + request.keyId(),
                "x-nonce:" + request.nonce(),
                "x-timestamp:" + request.timestamp(),
                SIGNED_NAMES,
                HEX.formatHex(digest));
    }

    private static byte[] tag(Request request, byte[] key)
            throws GeneralSecurityException {
        if (key.length != 32) {
            throw new IllegalStateException("Invalid secret record length");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal((PREFIX + canonical(request))
                .getBytes(StandardCharsets.UTF_8));
    }

    private static String encodeTag(byte[] rawTag) {
        if (rawTag.length != 32) {
            throw new IllegalArgumentException("Invalid tag length");
        }
        return "v1=" + Base64.getUrlEncoder().withoutPadding()
                .encodeToString(rawTag);
    }

    private static byte[] decodeTag(String value) {
        if (!value.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Invalid signature grammar");
        }
        String encoded = value.substring(3);
        byte[] bytes = Base64.getUrlDecoder().decode(encoded);
        if (bytes.length != 32
                || !encoded.equals(Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(bytes))) {
            throw new IllegalArgumentException(
                    "Noncanonical signature");
        }
        return bytes;
    }

    // Client secret was already provisioned over a secure channel beforehand.
    static Request sign(
            String keyId, String timestamp, String nonce,
            String idempotencyKey, String json,
            byte[] clientSecret)
            throws GeneralSecurityException {
        Request unsigned = new Request(
                keyId, timestamp, nonce, idempotencyKey,
                json.getBytes(StandardCharsets.UTF_8), "");
        return new Request(
                keyId, timestamp, nonce, idempotencyKey,
                unsigned.rawBody(), encodeTag(tag(unsigned, clientSecret)));
    }

    static Decision verify(
            Request request,
            Controller controller, FakeVault vault,
            ReplayStore replay, Clock clock,
            boolean authorized) {
        try {
            validate(request);
            byte[] supplied = decodeTag(request.signature());
            long now = clock.instant().getEpochSecond();
            Snapshot first = controller.view();

            Credential record =
                    first.credentials().get(request.keyId());
            if (record == null
                    || record.compromised()
                    || (record.state() != State.ACTIVE
                        && record.state() != State.VERIFY_ONLY)
                    || (record.state() == State.VERIFY_ONLY
                        && now > record.verifyUntil())) {
                return Decision.UNAUTHENTICATED;
            }

            SecretRecord secret = vault.read(record.secretRef());
            if (secret == null
                    || !secret.credentialKeyId().equals(record.keyId())) {
                return Decision.UNAVAILABLE;
            }
            byte[] keyCopy = secret.bytes();
            byte[] expected;
            try {
                expected = tag(request, keyCopy);
            } finally {
                // Best effort: JVM/JCA may have other copies.
                Arrays.fill(keyCopy, (byte) 0);
            }

            if (!MessageDigest.isEqual(expected, supplied)) {
                return Decision.UNAUTHENTICATED;
            }

            long t = Long.parseLong(request.timestamp());
            if (t < now - PAST || t > now + FUTURE) {
                return Decision.STALE;
            }

            // Demonstration only: fail closed on any epoch change.
            // Real distributed admission/revoke needs authoritative fencing.
            Snapshot latest = controller.view();
            if (latest.epoch() != first.epoch()) {
                return Decision.UNAVAILABLE;
            }

            long expiry = t + PAST + NONCE_MARGIN;
            String replayKey = record.keyId() + ":" + request.nonce();
            if (!replay.claim(replayKey, expiry, now)) {
                return Decision.REPLAY;
            }
            if (!authorized) {
                return Decision.FORBIDDEN;
            }
            return Decision.ACCEPT;
        } catch (IllegalArgumentException malformed) {
            return Decision.MALFORMED;
        } catch (GeneralSecurityException crypto) {
            return Decision.UNAVAILABLE;
        } catch (RuntimeException infrastructure) {
            return Decision.UNAVAILABLE;
        }
    }

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }

    private static void expect(Decision actual, Decision wanted) {
        check(actual == wanted,
                "Expected " + wanted + ", got " + actual);
    }

    private static Controller freshController(
            String ref1, String ref2) {
        Credential k1 = new Credential(
                "merchant-a-k1", "merchant-A",
                ref1, State.ACTIVE, false, Long.MAX_VALUE);
        Credential k2 = new Credential(
                "merchant-a-k2", "merchant-A",
                ref2, State.PREPARED, false, 0L);
        return new Controller(new Snapshot(
                1, k1.keyId(),
                Map.of(k1.keyId(), k1, k2.keyId(), k2)));
    }

    private static void mustReject(Runnable action, String reason) {
        try {
            action.run();
        } catch (IllegalStateException denied) {
            return;
        }
        throw new AssertionError(reason);
    }

    public static void main(String[] args) throws Exception {
        // PUBLIC TEST KEYS ONLY. Never provision these to clients.
        byte[] k1 = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] k2 = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");
        String ref1 =
                "services/test/payments/hmac/merchant-a-k1";
        String ref2 =
                "services/test/payments/hmac/merchant-a-k2";

        FakeVault vault = new FakeVault();
        vault.put(ref1, new SecretRecord("merchant-a-k1", k1));
        vault.put(ref2, new SecretRecord("merchant-a-k2", k2));

        Controller control = freshController(ref1, ref2);
        long t = 1767225600L;
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(t), ZoneOffset.UTC);
        Approval approved = new Approval(
                true, true, true, t + 1200L);
        String json =
                "{\"amount\":100000,\"currency\":\"VND\"}";
        String idemKey = "pay-order-42";

        Request firstK1 = sign(
                "merchant-a-k1", "1767225600",
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                idemKey, json, k1);
        Request preparedK2 = sign(
                "merchant-a-k2", "1767225600",
                "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                idemKey, json, k2);
        LocalReplayStore sharedReplay = new LocalReplayStore();

        expect(verify(firstK1, control, vault, sharedReplay,
                fixed, true), Decision.ACCEPT);
        expect(verify(firstK1, control, vault, sharedReplay,
                fixed, true), Decision.REPLAY);
        expect(verify(preparedK2, control, vault,
                sharedReplay, fixed, true),
                Decision.UNAUTHENTICATED);

        // Controlled cutover k1 ACTIVE -> VERIFY_ONLY, k2 ACTIVE.
        Snapshot afterCutover = control.cutover(
                "merchant-a-k1", "merchant-a-k2",
                1, t, 900);
        check(afterCutover.epoch() == 2
                && afterCutover.preferredKeyId()
                    .equals("merchant-a-k2"),
                "Cutover policy wrong");

        Request inFlightK1 = sign(
                "merchant-a-k1", "1767225600",
                "cccccccccccccccccccccccccccccccc",
                idemKey, json, k1);
        Request newK2 = sign(
                "merchant-a-k2", "1767225600",
                "dddddddddddddddddddddddddddddddd",
                idemKey, json, k2);
        expect(verify(inFlightK1, control, vault,
                sharedReplay, fixed, true), Decision.ACCEPT);
        expect(verify(newK2, control, vault,
                sharedReplay, fixed, true), Decision.ACCEPT);

        // Rollback without security approval MUST be denied.
        Approval missingApproval = new Approval(
                true, false, true, t + 1200L);
        mustReject(() -> control.rollback(
                "merchant-a-k2", "merchant-a-k1",
                2, t + 60, 420, missingApproval),
                "Rollback without approval was allowed");
        check(control.view().epoch() == 2,
                "Rejected rollback mutated snapshot");

        // Approved rollback before K1 VERIFY_ONLY deadline.
        Snapshot rolledBack = control.rollback(
                "merchant-a-k2", "merchant-a-k1",
                2, t + 60, 420, approved);
        check(rolledBack.epoch() == 3
                && rolledBack.preferredKeyId()
                    .equals("merchant-a-k1"),
                "Rollback signing key wrong");
        check(rolledBack.credentials().get("merchant-a-k2")
                .state() == State.VERIFY_ONLY,
                "K2 should still verify in-flight requests");

        Clock afterRollback = Clock.fixed(
                Instant.ofEpochSecond(t + 60), ZoneOffset.UTC);
        Request newK1 = sign(
                "merchant-a-k1", "1767225660",
                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
                idemKey, json, k1);
        Request inFlightK2 = sign(
                "merchant-a-k2", "1767225660",
                "ffffffffffffffffffffffffffffffff",
                idemKey, json, k2);
        expect(verify(newK1, control, vault,
                sharedReplay, afterRollback, true), Decision.ACCEPT);
        expect(verify(inFlightK2, control, vault,
                sharedReplay, afterRollback, true), Decision.ACCEPT);

        // CAS: old epoch cannot overwrite rollback policy.
        mustReject(() -> control.rollback(
                "merchant-a-k2", "merchant-a-k1",
                2, t + 70, 300, approved),
                "Stale expected epoch was allowed");

        // K1 HMAC signed with wrong key K2 must not verify.
        Request wrongKey = sign(
                "merchant-a-k1", "1767225660",
                "11111111111111111111111111111111",
                idemKey, json, k2);
        expect(verify(wrongKey, control, vault,
                new LocalReplayStore(), afterRollback, true),
                Decision.UNAUTHENTICATED);

        // Properly signed but stale timestamp remains forbidden.
        Request stale = sign(
                "merchant-a-k1", "1767225359",
                "22222222222222222222222222222222",
                idemKey, json, k1);
        expect(verify(stale, control, vault,
                new LocalReplayStore(), afterRollback, true),
                Decision.STALE);

        // Authenticated request may still fail business authorization.
        expect(verify(newK1, control, vault,
                new LocalReplayStore(), afterRollback, false),
                Decision.FORBIDDEN);

        vault.unavailable = true;
        expect(verify(newK1, control, vault,
                new LocalReplayStore(), afterRollback, true),
                Decision.UNAVAILABLE);
        vault.unavailable = false;

        control.unavailable = true;
        expect(verify(newK1, control, vault,
                new LocalReplayStore(), afterRollback, true),
                Decision.UNAVAILABLE);
        control.unavailable = false;

        // Separate scenario: old key expires before rollback.
        Controller deadlineCase = freshController(ref1, ref2);
        deadlineCase.cutover("merchant-a-k1",
                "merchant-a-k2", 1, t, 900);
        mustReject(() -> deadlineCase.rollback(
                "merchant-a-k2", "merchant-a-k1",
                2, t + 901, 300,
                new Approval(true, true, true, t + 2000)),
                "Expired VERIFY_ONLY key was reactivated");

        // Separate scenario: revoked/compromised key NEVER revived.
        Controller incidentCase = freshController(ref1, ref2);
        incidentCase.cutover("merchant-a-k1",
                "merchant-a-k2", 1, t, 900);
        Snapshot afterRevoke = incidentCase.revoke(
                "merchant-a-k1", 2, true);
        check(afterRevoke.epoch() == 3
                && afterRevoke.credentials().get("merchant-a-k1")
                    .state() == State.REVOKED,
                "Compromised credential not revoked");
        mustReject(() -> incidentCase.rollback(
                "merchant-a-k2", "merchant-a-k1",
                3, t + 60, 300, approved),
                "Revoked credential was reactivated");
        expect(verify(inFlightK1, incidentCase, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAUTHENTICATED);
        expect(verify(newK2, incidentCase, vault,
                new LocalReplayStore(), fixed, true),
                Decision.ACCEPT);

        // Two admin rollback requests with the SAME epoch:
        // only one atomic CAS can succeed in this JVM.
        Controller racing = freshController(ref1, ref2);
        racing.cutover("merchant-a-k1",
                "merchant-a-k2", 1, t, 900);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<Boolean> task = () -> {
            ready.countDown();
            start.await();
            try {
                racing.rollback("merchant-a-k2",
                        "merchant-a-k1", 2, t + 60,
                        420, approved);
                return true;
            } catch (IllegalStateException conflict) {
                return false;
            }
        };
        try {
            Future<Boolean> left = pool.submit(task);
            Future<Boolean> right = pool.submit(task);
            check(ready.await(5, TimeUnit.SECONDS),
                    "Admin requests not ready");
            start.countDown();
            boolean a = left.get(5, TimeUnit.SECONDS);
            boolean b = right.get(5, TimeUnit.SECONDS);
            check(a != b, "Expected exactly one CAS winner");
            check(racing.view().epoch() == 3,
                    "Concurrent rollback epoch wrong");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }

        System.out.println(
                "PASS: HMAC rotation rollback, revoke and CAS");
    }
}
```

Save with the exact filename `HmacRotationRollbackDemo.java` and run with **JDK 17+**:

```bash
javac HmacRotationRollbackDemo.java
java HmacRotationRollbackDemo
```

Expected output if actually compiled and run successfully:

```text
PASS: HMAC rotation rollback, revoke and CAS
```

**Do not claim** this code has run in a production system. STEP 4 requires only writing and reviewing the lesson. Before real deployment, add database transactions, durable operations, cache invalidation, TLS/HTTP ingress, SIEM/auditing, Vault workload auth, distributed admission fencing, and integration tests.

### 14.3. Reading the critical assertions

**While K2 is `PREPARED`:** Even when K2 has the right secret and the client computes a valid HMAC, the verifier still rejects because credential policy **has not activated** it yet.

**After cutover:** K1 stays `VERIFY_ONLY` for a brief window; valid in-flight K1 requests verify. K2 is the preferred signer.

**On approved rollback:** K1 can become `ACTIVE` again **because it was never `REVOKED` and not compromised**; K2 transitions to bounded `VERIFY_ONLY`. Replaying an old request with the same nonce is still rejected by the replay store.

**When lacking approval or past deadline:** `rollback` throws an error and the snapshot stays unchanged. Never auto-extend the deadline to suit client requests.

**When K1 is revoked due to an incident:** After rollback, old requests still carry mathematically valid HMAC tags, yet `REVOKED` state makes the verifier reject them. There is no method to restore K1 from `REVOKED`.

**When two operators race:** One CAS succeeds, while the other fails due to stale epoch. On a distributed database, equivalent isolation/linearizability at the authoritative store is required; single-JVM `AtomicReference` is insufficient.

## 15. Testing rollover/rollback across gateways and multiple instances

### 15.1. Layers that must stay compatible

```mermaid
flowchart LR
    C["Client SDK\nsign k1/k2"] --> G["Gateway / LB"]
    G --> V1["Verifier region A\nrotation epoch E"]
    G --> V2["Verifier region B\nrotation epoch E"]
    V1 --> CP["Authoritative registry\nrevocation + epoch"]
    V2 --> CP
    V1 --> R["Shared atomic replay store"]
    V2 --> R
    V1 --> B["Authorization + business"]
    V2 --> B
    B --> I["Idempotency store"]
```

A compatible rollout must ensure:

- Secret K2 is properly provisioned before clients begin signing with K2.
- The gateway does not mutate `X-Key-Id`, `X-Nonce`, `X-Timestamp`, `Idempotency-Key`, or signed URI/body inputs.
- The verifier picks the secret by key ID **in the trusted registry**, not from a client-specified path.
- Cross-region caches reflect sufficiently fresh epoch/revocation state.
- `VERIFY_ONLY` deadlines of K1/K2 are not interpreted inconsistently across nodes due to clock skew.
- After rollback, prior idempotency records are not lost merely because the credential changed.
- No direct path reaches the business service bypassing authentication/replay.

### 15.2. Shadow validation model

Before cutover, clients may test/canary K2 against an endpoint producing zero side effects, or verifiers may run **shadow verification** on controlled fixtures. Never trigger “shadow business execution” that creates duplicate payments merely to measure signer compatibility.

If testing K2 while `PREPARED`, use a strictly scoped canary flow rather than quietly letting production verifiers accept all `PREPARED` keys.

### 15.3. Priority fault injections

1. A new gateway release drops a signed header, but only over HTTP/2.
2. Region B verifier has not loaded K2 when the client switches active key.
3. Region A updates to epoch 43 while region B stays at epoch 42 due to a partition.
4. K1 is `REVOKED` while an operator executes a rollback with a stale expected epoch.
5. Vault/secret manager becomes unavailable right when signer rollback is needed.
6. Nonce store loses its ACK after claim; the request retries with the same nonce.
7. Business commits a payment, then the HTTP response drops just as the client switches K2→K1.
8. Restoring an old backup reverts the registry to K1 `ACTIVE`.
9. Old verify-only deadline expires while queues still hold `k1` requests.
10. Client SDK auto-redirects to a different authority while still carrying the K1 signature.

**Expected behavior:** never fail open, never resurrect revoked keys, never weaken canonical signed fields, and never create duplicate side effects; when safety conditions cannot be verified, reject or shed traffic per runbook.

## 16. 65-scenario rotation rollback test matrix

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | K1 `ACTIVE`, valid HMAC, fresh nonce. | Authenticates and proceeds to authorization. |
| 2 | K2 `PREPARED`, valid tag under K2. | Reject because not yet activated. |
| 3 | Provision K2 with new random secret, distinct from K1. | No material reuse; dedicated registry path. |
| 4 | Cut over K1→K2 with matching expected epoch. | K1 `VERIFY_ONLY`, K2 `ACTIVE`, epoch increments. |
| 5 | Cut over with stale expected epoch. | CAS conflict; snapshot unchanged. |
| 6 | In-flight K1 request during overlap, valid HMAC. | Verified up to deadline; freshness/replay still enforced. |
| 7 | Fresh K2 request right after cutover. | Verified with K2; assigns the same exact principal. |
| 8 | K1 in `VERIFY_ONLY`, client continues signing new requests long-term. | Client policy/canary flags signing-preference violation. |
| 9 | Approved K2→K1 rollback before deadline, K1 safe. | Atomically transitions K1 `ACTIVE` and K2 `VERIFY_ONLY`. |
| 10 | Rollback without security approval. | Reject; snapshot preserved. |
| 11 | Operator lacks rollback permission. | Reject admin authorization. |
| 12 | Approval expired prior to rollback execution. | Reject; never infer approval from old logs. |
| 13 | K1 past `VERIFY_ONLY` deadline. | Reject normal rollback; consider K3. |
| 14 | K1 flagged compromised. | Reject rollback. |
| 15 | K1 `REVOKED` due to incident. | Must never be restored to `ACTIVE`/`VERIFY_ONLY`. |
| 16 | K1 `REVOKED` while Vault still holds K1 bytes. | Verifier rejects per registry state. |
| 17 | K1 `REVOKED` while cache still holds K1. | Revocation/fencing blocks new admission. |
| 18 | K1 `REVOKED`, operator restores `ACTIVE` registry backup. | Revocation ledger/monotonic epoch detects invalid rollback. |
| 19 | K1 and K2 belong to different principal/tenant scopes. | Reject cross-identity rollback. |
| 20 | K1 `secretRef` missing or mismatched with key ID. | Reject/fail closed; never probe other keys. |
| 21 | Vault KV version differs from HMAC `keyId` suffix. | Never confuse KV history with credential version. |
| 22 | Restore older K1 KV version to sign in place of K2. | Reject process; never overwrite K2 material. |
| 23 | K1 `COMPROMISED`, K2 also unusable. | Never fail-open; roll forward to K3 or pause. |
| 24 | K2 fails due to gateway query rewrite. | Prefer gateway/config rollback; do not alter key policy. |
| 25 | Client changes `X-Key-Id` K2→K1 keeping old tag. | HMAC mismatch. |
| 26 | Client signs with K1 while declaring `keyId=K2`. | HMAC mismatch; never fall back to K1. |
| 27 | `keyId` properly signed and canonical holds body digest. | Changing `keyId`/body alters the tag. |
| 28 | Base64URL signature missing/wrong padding, length != 43 chars. | Reject signature grammar. |
| 29 | Timestamp in milliseconds instead of epoch seconds. | Reject malformed/freshness. |
| 30 | Stale timestamp while K1 signature is still valid. | Reject freshness. |
| 31 | Replay verbatim request even while K2 is `VERIFY_ONLY`. | Replay store rejects. |
| 32 | Fresh nonce and fresh HMAC after rollback. | Replay check passes if all other checks pass. |
| 33 | Replay store cleared during rollback. | Test exposes replay vulnerability; block deployment. |
| 34 | Replay TTL computed as `now+P` for early-arriving request. | Test catches expiry before `T+P+margin`. |
| 35 | Both gateway and service claim the same nonce. | Test catches double-claim; designate one authority. |
| 36 | Two API pods use local nonce maps. | Concurrency test catches cross-pod double-accept. |
| 37 | POST retry with K1 post-rollback, new nonce, old `Idempotency-Key`. | Idempotency returns old result; no P2 created. |
| 38 | Idempotency store keyed by `keyId` K1/K2. | Test catches duplicate business execution; switch to stable identity scope. |
| 39 | Retry with same `Idempotency-Key` but different amount. | Fingerprint conflict; no side effect created. |
| 40 | K1 HMAC passes, principal lacks permission on tenant B. | Authorization 403; no bypass. |
| 41 | Gateway allows Internet caller to set `X-Authenticated-Principal`. | Reject/strip untrusted identity header. |
| 42 | Duplicate `X-Key-Id` or `X-Nonce` headers differing in case. | Reject at ingress prior to merging. |
| 43 | Proxy alters path/query/body after signing. | Reject HMAC or verify at exact boundary. |
| 44 | HTTP/1.1 translated to HTTP/2, field names lowercased. | Canonical semantics and signed bytes remain identical. |
| 45 | Client redirects to different host carrying same signature. | Never forward to untrusted target; check authority and re-sign if valid. |
| 46 | K1/K2 secret caches in two regions hold different revisions. | Stale nodes isolated/fail-closed per policy. |
| 47 | Registry unavailable at verification time. | Fail closed; never trust unknown cached state. |
| 48 | Vault unavailable before secret loaded. | Fail closed; never use hardcoded fallback. |
| 49 | Cache entry still valid, but fresh revocation event arrives. | Revocation/deny epoch overrides cache TTL. |
| 50 | Two concurrent admin rollbacks with same expected epoch. | Exactly one CAS winner; zero lost updates. |
| 51 | K1 revocation races with K1 rollback. | `REVOKED` is not overwritten; transactional/epoch conflict. |
| 52 | Rotation automation keeps cutting over during rollback. | Controlled freeze/epoch conflict; no blind overwrite. |
| 53 | Admin rollback API times out after commit. | Query operation ID; never issue blind undo. |
| 54 | Outbox publish after commit lost/stuck. | Alert/retry; serving policy must never fail open. |
| 55 | Verifiers report differing acknowledged epochs. | Do not report rollback effective until coverage guarantee met. |
| 56 | Rollback sets key state `VERIFY_ONLY` with no expiry. | Policy rejects; require bounded deadline. |
| 57 | In-flight K2 requests after K1 rollback. | K2 `VERIFY_ONLY` within approved window. |
| 58 | Protocol rollback to older version omitting signed nonce/body. | Never downgrade; roll back other software or issue K3. |
| 59 | Java signer and gateway golden bytes diverge. | Fix canonicalizer/transport; never relax covered fields. |
| 60 | Client telemetry emits raw secret into incident logs. | Security test/incident process detects and revokes. |
| 61 | K1 emergency-revoked while customers have not migrated. | Deny K1 per incident SLA; never keep overlap for convenience. |
| 62 | K1 already `PURGED`, rollback to K1 requested. | Reject; provision new credential K3. |
| 63 | Rollback restores previously revoked business permissions. | Test fails: authorization policy is independent. |
| 64 | Backup restore loses K2 idempotency records. | Recovery/reconciliation; do not create new business effects. |
| 65 | Post-rollback, postmortem and safe cutover to K3. | New key IDs/epochs, golden checks, safe K1/K2 retirement. |

### Measurable assertions required

- For any given **expected epoch**, only **one** valid policy mutation commits.
- `REVOKED` and compromised credentials never return to `ACTIVE` via rollback.
- Every verifier on the serving path reaches the target revision/epoch within the committed SLA.
- K1/K2 tags are always verified with the **exact secret of the signed key ID**.
- Nonces from prior requests remain blocked both before and after rollback.
- Business idempotency stays intact when the same principal's key ID changes.
- Zero payments/events emit when HMAC, replay, authorization, or idempotency fails.
- Whenever registry/Vault/replay store cannot make a safe decision, the endpoint executes zero business actions.
- Logs/audits record operation ID/epoch/decision without containing secrets or full HMAC key material.

## 17. Monitoring and alerting during rotation rollback

| Metric / event | Question answered |
| --- | --- |
| `hmac_verify_success_total{key_class}` | Are K1/K2 accepted by verifiers according to rollout state? |
| `hmac_invalid_signature_total` | Are canonical bytes/secrets mismatching? |
| `unknown_key_id_total` | Have some verifiers not provisioned K2 or are clients using wrong IDs? |
| `credential_state_rejected_total` | Are clients still sending `PREPARED`/`REVOKED` keys? |
| `rotation_epoch_lag_seconds` | Are any regions/pods lagging behind the new snapshot? |
| `rotation_policy_cas_conflict_total` | Are automation/operators racing on state updates? |
| `verify_only_deadline_seconds` | Is the rollback/overlap window nearing expiration? |
| `credential_revoke_propagation_lag_seconds` | Is stale acceptance occurring after revocation? |
| `vault_key_load_error_total` | Are key refs/ACLs/caches healthy? |
| `nonce_replay_rejected_total` | Does replay protection still work post-rollback? |
| `idempotency_replayed_total` | Are POST retries returning prior business outcomes? |
| `payment_duplicate_prevented_total` | Did idempotency block duplicate side effects? |
| `authorization_forbidden_total` | Are 403s being misdiagnosed as HMAC mismatches? |
| `proxy_signature_mismatch_total` | Did a gateway release alter signed components? |

**Never place raw key material, signed bodies, or HMAC secrets into metric labels/logs.** Mask/group key IDs per privacy policy; avoid high-cardinality labels and enumeration vectors.

### HTTP error classification

| Error group | Internal | Suggested HTTP response |
| --- | --- | --- |
| Malformed auth fields/grammar | `malformed_signature` | 400 or 4xx per contract. |
| Unknown/revoked key, HMAC mismatch | `unauthenticated` | 401 per authentication scheme. |
| Expired timestamp / nonce replay | `stale/replay` | Auth/replay error per policy, zero side effects. |
| Key/control plane unavailable | `verification_unavailable` | 503, **fail closed**. |
| Valid signed request lacking permission | `forbidden` | 403. |
| Same idempotency key, different business fingerprint | `idempotency_conflict` | 409 per policy. |
| Admin rollback CAS conflict | `rotation_epoch_conflict` | 409 or 412. |
| Insufficient rollback approval, compromised key | `unsafe_rollback_denied` | 403/409 depending on admin API; policy unchanged. |

Never conclude “rotation rollback is needed” solely from a `401` spike. Signature errors can stem from canonicalization, clock skew, wrong environment/credential, proxy transformations, or unfinished registry rollout. Each category requires its own fix.

## 18. Hands-on exercises

### Exercise A — Deciding between rollback and roll-forward

A `k1→k2` rollout sees 20% of `k2` requests fail because the new SDK normalizes query parameters improperly; `k1` still has 10 minutes left in `VERIFY_ONLY` with no signs of key exposure.

Design both options: rolling back the **SDK/gateway** while keeping `k2` vs. rolling back the **signer** to `k1`. Specify pros/cons, deadlines, risk approvals, epochs, acceptance of in-flight `k2`, and selection criteria.

**Passing criteria:** Do not change credential policy if software rollback suffices; never narrow covered fields; verify with canary/golden fixtures.

### Exercise B — K1 suspected exposed while k2 fails

K1 is `REVOKED` due to a secret leak, while `k2` hits Vault load failures in one region.

**Requirement:** Design recovery fixing the registry/Vault policy error or provisioning `k3` without re-enabling K1. Specify fail-closed behavior when no trusted secret is available.

**Passing criteria:** Zero paths from `REVOKED` to `ACTIVE`; never try old KV versions or fallback keys.

### Exercise C — PostgreSQL CAS

Using the schema in Section 8, simulate two admins concurrently submitting rollback with `expectedEpoch=42`.

**Requirement:** Transaction locks the policy row, checks key states, updates both credential rows, increments epoch, writes audit/outbox; if any update count != 1, rolls back the transaction.

**Passing criteria:** Exactly one commit; no half-transitioned K1/K2 snapshot.

### Exercise D — Multi-region revocation and stale caches

One region is on epoch 43 while another stays on epoch 42, right as K1 is `REVOKED` due to an incident.

**Requirement:** Describe admission fencing, routing isolation, and how rollback/revocation effectiveness is reported to operators.

**Passing criteria:** No serving path accepts revoked K1 beyond committed SLAs; if unable to guarantee, reject traffic.

### Exercise E — HMAC retry and idempotency post-rollback

Attempt 1 signed with K2 creates a payment, but the response is lost. Attempt 2 post-rollback signs with K1, a fresh timestamp/nonce, and the same `Idempotency-Key`.

**Requirement:** Assert valid HMAC per `keyId`, fresh nonce, unchanged principal, matching business fingerprint, and idempotency returning the original payment.

**Passing criteria:** No double payment; valid retry never confused with same-nonce replay.

### Exercise F — Gateway regression test

Send golden signed fixtures through the gateway over HTTP/1.1 and HTTP/2 before and after deployment rollback, testing duplicate security headers and normalized queries/bodies.

**Passing criteria:** Verifier and backend agree on method/URI/query/headers/body; never drop signing critical components just to pass.

### Exercise G — Writing a complete incident runbook

Author a runbook specifying `incidentId`, `expectedEpoch`, rollback approval, K1 compromise checklist, canary metrics, kill switch, timeout handling, planned re-cutover to K2/K3, and postmortem.

**Passing criteria:** A second operator can execute every step accurately and **knows exactly when to stop**, without reading hidden source code to guess.

## 19. Self-check questions

**Q1.** How do deployment rollback and signing-key rollback differ?

*Answer:* Deployment rollback swaps binaries/configs to fix bugs without necessarily reverting to an old secret. Signer rollback switches the credential used to sign new attempts, permitted only if the old key remains safe and allowed by policy.

**Q2.** When may K2→K1 rollback be considered?

*Answer:* When K1 is uncompromised/unrevoked, still `VERIFY_ONLY` within deadline, matches principal/scope, uses a safe signing contract, has approvals, and maintains epoch consistency/fencing.

**Q3.** Can a `REVOKED` K1 be reactivated because K2 is failing?

*Answer:* No. Revocation for compromise must be respected. Fix the software or issue a new K3; never resurrect K1.

**Q4.** Why must rollback never decrement `rotationEpoch`?

*Answer:* Monotonic epochs stop stale snapshots/backups from overwriting newer policies and help verifiers detect updates. Rollback is a **new transition**, not erasing history.

**Q5.** Why are `If-Match` or expected epochs needed?

*Answer:* To prevent two operators/automations from overwriting concurrent rotations, revocations, or rollbacks; atomic compare-and-set decides a clear transition winner.

**Q6.** Can a `VERIFY_ONLY` key remain accepted forever?

*Answer:* No. It has an overlap deadline. Once the deadline passes, reject even mathematically valid HMACs.

**Q7.** Why keep K2 `VERIFY_ONLY` after rolling the signer back to K1?

*Answer:* Requests already signed with K2 may still be in flight. Keeping a bounded verify window avoids false rejections without letting clients continue preferring K2 for new signatures.

**Q8.** Can Vault KV version history be probed to see which key verifies a request?

*Answer:* No. KV versions are not credential versions, and probing multiple secrets creates downgrade/revocation-bypass paths. Select the exact key via `keyId`/registry.

**Q9.** Does key rollback allow dropping nonce/timestamp/body from signing to fix mismatches?

*Answer:* No. Those fields protect against replay, tampering, and business-target substitution. Fix the canonicalizer/gateway per the signing contract.

**Q10.** Should a POST retry after rollback reuse the verbatim signature and nonce?

*Answer:* No if the prior attempt may have reached the server. Generate a new timestamp/nonce/signature while keeping `Idempotency-Key` and business intent stable.

**Q11.** Why not key the idempotency store solely by `keyId` K1/K2?

*Answer:* The same principal can sign with two credentials during rotation. Scoping by `keyId` creates two records and risks duplicating payments. Use stable principal/tenant/operation.

**Q12.** Does a valid HMAC with K1 after revocation mean the request is authenticated?

*Answer:* No. HMAC proves possession of K1 only; `REVOKED` credential state rejects authentication.

**Q13.** Does a Java verifier reading the registry twice stop all races with revocation?

*Answer:* No. Revocation can occur between the final read and business admission. Stronger guarantees require authoritative fencing/linearization or a designed drain policy.

**Q14.** Do both the gateway and service claiming the nonce provide better protection?

*Answer:* No if both claim the same replay key as two independent checks; the second check falsely rejects valid requests. Designate one authoritative claim point/clear delegation.

**Q15.** Why must authorization not roll back alongside an HMAC key?

*Answer:* Credential authentication and business permissions are separate layers. The same principal signing with K1 vs. K2 does not restore revoked roles/scopes/tenants.

**Q16.** When Vault disconnects during rollback, may requests be accepted using a hardcoded backup secret?

*Answer:* No. Without policy-trusted cache/registry state, fail closed; address root causes in the secret manager/control plane.

**Q17.** An operator sees 401s spike post-cutover—should they immediately revert to K1?

*Answer:* Not immediately. Separate malformed inputs, wrong `keyId`, canonical mismatch, timestamp skew, replay, proxy rewriting, and registry rollout. Software rollback may be safer.

**Q18.** When is rollback considered complete?

*Answer:* When the policy commit succeeds, expected verifiers satisfy epoch/coverage guarantees, canary signers succeed, replay/idempotency/authz remain intact, and no stale/revoked keys are accepted. Flipping a DB flag alone is insufficient.

**Q19.** Two admins roll back on the same epoch—what must happen?

*Answer:* One CAS/transaction commits; the other receives a conflict or already-handled status per idempotency contract, never mutating a stale snapshot.

**Q20.** If neither K1 nor K2 is safe and business is disrupted, what do you choose?

*Answer:* Never re-enable an exposed secret. Quarantine/revoke affected credentials, provision a new K3 securely, and recover cohorts incrementally; if unable to authenticate safely, fail closed.

---

## References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): keyed HMAC mechanism, providing no built-in rotation or revocation semantics.
- [RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests for HMAC-SHA256 to avoid conflating crypto vs. canonicalization bugs.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, fields, authentication, and authorization.
- [RFC 3986 — Uniform Resource Identifier Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI/path/query/percent-encoding in canonical requests.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): unpadded Base64URL and byte representation.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): HTTP signing standard, distinct from the illustrative custom `HMAC-ROLLBACK-V1`.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle, compromise, renewal/rotation, and governance.
- [HashiCorp Vault — KV Secrets Engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): KV version history, data/metadata, distinct from HMAC credential versions.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): least-privilege access for signer/verifier/provisioning workflows.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locking and concurrent control-plane transactions.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomic state/audit/outbox commits.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HmacSHA256 over secret bytes.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 body digests and comparing tag bytes.
- [Oracle Java SE 17 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic map operations in the JVM demo.
- [Oracle Java SE 17 — `AtomicReference`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): in-JVM CAS snapshots, **not replacing database transactions or distributed fencing**.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): deterministic time testing.

**Takeaway:** **Rotation rollback is a new security transition, not a blind restore of old state.** Prefer rolling back code/gateways if sufficient to resolve the defect; revert signer to K1 only when K1 is **uncompromised, unrevoked, inside the `VERIFY_ONLY` window, approved**, and registry epochs/serving nodes agree. Never restore Vault KV history to re-enable an old secret, never probe all keys on tag failure, and never drop signed method/URI/headers/body/nonce. Every request still requires **HMAC verification, timestamp freshness, shared replay protection, authorization, and business idempotency**. Whenever safe rollback cannot be proven, **fail closed or roll forward to a new credential**—never use a compromised secret.
