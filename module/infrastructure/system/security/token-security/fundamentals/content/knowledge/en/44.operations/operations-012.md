# Backing Up Token Metadata: Secure Backup and Restoration of Token State

## 1. Context and Objectives

OAuth 2.0/OIDC systems store stateful data to manage token lifecycles: grants, clients, subjects, scopes, audiences, expirations, revocation state, refresh token rotation lineage, and replay-detection trails. This data governs whether resource servers accept tokens. If a database corrupts, is accidentally deleted, or is encrypted by ransomware, the system must restore metadata while preserving all pre-incident security decisions.

**Backup token metadata** is the controlled duplication of data needed to recover token and authorization state. Backup scope must distinguish metadata from bearer secrets. An authorization server usually needs only fingerprints/hashes of opaque tokens alongside metadata; a backend OAuth client may have to store refresh token ciphertext because it must recover values to call the token endpoint. Encryption keys, signing keys, and secret material follow separate management lifecycles.

Within **Security Token Security Fundamentals**, this lesson connects backups to the trust model and lifecycles of JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, revocation, and replay defense. A backup that restores a database yet resurrects a revoked refresh token is still a security failure.

After this lesson, learners can:

- Identify which metadata requires backup at authorization servers, resource servers, and OAuth clients.
- Design consistent backups for grants, token families, revocation state, and audit/event logs.
- Establish RPO, RTO, retention, encryption, and access controls for backups.
- Perform point-in-time restoration without resurrecting consumed or revoked tokens.
- Coordinate ciphertext data with KMS/key versions and key recovery procedures.
- Test restoration, disaster recovery, and security-risky rollback scenarios.

## 2. Distinguishing Metadata from Token Secrets

Before drafting a backup policy, classify data by component role.

| Component | Data Needed for Recovery | Sensitive Data and Handling |
| --- | --- | --- |
| Authorization server | Client registrations, grants/consents, token IDs, token fingerprints, families, generations, active/consumed/revoked status, expirations, and revocation records. | No need to back up raw opaque refresh tokens if AS looks up by hash/fingerprint. Encrypt backups since metadata remains sensitive. |
| Resource server | Policies, issuer/audience configurations, cache state if needed, application-managed denylists or revocation state. | Do not back up bearer tokens from logs/caches as ordinary data. Caches can be rebuilt if authoritative state sources remain intact. |
| Backend OAuth client / BFF | Session/credential bindings, refresh operation state, and metadata to select credentials. | When refresh token recovery is needed, back up only ciphertext, nonce/tag, wrapped DEK, key version, and AAD metadata. Never store plaintext in backups. |
| Mobile client | Normally excluded from application server-side backups. | Tokens are protected by device secure storage and OS backup policies. Do not export device tokens into centralized backups. |
| Key management | Key IDs/versions, policies, aliases, permissions, and recovery configs. | Key material is protected in KMS/HSM; never copy private keys or KEKs into the same database backup. |

### 2.1. Metadata Typically Required

For opaque tokens or stateful refresh tokens, required fields typically include:

- Internal token identifier and `family_id`.
- Token fingerprint/hash if needed to look up client-submitted tokens.
- `client_id`, subject reference, and grant/session reference.
- Scopes, resources/audiences, and sender constraints if present.
- `issued_at`, `expires_at`, `last_used_at`, `consumed_at`, `revoked_at`.
- Token status, generation, parent token, and successor token.
- Revocation reason, revocation source, event checkpoint, and audit reference.

Not every system needs every field. Retain only data with a clear purpose and approved retention window. Subject references, family IDs, and token fingerprints can still correlate user activity; classify and protect their backups as sensitive data.

### 2.2. JWTs and Revocation State

JWT access tokens can be verified by signature and claims without querying a database on every request. However, if the system supports pre-`exp` revocation, denylists, session state, grant state, or key versions remain critical data to back up.

