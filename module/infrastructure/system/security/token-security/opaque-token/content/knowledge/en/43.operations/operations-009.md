# Backup and Restore

## 1. Why Does Opaque Token Backup/Restore Require Special Discipline?

In OAuth 2.0 opaque access tokens, the Resource Server (RS) typically does not decode and verify the token itself like a signed JWT access token. The RS sends the token to the Authorization Server (AS) via **token introspection** per RFC 7662 to know whether the token is still active and retrieve metadata according to the system's contract. Therefore, token state, grants, refresh-token families, revocation, and policies at the AS are part of the **security control plane**.

A database incident, ransomware, region outage, or operational mistake can cause AS data loss. Backups help restore service, but restoring an old snapshot can create a severe risk: **tokens revoked after the snapshot timestamp can reappear in an active state** if the revocation history is rolled back.

Example:

```text
12:00:00  Backup AS database: token T is active
12:03:00  User/admin revokes T
12:05:00  AS records revocation
12:10:00  Database is lost
12:15:00  Restore snapshot from 12:00
12:16:00  Introspection reads restored row: active=true
```

If you only restore the database without replaying revocation events or applying a fencing mechanism, the AS may return `active=true` for T. The RS receives the trusted result from the AS and lets the request proceed. **A backup can restore availability while simultaneously breaking security correctness if the restored data is inconsistent.**

This lesson belongs to the **Operations** chapter, section **Backup and Restore**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The scope covers opaque tokens, introspection, scope, audience, expiration, revocation, caching, and resilience. The focus is operating AS and RS backup/restore so that expired/revoked tokens are not resurrected, refresh-token rotation state is not lost, and bearer credentials are not exposed.

> **Recovery invariant:** If the system cannot prove that revocation history and token state have been fully recovered, it must **fail closed** or invalidate in a controlled manner the tokens belonging to the uncertain data range. Do not use an old snapshot to automatically accept active tokens.

## 2. Learning Objectives

After this lesson, learners can:

1. Distinguish AS authoritative state from RS cache/runtime state.
2. Identify which tables, event streams, configurations, and secrets need to be backed up.
3. Design consistent database snapshots together with WAL/CDC/revocation logs.
4. Set RPO, RTO, retention, and backup frequency by risk tier.
5. Protect backups using encryption, immutable storage, separation of duties, and access control.
6. Plan backup/restore for HMAC lookup keys, encryption keys, TLS certificates, and AS Client credentials.
7. Explain why positive token caches must not be restored as authoritative active data.
8. Prevent revoked/expired tokens from being resurrected via revocation event replay, monotonic epoch/fencing, or full token generation invalidation.
9. Safely recover refresh-token family/rotation/reuse-detection state.
10. Handle scenarios where revocation history or key material is lost.
11. Design restore ordering, isolation, canary verification, and controlled traffic reopening.
12. Test active/inactive, expiry, audience, scope, tenant, revoked tokens, and AS caller authentication after restore.
13. Establish metrics, audits, alerts, and periodic restore drills.
14. Evaluate risks of split-brain, stale replicas, backup compromise, and rollback attacks.
15. Build a runbook with accountable owners, evidence, and rollback criteria.

**Example scope:** The AS uses a relational database and may use WAL/CDC or an append-only revocation event store; the RS has a local/L2 cache; secrets are managed by KMS/HSM or a secret manager. PostgreSQL/Redis details are implementation examples only, not requirements of the OAuth RFCs.

## 3. Roles and Data Flows Related to Backup

```mermaid
flowchart LR
    C[OAuth Client] -->|Issue / refresh| AS[Authorization Server]
    AS --> DB[(Authoritative token and grant DB)]
    AS --> RV[(Durable revocation ledger / WAL)]
    AS --> KMS[KMS / HSM / Secret Manager]
    RS[Resource Server] -->|POST introspection| AS
    RS --> L1[L1 in-memory cache]
    RS --> L2[(L2 distributed cache)]
    DB --> B[(Encrypted immutable backups)]
    RV --> B
    KMS --> KR[Protected key recovery process]
    IaC[Versioned config / IaC] --> B
```

The AS decides the token state and returns the introspection result. The RS uses that result for authentication, then checks scope, audience, and authorization policy. The backup plan must preserve the components that affect that decision.

### 3.1. The AS Is the Authoritative Source

The database/token store and revocation history at the AS (or a backing service trusted by the AS) are where active/revoked token status is decided. The RS cache is a copy with time and freshness limits and must not be used as an authoritative recovery source.

### 3.2. The RS Still Has Operational Data to Protect

The RS needs configuration for trusted issuer/introspection endpoint, client authentication, CA/truststore, authorization rules, route policy, and cache policy. These configurations should be versioned and redeployable; it is not necessary to back up process memory.

### 3.3. KMS/Secret Manager Has Its Own Recovery

Database backups are encrypted with a key. If the decryption key is lost, the backup is unusable. If the HMAC key used to look up token handles is lost, the AS may not be able to find records for a presented token. Therefore, key material recovery is a mandatory dependency, though recovery permissions must be separated.

## 4. What to Back Up?

| Component | Role | Back up? | Recovery Notes |
|---|---|---|---|
| Opaque token records/handle digests | Token lookup, active state, expiry, and metadata | Yes | Preserve integrity and schema version. |
| Grant/authorization records | Client, subject, consent, grant context | Yes | Restore consistently with token records. |
| Revocation records/events | Block revoked tokens | **Mandatory** | Must replay all events after snapshot or apply fencing. |
| Refresh-token family state | Rotation, reuse detection, revocation chain | **Mandatory** | Do not restore stale family state and then accept old refresh tokens. |
| Client registry | Client IDs, auth method, allowed grants/scopes | Yes | Store/back up secrets separately, not in plain text. |
| Scope/audience/resource policies | Permissions and resource binding | Yes | Keep policy version compatible with living tokens. |
| Signing/encryption/HMAC keys | Encryption, lookup, client auth, or token generation if used | Yes, via KMS/HSM | Do not embed plaintext keys in DB dumps. |
| TLS certificates/trust roots | AS/RS channel security | Plan required | Restore the correct chain, private key, and rotation state. |
| AS/RS configuration | Endpoint, timeout, cache, authorization, trust | Yes | Prefer versioned IaC/config + secrets references. |
| Audit events | Investigating issuance, revoke, admin actions | Per policy | Do not log raw access tokens/refresh tokens. |
| Redis positive cache | Derived verified snapshots | Usually no authoritative backup needed | Flush/rebuild; do not trust old snapshots. |
| RS in-memory cache/futures | Runtime optimization | No | Do not restore; restart creates clean state. |
| Logs/traces/metrics | Observability | Per separate retention | Redact token/secret/PII; do not treat logs as a token DB. |
| Deployment manifests/IaC | Rebuild AS/RS infrastructure | Yes | Version, review, and control changes. |

### 4.1. Backup Does Not Mean Copying Everything

Not all ephemeral data needs backup. In-flight futures, thread pools, connection pools, and local caches have no recovery meaning as authoritative state. Upon restart, they must be recreated fresh.

### 4.2. Raw Tokens Usually Do Not Need to Be Stored

A good design can generate high-entropy random tokens and store only a protected digest/lookup handle. Backing up that record is sufficient to introspect the token when the Client sends it again; **there is no need to reconstruct the raw token** from backup. Do not add raw bearer tokens to backups "just in case."

### 4.3. Do Not Back Up Tokens by Exporting Logs

Logs can miss transactions, lag on ingest, be truncated, or be redacted. They do not replace database backups/WAL/revocation ledgers. Audit logs support investigation, not recovery of token state unless specifically designed as an authoritative event store.

## 5. Distinguishing Authoritative State and Derived State

```mermaid
flowchart TD
    ASDB[AS authoritative token/grant state] --> INT[Trusted introspection result]
    REV[Durable revocation history] --> INT
    POL[Trusted issuer/aud/scope policy] --> INT
    INT --> SNAP[Verified snapshot]
    SNAP --> L1[L1 cache]
    SNAP --> L2[L2 cache]
    L1 --> DEC[Per-request authn]
    L2 --> DEC
    DEC --> AUTHZ[Per-request scope/tenant/object policy]
```

### 5.1. Authoritative State Must Have Backup/Recovery Evidence

If a token record says active while a revocation event already occurred in the event stream without being applied to the DB snapshot, the two sources are inconsistent. Recovery must have transaction/WAL/event replay rules to bring them to a safe state.

### 5.2. Cache Does Not Prove a Token Is Still Active

A cache snapshot is a verification result at a point in time, valid within an absolute deadline and policy. Restoring Redis from an old snapshot must not automatically turn those entries into current active evidence.

### 5.3. Tombstones Differ from Positive Cache

A known revoke tombstone may need to be retained longer than a positive snapshot, at least until no token/replica/cache can possibly accept that credential anymore. The durable revocation ledger should be independent of ephemeral cache eviction.

### 5.4. Do Not Restore In-Flight Operations

A future may have received `active=true` before the incident without completing for some waiters. After a process restart, that future cannot be trusted; re-verify from authoritative state after recovery.

## 6. Consistency Boundary: Database, WAL, and Revocation Events

A token lifecycle typically consists of multiple steps:

```text
Issue:
  create token record
  bind client/subject/grant
  store scope/audience/exp
  commit issuance

Revoke:
  append revoke event
  mark token/family inactive
  commit transaction
  publish invalidation to RS/cache
```

Backups must ensure the snapshot and log chain have a consistent boundary. If a DB snapshot is at transaction boundary T0, sufficient WAL/CDC/events are needed to replay up to recovery point T1.

### 6.1. A Single Database Snapshot Can Miss Events

If the DB and revocation stream are two different storage systems, backing up each at unsynchronized times can miss a revoke event or restore an event that does not correspond to the DB version. Use transaction IDs/LSNs/offsets/watermarks or a clearly designed consistency protocol.

### 6.2. Write-Ahead Log/PITR

With a relational database such as PostgreSQL, a base backup plus WAL archive enables point-in-time recovery to a target point. Continuity of WAL segments, the backup manifest, and the restore target timestamp must be verified. Do not declare PITR successful just because a base backup file exists.

### 6.3. Event Replay Must Be Idempotent

Revocation event replay may run multiple times during recovery retries. The consumer/state reducer must be idempotent by event ID/sequence; do not flip revoked back to active due to duplicate/out-of-order events.

### 6.4. Ordering Matters

If an issuance event has sequence 100 and a revoke event has 101, recovery must not apply event 100 after 101 in a way that overwrites the state to active. Use monotonic sequence/version and reject stale state transitions.

## 7. RPO, RTO, and Security Freshness

- **RPO (Recovery Point Objective):** the maximum amount of data loss acceptable upon recovery.
- **RTO (Recovery Time Objective):** the target maximum time to restore service.
- **Revocation freshness SLO:** the maximum time from authoritative revoke commit until all RSs no longer accept the token.
- **Key recovery objective:** the time needed to regain valid key material without lowering key security.
- **Integrity objective:** the ability to prove backups, WAL, and event chains have not been tampered with.

