# Credential Deletion in HMAC Request Authentication: Revoking Validity, Purging Keys, and Preserving Safe Audit Trails

> **Chapter:** Credential lifecycle  
> **Lesson:** Credential deletion  
> **Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — designing HTTP request authentication using shared secrets and HMAC over a canonical request containing method, URI, headers, and/or body per signing contract. This lesson focuses on **deleting HMAC credentials** without opening doors to old requests, reusing key IDs, losing transaction evidence, or confusing key deletion with authorization.

## 1. Deleting a Credential Is Not Simply Deleting One Database Row

A client is issued:

```text
keyId    = merchant-a-k1          # Identifier, not secret
secret   = <32 random bytes>      # Shared HMAC key, MUST stay secret
principal= merchant-A
tenant   = merchant-a
status   = ACTIVE
```

The client uses the shared key to compute the tag:

\[
\mathrm{tag}=\operatorname{HMAC\!-\!SHA256}
   \bigl(K,\ \mathrm{UTF8}(\mathrm{stringToSign})\bigr)
\]

The server locates the credential by `keyId`, retrieves `K`, and verifies signature, timestamp, and nonce. When an administrator requests **deleting a credential**, several questions must be answered:

- Will new requests signed with `k1` be rejected **immediately**?
- What about requests already authenticated prior to deletion yet not done executing business logic?
- Do verifier pods cache the secret and stale registry state?
- Does Vault KV v2 retain old versions that could be undeleted?
- The client still holds a copy of the secret; does server-side deletion erase that copy?
- May the replay database, idempotency records, payment audits, and backups be deleted simultaneously?
- If a new credential is later created reusing `merchant-a-k1`, could previously signed requests be misinterpreted?

**Working definition:** *Credential deletion* is a **stateful workflow** that first **revokes authentication validity**, then governs destroying key material and metadata per retention policy, while retaining enough tombstones/audits to block unintended reactivation or reuse.

**The single most important security invariant:**

> Once credential revocation is confirmed effective at the trust boundary, no **new authentication** may succeed based solely on that credential, even if the client still knows the secret or Vault still retains data.

To uphold this **across multiple nodes**, the architecture needs consistency/fencing mechanisms rather than emitting one asynchronous invalidation event and claiming "instant revocation."

### Learning Outcomes

1. Distinguish `disable`, `revoke`, `expire`, `soft delete`, and `hard purge`.
2. Design a state machine preventing deleted credentials from "coming back to life" via caches, rollbacks, or key ID reuse.
3. Design deletion APIs/workflows with admin authentication, authorization, optimistic concurrency, and auditing.
4. Understand how deleting a secret in Vault KV v2 differs from destroying versions, metadata, caches, and backups.
5. Properly handle in-flight requests, key rotation, timestamps/nonces, replay/idempotency, and multi-region failover.
6. Test a Java 17+ verifier covering state transitions, key binding, revocation, purging, fail-closed behavior, and negative cases.
7. Distinguish HMAC API **credential deletion** from **personal data erasure** or business transaction deletion.

## 2. Five Easily Confused Concepts

| Concept | Meaning | Stops requests using old secret? | Deletes key material? |
| --- | --- | --- | --- |
| **Disable / suspend** | Temporarily disallows credential authentication per policy; may have a re-enable path. | Yes, if verifiers enforce uniformly. | Not necessarily. |
| **Revoke** | Revokes permission to use the credential by authoritative decision. | **Must do so** at all relevant verification points. | Immediate deletion not mandatory. |
| **Expiration** | Credential automatically stops being valid past a defined timestamp. | Yes, if verifiers enforce deadline. | Does not auto-delete material. |
| **Soft delete / quarantine** | Marks unserviceable while retaining data temporarily for investigation/controlled recovery. | Only if authentication state was already blocked beforehand. | Data remains recoverable. |
| **Hard purge / destruction** | Destroys key material from active stores and applicable versions per policy. | Cannot replace revocation; must coordinate. | Yes within verified scope; **does not guarantee wiping backups/copies**. |

**Revoking differs from deleting.** Deleting the registry row immediately before propagating a revoked signal lets verifiers with stale caches keep accepting requests. Soft-deleting in Vault alone without updating registry state lets verifiers with cached secrets keep validating HMACs.

**Expiration differs from retention.** Expired credentials must be rejected even while key material stays for audits. Audit/idempotency retention does not depend directly on credential expiration dates.

**Key rotation differs from deletion.** Rotation typically provisions a **new `k2`** before phasing out `k1`. Deleting `k1` before clients migrate to `k2` causes outages; conversely, when `k1` is stolen, **emergency revocation** must prioritize risk control rather than keeping overlap "for convenience."

## 3. Threat Model: Why Deleting Improperly Causes Security Incidents

### 3.1. Attacker Already Stole the Secret

An attacker knowing `K1` can craft:

```http
POST /v1/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<HMAC_TAG>

{"amount":100000}
```

Even with a fresh timestamp, unused nonce, and mathematically valid HMAC, **`registry state = REVOKED`** must force rejection. Physical destruction of the secret is not a prerequisite for revocation to take effect in authentication.

### 3.2. Caches and Replicas Have Not Received Revocation

```text
Control plane: merchant-a-k1 -> REVOKED
Verifier A: revision 15, REVOKED
Verifier B: revision 14, ACTIVE    <-- EXPOSURE ZONE
```

If B keeps relying on its stale snapshot without freshness/revision checks, B can accept `k1` requests past the time administration declared revocation effective.

Solutions may include:

- Querying **authoritative credential status** at decision points needing strong consistency.
- Distributing **monotonic revisions / deny epochs** over a reliable channel and requiring node ACKs before declaring effective.
- Applying **fencing** to block admissions post-revocation, handling in-flight requests per policy.
- Isolating/failing closed nodes failing status freshness budgets; never rely solely on TTL caches when immediate revocation is promised.

Never promise "instant revoke" if the architecture uses eventual invalidation while allowing stale nodes to serve traffic.

### 3.3. Rollbacks Cause Resurrection

After `k1` is revoked, an old registry backup or deployment rollback may contain `ACTIVE`. Restoring it **without reconciling tombstones/revocation ledgers** brings the old key back online.

**Rule:** Credential state must **advance monotonically by version/epoch** for revocation/deletion. Any recovery must verify against trusted revocation/tombstone state before opening traffic.

### 3.4. Key ID Reuse

`merchant-a-k1` was purged. Next year, a provisioner creates a new secret `Knew` and also names it `keyId=merchant-a-k1`. Old clients might still hold `K1` and old audit logs reference `merchant-a-k1`; reuse muddies history, breaks identity continuity, and can collide with caches/aliases.

**Recommendation:** Never reuse a previously issued key ID. Retain a **minimal tombstone** even after secret destruction, or issue new credential identities with globally non-repeating unique IDs.

## 4. State Machine for Credential Deletion

An illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Provision unactivated key
    PREPARED --> ACTIVE: Activate per policy
    ACTIVE --> VERIFY_ONLY: Rotation / stop new signing
    ACTIVE --> REVOKED: Planned or emergency revoke
    VERIFY_ONLY --> REVOKED: Overlap ends
    PREPARED --> REVOKED: Cancel unactivated key
    REVOKED --> QUARANTINED: Confirm retention conditions
    QUARANTINED --> PURGE_PENDING: Begin material destruction
    PURGE_PENDING --> PURGED: Confirm purge succeeded
    PURGE_PENDING --> PURGE_PENDING: Failure/timeout; idempotent retry
    PURGED --> [*]: Processing ends; tombstone retained
```

`PREPARED`, `ACTIVE`, `VERIFY_ONLY`, `REVOKED`, `QUARANTINED`, `PURGE_PENDING`, and `PURGED` are **application-defined states**, not built-in HashiCorp Vault states.

### 4.1. Concrete Meanings

| State | Allowed to sign new requests? | Can verifier accept requests? | Secret still in Vault? |
| --- | --- | --- | --- |
| `PREPARED` | No. | No, except restricted canary policy. | Yes. |
| `ACTIVE` | Yes. | Yes if HMAC/freshness/replay/policy pass. | Yes. |
| `VERIFY_ONLY` | Client should stop signing new attempts. | Yes during permitted overlap window. | Yes. |
| `REVOKED` | **No.** | **No.** | Yes; temporarily retained per runbook. |
| `QUARANTINED` | No. | No. | Copy may be held for investigation/recovery. |
| `PURGE_PENDING` | No. | No. | Versions may remain unpurged or outcome uncertain. |
| `PURGED` | No. | No. | Destroyed from authoritative active stores within runbook scope; backups/copies have their own lifecycle. |

`VERIFY_ONLY` is for **key rotation**, not a state letting a client keep signing forever. `REVOKED` must never be flipped back to `ACTIVE` by an automated rollback.

### 4.2. Secret-Free Tombstones

After purging, instead of deleting every trace of identity, store:

```json
{
  "credentialId": "cred-merchant-a-001",
  "keyId": "merchant-a-k1",
  "principalId": "merchant-A",
  "state": "PURGED",
  "revision": 19,
  "revokedAt": "2026-11-28T02:00:00Z",
  "purgedAt": "2026-12-29T02:00:00Z",
  "purgeOperationId": "purge-op-example-42",
  "keyMaterialPresent": false
}
```

This is a **fixture**. Timestamps are illustrative, not representing a live system.

Never store `secret_b64`, HMAC test keys, raw client tokens, or sensitive payloads in tombstones. Metadata may remain protected data under privacy/retention policies; keeping full principal IDs forever is not strictly required if unnecessary.

### 4.3. State Must Be Anchored at an Authoritative Source

State transitions must be versioned:

```text
revision 15: ACTIVE
revision 16: REVOKED
revision 17: QUARANTINED
revision 18: PURGE_PENDING
revision 19: PURGED
```

`revision=14 ACTIVE` from a lagging replica cannot outrank `revision=19 PURGED`. During restores or replication, accept only updates conforming to the **ordering/consistency contract**, never trusting client-declared timestamps to pick state.

## 5. Safe Ordering: Revoke First, Purge Second

```mermaid
sequenceDiagram
    participant Admin as Admin/Control plane
    participant R as Authoritative Registry
    participant V as Verifiers + Cache
    participant KV as Vault KV v2
    participant J as Purge Job / Audit
    Admin->>R: Revoke(k1, expectedRevision, reason)
    R->>R: Commit REVOKED + revision + audit/outbox
    R-->>Admin: Revocation committed
    R-->>V: Deny epoch / invalidation + acknowledgement flow
    V->>V: Block new authentication for k1
    Admin->>J: Schedule deletion after retention/dependency checks
    J->>R: CAS REVOKED -> QUARANTINED -> PURGE_PENDING
    J->>KV: Destroy/delete covered key versions per runbook
    alt Vault operation confirmed and material absent
        KV-->>J: Confirmed
        J->>R: CAS PURGE_PENDING -> PURGED; keep tombstone
    else Timeout or failed/ambiguous
        KV-->>J: Unknown/failure
        J->>R: Leave PURGE_PENDING, retry/reconcile
    end