Never back up raw JWTs from access logs to restore authorization state. For JWTs, protect revocation metadata and references to signing key versions. Private signing keys must be managed separately inside KMS/HSM or controlled key management systems. Public JWKS can be republished from trusted sources; restoring public keys never substitutes for protecting private keys.

### 2.3. Hashes and Ciphertexts Serve Different Purposes

- **Hash/fingerprint:** used by the authorization server to recognize high-entropy tokens. Hashes cannot reconstruct tokens to send back to the token endpoint.
- **Ciphertext:** used by OAuth clients to recover encrypted refresh tokens. Ciphertext must travel with nonce, authentication tag, required AAD, and wrapped DEK/key version.
- **Plaintext bearer tokens:** never put into backups, exports, diagnostic snapshots, or general storage.

Token hashes are not harmless data. They can correlate records and enable offline guessing if token entropy is weak. Always encrypt backups and restrict access.

## 3. Risks When Backing Up or Restoring Token Metadata

Improper backups can break security consistency in several ways:

| Risk | Example | Consequence |
| --- | --- | --- |
| Restoring stale state | A snapshot taken before a refresh token was revoked is restored after an outage. | Revoked tokens reappear as active. |
| Losing events newer than snapshot | Database is restored, but post-backup audit/revocation events are not replayed. | Denylists, family revocations, or newer consents vanish. |
| Inconsistent backups | Token records are backed up, while associated token families or grants are captured at a different timestamp. | Parent/successor links or family states become corrupt. |
| Losing decryption keys | Ciphertext survives, but KEK/DEK or key version is inaccessible. | Clients cannot recover refresh tokens to continue sessions. |
| Restoring stale client credentials | BFF restores ciphertext holding an already-rotated and consumed refresh token. | Subsequent requests fail with `invalid_grant` or trip reuse detection. |
| Backup exposure | Backups contain subjects, scopes, token fingerprints, clients, and session metadata. | Leaks identities, relationships, and internal attack surface. |
| Ransomware destroying backups | Backups sharing production accounts/permissions are deleted or encrypted. | No trusted recovery point remains. |

**Replication does not replace backups.** Accidental deletions, state corruption, or ransomware replicate straight to replicas. Maintain independent, immutable or tamper-resistant backups alongside tested restoration procedures.

## 4. Defining Recovery Scope and Objectives

### 4.1. Identify Authoritative Data Sources

Document the source of truth for every data class:

- Authorization server database holds grants, refresh token families, and token revocation state.
- Event/audit logs may capture issuance, rotation, revocation, logout, and admin actions.
- Resource servers may maintain local denylists or caches, though these typically rebuild from authoritative state sources.
- Client credential stores hold refresh token ciphertexts and session/user bindings.
- KMS/HSM manages key material, key versions, and decryption permissions.

Never assume restoring the primary database restores the entire token system. Recover every coupled source and reconcile relationships among them.

### 4.2. Setting RPO and RTO

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time. **Recovery Time Objective (RTO)** is the target time to restore service. For token metadata, RPO directly governs revocation state freshness.

Illustrative example:

| Data | Reference RPO | Rationale |
| --- | --- | --- |
| Refresh token families and revocation state | Near-zero or minutes depending on architecture. | Losing recent state can resurrect revoked/consumed tokens. |
| Grants and consents | Aligned with authorization service RPO. | Lost grants force re-consent; stale recovery may reopen revoked access. |
| Client encrypted credentials | Aligned with BFF session tolerance. | Restoring older copies may present already-consumed refresh tokens. |
| Audit/event logs | Continuous or dense enough to replay post-snapshot. | Needed for forensics and replaying security events newer than the snapshot. |
| Rebuildable dashboards/caches | Per rebuildability. | Not a source of truth for authentication decisions. |

Exact targets must reflect your threat model, traffic, SLAs, and storage capabilities. Never set a loose RPO on revocation state if the system promises fast token invalidation.

### 4.3. Choosing Backup Strategies