| Tier | Example RPO | Example RTO | Security Recovery |
|---|---:|---:|---|
| Critical admin AS | 0–1 minute | 15–30 minutes | Replay revocation, external epoch fencing, fresh-only. |
| Standard production AS | ≤5 minutes | ≤1 hour | Reconcile event log, flush RS positive caches. |
| Non-production | ≤24 hours | ≤1 day | Use test-only tokens/clients, no production secrets. |
| Audit archive | Per retention/legal policy | Per incident needs | Immutable integrity + restricted access. |

These numbers are **planning examples only**, not an OAuth standard or universal recommendation. If revocation cannot tolerate losing even a few minutes, a 5-minute async backup is insufficient; durable synchronous/near-real-time replication or an epoch invalidation strategy is required.

### 7.1. Database RPO Is Not Revocation RPO

A recent DB snapshot paired with an old revocation stream can still lose revoke events. Separately define the recovery points for **token state**, **revocation ledger**, and **refresh-token family**.

### 7.2. RTO Must Not Be Achieved via Fail-Open

If the AS has not recovered yet, protected APIs may return 503. Do not put the RS into a mode that accepts all bearer tokens just to make the RTO look good.

### 7.3. Availability and Security Correctness Are Joint Recovery Objectives

Recovering a healthy AS process while revoked tokens become accepted again is not a successful recovery. Release gates must check both service health and security invariants.

## 8. Designing Backup Schedule and Retention

A typical strategy:

- **Base/full backup:** scheduled appropriately for DB size and RTO.
- **Incremental/differential:** reduces time and storage if supported by the platform.
- **WAL/transaction log archive:** continuous or at short intervals for PITR.
- **Revocation event replication:** durable, near real-time, with offsets/sequence and retention.
- **Configuration/IaC snapshots:** every change reviewed/version-controlled.
- **KMS key metadata/backup:** per key management policy, with independent recovery access.
- **Restore drills:** periodic, and after changes to schema, DB engine, KMS, or revocation architecture.

### 8.1. Retention Is Not Based Only on Capacity

Keep backups long enough for the detection window, legal/incident requirements, and the ability to return to a known-good state. However, retention must not keep PII/secrets longer than policy allows; have lifecycle/crypto-erasure and access logging.

### 8.2. Backup Chains Must Have a Manifest

Each backup set should record: backup ID, source cluster, DB/schema version, snapshot time, WAL start/end LSN, revocation event watermark, key version references, checksum/signature, encryption metadata, and completion status.

### 8.3. Protecting Against Ransomware/Attackers Who Compromised the AS

If an attacker has permission to delete backups along with the database, recovery is gone. Use immutable/WORM storage, separate accounts/projects, separate credentials, MFA/approval, and backup deletion protection.

### 8.4. Do Not Keep All Backups in the Same Failure Domain

If the DB, backup object store, KMS, and audit log are in the same region/account and an incident wipes everything out, the backup is useless. Separate regions/accounts according to the threat model and test cross-region restore.

## 9. Backup Encryption and Key Management

Backups contain token metadata, grant relationships, subject references, and Client configuration; they must be encrypted at rest and in transit. Envelope encryption typically uses a DEK for data and a KEK in KMS/HSM to protect the DEK.

```mermaid
flowchart TD
    D[AS backup data] --> DEK[Data encryption key]
    DEK --> ENC[Encrypted backup object]
    KEK[KEK in KMS/HSM] --> WRAP[Wrapped DEK]
    WRAP --> ENC
    ENC --> STORE[Immutable backup storage]
    KMSB[Protected KMS recovery / key escrow] --> KEK
```

### 9.1. Distinguishing the Keys

| Key | Role | Recovery Concern |
|---|---|---|
| Backup KEK | Unwraps DEK to decrypt backup | If KEK is lost, backup cannot be read. |
| DEK | Encrypts a backup/object | Must have wrapped DEK and key metadata. |
| Token lookup HMAC key | Looks up opaque handle digest | Losing the key may prevent the AS from mapping raw tokens to records. |
| Token encryption key (if used by design) | Decrypts token/reference payload | Requires key version and controlled rotation. |
| AS Client secret/private key | RS authenticates when calling introspection | Restore or rotate in coordination with the RS. |
| TLS private key/certificate | Protects AS/RS channel | Trust chain/expiry/hostname must be valid. |
| DPoP/mTLS client private keys | Sender-bound proof/client auth if managed by AS/Client | Do not export/back up in violation of key ownership policy. |

### 9.2. Lost HMAC Lookup Key

If the AS stores `HMAC(K, token)` and uses K to find records, losing K can render all opaque tokens unlookupable. K cannot be reconstructed from the digest. Recovery must retrieve the old key version from KMS/escrow or invalidate tokens depending on that key and require re-auth/re-issue.

### 9.3. Versioned Key Rotation

Each record/key lookup needs to know the key version or have a mechanism to try a controlled set of key versions. Backup/restore must preserve this metadata and must not use a new key to misinterpret old digests.

### 9.4. Do Not Put Plaintext Keys in SQL Dumps

KMS references, wrapped keys, and key version metadata can be backed up by design. Plaintext private keys/client secrets require a separate recovery workflow, least privilege, and audit; do not bundle them into the same convenient archive.

### 9.5. Compromise Differs from Loss

If a key is lost with no signs of compromise, key recovery can restore it according to procedure. If a key is compromised, do not restore the old key to continue trusting it; rotate/revoke, update trust, and assess token/session exposure.

## 10. Specific Data in an Opaque Token Record

A minimal record might contain metadata like:

```text
token_handle_digest
lookup_key_version
issuer_id / authorization_server_id
client_id
subject_reference
grant_id
token_kind
issued_at
expires_at
revoked_at / state
scope_set
audience_set
tenant_binding (if trusted by AS)
refresh_family_id (if applicable)
security_epoch
created_at / updated_at
```

This is a **logical model**, not a mandatory RFC schema. Depending on the AS, some fields may live in separate grant/client/family tables.

### 10.1. Token Handle Digest

Do not store raw tokens if unnecessary. Digest lookup must be collision-resistant/keyed by design; backups preserve exact bytes, collation/encoding, and key version.

### 10.2. Scope and Audience Must Have Semantics

Do not merely back up a JSON string and treat all policy versions as equivalent. Changes in scope naming, audience canonicalization, and resource mapping can cause old tokens to be interpreted differently after restore. Store the schema/policy version and maintain migration compatibility.

### 10.3. Expiration and Time Source

`expires_at` uses trusted time/UTC. Restoring a backup to an older database must not roll the clock backward and make expired tokens active again; always compare current time against expiry rather than relying only on a state field.

### 10.4. Refresh Token Family

Refresh rotation typically requires storing the current token hash, family/session, previous-token reuse markers, revocation/compromise status, and version. If a restore lacks reuse markers, an old refresh token may be accepted again. When state is uncertain, invalidate affected families.

## 11. Database Backup: Full, Incremental, and Transaction Logs

A production DB strategy typically combines:

- **Base/full backup:** a consistent baseline at a point in time.
- **Incremental/differential backup:** changes since the base/previous backup depending on the engine.
- **WAL/binlog/transaction log archive:** supports PITR and preserves commit ordering.
- **Backup manifest:** checksum, LSN/offset range, schema version, source cluster, timestamp, key versions.
- **Restore validation:** restore into an isolated environment, run integrity checks and security probes.

### 11.1. PostgreSQL Example

PostgreSQL physical backup can use `pg_basebackup` combined with WAL archive; logical backup can use `pg_dump`/`pg_restore` for certain migration/portable restore purposes. Choose the method based on RPO/RTO, database size, extensions, replication architecture, and PITR requirements.

```bash
# MINH HỌA: chạy trong backup automation với quyền phù hợp.
pg_basebackup \
  --host="$AS_DB_HOST" \
  --username="$BACKUP_ROLE" \
  --pgdata="$BACKUP_STAGING_DIR" \
  --format=plain \
  --wal-method=stream \
  --checkpoint=fast
```

This is an illustrative example, not a copy-paste command to run immediately: authentication, TLS, destination, retention, permissions, WAL archive, and backup manifest must be configured properly for the environment. Do not put passwords on the command line/process list or shell history; use a secret manager/`.pgpass` with appropriate file permissions or a supported workload identity mechanism.

### 11.2. Physical Backup and Logical Dump Are Not Equivalent

A physical base backup keeps data at the storage engine level and typically supports PITR via WAL; a logical dump represents schema/rows, suitable for portability, but requires checking transaction consistency, sequences, extensions, and restore time. Do not take an isolated logical dump and pretend it is a full disaster-recovery strategy.

### 11.3. Verify Backup Completion

A backup job succeeds only when all required artifacts, WAL ranges, manifests, encryption, and remote uploads are complete and checksums verify. "Command exit code 0" at the first step does not prove the entire backup chain is usable.

### 11.4. Backup Consistency Across Multiple DBs

If token records, client registry, and revocation ledger reside in multiple databases, create a snapshot barrier/consistent offsets. Record each source watermark clearly; if a consistent atomic snapshot is not possible, a reconciliation/replay protocol must exist.

## 12. Revocation Ledger: The Anti-Rollback Source

Revocation is security state that must survive every restore. An append-only ledger can be designed:

```text
event_id
issuer_id
token_handle_digest / family_reference
event_type = TOKEN_REVOKED | FAMILY_REVOKED | CLIENT_DISABLED
event_sequence
committed_at
actor_reference
reason_code (bounded)
schema_version
signature/checksum (if required by architecture)
```

### 12.1. Append-Only Is Not Automatically Immutable

If the same admin can modify/delete the event store, "append-only" is merely a convention. Use access separation, retention lock/WORM, or integrity chaining/signatures per threat model; audit deletion/retention changes.

### 12.2. Do Not Record Raw Tokens in the Ledger

Use a protected token reference/digest or opaque internal token ID; keep reason codes bounded. Do not record Bearer tokens, refresh tokens, private keys, or full subject PII.

### 12.3. Event Ordering

An event with a sequence lower than the current token/family version must not overwrite newer state. Deduplicate by event ID and sequence; handle gaps/out-of-order events by replay or quarantine, never silently skip.

### 12.4. Revocation Propagation

AS DB commit and RS cache invalidation events may not occur simultaneously. Backups must preserve both durable source events and outbox/CDC offsets so publishing can resume after restore. Do not use transient Redis pub/sub messages as the sole durable revocation ledger.

## 13. Transactional Outbox and CDC

If the AS updates token state and emits a revoke event, a common approach is **transactional outbox**:

