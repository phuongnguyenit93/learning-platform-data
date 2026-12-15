# Restore validation — Validating data and security state after restoration

## 1. Technically successful restoration does not mean it is safe to open access

A backup can be decompressed, imported into a database, and read back without errors. That only proves part of the restore pipeline works. It does not prove the data belongs to the right account, that authentication state remains valid, or that invalidated secrets were not reactivated.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, restore validation is the suite of checks that determines for which purposes a restored state may be used. Scope must cover principal data, credentials, MFA or passkey factors, one-time tokens, evidence, approvals, and related sessions.

For example, a backup created before a user reported a lost phone may still record the MFA factor on that phone as active. If restored as-is and login is opened, the system inadvertently reverses a security decision made after the backup timestamp.

A good validation result must answer:

1. Where did the restored copy come from and was it modified unexpectedly?
2. Does it belong to the right identity, tenant, and permitted scope?
3. Are data relationships and versions consistent?
4. Which security states changed after the backup timestamp?
5. Which functions may operate, must be restricted, or need re-establishment via new verification?

The goal is not to preserve every byte of the past. The goal is to recover valid data without returning the system to an access state that is no longer permitted.

## 2. Distinguish infrastructure recovery from account recovery

Infrastructure recovery typically aims to bring a data store or service back after an outage. Account recovery aims to verify a principal and re-establish access when they lose authentication means. The two processes may intersect but carry different authorities.

An operator authorized to import a backup is not thereby authorized to decide who owns an account. Conversely, a support agent who verified a user does not automatically have permission to restore an entire database or choose an unvalidated backup.

In both scenarios, three outcomes should be separated:

| Outcome | What is confirmed | What is not yet confirmed |
| --- | --- | --- |
| Data load succeeded | The system can read data structures per the restore workflow | Contents are accurate, current, or safe for login |
| Data validated within a scope | Stated conditions have sufficient evidence meeting requirements | All dependent systems are synchronized or all data has been checked |
| Opening access permitted | Security gates corresponding to the function passed | Authentication may be bypassed or all historical privileges re-granted |

An account may have its business data restored while still needing to re-register authentication factors. This state should be described explicitly rather than applying a blanket "restore complete" label.

## 3. Plan validation and scope before loading data

The restore plan must specify the backup, the point in time the data represents, the account or tenant scope, the destination, and the reconciliation sources. Do not merely supply a filename and let tools infer all objects.

An illustrative manifest might contain:

```text
restoreRunId: restore-318
backupId: backup-204
snapshotAt: 2026-11-23T18:00:00Z
sourceEnvironment: production
destinationMode: isolated-candidate
identityScope: identity-482
credentialAuthorityId: tenant-A
schemaVersion: 12
dataCategories:
  - profile
  - preferences
  - recovery-case-metadata
securityReconciliationRequired: true
```

This is an example of orchestration information, not a mandatory schema. Sensitive information in manifests also requires protection and provenance verification.

Distinguish when the backup package was created, when the data was captured, and when copying finished. They do not necessarily coincide. With multiple data stores, know whether parts belong to the same consistency point or are merely snapshots taken close together.

The plan must also define stop conditions, who decides to open access, and how to handle insufficiently evidenced data. If only part of the scope fails, that part may be isolated when design proves independence; do not automatically open the entire system just because most checks passed.

## 4. Verify provenance, integrity, and decryptability

Before using contents, verify the restore package is the object selected in the plan, comes from an authorized source, and has not been unexpectedly altered.

Checks may include backup identifier, storage source, access permissions, manifest, package authentication mechanism, and decryption result. If checksums are used, expected values must come from an appropriately protected source.

A checksum placed next to a file where both can be altered does not by itself prove trusted provenance. Similarly, encryption helps protect data under corresponding conditions, but successful decryption does not prove contents reflect a valid principal or contain no attacker-introduced changes made prior to backup.

Decryption keys must be managed strictly within scope. Do not put keys, passwords, or raw recovery data into logs to prove the decryption step ran.

If required keys are no longer available, document that limitation. Do not bypass protection checks or downgrade data to a less protected form just to make validation look successful.

For passkeys, authentication-service backups usually contain credential metadata and public keys, not private keys managed by the authenticator. Restoring server-side records does not automatically recreate a passkey that a user lost on their device or key-holding platform.

## 5. Load into an isolated zone to avoid unintended side effects

