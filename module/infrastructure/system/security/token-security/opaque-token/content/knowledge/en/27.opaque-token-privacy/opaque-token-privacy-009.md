# Policy-Driven Data Deletion

An OAuth 2.0 system using **opaque access tokens** typically stores token info at the **Authorization Server (AS)** or token store: whether a token is still `active`, issuance/expiration times, scope, audience, client, authorization grant, subject, or associated session. When a **Resource Server (RS)** receives an opaque token string, it cannot read claims directly from the string and typically calls **token introspection** per RFC 7662 to ask the AS whether the token can be accepted.

This creates a crucial problem in the **Privacy** chapter: **where is data about tokens and users kept, for how long, under what conditions is it deleted, who has the right to request deletion, and how is deletion proven truly complete?** If a system keeps token records, logs, session mappings, and backups indefinitely, opaque tokens can still become lingering personal and security data. Conversely, deleting too early can break **revocation, refresh token replay detection, incident investigation, or access-control verification**.

The lesson **"Policy-Driven Data Deletion"** explains how to build a **data-retention and deletion policy** for the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: distinguishing expiration/revocation/deletion, classifying data across the token ecosystem, scheduling deletion by purpose and lifecycle, limiting data exposed via introspection, handling data-subject deletion requests, cleaning caches/logs/backups, preventing revoked tokens from resurrecting after restores, and verifying end-to-end.

**Principle:** "No longer used for authentication" does not mean "deleted everywhere"; "ran a DELETE statement" likewise does not mean every copy was erased. A complete policy must specify **target, retention purpose, duration, action, justified exceptions, accountable owner, and execution evidence**.

## 1. Distinguishing five commonly conflated concepts

| Concept | Meaning in an OAuth opaque token system | Does it guarantee physical data deletion? |
|---|---|---|
| **Expiration** | Token expires when `now >= exp` or equivalent time condition | **No.** Records, logs, and backups may still exist |
| **Revocation** | AS invalidates a token/grant early by request or policy | **No.** May only update `status=REVOKED`/epoch |
| **Logical deletion** | Data is hidden from business flows, marked `deleted_at` or deleted status | **No.** Bytes still remain in storage |
| **Physical deletion** | Removing records/objects from active data sources | **Does not automatically** erase replicas, snapshots, logs, or exports |
| **Secure disposal / lifecycle erasure** | Removing, expiring, or rendering data inaccessible via a defined process across relevant copies | Depends on storage type, backup/key management, and verifiability |

In real deployments, a record may be **already revoked** yet retained briefly to guard against replay/support audits, and later **deleted per retention policy**. There is no contradiction if the retention period and purpose are defined, access-controlled, and never extended indefinitely.

### 1.1. Example: expired token whose data is not yet deleted

```text
09:00  AS cấp opaque AT1, exp=09:10
09:10  AT1 hết hạn -> introspection phải coi AT1 inactive
09:11  AT1 record vẫn ở token store vì cleanup chưa chạy
09:20  Retention worker xóa record theo policy
10:00  Một snapshot cũ vẫn có thể chứa record AT1
```

If an RS calls introspection at 09:11, the AS **must not return `active:true` merely because the record still exists**. Validity must check `exp`, revocation, grant/client policies, and all relevant conditions. Retaining a record for cleanup/auditing **never extends the token's rights**.

### 1.2. Example: user requests data deletion yet every trace cannot vanish immediately

A user may request deletion of their account or related data. The AS may need to **block tokens/RTs immediately**, stop unnecessary data processing, and simultaneously handle portions with separate retention duties for security, disputes, or applicable legal requirements. **Deletion rights and retention exceptions depend on law, contracts, purpose, and specific data-processing roles**; never assume every request requires erasing every byte instantly, nor use "audit needs" to retain indefinitely.

## 2. Where does private data appear in the token ecosystem?

An opaque access token may be a random string containing no username, yet **the AS-side record** can still tie the token to a specific person. Thus **opaque formats reduce claim exposure at client/RS**, rather than **automatically making the system anonymous**.

```mermaid
flowchart LR
    U[Resource owner / User] --> C[Client / BFF]
    C -->|Grant / refresh| A[Authorization Server]
    A --> S[(Token + grant store)]
    A --> I[(Identity / account store)]
    C -->|Opaque AT| R[Resource Server]
    R -->|Introspection| A
    A -->|Minimal metadata| R
    A -.-> L[(Audit / logs)]
    R -.-> L
    S -.-> B[(Backups / replicas)]
    L -.-> B
    R --> Q[(Introspection cache)]
    A --> E[Retention / deletion pipeline]
    E --> S
    E --> L
    E --> Q
    E --> B
```

Locations to include in a **data inventory**:

- **AS token store:** token fingerprint/HMAC lookup key, `sub`, `client_id`, `grant_id`, `scope`, `aud`, `iat`, `exp`, `status`, `revoked_at`.
- **Refresh token family store:** family/generation, active/consumed/revoked RT, reuse-detection traces, session/client binding.
- **Account/session/grant store:** consent, grant history, device/session references, subject mappings.
- **RS/gateway introspection cache:** `active` metadata, scope, audience, subject, expiration, `cnf` if present.
- **Application data:** Orders/Payments/Inventory data accessed by RS, with separate retention policies distinct from the token store.
- **Logging/observability:** request IDs, user/session identifiers, raw tokens if misconfigured, token fingerprints, API access events.
- **Asynchronous transport:** event buses, retries, dead-letter queues (DLQ), batch exports, and analytics pipelines.
- **Backups/snapshots/replicas:** copies that can persist after source records are deleted.
- **Third-party processors/support exports:** authorized monitoring, support, or log-processing systems.

**Deleting a token record in one Redis instance is not deleting all user-related data**; inventory and mapping by purpose are required.

## 3. Grouping data by purpose and sensitivity

| Group | Examples | Typical purpose | Deletion notes |
|---|---|---|---|
| **Authentication secrets** | Raw AT, raw RT, client secret, DPoP private key | Presenting/verifying or issuing tokens | Minimize copies, never log, purge from unneeded places |
| **Token operational metadata** | `exp`, `status`, `grant_id`, `aud`, `scope` | Introspection and authorization | Can delete once lifecycle + policy end; never delete while still needed for verification |
| **Linkable identifiers** | `sub`, `session_id`, `device_id`, `client_id` | Linking permissions, sessions, and accounts | Can be personal data when tied to an individual |
| **Security state** | RT consumed tombstones, revocation epochs, replay `jti` | Anti-replay, preventing credential resurrection | Keep minimally until protected risk window ends |
| **Purposeful audits** | Incident ID, actor, reason code, revocation time | Investigation, compliance/audits with basis | Separate retention, isolated access, reduced identifiers |
| **Operational telemetry** | Latency, error codes, route templates | Service reliability | Routine metrics do not need raw tokens/subjects |
| **User profile / domain data** | Email, address, orders, consent | Service operation / fulfilling data-subject rights | Separate legal/business policies; cannot be inferred from AT TTL |

**"Having HMAC" does not mean anonymized.** A stable HMAC fingerprint that an organization can still link to accounts/sessions is **linkable (pseudonymous) data**; it still requires protection, deadlines, and appropriate access rights. Hashing/randomizing tokens only restricts reading raw secrets, without erasing user links in other tables.

## 4. Designing retention policies by purpose, not habit

A policy should answer:

1. **Which record type?** AT, RT family, grant, consent, audit, log, cache, backup.
2. **Used for what?** Token verification, reuse detection, reconciliation, incident recovery.
3. **When counting starts:** issuance, expiration, revocation, grant closure, or last use.
4. **Retention limits:** absolute TTL, inactivity timeout, retention period, or obligation deadline.
5. **Action upon expiration:** revoke, delete, conditionally anonymize, key destruction, bounded archiving.
6. **Exceptions:** approved legal holds, substantiated incidents; who confirms and when reviewed.
7. **Copy scope:** primary store, read replicas, caches, streams, logs, backups, exports.
8. **Evidence:** due/deleted record counts, snapshot lifecycles, revisions, and verification.