```mermaid
sequenceDiagram
    autonumber
    participant AS as AS service
    participant DB as AS database
    participant Relay as Outbox relay
    participant Bus as Durable event bus
    participant RS as RS/cache invalidation

    AS->>DB: BEGIN
    AS->>DB: UPDATE token SET revoked=true
    AS->>DB: INSERT revocation_outbox(event_id, sequence)
    AS->>DB: COMMIT
    Relay->>DB: Read committed outbox
    Relay->>Bus: Publish idempotent event
    Bus-->>RS: Revoke/invalidate snapshot
    RS-->>Bus: Acknowledge/advance offset
```

### 13.1. Why Is Outbox Important?

If the DB commit succeeds but the process crashes before publishing, the revoke event is not lost because the outbox row lies within the same transaction. After restore, the relay continues publishing unprocessed outbox rows.

### 13.2. Backup Must Include Outbox and Relay Checkpoints

Restoring the DB while dropping outbox rows can lose invalidations; restoring wrong bus offsets can skip events. Preserve event IDs, sequences, consumer offsets, and idempotency semantics.

### 13.3. Event Bus Is Not the Token Database

The bus serves propagation; the AS authoritative token state must still return accurate introspection. The RS must not allow access merely because it has not received a revoke event yet; cache freshness policy still bounds staleness.

## 14. Preventing Token Resurrection with Recovery Epoch/Fencing

If you cannot prove that **all revocation events** after the snapshot have been completely replayed, the safe option is to invalidate the entire token generation within the uncertain data range.

One model:

```text
Each issued token record includes:
  security_epoch = E

AS has current security_epoch = E

On uncertain restore:
  external recovery control plane advances current epoch to E+1

Introspection accepts a record only if:
  record.security_epoch == current_security_epoch
  AND record is active
  AND not expired
  AND resource policy passes
```

### 14.1. Epoch Must Not Be Rolled Back with the DB

If `current_security_epoch` resides inside the same old snapshot that gets restored, it reverts to E and ceases to act as fencing. Store the recovery epoch in an **independent, strongly protected, monotonic control plane**, or have a new recovery generation issued by a system that does not roll back with the DB.

### 14.2. Token Records Must Not Be Bulk-Updated to the New Epoch

If a restore job automatically updates all token records from E to E+1, old tokens become valid again. Old records keep the old epoch; the current AS only accepts the new epoch for tokens issued after the recovery fence.

### 14.3. Invalidating All Tokens Impacts Users

Old access tokens will become inactive and Clients must obtain new tokens via an allowed valid grant/refresh flow or re-authenticate. This is an intentional availability cost to avoid accepting credentials with uncertain state.

### 14.4. Epoch and Token Families

Refresh-token families also need a generation/version attached. Do not let an old refresh token from a previous epoch be used to mint new tokens after restore if family state/reuse history is no longer trustworthy.

### 14.5. What If Revocation Log Replay Is Complete?

The current token generation can be kept if snapshot consistency, WAL/CDC/event replay to a sufficiently fresh watermark, and verified integrity are proven. An epoch bump is a fallback when history is incomplete, not a requirement to log everyone out after every backup restore.

## 15. How Can Restoring an Old Database Lose New Tokens?

Example with snapshot T0 and outage T1:

| State at T0 (snapshot) | Event after T0 but before outage | After restoring T0 without replay |
|---|---|---|
| Token A active | A revoked | A risks becoming active again. |
| Token B does not exist yet | B issued | B has no record, introspection usually inactive. |
| Refresh family C active | C rotated, old token marked used | Old refresh token may be accepted again if stale family is restored. |
| Client D enabled | D disabled/compromised | D may become enabled again. |
| Scope policy v4 | v5 removes permission | Token/policy may be interpreted under the old policy. |
| HMAC key version 3 | Rotate to version 4 | A restore lacking version/key mapping may fail lookup. |

### 15.1. Lost Issuance Is Not Equivalent to a Resurrected Token

Token B issued after the snapshot may have no record so the AS returns inactive; the Client needs to refresh/reissue. This is an availability/session continuity issue, not the same class of risk as revoked token A becoming active again.

### 15.2. Stale Refresh Family Is More Severe Than a Lost Access Token

If state before rotation is restored, an old refresh token can be reused. With refresh token rotation/reuse detection, state rollback can disable detection. Logs must be replayed or affected families invalidated via epoch.

### 15.3. Client Registry Rollback

Restoring Client D to enabled can reopen a Client that was disabled due to compromise. Client status/security events also need a ledger/replay/fencing, not just token rows.

## 16. Backup/Restore of Refresh-Token Rotation and Grant State

A refresh token is a longer-lived credential than an access token in many systems. Backups must preserve:

- Refresh token handle/digest and key version.
- Token family/session identifier (protected reference).
- Current/previous token sequence and rotation version.
- Reuse-detection markers, revoked/compromised family state.
- Client, grant, subject, consent, and scope binding.
- Expiry/absolute session deadline.
- Revocation events/outbox and event sequence.

### 16.1. Do Not Restore "Last-Used" Backward in Time

If state before a refresh is restored, the old refresh token can look unused. When history is missing, revoke the family/force re-auth per risk tier; do not silently drop reuse detection.

### 16.2. Atomic Rotation

Issuing a new refresh token and marking the old token used/revoked must be an atomic transition or have a durable event/transaction protocol. Backups need to capture a consistent commit boundary; never restore only half of a transition.

### 16.3. User Logout and Administrative Revoke

Logout may revoke a family or session. Administrative revoke/compromise may need to revoke all tokens/grants. Backup/replay must preserve event semantics, not just a boolean token row.

## 17. Redis/L2 Cache Backup: Why Usually Flush on Restore?

Redis/L2 cache may contain positive verified snapshots, negative inactive entries, revocation tombstones, lock metadata, and ephemeral coordination. Restoring an old Redis snapshot can:

- Restore a positive active entry whose TTL expired or that was revoked.
- Lose tombstones received after the snapshot.
- Restore lock/future ownership with no corresponding process anymore.
- Reset TTL when data is reloaded.
- Cause pods to simultaneously trust stale cache.

### 17.1. Treat Positive Cache as Disposable

After DR, flush the positive cache and require AS re-verification, or allow only snapshots proven eligible by policy. The safe default choice is **not restoring positive cache**.

### 17.2. Durable Revocation Tombstones Must Not Be Dropped

If Redis is only an ephemeral projection, rebuild tombstones from the authoritative revocation ledger/event stream. If the system stores tombstones solely in Redis, that is an architecture gap; move them into durable authoritative storage.

### 17.3. Do Not Restore In-Flight Coordination

Do not back up/restore single-flight maps, distributed locks, or futures as token state. After restart, every operation must start fresh with bounded admission and trusted AS verification.

### 17.4. Negative Cache Can Also Be Discarded

Negative cache is just an optimization for confirmed inactive; it can be rebuilt from the AS. Do not turn stale negative cache caused by an AS outage into permanent denial after restore.

## 18. Backup of RS Configuration and Deployment Artifacts

The RS may need to restore:

- Trusted issuer/AS alias and introspection URI.
- Introspection Client auth method (secret reference, mTLS, private_key_jwt).
- CA trust roots, certificate chains, hostname verification policy.
- HTTP client pool, connect/read/overall timeout, and retry budgets.
- Token validation decorators: audience, issuer, token kind, tenant binding.
- Scope-to-authority mapping and default-deny route/method rules.
- Cache eligibility/TTL/revocation invalidation configuration.
- DPoP/mTLS sender constraint validation settings if applicable.
- Actuator/metrics/tracing privacy and access controls.
- Deployment/IaC manifests, policy versions, and rollback artifacts.

### 18.1. Prefer Declarative Config

IaC/Git versioning + review + signed deployment artifacts help rebuild the RS consistently. Do not store plaintext secrets in Git/backup archives.

### 18.2. Restore Must Not Downgrade Security Policy

If an old backup config used `permitAll`, disabled audience validation, or overly wide timeout/cache TTL, restore must pass security review and policy version gates. "Restoring to how it was before the incident" does not mean restoring a configuration that was superseded due to a security incident.

### 18.3. Secret Reference and Secret Value

Config backups should reference secret version/name; secret manager/KMS has its own backup/access recovery. Verify exact versions and permissions upon restore; do not print values into startup logs.

## 19. Overall Restore Order

```mermaid
flowchart TD
    A[Declare incident; protected APIs fail closed] --> B[Fence old AS writers / avoid split brain]
    B --> C[Select known-good signed backup + manifest]
    C --> D[Recover KMS keys and verify decrypt access]
    D --> E[Restore DB into isolated environment]
    E --> F[Apply WAL/CDC to target recovery point]
    F --> G[Replay revocation/client/family events]
    G --> H{Is history complete and consistent?}
    H -->|Yes| I[Keep valid token epoch after verification]
    H -->|No| J[Advance external recovery epoch; invalidate uncertain tokens]
    I --> K[Integrity and security validation]
    J --> K
    K --> L[Restore AS config and trusted client auth]
    L --> M[Flush RS positive caches and restart stale processes]
    M --> N[Canary introspection and authorization probes]
    N --> O{All security and service gates pass?}
    O -->|No| P[Keep protected traffic closed; investigate]
    O -->|Yes| Q[Gradually reopen traffic]
```

### 19.1. Isolate Before Recovery

The old primary must be fenced from write traffic before restore/new primary opens. Two AS writers can emit conflicting token/revoke states, causing split-brain. Network/DNS/load balancer failover must no longer route to the old writer.

### 19.2. Do Not Open Traffic Merely When Health Endpoints Turn Green

`/health` can only prove process/dependency health at liveness/readiness level. Probes for active/inactive/revoked introspection, expiry, wrong audience, scope, and Client caller authentication are required.

### 19.3. Canary Before Full Traffic

Route only a small amount of synthetic/approved traffic, checking p95/p99, 401/403/503, AS load, revoke freshness, cache rebuild, and event propagation. Expand gradually according to gates.

## 20. Step-by-Step Restore Runbook

A DR procedure can follow this sequence. Operators need an owner/approver, incident record, and evidence for each gate.