Candidate data should be validated in a mode that does not automatically open login privileges or trigger external side effects. Loading old data into a normally operating service can cause background tasks to send emails, rerun commands, or issue recovery capabilities before validation finishes.

Boundaries to consider include:

- Do not send real notifications or tokens from the validation environment to users.
- Do not mistakenly connect to production authentication systems using configurations copied from the backup.
- Do not rerun old event queues or recovery jobs as new commands.
- Do not let login endpoints use candidate credentials before authorization.
- Restrict humans and services allowed to read personal data inside the restore zone.

Turning off a UI task does not necessarily isolate the system. Workers, schedules, outboxes, webhooks, and integrations capable of causing side effects must all be considered.

Using real data for validation also does not make it non-sensitive. Temporary copies, error reports, and reconciliation results must stay within the workflow's protection boundary.

## 6. Validate schemas, identities, and data relationships

### 6.1. Structural compatibility

Backups may belong to older application versions. Check schemas, required fields, status values, and permitted migration rules.

Do not automatically set every unrecognized status to `ACTIVE`. An old value or missing field may require quarantine or specific conversion. Defaults convenient for display data are not necessarily safe for authentication data.

### 6.2. Correct identity and tenant

Data must be bound to stable identifiers and authoritative domains. Never use matching display names or emails as the sole basis to import a profile into an existing account.

If accounts were merged or identities migrated after the backup timestamp, a verified mapping plan is required. Mapping used to locate data does not automatically allow an old account's credentials to log into the new identity.

### 6.3. Relationship consistency

Relationships to reconcile may include credentials belonging to the right principal, tokens pointing to the right case, approvals bound to the right plan version, referenced evidence still existing, and non-conflicting tenant memberships.

Correct record counts do not prove relationships are correct. Two datasets can have the same row count while credentials are attached to someone else. Access-related invariants must be verified, not just total counts.

Do not repair uncertain links by picking the closest matching account. Unproven items must be separated from what is permitted for use.

## 7. Prevent rolling back security state

A backup is a snapshot of the past. It may lack revocations, token consumptions, password changes, account locks, or permission changes that happened afterward.

Example timeline:

```text
18:00                19:00                 20:00               21:00
  |                     |                     |                    |
Backup captured      Device reported       Token used for      18:00 copy
                     lost & MFA revoked    a recovery          restored
```

If simply re-importing the 18:00 image, the factor revoked at 19:00 can become active and the token used at 20:00 can appear unused again.

Validation must reconcile against a sufficiently fresh and authoritative security state source, such as a durable event log, revocation ledger, or still-trusted credential management system. This source must be able to provide information not lost together with the very backup image being restored.

Do not simply apply a largest-timestamp rule across records. Consumption, revocation, or deletion events have specific semantics; clocks and data may also be inconsistent. Reconciliation rules per object type and state version are required.

If no sufficiently fresh source remains to prove a credential or recovery capability is still permitted, its appearance in the backup should not be used as grounds to open access. It may be necessary to invalidate old capabilities in the affected scope and take principals through a new verification and setup workflow.

This does not mean deleting users' business data. Validated content can be preserved while keeping insufficiently evidenced authentication paths unusable.

## 8. Validation by authentication and recovery object type

| Object | Risk if restored as-is | What to reconcile or handle |
| --- | --- | --- |
| Hashed password | Old changed or compromised password may be accepted again | Sufficiently fresh credential state; require reset if validity cannot be proven |
| TOTP or factor on lost device | Revoked secret or record may work again | Revocation source, invalidation reason, and re-registration conditions |
| Server-side passkey | Deleted or mis-mapped credential may be accepted | Identity binding, revocation state, and system verification constraints |
| Recovery codes | Used codes may appear unused | Consumption history; invalidate or issue a new set when needed |
| Password reset token or factor enrollment grant | One-time capability may be replayed | Consumption state, expiration, purpose, version, and current validity |
| Approvals | Old decision may be expired, revoked, or wrong plan | Approval round, version, expiration, and current execution conditions |
| Sessions and refresh tokens | Sessions blocked after backup timestamp may return | Revocation state and enforcement at actual access-checking points |
| Recovery channels | Old channel may no longer be controlled by the principal | Change history and appropriate verification process |