### 4.1. Sample matrix (not mandatory OAuth thresholds)

| Data | Start trigger | Illustrative timeline example | Action | Conditions to review |
|---|---|---|---|---|
| Active AT | `exp`/revocation | Token TTL 10 min, cleanup within 1 day | Delete expired records via batch/TTL | Never use record presence to allow AT |
| Revoked AT | `revoked_at` | Short operational retention, e.g., 24 hours | Keep minimal tombstone then delete | Audit/incident reference if truly needed |
| Active RT | Absolute/idle expiry or revocation | Per grant, e.g., 30 days absolute | Stop issuing ATs, process metadata per policy | RT family/session state consistency |
| Consumed RT tombstone | When RT is rotated | Until replay is meaningless + policy buffer | Delete fingerprint/generation record | Avoid losing RT reuse detection |
| Positive introspection cache | At cache time | Few seconds, never exceeding `exp` | TTL eviction/invalidation | Revocation SLO, aud/scope/issuer key |
| DPoP `jti` replay cache | When proof accepted | Valid proof window + skew policy | Expire replay marker | Never delete early and open replay window |
| App access logs | Each request | Short per purpose and org policy | Purge/anonymize per policy | Must exclude raw bearer tokens upfront |
| Security audits | Security event | Dedicated grounded policy | Restrict access, delete on schedule | Incident evidence/legal holds |
| Backup snapshots | At snapshot time | Approved backup retention schedule | Expire/delete snapshots and keys if applicable | Never restore deleted data inadvertently |

**The 10-minute, 24-hour, and 30-day figures merely illustrate how to fill the matrix**. RFC 6749/7009/7662 do not set a fixed deletion schedule for all organizations. Never copy these numbers into production without assessing real lifetimes, privacy/legal policies, incident windows, and replication.

### 4.2. Deadlines must be defined with concrete fields

```text
access_token.valid_until = exp
access_token.cleanup_eligible_after = max(exp, revoked_at_if_relevant) + approved_buffer

refresh_family.revoked_at = t_revoke
refresh_family.replay_record_retain_until =
    max(latest_possible_replay_detection_need, t_revoke + approved_buffer)

audit_event.delete_after = purpose_specific_retention_deadline
backup_snapshot.delete_after = backup_policy_deadline
```

This is an **internal policy model**, not a mandatory RFC calculation. `replay_record_retain_until` must rest on threat model/AS capabilities, **never blindly set equal to AT TTL** when RTs live longer.

## 5. State lifecycle: from active to deleted

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: AS phát hành token
    ACTIVE --> EXPIRED: exp hoặc policy time limit
    ACTIVE --> REVOKED: user / AS / security policy
    EXPIRED --> RETAINED_LIMITED: Kiểm tra retention
    REVOKED --> RETAINED_LIMITED: Giữ tối thiểu để an ninh/audit
    RETAINED_LIMITED --> DELETION_ELIGIBLE: Hết mục đích giữ / không có hold
    DELETION_ELIGIBLE --> PURGED_ACTIVE_STORE: Xóa record chính
    PURGED_ACTIVE_STORE --> ERASURE_TRACKED: Cache/replica/export/backup lifecycle
    ERASURE_TRACKED --> [*]: Đóng quy trình sau xác minh
```

**This state machine describes data lifecycle**, not a mandatory OAuth token state machine. A token can become **inactive immediately on revocation** while data state sits at `RETAINED_LIMITED`. Never allow a token to transition back from `REVOKED` to `ACTIVE` if a deletion ticket is canceled or an account is reopened.

### 5.1. Invariants

1. Tokens with `now >= exp` must not be accepted even if records remain in store.
2. Revoked tokens must not be accepted even if cleanup has not run.
3. Deleting an active token record must **explicitly invalidate the token**, never letting fallback auth accept it.
4. Data-cleanup operations must never reopen grants/clients or resurrect RT families.
5. Records with no remaining purpose and no valid exception must be processed by their deadline.
6. Any backup restore must honor revocations/deletions effective **after the snapshot timestamp**.
7. Any "deleted" state must carry a **scope definition** (active DB, cache, backups, processors...) to avoid overclaiming.

## 6. Expiration is not physical deletion

Under RFC 7662, `active` is determined by the AS based on token state and relevant conditions. If a token is expired, the AS can return:

```json
{
  "active": false
}
```

The AS need not expose `sub`/scope/reason in inactive responses. **The RS simply rejects**, never inferring from record presence in the database that a token remains valid.

### 6.1. Why not DELETE immediately at `exp`?

A system may keep records briefly due to:

- Batch, partition, or asynchronous TTL cleanup.
- Ability to investigate detected access/abuse events.
- Anti-replay needs if records share RT family/grant state.
- Replication synchronization and guarding against stale data recovery.

Yet **every retention reason must have a deadline, owner, and minimal access rights**. "Haven't gotten around to cleaning up" must never become indefinite retention.

### 6.2. If a record disappears

When the AS finds no fingerprint/record for a token, a valid introspection request can return `active:false`. For the RS, the outcome is rejection. That is safer than accepting a token solely because a cache or secondary auth rule still knows a secret.

**Distinguish "record not found because deleted" from "unable to query store due to timeout"**: timeouts do not give a verified inactive-token conclusion. The RS must fail closed if no valid unexpired cache applies, returning an appropriate service error instead of faking an introspection result.

## 7. Revocation before deletion: the safe order

A user/session/grant deletion request can affect still-valid tokens. Safe workflows typically need to **block credential usability before cleaning up data**.

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Authorized Admin
    participant P as Privacy Service
    participant A as Authorization Server
    participant S as Token + Grant Store
    participant R as Resource Server
    participant D as Deletion Worker
    U->>P: Yêu cầu xóa dữ liệu theo quyền đã xác minh
    P->>A: Revoke sessions/grants/tokens theo scope
    A->>S: Commit revoked/epoch barrier
    S-->>A: Durable commit
    A-->>P: Revocation committed
    P->>D: Deletion plan + revision + due dates
    R->>A: Introspect token cũ
    A-->>R: active=false
    D->>S: Purge dữ liệu đến hạn, giữ tối thiểu tombstone nếu cần
    D-->>P: Report deletion outcomes per store
    P-->>U: Thông báo trạng thái trong phạm vi được xác minh
```

### 7.1. Never treat RFC 7009 as a data erasure API

RFC 7009 defines **token revocation**, not erasing full user profiles or all logs/backups. The AS may receive:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

A valid HTTP 200 under RFC 7009 **does not prove token data was deleted from every storage**, nor even that all RS caches were invalidated. A **separate lifecycle/deletion workflow** is needed.

### 7.2. Revoking RTs and associated ATs

When an RT/grant is revoked, verify **whether the AS also invalidates ATs from the same grant** per actual policy and RFC 7009. Never assume RT revocation always pulls down all ATs; if a user deletion request must stop all access, AS/RS need grant/client/session-state checks, epochs, or equivalent mechanisms.

### 7.3. "Deleting a user" does not automatically mean "deleting transaction data"

Applications may have orders, payments, receipts, and retention duties independent of OAuth. Deleting account identities/tokens/grants **does not automatically delete business records** required by law/contracts or other parties' rights. Define clear purpose mappings and apply de-identification where appropriate instead of blindly deleting every record sharing an email.

## 8. Refresh tokens: deleting too early can break replay detection

Refresh token rotation typically marks the old RT **consumed** upon valid use while the AS issues a new RT. Deleting all trace of the old RT immediately can stop the system from distinguishing:

- An RT that never existed.
- A consumed RT being presented again.
- An RT revoked due to compromise.

```text
RT1 ACTIVE
  -> refresh thành công
  -> RT1 CONSUMED, RT2 ACTIVE

RT1 xuất hiện lại trong cửa sổ AS cần phát hiện:
  -> replay/reuse signal
  -> xử lý family theo policy
```

**RT1 no longer has refresh rights**, yet a **minimal fingerprint/tombstone** for RT1 may need to remain long enough to detect reuse. That is retention **for security**, not a license to keep all user metadata forever.