```

**Never invert the order:**

```text
WRONG: delete secret from Vault -> wait for cache expiry -> update registry
RIGHT: block credential at verifiers -> handle in-flight/retention
       -> purge material -> retain tombstone
```

If you delete the secret first while leaving the registry `ACTIVE`, verifiers with warm caches keep authenticating while cold verifiers error out due to missing material. Outcomes become inconsistent and hard to govern.

### 5.1. Does "Revoke Committed" Mean Every Pod Blocks It Already?

**Not automatically.** A successful `UPDATE` in the primary registry only proves commit there; pods may hold older cached state.

Organizations must define when admins see `REVOKED_EFFECTIVE`:

- **Authoritative check model:** every admission reads state from a consistent source, enforcing fresh status at acceptance.
- **Distributed acknowledgements/fencing model:** revocation events propagate to all serving verifiers, confirming revision convergence and draining stale nodes.
- **Bounded staleness model:** explicitly bound how long stale acceptance remains possible; **never** advertise instant revocation without guarantees.

For critical payment endpoints, if credential state cannot be safely verified, **fail closed** rather than continuing on expired snapshots.

## 6. Controlled Deletion Workflow for Administrators

An admin API might support:

```http
POST /admin/credentials/merchant-a-k1/revoke HTTP/1.1
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
If-Match: "revision-15"
Content-Type: application/json

{"reason":"customer_requested","ticketId":"SEC-1234"}
```

This is an **illustrative API**, not a built-in Vault endpoint. It is invoked by the **admin control plane**, never by customer HMAC requests.

### 6.1. Administrative Authorization

A credential deletion action must verify:

1. The admin **authenticated** via an appropriate administrative mechanism (SSO/MFA/workload identity).
2. The admin holds **permissions** on that tenant/client and operation type: `credential:revoke` differs from `credential:purge`.
3. If policy requires, **two-person approval / separation of duties** for hard purge.
4. Valid reason, correlation/ticket ID, scope, key ID, and expected state revision.
5. Retention/legal hold/incident evidence checks before destroying material.
6. No raw secrets logged in requests/responses/logs; never force the client to send back its secret to "confirm."
7. Idempotency for repeated admin commands after timeouts, avoiding conflicting purge jobs.

**Never grant purge authority to the very credential being deleted** merely because the client computed a valid HMAC. HMAC authentication and admin authorization are separate trust boundaries.

### 6.2. Idempotent API with Optimistic Concurrency

```text
POST revoke(k1, expectedRevision=15):
    if current revision=15 and state=ACTIVE:
        COMMIT REVOKED, revision=16, revocation event/audit
        return 200/202 with operationId
    if already REVOKED for same operationId:
        return prior outcome, create no new transition
    if revision mismatched:
        return conflict/precondition failed; admin re-reads state
```

Separate:
- **Admin operation idempotency key:** retries of the same revoke command do not execute duplicate transitions.
- **Revision/CAS:** prevents two operators from overwriting each other's state changes.
- **HMAC client replay nonces:** unrelated to admin authorization tokens.

### 6.3. Accidental Deletion Requires a Different Workflow Than Data Recovery

Once a credential is `REVOKED` or `PURGED`, never auto-re-enable the same key ID when an operator hits Undo. Instead, **issue a new credential** with a new key ID/secret and re-bind the business principal. If an organization needs a reversible `SUSPENDED` state, design it **separately from irreversible revocation** upfront.

## 7. Registry and Tombstone Table Design in SQL

PostgreSQL schema example:

```sql
CREATE TABLE hmac_credential_registry (
    credential_id VARCHAR(128) PRIMARY KEY,
    key_id VARCHAR(128) NOT NULL UNIQUE,
    principal_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    vault_path VARCHAR(512),
    state VARCHAR(32) NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    revoked_at TIMESTAMPTZ,
    retention_until TIMESTAMPTZ,
    purged_at TIMESTAMPTZ,
    purge_operation_id VARCHAR(128),
    CONSTRAINT ck_credential_state CHECK (
        state IN (
            'PREPARED','ACTIVE','VERIFY_ONLY','REVOKED',
            'QUARANTINED','PURGE_PENDING','PURGED'
        )
    )
);

CREATE INDEX idx_credential_state_retention
    ON hmac_credential_registry (state, retention_until);

-- Tombstone: RETAIN key_id post-purge to prevent re-issuance.
-- Never DROP the row simply because the secret was destroyed.
```

### 7.1. Revocation via Compare-and-Set

```sql
UPDATE hmac_credential_registry
SET state = 'REVOKED',
    revision = revision + 1,
    revoked_at = clock_timestamp()
WHERE key_id = ?
  AND revision = ?
  AND state IN ('ACTIVE', 'VERIFY_ONLY');
```

`rowsUpdated = 1` means the update succeeded in the current database transaction; ensure **`COMMIT`** succeeds before announcing the new state. `rowsUpdated = 0` indicates a conflict or already-changed state—never silently treat it as success.

Write audit/outbox entries in the same transaction (if used by your architecture) so events are never lost between registry commit and message publish.

### 7.2. Never Use `DELETE FROM registry` Instead of Tombstones

```sql
-- ANTI-PATTERN: erases identity history and allows key ID reissue
DELETE FROM hmac_credential_registry WHERE key_id = ?;
```

In certain privacy workflows, metadata deletion or anonymization may be mandated; still retain a **non-reuse identifier/tombstone compliant with law and retention policy** without retaining unnecessary personal data. Never store full personal profiles indefinitely just to prevent ID reuse; maintain separate data governance policies.

### 7.3. Transitioning to `PURGE_PENDING` After Retention

```sql
UPDATE hmac_credential_registry
SET state = 'PURGE_PENDING',
    revision = revision + 1,
    purge_operation_id = ?
WHERE key_id = ?
  AND state = 'QUARANTINED'
  AND revision = ?
  AND retention_until <= clock_timestamp();
```

Before reaching the deadline, never bypass it to destroy secrets held under legal hold/forensics. If urgent incident destruction is required, follow a **separately approved workflow**, not an ad-hoc hack altering `retention_until`.

### 7.4. Completing Purge Only After Verification

```sql
UPDATE hmac_credential_registry
SET state = 'PURGED',
    revision = revision + 1,
    purged_at = clock_timestamp(),
    vault_path = NULL
WHERE key_id = ?
  AND state = 'PURGE_PENDING'
  AND revision = ?
  AND purge_operation_id = ?;