| Method | Advantage | Controls Required |
| --- | --- | --- |
| Full backup | Self-contained recovery, straightforward. | Storage footprint, creation time, and copy protection. |
| Incremental/differential | Cuts backup duration and storage between full backups. | Dependency chain; must verify all segments are present for restore. |
| Point-in-time recovery (PITR) | Restores database to a precise timestamp via transaction logs/WAL. | Logs must be continuous, retained long enough, and paired with base backups. |
| Event replay | Applies post-snapshot events to rebuild newer state. | Events require strict ordering, idempotency, integrity, and adequate retention. |
| Cross-region backup | Survives regional or account-level outages. | Keys, IAM, networking, DNS, and failover runbooks must also be ready in the DR region. |

Combining periodic full backups with PITR or event replay typically yields safer recovery than keeping only a recent snapshot. However, event logs do not replace database backups unless full-state reconstruction and completeness verification are proven.

## 5. Designing Consistent Backups

### 5.1. Establishing Consistent Checkpoints

Backups must reflect an identifiable point in data time. On databases supporting consistent snapshots, use native backup/PITR tooling. If token metadata spans multiple stores, record a checkpoint or watermark for each source.

A backup manifest should record at minimum:

```yaml
backup_id: token-state-2026-11-23T020000Z
created_at: 2026-11-23T02:00:00Z
source_system: authorization-server
database_snapshot: snapshot-reference
transaction_log_position: wal-or-lsn-position
event_checkpoint: event-sequence
schema_version: 12
encryption_key_version: token-backup-kek-v4
integrity_digest: sha256-digest-reference
retention_until: 2026-12-23T02:00:00Z
```

This structure is illustrative; never place secrets, tokens, or KMS credentials inside manifests. Sign or integrity-protect manifests using your backup platform's controls.

### 5.2. Consistency Between Tokens and Families

When refresh tokens are stored by family, backups must preserve consistency across:

- Token records and states (`ACTIVE`, `CONSUMED`, `REVOKED`, `EXPIRED`).
- Family records and current generation.
- Parent/successor links.
- Client, subject, grant, and sender constraints.
- Revocation events and related timestamps.

Post-restore, validate invariants: each family holds only the expected number of active tokens per model; consumed tokens never revert to active; successors have valid parents; revoked families contain no accepted active tokens.

### 5.3. Synchronizing Audit and Revocation Events

Suppose a database snapshot occurs at T1, and a user revokes a family at T2. Restoring snapshot T1 without replaying T2 risks bringing the token back to life. Three standard remedies exist:

1. Use PITR to advance the database past T2 if transaction logs remain intact.
2. Restore snapshot T1 and replay revocation/audit events from after T1 in order, ensuring zero lost events and idempotent replay.
3. If complete revocation history cannot be proven, revoke families/grants in the uncertain window or require users to re-authorize.

Never treat audit logs as display-only and ignore them during restoration. If logs are used to reapply state, ensure integrity, ordering, checkpoints, and a tested replay pipeline.

## 6. Protecting Backups and Access Controls

Token metadata backups remain security-sensitive data. Apply defense in depth:

- Encrypt in transit and at rest using managed algorithms and services.
- Use dedicated backup keys or an explicit key hierarchy; never share one plaintext key inside config files.
- Separate duties for creating, reading, deleting, and restoring backups. Never grant all permissions to one workload role.
- Use isolated accounts/projects/storage accounts for backups; restrict network paths and allowed identities.
- Enable immutability/WORM or retention locks on critical backups.
- Keep cross-account/cross-region copies per threat model.
- Audit all downloads, restores, deletions, retention edits, and key changes.
- Verify checksums/integrity before restoring; retain manifests and schema version metadata.
- Never seed dev/test environments with real data from production backups; sanitize or generate synthetic fixtures for testing.

Backups must exclude raw access tokens, raw refresh tokens, client secrets, and private signing keys. Where client-side refresh token ciphertexts must be backed up, protect ciphertexts and wrapped DEKs as sensitive credentials and isolate KMS access.