For signed tokens, a valid signature and unexpired timestamp on the token do not prove the token is still allowed after restore. It may have been consumed or revoked. For passwords, a matching hash only proves the input string matches an old record, not that the record is still permitted for use.

Deleted objects must also be considered. If a backup predates deletion, re-importing it can revive data or privileges that the principal or system deliberately removed. Preserving necessary audit trails and letting an object become active again are two different decisions.

## 9. When revocation or consumption history is lost

A difficult situation is when both primary data and recent state logs are lost. In that case, the system lacks sufficient grounds to conclude that tokens or credentials in the backup were never invalidated.

Define a blast-radius containment strategy rather than assuming all old records are still good. Depending on architecture, the strategy may include invalidating old grants within scope, requiring re-login, blocking unverified credentials, and organizing principal recovery through authorized workflows.

Some systems use a security generation or validity watermark to distinguish access capabilities before and after a restore event. If using this approach, the authoritative value must be established and protected outside old state that can be rolled back.

Merely incrementing a counter inside the newly restored database does not guarantee safety: that counter could be lower than values already used before the incident. The design must prove old generations will not be re-accepted, such as using a new generation identifier and enforcing acceptance of only the current generation everywhere relevant.

A generation mechanism is also only effective on paths that actually check it. A service that only verifies a token's signature without checking the corresponding generation or revocation policy will not automatically be blocked by a change in another database.

Not every system already has this capability. If not, the restore plan must rely on mechanisms actually deployed and document which parts cannot yet be blocked. Do not claim global revocation when services still accept old access capabilities.

## 10. Scenarios to include in the validation plan

Validation must cover cases that must be accepted and cases that must be rejected. Simply reading a valid profile is not enough to prove there are no paths reusing old secrets.

| Scenario | Outcome to prove within validation scope |
| --- | --- |
| Profile data of the right identity | Read back completely per permitted permissions and version |
| Similar data from a different tenant | Not imported or exposed to the identity being processed |
| Credential revoked after backup checkpoint | Not re-accepted merely because it remains in the backup |
| Consumed recovery code | Does not create another new recovery |
| Unexpired but canceled grant | Cannot be used to enroll a factor |
| Approval tied to an old plan | Does not authorize actions of the new plan |
| Session revoked before incident | Cannot access under committed revocation mechanisms |
| Repeated recovery request submission | Does not create extra credentials or issue extra access capabilities beyond plan |
| Failure in a dependent system | Produces clear incomplete status; does not open access assuming success |
| Legacy option value no longer supported | Handled per field-level policy without weakening authentication controls |

These scenarios are executed with data and environments matching the validation plan. There is no need to test real tokens on production paths or issue real secrets just to demonstrate results.

When using synthetic data, document limitations: they prove certain rules work with chosen inputs, not that every real record in a restore is correct. When validating on real candidates, reconcile the full data scope and invariants stated in the plan.

## 11. Decision gates and representing unknown state

A report should distinguish passed, failed, and insufficient evidence. Missing data state must never default to passed.

The Java example below illustrates aggregating mandatory gates. It only expresses aggregation rules, without performing validation itself or replacing authority to open access.

```java
import java.util.Map;
import java.util.Set;

enum RestoreGate {
    BACKUP_PROVENANCE,
    IDENTITY_BINDING,
    RELATION_INTEGRITY,
    CURRENT_SECURITY_STATE,
    SESSION_CONTAINMENT
}

enum GateResult {
    PASS,
    FAIL,
    UNKNOWN
}

final class RestoreReleasePolicy {
    boolean requiredGatesPassed(
            Set<RestoreGate> required,
            Map<RestoreGate, GateResult> results) {

        if (required.isEmpty()) {
            return false;
        }
        return required.stream().allMatch(gate ->
                results.getOrDefault(gate, GateResult.UNKNOWN)
                        == GateResult.PASS);
    }
}
```

The `required` set must be prescribed by authoritative policy for the exact scope, not trimmed down by the caller to achieve a pass. Values in the report must link to specific evidence, candidate, version, and restore run.

Even when the function returns `true`, the system must confirm the report applies to the exact state being put into use. If the candidate or security sources changed after validation, old results may no longer suffice.

A warning about an unsupported theme may permit using a fallback UI once security gates pass. An `UNKNOWN` result regarding consumed tokens must never be treated as an equivalent presentation warning.

## 12. Workflow from restore candidate to opening access

