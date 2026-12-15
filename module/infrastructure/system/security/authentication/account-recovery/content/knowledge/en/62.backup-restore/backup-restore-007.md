# Backup recovery audit: auditing backup and restoration of recovery data

## 1. What must the audit prove?

A job reporting "restore completed" does not prove the account recovery service is safe to operate. The database may be readable, yet used tokens reappear as unused, revoked approvals remain in the snapshot, or workers prepare to resend an old reset link.

**Backup recovery audit** is the recording, protection, and reconciliation of evidence regarding creating, accessing, restoring, and putting backup copies into use. The goal is to explain who authorized the operation, which data was used, which security states were reconciled, and why the system was permitted to reopen.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, auditing must tie into safe recovery when passwords, MFA, passkeys, or authenticator devices are lost. It must reflect impacts on identity verification, one-time tokens, abuse prevention, login sessions, and recovery decisions.

At least five questions must be answered:

1. Who requested, who approved, and which identity executed the backup or restore?
2. Which backup copy, belonging to which environment and tenant scope, was used?
3. How were integrity and required dependencies verified?
4. How were post-restore token, revocation, evidence, and authorization states handled?
5. Who decided to open traffic, at what time, and under what remaining restrictions?

Auditing does not prevent every error by itself. It must be wired into execution control gates rather than merely logging after a high-privilege operation has already occurred.

## 2. Separate audit trails, operational logs, and verification evidence

Three types of information are often lumped together but serve different roles.

| Type | Example | Purpose |
| --- | --- | --- |
| Audit trail | Person who approved restoring copy B into environment T | Accountability and reconstructing the decision chain |
| Operational logs | Database load time, object store connection errors | Diagnostics and execution observability |
| Verification evidence | Token reconciliation report, manifest verification receipt | Proving a specific condition was verified |

A log line saying "verification passed" printed by the restore script itself is a claim, not necessarily strong enough evidence. Reports must identify which object was checked, which version, by which method, and where the result is stored.

Conversely, a valid checksum does not tell whether the person performing the restore had authority. An audit event with actor and timestamp does not by itself prove the backup is still decryptable. Reaching a complete conclusion requires linking the right evidence sources together.

Never use debug logs as the sole storage for sensitive events. Debug logs may be disabled, sampled, rotated out early, or inadvertently contain secrets. Audits need clear schemas, access controls, retention periods, and error-handling policies.

## 3. Audit scope across the backup lifecycle

Auditing does not start only when disaster strikes. Someone downloading a backup can access sensitive data without ever performing a restore.

Events should be modeled by action:

| Stage | Representative events | Information to link |
| --- | --- | --- |
| Copy creation | Requested, started, completed, failed | Job, scope, checkpoint, manifest |
| Access | Metadata read, download, decrypt, data export | Actor, permission, purpose, scope read |
| Management | Retention change, protection lock, delete, or config change | Before/after policy and authorizer |
| Restore preparation | Copy selection, request, and approval | Backup ID, target environment, plan version |
| Restore execution | Started, data loaded, dependency check | Run ID, execution tool or service |
| Security reconciliation | Applying revocations, switching generations, handling outbox | Authoritative source checkpoint and result report |
| Opening operations | Opening each traffic scope or worker | Authorizer, conditions, and remaining restrictions |
| Closure | Completed, canceled, temporary data cleaned, temp access revoked | Run closure evidence and final state |

Denied or failed attempts also need a trail. For example, an account attempting to decrypt multiple backups outside its tenant scope is an important signal even if it could not read data.

There is no need to log every byte read into the audit. Log the right events and scopes at a level sufficient to explain access, while avoiding creating another store of sensitive data inside the logging system.

## 4. Actor identification and separation of duties

Restores typically involve a requester, an approver, an automation account, and someone opening the service. If every step shows only `actor=backup-service`, it is impossible to tell who initiated and is accountable for decisions.

Distinguish:

- **Initiator:** person or process requesting the work.
- **Approver:** principal approving the plan scope.
- **Executor:** technical identity executing the operation.
- **Delegation context:** represented person or delegation chain, if any.
- **Release authority:** principal authorized to open operations after reconciliation.