### 8.1. Minimal metadata for reuse detection

```json
{
  "kind": "refresh_token_tombstone",
  "token_fingerprint": "<HMAC-of-retired-RT>",
  "family_id": "<random-family-reference>",
  "generation": 7,
  "state": "CONSUMED",
  "consumed_at": "2026-12-05T09:00:00Z",
  "retain_until": "<policy-approved-timestamp>"
}
```

This is an **illustrative schema**, not a mandatory standard. When direct linkage to the subject is no longer needed, identity mappings can be separated into another store with restricted access, keeping only minimal state needed to stop replay.

### 8.2. Do not keep tombstones indefinitely

Retention must align with RT family lifecycles, observation windows, and risk models. Once the old RT can no longer pass validity conditions and approved replay/audit purposes end, purge per policy. If an incident **security hold** applies, the hold needs an owner, review date, and justification.

### 8.3. Sender-constrained RTs also require deletion management

RFC 9700 outlines anti-replay mechanisms for refresh tokens in public clients, including **rotation or sender constraints** per profile requirements. For DPoP/mTLS-bound RTs, key/certificate metadata (`cnf.jkt` or `cnf["x5t#S256"]`) also needs matching retention/deletion lifecycles. Never store the client's private key at the AS merely for binding; AS/RS need only appropriate public data/thumbprints to verify.

## 9. Token store: TTLs, batch deletion, and partition lifecycles

Different data stores use different deletion mechanisms; policies must distinguish **when a token stops working** from **when bytes vanish from storage**.

| Technology/mechanism | What it can be used for | Limitations to check |
|---|---|---|
| **Redis EXPIRE/PEXPIRE** | Auto-expiring keys by TTL for caches/token records | Expiry does not guarantee real-time deletion across every replica/snapshot |
| **SQL deletion job** | Batch deleting by `delete_after`, with progress audits | Transactions, indexes, foreign keys, locks, vacuum/compaction, backups |
| **Partition drops** | Purging time-windowed data on large tables | Every record's retention must fit the partition; legal holds differ |
| **Object lifecycle policies** | Deleting archive, export, backup objects on schedule | Versioning, object locks, replication, archive tiers |
| **Event-driven purge** | Reacting when grants/accounts close or privacy requests pass | Lost/duplicate/out-of-order events, consumer lag |
| **Cryptographic erasure** | Destroying sufficiently isolated encryption keys so data cannot decrypt | Does not replace deleting plaintext/copies outside key scope |

**Redis TTL is generally a helper mechanism**, not proof every data copy vanished right at `exp`. SQL `DELETE` logically removes records from active tables, while storage internals, WALs, replicas, and backups have separate lifecycles.

### 9.1. Example retention policy containing no raw tokens

```yaml
# Cấu hình minh họa; KHÔNG phải cú pháp OAuth/RFC bắt buộc.
privacy_retention:
  access_token_metadata:
    inactive_on_exp_or_revocation: true
    cleanup_after_expiration: "approved short operational window"
    allow_indefinite_storage: false

  refresh_token_family:
    rotation_or_sender_constraint: required_by_security_profile
    consumed_token_tombstone:
      retain_until: "replay detection no longer required by policy"
      store_raw_token: false

  introspection_cache:
    maximum_ttl: "bounded by token exp and revocation policy"
    invalidate_on_revocation: true

  audit:
    purpose: security_and_accountability
    retention: "documented lawful period with access controls"
    raw_access_token_allowed: false

  backups:
    retention: "approved lifecycle with deletion reconciliation"
    restore_requires_revocation_and_erasure_replay: true

  deletion_request:
    require_identity_or_authority_verification: true
    record_scope_and_policy_exceptions: true
    track_by_store_and_processor: true
```

Descriptive strings must be replaced with real parameters/mechanisms during implementation. **Never mistake an example config for an already-implemented deletion mechanism.**

## 10. SQL deletion jobs: batch deletion and preserving consistency

Suppose the AS stores token records with these core columns:

```sql
-- Ví dụ schema nội bộ rút gọn.
CREATE TABLE access_token_records (
    token_lookup_key VARCHAR(128) PRIMARY KEY,
    grant_id VARCHAR(64) NOT NULL,
    client_id VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(16) NOT NULL,
    delete_after TIMESTAMP WITH TIME ZONE NOT NULL
);
```

A retention job should not rely solely on `issued_at` or row creation time. It must confirm the token is **unusable** and `delete_after` has passed:

```sql
-- Pseudocode SQL cho chính sách, không phải portable SQL production.
SELECT token_lookup_key
FROM access_token_records
WHERE delete_after <= CURRENT_TIMESTAMP
  AND (status IN ('EXPIRED', 'REVOKED')
       OR expires_at <= CURRENT_TIMESTAMP)
ORDER BY delete_after
LIMIT 500;
```

After selecting a batch, a worker can delete by key **provided status/timestamps are re-verified inside the transaction** to avoid races. Never read a list at T and unconditionally delete at T+10s if records may have been migrated or placed on hold.

### 10.1. Mandatory checks before purging

- No active token/grant enters the purge set by mistake.
- `delete_after` is defined by policy, never supplied by clients.
- No approved **legal/security hold** applies to the record.
- RT family tombstones/replay windows remain preserved.
- Foreign keys, triggers, indexes, and replication do not create unwanted copies.
- Batch sizes and load limits avoid causing mass AS/introspection timeouts.
- Audit **counts** of processed records without writing raw tokens into output.

### 10.2. Never equate `DELETE` with instant physical erasure

RDBMS engines can retain information in WALs, MVCC pages, replicated storage, or backups until compaction/retention runs. **Solutions must describe guarantee scope accurately** and plan lifecycles for auxiliary data, rather than promising every byte vanishes at transaction commit time.

## 11. Introspection caches: both short-lived and authorization-accurate

An RS may cache responses:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

If the RS caches long-term, subject-linked data and permissions persist even after the AS deleted the record or the subject requested deletion. Simultaneously, caching `active:true` can allow revoked ATs to **keep being accepted** within the TTL window.

### 11.1. Two independent limits must both hold

1. **Authentication limit:** positive caches never exceed AT `exp` and revocation policies.
2. **Privacy limit:** caches hold only metadata needed by the RS, deleting/invalidating when no longer needed or upon relevant events.

```text
positive_cache_ttl =
    min(policy_cache_ttl, max(0, token_exp - current_time))
```

For example, if the RS has a 15-second cache policy and the token has 5 seconds left: never cache `active:true` for 15 seconds. If the AS omits `exp`, the RS needs a tight TTL and clear metadata contract; never guess expiry from opaque string length.

### 11.2. Cache keys can also be data needing deletion

Never use raw bearer tokens as keys in caches/logs when a secure fingerprint/HMAC can be used. Cache keys must include **trusted issuer/AS, token fingerprint, RS/audience/policy context** when metadata depends on caller. Never reuse Orders API results for Payments API just because the token string matches.

When a user/token is deleted per policy, invalidate **both the value and associated keys**, rather than deleting only the response body while leaving a subject-ID-containing index indefinitely.

### 11.3. Invalidation does not replace TTL

Event buses can drop events or consumers can lag. Finite TTLs and `exp` caps remain necessary so the system never relies solely on push invalidation. If privacy policy requires faster purging than fallback TTLs, redesign architecture or tighten bounds; never claim RS-wide erasure the moment an event is emitted.

## 12. Logs and audits: different purposes, different retention

**Operational access logs** and **security audit records** should not share the same retention by default. Logs may hold high-level request metadata while audits prove revocation/incident events; both need **data minimization and explicit retention**.

### 12.1. Logs should exclude raw tokens from the start

Unsafe:

```text
INFO /orders/123 Authorization: Bearer <opaque-access-token>
DEBUG /introspect body=token=<opaque-access-token>
```

Safer:

```json
{
  "event_code": "TOKEN_INTROSPECTION_DENIED",
  "request_id": "req-123",
  "route_template": "/orders/:id",
  "token_fingerprint": "<HMAC-for-correlation-when-needed>",
  "decision": "deny",
  "reason_category": "inactive"
}
```