## 7. KMS, Encryption Keys, and Signing Keys

Metadata backups may rely on keys across multiple systems:

| Key Type | Role | Recovery Plan |
| --- | --- | --- |
| Backup KEK | Encrypts DEKs protecting backup archives. | KMS/HSM must hold key versions and decrypt permissions in the DR region; test restores using DR identities. |
| Token storage KEK | Wraps DEKs encrypting client-side refresh tokens. | Retain old key versions until all dependent ciphertexts and backups migrate or age out of retention. |
| HMAC pepper | Computes token fingerprints at the authorization server if used. | Recover key ID/version via KMS; never co-locate pepper inside the same database backup. |
| JWT signing private key | Signs JWTs issued by the issuer. | Protected separately in HSM/KMS; restore/activate only via key management procedures, never embed private keys in DB backups. |
| JWT public key/JWKS | Allows verifiers to check signatures. | Republishable from trusted issuer metadata; retain key ID/version history needed for still-valid tokens. |

Never delete old keys merely because new keys were created. Historical backups may require old key versions to decrypt. Conversely, never keep compromised keys active indefinitely; follow key-replacement, token-revocation, and appropriate re-authentication procedures.

If the primary region's KMS goes down, the DR region must be authorized to use keys per approved policy. Verify IAM roles, network endpoints, key policies, quotas, and audit trails. A well-encrypted backup that cannot be decrypted in the DR region is unrecoverable.

## 8. Safe Restoration Procedure

Restoring token metadata requires verification gates before admitting live authentication traffic.

### Step 1 — Isolate and Assess

1. Determine incident cause: operator error, corruption, ransomware, regional outage, bad migration, or credential compromise.
2. Select the recovery point and identify all rotation/revocation events occurring after that point.
3. Isolate the restore environment from production traffic and public token endpoints.
4. Verify backup manifest, integrity digest, schema version, origin, and snapshot timestamp.
5. Confirm KMS/HSM and required key versions are accessible under DR permissions.

### Step 2 — Restore Data

1. Restore the database into an isolated environment.
2. Apply transaction logs/PITR up to the chosen recovery point.
3. Replay post-checkpoint events if required by event-sourcing/revocation workflows.
4. Restore family, grant, client registration, and key-reference metadata matching schema version.
5. Restore client-side credential ciphertexts if within DR scope; never bulk-decrypt to temporary files.

### Step 3 — Reconcile Security State

Verify at minimum:

- Tokens/families revoked before and after the recovery point remain rejected.
- Consumed tokens do not revert to active.
- No family holds two active successors due to missing transactions or event replay gaps.
- Revoked grants/consents are not restored as active permissions.
- Token expiry, idle lifetime, and absolute lifetime are evaluated against trusted time.
- JWT denylists/revocation state are reconstructed or synchronized.
- Client-side refresh credentials align with current AS state; never send stale credentials "just to see if they still work."
- Key versions, KMS policies, and ciphertext authentication tags verify properly.

### Step 4 — Test in Isolation

Run smoke tests with synthetic DR tokens/fixtures: active, inactive, revoked, consumed, and expired tokens; refresh rotation; introspection; JWT signature validation; client credential decryption; and event replay. Confirm logs/metrics contain zero tokens.

### Step 5 — Open Traffic Gradually

Admit traffic only after security and service owners sign off on state reconciliation. Ramp per instance or client cohort while watching `invalid_grant`, introspection failures, reuse detection, token validation errors, KMS errors, and API 401/403s. If any resurrected token state appears, halt rollout and enforce revocations/re-authentication for the affected scope.

## 9. Handling Restores That Resurrect Old Tokens

This is the top security risk when recovering older snapshots. Example:

1. At T1, refresh token `RT-1` is active and backed up.
2. At T2, the client uses `RT-1`; the server consumes it and issues `RT-2`.
3. At T3, `RT-2` is revoked due to logout or detected compromise.
4. At T4, the system restores snapshot T1.

