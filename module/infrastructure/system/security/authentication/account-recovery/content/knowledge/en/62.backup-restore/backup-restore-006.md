# Recovery disaster procedure

## 1. Scope of the procedure

In an account recovery system, a disaster may be database loss, deployment region failure, ransomware, widespread data corruption, or loss of key management infrastructure usability. An incident can simultaneously affect credentials, revocation state, recovery records, and notification channels.

**Recovery disaster procedure** is the sequence for bringing a service back into operation from trusted data sources while preserving security invariants. The goal is not merely that the application starts or users can log in.

In module `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the procedure must also protect recovery when passwords, MFA, passkeys, or authenticators are lost. After a disaster, the system must not inadvertently re-accept used tokens, revoked sessions, reported-lost authentication factors, or untrusted recovery channels.

Two problems must be distinguished:

- **Individual account recovery:** verifying a requester and re-establishing access for a specific account.
- **Disaster recovery of the service:** restoring infrastructure and data for many accounts, possibly from an older checkpoint.

Do not restore an entire database just to resolve one forgotten password. Conversely, do not treat every account as having proven ownership simply because operations just brought a backup back into the system.

An overarching principle is:

```text
Restoring old data
    must not automatically restore
the validity of every access privilege that once existed in that data
```

## 2. Specific hazards of returning to an old state

Suppose a backup is created at 08:00. Afterward, these events occur:

```text
08:00  Backup B0 created.
08:20  User revokes a lost passkey.
08:30  Recovery token R1 is consumed.
08:40  All sessions of a compromised account are invalidated.
09:00  Primary database suffers a disaster.
09:30  Operations team restores B0.
```

If B0 is simply put back into service, the passkey may look valid, token R1 may revert to unused, and old sessions may be accepted. The restored data matches 08:00, but security state contradicts decisions that took effect afterward.

Similarly, passwords changed or recovery addresses removed after the backup checkpoint can reappear. Revoking sessions alone is not enough to handle an old password verifier that still allows new logins.

Other hazards include restoring legitimately deleted data, mis-linking tenants, replaying emails containing recovery privileges, or re-executing an action that already took effect at an external provider.

The procedure must therefore restore **baseline data** and **active security decisions**, then verify conditions for opening the service. If sufficiently trusted sources to re-establish state are missing, restrict or disable affected parts rather than guessing that old state is safe.

## 3. Preparation before an incident occurs

The procedure should not start with searching for who still holds the backup store password. Before an incident, there must be a clear dependency inventory, role assignment, and recovery data sources.

| Component | What must be known in advance | Risk if missing |
| --- | --- | --- |
| Account database | Backups, transaction logs, schemas, and consistency checkpoints | Incomplete restore or broken relationships |
| Revocation and one-time state | Authoritative source, scope, and ability to replay decisions | Invalidated privileges accepted again |
| Service keys and secrets | Managing source, recovery permissions, suspected compromise status | Unable to decrypt or reusing unsafe keys |
| Cases and object store | Relationship between records and object versions | Lost files, wrong owners, or data exposure |
| Queues and background jobs | Which jobs may continue, cancel, or reconcile | Replaying side effects |
| Verification, email, identity providers | Contracts, contacts, and how to check status | Unknown whether pre-incident tasks completed |
| DNS, load balancing, network, observability | How to isolate, fail over, and stop old writers | Split-brain writes or exposing unready service |

Backups need access control, appropriate encryption, integrity information, and verifiable provenance. A checksum is only useful if the reference value is protected and comes from a trusted source. Keeping backups and all verification evidence in the same compromised boundary can destroy trust in both.

Roles may include incident commander, data restorer, security reviewer, and release authority. Privileged operations need independent controls per policy; never let one person pick a backup, skip security gates, and declare completion without appropriate verification accountability.

### RTO and RPO must be paired with security conditions

RTO describes the target time to bring the service back; RPO describes the target for data loss over time. These are design objectives that must be verified, not automatic guarantees from periodic backups.

An RPO for business data does not authorize re-accepting factors revoked during the data-loss window. If those decisions cannot be recovered, the approach may be to invalidate the relevant credential scope and require an appropriate re-verification workflow. Support capacity must be prepared because this safe choice can affect many users.

## 4. Phase 1 — Declare incident and isolate untrusted sources

The responsible team determines incident type, affected accounts or tenants, infrastructure trust level, and the decision to invoke the procedure. Pure availability loss and suspected compromise require different handling criteria.

Isolation actions may include:

- Blocking writes to the affected data scope.
- Preventing the old region from continuing to handle requests once a replacement region exists.
- Stopping issuance of recovery grants or tokens if single-use cannot be guaranteed.
- Pausing background tasks that could send secrets or mutate state.
- Restricting outbound connections from the restore environment to avoid replaying real notifications.
- Preserving incident evidence per authorized procedures, avoiding loss of forensic data.

Do not stop just one application process and assume no writers remain. Cron jobs, consumers, admin integrations, or network-partitioned regions may still continue writing.

If the old environment is suspected compromised, do not blindly treat its secrets, tooling, and observability outputs as the sole trusted source. The restore environment should be built from accepted foundations and administrative permissions per the response plan.

Maintaining emergency operator access must have scope, duration, and audit trails. An emergency privileged account is not a reason to skip user identity checks or grant mass recovery privileges.

## 5. Phase 2 — Select recovery point and consistent dataset

Select the recovery source based on integrity status and incident scope. The newest backup may already contain corrupted data or attacker-created modifications. Older backups may be more trustworthy but widen the gap from current security state.

The restore run manifest should specify:

```text
restore_run_id
incident_reference
backup_id and verified source
backup_time or data checkpoint
schema_version
account/tenant/service scope
database_log_position if applicable
object_storage_manifest_reference
security_decision_watermark or reconciliation source
executor and reviewer per policy
```

Do not arbitrarily mix a user table from one day with permission tables, encryption keys, and object stores from another day. Understand the consistency relationships guaranteed by the system and how differences are reconciled.

A shared timestamp does not by itself prove everything committed together. For distributed systems, consistency points may need to be described via per-component log positions or checkpoints, plus constraints between them.

If performing a partial per-tenant restore, thoroughly check cross-references and shared resources. Do not copy another tenant's permissions or records just because they sit in the same backup file.

Lock in source and scope before acting. When switching backups mid-way, re-plan and re-record affected parts; never continue using validation results from the previous dataset as if nothing changed.

## 6. Phase 3 — Restore in a non-serving environment

Restore data into a controlled environment that does not receive normal production traffic and does not automatically execute old tasks. Load schemas, data, object versions, and dependencies in the designed order.

Keep account IDs, tenant IDs, and data relationships stable. Never create a new user per profile and reconnect by email. That approach can break ownership, sharing relationships, and audit trails.

Structural checks to verify explicitly include:

- Whether accounts, profiles, and credentials have the right scope and relationships.
- Whether referenced objects have the right versions and access permissions.
- Whether deleted or restricted records were improperly brought back.
- Whether intermediate recovery states are identified for reconciliation.
- Whether encrypted data can be processed with valid keys without lowering access controls.

Successfully restoring data rows does not prove decryptability. Conversely, being able to decrypt a file does not prove the current user has permission to view it. Access permissions and technical capability must be checked separately.

Do not put raw tokens, keys, or identity documents into logs to demonstrate that the restore copy works. Use minimal references and outcomes in operational records.

## 7. Phase 4 — Re-establish current security state

This is the critical gate before permitting logins or issuing new recovery privileges. Identify which security decisions rolled back with the backup and which sources can re-establish them.

### Reconcile decisions after the backup checkpoint

Depending on architecture, reconciliation sources may be transaction logs, security event streams, independent revocation stores, or a still-trusted external authoritative source. That source must have sufficient information and suitable ordering or merge rules; an incomplete application log does not automatically become an authoritative recovery log.

Decisions to review include:

- Passwords changed or marked untrusted.
- MFA, passkeys, and recovery channels revoked or modified.
- Recovery grants used, canceled, expired, or revoked.
- Sessions, refresh tokens, and other access credentials invalidated.
- Accounts locked, restricted, or having permission changes.
- Data deletion decisions that must be reapplied before serving.

Cover the period up to the finalized write cutover point, not just until the operations team noticed the incident. If old writers remained active past that point, the delta continues to shift and must be handled before opening the new region.

Some decisions only require reapplying revocation state; others require the latest data. If a new password verifier was lost and cannot be reliably recovered, it cannot be reconstructed from a "password changed" history entry. The system may need to disable the old verifier and require a valid recovery flow rather than accepting the prior password.

### When state cannot be fully proven

Never treat an absent record as proof that a privilege was never revoked. For unreconcilable state, pick a policy-compliant containment option, such as invalidating old grants, requiring re-authentication, or moving accounts into a state requiring credential re-establishment.

Scope must be stated clearly: revoking all sessions does not automatically revoke old passwords or passkeys; invalidating recovery tokens does not automatically handle API keys. Each credential class needs its own validity mechanism.

If using a system-wide security generation or epoch, the new value must be generated and verified from a trusted source not rolled back with the backup. Incrementing `epoch` by one from an old number in the snapshot could still remain below the state that existed before the incident.

Every relevant privilege-acceptance path must check that generation or corresponding replacement mechanism. A token with a valid signature does not automatically lose validity because a column was incremented in a database that the token-receiving service does not read.

Never set system clocks backward or extend old tokens to make restored data "work." Use trusted time and evaluate expirations against the present; expired requests do not revive on their own after restore.

## 8. Phase 5 — Reconcile keys, sessions, and in-flight jobs

### Service keys and secrets

Separately identify data encryption keys, signing keys, integration secrets, and administrative credentials. They have different roles and recovery conditions. Never replace them all with one shared secret or turn off encryption to bypass errors.

If signing keys are suspected compromised or old token state cannot be trusted, follow the revocation and key transition plan. Issuing with a new key while verifiers still accept the old key is not enough to eliminate old privileges. Config distribution, caches, and verification services must be accounted for.

Old decryption keys may be needed to read still-valid data, but key-usage permissions must be scoped by purpose. Never restore a revoked decryption permission just because it once appeared in the backup. If a key is genuinely lost with no valid recovery mechanism, accurately state the limits of recoverable data.

### Sessions and access credentials

List privilege layers requiring control: web sessions, refresh tokens, access tokens, restricted recovery sessions, and other access credentials within the service's scope. Enforce effective revocation mechanisms at each receiving point.

Do not import session caches from backup and put them straight into service. An old cache may contain invalidated allow states. If deciding to force re-login, ensure token endpoints and session cookies genuinely reject old state.

### Outboxes, queues, and external side effects

A backup may contain a pending token-sending job even though the job was sent and the token used before the incident. Replaying the entire queue can resend secrets or trigger invalid actions.

Classify jobs by execution ID, request ID, proposal version, and actual outcome. Reconcile with external systems when needed; if outcomes are unknown, record a pending-investigation state or proceed with controls rather than creating a new execution blindly.

Only rerun jobs still valid under current state. Expired, canceled, or stale-version jobs must be dropped from execution flows per policy. Informational notifications not carrying secrets also need context checks to avoid reporting "pending approval" for already-closed cases.

Outboxes support durable delivery but do not automatically create exactly-once execution across multiple systems. Deduplication keys and recipient-side state checks remain necessary, especially when deduplication records could also be rolled back by backup.

## 9. Phase 6 — Finalize conditions for reopening service

An openable restore copy does not mean the service qualifies to receive all traffic. Finalize gates matching each capability to be opened.

| Gate | What must be proven | If not yet met |
| --- | --- | --- |
| Old writer isolation | No two regions competing on writes outside plan | Do not allow the new region to accept writes |
| Data integrity | Source, schema, and relationships restored to right scope | Continue isolating and resolve discrepancies |
| Authentication state | Old privileges revoked or properly reconciled | Restrict login across affected scope |
| Recovery authority | Used or untrusted grants not re-accepted | Do not open related recovery execution paths |
| Keys and secrets | Valid source, permissions, and acceptance policies | Do not issue or decrypt outside established scope |
| Deleted data | Data that must stay deleted or restricted is not re-served | Keep that data out of service |
| Background tasks | Old actions not replayed beyond current privileges | Keep corresponding queues or consumers stopped |
| Observability and response | Ability to detect errors, trace, and re-isolate | Do not expand traffic scope |

Phased opening is possible if architecture and policy support it, such as a reconciled tenant scope or a read-only function with established permissions. Read-only mode is not automatically safe if it still serves data to old sessions or brings back deleted data.

Do not enable password reset endpoints simply because emails can be sent. That path still needs the right target account, identity verification, risk evaluation, one-time tokens, and active session controls.

After opening, monitor anomalies such as spikes in auth failures, old tokens being resent, accounts with unexpected authentication methods, duplicate jobs, and cross-tenant records. Have criteria to halt expansion or isolate affected parts, not just a plan to revert to an older backup.

### Java example: a gate that rejects unchecked results

The snippet illustrates requiring reports to belong to the exact restore run and have a passing result. It does not generate evidence itself and is not the entire service-release authorization system.

```java
import java.util.EnumSet;
import java.util.Map;
import java.util.UUID;