**Fingerprints also need retention policies** if linkable to subjects/grants. Never put raw tokens, RTs, client secrets, or DPoP proofs into metric labels, error messages, DLQs, or support artifacts.

### 12.2. Defining minimal audit data

A deletion/revocation audit event may need only:

- `operation_id`, `policy_version`, `actor_role`/authorized principal, protected `subject_reference`.
- Data category and processing **scope**, with no need to store raw tokens.
- `requested_at`, `committed_at`, `verified_at`, per-store status.
- Reason codes, exception/hold reasons at a level exposing no sensitive data.
- Processed record counts, contract-verifiable checksums/fingerprints.

There is no need to embed full user profiles or access log contents just to record "deleted" proof. **Audits should prove the process, not become a second secret store.**

### 12.3. Retaining audits and deleting subject data

Some audit records may need retention under legal obligations or legally recognized interests, yet **there is no blanket exception for every data type**. Policies must state basis, duration, scope, and approver. Where allowed, strip/reduce subject links in logs and keep non-identifying aggregate metrics instead of raw events.

## 13. Subject deletion requests: verify authority before deleting

A request to "delete user X's data" should not execute solely because the caller knows `sub` or email. **Deleting accounts and grants can cause loss of access**, so endpoints/workflows must verify the requester holds valid authority and scope.

### 13.1. Minimum business steps

1. **Receive request:** classify account deletion, disconnecting one OAuth client, deleting sessions, or purging logs per policy.
2. **Verify identity/authority:** self-requesting user, authorized admin, or policy-based retention job.
3. **Identify exact subject/tenant:** never rely on mutable or cross-system-colliding emails.
4. **Map data:** AS tokens/grants, RT families, RS caches, logs, backups, third-party processors, application domain data.
5. **Evaluate duties/exceptions:** retention, security holds, business integrity, data-processing responsibilities.
6. **Block access early:** revoke or disable appropriate credentials if deletion includes ending sessions.
7. **Delete/anonymize per store policy**; track asynchronous parts and copies.
8. **Verify/issue receipt:** claim only the verified scope; state any pending or held parts where permitted.

### 13.2. Never infer a subject solely from global `sub`

In OAuth/OIDC, `sub` sits in an issuer/IdP context; identical `sub` strings from two issuers do not necessarily represent the same person. For multi-tenant/multi-client organizations, deletion keys need trusted **issuer and tenant/subject mappings** to avoid deleting someone else's data.

```text
subject_selector = {
    issuer_id,
    tenant_id,
    subject_id,
    optional_grant_scope
}
```

This is a design schema, not standard RFC 7662 parameters. With pairwise subject identifiers, use authorized mappings rather than guessing ID joins.

## 14. Consistent deletion across multi-service systems

A deletion request may have to span **many independent stores**. One RDBMS transaction does not automatically cover Redis, Kafka, object storage, AS instances, gateway caches, and backups.

```mermaid
flowchart TD
    P[Deletion orchestrator] --> V[Verify scope, authority, policy]
    V --> B[Commit revoke / security epoch barrier]
    B --> J[(Durable deletion job + version)]
    J --> T[AS token / RT family store]
    J --> G[Grant / session / subject mapping]
    J --> C[RS and gateway introspection caches]
    J --> L[Operational logs and approved exports]
    J --> M[Processors / DLQ / analytics]
    J --> K[Backup retention and restore controls]
    T --> A[Per-store completion evidence]
    G --> A
    C --> A
    L --> A
    M --> A
    K --> A
    A --> R{All obligations resolved?}
    R -->|No| E[Retry / review hold / alert]
    R -->|Yes| Z[Verified scoped completion receipt]
```

**A "delete user" command must not fire untracked operations and immediately return "completed."** Instead use an **orchestrator** or durable workflow with:

- Unique/idempotent `operation_id`.
- Verified target: issuer, tenant, subject, and grant/data-type scope.
- `policy_version` and per-store deadlines.
- Committed revision/security epoch preventing old tokens from returning.
- Retries/backoff, dead-lettering, and escalation when consumers fail.
- Per-store receipts with **completed / pending / held / failed** states.

### 14.1. Deletion events must not carry the data to be deleted

Unsafe:

```json
{
  "event": "DELETE_USER",
  "email": "person@example.test",
  "access_tokens": ["<raw-AT1>", "<raw-AT2>"],
  "refresh_token": "<raw-RT>"
}
```

This event **creates extra copies** of personal data and credentials in event brokers, DLQs, consumer logs, and retry storage.

Better:

```json
{
  "event_type": "privacy.deletion.requested",
  "operation_id": "del-abc123",
  "subject_ref": "<opaque-internal-selector>",
  "scope": "authn_credentials_and_associated_metadata",
  "policy_version": "privacy-v5",
  "security_revision": 18,
  "requested_at": "2026-12-05T09:00:00Z"
}
```

`subject_ref` can still be personal-linkable data requiring access protection and deletion per the workflow's own retention. Never use bearer tokens as `operation_id` or `subject_ref`.

### 14.2. At-least-once and out-of-order events

Event brokers can deliver an event multiple times or out of order. Deletion consumers must be:

1. **Idempotent:** re-running the same `operation_id` does not restore deleted records.
2. **Revision-aware:** older events must not overwrite newer revocation/deletion state.
3. **Scope-safe:** never accidentally delete across another tenant/issuer.
4. **Progress-aware:** record which store finished and why others remain pending.
5. **No-resurrection:** never let an old async "upsert session" recreate token/subject mappings after the barrier took effect.

### 14.3. Races between token issuance and deletion

```text
09:00:00.000 AS bắt đầu refresh RT1
09:00:00.010 Privacy workflow revoke grant và ghi security epoch=18
09:00:00.020 AS chuẩn bị commit AT2/RT2 từ phiên cũ
```

If the AS checks the grant only before deletion starts, it may inadvertently mint new ATs/RTs **after the deletion request committed to blocking the session**. Use transactions/versions/CAS or state checks close to issuance commit to ensure:

```text
new_token_issued_only_if:
    client/grant/session currently valid
    AND expected_security_revision matches current_revision
    AND policy permits issuance
```

Never rely solely on second-level timestamps to resolve races: two events can land in the same second, and replicas can lag.

## 15. Backups, snapshots, and WALs: the "deleted yet still there" problem

Example:

```text
Ngày 01: Backup chứa AT1, grant G1, subject S1
Ngày 03: User yêu cầu xóa; AS revoke G1, xóa token record
Ngày 05: Phục hồi snapshot ngày 01 vì sự cố hệ thống
Ngày 05: Nếu không áp deletion/revocation ledger, AT1/G1/S1 có thể xuất hiện lại
```

This is a **security and privacy** risk:

- AT1 can revert to `active:true` if the AS treats the snapshot as sole source of truth.
- Deleted `subject_id`/session links can reappear.
- Old records can be replicated into logs/analytics post-restore.
- The system may report "deleted" while restores recreate the data.

### 15.1. Two lifecycles must be coordinated

1. **Active data lifecycle:** data on primary/replica/cache stores is deleted or invalidated per policy.
2. **Backup lifecycle:** snapshots/WALs/archives are protected, access-restricted, expired or purged on schedule, and upon restore must **reapply policies and deletion ledgers** before reopening traffic.

Never claim you can delete one specific record out of every incremental backup if the storage technology does not support it. **Policies must state storage capabilities accurately**, including that backups may persist until their published end-of-life and must not be returned to service without reapplying deletion state.

### 15.2. Durable deletion ledgers and revocation barriers

A **deletion ledger** can record:

```text
operation_id: del-abc123
target_reference: protected_subject_or_grant_id
security_revision: 18
effective_at: 2026-12-05T09:00:00Z
stores_completed: [...]
backup_reconciliation: required_on_restore
ledger_retain_until: approved_deadline
```

The ledger **must not become a permanent personal dossier**. Keep only minimal references and durations needed to prevent erroneous recovery; once purpose ends, delete/de-identify per policy. If using `security_epoch`, the epoch source must be durable and never roll back with old snapshots.