1. **Declare incident:** classify outage, integrity compromise, or ransomware; protected APIs remain fail-closed.
2. **Fence old writers:** cut write access of the old AS primary, schedulers/workers, and automatic replication promotion that could create split-brain.
3. **Select backup:** verify backup ID, source cluster, time, manifest, checksums, signatures, and WAL/CDC ranges.
4. **Recover KMS:** restore decryption access and required key versions via dual control; verify no key compromise.
5. **Restore isolated DB:** restore into a network/namespace not serving production traffic.
6. **Apply transaction logs:** replay WAL/binlog to the approved recovery target.
7. **Reconcile revocation:** replay revoke/client/family events to watermark; verify sequence gaps and pending outbox.
8. **Apply recovery fence:** if history is incomplete, advance external epoch and invalidate uncertain tokens/families.
9. **Validate database:** schema, referential integrity, unique constraints, sequences, row counts, event continuity, and backup integrity.
10. **Restore AS config:** issuer, endpoints, client auth method, key versions, TLS/trust, scopes/audiences, and policy version.
11. **Start isolated AS:** introspection only for test/canary callers, public issuance not yet opened.
12. **Run security probes:** synthetic active, inactive, expired, revoked, wrong audience, insufficient scope, wrong caller credential.
13. **Flush RS caches:** clear old positive snapshots/locks/futures; restart/reload pods per rollout plan.
14. **Verify event propagation:** outbox/CDC relay operational, RS cache invalidation receiving new sequences.
15. **Canary traffic:** only a slice of approved traffic; check authn/authz correctness, p95/p99, 401/403/503, and AS load.
16. **Re-enable issuance/refresh:** only when token generation/family state is trustworthy; if epoch bumped, Clients need refresh/re-auth.
17. **Gradually reopen:** expand per traffic gates, keeping rate limits and fail-closed policy.
18. **Close incident:** record actual RPO/RTO, revocation gap, evidence, owners, and regression tests.

### 20.1. Separate "Database Restored" from "AS Safe to Serve"

The database may have finished restoring while event replay, key recovery, epoch fencing, or security probes are still pending. Readiness for introspection must reflect **security-ready**, not merely database-connected.

### 20.2. Do Not Enable Issuance Before State Is Trustworthy

If issuance opens while revocation history is not yet reconciled, new tokens may be issued in a state of unknown generation. Keep issuance/refresh in maintenance mode; revoke/compromise events need a protected durable path during the incident.

### 20.3. Do Not Let RS Fall Back to Old Local Positive Cache

During DR, an AS outage + RS cache hit can cause APIs to still return 200 with a stale active token. Only use verified snapshots if freshness policy and revocation continuity prove they remain valid; otherwise, flush/deny.

## 21. PostgreSQL Recovery Example: Checking Manifest and PITR

A physical backup restore typically requires:

- Complete base backup.
- Continuous WAL archive from checkpoint/base to the recovery target.
- Compatible PostgreSQL version/extensions.
- `backup_label`, tablespace mapping, and recovery configuration per version.
- Key material/permissions to decrypt the backup.
- Approved and recorded recovery target.

```bash
# MINH HỌA: kiểm tra backup directory theo PostgreSQL version hỗ trợ.
pg_verifybackup "$AS_BASE_BACKUP_DIR"

# Restore/PITR thực tế phụ thuộc version, archive_command,
# restore_command, recovery.signal và recovery_target_time/LSN.
# Chỉ thực hiện trong isolated restore environment.
```

This is an operational illustration, not a command to run in the lesson. Consult the PostgreSQL documentation for the exact version. `pg_verifybackup` checks backup consistency at the level supported by the tool; it does **not** prove external revocation history has been fully replayed or that KMS keys are valid.

### 21.1. PITR Target Must Be Chosen Deliberately

Recovering to just before corruption may be better than restoring the latest copy modified by an attacker. However, choosing a target too old widens the revocation/issuance gap. Combine the forensic timeline with event watermarks.

### 21.2. Logical Restore

`pg_restore` from a custom-format dump may suit database migration/partial restore. Check sequences, ownership, grants, extensions, triggers, constraints, and transaction ordering. Do not treat partial table restore as a consistent token system if related tables are not restored together.

### 21.3. Do Not Promote Two Primaries

Before opening the new AS primary, the old primary must be fenced via the network/storage/cluster control plane. A DNS switch alone may not stop the old writer from still writing data.

## 22. Reconciling Revocation Events After a Snapshot

Suppose a backup manifest records:

```text
database snapshot LSN = 0/AB120000
revocation event watermark = 8000
outbox watermark = 7800
bus consumer offset = 7900
```

These values are illustrative only. Restore must determine which events committed before/after the snapshot and which events were published/acknowledged.

### 22.1. Replay to a High-Water Mark

Select a high-water mark proven to be durable. Apply events in sequence/transaction order, idempotently by event ID. Do not take "the latest offset seen on a replica" if the replica lags or has not committed.

### 22.2. Gaps Must Halt the Recovery Gate

If sequences 8001 and 8002 are missing while 8003 is present, do not silently advance. Locate the events from a durable archive/replica; if impossible, apply an epoch fence/invalidate affected token families/client scopes.

### 22.3. Consumer Offsets Are Not the Sole Source of Truth

An offset may show the consumer read a message, not prove the AS database applied the state correctly. Rebuild projections from authoritative events or verify the corresponding DB state.

### 22.4. Replay Must Not Re-Issue

Revocation event replay only changes state/invalidation; it does not issue new access tokens/refresh tokens. Issuance is a separate operation that must be controlled after recovery.

## 23. Recovery Epoch: Implementation Details and Limitations

One implementation places `recovery_generation` in an independent control plane:

```text
Current generation in protected control plane: 42

Token T issued before incident:
  record.security_epoch = 42

Restore loses complete revoke history.
Recovery operator advances generation:
  current generation = 43

Introspection:
  T.security_epoch (42) != current (43)
  => active=false / token rejected

New token U issued after service resumes:
  record.security_epoch = 43
  => eligible for normal validation
```

### 23.1. The Control Plane Must Have Strong Access Control

Advancing the generation has a system-wide logout impact; it requires dual approval, an audit event, idempotency, and protection against rollback. Do not make the AS DB snapshot the only place storing the current value.

### 23.2. Introspection Must Enforce the Epoch

Merely recording an epoch field without comparing it against the current trusted epoch protects nothing. Enforcement must sit inside the AS authoritative decision path before returning `active=true`.

### 23.3. Epoch Does Not Replace All Revoke Events When History Is Complete

A global epoch bump also invalidates unrevoked tokens, creating session disruption. Use full replay if possible; bump when there is security-meaningful uncertainty.

### 23.4. Per-Client/Per-Family Generation

Blast radius can be bounded with per-issuer/per-client/per-family epochs if the architecture supports it and state mapping is trustworthy. Do not design a per-tenant bypass for an attacker or unverified client.

### 23.5. Clock Cutoff Fallback

If there is no epoch but a trusted recovery cutoff exists, all tokens issued before the cutoff can be rejected by policy. Ensure `issued_at` is trusted and not client-controlled; this is a broad invalidation, not an exact replay of revocation history.

## 24. Restoring Redis/L2 Cache Safely

Default procedure:

```text
1. Start RS with positive-cache reads disabled.
2. Flush L1 local caches and all in-flight maps/futures.
3. Flush or namespace-rotate L2 positive cache.
4. Rebuild durable revoke tombstones from AS ledger/events.
5. Start introspection with bounded concurrency and rate limits.
6. Gradually enable cache writes only after verified AS responses.
7. Confirm cacheNotAfter <= token exp and revocation freshness budget.
```

### 24.1. Namespace Rotation

A new cache namespace can be created per recovery generation so old entries are never read again. However, the old namespace still needs to be deleted/expired per retention/security policy, retaining no raw tokens.

### 24.2. Redis Restore Can Cause a Cache Stampede

When the cache is empty, all pods introspect simultaneously. Warm up with a synthetic/safe strategy, per-token single-flight, bounded AS concurrency, and rollout waves; do not import stale positive snapshots just to avoid a stampede.

### 24.3. Redis Locks Must Not Be Treated as Proof

A restored lock key may point to a dead owner process or an expired lease. Discard old locks; new distributed locks need leases/fencing and deadlines and must never decide whether a token is active.

### 24.4. Cache TTL Must Not Be Reset

If a snapshot had 2 seconds left before restore but restore serialization creates a 60-second TTL, the token can remain active past its deadline. Use an absolute timestamp/deadline, or flush.

## 25. Key Recovery: Restore Exact Versions, Do Not Downgrade Trust

Key recovery needs to separate:

1. **Backup encryption keys:** sufficient to decrypt artifacts.
2. **Token lookup HMAC keys:** sufficient to map presented tokens to records.
3. **AS caller credentials:** RS can authenticate to the introspection endpoint.
4. **TLS keys/certificates:** verify endpoints and protect the channel.
5. **Signing keys if AS uses them for ID tokens/other artifacts:** separate from opaque access token handle design.

### 25.1. Key Escrow Is Not a Convenient Plaintext Copy

KMS/HSM recovery must follow quorum/dual control, hardware boundaries, and auditing. Do not send private keys via ticket/chat or store them inside the same database dump.

### 25.2. Rotation After Compromise

If a key is compromised, restoring the old key to "restore compatibility" can continue allowing an attacker to forge/hold access. Rotate keys, revoke affected credentials, update client trust, and invalidate affected tokens.

### 25.3. Client Secret Rotation Coordination

An AS restore may contain an old client secret version while the RS already rotated to a new secret. Use a secret manager version/time-bounded overlap protocol, monitor introspection caller 401s, and do not turn them into user-token inactive verdicts.

### 25.4. TLS Truststore Rollback

Restoring an old truststore may lack new CAs or trust removed CAs. Check certificate validity, hostname, pinning/trust policy, and certificate revocation; do not use trust-all to bypass.

## 26. AS Recovery Tests: Mandatory Probes

| Synthetic probe | Expected AS result | Expected RS/API outcome |
|---|---|---|
| Active access token with valid issuer/audience/scope | `active=true` | 200 if object/tenant policy permits. |
| Revoked access token | `active=false` | 401 invalid_token. |
| Expired token | Inactive or expiry metadata per AS contract | Not authenticated. |
| Unknown token | `active=false` | 401; do not disclose token existence details. |
| Wrong audience | Active may be true at AS | RS resource validation rejects. |
| Wrong scope | Active may be true | 403 insufficient_scope. |
| Disabled client | Inactive or contract-defined rejection | Do not issue/refresh/accept tokens per policy. |
| Used/rotated refresh token | Reuse detection | Do not issue new tokens; family response per policy. |
| AS caller wrong credential | HTTP 401/403 from AS | Dependency/config failure; do not negative-cache bearer. |
| AS unavailable | Timeout/5xx | RS fails closed if no eligible verified snapshot exists. |
| Old epoch token | AS current generation mismatch | Inactive/rejected. |
| New post-recovery token | Active per current generation | Normal authorization. |

### 26.1. Test Both the API and the Introspection Endpoint

Do not call only the AS internal API. Send raw synthetic Bearer tokens to an RS protected route through the real filter chain to prove the RS uses the right trusted AS bean, cache namespace, and audience/scope validators.

### 26.2. Do Not Use Production Tokens in Restore Drills

Create synthetic Clients/subjects/tokens with short TTLs containing no PII; revoke them through the test flow. Do not export raw access tokens into backup test reports.

### 26.3. Test Client Refresh/Re-Auth

If the recovery epoch invalidates tokens, test that the Client receives 401, refreshes/re-authenticates per grant policy, rotation is atomic, and there is no refresh storm when many API requests expire at once.

## 27. Split-Brain and Replication Lag