```

**Limitation:** A SQL statement cannot prove Vault actually destroyed the material. The purge worker must verify the Vault outcome per workflow with operation ID/fencing and auditing; if ambiguous, **leave `PURGE_PENDING`**. Never execute the final update merely because an HTTP call to Vault timed out.

## 8. Vault KV v2: Soft Delete, Destroy Versions, and Delete Metadata Differ

With a KV v2 mount named `kv` and logical path:

```text
services/prod/payments/hmac/merchant-a-k1
```

API paths:

| KV v2 Operation | Example HTTP Endpoint | Crucial Semantics |
| --- | --- | --- |
| Read data | `GET /v1/kv/data/services/prod/payments/hmac/merchant-a-k1` | Reads payload of permitted version; requires `read` capability. |
| Soft delete latest | `DELETE /v1/kv/data/services/prod/payments/hmac/merchant-a-k1` | Soft-deletes latest version per API; **does not destroy older versions**. |
| Soft delete selected versions | `POST /v1/kv/delete/services/prod/payments/hmac/merchant-a-k1` + `{"versions":[1,2]}` | Marks specified versions deleted; may be undeleted via workflow. |
| Undelete versions | `POST /v1/kv/undelete/services/prod/payments/hmac/merchant-a-k1` | Restores soft-deleted versions if not destroyed, when policy allows. |
| Destroy selected versions | `POST /v1/kv/destroy/services/prod/payments/hmac/merchant-a-k1` + `{"versions":[1,2]}` | Permanently destroys key material for **specified versions**. |
| Delete metadata + versions | `DELETE /v1/kv/metadata/services/prod/payments/hmac/merchant-a-k1` | Deletes metadata and all versions of the logical path per KV v2 API. |

**Never confuse `data/`, `delete/`, `undelete/`, `destroy/`, and `metadata/`.** These are KV v2 API subpaths with distinct ACL permissions. Exact APIs, permissions, and recoverability must be verified against your deployed Vault version. This table is **not an instruction to execute live deletions**.

### 8.1. Soft Delete Does NOT Prove the Secret Is Unrecoverable

If a key has KV versions `1`, `2`, and `3`, soft-deleting the latest version affects only that version; earlier versions remain. Applications **must never try secrets from older versions** on tag mismatch, which turns Vault history into an unauthorized list of accepted credentials.

**Verifiers accept only the exact key material mapped by the trusted credential registry in an eligible state.** When the registry says `REVOKED`, never read Vault and attempt verification just because a version still exists.

### 8.2. Hard Deletion in Vault Does Not Mean Every Copy Worldwide Vanished

With KV v2, destroying/deleting metadata removes accessibility through the active store API. Yet you must account for:

- Vault snapshots/backups and their retention/restore lifecycles.
- Vault Agent templates or rendered files on disk/volumes.
- Secrets loaded into JVM memory, verifier caches, and heap dumps.
- CI/CD artifacts, logs, container layers, and operator workstations.
- Shared secret copies **provisioned to clients**.
- Replica/DR topologies and external systems using the credential.

Therefore, never report `"permanently erased all bytes"` unless full scope is proven. Report **"purged from authoritative active secret store"**, accompanied by approved backup/copy retention and incident controls.

### 8.3. Provisioners and Verifiers Must Have Distinct Permissions

An HMAC verifier needs `read` on its allowed paths; it must never hold `destroy`/`delete` capabilities simply because it handles credentials.

Illustrative policy:

```hcl
# Read-only policy for API verifier
path "kv/data/services/prod/payments/hmac/*" {
  capabilities = ["read"]
}
```

Destroying/deleting metadata belongs to a **privileged purge job** with its own identity/policy, separate approvals, and explicit path allowlists. If a verifier is compromised, it must not be able to wipe customer secrets.

Never let HTTP callers pass raw Vault paths into a purge API. Admin requests supply normalized key/credential IDs; the backend uses **trusted registry mappings** and verifies ownership/tenant.

## 9. Credential Deletion Must Handle Caches and In-Flight Requests

### 9.1. Cache Invalidation

Verifiers often cache secret bytes to avoid calling Vault on every HTTP request:

```text
keyId=merchant-a-k1
secretBytes=<cached>
registryRevision=15
state=ACTIVE
loadedAt=...
hardExpiry=...
```

If revocation only deletes the KV path, caches keep the secret. If revocation only emits an eventually consistent message bus event, a disconnected pod may keep serving revision 15.

**Admission contract requirements:**

- Never accept a revision older than a confirmed revocation epoch.
- If authoritative status is undetermined and cache freshness is untrusted, **fail closed**.
- Cached values may exist transiently for controlled draining/forensics, yet **must never be used to `ACCEPT`** a `REVOKED` credential.
- Upon invalidation, drop references, bound lifetimes, and best-effort zeroize `byte[]` where appropriate, without promising complete Java heap erasure.
- Configure `hardExpiry` and revocation freshness independently; never treat Vault token TTL as credential validity.

### 9.2. Requests Past HMAC Yet Before Authorization/Business Logic

A possible timeline:

```text
10:00:00.001 — Verifier reads ACTIVE, HMAC valid
10:00:00.005 — Admin revokes k1
10:00:00.008 — Verifier about to ACCEPT / invoke business handler
```

**Re-checking** credential status before authorization/side effects shrinks the race window, yet **does not eliminate it** if revocation commits right after the recheck.

If strict "zero business admissions after revocation commit" is required, establish a **shared fence/linearization point** between verifier admission and revocation, or a provable drain/cancellation mechanism for in-flight operations. For example:

- Issue request admission tokens bound to credential revision from an authoritative service.
- Revocation advances the epoch; any admission under an older epoch is rejected.
- Long-running business operations or external side effects need explicit policies for already-admitted requests.
- Whenever trustworthy status cannot be confirmed, fail closed.

**Never auto-cancel/roll back an already-committed payment** merely because its credential was deleted afterward. Handling completed transactions belongs to business reconciliation, not secret deletion.

### 9.3. Multi-Region / HA

```mermaid
flowchart LR
    A["Admin revokes k1"] --> R["Authoritative registry + revoke epoch"]
    R --> E["Trusted invalidation/fencing"]
    E --> V1["Region A verifier"]
    E --> V2["Region B verifier"]
    V1 --> D["Shared replay decision"]
    V2 --> D
    V1 --> B["Authorized business admission"]
    V2 --> B
```

If region B is partitioned, **never** let it keep accepting stale credential state merely to preserve availability. Choose consistency vs. availability deliberately per your threat model; never rely on eventual updates while claiming instant revocation.

## 10. Replay Nonces and Idempotency Must NOT Be Deleted with Credentials

When deleting credential `k1`, it is tempting to "wipe everything tied to that key ID":

```text
Delete HMAC secret
Delete replay nonce rows
Delete idempotency rows
Delete business audit
Delete payment records
```

Doing so breaks critical guarantees.

### 10.1. Replay Database

Replay record:

```text
(credentialId=cred-A-1, nonce=N, expiresAt=T+pastWindow+margin)
```

Old requests signed with `k1` must be rejected immediately post-revocation. However, **never delete active nonces** merely due to key changes, because:

- Accidental config rollbacks/reactivations may happen.
- Alias/credential migrations require retaining replay context under the signed scope.
- Deleting valid records reopens nonce history if any stale node still accepts `k1`.

Replay databases have their own retention based on **the signed timestamp's freshness window**. With `N-P≤T≤N+F`, keep records until at least `T+P+margin`. Never let Vault purge timing shorten replay protection windows.

### 10.2. Idempotency Store

A `POST` payment has:

```text
Idempotency-Key: pay-order-42
nonce: N1  (request signed with k1)
paymentId: pay_42
```

After rotating to `k2`, the client validly retries with `nonce=N2` and the **same `Idempotency-Key`**. If idempotency records were purged along with `k1`, the system could create duplicate payment `pay_43`.

**Scope idempotency by stable principal/tenant/operation**, not just key ID. Credential deletion must never wipe business intent history while retention and reconciliation obligations remain active.

### 10.3. Audit and Transaction History

Audit logs, invoices, payment records, abuse signals, and incident evidence carry their own lifecycle/retention/legal rules. Never equate "deleting authentication keys" with "deleting all customer data." If a user requests personal data erasure, execute a dedicated privacy/compliance workflow enforcing minimization and proper legal basis.

## 11. Deletion, Key Rotation, Aliases, and Credential Reuse

### 11.1. Routine Rotation

```text
k1 ACTIVE
    ↓ stage k2 with independent secret
k2 ACTIVE, k1 VERIFY_ONLY (bounded overlap)
    ↓ after client cutover and drain
k1 REVOKED
    ↓ retention / quarantine
k1 PURGE_PENDING → PURGED
k2 ACTIVE unaffected
```

Never overwrite secret `K1` under the same key ID `k1` just to "rotate the key." That causes client/server ambiguity, breaks rollback, and tempts verifiers into trying multiple secret versions out of policy.

### 11.2. Emergency Revocation

If `K1` leaks:

- Block `k1` **immediately per revocation policy**, without leaving overlap for un-migrated clients.
- Issue new key ID `k2`/new secret via authenticated credential provisioning.
- Investigate misuse: timestamps/nonces never stopped anyone holding `K1` from signing fresh requests pre-revocation.
- Activate incident/audit safeguards; preserve evidence before physical purge per policy.
- Never re-enable `K1` to work around deployment failures; issue a fresh credential instead.

### 11.3. Legacy Aliases and Stable Identities

If `merchant-a-k1` and another alias point to **the same material**, both lookup paths must share one revocation identity. Deleting one alias while leaving the other `ACTIVE` with the same secret leaves a supposedly deleted credential able to sign requests.

Enforce a single **stable credential identity** in the registry; revoke/lock all aliases together, and key the replay namespace by trusted identity as needed.

## 12. Designing Idempotent, Recoverable Delete Jobs

No single atomic transaction spans a **PostgreSQL registry**, **Vault KV v2**, **multi-pod caches**, **backup systems**, and **client devices**. Hard purges are therefore **workflows/sagas** with durable checkpoints.

### 12.1. Checkpoints

```text
1. VERIFY_ADMIN_AUTHZ
2. SELECT_CREDENTIAL_BY_TRUSTED_ID
3. REVOKE_COMMIT + AUDIT + REVOCATION_EVENT
4. VERIFY_REVOCATION_EFFECTIVE / APPLY_FENCING
5. CHECK_RETENTION_AND_DEPENDENCIES
6. QUARANTINED
7. PURGE_PENDING (durable operationId)
8. VAULT_DESTROY / DELETE METADATA + CHECK OUTCOME
9. VERIFY_ACTIVE_COPIES / CACHE REMEDIATION
10. PURGED TOMBSTONE + COMPLETION AUDIT
11. BACKUP/COPY RETENTION AND LATER RECONCILIATION
```

### 12.2. Vault Call Timeouts

```text
Purge job:
  POST/DELETE Vault API
  network timeout after sending request