### 15.3. Restore checklist

- Restore into an isolated zone first, before receiving token issuance/introspection traffic.
- Fetch the deletion/revocation ledger or durable barrier source **newer than the backup**.
- Reapply revocations, deleted-subject states, and grant/client epochs.
- Delete/anonymize subject data for valid requests predating recovery yet still inside the snapshot, per policy.
- Verify revoked tokens **do not revert to `active:true`**.
- Verify retention jobs and cache invalidation resume working.
- Reopen RS/AS only after verification passes.

**Recovery mechanisms must never undo effective deletions or revocations.**

## 16. Cryptographic erasure is not "free data deletion"

**Cryptographic erasure** can render encrypted data practically undecryptable by destroying **required keys** under a secure key management model. It helps when many encrypted copies are hard to erase immediately, yet works only if:

1. All target copies are actually encrypted under appropriate destructible keys.
2. There are no accessible **plaintext copies**, unencrypted logs, exports, or escrowed/backed-up keys.
3. Keys are managed and destroyed via verifiable procedures.
4. Keys are not **shared** across data belonging to other subjects that must stay usable.
5. Key-version rotation/retention and incident-recovery policies exist.

### 16.1. HMAC lookup keys are not encryption keys

The AS may look up opaque token records via:

```text
lookup_key = "at:v5:" + hex(
    HMAC_SHA256(K_lookup_v5, "access-token:" || raw_opaque_token)
)
```

**HMAC is a keyed authentication/hash function, not record encryption.** Destroying `K_lookup_v5` can stop the AS from **looking up** token records relying on that key, yet:

- Does not erase metadata or subject IDs stored inside records.
- Does not erase raw bearer tokens in logs or memory.
- Can cause outages for other live ATs/RTs sharing that key.
- Does not prove all backups/key copies were destroyed.

Therefore **never call destroying an HMAC lookup key complete erasure** of user data. It is a key-lifecycle change with security/availability side effects that must be designed separately.

### 16.2. Key-per-subject or envelope encryption

Some systems encrypt sensitive data using per-subject/tenant data-encryption keys (DEKs) wrapped by KMS. When properly designed, destroying the relevant DEK can assist erasure. However:

- Token stores may need indexes/metadata unencrypted by that DEK.
- Audits/logs/analytics may hold data copies outside that key.
- DEKs may sit in caches, replicas, or backups; full lifecycle control is required.
- Overly broad per-subject key scoping can destroy data needed under valid retention exceptions.

**Cryptographic erasure is an architectural option, not a replacement for data inventories and scope verification.**

## 17. Introspection responses and data minimization

For an RS to verify an AT, it may need:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "pairwise-user-reference",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Yet **not every RS needs email, full name, internal roles, address, device, or all grants**. The AS should enforce:

- **Minimization:** return only metadata needed by that RS and policy.
- **Caller authorization:** RSs may introspect tokens and read info only within authorized scope.
- **Audience isolation:** Orders API does not receive metadata meant solely for Payments API.
- **Subject pseudonymization when suitable:** use minimal identifiers stable within required scope.
- **No-store/no-log policy:** responses are not logged verbatim into telemetry or shared caches.
- **Retention:** RSs never store responses longer than `exp`/policy.

In RFC 7662, `active` is required; fields like `aud`, `scope`, `sub`, and `exp` depend on profile and context. **The specification does not require the AS to disclose full user profiles** to prove a token is active.

### 17.1. When metadata no longer exists

If a subject/grant was deleted and tokens were revoked, introspection can return:

```json
{"active": false}
```

Avoid overly detailed distinctions like "user deleted," "token not found," or "token once belonged to user X" to unauthorized callers. A minimal inactive response limits state exposure and unneeded metadata.

### 17.2. RS caches can contain PII

When introspection responses hold `sub` or other claims, RS caches must enter the data inventory and deletion workflow. **Never delete only AS caches** and assume RSs/gateways erased theirs. Event invalidation by token/grant/session reference or sufficiently short TTLs matching SLOs may be needed.

## 18. Opaque token privacy compared to JWT

| Aspect | Opaque access token | JWT access token |
|---|---|---|
| Direct info inside string | Typically contains no self-readable claims | Payload typically has base64url claims, **not encrypted by default** |
| Where metadata is managed | Token store/AS | Claims inside token and sometimes external state |
| Controlling disclosure to RS | AS can return minimal metadata via introspection | Issued claims reach RS/JWT holders |
| Early revocation | AS can flip `active:false`; RS caches add lag | Needs state/denylist/epoch/introspection or short TTL |
| Deleting token records at AS | Can delete metadata per policy once inactive | Cannot erase every issued JWT copy in clients/logs |
| Deleting issued claims | Opaque string carries no claims, though introspection caches/logs may | Issued JWT claims remain inside tokens at clients/logs until copies are purged |
| Replay if Bearer token leaks | Possible | Possible |
| Scope/audience/expiry enforcement | RS verifies from AS/valid cache | RS verifies claims and profile, plus policy |

**Opaque tokens excel at reducing publicly exposed info in the token itself**, yet are not an "automatic privacy guarantee." Introspection responses, AS logs, subject mappings, and backups can still hold personal data. **JWTs likewise do not make privacy design impossible**, yet require extreme care with issued claims and copies outside AS control.

### 18.1. Never equate JWT encryption with JWT signing

Signed-only JWTs (JWS) have readable payloads, even though they cannot be altered while preserving a valid signature. Encryption (JWE) is a separate choice with distinct trade-offs. **Never use JWT signing as a mechanism to erase/hide issued data.**

## 19. Legal holds and retention exceptions: grounded and time-bounded

Personal data protection policies are shaped by applicable laws, contracts, processing purposes, and controller/processor roles. For instance, frameworks like GDPR include **storage limitation** principles and erasure rights under certain conditions, alongside possible **exceptions** for legal obligations or recognized legal rights/interests. None of these **creates one universal TTL for access tokens or logs**.

Never turn a technical interpretation into a legal conclusion. Implementation policies must be confirmed by data owners/compliance teams in context.

### 19.1. What does a valid hold require?

| Attribute | Purpose |
|---|---|
| `hold_id` | ID for auditing/reconciliation |
| `reason_category` | States the grounded retention purpose |
| `authorized_owner` | Who approved and bears accountability |
| `scope` | Which data/subjects/token families are held |
| `approved_at` | Approval timestamp |
| `review_at` | Mandatory review date |
| `release_conditions` | When the hold must lift and purge proceed |
| `access_controls` | Who is allowed to access retained data |

**Holds must never be ownerless permanent flags with no review schedule.** If only proving a revocation event is needed, retaining raw tokens, IPs, emails, or profile data is unnecessary.

### 19.2. Transparency about deletion status

A progress report should distinguish:

- **DELETION_REQUESTED:** valid request received.
- **ACCESS_DISABLED / REVOCATION_COMMITTED:** tokens/grants no longer accepted by AS.
- **ACTIVE_STORES_PURGED:** active data stores processed.
- **CACHE_INVALIDATED:** in-scope caches cleared/TTLs expired.
- **BACKUP_LIFECYCLE_PENDING:** snapshots kept per published cycle, with restore controls.
- **HELD_WITH_BASIS:** specific data held under a grounded exception and review schedule.
- **VERIFIED_COMPLETE_WITH_SCOPE:** policy-covered items proven complete.

Never use a single `deleted=true` flag to blur the difference between active-DB deletion and backup retirement.

## 20. Pseudocode: idempotent and safe deletion workflow

The example below depicts **orchestration logic**, not runnable code or a substitute for IAM/privacy compliance reviews.

