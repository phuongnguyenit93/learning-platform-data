# Backing Up the Token Store

> **Chapter:** Token storage  
> **Lesson:** Backing up the token store  
> **Scope:** OAuth 2.0 opaque access tokens, Authorization Server (AS), Resource Server (RS), introspection per RFC 7662, revocation per RFC 7009, token/grant/refresh-family storage systems, and incident recovery operations.  
> **Objective:** Understand which data must be backed up, how to protect copies, preserve consistency across tokens and grants, define RPO/RTO, use snapshots/PITR, and especially **never accidentally restore revoked tokens back to valid after a restore**.

## 1. Backing Up a Token Store Is Not Just Copying a Database

An **opaque access token** may simply be a random secret string such as:

```text
access_token = "jG9r...k3Qp"  // Giá trị giả định, không phải token thật
```

The AS maintains state linked to the token: issuer, client, scope, audience, issuance/expiration timestamps, grant, revocation, sender binding, and other policies. When an RS needs to verify a token, it typically calls **OAuth 2.0 Token Introspection** to receive `active` along with appropriate metadata.

If the token store is lost, the system can:

- Fail to verify tokens that should still be valid.
- Fail to issue or refresh tokens properly.
- Lose information on **which tokens were revoked**.
- Lose **refresh token rotation** state and indicators of previously consumed tokens.
- Lose session–grant–token links, making logouts and account lockouts inconsistent.
- Cause different RSs to observe conflicting states due to caches/replicas.
- Lose audits required for security incident investigations.

A **backup** is a copy of data and metadata usable to recover toward a defined objective. A **restore** is the process of rebuilding usable state from backups and additional change records if available. They are not identical: a backup file existing **does not prove** the system recovers safely.

What sets a token store apart from ordinary business data is: **restoring stale state can alter authentication and authorization decisions retroactively**. A token revoked at 10:05 must not become active again merely because the database was restored from a 10:00 snapshot.

## 2. Distinguish Three Storage Places Before Planning Backups

In an OAuth architecture, three stores can carry similar-sounding names:

| Storage location | Data typically kept | Needs backup? | Notable hazard |
| --- | --- | --- | --- |
| **AS token/grant store** | Opaque token lookups, grants, refresh token families, revocations, linked clients/sessions | Yes, if it is the durable source of truth | Old restores drop revocations or reinstate canceled rights |
| **Backend/BFF token store** | Decryptable access/refresh tokens, user session bindings | Depends on session persistence needs; usually yes if sessions must survive outages | Backups hold ciphertext decryptable into bearer credentials |
| **RS introspection cache** | Verified `active`, `aud`, `scope`, `exp` results | Usually **should not** be backed up as source of truth | Stale cache post-restore may honor revoked tokens |

An OAuth backend client using `client_credentials` might keep short-lived access tokens strictly in memory and request fresh ones when needed; **backing up access tokens is not strictly necessary**. A BFF preserving long-lived login sessions may need to back up encrypted refresh tokens and session metadata, while protecting keys and token lifecycles.

The RS should treat its introspection cache as **rebuildable data**. On restarts or post-restore, the safe default is **clearing caches and re-introspecting** rather than loading an old snapshot containing `active: true` and treating it as authorization.

This lesson focuses primarily on the **AS token store** because it determines opaque reference token validity, while noting important differences for BFFs and RSs.

## 3. Which Entities Must Be Backed Up?

A real-world token store may split data across multiple tables or services:

| Entity | Example fields | Why relevant to restore? |
| --- | --- | --- |
| **Opaque access token record** | lookup key, client, grant, audience, scope, `exp`, `nbf`, `revoked_at` | Determines whether current tokens are active |
| **Authorization grant** | subject, client, consent, grant status, version | One revoked grant can invalidate many tokens |
| **Refresh token family** | family ID, parent ID, current token version, consumed/reused, revoked | Prevents replaying rotated tokens |
| **Client registration/policy** | client status, allowed grants/resources, credential metadata | Locked clients must stay blocked from getting tokens |
| **Subject/session dependency** | account disabled, session/logout state, auth version | May be a precondition for tokens to stay active or refreshable |
| **Revocation events/ledger** | target, sequence, commit time, policy epoch | Needed to prevent rollback and recover acknowledged revocations |
| **Audit/outbox** | request correlation, action, event version, delivery state | Supports investigation and replaying invalidations |
| **Key metadata** | lookup key ID, encryption key ID, algorithm/version | Ensures proper reading/lookup after key rotations |

Not every system stores all entities in the same database. There can be separate **token DBs**, **grant DBs**, **identity stores**, **secret managers**, **message brokers/outboxes**, and **KMSs**. Backup plans must treat these as **one logical state set** and define consistency boundaries across systems.

For example, a token record may have `revoked_at = null` while its linked grant was revoked. If token and grant are restored to **two different points in time**, the AS can make wrong decisions.

## 4. Source of Truth, Caches, and Rebuildable Data

One question to answer before choosing backup tools:

> **If this data disappears, which component has authority to recreate the exact latest state?**

Classification:

- **Source of truth:** committed state that authorization/revocation requests must rely upon; needs backups or equivalent durability.
- **Rebuildable data:** introspection caches, metadata lookup caches, or indexes derived from primary data; usually safe to wipe and rebuild.
- **Historical/audit data:** not always queried directly for `active` decisions, yet crucial for investigations, audits, or proof of revocation.
- **Secrets/keys:** follow their own lifecycles in KMS/HSM/secret managers; a database backup alone cannot read encrypted data if keys are lost.

**Never treat a Redis snapshot as a complete backup** just because the app currently uses Redis for token lookups. Know whether Redis is a durable source of truth or just a cache, and whether persistence/replication meets RPO/RTO.

Likewise, a running replica **does not automatically replace backups**: accidental deletes, bad permission updates, or malware can propagate to replicas almost instantaneously. Backups must support recovering **to a pre-incident point**, paired with protections for newer security-critical state.

## 5. Overall Backup Architecture