```

Vault may have **already deleted** the secret while the response dropped, or may not have. Never mark `PURGED` simply because "the command was sent," and **never revert to `ACTIVE`**. Stay in `PURGE_PENDING`, re-read **metadata/material state via authorized APIs**, and retry idempotently.

### 12.3. Two-Person Approval and Emergency Deletion

Hard destruction can be irreversible. Depending on organizational policy, require two-person approval/quorum before permanent destruction, yet **never** let that procedure delay blocking a compromised credential; revocation and purge can be separate admin operations with distinct SLAs.

### 12.4. What Must Audits Record?

- Operation ID, actor/workload identity, approval ID, reason.
- Credential ID/key ID, authorized principal/tenant, revocation epoch.
- Old/new state + revision, UTC timestamps, Vault path metadata **without secrets**.
- Per-step outcome (queued, succeeded, ambiguous, retried, completed), retention decision.
- Evidence that verifiers updated/isolated when rapid revocation is required.

Never log Base64 secrets, raw HMAC tags, or Vault tokens—not even "to debug deletion."

## 13. HMAC Verifier Checking State Before Accepting Requests

Request headers:

```http
POST /v1/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_NO_PADDING_TAG>

{"amount":100000}
```

The verifier must enforce layered checks:

1. Parse/validate strict HTTP grammar, method, URI, query, covered headers, and raw body limits.
2. `keyId` serves strictly as input to **trusted credential registry lookup**, never self-proving identity.
3. If state = `REVOKED` / `QUARANTINED` / `PURGE_PENDING` / `PURGED`, **reject before fetching secrets**.
4. For policy-valid `ACTIVE` / `VERIFY_ONLY`, fetch the exact secret version/key ID, rebuild the canonical request, and verify HMAC via constant-time byte comparison.
5. Check signed timestamp freshness.
6. Atomically claim nonce in the replay store under a stable credential namespace.
7. Independently verify action/resource/tenant authorization, then business idempotency for `POST`.
8. Enforce appropriate revocation/fencing contracts to prevent races between authorization/admission and deletion.

**Never try all old keys or old KV versions** when the HMAC mismatches. Key ID must select **one credential** in an eligible state.

### Valid HMAC with a Revoked Secret Must Still Be Rejected

```text
HMAC(K1, request) == supplied tag  → YES
registry("merchant-a-k1").state   → REVOKED
authentication result              → REJECT
```

This is a **policy enforcement condition**, not an HMAC algorithm failure.

## 14. Java 17+ Runnable Demo: Registry Tombstones, Simulated Vault, and HMAC Verifier

This example is a **single-file offline JDK 17+ program** that connects to no real Vault, PostgreSQL, or gateway. Its purpose is illustrating:

- Registry with states `ACTIVE → REVOKED → QUARANTINED → PURGE_PENDING → PURGED`, CAS revisions, and tombstones.
- Blocking re-provisioning of an old `keyId` even after `PURGED`.
- Simulated secret reader modeling Vault records and unavailable responses.
- HMAC-SHA256 over canonical method/authority/path/query/signed headers/raw-body digest, unpadded Base64URL full tag.
- Signed timestamp/nonce, ±300-second freshness, and local atomic replay store.
- Revoked credentials rejected **even while the secret still exists** and HMAC validates.
- Refusing to mark `PURGED` when store deletion times out or before the retention deadline.
- Replacement credential `k2` continuing to operate normally while `k1` is purged.
- Negative cases: bad HMAC, stale timestamp, replay, authorization denial, store outage.

**Mandatory limitations:** `ConcurrentHashMap` is atomic only inside one JVM, lacks durability, and offers no cross-node revocation guarantees. A production HTTP adapter must supply exact wire-received fields and reject duplicate security headers before mapping them; this code fixes the endpoint to focus on credential deletion. All secrets/key IDs used are **public test fixtures only**.

### 14.1. Signing Contract `CREDENTIAL-DELETE-V1`

```text
Method: POST
Authority: api.example.test
Path: /v1/payments
Query: orderId=42
Content-Type: application/json
X-Key-Id: merchant-a-k1
X-Timestamp: Unix epoch seconds
X-Nonce: 32 lowercase hex chars
Body: raw UTF-8 bytes, SHA-256 hex

canonical =
    "POST\n"
  + "api.example.test\n"
  + "/v1/payments\n"
  + "orderId=42\n"
  + "content-type:application/json\n"
  + "x-key-id:<keyId>\n"
  + "x-nonce:<nonce>\n"
  + "x-timestamp:<epochSeconds>\n"
  + "content-type;x-key-id;x-nonce;x-timestamp\n"
  + "<SHA256_HEX_OF_RAW_BODY>"