If only database T1 is restored, `RT-1` may reappear as active while `RT-2` and the T3 revocation disappear. Anyone holding a copy of `RT-1` could replay a refresh.

Mitigations:

- PITR or complete replay of all rotation/revocation events after T1.
- Maintain an independent revocation ledger outside the primary database if the threat model warrants it.
- If event history is incomplete, revoke families/grants inside the uncertain window or force re-login for that scope.
- Heighten reuse-detection monitoring following restoration.
- Never manually reset old token states back to active via ad-hoc data-fix scripts.

For signed JWT access tokens, restoring metadata does not alter signatures. However, if denylists or key revocations invalidate JWTs before `exp`, ensure that data is restored too. If a private signing key was compromised, restoring databases alone solves nothing; rotate keys and handle issued tokens per the incident plan.

## 10. Periodic Backup Runbook

A backup workflow can be standardized on schedule:

### Pre-Run

1. Check database health, replication lag, and storage capacity.
2. Confirm KMS/key versions are healthy, backup roles have least privilege, and retention policies are accurate.
3. Record database and event-log checkpoints.
4. Verify no pending migrations/schema changes break the restore procedure.

### During Run

1. Take scheduled snapshot/full backup or incremental backup.
2. Archive transaction logs/WAL for PITR.
3. Persist event/revocation log checkpoints.
4. Encrypt backup, compute integrity digest/manifest, and ship a copy to isolated storage.
5. Apply retention locks/immutability per policy.
6. Log backup ID, size, duration, outcome, key version, and storage location.

### Post-Run

1. Confirm job completion and presence of all required objects/segments.
2. Validate checksums or integrity controls.
3. Alert if backup age exceeds RPO or transaction log continuity breaks.
4. Periodically sample backups for isolated restore drills.
5. Purge expired archives under audited workflows ensuring legal holds are never deleted mistakenly.

A green backup job proves only that bytes were written. Restore drills prove data can be read, decrypted, and reconciled into valid security state.

## 11. Ransomware and Backup Compromise

If backup archives or backup credentials are suspected compromised:

- Isolate involved identities, access keys, and workload roles; inspect storage/KMS audit logs.
- Preserve immutable backups untouched for forensics; never overwrite them with unverified snapshots.
- Select a recovery point predating confirmed compromise and cross-check against independent event logs.
- Rotate backup credentials and keys per KMS procedures; never reuse suspected-exposed secrets.
- If token metadata or revocation state may have been tampered with, re-verify grants/families and consider scoped revocations/re-authentication.
- Inspect cross-account/cross-region replicas for deletion or modification.
- Document chain of custody and approvers for all restoration actions.

Never pick the newest backup purely because it is latest. The latest backup may have been altered by attackers or capture manipulated state.

## 12. Observability and Auditing

Backup/restore metrics should reflect recoverability without embedding tokens or subjects in labels:

| Metric/Event | Meaning |
| --- | --- |
| `token_metadata.backup.success` | Backup completed and manifest recorded. |
| `token_metadata.backup.failure` | Backup failed by bounded error category. |
| `token_metadata.backup.age` | Age of latest backup relative to RPO. |
| `token_metadata.backup.duration` | Backup creation duration. |
| `token_metadata.restore.duration` | Restore duration until ready state. |
| `token_metadata.restore.validation.failure` | Family, grant, revocation, or key reconciliation errors. |
| `token_metadata.event_replay.lag` | Lag of un-replayed events following snapshot. |
| `token_metadata.key_version.remaining` | Count of records/backups still relying on an old key version. |

Audit records should capture backup ID, recovery point, schema version, key version, acting user/role, approver, integrity check result, event checkpoint, and restored data scope. Never record raw access tokens, refresh tokens, client secrets, private keys, or decrypted plaintexts.

