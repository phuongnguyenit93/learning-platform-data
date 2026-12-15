# Recovery data backup: secure backup of account recovery data

## 1. How backing up recovery data differs from backing up a regular business table

The account recovery service must survive even when the database is corrupted, an infrastructure region experiences an outage, or data is modified without authorization. If recovery records and links to account owners are lost, the system may not know who has been verified, which decisions have been approved, and which credentials have been revoked.

However, restoring an old copy can also create vulnerabilities. Used tokens can revert to an unused state; a rejected case can appear as pending approval; consumed backup codes can become active again. Therefore, **recovery data backup** must protect both data recoverability and the correctness of security state after restoration.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this data supports secure recovery when users lose their password, MFA, passkey, or authenticator device. Backups must preserve relationships with identity, evidence, policy, abuse controls, and sessions, without turning the backup store into a centralized repository of all login secrets.

Two processes must be distinguished:

- **Account recovery:** verifying the requester to re-establish authentication capability for an account.
- **Disaster recovery of the recovery service:** restoring infrastructure and data so the service can resume operation.

Being able to restore a database does not automatically authorize completing account recovery requests that existed in that copy. Each request must still satisfy current conditions.

## 2. Classify data before choosing a backup tool

Do not start with the question "which command dumps the entire database?". First, you need to know which data is durable, which data is secret, which data can be regenerated, and which data must not be trusted as-is after a restore.

| Data group | Examples | Approach |
| --- | --- | --- |
| Identity bindings | Account ID, principal ID, tenant, credential relationships | Back up consistently, preserve stable identifiers |
| Recovery records | Case status, verification method, request scope | Back up together with version and decision history |
| Approvals | Actor, approved scope, expiration, policy version | Keep evidence, but re-evaluate validity after restore |
| Evidence references | Evidence ID, protected store location, digest | Back up references and ensure original data has its own strategy |
| Configuration and policy | Policy version, limits, allowed methods | Store versions; do not automatically apply old policy instead of current policy |
| Factor data that must persist | Verifier, public key, secret encrypted by design | Protect according to sensitivity and manage keys independently |
| One-time state | Consumed tokens, used codes, challenges | Do not restore into a reusable capability |
| Sessions and tokens | Refresh tokens, recovery sessions, remembered devices | Have an invalidation or reconciliation policy before opening service |
| Audit | Who decided what, when, for which account | Store durably and protect against modification or deletion |
| Queues and outbox | Send link, revoke session, trigger next step | Prevent replaying old side effects that are no longer valid |

Do not back up plaintext passwords, plaintext recovery tokens, or OTP secrets into log files for "easy recovery." If the system currently stores them improperly, an encrypted backup does not fix the source design flaw.

Passkey private keys reside on the authenticator or user-side storage mechanism, not as secrets that the recovery service can regenerate from a database backup. A server-side copy of the public key does not replace a lost private key.

## 3. Define RPO, RTO objectives and security conditions

**RPO — Recovery Point Objective** expresses the acceptable amount of data loss measured in time. **RTO — Recovery Time Objective** expresses the target time to restore operations at a defined level.

For example, a service might set illustrative targets of a 10-minute RPO and a 2-hour RTO. These numbers are only meaningful when the scope is stated explicitly: which data is allowed to be lost within 10 minutes, and does "resuming operation" mean read-only status inspection or already being permitted to issue password reset tokens?

For recovery, losing a "token consumed" update cannot be treated simply as business loss within RPO. If an old copy makes a token reusable, that is a change in security properties. Additional mechanisms are required, such as invalidating the entire pre-restore transaction generation or reconciling from a state source that is not rolled back together with the backup.

A complete RTO may include:

1. Selecting the right backup copy and verifying integrity.
2. Restoring into an isolated environment.
3. Accessing required keys and verifying the schema.
4. Applying current revocation, deletion, and restriction states.
5. Invalidating old sessions, tokens, and tasks that must be canceled.
6. Confirming authorization gates are using the new state before opening traffic.

If only database load time is measured while omitting subsequent steps, the RTO metric does not reflect the time until the recovery service can operate safely.

## 4. Which dependencies must a consistent backup cover?

Recovery cases often reference multiple systems: identity store, evidence store, policy registry, audit store, and key service. Backing up a single table in isolation can leave references that can no longer be resolved.

For example, a snapshot contains `evidenceId=E17`, but the evidence file had not yet been durably written at the time of capture. After restore, the case carries a "verified" label while the data explaining the outcome no longer exists. The system should not infer that the label alone suffices to continue granting recovery authorization.