Actor details must come from authoritative authenticated context. Never trust `initiatorId` or `approvedBy` just because they appear in a client request payload. A service account must record links to verified requests and approvals, not accept an arbitrary employee name as proof.

Permissions to create backups, read backups, use decryption keys, restore, and delete evidence should be evaluated separately. Someone permitted to run restores should not thereby have permission to alter history to hide that operation.

Approvals must bind to backup, restore destination, tenant scope, plan, and expiration. If switching copies or moving from a drill environment to production, the old approval must not automatically apply.

Shared accounts weaken accountability. If an emergency path must exist, audits must log the exact exception and usage evidence rather than pretending it was a normal separation-of-duties flow.

## 5. Event schema: sufficient context without secrets

An event needs a unique identifier and links to the right objects. Conceptual example:

```json
{
  "auditSchemaVersion": 1,
  "eventId": "event_example_50",
  "eventType": "RESTORE_SECURITY_GATE_PASSED",
  "occurredAt": "2030-03-01T03:20:00Z",
  "sourceId": "restore-controller-example",
  "sourceSequence": 1904,
  "restoreRunId": "restore_run_example",
  "backupId": "backup_example",
  "targetEnvironment": "production-example",
  "tenantScopeReference": "scope_reference",
  "initiatorReference": "initiator_reference",
  "executorReference": "service_identity_reference",
  "approvalReference": "approval_reference",
  "planVersion": 3,
  "manifestReference": "manifest_reference",
  "reconciliationReportReference": "report_reference",
  "recoveryGenerationBefore": 81,
  "recoveryGenerationAfter": 82,
  "outcome": "SUCCEEDED",
  "reasonCode": "REQUIRED_SECURITY_CHECKS_SATISFIED"
}
```

Values illustrate structure only. A real event must reference authoritative records; never treat a self-asserted JSON as proof that a security gate passed.

Never record the following in audits:

- Recovery tokens, refresh tokens, access tokens, or session cookies.
- TOTP secrets, OTP codes, recovery codes, or passwords.
- Decryption keys, signing keys, or URLs containing backup store credentials.
- Identity document contents, full evidence, or unnecessary personal data.
- Stack traces or queries containing secret parameters as arbitrary messages.

Use structured reason codes and protected references. Field-name allowlisting is insufficient if a `reference` value ends up containing an entire token; reference generation and data sources must also be controlled.

## 6. Linking events and ordering in distributed systems

A restore run may traverse schedulers, database services, KMS, object stores, verifiers, and notification systems. `restoreRunId` helps stitch the chain, but does not by itself prove events belong to the same authorized job.

Useful links include:

- Event ID generated by an authoritative source.
- Run ID and plan version.
- Backup ID, manifest revision, and checkpoint.
- Verified parent event or command reference.
- Source ID, source sequence, and ingestion timestamp at the audit store.

Client-supplied correlation IDs can aid tracing, but should not govern authorization or replace server-managed run IDs. Attackers can send an ID matching a valid run to confuse analysis.

Time must also be interpreted carefully. `occurredAt` and `receivedAt` can differ due to queues or network outages. Machine clocks can skew; never sort purely by timestamp and conclude causal ordering.

Per-source sequence numbers help detect gaps or out-of-order delivery within that source's scope. They do not automatically establish global ordering across all services. If needing to know a revocation decision was applied before opening traffic, meaningful checkpoints or receipts from relevant components are required.

When resending events, keep event IDs stable so the receiving store can deduplicate. However, two distinct attempts need separate attempt IDs or events; never reuse the same key to the point of hiding a chain of denied accesses.

## 7. Protect audits from tampering, deletion, and rollback

Audits stored in the same database and under the same administrative permissions as the data being restored can be rolled back to the same point in time. When that happens, events like "token used," "case revoked," or "backup accessed" after the checkpoint can disappear.

An architecture must consider durable audit sources outside the rollback domain with suitably separated operational permissions. This may include append-only storage, retention locks, cross-failure-domain replication, and restrictions on modifying or deleting. Evaluate actual guarantees of each component, rather than just naming a bucket "immutable."