An AS failover can open a new primary while the old primary still accepts writes. Two places can issue conflicting logical sequences, or one side records a revoke while the other returns active.

### 27.1. Fencing the Old Primary

Use cluster quorum/lease/fencing tokens, storage/network isolation, or platform-specific mechanisms. DNS/traffic routing must coordinate but is not sufficient alone if the old process still has write access.

### 27.2. Replication Lag

Replica lag causes introspection to read stale state after a revoke. If read replicas are used, policy must guarantee read-after-revoke consistency, route critical operations to the authoritative source, or use an invalidation/epoch mechanism.

### 27.3. Restoring from a Replica Is Not Better by Default

A replica may lag or have already replicated corruption/deletion. Choose the recovery source based on known-good backups, integrity, transaction logs, and forensic evidence.

### 27.4. Rejoining the Old Region

Before the old region returns, reconcile generation/sequence, flush caches, fence stale DB writers, and verify no old active snapshots remain. Do not let an old node automatically join service discovery with unverified state.

## 28. Backup Security: Encryption, Immutability, and Separation of Duties

Backups must resist different threats:

- **Confidentiality:** encryption at rest/in transit, restricted decrypt.
- **Integrity:** checksums/signatures/manifests, protected WAL/event chain.
- **Availability:** offsite/cross-region copies, immutable retention.
- **Ransomware:** backup credentials separated from production admin, deletion lock.
- **Insider threat:** dual control, least privilege, audit, approval.
- **Supply chain:** signed deployment artifacts, schema/version manifests.
- **Privacy:** minimize PII, retention/deletion, restricted audit data.

### 28.1. Separate Backup Account

The backup writer should not have permission to delete immutable snapshots or modify KMS key policies alone. A recovery operator does not need standing permission to read all production secrets.

### 28.2. Immutable Backups

WORM/object lock can prevent overwrite/deletion during the retention window; however, expiry/legal hold, storage costs, and recovery permissions must be tested. An immutable backup can still contain corrupted data; keep multiple generations and known-good points.

### 28.3. Backup Integrity

Checksums detect corruption, and signatures/manifests verify authenticity. Only trust artifacts from the trusted backup pipeline; do not restore an archive just received from an unknown source.

### 28.4. Restore Access Logging

Log who requested decryption, download, restore, database promotion, epoch advancement, and traffic reopening. Audit logs must live in an independent failure domain and contain no raw tokens/secrets.

## 29. Retention, Data Minimization, and Privacy

Opaque token records may link to subjects/clients/grants. Backup retention must comply with privacy/legal policies and data classification.

### 29.1. Deleting Data Across All Backups

A deletion/retention expiry request can be difficult to apply immediately to immutable backups. Design retention horizons, deletion tombstones, crypto-erasure/key scoping, and restore-time deletion replay; after restore, data that had to be deleted must not be resurrected if policy requires it.

### 29.2. Minimal Token Metadata

Back up only fields needed for introspection/audit/legal obligations. Do not store raw access/refresh tokens, request bodies, full Authorization headers, or secrets in audit snapshots.

### 29.3. Restore Must Replay Deletion Events

If data subject/client deletion occurred after the snapshot, deletion/tombstone events must be replayed before the system serves requests. If full deletion history cannot be proven, isolate the dataset and handle it per the privacy recovery policy.

### 29.4. Logs and Metrics Have Different Retention

Do not use long log retention as an excuse to store token details. Observability data should be redacted, aggregated, and given short/separate retention by purpose.

## 30. Schema Migration and Backup Compatibility

The AS database schema may change between backup and restore.

### 30.1. Restore Into the Right Engine/Schema Path

Record DB engine/version, extension versions, collation, encoding, schema migration version, and application compatibility range in the manifest.

### 30.2. Do Not Run Migrations Blindly on Backups

Restore in isolation first, and verify migration ordering/idempotency. Migrations can drop critical fields like token epoch, key version, or refresh reuse markers if migration scripts are buggy.

### 30.3. Backward/Forward Compatibility

New AS code must read restored old data per contract; otherwise, migrate data in an isolated environment and run introspection/security tests before canary.

### 30.4. App Rollback Does Not Roll Back Security State

If rolling back an application binary, do not automatically roll back the database/revocation events/epoch. Schema compatibility and security generation must remain decoupled.

## 31. Observability for Backup/Restore

Suggested operational metrics:

| Metric/measurement | Purpose |
|---|---|
| `as_backup_last_success_timestamp` | Detect overdue backups. |
| `as_backup_age_seconds` | Age of the latest backup. |
| `as_backup_duration_seconds` | Track completion time. |
| `as_backup_bytes_total` | Data volume/spikes. |
| `as_wal_archive_lag_seconds` | Transaction log archiving lag. |
| `as_revocation_watermark_lag` | Gap of durable/replayed event sequence. |
| `as_backup_integrity_failures_total` | Checksum/signature/manifest failures. |
| `as_restore_drill_last_success_timestamp` | Most recent restore drill. |
| `as_restore_duration_seconds` | Actual RTO. |
| `as_restore_epoch_current` | Current recovery generation (bounded/safe representation). |
| `as_token_epoch_mismatch_total` | Number of tokens invalidated by epoch fence. |
| `as_refresh_family_recovery_failures_total` | Refresh family state that could not be verified. |
| `rs_positive_cache_flush_total` | Cache flushes after restore. |
| `rs_introspection_unavailable_total` | AS dependency failures. |

### 31.1. Do Not Put Token IDs Into Metrics

Metrics use only counters/gauges/timestamps and bounded labels such as `cluster`, `region`, `backup_type`, `result`. Do not use raw tokens, digests, subjects, emails, or arbitrary tenant IDs.

### 31.2. Alert on Freshness and Integrity

- No successful backup within the target interval.
- WAL/CDC gap or revocation watermark lag exceeds budget.
- Backup signature/checksum mismatch.
- KMS decrypt test fails.
- Restore drill overdue or RTO exceeds objective.
- Unexpected epoch rollback/mismatch.
- RS cache still holds positive entries after restore fence.
- Protected traffic opened before security probes.

### 31.3. Metrics Do Not Replace Restore Drills

A 1-minute backup age does not prove you can restore in 15 minutes. You must actually restore, replay logs, recover keys, and run probes.

## 32. Restore Drills and Game Days

A practice schedule:

- **Monthly:** verify manifests, checksums, KMS decrypt, and backup freshness.
- **Quarterly:** restore isolated AS database + WAL, verify schema and introspection.
- **Quarterly/half-year:** full regional DR with RS canary, Redis flush, and event replay.
- **After key rotation:** test restoring old/new key versions and AS caller authentication.
- **After schema migration:** test backup compatibility/restore.
- **After revocation architecture change:** test event replay, tombstones, and epoch fencing.
- **Before major release:** run recovery tabletop with on-call, security, and DB/KMS owners.

The schedule is an example; choose based on risk, compliance, service criticality, and operational capacity.

### 32.1. Drills Must Use Synthetic Data

Use synthetic tokens in active/inactive/revoked/expired states, test Client credentials, and test subjects. Do not copy production bearer tokens into staging.

### 32.2. Measure Actual RTO

Start when the incident is declared and end when protected traffic serves according to policy, not just when the DB process starts. Record each phase: key recovery, DB restore, WAL replay, revocation replay, probes, cache rebuild, canary.

### 32.3. Measure Actual RPO

Compare lost transaction/event watermarks against authoritative event history. A 1-minute database RPO with a 10-minute revocation event loss is still a failure if the revocation SLO is tighter.

### 32.4. Drills Must Include Failure Injection

Test missing WAL segments, unavailable KMS, corrupted manifests, out-of-order revoke events, old primary still reachable, and stale Redis snapshots. The runbook must stop traffic at the right gate rather than operating on "best effort."

## 33. When Should All Tokens Be Invalidated?

Global invalidation is a safe option but carries a blast radius. Consider it when:

- Revocation history is lost or cannot be proven complete.
- The HMAC lookup key is compromised/lost and unrecoverable.
- The token database has corruption affecting active/revoked state.
- Client registry/grant state rollback could allow old permissions to resurrect.
- Epoch/generation metadata is inconsistent.
- There is evidence an attacker modified state or the backup source is untrusted.

### 33.1. Choosing the Invalidation Scope

You can invalidate an entire issuer, a single client, a grant family, or a token generation if the boundary is accurately proven. If the exact affected scope is unknown, choose a broader scope rather than keeping uncertain tokens.

### 33.2. User Impact

Clients will receive 401 and must refresh/re-authenticate per policy; this may trigger a login/refresh storm. Prepare capacity, retry coordination, and communications, but do not weaken invalidation just to avoid support tickets.

### 33.3. Do Not Let the Epoch Roll Back

The bumped epoch must be written in the independent control plane and checked by probes. If an old AS node returns with an old epoch, it must be fenced from traffic.

### 33.4. Invalidation Does Not Replace Key Compromise Response

If a private key/client secret is compromised, rotate/revoke the credential and assess token issuance after the compromise timestamp. Simply bumping the access-token epoch does not revoke an exposed client credential.

## 34. When Can Existing Tokens Be Preserved After Restore?

Only when sufficiently strong evidence exists:

1. Consistent snapshot/transaction boundary.
2. Continuous WAL/CDC/event log to the recovery target.
3. Revocation/client/family events replayed to a verified watermark.
4. Key versions intact and uncompromised.
5. Token expiry/issuer/audience/scope semantics not rolled back.
6. Refresh rotation/reuse markers complete.
7. Old writers fenced; no split-brain.
8. RS positive caches flushed/revalidated or holding proof of eligibility.
9. Canary tests for active/inactive/revoked/expired/wrong-aud pass.
10. Security owner approves the evidence.

If any critical invariant is not met, keep protected traffic closed or apply an invalidation fence.

## 35. Failure Modes and Responses

| Failure | Consequence | Response |
|---|---|---|
| Missing WAL segment | Cannot PITR to target | Select another backup or epoch-invalidate the uncertain range. |
| Revocation stream gap | Revoked tokens may resurrect | Stop traffic, recover events, or bump epoch. |
| KMS key unavailable | Cannot decrypt backup | Recover KMS via quorum; do not bypass encryption. |
| HMAC key lost | Opaque handles cannot be looked up | Recover key version or invalidate tokens. |
| Stale Redis snapshot | Old positive cache | Flush/namespace-rotate, rebuild from AS. |
| Old AS writer alive | Split-brain | Fence network/storage/cluster, not just DNS. |
| Stale replica promoted | Revoke lag | Reconcile authoritative ledger/epoch before traffic. |
| Refresh family rollback | Reuse detection bypass | Revoke affected families/epoch, require re-auth. |
| Client registry rollback | Disabled Client re-enabled | Replay client status events/fence. |
| Config rollback | Audience/deny policy weakened | Restore reviewed policy version, test default deny. |
| Backup corrupted/tampered | Integrity untrusted | Reject artifact, choose known-good immutable copy. |
| Private key compromised | AS/Client trust compromised | Rotate/revoke, invalidate affected tokens, audit. |