A strategy must define:

- Database consistency points and transaction logs if point-in-time recovery is used.
- Schema and application versions capable of reading that data.
- Relationships between snapshot metadata, evidence objects, and audit events.
- Key IDs needed to decrypt data and key access policies during an incident.
- Which authoritative source owns account, credential, and authorization states.
- Required reconciliation steps if atomic capture across multiple services is not possible.

Snapshots taken at the same wall-clock time are not necessarily transactionally consistent snapshots. Meaningful checkpoints or revisions in each source may be needed. For distributed systems, explicitly document consistency boundaries and use a state that blocks continuation if required evidence cannot yet be verified.

Do not automatically expand backup scope to all personal data just because a recovery case references it. The evidence store may have its own retention policy; backup metadata must preserve sufficient references and dependencies without unnecessarily duplicating sensitive data.

## 5. Manifests help clarify what a copy contains and how it can be used

Each backup set should have sufficient metadata to identify source, version, scope, and dependencies. A conceptual manifest:

```yaml
backupId: recovery_backup_example
dataset: account-recovery
environment: production-example
tenantScope: declared-scope
createdAt: 2030-02-01T02:00:00Z
schemaVersion: 12
applicationCompatibility: recovery-schema-12
databaseCheckpoint: checkpoint_reference
objectManifestReference: evidence_manifest_reference
encryptionKeyReference: backup_key_version_reference
recoveryGenerationAtBackup: 81
revocationCheckpointReference: revocation_checkpoint_reference
restorePolicy: INVALIDATE_PRE_RESTORE_RECOVERY_CAPABILITIES
integrityManifestReference: protected_integrity_manifest_reference
```

Timestamps and versions are illustrative only. Real manifests must be generated by an authoritative backup process, not a YAML file that an operator edits manually to pass a verification gate.

Checksums can detect when data differs from an expected value. If an attacker can modify both the backup and the checksum, a checksum stored next to the file does not prove provenance. Manifests and verification data must be protected by appropriate mechanisms such as signatures, MACs, or access-controlled stores and independent history according to the threat model.

A manifest does not contain plaintext decryption keys, recovery tokens, passwords, or full evidence data. It holds the references needed for an authorized party to restore the right data and the right keys.

## 6. Encryption and key management must not fail together with the backup

Backups may contain password hashes, backup code verifiers, identity information, or encrypted factor secrets. Read access to backups can therefore be as sensitive as, or more sensitive than, read access to many production tables.

Data must be protected in transit and at rest, while also separating permissions to create backups, read backups, decrypt, and restore. A job authorized to capture data does not by default need permission to decrypt every copy or replace production data.

With envelope encryption, data can be encrypted with a data key and the data key protected by a key managed in a KMS or equivalent infrastructure. The backup must preserve the necessary metadata and wrapped data key, while permission to use the root key is managed independently. Do not place a plaintext decryption key next to the backup file and treat that as separation.

Questions that must be answered:

- When the primary infrastructure region is lost, who can still access keys to restore?
- Which key version is needed to read each backup generation?
- Does key rotation make copies within the retention period undecryptable?
- If a key is compromised, which copies are affected and how must they be handled?
- Do automation accounts have least privilege and separate credentials?
- Is there an audit trail for every read, decrypt, export, or restore operation?

Keys protected by an HSM or key management service have their own backup procedures. Do not assume a database dump contains sufficient capability to recover keys, nor arbitrarily export keys designed to be non-exportable into a regular backup file.

## 7. Isolate failure domains so backups do not disappear with primary data

A copy on the same disk, under the same administrative account, and using the same deletion mechanism as primary data may fail to protect against operational mistakes or an attacker gaining privileged access.

An appropriate strategy must consider failure domains:

- Device or infrastructure region failure.
- Administrative account error or compromise.
- Accidental deletion and ransomware.
- Silent data corruption replicated to replicas.
- Loss of keys or loss of control plane access.

Replication and backup serve different roles. Replicas help maintain availability, but can also immediately receive a technically valid delete command. Policy-protected historical recovery points are needed, along with restrictions on modifying or deleting them.

Retention must be chosen based on recovery needs and the organization's data protection requirements, rather than keeping every copy indefinitely. Data deleted from the source does not automatically disappear from existing backups; the restore process must know how to apply still-valid deletion decisions before data returns to service.