Hash chains can help detect tampering or missing links:

```text
eventHash[n] = H(
  canonicalEvent[n]
  + sourceIdentity
  + sourceSequence[n]
  + eventHash[n-1]
)
```

This conceptual calculation requires canonical encoding, clear field boundaries, and versioning rules. Fields holding the event's own hash or signature must be handled in a defined format without introducing ambiguous self-referential hashing.

A hash chain alone does not stop someone with permission to rewrite the entire chain. Signatures or MACs require proper key management; anchoring the chain head or latest tip in an independent source can help detect history truncation. If both the chain and the anchor are rolled back, those guarantees no longer hold as expected.

Encryption protects content confidentiality, but does not replace integrity controls and missing-event detection. Conversely, integrity hashes do not protect personal data from someone permitted to read the file.

## 8. Durable auditing at decision boundaries

If executing a sensitive change first and then trying to send a log over the network, a send failure can leave a "change succeeded with no trace" state. For decisions inside a database, the business change and audit journal or transactional outbox can be written in the same transaction.

```text
BEGIN TRANSACTION
  verify permissions and restore plan scope
  verify state transition conditions
  update orchestration state
  write durable audit event
  write outbox for audit export or next tasks
COMMIT
```

Audit export consumers must be idempotent and have retry mechanisms, lag monitoring, and missing-event detection. Writing to an outbox does not mean the independent audit system has received and protected the event.

If policy requires independent evidence before an especially sensitive action, the execution gate must wait for the appropriate receipt. Never convert a requirement for "confirmed by independent store" into "created one local log line."

For external side effects such as loading data or opening traffic, do not pretend a single transaction spans all services. Record intent beforehand, start state, execution receipts, and subsequent reconciliation results. Unknown states must be represented explicitly so runs can be investigated and resumed safely.

When audits cannot be durably written, behavior must follow the action's policy. Sensitive recovery authorization paths may have to stop; read-only diagnostic operations may have different rules. Never apply one blanket "skip audit on error" mode across every API.

## 9. Java example: representing events with bounded data types