```mermaid
flowchart TB
    subgraph Online["Hệ thống phục vụ"]
      AS[Authorization Server]
      TS[(Token + Grant + Refresh State)]
      OUT[(Transactional Outbox / Revocation Ledger)]
      RS[Resource Server + Introspection Cache]
      AS --> TS
      AS --> OUT
      RS -->|Introspection| AS
    end
    TS -->|Consistent snapshot + WAL/log| BK[(Encrypted Backup Storage)]
    OUT -->|Durable journal / checkpoint| BK
    KMS[Key Management / Secret Store] -->|Quản lý key riêng| BK
    BK -->|Phục hồi trong vùng cách ly| ST[(Restore Staging)]
    ST -->|Xác minh integrity + revocation fence| G{Restore Gate}
    G -->|Pass| NEW[Token Store phục vụ mới]
    NEW -->|Cache flush / re-introspect| RS
```

The diagram shows a **recommended model**, not a mandatory OAuth RFC protocol. Across environments, the log source might be PostgreSQL WAL, MySQL binlog, a database change stream, an event store, or replication with durable checkpoints.

Crucially, **never put a newly restored database straight into service as soon as it boots**. Verify data timestamps, revocation state, keys, policies, and whether that data can safely authorize requests.

## 6. From “Backup Succeeded” to “Safe Restore”

A backup is valuable only when you can prove it is:

1. **Readable:** uncorrupted data, existing objects, sufficient access permissions during incidents.
2. **Intact:** not altered or substituted without authorization.
3. **Decryptable:** matching KMS/HSM keys and permissions exist without leaking keys.
4. **Consistent:** token–grant–refresh family and transactions share valid relationships.
5. **Fresh enough:** meets committed **Recovery Point Objective (RPO)**.
6. **Fast enough to recover:** meets **Recovery Time Objective (RTO)**.
7. **Validity-safe:** never re-accepts revoked, consumed, or expired credentials.
8. **Respecting operational boundaries:** old primaries are fenced and caches/replicas synchronize after cutover.

In simple workloads, a consistent snapshot + PITR suffices to restore a database; yet **security operations** additionally require handling changes that occurred **after the recovery point**.

That is why this problem demands coordination across database, security, identity, and SRE teams rather than merely scheduling `pg_dump`.

## 7. RPO and RTO for the Token Store

**RPO (Recovery Point Objective)** is the maximum time window of data changes that may be lost on recovery. **RTO (Recovery Time Objective)** is how long the service may remain disrupted before restoring target operations.

Example:

```text
Backup snapshot gần nhất: 10:00
Sự cố bắt đầu:           10:10
Có WAL tới:              10:09:55
RPO thực tế:             khoảng 5 giây thay đổi chưa được ghi vào recovery source

RTO mục tiêu:            15 phút để khôi phục endpoint cấp token/introspection
```

These numbers are **illustrative**, not commitments for a live system.

For token stores, never ask only “how many minutes of data at most can we lose?”. Ask further:

- Within the RPO window, **which tokens were issued**? Post-restore, clients may hold tokens the AS cannot find.
- **Which tokens/grants were revoked**? Post-restore, old tokens could look active if revocation events are lost.
- **Which refresh tokens were rotated**? Post-restore, old refresh tokens might appear unconsumed.
- **Which clients/subjects were locked**? Security policies might revert to pre-lock state.
- Which RSs are caching `active: true` from before/after the restore point?

**Even a few seconds of RPO can be unacceptable for critical revocations**. If the system requires “revocations must never be rolled back”, additional mechanisms are needed to preserve post-backup revocation state or perform conservative invalidation.

## 8. The Biggest Risk: Revoked Tokens “Resurrecting” After Restore

Consider this scenario:

```text
10:00  Snapshot AS token store: token T active, revoked_at = null.
10:05  Người dùng logout; AS commit revocation T.
10:07  DB primary bị hỏng; snapshot 10:00 được restore.
10:08  Nếu không replay revocation:
       token T lại có revoked_at = null.
10:09  RS introspect T từ AS đã restore:
       có nguy cơ nhận active=true.
```

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng / Admin
    participant AS as Authorization Server
    participant DB as Primary Token Store
    participant B as Snapshot 10:00
    participant RS as Resource Server

    DB->>B: T active tại 10:00
    U->>AS: Revoke T lúc 10:05
    AS->>DB: Commit revoked_at
    DB-->>AS: Commit OK
    Note over DB: 10:07 database lỗi
    B-->>DB: Restore bản cũ
    RS->>AS: Introspect T
    AS->>DB: Tra trạng thái T
    DB-->>AS: revoked_at = null trong snapshot
    Note over AS,RS: Nguy cơ cho phép token từng bị revoked
```

**This is not a bug specific to RFC 7662.** Introspection merely reflects facts the AS currently observes. If the AS loses the revocation event and lacks another data source, it **cannot deduce from the snapshot that T was ever revoked**.

### Three Protective Approaches

1. **Recover forward to a sufficiently fresh point using transaction logs/PITR**, capturing all revocations that must be preserved.
2. **A durable revocation journal/ledger, independent of or more durable than** snapshots, to replay revocations/grant-disables after restore. Journals must be protected, ordered/sequenced, and consistent with commits.
3. **Fail closed or invalidate a potentially affected token/grant cohort** if full revocation recovery cannot be proved—for instance, bumping a global/token-issuance epoch or blocking the entire pre-incident cohort under a safe policy.

There is no way to “inspect `exp` more closely” to tell whether a token was ever revoked. An unexpired token per `exp` can still be invalid due to revocation.

## 9. When Full Revocation History Cannot Be Verified

The real danger is **declaring recovery successful** once a backup finishes importing, even when the log gap between snapshot and outage is missing.

A safe recovery rule:

```text
Nếu KHÔNG chứng minh được các revocation quan trọng đã được replay:
  KHÔNG cho AS/RS tiếp tục nhận các token có thể chịu ảnh hưởng
  Cho đến khi:
    - tìm được nguồn trạng thái mới hơn đáng tin, HOẶC
    - vô hiệu hóa cohort token/grant liên quan, HOẶC
    - hệ thống áp dụng một policy bảo thủ tương đương.