## 36. Case Study A — Restoring an Old Database Makes a Revoked Token Active Again

### 36.1. Context

The AS backup at 12:00 recorded T as active. Admin revoked T at 12:05. The AS primary lost data at 12:10. Operations restored the 12:00 snapshot and opened introspection traffic without replaying the revocation ledger.

### 36.2. Symptoms

The RS sent T; the AS returned HTTP 200 `active=true`. Protected APIs began accepting T again even though revocation had been confirmed before the outage.

### 36.3. Root Cause

The database snapshot was treated as the entire truth. Revocation events after the snapshot were lost; the RS trusted the AS introspection result. There was no recovery epoch/tombstone fencing.

### 36.4. Remediation

- Close protected traffic/fail closed.
- Recover durable revocation events/WAL/CDC after the snapshot.
- If completeness cannot be proven, bump the external recovery epoch and invalidate the old token generation.
- Flush RS positive caches, restart stale nodes.
- Probe a synthetic revoked token via AS and raw Bearer via RS.
- Record the incident and add a regression test for stale active resurrection.

### 36.5. Lesson

**Never treat an old database snapshot as proof that a token is still active.**

## 37. Case Study B — Revocation Event Stream Has a Gap While Backup Dashboard Stays Green

### 37.1. Context

Both the backup job and DB snapshot succeeded. The event bus consumer offset recorded 9,000, but archived revocation events only reached 8,950; 50 events were missing. The dashboard monitored only backup age and DB success.

### 37.2. Symptoms

After restore, some tokens/families/clients revoked within the missing sequence range might not be reapplied. There was no checksum failure because the event segment was missing rather than corrupted.

### 37.3. Root Cause

The backup manifest did not include the revocation watermark/continuity, or sequence gaps were not alerted. "DB backup success" was mistaken for "security state recoverable."

### 37.4. Remediation

- Record DB snapshot LSN, outbox watermark, event sequence, and archive range in the manifest.
- Halt the restore gate when a gap exists.
- Recover events from an independent replica/archive.
- If unrecoverable, invalidate the affected scope/families or global epoch based on uncertainty.
- Add alerts for watermark lag/gaps and missing-event injection to restore drills.

### 37.5. Lesson

**The RPO of the revocation ledger must be measured separately, not inferred from the database RPO.**

## 38. Case Study C — Refresh Token Rotation Rolled Back

### 38.1. Context

Refresh family F in the snapshot recorded refresh token R1 as current. After the snapshot, the Client used R1 to refresh; the AS issued R2 and recorded R1 as used. An outage occurred. Restoring the old snapshot returned R1 to unused state.

### 38.2. Risk

An attacker holding a copy of R1 could try refreshing again. Reuse detection might fail to notice because of state rollback. The AS could mint additional refresh/access tokens in violation of family security semantics.

### 38.3. Remediation

- Replay durable refresh rotation/reuse events.
- If family history is incomplete, revoke F or invalidate the family epoch.
- Require re-auth/refresh per policy.
- Test old refresh token reuse after DR.
- Clients need single-flight refresh to avoid creating a parallel refresh race themselves.

### 38.4. Lesson

**Refresh-token family state is security state, not a cache that can be reconstructed from access token records.**

## 39. Case Study D — Lost HMAC Lookup Key Prevents All Tokens From Being Introspected

### 39.1. Context

The AS stores an HMAC digest of the opaque handle for lookup. The database backup was intact, but HMAC key version 3 in KMS was not backed up/escrowed. The primary KMS region experienced an outage.

### 39.2. Symptoms

The AS received raw tokens but could not compute a digest matching the record. Introspection could return inactive/unknown or an internal error, depending on implementation; Clients received 401/503.

### 39.3. Root Cause

Backup focused only on data and forgot key lifecycle. Digests cannot be reversed to recover the key.

### 39.4. Remediation

- Recover the exact HMAC key version from KMS/HSM recovery.
- If the key is permanently lost, invalidate token records depending on that key and reissue/re-auth.
- Do not switch to an unkeyed hash and treat it as equivalent.
- Test decrypt/lookup key recovery before declaring a backup usable.

### 39.5. Lesson

**Backing up ciphertext and digests without backing up the key recovery path is not a recoverable backup.**

## 40. Case Study E — Redis Snapshot Restores Stale Positive Cache

### 40.1. Context

RS L2 Redis was backed up hourly. A token T was revoked after the snapshot. During DR, operations restored the Redis snapshot to avoid a cache cold-start.

### 40.2. Symptoms

Some RS pods read the active positive cache snapshot for T and permitted access before AS introspection was called. The cache TTL may have been reset by the restore process.

### 40.3. Root Cause

Derived cache was treated as an authoritative token store. Revocation tombstones after the snapshot did not exist in the Redis restore.

### 40.4. Remediation

- Disable cache reads during recovery.
- Flush/rotate L1/L2 positive cache namespaces.
- Rebuild durable tombstones from the AS ledger.
- Re-enable cache writes after the AS is trusted and security probes pass.
- Test restoring an old cache snapshot with a revoked synthetic token.

### 40.5. Lesson

**Cache restores performance; it must not restore old access permissions.**

## 41. Case Study F — Two AS Primaries Accept Writes Simultaneously After Failover

### 41.1. Context

DNS shifted traffic to AS region B, but AS region A was not fenced and still had Clients connecting directly. A received revoke T, while B kept writing active state from an old replica.

### 41.2. Symptoms

Introspection results differed by endpoint/region. The RS could receive `active=true` at B after A had already revoked.

### 41.3. Root Cause

Failover only changed routing without revoking the old writer's lease/quorum or fencing storage access. Token state entered split-brain.

### 41.4. Remediation

- Fence the old writer at the network/storage/cluster layer.
- Select a single authoritative primary/quorum.
- Reconcile DB/ledger sequences and bump the epoch if state cannot be determined.
- Flush caches across regions and run canary probes across all AS aliases.
- Block the old region from rejoining until reconciliation finishes.

### 41.5. Lesson

**DNS failover is not fencing; only one authoritative writer is permitted to decide token state.**

## 42. Case Study G — Restoring Old Config Weakens Audience and Default-Deny

### 42.1. Context

AS DB restore succeeded, but RS deployment restored an old config from before adding the audience validator and `anyRequest().denyAll()`. The new API `/api/v2/admin/**` was not matched as intended.

### 42.2. Symptoms

A token active at AS with audience Billing was accepted by RS Documents on the new route or an overly broad fallback route.

### 42.3. Root Cause

Configuration was restored by "last backup," not by approved security policy version. Database state and deployment policy were out of sync.

### 42.4. Remediation

- Restore the reviewed IaC/config version.
- Validate exact issuer/audience, scope mapper, and default-deny rules.
- Run raw Bearer integration tests for both new and old routes/methods.
- Open traffic only when the policy version is approved by the security owner.

### 42.5. Lesson

**Restoring availability must not roll back upgraded security policies.**

## 43. Case Study H — Restore Drill Mis-Measures RTO and Skips Security Readiness

### 43.1. Context

The runbook recorded a 10-minute RTO because the DB process started after 10 minutes. However, 25 additional minutes were needed to replay revocation, recover KMS keys, flush RS caches, and run probes before protected APIs were safe.

### 43.2. Mistake

RTO ended at "database connected" rather than "protected service serving per security policy." There was no synthetic revoked-token test.

### 43.3. Remediation

- Define RTO end-to-end up to security-ready traffic.
- Measure each phase separately.
- Add active/inactive/revoked/expired/wrong-audience probes.
- Include cache flush, epoch fence, and event propagation in the timeline.
- Game days must have an approval gate to reopen traffic.

### 43.4. Lesson

**A fast restore that has not guaranteed revocation/authorization correctness is an incomplete restore.**

## 44. Backup and Restore Test Matrix: 100 Scenarios

This matrix is a suggested regression/DR test suite. Each row does not necessarily map to a separate test method; group parameterized/unit/integration/E2E tests along appropriate boundaries. Use synthetic tokens/clients/subjects, never production bearer credentials.