The following example models an event for the restore process. It uses strongly typed fields and reason codes rather than an arbitrary map containing the entire request. The code only constructs event objects; it does not verify approvals, sign events, or write to the audit store.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class RestoreAuditModel {
    public enum EventType {
        RESTORE_REQUESTED,
        RESTORE_APPROVED,
        RESTORE_STARTED,
        RESTORE_DATA_LOADED,
        RESTORE_SECURITY_GATE_PASSED,
        RESTORE_TRAFFIC_OPENED,
        RESTORE_FAILED
    }

    public enum Outcome { SUCCEEDED, DENIED, FAILED, PENDING }

    public enum ReasonCode {
        REQUEST_RECORDED,
        APPROVED_SCOPE_MATCHED,
        REQUIRED_SECURITY_CHECKS_SATISFIED,
        AUTHORIZATION_DENIED,
        EVIDENCE_INCOMPLETE,
        DEPENDENCY_UNAVAILABLE
    }

    public record ActorReferences(
            UUID initiatorReference,
            UUID executorReference) {
        public ActorReferences {
            Objects.requireNonNull(initiatorReference);
            Objects.requireNonNull(executorReference);
        }
    }

    public record AuditEvent(
            UUID eventId,
            EventType eventType,
            Instant occurredAt,
            UUID restoreRunId,
            UUID backupId,
            long planVersion,
            ActorReferences actors,
            UUID approvalReference,
            UUID evidenceReference,
            Outcome outcome,
            ReasonCode reasonCode) {
        public AuditEvent {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(eventType);
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(restoreRunId);
            Objects.requireNonNull(backupId);
            Objects.requireNonNull(actors);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
            if (planVersion < 1) {
                throw new IllegalArgumentException("Invalid plan version");
            }
            if (eventType == EventType.RESTORE_SECURITY_GATE_PASSED
                    && (outcome != Outcome.SUCCEEDED
                        || reasonCode != ReasonCode
                            .REQUIRED_SECURITY_CHECKS_SATISFIED
                        || approvalReference == null
                        || evidenceReference == null)) {
                throw new IllegalArgumentException(
                        "Security gate event requires approval and evidence");
            }
        }
    }
}
```

UUIDs here are opaque references to separately access-controlled data, not proof that those records are valid. Server-side event builders must pull actors from authenticated sessions, approvals from verified decisions, and evidence from actual execution outcomes.

Constructor checks only prevent certain invalid representation combinations. They do not prove the security gate actually passed. Recording `RESTORE_SECURITY_GATE_PASSED` must be tied to an authorized orchestration step and a verified report for the right run, backup, and plan version.

Never put arbitrary exception messages into reason codes. Diagnostic details can be stored in protected operational stores and linked via controlled references. Serialization, signing, sequencing, and durable storage must follow the system's audit protocol.

## 10. Reconciling before reopening the recovery service

A post-restore audit report must present specific conditions rather than a scope-less blanket `PASS` result.

| Condition | Evidence that should exist | What must not be concluded from it alone |
| --- | --- | --- |
| Correct copy | Backup ID, verified manifest, scope | Data inside is still current state |
| Data readable | Restore receipt, schema compatibility | Old credentials and tokens remain permitted |
| Dependencies intact | Key reference, evidence objects, policy reference | All old evidence still qualifies to grant recovery |
| One-time state safe | New generation or reconciled ledger | All other token types are automatically invalidated |
| Revocations applied | Checkpoints and receipts from authoritative sources | No changes exist outside the reconciled window |
| Outbox controlled | List of jobs held, canceled, or permitted to retry | External side effects never occurred |
| Verifiers enforce new state | Confirmation from relevant gates | Simply changing a version number in the database is enough |

The scope of each receipt must be identified. For example, a verifier enforcing a new recovery generation does not prove refresh tokens were revoked if refresh tokens use a different mechanism.

Account recovery approvals in the backup must be checked against current policy, current permissions, expiration, and case status. Audits must distinguish "retaining approval records for investigation" from "authorizing continued execution of approvals."

Audits must also record decisions not to open service: insufficient evidence, read-only historical lookup, opening a subset of tenants, or keeping token-issuing tasks blocked. These are valid recovery states and should not be forced into generic success or failure.

## 11. History gaps must be recorded as gaps

Suppose the database is restored to checkpoint C1, while the independent audit is only certain up to C2. If it is unknown whether events after C2 were durably recorded, it cannot be concluded that "no revocation changes occurred after C2."

Distinguish:

- **No events seen:** the current query returned no results.
- **Proven no missing events in a range:** appropriate checkpoints, sequences, and durability confirm that range is complete.

Audit RPO and log export latency must be evaluated alongside primary data RPO. If both lost the same window of sensitive decisions, reconciling from audits may be insufficient. In that case, invalidate old capabilities or restrict operations per policy instead of guessing.

Reports should explicitly record missing time windows or sequences, consulted sources, confidence level, and compensating actions. Requiring new account recovery verifications may be needed rather than continuing cases falling in an undetermined zone.

Never fabricate backdated events to patch history as if observed at that time. If supplemental evidence of a past action is found, write a reconciliation event at the current time, referencing the past action and citing the evidence source.

## 12. Alerting and detecting anomalous behavior

Audits are most useful when key signals reach accountable parties, rather than merely being stored for post-incident lookup.

Signals may include:

- Reading or decrypting multiple backups outside normal job patterns.
- Restoring into an environment or tenant that does not match approval.
- One person both proposing and approving using another account of the same principal.
- Changing retention, deletion permissions, or protection policies right before an incident.
- Repeated attempts to open traffic before security gate receipts exist.
- Increasing audit lag, stopped sources, or missing sequences.
- Using emergency access without task-closure evidence.

Each alert needs run, actor, and target details sufficient for investigation, without attaching secrets. A dashboard URL should not contain backup store access tokens or full sensitive parameters.

Manage the load of auditing itself. Uncontrolled logging of every denied attempt can be abused to fill storage or degrade service. Rate limiting and structured aggregation can be applied to appropriate flows, while preserving essential evidence and avoiding sampling away critical security decisions.

A pair of actors frequently working together does not automatically prove collusion. Alerts are investigation signals; conclusions require checking authority, context, evidence, and actual behavior.

## 13. Auditing workflow for a restore run

A workflow can be organized across three phases:

```mermaid
flowchart TD
    A[Before restore: confirm scope and authority] --> B[During restore: track state and evidence]
    B --> C[Reconcile tokens, revocations, audits, and tasks]
    C --> D{Ready to open operations?}
    D -->|Not yet| E[Keep isolated and record missing conditions]
    E --> C
    D -->|Ready| F[Record scoped opening decision]
    F --> G[After restore: reconcile impact and close temp access]