```

An **epoch/fence** example scoped by issuer or grant:

```text
token_record.issued_epoch = 41
current_accept_epoch = 42

Nếu mọi token epoch < 42 được quy định là không còn hợp lệ:
  token epoch 41 -> active=false dù snapshot ghi revoked_at=null.
```

This is an **optional design mechanism**, not a standard RFC 7662 field. Epochs work only when **`current_accept_epoch`** is stored in a source shielded from rollback and AS/RS actually verify it when making decisions. If the epoch itself lived inside the old snapshot, restoring rolls back the epoch too and defeats the mechanism.

**Trade-off:** invalidating a large cohort forces users to re-authenticate and the system to mint new tokens. When revocation history is lost, that is often safer than re-accepting revoked tokens.

## 10. Refresh-Token Rotation Is Even More Sensitive Than Access-Token Revocation

Access tokens are usually short-lived; refresh tokens can live long and mint new access tokens. When supporting refresh token rotation:

```text
09:00  Refresh token R1 đang hợp lệ.
09:05  Client dùng R1 -> nhận R2; AS đánh dấu R1 đã tiêu thụ.
09:08  Snapshot cũ (09:00) được restore.
09:09  Nếu không replay rotation:
       AS có thể tưởng R1 còn hợp lệ.
```

In systems with **refresh token reuse detection**, consumed state, family versions, parent-child links, and family revocations are critical security data. If an old restore wipes `consumed_at`, the system can fail to detect replaying R1.

Must consistently back up or protect:

- Refresh family ID, token lookup/fingerprint, and current version.
- Consumed or revoked refresh token status.
- Re-issuance/rotation relationships (parent–child) when required by design.
- Timestamp and reason for family revocation.
- Grant/subject/client bindings of the family.
- Token epoch/version or anti-replay controls if present in the architecture.

**Never “work around” by turning off reuse detection during restore.** If rotation history cannot be trusted, a conservative choice is requiring re-authorization/re-login for affected families.

### Race Between Refresh and Backup

A snapshot taken between updating “consume R1” and “issue R2” can leave a broken family if the two operations are not transactionally consistent. Thus, proper rotation transactions or ordered idempotent event logs are needed. Consistent backups do not replace designing **correct issuance/rotation transactions**.

## 11. Common Backup Strategies

| Strategy | How it works | Strengths | Points to note |
| --- | --- | --- | --- |
| **Full snapshot** | Captures entire dataset at one timestamp | Relatively simple restore | Gap of lost changes from snapshot to outage |
| **Incremental backup** | Stores only changes since prior checkpoint | Saves space/transfer time | Dependency chains, multi-step restores |
| **Transaction log/WAL/binlog** | Continuously archives committed changes | Enables **Point-in-Time Recovery (PITR)** | Must guarantee archive durability and ordering |
| **Cross-region replica** | Syncs state to another region | Supports fast failover | Not a historical backup; wrong deletes propagate to replicas |
| **Immutable/offline backup** | Backup copies resistant to modification/deletion during retention | Reduces ransomware/admin mistake damage | Must manage keys, restore drills, and permissions |
| **Event/revocation journal** | Stores security changes as an ordered log | Helps recover revocation decisions | Replay must be idempotent and coordinated with commits |

Depending on data and product, combine **hourly/daily snapshots + continuous WAL + protected revocation ledgers + immutable backups**. No single “nightly dump” schedule fits every token store.

### About `pg_dump` and Logical Snapshots

In PostgreSQL, a logical dump can provide a database-consistent snapshot per tool behavior, yet **does not automatically align with the exact same point** in a separate grant database, Kafka event store, or KMS. When splitting state across sources, a dedicated consistency/checkpoint mechanism is needed.

With managed databases, understand PITR capabilities, WAL retention, restore permissions, and encrypted snapshot behavior. Never assume the provider handles OAuth dependencies outside the main database.

## 12. Consistency Across Tokens, Grants, and Revocations in Backups

Suppose the AS uses two tables:

```text
tokens:
  T -> grant G, exp 11:00, revoked_at = null

grants:
  G -> revoked_at = 10:05
```

If tokens are snapshotted at 10:02 and grants at 10:06, the facts might still look sensible in this example. Yet backing up across multiple sources in different orders can produce a state **that never existed at any real point in time**.

Refresh rotation example:

```text
Token store snapshot: R2 mới được cấp.
Refresh family snapshot: current token vẫn R1.
=> Sau restore, hai nguồn mâu thuẫn.
```

Suitable approaches:

1. **One transactionally consistent database** for tokens/grants/refresh families whenever feasible.
2. **Coordinated distributed snapshots/checkpoints** when state spans multiple systems.
3. **Event sourcing or outbox pattern** with ordered logs and replay rules to rebuild consistent state.
4. **Reconciliation/fail-closed** for records whose relationships cannot be fully verified post-restore.

Do not recommend “restore token DB first, grant DB from its latest backup” without verifying timestamps. Document the **consistency boundary**: which datasets must share a transaction or logical checkpoint.

### Transactional Outbox

If the AS updates `revoked_at` and emits an invalidation event, one pattern is **writing state and the outbox event in the same transaction**. A worker later sends the event and marks delivery. On restore, the outbox reveals which events must be replayed. Idempotent consumers are required since redelivering the same event can occur.

However, the outbox **rolls back too** if restoring an old snapshot without WAL replay. It does not magically create durability beyond RPO; proper durability/replication is still required.

## 13. Transaction-Log Database Backup Model

An example workflow for PostgreSQL:

```text
Bước 1: Chọn một base backup nhất quán tại checkpoint C0.
Bước 2: Archive WAL liên tục kể từ C0.
Bước 3: Sao lưu manifest: checkpoint, timeline, timestamp, key IDs.
Bước 4: Ghi nhận điểm khôi phục an toàn C_target.
Bước 5: Restore base backup vào môi trường cách ly.
Bước 6: Replay WAL đến C_target, kiểm tính liên tục của log.
Bước 7: Kiểm grant, revoked, refresh family và key metadata.
Bước 8: Chỉ phục vụ sau khi restore gate PASS.
```

**PITR** recovers data to a chosen timestamp based on a base backup and transaction log chain. Exact mechanics vary by database/cloud provider and cannot be replaced by hot-copying an inconsistent database directory.

A pseudo-manifest:

```yaml
backup_id: as-state-2030-01-01-1000
database_id: as-token-state-prod
source_cluster: auth-primary
base_checkpoint: LSN-EXAMPLE-1000
wal_archive_complete_through: LSN-EXAMPLE-1009
backup_created_at: "2030-01-01T10:00:00Z"
data_encryption_key_id: kms-alias/token-backup
hmac_lookup_key_versions:
  - v4
  - v5