Do not use personal laptops or uncontrolled development environments to store production dumps. If drills are needed, the target environment and data used must have appropriate access controls, network isolation, and secret handling.

## 8. Prevent rollback from reviving one-time tokens and codes

Suppose token T is created at T0, a backup is taken at T1, and the token is consumed at T2. If restoring to T1 at time T3, the record may again carry `used=false`. If the token has not expired according to the current clock, it can be used a second time.

TTL does not by itself close this window. Storing only the hash of the token also does not solve it: the hash can still validate the exact token while the consumption state has been rolled back.

One option is to invalidate all recovery capabilities belonging to the pre-restore generation. The system maintains `recoveryGeneration` in an authoritative control source that is not rolled back together with the database being restored. Tokens or capability records are bound to the generation at issuance, and verifiers must check the active generation.

```text
Before incident:
  live recovery generation = 81
  token T belongs to generation 81

Before opening the restored environment:
  independent control source issues generation 82
  all generation 81 tokens or capabilities are rejected
  new transactions are only issued under generation 82
```

Do not simply read 81 from the backup and write 82 into that same database and assume safety. Another restore or environment might already have used the corresponding number. Generation issuance must guarantee freshness across the entire scope of verifiers relying on it, via a durable control source and an appropriate generation transition protocol.

The generation source, distribution mechanism, and verifiers must also be designed for availability. If the effective generation cannot be determined, capability issuance or acceptance paths must fail closed per policy, rather than defaulting to the old value in the backup.

Other options may use a consumption or revocation ledger independent of the rollback domain, followed by full reconciliation before opening the service. That ledger must have appropriate durability and checkpoints; if it also loses the T2 events, it can no longer provide the necessary evidence.

Recovery codes require a similar policy: invalidate the old set by generation or an adequately strong reconciliation mechanism, then issue a new set when the user meets requirements. Never silently make used codes usable again just because verifier storage data was successfully restored.

## 9. Revoked credentials, sessions, and bindings must remain revoked

Recovery tokens are only part of the state that can be rolled back. An old backup may also contain lost factors, old recovery emails, trusted device sessions, or roles revoked after capture time.

Before opening traffic, define how to handle:

| State in backup | Required gate after restore |
| --- | --- |
| Pending recovery case | Re-evaluate evidence, expiration, policy, and risk |
| Approval still marked valid | Reconcile revocations, version, and current approver authority |
| Old factor or recovery channel | Apply newer authoritative changes and revocations |
| Refresh tokens, recovery sessions | Invalidate or reconcile according to defined strategy |
| Roles, memberships, security holds | Keep current decisions; do not overwrite with old state |
| Deleted or suspended accounts | Apply corresponding tombstones, restrictions, and deletion decisions |

If the current authoritative source still exists, the backup must not overwrite old data back into that source just to make tables look consistent. If that source itself must also be restored, a reconciliation process and operational restrictions are needed until a safe state is established.

Incrementing an epoch or rotating a signing key only works if all relevant verifiers actually enforce that mechanism. Rotating a token signing key does not automatically invalidate opaque tokens looked up in a database, and incrementing recovery generation does not automatically invalidate API keys if API keys do not participate in that generation mechanism.

An old recovery case can be kept as history while the capabilities attached to it are canceled and the user must initiate a new verification step. Preserving data that explains a decision and preserving authority to continue execution are two different things.

## 10. Java example: backup data classification policy

The following code illustrates an allowlist by artifact type. It does not read real data or run backups. Its goal is to require the system to explicitly declare how to back up and how to handle each type after restore, rather than dumping every field into the same file.