bytesToSign = UTF8("HMAC-SHA256/CREDENTIAL-DELETE-V1\n" + canonical)
tag = HMAC-SHA256(secretBytes, bytesToSign)
signature = "v1=" + Base64URLNoPadding(tag)
```

`<...>` are placeholders. This is a **custom demo contract**, not RFC 9421 or a universal scheme across all APIs.

### 14.2. Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialDeletionDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300;
    private static final long FUTURE = 300;
    private static final long NONCE_MARGIN = 60;
    private static final String PREFIX =
            "HMAC-SHA256/CREDENTIAL-DELETE-V1\n";
    private static final String SIGNED_NAMES =
            "content-type;x-key-id;x-nonce;x-timestamp";

    private CredentialDeletionDemo() {}

    enum State {
        ACTIVE, VERIFY_ONLY, REVOKED, QUARANTINED,
        PURGE_PENDING, PURGED
    }

    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED, STALE,
        REPLAY, FORBIDDEN, UNAVAILABLE
    }

    // Tombstone retained in Registry; NEVER delete row after purge.
    record Credential(
            String keyId, String principal, String vaultPath,
            State state, long revision,
            long revokedAt, long retentionUntil) {
        Credential {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(principal);
            Objects.requireNonNull(vaultPath);
            Objects.requireNonNull(state);
        }
    }

    static final class Registry {
        private final ConcurrentHashMap<String, Credential> rows =
                new ConcurrentHashMap<>();
        volatile boolean unavailable;

        Credential get(String keyId) {
            if (unavailable) {
                throw new IllegalStateException("Registry unavailable");
            }
            return rows.get(keyId);
        }

        void provision(Credential entry) {
            if (entry.state() != State.ACTIVE
                    || entry.revision() != 0
                    || rows.putIfAbsent(entry.keyId(), entry) != null) {
                throw new IllegalStateException(
                        "Credential exists or invalid initial state");
            }
        }

        Credential revoke(
                String keyId, long expectedRevision,
                long now, long retentionSeconds) {
            if (retentionSeconds < 0) {
                throw new IllegalArgumentException("Negative retention");
            }
            AtomicReference<Credential> changed = new AtomicReference<>();
            rows.compute(keyId, (ignored, old) -> {
                requireRevision(old, expectedRevision);
                if (old.state() != State.ACTIVE
                        && old.state() != State.VERIFY_ONLY) {
                    throw new IllegalStateException(
                            "Cannot revoke from state " + old.state());
                }
                Credential next = new Credential(
                        old.keyId(), old.principal(), old.vaultPath(),
                        State.REVOKED, old.revision() + 1, now,
                        Math.addExact(now, retentionSeconds));
                changed.set(next);
                return next;
            });
            return changed.get();
        }

        Credential quarantine(String keyId, long expectedRevision) {
            return change(keyId, expectedRevision,
                    State.REVOKED, State.QUARANTINED, -1);
        }

        Credential beginPurge(
                String keyId, long expectedRevision, long now) {
            return change(keyId, expectedRevision,
                    State.QUARANTINED, State.PURGE_PENDING, now);
        }

        Credential confirmPurged(
                String keyId, long expectedRevision,
                SecretStore store) {
            Credential old = get(keyId);
            requireRevision(old, expectedRevision);
            if (old.state() != State.PURGE_PENDING
                    || store.contains(old.vaultPath())) {
                throw new IllegalStateException(
                        "Purge not confirmed");
            }
            return change(keyId, expectedRevision,
                    State.PURGE_PENDING, State.PURGED, -1);
        }

        private Credential change(
                String keyId, long expectedRevision,
                State from, State to, long nowOrMinusOne) {
            AtomicReference<Credential> changed =
                    new AtomicReference<>();
            rows.compute(keyId, (ignored, old) -> {
                requireRevision(old, expectedRevision);
                if (old.state() != from) {
                    throw new IllegalStateException(
                            "Invalid state transition");
                }
                if (to == State.PURGE_PENDING
                        && nowOrMinusOne < old.retentionUntil()) {
                    throw new IllegalStateException(
                            "Retention deadline not reached");
                }
                Credential next = new Credential(
                        old.keyId(), old.principal(), old.vaultPath(),
                        to, old.revision() + 1,
                        old.revokedAt(), old.retentionUntil());
                changed.set(next);
                return next;
            });
            return changed.get();
        }

        private static void requireRevision(
                Credential old, long wantedRevision) {
            if (old == null || old.revision() != wantedRevision) {
                throw new IllegalStateException(
                        "Missing credential or stale revision");
            }
        }
    }

    // Fake Vault record: key bytes are public test material only.
    record Secret(String credentialId, byte[] key, int kvVersion) {
        Secret {
            key = key.clone();
        }
        @Override public byte[] key() {
            return key.clone();
        }
    }

    static final class SecretStore {
        private final ConcurrentHashMap<String, Secret> records =
                new ConcurrentHashMap<>();
        volatile boolean unavailable;

        void put(String path, Secret secret) {
            records.put(path, secret);
        }

        Secret read(String path) {
            if (unavailable) {
                throw new IllegalStateException("Vault unavailable");
            }
            return records.get(path);
        }

        boolean contains(String path) {
            if (unavailable) {
                throw new IllegalStateException(
                        "Cannot verify purge state");
            }
            return records.containsKey(path);
        }

        // Simulates hard purge on active fake store only.
        // Real Vault KV v2 has versions/metadata and dedicated APIs.
        void destroyAll(String path) {
            if (unavailable) {
                throw new IllegalStateException(
                        "Vault purge not confirmed");
            }
            records.remove(path);
        }
    }

    record Request(String keyId, String timestamp, String nonce,
                   byte[] rawBody, String signature) {
        Request {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    interface ReplayStore {
        boolean claim(String scopedNonce, long expiry, long now);
    }

    // Atomic within ONE JVM only, not shared across cluster.
    static final class LocalReplayStore implements ReplayStore {
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();
        @Override public boolean claim(
                String scopedNonce, long expiry, long now) {
            if (expiry <= now) {
                throw new IllegalStateException("Invalid nonce expiry");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            used.compute(scopedNonce, (ignored, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= now) {
                    inserted.set(true);
                    return expiry;
                }
                return oldExpiry;
            });
            return inserted.get();
        }
    }

    private static void validate(Request r) {
        if (!r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.timestamp().matches("[1-9][0-9]{9,10}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException(
                    "Malformed signing request");
        }
    }

    private static long parseTimestamp(String text) {
        validateTimestamp(text);
        return Long.parseLong(text);
    }

    private static void validateTimestamp(String text) {
        if (!text.matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException(
                    "Timestamp must be epoch seconds");
        }
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        String digest = HEX.formatHex(MessageDigest
                .getInstance("SHA-256").digest(r.rawBody()));
        return String.join("\n",
                "POST", "api.example.test", "/v1/payments",
                "orderId=42", "content-type:application/json",
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                SIGNED_NAMES, digest);
    }

    private static byte[] hmac(Request r, byte[] secret)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] input = (PREFIX + canonical(r))
                .getBytes(StandardCharsets.UTF_8);
        return mac.doFinal(input);
    }

    private static String encode(byte[] tag) {
        if (tag.length != 32) {
            throw new IllegalArgumentException("Bad tag length");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
    }

    private static byte[] decode(String wire) {
        if (!wire.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Noncanonical HMAC tag");
        }
        String b64 = wire.substring(3);
        byte[] tag = Base64.getUrlDecoder().decode(b64);
        if (tag.length != 32
                || !b64.equals(Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(tag))) {
            throw new IllegalArgumentException(
                    "Noncanonical tag encoding");
        }
        return tag;
    }

    static Request sign(
            String keyId, String timestamp, String nonce,
            String json, byte[] clientSecret)
            throws GeneralSecurityException {
        Request unsigned = new Request(
                keyId, timestamp, nonce,
                json.getBytes(StandardCharsets.UTF_8), "");
        return new Request(
                keyId, timestamp, nonce, unsigned.rawBody(),
                encode(hmac(unsigned, clientSecret)));
    }

    static Decision verify(
            Request request, Registry registry, SecretStore vault,
            ReplayStore replay, Clock clock, boolean authorized) {
        try {
            validate(request);
            byte[] received = decode(request.signature());
            Credential before = registry.get(request.keyId());
            if (before == null
                    || (before.state() != State.ACTIVE
                        && before.state() != State.VERIFY_ONLY)) {
                return Decision.UNAUTHENTICATED;
            }

            Secret record = vault.read(before.vaultPath());
            if (record == null
                    || !record.credentialId().equals(before.keyId())
                    || record.kvVersion() < 1
                    || record.key().length != 32) {
                return Decision.UNAVAILABLE;
            }

            byte[] key = record.key();
            byte[] expected;
            try {
                expected = hmac(request, key);
            } finally {
                Arrays.fill(key, (byte) 0); // Best effort only.
            }
            if (!MessageDigest.isEqual(expected, received)) {
                return Decision.UNAUTHENTICATED;
            }

            long timestamp = parseTimestamp(request.timestamp());
            long now = clock.instant().getEpochSecond();
            if (timestamp < now - PAST || timestamp > now + FUTURE) {
                return Decision.STALE;
            }

            // Recheck narrows stale acceptance yet does NOT prove
            // linearizable revoke/admission in a distributed system.
            Credential current = registry.get(request.keyId());
            if (current == null
                    || current.revision() != before.revision()
                    || current.state() != before.state()) {
                return Decision.UNAUTHENTICATED;
            }

            long expiry = timestamp + PAST + NONCE_MARGIN;
            String scopedNonce = current.keyId() + ":" + request.nonce();
            if (!replay.claim(scopedNonce, expiry, now)) {
                return Decision.REPLAY;
            }
            if (!authorized) {
                return Decision.FORBIDDEN;
            }
            return Decision.ACCEPT;
        } catch (IllegalArgumentException malformed) {
            return Decision.MALFORMED;
        } catch (GeneralSecurityException cryptoFailure) {
            return Decision.UNAVAILABLE;
        } catch (RuntimeException infrastructureError) {
            return Decision.UNAVAILABLE; // Fail closed.
        }
    }

    private static void expect(
            Decision actual, Decision wanted) {
        if (actual != wanted) {
            throw new AssertionError(
                    "Expected " + wanted + ", got " + actual);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        // Public test keys: never use in production.
        byte[] k1 = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] k2 = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");

        String path1 = "services/prod/payments/hmac/merchant-a-k1";
        String path2 = "services/prod/payments/hmac/merchant-a-k2";
        Registry registry = new Registry();
        registry.provision(new Credential(
                "merchant-a-k1", "merchant-A", path1,
                State.ACTIVE, 0, 0, 0));
        registry.provision(new Credential(
                "merchant-a-k2", "merchant-A", path2,
                State.ACTIVE, 0, 0, 0));

        SecretStore vault = new SecretStore();
        vault.put(path1, new Secret("merchant-a-k1", k1, 7));
        vault.put(path2, new Secret("merchant-a-k2", k2, 1));

        long t = 1767225600L;
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(t), ZoneOffset.UTC);
        String n1 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        String n2 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        Request first = sign(
                "merchant-a-k1", "1767225600", n1,
                "{\"amount\":100000}", k1);
        LocalReplayStore replay = new LocalReplayStore();
        expect(verify(first, registry, vault,
                replay, fixed, true), Decision.ACCEPT);
        expect(verify(first, registry, vault,
                replay, fixed, true), Decision.REPLAY);

        // Invalid HMAC: fails to prove key possession.
        Request wrongKey = sign(
                "merchant-a-k2", "1767225600", n2,
                "{\"amount\":100000}", k1);
        expect(verify(wrongKey, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // Authenticated yet unauthorized.
        expect(verify(first, registry, vault,
                new LocalReplayStore(), fixed, false),
                Decision.FORBIDDEN);

        // Revoke state before deleting key material.
        // In real code: commit transaction + audit + invalidate.
        Credential revoked = registry.revoke(
                "merchant-a-k1", 0, t, 3600);
        check(revoked.revision() == 1
                && revoked.state() == State.REVOKED,
                "Revoke revision/state wrong");
        check(vault.contains(path1),
                "Revoke must not require immediate material loss");
        expect(verify(first, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // Cannot re-enable/recreate key ID while tombstone remains.
        try {
            registry.provision(new Credential(
                    "merchant-a-k1", "merchant-A", path1,
                    State.ACTIVE, 0, 0, 0));
            throw new AssertionError("keyId re-use was allowed");
        } catch (IllegalStateException expected) {
            // PASS: old key ID is reserved.
        }

        // Old revoke with stale revision must not overwrite state.
        try {
            registry.revoke("merchant-a-k1", 0, t, 3600);
            throw new AssertionError("Stale revision was allowed");
        } catch (IllegalStateException expected) {
            // PASS.
        }

        Credential quarantined = registry.quarantine(
                "merchant-a-k1", 1);
        check(quarantined.state() == State.QUARANTINED,
                "Quarantine failed");

        // Retention not yet elapsed: hard purge blocked.
        try {
            registry.beginPurge("merchant-a-k1", 2, t + 3599);
            throw new AssertionError("Retention bypassed");
        } catch (IllegalStateException expected) {
            // PASS.
        }

        Credential pending = registry.beginPurge(
                "merchant-a-k1", 2, t + 3600);
        check(pending.state() == State.PURGE_PENDING,
                "Not marked pending");

        // Vault outage leaves purge outcome uncertain:
        // stays PURGE_PENDING and auth was already blocked since REVOKED.
        vault.unavailable = true;
        try {
            vault.destroyAll(path1);
            throw new AssertionError("Purge outage was ignored");
        } catch (IllegalStateException expected) {
            // PASS: no unverified PURGED state.
        }
        vault.unavailable = false;
        check(registry.get("merchant-a-k1").state()
                == State.PURGE_PENDING, "Purged prematurely");

        // Destroy fake active material, verify absent, retain tombstone.
        vault.destroyAll(path1);
        check(!vault.contains(path1),
                "Fake secret material still present");
        Credential purged = registry.confirmPurged(
                "merchant-a-k1", 3, vault);
        check(purged.state() == State.PURGED,
                "Tombstone not persisted");
        expect(verify(first, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // k2 ACTIVE keeps working after k1 is purged.
        Request replacement = sign(
                "merchant-a-k2", "1767225600", n2,
                "{\"amount\":100000}", k2);
        expect(verify(replacement, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.ACCEPT);

        // Vault outage prevents ACTIVE key from verifying.
        vault.unavailable = true;
        expect(verify(replacement, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAVAILABLE);
        vault.unavailable = false;

        // Registry unavailable must fail closed.
        registry.unavailable = true;
        expect(verify(replacement, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.UNAVAILABLE);
        registry.unavailable = false;

        // Stale timestamp with valid HMAC is still rejected.
        Request stale = sign(
                "merchant-a-k2", "1767225299", n1,
                "{}", k2);
        expect(verify(stale, registry, vault,
                new LocalReplayStore(), fixed, true),
                Decision.STALE);

        // Revocation does not break old tag mathematically; policy rejects.
        byte[] correctTag = hmac(first, k1);
        check(MessageDigest.isEqual(
                correctTag, decode(first.signature())),
                "Fixture HMAC changed unexpectedly");

        System.out.println(
                "PASS: credential deletion / HMAC / revoke / purge");
    }
}
```