```text
request_deletion(request):
    authenticate_and_authorize_requester(request)
    target = resolve_issuer_tenant_subject_scope(request)
    policy = load_approved_retention_policy(target)
    operation_id = stable_authorized_operation_id(request)

    if existing_operation(operation_id):
        return existing_status_without_repeating_side_effects()

    obligations = classify_data_and_approved_exceptions(target, policy)
    record_minimal_deletion_job(operation_id, target, obligations)

    # Chặn issuance/use trước khi dọn các record phục vụ xác thực.
    revision = commit_revoke_and_issuance_barrier(target)
    enqueue_authenticated_cache_invalidation(target, revision)

    for store in obligations.active_stores:
        if store.has_approved_hold:
            mark_scope_held_with_review_deadline(store)
            continue
        if store.retention_deadline_not_reached:
            mark_pending_until_deadline(store)
            continue
        delete_with_scope_and_revision_guard(store, target, revision)
        record_minimal_completion_evidence(store)

    enqueue_backup_restore_reconciliation(target, revision)
    verify_introspection_inactive_and_resource_server_denial(target)
    return scoped_progress_or_completion_receipt(operation_id)
```

**Steps may be asynchronous and repeatable**. Workflows must not declare deletion finished right after emitting an event, before consumer receipts arrive, or while audits/backups remain in scope to handle.

### 20.1. Tracking per-store progress

```json
{
  "operation_id": "del-abc123",
  "policy_version": "privacy-v5",
  "revocation": "COMMITTED",
  "results": [
    {"store": "token-primary", "status": "PURGED"},
    {"store": "grant-mappings", "status": "PURGED"},
    {"store": "rs-introspection-cache", "status": "VERIFIED"},
    {"store": "security-audit", "status": "HELD_WITH_APPROVED_DEADLINE"},
    {"store": "backups", "status": "LIFECYCLE_PENDING"}
  ],
  "overall_status": "PARTIALLY_COMPLETE"
}
```

Progress-status APIs also require caller authorization; avoid exposing store names, subject IDs, or sensitive hold reasons unnecessarily. The example clarifies **not reporting absolute completion before everything is complete**.

### 20.2. Guarding against rewrite races

A client/AS instance handling refreshes or signup retries could recreate records after a deletion job ran. Require:

- **Write barriers/security epochs** at the issuance source.
- Idempotent deletion workers and policy-version checks.
- Reconciliation jobs finding **late writes** after the barrier timestamp.
- Auditing every provisioning flow capable of recreating subject mappings.
- Restore logic refusing to revive deleted data or revoked credentials.

Never treat one SQL DELETE as finished if write paths remain unrestricted.

## 21. Realistic scenario 1: user disconnects an application's access

A user previously allowed **Orders Portal** to access `orders-api` with scope `orders:read`. Later, the user visits the connected-apps page and chooses **disconnect application**. This differs from deleting the entire account.

Illustrative details:

```text
issuer: auth.example.test
subject: employee-123
client: orders-portal
grant: grant-orders-456
scope: orders:read
active AT: AT1
current RT: RT7
```

### 21.1. Proper scope

1. Authenticate the requester and identify **Orders Portal's grant**, without deleting all of the user's OAuth grants.
2. Revoke/disable the grant and associated RT family so **no new ATs are issued**.
3. AS/RS ensure AT1 is rejected per grant-revocation policy; verify introspection.
4. Invalidate introspection caches at Orders API, bounding positive-cache windows.
5. Delete token records, RT family metadata, and grant mappings at retention deadlines; keep minimal tombstones/audits if needed for replay detection or accountability.
6. **Do not automatically delete orders** solely because the user disconnected an app, unless separate business rules require it.

### 21.2. Post-action data matrix

| Data | Immediate effect | Retention effect |
|---|---|---|
| AT1 | Inactive once revocation takes effect | Purge record on deadline |
| RT7 / RT family | Cannot refresh | Keep minimal reuse record, purge when purpose ends |
| Grant mapping | Marked revoked/closed | Delete/de-identify per policy |
| RS introspection cache | Invalidated or expires within bounded TTL | Never retain subject/scope beyond policy |
| Audit "user disconnected app" | Records minimal receipt | Purge/de-identify when purpose ends |
| Orders domain data | **Not auto-deleted** | Follows separate transaction data lifecycle |

**Never confuse user disconnect with whole-account data erasure.** The same subject may hold multiple other valid clients/grants.

## 22. Realistic scenario 2: account deletion while keeping grounded incident audits

A user submits a personal-data deletion request. The platform holds:

- 6 previously issued access tokens, 2 unexpired.
- 1 refresh token family for a mobile device.
- Introspection caches across 3 RS instances.
- App access logs and an account-related security incident.
- Backup snapshots running on a published schedule.

**The right workflow is not** `DELETE FROM users WHERE email = ...` followed by announcing all data is gone.

### 22.1. Illustrative processing flow

| Step | Action | Verification status |
|---|---|---|
| 1 | Verify requester, issuer/tenant, and subject mapping | `REQUEST_VALIDATED` |
| 2 | Classify data/exceptions and select retention policy version | `SCOPE_RESOLVED` |
| 3 | AS revokes related grants/sessions/RTs | `ACCESS_DISABLED` |
| 4 | Test introspection with canary tokens/controlled verification path | `REVOCATION_VERIFIED` |
| 5 | Purge eligible subject mappings/token records, block late writes | `ACTIVE_PURGE_CONFIRMED` |
| 6 | Invalidate RS caches and verify across 3 instances | `CACHE_VERIFIED` |
| 7 | Process logs per purpose-specific retention | `LOG_SCOPE_RESOLVED` |
| 8 | Retain incident audits minimally if grounded hold applies, with review schedule | `HELD_WITH_BASIS` |
| 9 | Snapshots continue lifecycle and must reapply ledger on restore | `BACKUP_LIFECYCLE_PENDING` |
| 10 | Issue report of completed scope and remaining incomplete parts | `PARTIAL_OR_SCOPED_COMPLETE` |

**Never retain incident audits forever merely because "security needs it."** When retention is required, enforce minimal info scope, owner approval, deadline, and separate access rights.

### 22.2. Privacy and security can both hold true

Identifiers no longer needed for authentication and valid processing purposes should be deleted/de-identified per policy. Meanwhile, a minimal **token fingerprint** or **security epoch** may remain necessary to block revoked credentials; prove that timeframe has valid grounds and no better data-reducing design exists.

## 23. Realistic scenario 3: accidentally deleting RT tombstones too early

Suppose the AS implements refresh token rotation:

```text
09:00  RT1 được dùng hợp lệ, AS cấp RT2
09:00  RT1 = CONSUMED
09:01  Cleanup job xóa mọi record có status != ACTIVE
09:02  Một request dùng RT1 lần nữa
```

If the AS completely erased RT1's info, it may not recognize this as a **consumed RT** belonging to any family. Depending on implementation, the AS might merely return `invalid_grant` instead of detecting reuse and revoking the active family, losing a policy-mandated protection layer.

### 23.1. Remediation

1. Separate **state used for validation** from **record deletion deadlines**.
2. Keep minimal fingerprints/generations/consumed markers sufficient for reuse detection.
3. Base retention on **meaningful replay windows**, not short AT TTLs.
4. Never store raw RTs when keyed fingerprints suffice.
5. Delete tombstones once approved deadlines arrive, rather than retaining forever.
6. Test RT reuse before/after retention limits; clearly document detection boundaries.

**Privacy does not demand dropping anti-replay protection**, yet security also does not justify keeping all raw credentials forever.

## 24. Realistic scenario 4: deleted at primary yet backup restores token

```text
T0: AT1 ACTIVE trong snapshot
T1: AT1 bị revoke và subject yêu cầu xóa
T2: Token record được purge ở primary
T3: Store gặp sự cố, phục hồi snapshot T0
T4: AT1 lại xuất hiện trong snapshot; nếu AS không có barrier -> nguy cơ active
```

**Required controls:**

- Durable deletion/revocation ledger or security epoch that never rolls back with snapshots.
- Restore gate blocking AS issuance/introspection on old state until the ledger is applied.
- Reconciliation deleting subject data for effective post-snapshot requests.
- Verifying all RS/gateway caches are invalidated.
- Auditing restores, recovery times, and resurrected-record counts in isolation.

This is why **deletion workflows must be part of disaster recovery plans**, not just batch jobs running during normal operations.

## 25. Realistic scenario 5: logs previously recorded raw bearer tokens