manifest_digest: "<signed-or-authenticated-digest>"
```

LSN names, keys, and IDs are **illustrative values**, not a real backup. Manifests need integrity and access protection; never include plaintext HMAC keys, client secrets, or bearer tokens.

### Why Verify Log Chain Continuity?

If a segment of WAL/binlog is missing, replay can fail or drop critical transactions. Never claim “recovered up to 10:09:59” when commits between 10:05–10:07 lack a reliable source.

Specifically, know the **latest revocation checkpoint acknowledged** in production before the outage. Without evidence of post-snapshot commits, take a conservative recovery path rather than guessing.

## 14. Backup Consistency and In-Flight Transactions

A trustworthy backup must distinguish:

- Transactions **committed before the checkpoint**.
- **Uncommitted** or in-flight transactions.
- Transactions committed **after the checkpoint** to be recovered from logs.
- Broker event sends **after commit** awaiting delivery confirmation.

For token issuance, the rule is **persist state before returning the bearer token**. Still, if a token was issued after the recovery point and its commit is absent from recovery sources, the client may hold an access token that the restored AS **cannot find**. This is usually a **false negative/availability impact**, not automatically an authorization bypass—provided the AS never grants access to tokens lacking records.

For revocation, losing transactions risks a **false positive authorization flaw**: a token that should be inactive gets treated as active. The two failures carry asymmetric risk.

For refresh rotation, restores missing transactions can both break sessions and create replay risk. Thus classify commits by **security event type**, not merely counting lost transactions.

## 15. HMAC Lookup Keys and Encrypted Data in Backups

The AS usually does not need to store raw opaque access tokens. It can store:

```text
lookup_key = HMAC-SHA256(K_lookup, raw_token)

database:
  lookup_key -> token/grant metadata
```

On restore, if `K_lookup` is lost, the AS cannot compute lookup keys for RS-submitted tokens, even if the database holds every record.

### How Should Keys Be Backed Up?

- Keep keys in a **KMS/HSM/secret manager** with dedicated backup/DR permissions and policies.
- Manifests store only **key identifiers and versions**, never raw keys.
- Ensure KMS availability in DR regions; document recovery procedures for key metadata/aliases.
- Verify that a DR application **can actually use the key**, not merely see an alias.
- Separate permissions to read database backups from permissions to decrypt/read secrets.
- Plan key revocation if backups/keys are compromised.

**A fully encrypted database backup whose decryption key is lost becomes unusable.** Conversely, if both backup and decryption key are stolen together, attackers can read the data inside. Balance availability and isolation.

### The HMAC Rotation Trap

If the AS stores only HMAC(K1, token) and not the raw token, old records cannot all be migrated to HMAC(K2, token) without the token itself. Operational handling:

1. Maintain a **versioned K1/K2 keyring** for the unexpired token window.
2. New tokens use K2; old tokens use K1 for lookup until expired or revoked.
3. Record versions or perform bounded multi-key lookups.
4. Delete K1 only after no tokens require K1 lookup and key usage retention ends per policy.

A restored backup may hold records using K1 even if the live AS already moved to K2. If K1 is gone, **fail closed/invalidate the affected cohort**, never accepting tokens from guessed metadata.

## 16. Backup Encryption and Independent Key Management

Token store copies contain sensitive metadata even without raw bearer tokens: identities, session/grant mappings, scopes, audiences, revocation history, and activity traces.

Therefore, enforce:

- **Encryption at rest** for backups using vetted algorithms/services.
- **TLS** when transferring data from databases to backup storage and onward to restore environments.
- **Envelope encryption/KMS** to protect data keys and manage key versions.
- **Integrity/authenticity** for backup manifests and objects; never verify only file length.
- **Least privilege:** backup accounts have permissions to read/create needed copies without implicit permission to delete all backups.
- **Separate users authorized to restore from users authorized to break retention** in high-risk systems.
- **Audit** all backup list/read/export/delete/restore operations.
- **Never put raw tokens, client secrets, or encryption keys** into filenames, paths, or object metadata.

**Note:** encrypting data before backup and encrypting the entire backup can be two separate layers. If a BFF stores encrypted refresh tokens, database backups must still be protected because ciphertext, AAD, session mappings, and key metadata remain valuable to attackers.

### Never Put the Key Inside the Same Box

A classic mistake:

```text
backup.zip
  token_store.sql
  db_password.txt
  encryption_key.txt