Save with exact filename `CredentialDeletionDemo.java` and run with JDK 17+:

```bash
javac CredentialDeletionDemo.java
java CredentialDeletionDemo
```

If all assertions pass, the program prints:

```text
PASS: credential deletion / HMAC / revoke / purge
```

**Verification note:** This code is an educational sample; do not claim it was compiled/tested on a workspace, DB, or production Vault cluster. STEP 4 instructions do not require running builds or STEP 6 Content QA loops.

### 14.3. What the Demo Does NOT Prove

1. **No real HTTP server:** method, authority, path, query, and `Content-Type` are constants inside `canonical()`. Production must extract actual fields from an HTTP adapter and reject duplicate security headers before mapping them.
2. `Registry` uses `ConcurrentHashMap` in one JVM: does not guarantee instant credential revocation across pods/regions, durability, RBAC policies, admin approvals, or SQL/outbox behavior.
3. `SecretStore` deletes only a fake record; it **does not** execute Vault KV v2 version/metadata destruction, backup rotation, cache invalidation, or physical media sanitization.
4. `confirmPurged` reads the fake store and updates the fake registry; this **is not a distributed transaction**—production requires reconciliation workflows when state can shift between read and update.
5. `LocalReplayStore` blocks nonces within one JVM only; production requires a shared atomic store with consistency/durability and `T+P+margin` retention.
6. Rechecking the registry post-HMAC narrows races yet **cannot prove zero post-revoke admissions**. That requires explicit fencing/linearization.
7. `boolean authorized` does not replace checking principal/action/resource/tenant. An `ACTIVE` credential has no default permission to create payments.
8. `Arrays.fill` on a `byte[]` copy is best-effort; it cannot guarantee erasing all copies across the JVM, JCA providers, heap dumps, or clients.
9. Test keys/timestamps/nonces are **public fixtures**, never usable to provision real credentials.

## 15. How Should Deletion APIs Format Responses?

An administrative interface should show **accurate state**, never equating "request accepted" with "everything destroyed everywhere."

```json
{
  "credentialId": "cred-merchant-a-001",
  "keyId": "merchant-a-k1",
  "state": "REVOKED",
  "revision": 16,
  "revocationCommitted": true,
  "revocationEffectiveAcrossVerifiers": "PENDING_CONFIRMATION",
  "purgeState": "NOT_STARTED",
  "operationId": "admin-op-123"
}
```

A response once purging completes within the runbook scope could look like:

```json
{
  "credentialId": "cred-merchant-a-001",
  "keyId": "merchant-a-k1",
  "state": "PURGED",
  "revision": 19,
  "activeSecretStoreMaterial": "ABSENT_CONFIRMED",
  "backupCopies": "SUBJECT_TO_BACKUP_RETENTION_POLICY",
  "tombstoneRetained": true
}
```

**Never return** raw Vault secrets, tokens, private backup locations, full request signatures, or unauthorized tenant data. Reading deletion status is itself an **admin authorization check**.

### Suggested HTTP Statuses

| Scenario | Applicable Response | Notes |
| --- | --- | --- |
| Revocation succeeds in control plane | `200 OK` / `202 Accepted` | State effectiveness accurately; do not claim all pods ACKed prematurely. |
| Asynchronous deletion accepted | `202 Accepted` + operation ID | Client can poll status; never report `PURGED` before confirmation. |
| Repeated call with same operation ID | Return prior operation state/outcome | Idempotency for admin requests. |
| Expected revision mismatch | `412 Precondition Failed` / `409 Conflict` | Never overwrite newer state. |
| Caller lacks admin permissions | `403 Forbidden` or policy-defined response | Never let an HMAC credential authorize purging itself. |
| Key ID never existed | `404` or enumeration-minimizing response | Per admin visibility policy. |
| Active retention/legal hold | `409` or specific policy error | Never hard purge prematurely. |
| Vault/control plane unavailable | `503` or operation pending | Fail closed; uncertain states must be reconciled. |

These statuses are **API design suggestions**, not a single universal HTTP standard for "credential deletion."

## 16. Race Conditions to Resolve in Production

### 16.1. Two Admins Revoke Concurrently

Two commands:

```text
Admin A: revoke k1, expectedRevision=15
Admin B: revoke k1, expectedRevision=15
```

With atomic compare-and-set, only one transition advances to `revision=16`. The other caller sees conflict/already-handled and never overwrites state with stale data.

### 16.2. Revocation Racing with Rotation

If a process transitions `k1 ACTIVE → VERIFY_ONLY` while an incident responder calls revoke, **`REVOKED` must win** per designed precedence. Never let a rotation job move `k1` back to `ACTIVE`/`VERIFY_ONLY` after revocation commits. Enforce state transition constraints + revision/fencing and event ordering.

### 16.3. Purge Racing with Backup Restore

Restoring an old backup may recreate the secret at the old Vault path after the system already marked `PURGED`. Reconcile registry/tombstones against restored state and **forbid verifying with that material**. Runbooks may require scanning/remediating restored stores.

### 16.4. Cache Refresh Racing with Deletion

A pod starts `loadSecret(k1)` while `k1` is `ACTIVE`; before Vault `GET` returns, the control plane revokes. If the pod publishes the stale cache entry post-revocation, it can resurrect the credential in its cache.

Enforce **revision/deny-epoch checks before publishing snapshots** and prior to admission; cache refreshes must never overwrite newer state with stale load responses.

### 16.5. Hard Purge vs. In-Flight Requests

If a request was already admitted pre-revocation, hard purging does not automatically roll back started side effects. Policy must define whether in-flight requests finish, cancel, or reconcile—especially for payments/outboxes/PSPs, avoiding indeterminate states.

## 17. Logging, Auditing, and Privacy During Credential Deletion

Never solve credential deletion by dumping the whole secret into audit logs "just in case we need to recover it later."

**Log:** actor/approval, access-controlled key ID, credential identity, state transitions, revision, deadlines, operation ID, Vault path descriptor, count of versions processed, cache results/ACKs, and UTC timestamps.

**Never log:** Base64/hex secrets, Vault tokens/AppRole SecretIDs, raw full signatures, payment bodies/PII, client tokens, or Vault Agent file contents.

### "Right to Erasure" and Auditing

A personal-data erasure request may mandate minimizing/anonymizing metadata, yet transaction record retention, security investigations, and regulatory retention vary by organization/jurisdiction. This lesson covers **credential lifecycle**, not legal counsel. Bring privacy/legal review into purge planning rather than defaulting to "wipe everything" or "keep forever."

### Never Assume "Vault Destroyed ⇒ Compliance Deletion Complete"

Destroying a key in an active Vault path does not prove backups, snapshots, exported secrets, client copies, and audit logs are scrubbed of sensitive data. Completing compliance deletion requires its own **defined scope and evidence**, not just a Vault HTTP 204.

## 18. Credential Deletion Test Matrix