```java
import java.util.Objects;

public final class RecoveryBackupPolicy {
    public enum Artifact {
        ACCOUNT_MAPPING,
        RECOVERY_CASE,
        APPROVAL,
        EVIDENCE_REFERENCE,
        POLICY_REFERENCE,
        ENCRYPTED_FACTOR_MATERIAL,
        KEY_REFERENCE,
        AUDIT_EVENT,
        TOKEN_VERIFIER,
        OTP_ATTEMPT_STATE,
        OUTBOX_EVENT,
        PLAINTEXT_RECOVERY_TOKEN,
        PLAINTEXT_FACTOR_SECRET
    }

    public enum BackupRule {
        PROTECTED_BACKUP,
        REFERENCE_ONLY,
        LOGICAL_EXCLUSION_PREFERRED,
        PROHIBITED_IN_GENERAL_BACKUP
    }

    public enum RestoreRule {
        RECONCILE_WITH_CURRENT_AUTHORITY,
        RESOLVE_PROTECTED_DEPENDENCY,
        KEEP_AS_HISTORY_REVALIDATE_BEFORE_USE,
        INVALIDATE_OLD_SECURITY_STATE,
        HOLD_SIDE_EFFECTS_FOR_REVIEW,
        REJECT
    }

    public record Handling(BackupRule backup, RestoreRule restore) {}

    public static Handling classify(Artifact artifact) {
        Objects.requireNonNull(artifact);
        return switch (artifact) {
            case ACCOUNT_MAPPING, ENCRYPTED_FACTOR_MATERIAL ->
                    new Handling(BackupRule.PROTECTED_BACKUP,
                            RestoreRule.RECONCILE_WITH_CURRENT_AUTHORITY);
            case RECOVERY_CASE, APPROVAL, AUDIT_EVENT ->
                    new Handling(BackupRule.PROTECTED_BACKUP,
                            RestoreRule.KEEP_AS_HISTORY_REVALIDATE_BEFORE_USE);
            case EVIDENCE_REFERENCE, POLICY_REFERENCE, KEY_REFERENCE ->
                    new Handling(BackupRule.REFERENCE_ONLY,
                            RestoreRule.RESOLVE_PROTECTED_DEPENDENCY);
            case TOKEN_VERIFIER, OTP_ATTEMPT_STATE ->
                    new Handling(BackupRule.LOGICAL_EXCLUSION_PREFERRED,
                            RestoreRule.INVALIDATE_OLD_SECURITY_STATE);
            case OUTBOX_EVENT ->
                    new Handling(BackupRule.PROTECTED_BACKUP,
                            RestoreRule.HOLD_SIDE_EFFECTS_FOR_REVIEW);
            case PLAINTEXT_RECOVERY_TOKEN, PLAINTEXT_FACTOR_SECRET ->
                    new Handling(BackupRule.PROHIBITED_IN_GENERAL_BACKUP,
                            RestoreRule.REJECT);
        };
    }
}
```

`REFERENCE_ONLY` means this service's backup holds a reference; the original data, policy, or dependent keys must have their own protection strategy. Do not delete the original data and treat the reference as a recoverable copy.

`LOGICAL_EXCLUSION_PREFERRED` does not guarantee that token verifiers are absent from a full-disk or full-database physical backup. If a physical image contains transient state, the restore environment must be isolated and invalidation or reconciliation applied before any endpoint, worker, or verifier becomes active.

OTP attempt state is also anti-abuse data. Excluding failed-attempt state must not turn into removing rate limits after restore. The system must initialize conservative throttling or restore required signals from a trusted source by design.

This example does not replace encryption policy, access control, or anti-rollback ledger design. Explicit classification is only the first step for backup and restore tools to enforce policy properly.

## 11. Outbox and workers must not replay blindly

A backup may contain pending "send reset link," "execute approved recovery," or "send code" events. Restoring the database and immediately starting workers can send old secrets or trigger revoked steps.

Before restoring, isolate both HTTP paths and background tasks, schedulers, consumers, and webhooks. Blocking user traffic while leaving an email-sending worker running does not isolate the system.

When restoring an outbox:

- Distinguish historical events from work still authorized to execute.
- Verify case, generation, scope, expiration, and current permissions before acting.
- Do not replay tokens or secret codes generated in an old generation.
- Use appropriate idempotency for retryable side effects.
- Hold events whose validity cannot yet be determined for review or reconciliation.

Idempotency stored in the same rolled-back database can also lose track of side effects that already occurred. For external side effects, design sufficiently durable idempotency keys and confirmation sources, or reconcile with the receiving party. A message with the same ID does not guarantee no duplicate send if the place checking the ID also rolled back in time.

Session revocation or security hold events must be treated according to their security meaning. Do not apply a blanket "delete all outbox" rule to every event type if doing so drops mandatory protective actions.

## 12. Restore procedures must be defined when designing backups

A conceptual runbook:

```text
1. Identify the incident, data scope, and still-trusted state sources.
2. Stop recovery issuance paths and isolate side-effecting tasks.
3. Select backup, verify manifest, access permissions, and key dependencies.
4. Restore into an isolated environment with appropriate configuration.
5. Verify schema readability and referential consistency.
6. Apply tombstones, revocations, holds, and current decisions.
7. Establish a new authoritative generation or anti-rollback mechanism.
8. Cancel old capabilities, sessions, or codes subject to invalidation.
9. Reconcile outbox, audit, and distributed side effects.
10. Confirm verifiers and authorization gates use the correct state.
11. Open service within the authorized scope and monitor closely.
```