| # | Group | Scenario | Mandatory Outcome |
|---|---|---|---|
| 1 | Backup | Full backup succeeds. | Manifest, checksum, source/time/version recorded. |
| 2 | Backup | Backup job fails midway. | Do not mark backup set usable. |
| 3 | Backup | Missing WAL segment. | PITR continuity gate fails. |
| 4 | Backup | WAL archive slower than RPO. | Freshness/RPO breach alert. |
| 5 | Backup | Incremental without base. | Restore chain rejected. |
| 6 | Backup | Backup checksum mismatch. | Artifact quarantined/rejected. |
| 7 | Backup | Invalid manifest signature. | Do not restore artifact. |
| 8 | Backup | Backup object overwritten. | Immutable storage/access policy detects it. |
| 9 | Backup | Backup deletion credentials exposed. | Separation of duties/retention lock keeps copies safe. |
| 10 | Backup | Restore from known-good older backup. | Provenance and recovery target recorded. |
| 11 | Consistency | DB snapshot and revoke ledger share watermark. | Cross-store consistency verified. |
| 12 | Consistency | Outbox row committed but publish has not occurred. | Relay replays event after restore. |
| 13 | Consistency | Event sequence has a gap. | Recovery halts or applies epoch fence. |
| 14 | Consistency | Duplicate revoke event. | Idempotent replay, state remains accurate. |
| 15 | Consistency | Out-of-order active/revoke events. | Sequence/fencing prevents stale active overwrite. |
| 16 | Consistency | Bus offset ahead of DB apply. | Do not treat offset as proof; reconcile state. |
| 17 | Consistency | Revocation event lies after snapshot. | Replay or invalidate token generation. |
| 18 | Consistency | Client disabled after snapshot. | Disabled state replayed/fenced. |
| 19 | Consistency | Scope policy updated after snapshot. | Approved policy version restored. |
| 20 | Consistency | Recent database backup paired with old ledger. | Do not open traffic on mismatch. |
| 21 | Token state | Token active at snapshot, no later revoke. | Active only after integrity/context validation. |
| 22 | Token state | Token revoked after snapshot. | Does not become active again after restore. |
| 23 | Token state | Token issued after snapshot. | Unknown/missing record must not fabricate active. |
| 24 | Token state | Token expired during downtime. | Reject per current time after restore. |
| 25 | Token state | Token record missing required audience. | Reject per contract, do not assume allow. |
| 26 | Token state | Token record belongs to another issuer. | No cross-issuer lookup/acceptance. |
| 27 | Token state | Token scope policy changed. | Old scope must not be widened. |
| 28 | Token state | Token record has old epoch. | Reject if recovery generation was bumped. |
| 29 | Token state | HMAC digest bytes/encoding differ. | Lookup failure detected; no hash fallback. |
| 30 | Token state | Raw token appears in backup. | Privacy/security scan fails. |
| 31 | Refresh | Refresh token rotated after snapshot. | Old token reuse not accepted. |
| 32 | Refresh | Refresh family revoked after snapshot. | Family state replayed or invalidated. |
| 33 | Refresh | Reuse marker missing. | Family revoked/re-auth per policy. |
| 34 | Refresh | Atomic rotation transaction captured mid-flight. | Consistent recovery target; no partial accept. |
| 35 | Refresh | User logged out after snapshot. | Logout/revoke event replayed. |
| 36 | Refresh | Client credential disabled. | Client does not revert to enabled. |
| 37 | Key | Backup KEK unavailable. | Restore halts; do not bypass encryption. |
| 38 | Key | HMAC lookup key version lost. | Recover key or invalidate affected tokens. |
| 39 | Key | Key rotation across backup generations. | Correct key version mapping. |
| 40 | Key | Client secret rotated after snapshot. | AS/RS credential versions coordinated. |
| 41 | Key | TLS cert expired/CA revoked. | Trust probe fails, no trust-all. |
| 42 | Key | Private key compromise. | Rotate/revoke, do not restore compromised key. |
| 43 | Key | KMS region unavailable. | Quorum/DR key recovery operates. |
| 44 | Key | Restored key metadata missing alias/version. | Key validation fails before serving. |
| 45 | Key | Plaintext private key present in SQL dump. | Security scan detects and handles incident. |
| 46 | Cache | Old Redis positive snapshot restored. | Flush/namespace-rotate, do not serve stale active. |
| 47 | Cache | L1 memory cache from old process. | Do not restore; process starts clean. |
| 48 | Cache | In-flight future serialized/restored. | Discarded, verification runs again. |
| 49 | Cache | Distributed lock owner already dead. | Stale lock not treated as verification proof. |
| 50 | Cache | Cache TTL reset upon restore. | Absolute deadline/flush prevents extension. |
| 51 | Cache | Revocation tombstone resides only in Redis. | Architecture gap detected; durable ledger required. |
| 52 | Cache | Negative cache from AS timeout. | Not retained as confirmed inactive. |
| 53 | Cache | Cache cold-start stampede. | Bounded concurrency/single-flight protects AS. |
| 54 | Cache | Cache key contains raw token. | Security/privacy test fails. |
| 55 | Cache | Old namespace after epoch bump. | Unreadable from new generation. |
| 56 | Restore | Restore isolated DB. | Does not serve production traffic before gates. |
| 57 | Restore | Old primary still able to write. | Fencing test fails, new primary does not open. |
| 58 | Restore | WAL replay to target. | LSN/time verified. |
| 59 | Restore | Revocation replay completes. | High-water mark/sequence gap check passes. |
| 60 | Restore | Recovery epoch bump. | Old tokens inactive; new issuance uses new epoch. |
| 61 | Restore | Epoch stored in same rollback DB. | Test detects rollback vulnerability. |
| 62 | Restore | Restore job bulk-updates old records to new epoch. | Security regression fails. |
| 63 | Restore | AS starts while KMS key is missing. | Not security-ready; no traffic. |
| 64 | Restore | AS health green, revoked probe fails. | Protected traffic remains closed. |
| 65 | Restore | RS cache not flushed. | Canary detects stale positive entry. |
| 66 | Restore | RS uses old introspection endpoint. | Trusted endpoint/config check fails. |
| 67 | Restore | AS caller secret mismatch. | AS HTTP 401/403 classified as dependency failure. |
| 68 | Restore | Canary active/inactive/expired probes. | Expected results pass before traffic. |
| 69 | Restore | Wrong audience/scope probe. | RS denies correctly. |
| 70 | Restore | Traffic opened before security approval. | Recovery gate blocks deployment. |
| 71 | DR | RPO measures DB but omits revocation events. | RPO report rejected as incomplete. |
| 72 | DR | RTO ends when DB starts. | RTO definition corrected to security-ready. |
| 73 | DR | KMS restore not rehearsed. | Drill incomplete. |
| 74 | DR | Cross-region restore. | Data, keys, events, and trust validated. |
| 75 | DR | Backup with replicated corruption. | Known-good generation selected. |
| 76 | DR | Ransomware deletes primary and backup in same account. | Separate immutable backup controls tested. |
| 77 | DR | Restore drill uses production tokens. | Privacy/security violation, test blocked. |
| 78 | DR | Missing WAL injected. | Runbook halts or fences uncertain tokens. |
| 79 | DR | Old region rejoins. | Epoch/sequence/cache reconciled before service discovery. |
| 80 | DR | AS outage during recovery. | RS fails closed; no stale positive fallback. |
| 81 | Privacy | Subject deletion after snapshot. | Deletion tombstone replayed before serving. |
| 82 | Privacy | Backup retention expired. | Lifecycle deletion/crypto-erasure policy applied. |
| 83 | Privacy | Token/secret in audit logs. | Redaction scan fails. |
| 84 | Privacy | Backup download by unauthorized operator. | IAM/audit alert and access denied. |
| 85 | Privacy | Restore audit logs stored in same failure domain. | Resilience review identifies gap. |
| 86 | Schema | DB engine version differs. | Compatibility gate/isolated migration. |
| 87 | Schema | Migration drops security_epoch. | Migration test fails. |
| 88 | Schema | Missing extension/collation. | Restore validation fails before traffic. |
| 89 | Schema | Logical dump missing sequences/grants. | Integrity test detects incomplete restore. |
| 90 | Schema | App rollback attempts DB rollback. | Security state/epoch not rolled back. |
| 91 | Monitoring | Backup age exceeds objective. | Alert fires. |
| 92 | Monitoring | Revocation watermark lag exceeds SLO. | Alert fires before recovery risk. |
| 93 | Monitoring | KMS decrypt canary fails. | Backup readiness red. |
| 94 | Monitoring | Restore drill overdue. | Operational alert and owner assigned. |
| 95 | Monitoring | Positive RS cache remains after fence. | Recovery gate blocks traffic. |
| 96 | E2E | Raw synthetic Bearer through RS after restore. | Real filter/introspector/authorization path validated. |
| 97 | E2E | Revoked synthetic token through every RS region. | All deny within freshness objective. |
| 98 | E2E | Old refresh token after family recovery. | Reuse policy enforced. |
| 99 | E2E | AS outage then recovery. | No false negative cache or fail-open. |
| 100 | E2E | Full DR game day. | RPO/RTO, revocation, key, and traffic gates all pass. |

### 44.1. Layering the Tests

- **Unit:** epoch comparison, digest/key version mapping, event reducer, idempotency, schema/policy compatibility.
- **Integration:** DB restore + WAL, KMS, outbox/CDC, AS introspection, Redis flush, RS filter chain.
- **Chaos:** missing WAL, event gaps, KMS outage, old primary, stale cache, AS 429/5xx.
- **E2E:** multi-region traffic, synthetic revoked token probes, Client re-auth/refresh, full RTO/RPO drill.

### 44.2. Do Not PASS Just Because the Database Connects

A restore passes only when **token state, revocation, key recovery, policy, cache invalidation, and protected API behavior** are all verified together.

## 45. Code Review and DR Readiness Checklist

### 45.1. Backup Data and Consistency

1. Does the AS token/grant database have a verified full/base backup?
2. Is the WAL/binlog/transaction log archive continuous and sufficient for RPO?
3. Does the backup manifest record source cluster, snapshot time, schema version, and recovery target?
4. Are checksums/signatures verified after upload?
5. Do backup encryption key/DEK/KEK references have an independent recovery path?
6. Does the revocation ledger/event stream have separate durable backup/replication?
7. Do the revocation watermark and DB snapshot LSN have consistency evidence?
8. Are transactional outbox and CDC checkpoints backed up/reconciled?
9. Is event replay idempotent by event ID/sequence?
10. Do sequence gaps/out-of-order events halt the recovery gate?
11. Are refresh-token families and reuse-detection markers backed up?
12. Are client registry/disabled-client events preserved?
13. Is the scope/audience/resource policy version included in the manifest?
14. Are token lookup digests and key version mappings preserved?
15. Has backup restore actually been executed, not just checking file existence?

### 45.2. Keys, Secrets, and Privacy

16. Are backup KEK/HMAC keys managed by KMS/HSM/escrow with dual control?
17. Are plaintext private keys/client secrets absent from DB dumps?
18. Are secret version references accurately recorded and restore-tested?
19. Are compromised keys rotated/revoked instead of restored?
20. Are TLS trust roots/certificates checked for validity/hostname?
21. Is the backup account separated from production admin?
22. Does immutable/WORM retention prevent unauthorized deletion/modification?
23. Do cross-region/offsite copies reside in a different failure domain?
24. Are restore/decrypt/download actions independently audited?
25. Are raw access/refresh tokens absent from backups/logs/reports?

### 45.3. Restore Correctness and Token Safety

26. Is the old AS writer fenced before promoting a new primary?
27. Does restore happen in an isolated environment before production?
28. Is there evidence of WAL/CDC replay to the high-water mark?
29. Are revocation/client/family events after the snapshot replayed?
30. If history is missing, is recovery epoch/fencing applied?
31. Is the epoch outside the rollback domain and incapable of being rolled back?
32. Are old token records prevented from being bulk-updated to the new epoch?
33. Does AS introspection enforce the epoch before returning active?
34. Is expiry still compared against current trusted time after restore?
35. Are wrong issuer/audience/token kind still rejected?
36. Do scope mappings and default-deny route rules remain on the right policy version?
37. Are refresh family reuse markers protected from rollback?
38. Are RS L1/L2 positive caches flushed/namespace-rotated?
39. Are revocation tombstones rebuilt from a durable source?
40. Are in-flight futures/locks prevented from being restored as authoritative state?

### 45.4. Service Readiness, Observability, and Drills

41. Do AS caller authentication and TLS probes pass?
42. Do synthetic active/inactive/revoked/expired probes pass?
43. Are wrong audience/scope/tenant probes denied?
44. Does a raw Bearer integration test traverse the real RS filter chain?
45. Is client refresh/re-auth behavior tested after an epoch bump?
46. Does an AS outage cache miss fail closed?
47. Is RPO measured separately for DB, revocation, and refresh-family state?
48. Does RTO end at security-ready traffic, not just database start?
49. Are there alerts for backup age/WAL lag/event watermark?
50. Are there alerts for KMS decrypt/integrity/restore drills?
51. Do cache flush and AS traffic warmup have bounded concurrency?
52. Do multi-region/old-node rejoins include fencing and epoch checks?
53. Does restoring config avoid rolling back security policies?
54. Are deletion/privacy events replayed before serving?
55. Does the dashboard show revocation delay, AS availability, and cache state?
56. Is there an owner/approver for epoch bumps/global invalidation?
57. Are there a rehearsed restore runbook and rollback criteria?
58. Do restore drills include synthetic data and failure injection?
59. Are evidence and actual RPO/RTO recorded after each drill?
60. Is security owner sign-off required before opening protected traffic?