enum RestoreGate {
    OLD_WRITERS_FENCED,
    DATA_INTEGRITY,
    AUTHORIZATION_STATE,
    KEY_STATUS,
    DELETION_STATE,
    BACKGROUND_TASKS,
    OBSERVABILITY
}

enum GateResult {
    NOT_CHECKED, PASSED, FAILED
}

record GateEvidence(UUID restoreRunId, GateResult result) {
}

final class RestoreReadiness {
    static boolean allRequiredGatesPassed(
            UUID currentRunId,
            Map<RestoreGate, GateEvidence> evidence) {

        if (currentRunId == null || evidence == null) {
            return false;
        }

        for (RestoreGate gate : EnumSet.allOf(RestoreGate.class)) {
            GateEvidence report = evidence.get(gate);
            if (report == null
                    || !currentRunId.equals(report.restoreRunId())
                    || report.result() != GateResult.PASSED) {
                return false;
            }
        }
        return true;
    }
}
```

Reports must come from authoritative server-side checks and decisions, not client-declared checkboxes or flags. Real systems also need to link evidence, opened capability scope, config versions, freshness, and decision authority.

If changing backup sources, key acceptance configs, or serving scope after checks, re-evaluate affected gates. Never reuse a `PASSED` report from a different dataset just because it shares an incident ID.

## 10. Communication and user support

Incident notices should communicate service status and actions users need to take, without exposing lists of affected accounts or details that aid abuse of recovery paths.

If forced re-authentication or re-establishing access methods is required, direct users to official interfaces and explain the scope. Never send shared passwords, ask users to reply to emails with backup codes, or have staff collect OTPs via chat.

When many users simultaneously lose login access due to post-restore protective decisions, support queues can overload. Maintain verification requirements and risk triage while scaling handling capacity. Never weaken checks down to just checking display emails to shorten queues.

Notification channels themselves can be within incident scope. If integration secrets or mailboxes are suspected compromised, use fallback channels pre-established by policy; never pick new addresses provided ad hoc by someone claiming to be an administrator.

Clearly distinguish notices for "service is operating," "account requires re-authentication," and "account data has been reconciled." Do not declare full recovery if some tenants or data types remain restricted.

## 11. Contingency when restoration fails criteria

Not every restore qualifies to open the service. The backup source may be corrupted, missing keys, unable to reconcile revocation states, or show uncontrolled signs of intrusion.

In such cases, keep the environment from serving the unqualified portion, preserve actual state of the restore attempt, and select the next step within the authorized response scope. A different backup source, smaller restore scope, or re-establishment workflow for specific account groups may be needed.

If the service partially opened and must be closed again, do not simply flip DNS back and delete the new region. The new region may already have new passwords, revocation decisions, transactions, and deletion requests. Lock writers, reconcile newly created changes, and protect them before transitioning.

An infrastructure rollback should not undo security decisions already in effect. Isolating or replacing infrastructure must preserve that boundary, even if access restrictions must stay in place longer than expected.

Explicitly document limitations that cannot be resolved immediately. If an encrypted data type lost its keys irrecoverably, do not mark the whole system successful just because pages not needing that data still work.

## 12. Drills and procedure improvement

Recoverability must be drilled in a controlled environment, not just checking that backup files exist. Scenarios should cover both data errors and security state failures.

| Drill scenario | What to observe |
| --- | --- |
| Token used after backup checkpoint | Must not re-execute with that token after restore |
| Revoked passkey or MFA | Old factor must not be re-accepted |
| Changed password whose new hash is absent from backup | Must not default to allowing login with the prior password |
| Two regions network-partitioned | Old writer does not keep writing when new region opens |
| Outbox contains already-executed tasks | No unintended side effects re-created |
| Deleted profile or file | Must not be served again from old snapshot |
| Suspected compromised or unavailable key | Controls are not turned off to bypass gates |
| Rollback after receiving new writes | Newer security decisions are not lost |

Prefer synthetic data for drills. If real data is needed under established authority, the environment and outputs still require appropriate protection; test environments do not automatically make documents or secrets less sensitive.

Measure duration of each phase, lost data, missing reconciliation sources, and manual steps required. Drill outcomes should drive updates to runbooks, backup architecture, or security state sources when gaps are found. A "restore succeeded" report without criteria on old privileges is insufficient for an account recovery service.

## 13. End-to-end scenario

A database region suffers a severe outage at 09:00. The latest trusted backup has a 08:00 checkpoint. In the meantime, users revoked a passkey, a recovery token was used, and a set of sessions on a compromised account was invalidated.

The incident team blocks old writers and stops jobs capable of sending or exercising recovery privileges. Data is restored in an isolated environment, using a manifest specifying source and scope. Account IDs and profile relationships are kept intact.

A trusted security-decision source allows reapplying the passkey revocation and used token state. For a group of lost new passwords whose verifiers cannot be reconstructed, the system disables login using old state per policy and requires an appropriate re-establishment workflow. That is handled separately from user profiles without creating new accounts.

Queues are reconciled so old recovery links are not resent. Key configs and session-acceptance paths are verified to ensure revocation decisions take effect at receivers. Data subject to deletion decisions is processed before serving.

Only scopes passing the gates are opened. Support teams guide affected users through official channels without asking them to send passwords or backup codes to staff. Unresolved limitations continue to be appropriately disclosed and monitored.

A disaster recovery procedure meets its objective only when it brings the service back while keeping exact track of who is permitted access, which privileges lost validity, and which data is allowed to exist. Backups provide a starting point; security decisions, reconciliation, and service-opening controls determine whether that point can be safely put into use.