The AS optimized its token store to hold only HMAC fingerprints, yet the API gateway logged:

```text
GET /orders/123 Authorization: Bearer <opaque-access-token>
```

After the user requests deletion, the token record is purged from the AS while logs still hold copies of the raw token. **Opaque tokens cannot protect privacy when telemetry retains raw credentials**.

### 25.1. Prevention

- Use a log schema allowlist: `request_id`, `route_template`, `http_status`, `decision`, `duration`.
- Redact `Authorization`, `Cookie`, `DPoP`, `token`/`refresh_token`, and client secrets across all loggers/agents.
- Never allow tokens in URLs, queries, debug exceptions, crash reports, or DLQs.
- Include log indexes/replicas/exports/backups in retention maps.
- Restrict telemetry read and export rights by purpose.

### 25.2. Once exposure is detected

A log holding raw bearer ATs is a potential **credential exposure incident**:

1. Isolate/fix the source writing new logs.
2. Confirm whether tokens remain live and their permission/target scope.
3. Revoke appropriate tokens/grants and verify RS denial within SLO.
4. Inventory log copies, sent alerts, support tickets, and retention.
5. Purge/restrict copies under grounded incident/privacy policies.
6. Run regression tests with synthetic sentinel tokens.

**Purging logs does not replace revocation; revoking does not replace purging logs.** The two address different risks.

## 26. Testing lifecycle-based deletion policies

Tests must traverse **AS/token store → introspection → RS/gateway → caches → logs/processors → backup/restore**. Testing a single SQL DELETE is insufficient.

| Test case | Condition | Expectation |
|---|---|---|
| Unexpired AT | `now < exp`, unrevoked | Retention job does not accidentally delete active record |
| Expired AT | `now >= exp` | Introspection inactive even before cleanup runs |
| Expired AT before `delete_after` | Record remains due to approved buffer | RS disallows usage |
| Expired AT at `delete_after` | No holds or dependencies | Record purged per policy |
| Early-revoked AT | Has `revoked_at` | Introspection inactive prior to physical delete |
| Concurrent revoke and delete | Two workers process same token | Never re-enables or grants wrong access |
| Duplicate delete operation | Same `operation_id` processed 3 times | Idempotent, consistent outcome |
| Out-of-order events | Older event arrives after newer revision | Never restores stale data/state |
| Wrong-tenant deletion | Identical subject strings across two issuers/tenants | Never deletes another tenant/issuer |
| Unauthorized requester | Caller knows `sub` without permission | Rejects; never reveals user existence if disallowed |
| User revokes one client | Other clients/grants remain valid | Processes only the requested grant |
| User deletes entire account | Multiple grants/sessions | Disables exact token set per policy |
| Single-use RT | RT1 -> RT2 | RT1 consumed, RT2 current |
| RT reuse while tombstone retained | RT1 re-presented | Replay detection and family action match policy |
| RT tombstone reaches purge deadline | Retention purpose ended | Purges data at deadline |
| RT tombstone deleted too early | Replay within policy window | Test fails, flags design flaw |
| Disabled client | AT still within `exp` | Policy gating blocks AT if required |
| Re-enabled client | Pre-incident token unexpired | Never resurrects revoked tokens |
| Wrong introspection caller | RS uses invalid credentials | AS returns 401 caller auth, discloses no token metadata |
| AS returns `active:false` | Missing or revoked record | RS denies |
| AS timeout | No valid remaining cache | RS fails closed, service error |
| Active RS cache at revocation | Positive entry predates revocation | Measures revocation-to-denial and invalidation |
| Positive cache near `exp` | Token has 5s left, cache policy 20s | TTL never exceeds 5s |
| Cache holding `sub` | Subject deleted per policy | Cache invalidated/expired within bounds |
| Wrong-audience cache | Orders cache used at Payments | Never shares results across contexts |
| Logger / APM / DLQ | Request with synthetic sentinel token | Zero raw tokens in stored data |
| HMAC fingerprint | Fingerprint in audits/logs | Has appropriate retention and read rights; never treated as anonymous |
| Cleanup worker error | Storage timeout mid-batch | Idempotent retry; never reports completed |
| Partial completion | AS purged, analytics lags | Receipt reports pending, never full completion |
| Grounded legal hold | Only one audit record held | Out-of-scope records still purge on time |
| Hold expires | Reaches `review_at` or release | Purges due data |
| Late write | Refresh running during deletion barrier commit | Never mints AT2/RT2 out of policy |
| Old backup snapshot | Snapshot holds revoked token | Restore gate reapplies revocation/deletion ledger |
| Backup key reuse | Key version destroyed yet plaintext copies remain | Never claims cryptographic erasure complete |
| Multi-region | Replica lag/uneven deletion | Per-region reconciliation and SLOs |
| Backup lifecycle | Snapshot reaches deadline | Proves lifecycle expiry/deletion per storage capability |
| RS scope/audience | Active token with wrong aud/scope | Denies; never substitutes deletion state for authorization |
| Data subject request | Verified request | Accurate scope/exceptions and minimal receipt |
| Unauthenticated request | Submitted email lacks authority verification | Neither deletes nor discloses user metadata |
| Processor export | Data shared per contract | Actions/receipts match contractual scope |
| Retention policy update | Policy v5 replaces v4 | Migration/reconciliation without infinite extension |
| Operation receipt | Some stores still pending | Never emits false `complete=true` |

### 26.1. "No token resurrection" restore test template

```text
setup:
  issue AT1 with exp in the future
  snapshot token store while AT1 is active
  revoke AT1 and commit security epoch/deletion ledger
  purge AT1 active record under approved policy

exercise:
  restore old snapshot in isolated environment
  replay security epoch/deletion ledger
  invalidate caches and reconcile subject deletion

assert:
  introspect(AT1).active == false
  request_to_RS_using_AT1 == DENIED
  subject mappings marked deleted are not exposed
  no issuance from deleted grant/session
```

**Never re-test using production bearer tokens in shared environments**. Use test credentials, isolated recovery storage, and verification evidence under approved procedures.

## 27. SLOs and metrics for data deletion

A deletion policy must **measure completion**, not merely count job runs.

| Metric | Question |
|---|---|
| `expired_token_cleanup_lag` | How long after AT expiration does policy purge occur? |
| `eligible_records_backlog` | How many due records remain undeleted? |
| `deletion_request_to_access_disable` | How long from valid request to revocation/disablement? |
| `deletion_request_to_active_purge` | How long to delete from active stores? |
| `deletion_workflow_completion_latency` | How long to reach scoped completion status? |
| `deletion_partial_failure_rate` | How many store consumers failed or remain pending? |
| `deletion_reconciliation_lag` | How far behind are replicas/processors? |
| `security_hold_due_for_review` | How many holds have reached review deadlines? |
| `backup_snapshot_age_at_retirement` | Are backups kept past policy? |
| `restore_revoked_token_resurrection_checks` | Do restores make revoked tokens active again? |
| `rt_replay_detection_after_cleanup` | Did cleanup disable reuse detection? |
| `cache_data_after_deletion` | Do RSs hold token/subject data past deadline? |
| `privacy_receipt_accuracy` | Do receipts falsely report complete while pending? |
| `raw_token_in_logs_violations` | Were any tokens/RTs/secrets emitted to telemetry? |

### 27.1. SLOs must state clear boundaries

Illustrative **internal SLO example**:

> Once a deletion request is authenticated, the system commits the revocation/issuance barrier within the approved operational target; active stores in request scope are processed before their respective deadlines. Backups have separate retention and restore reconciliation published in policy.

SLOs must add **real organizational numeric targets**, deployment regions, percentiles, and valid exceptions; the example here shows only **commitment structure**, not an OAuth standard or legal commitment.

### 27.2. Metrics also have lifecycles

Never record `user_email`, raw `sub`, raw bearer tokens, RTs, or per-user HMAC fingerprints in metric labels without necessary purpose. High-cardinality metrics also strain observability. Group by `store`, `reason_code`, `policy_version`, and record totals; when investigating a single request, use `operation_id`/authorized audit records.

## 28. Operational runbook for a retention/deletion run