```

Before restore, reviewers confirm the backup and destination, actor authority, approval scope, plan version, and expected evidence sources. Identify which sources remain trustworthy if primary data is rolled back.

During restore, reconcile the state chain against actual receipts. Distinguish `DATA_LOADED`, `SECURITY_GATE_PASSED`, and `TRAFFIC_OPENED`; never use a single status for all three.

After restore, confirm operations opened within the right scope, held jobs were not replayed blindly, and temporary privileges were handled. If a step still needs reconciliation, the report must remain open with a clear accountable owner.

Findings should record object, evidence, impact, and remediation action. For example, "missing receipt from refresh service, keeping new session issuance blocked" is more useful than "token risk exists." Do not mark a run complete just because a report file was generated.

## 14. End-to-end example: valid copy but incomplete history

An operations team selects backup B to restore the recovery service. Manifest and checksums verify, decryption keys are accessible, and data loads cleanly. The audit explicitly records this as only `RESTORE_DATA_LOADED`.

During reconciliation, the independent audit source confirms several cases were revoked after B's checkpoint, while one window lacks complete evidence. The team does not conclude cases in that window may continue. They apply policy canceling old-generation recovery capabilities and hold cases requiring re-verification.

The independent control source issues a new generation. Relevant verifiers confirm enforcement. The old outbox is inspected so reset links are not resent. The refresh service is reconciled separately because it does not share the same generation mechanism as recovery tokens.

The reconciliation report retains receipt references and explicitly documents the missing history window and compensating actions. Only after service-opening conditions are met does an authorized principal approve opening traffic. The audit records that event for the exact run and plan version.

If notification workers are later discovered still holding old jobs, the system opens a new finding and handles the impact; never edit the earlier report as if that step never had an issue. History must reflect what was known at each point in time.

This example shows that an intact backup does not mean all security state inside it remains valid. Good auditing clarifies this distinction and binds operational release decisions to actual evidence.

## 15. Common mistakes

| Mistake | Consequence | Appropriate design approach |
| --- | --- | --- |
| Logging only `restore success` | Fails to distinguish loading data from safely opening service | Record state and evidence per gate |
| Actor recorded only as service account | Cannot identify initiator and approver | Preserve initiator, approver, executor, and delegation context |
| Audit stored in the same single rollback domain | Loses events needed for reconciliation | Maintain durable sources and checkpoints outside the failure domain |
| Checksum next to file treated as provenance proof | Someone with edit access can alter both | Protect manifests and independent verification mechanisms |
| Logging raw requests or exceptions | Exposes tokens, keys, or personal data | Use bounded schemas, reason codes, and references |
| Seeing no events treated as no actions occurred | Overlooks history gaps | Assess completeness and record uncertainty |
| Treating outbox as proof independent audit received it | Misjudges durability of history | Distinguish local commits from receiver receipts |
| Approvals not locked to scope | Changing backup or environment while reusing old signatures | Bind backup, target, scope, and plan version |
| Editing history to patch missing data | Destroys audit trustworthiness | Write new reconciliation entries with clear evidence sources |

Backup recovery audit must connect authority, backup copy, execution process, and current security state into an explainable chain. A valuable report must identify what was proven, where evidence is missing, and the enforcement gates ensuring past data never turns itself into new recovery privileges.