Run these tests across unit level, database/Vault integration, and end-to-end through the gateway. Every secret used in tests must be a public fixture, never production keys.

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | Credential `ACTIVE`, valid HMAC, valid timestamp/nonce. | Authn passes; proceeds to replay/authz. |
| 2 | Credential `ACTIVE` yet bad HMAC. | Reject, do not claim nonce. |
| 3 | Unknown Key ID. | Reject, never guess Vault paths/other keys. |
| 4 | Valid HMAC yet stale timestamp. | Reject freshness. |
| 5 | Valid HMAC yet already-claimed nonce. | Reject replay. |
| 6 | Valid HMAC yet principal lacks tenant permissions. | Authorization denies, no business side effect. |
| 7 | Admin revokes `ACTIVE` credential with exact revision. | Commits `REVOKED` and new revision. |
| 8 | Revoke credential in `VERIFY_ONLY`. | `REVOKED`; stops verifying. |
| 9 | Revoke from `PREPARED` per policy. | Never activates key; moves to unusable state. |
| 10 | Two admins revoke with same expected revision. | One updates, the other gets conflict/already-handled. |
| 11 | Operator lacks revoke permission. | Admin authz rejects, registry unchanged. |
| 12 | Operator has revoke yet lacks purge permission. | Vault material destruction blocked. |
| 13 | Expired admin token or missing required MFA. | Reject admin request. |
| 14 | Revoke missing expected revision. | Reject or handle per idempotency/fencing contract. |
| 15 | Revoke targeting wrong tenant or ownership. | Leaves other tenant's key untouched. |
| 16 | Revoke succeeds while secret remains in Vault. | HMAC with old `K` rejected **by state**. |
| 17 | Revoke succeeds while verifier holds cached old secret. | Never `ACCEPT` past revoke-effective boundary. |
| 18 | Verifier partitioned from registry. | Fail closed or isolate per SLA. |
| 19 | Cache `hardExpiry` unelapsed during emergency revoke. | Invalidation/deny epoch blocks acceptance. |
| 20 | Cache load starts pre-revoke, publishes post-revoke. | Reject stale revision; never resurrect cache. |
| 21 | In-flight request passed HMAC pre-revoke. | Handled per admission/fencing policy; creates no bypass. |
| 22 | New request arrives post-revoke commit. | Rejected per consistency contract; never uses old `K`. |
| 23 | Rotation job updates `VERIFY_ONLY` after `REVOKED`. | Cannot overwrite revoke due to CAS/state transition rules. |
| 24 | Registry restores old `ACTIVE` backup. | Tombstone/revoke ledger detects rollback, prevents re-enabling. |
| 25 | Revoke state replicates eventually to region B. | Test exposes acceptance window; fix architecture. |
| 26 | Key ID reused during provisioning. | Unique tombstone blocks re-issuance. |
| 27 | Credential `PURGED` yet key ID re-provisioned. | Reject, preserve identity history. |
| 28 | Credential aliases share secret; only one alias revoked. | Test exposes bypass; stable credential identity revokes all aliases. |
| 29 | Registry key ID `k1` mis-mapped to Vault path `k2`. | Reject key binding; never verify with another `K`. |
| 30 | Verifier tries all KV versions on tag mismatch. | Test fails; must select exactly one credential/secret. |
| 31 | KV v2 soft-deletes latest version. | Never treat all versions/copies as hard-purged. |
| 32 | KV v2 soft-deletes versions `[1,2]`. | Versions have soft-delete semantics; undeletable per Vault policy. |
| 33 | KV v2 destroys selected versions. | Specified versions' material destroyed per API contract. |
| 34 | KV v2 deletes metadata path. | All versions/metadata scope handled per API contract. |
| 35 | Verifier workload tries calling Vault destroy. | ACL denies; read-only access only. |
| 36 | Authorized purge job receives HTTP-caller-supplied path. | Reject untrusted path; use registry mapping. |
| 37 | Retention deadline not yet reached. | Refuses transition to `PURGE_PENDING`. |
| 38 | Legal hold/forensics requires retaining material. | Skip hard purge per runbook; auth remains `REVOKED`. |
| 39 | Two purge jobs run on same credential, different revisions. | Idempotent checkpoints/fencing prevent overwrites. |
| 40 | Vault times out after destroy command. | Outcome uncertain, remains `PURGE_PENDING`. |
| 41 | Vault hard purge confirmed and active secret absent. | Marks `PURGED` under operation ID; retains tombstone. |
| 42 | Already `PURGED` yet backup restores Vault material. | Verifier still rejects via registry/tombstone. |
| 43 | Vault Agent file still contains secret post-purge. | Remediate per file/volume policy; Vault API alone insufficient. |
| 44 | Heap dump contains old secret. | Audit protections and dump retention/disposal. |
| 45 | Client still holds old secret after server purge. | Unusable for auth once revoked; guide client to purge/rotate local copy. |
| 46 | Redis replay store still holds `k1` nonces. | Retain per freshness retention; do not delete on credential deletion. |
| 47 | Deleting `k1` nonces early followed by stale-node resurrection. | Test exposes replay vulnerability; retain nonces for full TTL. |
| 48 | Payment idempotency record created under `k1`. | Retained per business SLA; `k2` retry creates no duplicate payment. |
| 49 | `POST` retry with `k2`, fresh nonce, old `Idempotency-Key`. | Authn `k2`, idempotency returns existing business outcome. |
| 50 | `k1` revoked yet request uses same idem key with cached response. | Never return cached response before passing fresh authn/authz. |
| 51 | Admin `DELETE` retried after timeout. | Idempotent operation ID; prevents uncontrolled duplicate jobs. |
| 52 | Admin purge response reports completed before Vault confirmation. | Test fails; distinguish `PENDING` vs. `PURGED`. |
| 53 | Purge retried after ambiguous response. | Reconcile Vault state, never roll back `REVOKED`. |
| 54 | Audit log contains `secret_b64` or Vault token. | Redaction/security test fails; revoke compromised material if exposed. |
| 55 | Tenant B calls tenant A's admin endpoint. | Authorization denies without leaking state/metadata. |
| 56 | Gateway rewrites HMAC request URI/body. | Signature mismatch or verify at exact trust boundary. |
| 57 | Gateway verifies then backend re-claims the same nonce. | Enforce one authoritative claim point, no double-claiming. |
| 58 | Duplicate HTTP `X-Key-Id` / `X-Nonce` / `Authorization`. | Reject ambiguous headers prior to merging. |
| 59 | Registry unavailable while verifying `ACTIVE` credential. | Fail closed, never guess acceptance. |
| 60 | Vault unavailable while verifying `ACTIVE` without trusted cache. | Fail closed; never fall back to hardcoded secret. |
| 61 | Secret exposed and emergency revocation issued. | Skip overlap; verifiers apply deny policy before new admissions. |
| 62 | Clock skew across regions. | Freshness, nonce TTL, and retention/deadlines checked against clock policy. |
| 63 | Purge retains tombstone while privacy erasure has different SLA. | Separate privacy/legal workflow with data minimization. |
| 64 | Payment/provider result committed pre-revocation. | Preserve business truth; reconcile properly. |
| 65 | Client validly signs with `K1` after `PURGED`. | Client can still compute tag, server **rejects** by state. |

### Assertions More Important Than HTTP Status

- Registry/tombstones **never** revert from `REVOKED`/`PURGED` to `ACTIVE` outside a dedicated custom design; disallowed in this lesson.
- Every revoke transaction carries audit/revision and cannot be overwritten by stale state.
- No verifier on the serving path accepts a revoked credential within the committed guarantee interval.
- Hard purge never runs prior to retention/legal checks.
- Vault timeouts **never** transition status to `PURGED`.
- Replay/idempotency and business audits are never deleted alongside key material.
- After backup restores or redeploys, old key IDs stay blocked by tombstones and old requests remain rejected.
- Other credentials of the same principal (`k2`) keep working within their permissions.

## 19. Troubleshooting "Key Deleted Yet Requests Still Succeed"

Check in order:

```text
01. Did admin call revoke, or only soft-delete a Vault KV version?
02. What state and revision is the primary registry currently holding?
03. Did revoke commit succeed? Are events/outboxes stuck?
04. Have any verifiers failed to ACK revocation/deny epoch?
05. Is the load balancer still routing traffic to stale pods?
06. Do caches, Agent templates, or heap memory still hold the old secret?
07. Are verifiers reading ACTIVE from a lagging read replica?
08. Is fallback code trying old KV versions or old keys?
09. Does the Key ID have another active alias sharing the secret?
10. Was the request admitted pre-revocation, or is it a brand-new admission?
11. Does the business gateway/backend have a route bypassing the HMAC verifier?
12. Were requests re-signed using credential k2 (rather than k1)?
13. Are logs misattributing principal due to untrusted forwarded headers?
14. Were Vault metadata/versions actually purged within runbook scope?
15. Did a backup restore resurrect the secret or registry row?
16. Were nonces wiped prematurely from the replay database?
17. Did the idempotency store replay a cached outcome or did business logic re-run?
18. Does the deletion job have unresolved audits/operation IDs or pending errors?
```

| Symptom | Primary Hypothesis | How to Verify |
| --- | --- | --- |
| Vault path soft-deleted, yet `k1` HMAC still passes. | Verifier caches key and registry still `ACTIVE`. | Check authoritative state, cache revision, admission point. |
| One region rejects, another accepts. | Revocation propagation / partition / replica lag. | Compare revisions/deny epochs, load balancer routing. |
| Right after purge, `k1` reappears. | Backup restore / re-provisioning / key ID reuse. | Inspect tombstones, audit history, CAS revisions. |
| Admin gets `202` and assumes full destruction finished. | Async job still pending. | Query operation state/step and Vault confirmation. |
| `k2` gets rejected after deleting `k1`. | Bad registry/path alias; shared secret path accidentally deleted. | Compare stable IDs, Vault paths/policies, rotation runbook. |
| `POST` retry post-rotation creates two payments. | Idempotency records deleted with `keyId` or wrongly scoped. | Inspect stable principal/operation/idempotency keys. |
| Key revoked yet new payment appears. | In-flight admission window or gateway/backend bypass. | Reconstruct timeline with epochs/fencing and business events. |
| Vault returns 404 while app throws 500. | Material purged while key stayed `ACTIVE` or config stale. | Compare credential state vs. KV path, fail-closed metrics. |