```

Anyone obtaining the backup file simultaneously obtains everything needed to read the data. Never bundle plaintext keys/credentials inside backups “for easy restores”. Instead, prepare DR workflows so authorized identities can **obtain or use keys via KMS/HSM**.

## 17. Protecting Backups Against Accidental Deletion and Ransomware

Replicating data to another region is insufficient if the same identity can delete both primary and copies. Consider:

| Mechanism | Purpose | Limitation |
| --- | --- | --- |
| **Immutable retention / object lock** | Blocks deleting/modifying backups within retention window | Choose retention and bypass rights carefully |
| **Separate security account/project** | Isolates blast radius from AS runtime | Requires controlled IAM and networking |
| **Offline or logically air-gapped copy** | Reduces mass deletion risk from compromised accounts | Increases restore complexity |
| **Versioning and cross-region copies** | Keeps multiple generations and recovery regions | Does not replace immutability or PITR |
| **MFA/approval for breaking retention** | Stops a single admin action from wiping all copies | Needs rehearsed emergency workflows |
| **Deletion/export monitoring** | Detects anomalous operations | Effective only if alerts and response are fast enough |

The “3-2-1” rule is a baseline framework for multiple copies and media, yet token stores must add **safe revocation/refresh-rotation verification on restore**. Multiple identical copies of stale or rolled-back state still fail to guarantee sound authorization.

## 18. Data Retention Boundaries and Privacy

Backups usually outlive active token data. This creates two challenges:

1. **Sensitive data lingers in backups** after tokens expire and online records are purged.
2. **Restoring an old snapshot can reintroduce deleted records** into the database without reconciliation/purge steps.

Establish clear policies for:

- How long token/grant/audit data is kept and for what purpose.
- Backup and key retention matching operational, legal, and applicable privacy requirements.
- Who may query historical backup data and why.
- How **re-deletion/reconciliation** runs post-restore using a trusted deletion/tombstone list.
- How backups past retention are purged, including secondary/DR copies.
- If using crypto-erasure, proving no decryption path remains for that data scope while understanding recovery impact.

Never declare one fixed retention schedule mandatory for all organizations: rules depend on jurisdiction, data type, and policy.

**Never use expired token data in backups to grant fresh access.** When recovering old records, the AS must still check current time, grants, revocations, and latest policies before returning `active: true`.

## 19. BFF/Server-Side Token Vault Backups Differ from the AS

A BFF may store encrypted access/refresh tokens to execute API requests on users' behalf. Because the BFF must recover **raw bearer tokens**, BFF backups are especially sensitive.

```text
AS token store:
  HMAC(T) -> trạng thái, grant, scope, aud, exp

BFF token/session store:
  session_ref -> encrypted_access_token
                 encrypted_refresh_token
                 encryption_key_version
                 tenant_id / subject_id / grant_id
                 session_expiry / refresh_version