```mermaid
flowchart TD
    A[Verify plan and backup] --> B[Load candidate into isolated zone]
    B --> C[Validate schema, identity, and relationships]
    C --> D[Reconcile sufficiently fresh security state]
    D --> E[Validate accept and reject cases]
    E --> F{Do mandatory gates have sufficient passing evidence?}
    F -->|No or unknown| G[Keep restricted and resolve failing items]
    G --> D
    F -->|Yes| H[Re-verify version and release authority]
    H --> I[Transition to permitted active state]
    I --> J[Monitor impact and reconcile post-cutover]
```

At the cutover point, ensure the data entering service is the exact validated candidate or a version whose changes have been evaluated. Never validate a temporary copy and then deploy a different copy just because they share a filename.

If queues or outboxes are restored, decide which items are history and which are permitted to proceed. An old "issue recovery token" event must not become a new issuance command just because a worker sees it after restarting.

Post-cutover monitoring helps detect sync errors, stale credential indices, caches, or services still holding pre-restore sessions. However, monitoring does not replace safety gates that must pass before opening access.

## 13. Handling failures and limits of reverting to older copies

When validation fails, record affected objects, evidence, impact level, accountable owner, and re-evaluation conditions. Do not simply retry the restore the exact same way hoping for a different outcome.

Remediation paths may include choosing a better data source, fixing an identified faulty conversion rule, adding state reconciliation, or requiring principals to establish new credentials after verification.

If reverting to the state before cutover is necessary, do not assume full security can be restored simply by re-importing a snapshot. During that interval, new revocations, new credentials, or permission changes may have occurred that must remain in force.

Reverting to an old copy that revives a factor marked lost is another security rollback. Any restore or rollback plan must reconcile against authoritative state sources at the time of application.

If an action already propagated externally, such as sending a link or registering a factor at an identity provider, deleting a local row does not undo that effect. It must be checked and handled at the place holding actual authority.

## 14. End-to-end example: backup predating an MFA revocation

Minh has account `identity-482` in tenant A. The 18:00 backup contains profile, preferences, an active TOTP factor, and a set of recovery codes with unused codes.

At 19:00, Minh reports a lost phone. An authorized workflow disables the TOTP factor. At 20:00, a recovery code is consumed during a valid step. Later, the system suffers an outage and needs to use the 18:00 backup.

The recovery team verifies the backup package, loads it into an isolated zone, and reconciles the correct identity. Profile data and relationships match, but TOTP and recovery code states are not fresh enough.

If security logs remain intact in a trusted source, the recovery team applies the revocation and consumption results per reconciliation rules. The candidate is validated to ensure the lost TOTP does not work and the consumed code cannot open a new recovery.

If those logs are no longer sufficient, the system cannot prove all codes in the old set were never used. The plan can invalidate the code set within the affected scope and require issuing a new set through an authorized workflow, rather than resetting all of them to unused.

In both cases, valid learning data and preferences can still be preserved. Opening access occurs after verification conditions and appropriate factor setup, not based on the backup file having imported successfully.

## 15. Completion evidence and mistakes to avoid

Completion reports should identify the backup, candidate, scope, applied versions, security-state reconciliation sources, and results of each mandatory gate. Failing or unknown items must be stated together with remaining active operational restrictions.

Evidence should reference protected outcomes, avoiding attaching passwords, TOTP seeds, recovery codes, or real tokens. If objects were disabled, re-registered, or excluded from restoration, document the reason and confirmed final state.

| Design mistake | Consequence |
| --- | --- |
| Treating successful import as completed validation | Opens access on wrong data or stale state |
| Comparing only total record counts | Fails to detect credentials bound to the wrong identity |
| Trusting checksums without a protected expected source | Fails to prove provenance or integrity as intended |
| Setting unrecognized statuses to active | Can activate unauthorized data |
| Restoring unused token flags from backup | Breaks single-use property |
| Making old sessions active without reconciling revocations | Reopens blocked privileges |
| Running real workers and integrations during validation | Sends tokens, replays commands, or alters systems unintentionally |
| Treating missing reconciliation data as passed | Masks unassessed risks |
| Reverting to a snapshot while ignoring new security events | Revives removed credentials or privileges |

Restore validation must check both what is preserved and what must never come back to life. A useful restore preserves valid data, maintains identity boundaries, and applies security state appropriate to the present, rather than turning the past into a source of new grants.