### 45.5. Release Criteria

Do not mark DR-ready merely because backup jobs are green. You must prove **backups can be restored and decrypted, revocations are not lost, refresh reuse is not bypassed, old tokens do not resurrect, RS policy is accurate, and traffic opens only after security probes**.

## 46. Self-Check Questions and Answers

**1. Where are opaque access tokens typically verified?**  
The RS typically calls AS token introspection per RFC 7662; AS authoritative state decides active status per contract.

**2. Why is restoring an old database snapshot dangerous?**  
It can roll back revoke events and cause revoked tokens to become active again.

**3. Is AS HTTP 200 `{"active":false}` a transport error?**  
No. HTTP introspection succeeded but the token state is negative; the RS must reject it.

**4. Does AS HTTP 401 when the RS introspects mean the user token is revoked?**  
No. The RS Client credentials/permissions may be wrong; that is a dependency/config error.

**5. Is it necessary to back up raw access tokens?**  
Usually no. Backing up protected handle digests/metadata and key versions is sufficient if the lookup design is digest-based.

**6. What can losing the HMAC lookup key cause?**  
The AS cannot map tokens to records. The exact key version must be recovered or tokens invalidated/reissued.

**7. Why back up the revocation ledger separately?**  
Revocation RPO/consistency may differ from database snapshots; missing events can resurrect revoked tokens.

**8. What does a transactional outbox help with?**  
Writing state changes and events in the same DB transaction, allowing republishing after a process crash.

**9. Should Redis positive cache be restored like a token database?**  
Not by default. It is a derived snapshot with a deadline; usually flush/rebuild from the AS.

**10. Why is a recovery epoch needed?**  
When revocation history is incomplete, an epoch fence invalidates the uncertain token generation, preventing stale active records from being accepted.

**11. Is storing the epoch inside the same DB backup sufficient?**  
No, if the database can roll back; the current epoch must live in an independent/monotonic control plane.

**12. Can old token records be bulk-updated to the new epoch?**  
No. That makes old tokens valid again. Old records keep the old epoch; only new tokens are issued with the new generation.

**13. If WAL/revocation events are fully replayed, must all tokens be invalidated?**  
Not necessarily; if consistency, integrity, and event completeness are proven, still-valid tokens can be kept.

**14. What does a refresh token family need backed up?**  
Current/previous token hashes, rotation sequences, reuse markers, revoked state, grant/client binding, and expiry.

**15. Why is refresh token rotation rollback dangerous?**  
Old refresh tokens can appear unused, bypass reuse detection, and mint new tokens.

**16. How do RPO and RTO differ?**  
RPO is the amount of data/time that can be lost; RTO is the target time to restore service.

**17. Does a 1-minute DB RPO mean revocation RPO is also 1 minute?**  
No. The revocation event ledger/watermark must be measured separately.

**18. When can the AS open traffic after restore?**  
When DB, event replay, keys, epoch, policy, and security probes all pass; not just a green health endpoint.

**19. Why must the old primary be fenced?**  
To prevent split-brain and two AS writers returning conflicting token states.

**20. Is a DNS switch sufficient fencing?**  
No. The old writer may still have direct connections/write access.

**21. Does an immutable backup guarantee clean data?**  
No. It prevents modification/deletion during the retention window; known-good generations, integrity, and forensic validation are still needed.

**22. Does a checksum prove revocation history is complete?**  
No. Checksums only verify artifact integrity; sequence/watermark/continuity evidence is needed.

**23. Why flush the RS positive cache after DR?**  
To avoid using old active snapshots or reset TTLs; the cache is rebuilt from AS authoritative state.

**24. Should in-flight futures/locks be restored?**  
No. They are tied to dead process lifecycles; recreate clean coordination state.

**25. What if the primary KMS region is down?**  
Use rehearsed KMS/escrow recovery under dual control; do not bypass encryption or arbitrarily copy plaintext keys.

**26. If a private key has been compromised, should it be restored?**  
No. Rotate/revoke the key, update trust, and assess affected tokens/credentials.

**27. Why does config backup need a policy version?**  
To avoid restoring an old config that dropped audience validation or default-deny security.

**28. Is it right for RTO to end when the DB process starts?**  
No. It should end when protected traffic serves according to policy after security probes.

**29. Is testing with production tokens needed?**  
No. Use synthetic tokens/clients/subjects; do not bring real bearer credentials into drills.

**30. What is the core rule of opaque token Backup and Restore?**  
**Fully recover provable data and keys; if revocation/token state is uncertain, invalidate the affected generation and fail closed instead of trusting an old snapshot.**

## 47. Practice Labs by Level

### 47.1. Lab A — Build a Backup Inventory

Draw the AS/RS/KMS/Redis/DB/event bus data flow. Classify authoritative, derived, secrets, and ephemeral state. Document owner, backup frequency, RPO, RTO, retention, and restore method.

**Output:** Backup inventory and manifest schema.

### 47.2. Lab B — Consistent Database Snapshot

Set up a PostgreSQL test DB with token records, grants/clients, and outbox. Create a base backup + WAL archive, restore to a target time in an isolated environment. Verify schema, sequences, constraints, and event watermarks.

**Output:** PITR drill report containing no production data.

### 47.3. Lab C — Revocation Ledger Replay

Issue synthetic T, back up the DB, revoke T after the snapshot, restore the DB, and replay the event. Assert introspection is inactive. Intentionally drop an event and verify the recovery gate requires an epoch fence.

**Output:** Test proving revoked tokens do not resurrect.

### 47.4. Lab D — Recovery Epoch Fencing

Create a token at epoch 42, advance external generation to 43 after simulated history loss. The AS returns active only for records belonging to the current generation. Verify old tokens are inactive and new tokens are issued under the new generation.

**Output:** Epoch enforcement unit/integration tests.

### 47.5. Lab E — Refresh-Token Family Recovery

Issue R1, rotate to R2, back up before rotation, and simulate restore. Replay rotation/reuse events or invalidate the family. Assert R1 cannot refresh.

**Output:** Refresh rotation rollback regression test.

### 47.6. Lab F — KMS/HMAC Key Recovery

Create a synthetic token handle digest with key version 3, rotate to 4, and test restoring both key metadata and decrypt permissions. Simulate key 3 unavailable and verify policy invalidates tokens depending on that key.

**Output:** Key recovery runbook and audit evidence.

### 47.7. Lab G — Redis Stale Snapshot

Store positive cache for T, revoke T, restore an old Redis snapshot. RS recovery must flush/rotate namespaces, query the AS, and reject T.

**Output:** Integration test showing cache restore does not resurrect tokens.

### 47.8. Lab H — Split-Brain Game Day

Create two AS test instances, fence one primary, replay the event sequence, and verify all introspection requests go to the authoritative writer. Attempt to let the old node rejoin with an old epoch and verify it is blocked.

**Output:** Fencing/region rejoin test.

### 47.9. Lab I — Full DR Runbook

Simulate an AS DB outage, restore a known-good backup, recover keys, replay WAL/events, bump epoch when needed, flush RS caches, run probes, and route canary traffic.

**Output:** Actual RPO/RTO measured up to security-ready traffic.

### 47.10. Lab J — Backup Integrity and Ransomware

Create backup manifests/checksums, test corrupted objects, unauthorized deletion, and KMS access denied. Verify immutable copy/dual control and select a known-good backup.

**Output:** Threat-model test and recovery evidence.

### 47.11. Lab K — Privacy/Deletion Replay

Create a synthetic subject/client deletion after snapshot, restore, and replay the deletion tombstone before serving. Scan backups/logs to ensure no raw tokens/secrets exist.

**Output:** Privacy restore test and redaction report.

### 47.12. Lab L — Canary and Release Gates

Probe active, inactive, expired, revoked, wrong audience, wrong scope, wrong caller credential, and AS timeout. Open protected traffic only when all security/service gates pass.

**Output:** Automated recovery gate checklist and sign-off record.

## 48. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection active state and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access/refresh token context.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection, refresh rotation/replay, and modern OAuth security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling and error semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof and replay.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): physical/logical backup, WAL/PITR.
- [PostgreSQL Documentation — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html): base backup tool.
- [PostgreSQL Documentation — pg_verifybackup](https://www.postgresql.org/docs/current/app-pgverifybackup.html): backup manifest verification.
- [PostgreSQL Documentation — Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL archive and point-in-time recovery.
- [PostgreSQL Documentation — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical dump.
- [PostgreSQL Documentation — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): logical restore.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption/key management.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): do not log bearer secrets/PII.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, BIA, recovery strategy, and testing.
- [NIST SP 800-57 Part 1 Rev. 5 — Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle and protection.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): backup, recovery, audit, and access controls.

**Implementation note:** The schemas, epochs, event ledgers, metrics, PostgreSQL commands, and RPO/RTO values in this lesson are illustrative academic models, not configurations executed against the repository. Cross-check against actual database/AS/KMS versions, recovery architecture, transaction boundaries, and privacy/legal requirements. Do not run illustrative commands without proper backup targets, permissions, TLS, secret management, and restore isolation.

## 49. Conclusion: Restore Must Recover Both Availability and Security State

With OAuth 2.0 opaque access tokens, the AS is the authoritative source for token state that the RS queries via introspection. Therefore, a trustworthy backup/restore strategy needs to:

1. **Back up the right sources:** token records, grants, Client registry, refresh families, revocation ledger, outbox/WAL, policy versions, and key metadata.
2. **Maintain consistency:** snapshot transaction boundaries, log/event watermarks, idempotent replay, and fencing stale writers.
3. **Protect keys:** backup encryption, HMAC lookup, and TLS/client credentials via separate KMS/HSM/secret recovery with dual control.
4. **Prevent token resurrection:** replay full revoke events or bump an external recovery epoch to invalidate uncertain tokens/families.
5. **Treat cache as derived state:** flush positive L1/L2 snapshots and in-flight futures; rebuild from trusted AS, do not reset TTLs.
6. **Recover refresh rotation:** preserve reuse markers and family sequences; if history is missing, revoke family/re-auth.
7. **Restore with isolation and gates:** DB, keys, events, policy, probes, canary, and security owner approval before opening protected traffic.
8. **Measure actual RPO/RTO:** end RTO when service is security-ready; track RPO of revocation/refresh state separately.
9. **Rehearse regularly:** restore drills, missing-WAL/event injection, KMS outages, split-brain, stale Redis, and synthetic revoked-token probes.
10. **Protect data:** immutable backups, least privilege, independent auditing, retention/deletion replay, and no raw bearer credentials stored.

**A restored system is truly ready only when it can prove active tokens remain valid, revoked tokens are still rejected, refresh-token reuse is not forgotten, trusted keys are intact, and every RS is enforcing the same security generation.**