Alert when backup age breaches RPO, transaction logs gap, backup integrity fails, KMS becomes unreachable, restore tests fail, event replay lag climbs, or revoked token families unexpectedly turn active post-restore.

## 13. Backup and Restore Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| BAK-01 | Full metadata backup with token families. | Manifest, schema version, and checkpoint recorded. |
| BAK-02 | PITR to timestamp after revocation. | Revoked tokens/families remain rejected. |
| BAK-03 | Restore older snapshot then replay revoke events. | Revocation state reapplied idempotently once. |
| BAK-04 | Restore snapshot with missing event logs. | Traffic stays blocked; uncertain scope flagged and revoked/re-authed per policy. |
| BAK-05 | Token consumed prior to snapshot. | Never reverts to active post-restore. |
| BAK-06 | Rotation occurring between two checkpoints. | Parent/successor and generation stay consistent. |
| BAK-07 | Two active tokens in same family due to corruption. | Restore validation catches invariant violation and blocks traffic. |
| BAK-08 | Client credential ciphertext plus wrapped DEK. | Decrypts in DR with valid key version; no plaintext logged. |
| BAK-09 | Old KMS key version unavailable. | Restore errors clearly; AEAD validation never bypassed. |
| BAK-10 | Ciphertext or authentication tag tampered. | Integrity/auth fails; plaintext never used. |
| BAK-11 | Backup modified post-creation. | Manifest/checksum/signature detects mismatch. |
| BAK-12 | Restore old DB containing JWT denylist. | Denylist/revocation state fully recovered or rebuilt. |
| BAK-13 | Backup role attempts unauthorized download/delete. | Access denied and audited. |
| BAK-14 | Simulated ransomware on primary storage. | Immutable/cross-account copy still restores cleanly. |
| BAK-15 | Restore old client store holding rotated refresh token. | Credentials reconciled with AS; stale token never sent blindly. |
| BAK-16 | Backup age breaches RPO or WAL breaks. | Alert fires and backup is not marked recoverable. |

Run restore tests regularly in isolated environments with synthetic or sanitized data. Do not test merely that files exist or the database boots; test actual authentication and revocation outcomes post-recovery.

## 14. Operational Checklist

- [ ] Data classified across authorization server, resource server, and OAuth client.
- [ ] Plaintext access tokens, refresh tokens, client secrets, and private signing keys excluded from backups.
- [ ] Token families, grants, consents, fingerprints, and revocation metadata backed up at consistent checkpoints.
- [ ] Manifests record backup ID, schema version, checkpoint, key version, and integrity reference.
- [ ] RPO/RTO aligned with token revocation and rotation velocity.
- [ ] Full/incremental backups paired with PITR/event replay matching data architecture.
- [ ] Backups encrypted, integrity-checked, immutable, and protected with separation of duties.
- [ ] KMS/HSM and needed key versions accessible in the DR region.
- [ ] Restores never resurrect revoked/consumed tokens or revoked grants.
- [ ] Client ciphertexts reconciled with AS state before using refresh tokens.
- [ ] Procedures cover missing event logs or unprovable post-restore state.
- [ ] Restore tests verify active, inactive, revoked, expired tokens, and key failures.
- [ ] Metrics/audits exclude bearer tokens and unnecessary sensitive fields.
- [ ] Backups and restores rehearsed with explicit owners, approvals, and audit trails.

**Remember:** Backing up token metadata successfully preserves both data and security decisions. Whenever restoring an older snapshot, always reconcile post-checkpoint rotation and revocation events; if current state cannot be proven, revoke or re-authorize the affected scope rather than allowing stale tokens to reactivate.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens at the authorization server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token state from resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, rotation, and replay detection.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/final): contingency planning and information system recovery.
- [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle management and protection.
- [NIST SP 800-209 — Security Guidelines for Storage Infrastructure](https://csrc.nist.gov/pubs/sp/800/209/final): storage infrastructure security guidance.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting, managing, and rotating secrets.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encrypting stored data and key management.