### Before running

1. Confirm **policy version**, owner, data inventory, and store/region scope.
2. Verify `exp`, `delete_after`, RT reuse retention, and legal/security holds.
3. Verify AS/RS separate token validity from physical retention.
4. Confirm purge-eligible sets exclude active grants/sessions still needed.
5. Prepare batch limits, indexes, SLOs, and rollback plans **that never restore revoked tokens**.
6. Configure safe logging for deletion workers; never print raw tokens, RTs, profiles, or secrets.

### While running

1. Commit revocation/issuance barriers for events needing access blocked.
2. Delete in batches/partitions using revisions/CAS to prevent issuance races.
3. Process caches/replicas/processors and record per-store receipts.
4. Retry idempotently, classify storage/hold errors, and monitor backlogs.
5. Do not halt the whole workflow if one store fails; yet **never claim completion** if mandatory stores lag.
6. Monitor introspection, RT replay detection, and RS authorization; never degrade protections.

### After running

1. Verify due records are gone from in-scope active stores.
2. Verify tokens are inactive and no new tokens issue from deleted grants.
3. Reconcile caches, event consumers, analytics, logs, and backup lifecycles.
4. Produce conditional receipts: **completed/pending/held/failed**.
5. Verify backup restore runbooks/reconciliation remain valid after policy updates.
6. Close incidents/tickets only with clear scoped evidence; schedule hold reviews and report exceptions.

## 29. Common misconceptions

**"Once a token expires, its data is deleted."** False. `exp` is credential usability limit; records/logs/backups can persist afterward.

**"Revoking a token means erasing all metadata."** False. Revocation changes validity; tombstones/audits can remain per policy.

**"Ran SQL DELETE, so zero copies remain."** Uncertain. Replicas, WALs, snapshots, exports, and logs have separate lifecycles.

**"Opaque tokens are anonymous data because they are random strings."** Not automatically. The AS can tie fingerprints to subjects, clients, sessions, and transactions.

**"HMAC fingerprints are definitely not personal data."** False if still linkable to an individual through system records.

**"Privacy compliance requires deleting RT tombstones immediately on rotation."** Not necessarily; bounded minimal retention may be required to detect replay.

**"Security allows keeping all audits forever."** No. Purpose, grounds, deadlines, and access controls must be defined.

**"Deleting from the AS alone stops RSs from knowing the subject."** False. Introspection caches, logs, gateways, and downstream services can still hold metadata.

**"Introspection `active:false` proves every record was deleted."** False. It is a token-validity check result, not proof of physical erasure.

**"Cache TTLs can exceed `exp` because the AS will revoke later."** False. Positive caches must never extend token validity past `exp`.

**"Destroying the HMAC lookup key deletes all token data."** False. HMAC does not encrypt records; metadata/logs/raw tokens can persist, and destroying the key can blind lookups for live ATs/RTs.

**"Encrypting data is enough; deletion is unnecessary."** No. Encryption protects confidentiality; retention, deletion, and key destruction are separate lifecycle issues.

**"Any user sending an email must have that account deleted by the AS."** No. Requests require authority verification and exact issuer/tenant/subject identification.

**"Deleting an account means deleting all orders and transaction records."** Do not assume. Domain data has distinct rights/duties and retention policies.

**"Backups hold old versions, so deletion does not need to worry about them."** False. Restores can resurrect deleted data or revoked tokens.

**"Revoked tokens can be re-enabled after restore to reduce disruption."** Unsafe if policy requires irreversible revocation; mint new tokens via valid flows instead.

**"Once a deletion event is emitted, complete status can be returned."** False. Events can be delayed/lost before consumers finish.

**"Every data deletion request has the exact same legal deadline worldwide."** False. Obligations depend on law, role, purpose, and applicable exceptions; do not insert a universal number into lessons as law.

**"Valid legal holds never need review."** False. They need owners, scope, grounds, review deadlines, and release when conditions end.

**"Logs without raw tokens contain no personal data."** Uncertain; subject IDs, IPs, grant/client references, and event correlations can still link to a person.

## 30. Policy-driven data deletion design checklist

1. **Build a complete data inventory:** AS token store, RT families/grants, account mappings, RS caches, logs, processors, backups.
2. **Distinguish expiration, revocation, logical deletion, and physical erasure** across schemas, APIs, and dashboards.
3. **Classify data purposes:** authentication, authorization, replay detection, audits, telemetry, domain data.
4. **Set per-group retention deadlines** with triggers, purposes, owners, policy versions, and deletion methods.
5. **Never treat example TTLs as OAuth standards**; align real values with threat models and applicable duties.
6. **AS checks `active`, `exp`, revocation/grant/client state**, never inferring validity from row presence.
7. **Revoke/disable active credentials before purging** in access-termination requests.
8. **Support RFC 7009 where appropriate**, yet never treat the revocation endpoint as a user/log erasure API.
9. **Verify requester authority**, distinguishing issuer/tenant/sub and grant/session scope.
10. **RT rotation keeps minimal consumed tombstones**, never deleting ahead of replay policies.
11. **Never store raw ATs/RTs in token stores/logs/metrics** unnecessarily; use key-managed fingerprints/HMACs.
12. **Never treat HMAC as anonymity**; still enforce retention on user-linkable identifiers.
13. **Introspection returns minimal metadata** and restricts caller access; never send full user profiles.
14. **RS positive cache TTLs never exceed `exp`** and obey revocation/privacy policies.
15. **Invalidate caches by token/grant/subject scope** on relevant deletion events.
16. **Build durable workflows with operation IDs**, per-store statuses, idempotent retries, and revision guards.
17. **Place issuance/write barriers** so no new ATs/RTs or subject mappings form after deletion commitment.
18. **Delete safely in batches/partitions**, avoiding AS congestion or deleting held records.
19. **Maintain grounded legal/security holds with review deadlines**, never infinite retention.
20. **Include logs, APM, exports, DLQs, and third-party processors** in retention/deletion plans.
21. **Manage backup lifecycles** per storage capability and published policies.
22. **Restores must reapply deletion/revocation ledgers**, verifying old tokens never resurrect.
23. **Scope cryptographic erasure accurately**, never claiming HMAC lookup-key destruction erases metadata.
24. **Keep audits minimal yet verifiable**, without turning deletion receipts into new data lakes.
25. **Measure backlogs/deletion latency/partial failures**, limiting information inside metrics.
26. **Test multi-region/replica lag/lost or out-of-order events** and AS/RS cache consistency.
27. **Test RT replay detection after cleanup**, never sacrificing security to early purges.
28. **Test restore/failover and late-write races**, not just happy-path DELETEs.
29. **Never report "fully deleted" while backup lifecycles, legal holds, or consumers remain pending**; use scoped receipts.
30. **Review policies periodically** as TTLs, grants, legal mandates, and AS/RS architectures evolve.

## 31. Conclusion

**Policy-driven data deletion** in OAuth 2.0 opaque-token systems is managing the **entire data lifecycle**, not merely running `DELETE` when an access token expires. **Expiration** ends validity; **revocation** renders credentials inactive early; **deletion/erasure** reduces or removes data from relevant stores according to defined purpose, duration, and scope.

Good design balances **privacy with security**: retaining no raw bearer tokens or unneeded subject details, while keeping minimal state required to detect RT replay, block issuance from revoked grants, and prevent token resurrection after restores. With opaque tokens, the AS manages state and RSs introspect per RFC 7662, yet **RS caches, logs, backups, and processor exports still require separate retention/deletion policies**. Completion must be proven through **idempotent workflows, per-store receipts, revisions/epochs, restore reconciliation, retention metrics, and end-to-end testing**.

**Standards and reference frameworks:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); **RFC 7009 (Token Revocation)**; **RFC 7662 (Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint, for distinguishing fingerprints from HMAC lookups); RFC 8705 (mTLS certificate-bound tokens); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**. Data minimization, storage limitation, and erasure-request principles must be checked against **applicable legal frameworks, contracts, and data-protection policies**, rather than deriving one universal TTL/deletion mandate from OAuth RFCs.