If required evidence cannot be decrypted or revocation sources cannot be verified, do not manually flip cases to "verified" for operational convenience. Historical lookup may be permitted within a restricted scope while continuing to block recovery authorization grants.

The restore environment must also have the right endpoints, certificates, tenant configuration, and purpose-specific keys. Mistakenly pointing a drill copy to production configuration could send notifications or issue tokens outside the intended scope.

After using a restore copy for investigation or drills, temporary copies and temporary access permissions must be disposed of according to policy. Do not leave a restored recovery database containing sensitive data around as a long-lived test environment without an owner.

## 13. Restore drills and backup observability

A job reporting "backup success" only proves the task finished according to the tool's criteria. It does not prove the backup can be decrypted, restored consistently, or opened for service without reviving old privileges.

Operational plans should include restore drills in an appropriate environment, covering scenarios such as:

- Backup missing part of an evidence object or key metadata.
- Token consumed after the checkpoint but still present in the copy.
- Recovery case revoked after backup capture.
- Account deleted or placed on security hold after the checkpoint.
- Signing keys and encryption keys rotated across backup generations.
- Outbox containing messages whose external side effects already occurred.
- Permission caches or verifiers still holding an old generation.

Signals to observe include latest successful backup timestamp, lag relative to target, key accessibility, anomalous size, manifest verification errors, and most recent restore drill. Alert when jobs fail to run or when backups are unusually small, rather than only alerting when commands return errors.

Backup activity audits must answer who created, read, downloaded, decrypted, deleted, or restored which dataset. Logs must not contain secret contents of the copy. Emergency access must also be revoked after the task and have a clear history.

## 14. End-to-end example: restore must not reopen a used link

The service creates a password reset token for Linh's account in recovery generation 81. A backup is captured while the token is still unconsumed. Linh uses the token successfully, changes her password, and ends the recovery session. Shortly afterward, a storage failure forces the system to restore from that backup.

If the database is simply restored and the API turned on, the old state could allow the link to be reused. Someone holding a copy of the link could exploit the token's remaining validity window. Storing only the token hash in the database does not prevent this scenario.

The runbook keeps the environment isolated, reconciles surviving authoritative state, and switches to a new generation issued by an independent control source. Verifiers reject generation 81 tokens; workers also do not resend the link from the old outbox. Other sessions and one-time codes are handled according to their policy scopes.

Linh's old case record is preserved for investigation and historical explanation. If further recovery is needed, Linh must go through a new verification step under current policy; the system does not treat the unconsumed state in the snapshot as a new grant.

Afterward, the operations team checks credential changes, holds, and authorization changes that occurred after the checkpoint from still-trusted sources. If a safe state cannot yet be determined, the service keeps restricting related actions rather than defaulting to old data as authoritative.

This example shows the goal is not merely recovering database rows, but restoring a service capable of making correct decisions in the present.

## 15. Mistakes to avoid

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Dumping all data and storing decryption keys alongside it | A single backup store compromise exposes the entire dataset | Classify, encrypt, and separate key management permissions |
| Assuming replicas are historical backups | Accidental deletes or edits can propagate to every replica | Maintain protected recovery points and clear retention |
| Restoring and immediately opening APIs and workers | Old tokens or tasks get re-executed | Isolate and enforce service-opening gates |
| Trusting TTL to handle used tokens | Unexpired tokens can come back to life | New generation or sufficiently strong anti-rollback reconciliation |
| Incrementing generation solely from the number in the backup | Does not guarantee system-wide freshness | Use an independent, authoritative generation source |
| Treating old approvals as current execution authority | Bypasses newer revocations, risk, and policy | Keep history, re-validate before continuing |
| Excluding anti-abuse state and dropping rate limits | Attackers gain extra attempts after restore | Initialize limits or reconcile from trusted sources |
| Only checking that the backup file exists | Unknown whether it can be decrypted or restored | Run drills and verify all dependencies |
| Keeping temporary dumps indefinitely | Opens unmanaged stores of sensitive data | Assign owners, scope, and disposal procedures for temporary copies |

Recovery data backup must preserve history and durable data, protect secrets, maintain controlled decryptability, and clearly define what must not be reused after restore. Recoverability is complete only when old data cannot automatically turn into new recovery privileges contradicting current security decisions.