**Never fix this by re-enabling revoked secrets, accepting arbitrary key IDs, or disabling nonce checks.** Verify state, trust boundaries, and request admission timestamps.

## 20. Practical Exercises

### Exercise A — Write a Deletion State Machine

Design state transitions from `ACTIVE` to `PURGED` with `revision` and operation IDs. Describe when `VERIFY_ONLY` is allowed and when hard purge is blocked by retention.

**Pass criteria:** No transition accidentally flips `REVOKED` back to `ACTIVE`; delete job has checkpoints and fails closed.

### Exercise B — SQL Compare-and-Set + Tombstones

Using PostgreSQL with a credential registry table, write:

1. `UPDATE ACTIVE/VERIFY_ONLY → REVOKED WHERE revision = ?`.
2. Audit/outbox in the same transaction.
3. `UPDATE QUARANTINED → PURGE_PENDING` once retention expires.
4. Post-Vault confirmation, `UPDATE ... → PURGED` keeping `key_id` unique.

**Pass criteria:** Two concurrent admins suffer no lost updates; key IDs cannot be reissued post-purge.

### Exercise C — Distinguish Vault KV v2 Delete vs. Destroy

Given a path with three versions, design two runbooks: **soft delete for controlled recovery** and **hard purge post-retention**.

**Pass criteria:** Distinguish `data`/`delete`/`undelete`/`destroy`/`metadata`, verifiers revoke prior to deletion, purge privileges belong to a separate workload, and no claim is made that all backups/copies vanished from one Vault command.

### Exercise D — Test Stale Cache Across Two Regions

Simulate:

```text
Region A: revision=20, REVOKED
Region B: revision=19, ACTIVE
Network partition: B cannot fetch updates
```

Design authoritative checks or deny-epoch fencing. Measure the acceptance window before and after revocation is declared effective.

**Pass criteria:** If policy demands simultaneous cross-region revocation, never let B accept new requests without trusted state; fail closed or isolate B.

### Exercise E — HMAC Replay After Credential Deletion

Create a signed request with `K1` and valid timestamp. The first attempt claimed its nonce. Revoke `K1` and test:

- Replaying the exact same request.
- Signing a brand-new request with `K1` and a fresh nonce.
- Restoring `K1` Vault material without changing registry state.
- Issuing new `K2` and signing a valid request.

**Pass criteria:** All post-revocation `K1` attempts reject by state; `K2` works independently yet still undergoes nonce and authorization checks.

### Exercise F — Payment Retry After Rotation

The first payment was signed with `k1` and committed. The client retries under `k2` with the old `Idempotency-Key` and fresh nonce/timestamp/tag, while the system purges `k1`.

**Pass criteria:** The idempotency store scoped by principal/tenant/operation still returns the prior payment; business records are never deleted alongside `k1`, and `k1`'s key ID is never reissued.

## 21. Self-Check Questions

**Q1.** Why is deleting a secret in Vault before revoking the credential insufficient?

*Answer:* Verifiers may cache the secret while the registry still shows `ACTIVE`; they can keep verifying HMACs. You must block the credential at the decision point before purging material.

**Q2.** Do revoke and hard purge mean the same thing?

*Answer:* No. Revoke stops the credential from authenticating; purge deletes key material within storage/retention policy. The two steps carry different deadlines and requirements.

**Q3.** Does an old request's HMAC tag automatically become mathematically invalid when the key is revoked?

*Answer:* No. The HMAC remains mathematically valid given the same key and `bytesToSign`; the verifier must reject it via credential state policy.

**Q4.** If Vault KV v2 soft-deletes the latest version, are all copies of the secret guaranteed destroyed?

*Answer:* No. Earlier KV versions, caches, Agent files, backups, and client copies may remain. Soft delete can also be undeleted per policy.

**Q5.** Does KV record version 7 mean credential `k7`?

*Answer:* No. KV version tracks path history; credential key ID/version is defined by the control plane, and verifiers must never iterate through arbitrary KV versions.

**Q6.** Should the credential registry row be deleted once `PURGED`?

*Answer:* Not by default. Keeping a minimal tombstone prevents key ID reissuance, aids audit/restore checks, and prevents resurrection. Privacy metadata requires separate retention governance.

**Q7.** Once a revocation event is published yet one region hasn't received it, can you claim instant revocation?

*Answer:* No if that region keeps serving requests from a stale cache. You need consistent admission/fencing/ACKs or explicit bounded-staleness disclosures.

**Q8.** Does one state recheck right after HMAC completely eliminate races with revocation?

*Answer:* Not completely. Revocation can commit between the recheck and business admission. Guaranteeing zero post-revoke admission requires architectural linearization/fencing.

**Q9.** Why must `keyId=merchant-a-k1` never be reused after deletion?

*Answer:* It creates ambiguity across identity, audits, and caches/aliases, increasing recovery risks. Tombstones and unique IDs prevent reissuance.

**Q10.** If a Vault purge call times out, can the record be marked `PURGED`?

*Answer:* No. The outcome is ambiguous; leave `PURGE_PENDING`, reconcile material/versions under the operation ID, and retry safely.

**Q11.** Should the API verifier be given `destroy` permissions to clean up keys itself?

*Answer:* No. Verifiers only need scoped `read` permissions; purging is a separate admin task with narrow policy and approvals.

**Q12.** Should deleting credential `k1` delete `k1`'s replay nonce records?

*Answer:* Not automatically. Nonce retention tracks signed timestamp freshness and guards against replay if a stale node or unintended rollback occurs.

**Q13.** Why avoid deleting idempotency records when deleting `k1`?

*Answer:* Retries of the same business intent under `k2` still need the prior result. Early deletion risks duplicate payments.

**Q14.** If `k1` leaked, should it stay `VERIFY_ONLY` for a few days so clients migrate smoothly?

*Answer:* Not by default. Emergency revocation must prioritize stopping anyone holding `K1` from signing new requests. Overlap suits routine rotation post-risk-assessment.

**Q15.** Does Vault `destroy` erase the secret on client machines?

*Answer:* No. Clients hold their own copy of the shared key; the server must revoke the credential so that copy is rejected and instruct clients to purge/rotate locally.

**Q16.** Once an admin is authenticated, can they delete another tenant's credential?

*Answer:* No, unless the admin holds explicit policy permission over that tenant/credential. Authentication does not replace admin authorization.

**Q17.** How can a backup restore flip a `PURGED` credential back to `ACTIVE`?

*Answer:* Older backups retain pre-revocation registry/key material. Tombstones/revocation ledgers and monotonic state/epoch validation are required on restore.

**Q18.** Should a payment committed pre-revocation have its business record deleted?

*Answer:* Never merely due to credential deletion. Payment/business records and idempotency/audits have their own retention and reconciliation policies.

**Q19.** When `k2` is issued after `k1` deletion, does `k2` automatically inherit `k1`'s permissions?

*Answer:* No. `k2` must bind approved principal/tenant/scopes and undergo separate authorization checks; rotation is not privilege escalation.

**Q20.** What does fail-closed mean if the registry or status source is unavailable?

*Answer:* Refuse to accept requests when credential eligibility cannot be confirmed; never use hardcoded secrets or stale caches to bypass revocation status.

---

## References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC proves shared-secret possession, unaware of credential revocation.
- [RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests when validating signers/verifiers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method/authentication and authorization semantics.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standardized HTTP signature spec, distinct from the custom `CREDENTIAL-DELETE-V1` demo.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): encoding for HMAC tags and credential secrets.
- [HashiCorp Vault — KV v2 Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioned KV and soft-delete/destroy behavior.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data`, `delete`, `undelete`, `destroy`, and `metadata` endpoints.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): Vault ACLs and least privilege.
- [HashiCorp Vault — Audit](https://developer.hashicorp.com/vault/docs/audit): auditing access and metadata of secret operations.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle, compromise, destruction, and governance.
- [NIST SP 800-88 Rev. 1 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final): reference concepts for data destruction by media/sanitization scope; verify the applicable version at deployment.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 over secret bytes.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 of raw body and full tag byte comparison.
- [Oracle Java SE 17 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): CAS-style atomic `compute` **within one JVM**, not a distributed registry replacement.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): timestamp freshness and retention deadlines in tests.

**Key takeaway:** **Credential deletion is a workflow that revokes access first and destroys key material second.** Commit `REVOKED` with revision/audit, ensure all serving-path verifiers enforce deny/fencing within SLA, and only then quarantine and purge secrets from Vault with explicit retention, approvals, and recovery paths. `PURGED` does not mean secrets vanished from all backups, clients, or heaps; **keep tombstones preventing key ID reuse**, and never wipe replay/idempotency/business audits. An HMAC request carrying a valid tag under an old secret must still be rejected once the credential is revoked. **Authentication, replay protection, idempotency, and authorization remain independent control layers**, even throughout rotation and deletion.