```

Post-restore checks for the BFF:

- Are old session cookies still acceptable per policy?
- Does the BFF decrypt tokens only after verifying the right session/tenant?
- Does the restored refresh token ciphertext still match the **current family member**?
- Have grants or sessions logged out after the backup timestamp resurrected?
- If the BFF holds older state than the AS and the old refresh token is rejected by the AS, does the backend handle it properly or keep retrying?
- If the AS also restored to stale state, is there a risk of **both sides forgetting rotation/revocation**?

A conservative approach can be **invalidating BFF sessions impacted by an uncertain recovery gap** and requiring re-login. That is an intentional availability trade-off to protect access control.

### Never Back Up Raw Tokens to Test Environments

When restore testing is needed, use dummy tokens/isolated configs or a DR environment with production-grade security boundaries. Never download backups holding production tokens and user metadata onto developer laptops or weakly protected staging environments.

## 20. RS Introspection Caches Post-Restore: Prioritize Invalidation

A pre-outage introspection result:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

After a restore, an RS may still hold this cache. Yet token state at the AS may have changed during recovery: bulk token revocations, bumped grant versions, or rotated keyrings.

Thus, cutover procedures should:

1. Broadcast a new **cache generation/version** signal to RSs/gateways when supported.
2. **Flush stale introspection caches** or switch to a new generation namespace.
3. Require re-introspection through the AS that passed the restore gate.
4. Keep `exp`, `aud`, `scope`, `nbf`, and business permission checks on every request.
5. Never restore `active: true` from cache snapshots as current authorization proof.

If the AS is unavailable and caches pass TTL, the RS **must not extend permissions indefinitely**. If policy permits unexpired cache usage across outages, understand the exact revocation time bound and accepted risk.

**Never emit a “token restored = active” event to RSs.** Restoring data is not a new authorization grant.

## 21. Split-Brain and Switching Primaries After Recovery

Another dangerous situation is **both the old primary and restored primary serving traffic**:

```text
Cluster A: vẫn tiếp nhận revocation mới.
Cluster B: được restore từ backup cũ.
Một số RS hỏi A, một số RS hỏi B.
=> Cùng token T có thể nhận active=false ở A, active=true ở B.
```

**Fencing** is required:

- Establish a single authoritative source of truth/leader permitted to accept writes at any moment.
- Cut off write paths and sensitive introspection from the old primary once deselected.
- Guard DNS/service discovery/routing so RSs never hit regions that have not cleared the restore gate.
- Block lagging replicas from feeding stale data into the new primary.
- Verify transaction sequences, epochs, and grant state before admitting traffic.
- Audit cutover timestamps, cluster/timeline IDs, and approvers.

A backup holding “valid” data running alongside a conflicting source **is not a consistent recovery**. The problem lies in decision authority and update ordering, not only inside SQL files.

## 22. Time-Based Recovery: Token Expiry Does Not Pause During Outages

Validity time continues ticking while a system is down.

Example:

```text
10:00  Snapshot chứa token T exp=10:15.
10:05  Primary lỗi.
10:25  Restore xong từ snapshot 10:00.
```

At 10:25, T must be **inactive** even though the snapshot showed T active at 10:00. The AS must compare `exp` against a **trusted current clock**, never against `backup_created_at` or a “system time at backup”.

Similarly:

- A token with a future `nbf` at snapshot time may have reached activation time by restore; allow it only if its grant remains valid, unrevoked, and not blocked by recovery policy.
- Session absolute timeouts and refresh token expirations must still be evaluated against current time.
- Cache TTLs must never be extended by reusing the snapshot's `created_at`.
- Monitor clock skew across regions/AS replicas, especially when recovering onto hosts with drifted NTP.

**Never reset `issued_at`, `nbf`, or `exp` to restore time** to “keep customers logged in”; doing so extends credentials beyond original issuance policy.

## 23. A Restore Gate to Verify Safety Before Serving

One design pattern keeps the restored system **out of traffic** while running a mandatory checklist:

| Gate check | Goal |
| --- | --- |
| Snapshot + log chain verified | No missing/corrupt data claimed to be recovered |
| Backup manifest matches issuer/cluster | Never accidentally restore another environment's database |
| Key versions available | HMAC lookups and ciphertext decryption work |
| Token–grant–family consistency | No orphaned refs, no duplicate current refresh tokens |
| Revocation watermark current | No resurrected revoked tokens/grants |
| Refresh rotation state current | No re-accepting consumed refresh tokens |
| Client/subject policy reconciled | Locked accounts/clients do not silently reopen |
| Current time and expiry enforced | Expired tokens remain inactive |
| Primary fencing confirmed | No two independent leaders/AS states |
| RS cache invalidation prepared | Stale active caches cannot bypass recovery policy |
| Test introspection on known token states | Valid active tokens and revoked tokens yield right outcomes |
| Logs/alerts/audits enabled | State drift after cutover is observable |

### Operational Gate Pseudocode

```javascript
async function assertRestoreCanServe(ctx) {
  const manifest = await ctx.verifyBackupManifest();
  if (!manifest.valid || manifest.issuer !== ctx.expectedIssuer) {
    throw new Error("Wrong or untrusted token-store backup");
  }

  if (!(await ctx.verifyTransactionLogContinuity())) {
    throw new Error("Incomplete recovery log chain");
  }

  if (!(await ctx.requiredKeysAvailable())) {
    throw new Error("Missing HMAC/encryption key version");
  }

  if (!(await ctx.grantAndRefreshConsistencyPass())) {
    throw new Error("Inconsistent token/grant/refresh state");
  }

  // Giá trị watermark phải từ nguồn không bị rollback cùng snapshot.
  const recoveredSequence = await ctx.recoveredSecuritySequence();
  const requiredSequence = await ctx.authoritativeSecuritySequence();

  if (recoveredSequence < requiredSequence) {
    // Có thể chuyển sang kế hoạch revoke cohort/invalidate all
    // nhưng KHÔNG được tự pass.
    throw new Error("Revocation or refresh events not fully recovered");
  }

  if (!(await ctx.oldPrimaryFenced())) {
    throw new Error("Split-brain risk");
  }

  if (!(await ctx.cacheResetOrVersionBumpReady())) {
    throw new Error("Stale introspection cache risk");
  }

  return { safeToServe: true, recoveredSequence };
}
```

This is **policy-illustrating pseudocode**, not off-the-shelf backup software. `authoritativeSecuritySequence()` and `verifyTransactionLogContinuity()` must draw from **independent/trustworthy** sources of evidence. If both “required sequence” and “recovered sequence” come from the same rolled-back snapshot, the comparison creates a false sense of security.

If a critical check cannot be proven, the gate must **fail closed** or escalate to an approved risk-acceptance and token-invalidation procedure rather than automatically admitting traffic.

## 24. Incident Recovery Runbook: Step by Step

A practical runbook must be prepared **before** an incident and rehearsed periodically. Reference steps:

### Phase 1 – Detection and Isolation

1. Identify the incident: disk failure, cloud region loss, accidental deletion, ransomware attack, or logical corruption.
2. Halt dangerous write paths; prevent a failing process from continuing to destroy data/logs.
3. Record the **latest proven timestamps** of token issuance, revocation, and refresh rotation.
4. Preserve and secure audits/logs needed for investigation; avoid destroying evidence during cleanup.

### Phase 2 – Choosing the Recovery Point

5. Verify backup objects, manifests, checksums/authenticity, and key IDs.
6. Select a base backup and continuous WAL/binlog chain meeting RPO.
7. Evaluate revocation/refresh events **after the recovery point**: is there a separate replay source, or must cohorts be invalidated?
8. Confirm you are not restoring the wrong issuer, tenant, staging/production environment, or wrong key set.

### Phase 3 – Isolated Restore

9. Restore into an **isolated cluster**, not yet attached to production AS routing.
10. Recover schemas, tokens, grants, refresh families, and dependent data to a consistent checkpoint.
11. Replay logs/events in order, idempotently; inspect outbox and delivery status.
12. Test HMAC lookups with authorized test tokens, keyring versions, and relevant ciphertexts/keys.
13. Verify disabled subjects/clients/grants and revocation test vectors.

### Phase 4 – Ensuring Access Control Safety

14. Run the **restore gate**; apply global/grant epochs or cohort revocation if history is incomplete.
15. Confirm the old primary is **fenced** and no other writer is receiving traffic.
16. Bump cache generation or flush introspection caches across RSs/gateways.
17. Test callbacks/token endpoint/introspection with test tokens without logging real tokens.
18. Cut over traffic in a controlled way, monitoring errors and latency.

### Phase 5 – Post-Recovery

19. Measure **actual** RPO/RTO; compare against commitments.
20. Review tokens issued after the recovery point whose records were lost (clients may need to request new tokens).
21. Reconcile revocations/refresh reuse and conservatively invalidated sessions.
22. Verify fresh backups are running on the recovered primary alongside key/retention workflows.
23. Write a post-incident review, update the playbook, and re-drill.

**Never treat “DB restore finished and service healthcheck is green” as the end of the runbook.** TCP/SQL healthchecks do not prove the system rejects revoked tokens.

## 25. Real-World Scenario: Restoring from a Snapshot Losing 7 Minutes of Revocations

Suppose an enterprise operates:

```text
Issuer:          https://auth.example.com
Resource Server: Orders API
Access token:    Opaque reference token
Access TTL:      30 phút
Refresh:         Rotation và reuse detection
Snapshot:        10:00
Sự cố primary:   10:10
Recovery log:    Chỉ có dữ liệu tới 10:03
```

Between 10:03–10:10, these events occurred:

| Time | Event | Impact if restoring only to 10:03 |
| --- | --- | --- |
| 10:04 | AS issues token T2 | Client holds T2, restored AS cannot find it → disruption |
| 10:05 | User revokes T1 | Snapshot could make T1 active again → **security risk** |
| 10:06 | Refresh R1 → R2 | AS could forget R1 was consumed → **replay risk** |
| 10:07 | Client `partner-x` locked | AS could still treat client as enabled → **security risk** |
| 10:09 | RS caches active for T1 | Cache requires invalidation post-recovery |
| 10:10 | Primary fails | Recovery begins |

Two paths exist:

**Path A – With a more reliable revocation/rotation journal:** replay 10:03–10:10 events in order, verify grants/clients and the restore gate, then let the AS serve once checks pass. Tokens issued in the gap may be recovered from transaction logs or remain inactive if unrecorded.

**Path B – Without complete revocation history:** cannot verify T1/R1/`partner-x` reflect fresh state. **Intentionally invalidate** tokens/grants/sessions in the uncertain scope using epochs/grant fences or requiring re-authentication, while ensuring locked clients remain locked from a fresher independent policy source.

A design lacking verification/replay/fencing **must not automatically put the 10:00 snapshot into service** when newer security state may have existed.

### Trade-Offs to Communicate Operationally

Safe recovery may drop some user sessions, force re-issuing access tokens, or require batch jobs to retry. That is a managed **availability impact**, usually preferable to silently letting revoked credentials work again.

## 26. Backup-Related Monitoring and Alerting

Do not track only “backup job success”. Critical metrics include:

| Metric | What does it alert on? |
| --- | --- |
| `last_successful_backup_age` | Backup too old per policy |
| `last_verified_restore_age` | Too long since last real restore test |
| `WAL_archive_lag` / log gap | Risk of missing RPO |
| `backup_manifest_integrity_failures` | Backup may be corrupted/tampered |
| `encrypted_backup_object_count` | Missing copies or abnormal retention |
| `KMS_decrypt_availability` | Data exists yet cannot restore |
| `revocation_checkpoint_lag` | Revocations committed yet not durable in recovery source |
| `refresh_family_checkpoint_lag` | Risk of refresh replay after rollback |
| `cache_invalidation_delay` | RS still accepting stale state |
| `restore_gate_failures` | Recovery not yet safe to serve |
| `unexpected_active_after_revoke` | Sign of severe state divergence |

Metrics must never contain **raw access tokens, refresh tokens, client secrets, or HMAC keys**. Use internal IDs, protected fingerprints, and correlation IDs for reconciliation. One alarming signal requiring early alerts is **revocation ledger lag exceeding safe thresholds**, because fresh backups missing revocation logs remain dangerous.

## 27. Common Mistakes When Backing Up Token Stores

| Mistake | Why dangerous | Fix |
| --- | --- | --- |
| “Having a replica means having a backup.” | Accidental deletes/corruption propagate to replicas | Versioned backups, PITR, and independent copies |
| Backing up token tables while omitting grants/refresh families | Restores inconsistent state | Define consistency boundaries |
| Only running nightly full snapshots | Can lose an entire day's revocations | WAL/PITR or appropriate journal/fencing |
| Restoring a snapshot and immediately opening traffic | Revoked tokens can reactivate | Restore gate, replay, or cohort invalidation |
| Storing backup and plaintext keys in the same object | Anyone grabbing backup can decrypt | KMS/HSM and separated privileges |
| Not recording key versions | HMAC/ciphertext tokens become unreadable/unsearchable | Keyrings/manifests/versions |
| Deleting K1 immediately when rotating HMAC to K2 | Unexpired old tokens become unsearchable | Retain keys per cohort or revoke intentionally |
| Backing up RS introspection cache and reloading it | Stale `active:true` can be used post-revocation | Flush caches or bump generations |
| Using production snapshots for laptop testing | Leaks real metadata and credentials | Isolated DR, synthetic test data/permissions |
| Skipping `exp` checks after restore | Expired tokens get accepted | Evaluate validity against current time |
| Resetting expiry to restore time | Extends credentials unilaterally | Preserve original `iat`/`nbf`/`exp` |
| Failing to fence the old primary | Two conflicting sources of truth compete | Controlled leader/fencing/cutover |
| Never testing refresh rotation | Previously consumed R1 can be reused | Restore drills with reuse scenarios |
| Non-immutable backups deletable by every admin | Ransomware/mistakes wipe all copies | Separated IAM, object lock, offline copies |
| Claiming “RPO 0” without measuring log durability | Revocation commits lost on region outage | Verify durability, monitoring, drills |
| Restoring DB without reconciling client policy | Locked clients silently reopen | Reconcile against freshest trusted policy source |
| Testing only `/health` healthcheck | Green SQL does not prove revoked tokens fail | Security regression tests |
| Not knowing what PII backups hold | Privacy/retention compliance risk | Data inventory, encryption, and retention |

## 28. Backup and Restore Test Matrix

| Test case | Expectation |
| --- | --- |
| Take base snapshot while DB has active transactions | Consistent checkpoint; no half-committed transactions |
| Restore with complete WAL chain | Data accurately recovered to target checkpoint |
| Missing a WAL segment | Restore gate refuses to declare full recovery |
| Backup object altered by one byte | Integrity/authenticity check fails |
| Accidentally restoring backup of another issuer | Blocked before cutover |
| Lost KMS key or key permission | Never guesses to read/allow tokens |
| Token active pre-snapshot, unrevoked and unexpired | Introspection passes policy if not blocked by epoch fence |
| Token revoked post-snapshot with log replay | Remains `active: false` after restore |
| Token revoked post-snapshot without log | Restore does not serve affected cohort lacking protection |
| Token issued post-snapshot missing record | AS never treats token as active by itself |
| Token with `exp` prior to restore time | Remains inactive |
| Token with future `nbf` | Disallowed before timestamp |
| Refresh R1 consumed, R2 issued post-snapshot | Disallows replaying R1 after restore |
| Refresh family missing parent/current link | Fails closed or invalidates family |
| Grant revoked yet access record has `revoked_at=null` | AS checks grant and rejects |
| Client disabled post-snapshot | Fresh policy reconciled/fenced |
| RS caches `active:true` before restore | Invalidated or generation-bumped |
| BFF session logged out post-snapshot | Session not resurrected without reconciliation |
| BFF encrypted refresh token swapped across tenants | AEAD/AAD or authorization blocks |
| HMAC key K1 rotated to K2 | Restore looks up right version or intentionally invalidates cohort |
| DB replica reads stale revocation state | Lag bounded per SLA; never assumes instant revocation |
| Old primary still receives writes during cutover | Fencing test prevents split-brain |
| Backup deleted using AS application permissions | IAM/immutability blocks if unauthorized |
| Primary region unavailable | DR accesses backups and KMS within RTO |
| Restore succeeds yet RS introspection credential wrong | Classifies AS–RS error without blaming client token |
| Audits, logs, traces during backup/restore | Contain no raw tokens, secrets, or encryption keys |
| Periodic tests with revoked tokens | Proves zero `active:true` outcomes post-recovery |
| Restore triggers wide session reset | Proper notifications and fallback policy exist |

**Never check only row counts or database checksums.** Mandatory tests must verify **token verification behavior** via introspection and refresh token rotation behavior, because that is the actual security impact of a restore.

## 29. Production Checklist

### Data and Consistency

- [ ] Mapped all token/grant/refresh/client/session stores and dependencies.
- [ ] Distinguished sources of truth from rebuildable caches.
- [ ] Defined consistent snapshots and checkpoints across related entities.
- [ ] Configured WAL/PITR or event logs to recover post-snapshot changes.
- [ ] Established a trusted source for the latest revocation/refresh watermark.
- [ ] Included outbox/invalidation and client/subject lockout policies.

### Backup Security

- [ ] Encrypted backups and transit paths; keys never bundled inside archives.
- [ ] Managed HMAC/encryption key versions and DR accessibility.
- [ ] Separated backup, restore, delete, and retention-bypass permissions.
- [ ] Maintained at least one independent/immutable copy per threat model.
- [ ] Prohibited copying production token stores onto inadequately protected test machines.
- [ ] Audited backup access and enforced retention/privacy policies.

### Restore Safety

- [ ] Restore into isolation; never open traffic before passing the security gate.
- [ ] If post-checkpoint revocations are missing, replay from trusted sources or invalidate potentially affected cohorts.
- [ ] If refresh rotation state is lost, block reusing old tokens.
- [ ] Never reset expiry/`nbf` or reinstate revoked grants.
- [ ] Fence the old primary and prevent split-brain.
- [ ] Flush/version RS introspection caches after cutover.
- [ ] Test valid active, revoked, expired, pending, and disabled-client tokens.
- [ ] Fail closed whenever mandatory security evidence cannot be proved.

### Operations

- [ ] Defined RPO/RTO and validated through live restore drills.
- [ ] Monitored WAL/log archive lag, backup age, KMS availability, and revocation checkpoints.
- [ ] Maintained runbooks for data lost outside RPO, including session/token impacts.
- [ ] Tested single-region loss, accidental deletion, ransomware, and corrupted backups.
- [ ] Audited restore outcomes, recording checkpoints/epochs/cutovers and postmortems.

## 30. Self-Check Questions

**1. Why is backing up the token store database insufficient to guarantee safe recovery?**

Because copies may lack **revocations, refresh rotations, and grant/client policy** changes occurring after the snapshot. Data consistent at an old point in time does not necessarily yield right authorization decisions at recovery time.

**2. Token T was revoked at 10:05; snapshot was at 10:00. After restore, may T be treated as active?**

Must not be accepted simply because the snapshot has `revoked_at=null`. Replay revocations from a trusted source or invalidate potentially affected token cohorts when fresh state cannot be proved.

**3. How do RPO and RTO differ?**

RPO bounds how much data change can be lost upon recovery; RTO bounds how long service disruption is acceptable.

**4. Why is losing refresh token rotation state after a restore dangerous?**

Because the AS may treat an already-consumed refresh token as valid, creating replay risks or bypassing reuse detection.

**5. Should an RS's `active:true` introspection cache be backed up to speed up restarts?**

Usually no. Caches are rebuildable and must be invalidated/versioned after restore; reusing old cache risks honoring revoked tokens.

**6. The AS stores only HMAC(K1,T) and loses K1. Can a intact DB backup still look up T?**

No corresponding lookup key can be computed without K1. Protect key lifecycles and DR plans; never pass tokens when lookup fails.

**7. Why shouldn't keys and backups be stored together?**

Because anyone stealing both ciphertext and key can decrypt the data. Protect keys with independent access controls.

**8. Does an online replica replace backups?**

No. Accidental deletions or bad data propagate to replicas; versioned/PITR copies with point-in-time recovery are required.

**9. A token expired at 10:15; restore finishes at 10:25 from a 10:00 snapshot. Can the token be allowed for another 15 minutes?**

No. `exp` remains an absolute timestamp; AS/RS use current time, never resetting lifetimes upon restore.

**10. Why must the old primary be fenced?**

To avoid two differing state sources accepting writes and answering introspection concurrently; with split-brain, the same token could be active in one zone and inactive in another.

**11. Why can't recovery rely solely on healthchecks after restore?**

Because the database may answer queries normally while missing revocation/refresh events. Security behavior must be tested across revoked, expired, pending, and canceled-grant tokens.

**12. Without trusted post-snapshot revocation logs, what conservative choice can be taken?**

Invalidate a potentially affected token/grant/session cohort, bump a trusted epoch, and require re-issuance or re-login. This trades availability yet avoids resurrecting revoked credentials.

## 31. References and Further Study

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): relationships across client, AS, RS, access tokens, refresh tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token protection and error behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` semantics, metadata, caller authorization, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation and endpoint protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): recommendations on protecting tokens, grants, and refresh token rotation.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): meaning of `nbf`/`exp` timestamps when comparing with JWTs.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): restricting tokens to specific protected resources.
- [PostgreSQL Documentation — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): PostgreSQL base backup/WAL/PITR concepts.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/secret management, rotation, least privilege, and auditing.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, recovery, and testing principles.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycles and governance.

> **Remember:** **Backing up a token store means backing up the ability to make accurate and safe token verification decisions**, not merely copying database tables. Protect consistency across tokens, grants, refresh families, and revocation events; encrypt backups, separate keys, and test restores. The security core is **never reinstating revoked permissions**: if an old snapshot cannot prove complete replay of revocations/refresh rotations, the system must apply fencing/invalidation or fail closed before serving. **RPO/RTO, PITR, cache invalidation, and restore drills** together determine the quality of a backup plan.
