# Audit trail (Audit trails for authentication activity)

> **Chapter:** Monitoring and auditing  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Building trustworthy audit trails for identity-related decisions and changes; recording actor, subject, action, target, outcome, timestamp, and provenance; ensuring completeness, integrity, traceability, and access control; supporting investigations, proving policy enforcement, and managing data under retention/privacy rules.

## Learning Objectives

After this lesson, learners can:

1. Explain audit trails and distinguish audit records from application logs, authentication events, metrics, traces, and event sourcing.
2. Identify authentication, administrative, and identity lifecycle actions requiring auditing.
3. Design records capturing actor, subject, action, target, result, reason, source, timestamp, and correlation.
4. Distinguish the initiator, approver, executing workload, and affected target.
5. Record state changes in enough detail for investigation without exposing passwords, tokens, OTPs, or private keys.
6. Ensure audit records originate from authoritative sources and remain consistent with business transactions.
7. Apply append-only storage, hash chains, signed checkpoints, WORM, and separation of duties.
8. Manage chain of custody, retention, legal hold, access controls, and evidence exports.
9. Design audit reviews, detections, forensic timelines, and incident response workflows.
10. Test completeness, integrity, ordering, privacy, resilience, and audit access paths.

## 1. What is an audit trail?

An **audit trail** is a collection of structured records, linked chronologically and by provenance, describing significant actions that occurred in a system. For authentication, an audit trail shows how identities were created, verified, linked, modified, used, or revoked; who or what component performed the action; what resulted; and which policy applied.

A useful audit trail must enable authorized personnel to answer:

- Who performed the action?
- What action occurred?
- Which object or account was affected?
- When did the action happen and from which component?
- Was the result success, failure, denied, or pending?
- Which authentication evidence and policy applied?
- Which preceding/following events belong to the same workflow?
- Were any records altered, deleted, or missing in storage?

### Example

An administrator removes an authenticator from a learner's account. The audit trail must reflect:

- Actor is the administrator authenticated via a privileged access workflow.
- Subject is the learner account.
- Action is remove authenticator.
- Target is the protected authenticator reference.
- Reason and approval reference per policy.
- Timestamp, source, tenant, and outcome.
- Related session or interaction reference.
- Applied policy version.

Merely logging “MFA removed” is insufficient for investigation if you cannot tell who performed it and which account was affected.

## 2. Distinguishing audit trails from logs, events, and event sourcing

These concepts may share infrastructure yet serve distinct purposes.

| Concept | Purpose | Characteristics |
| --- | --- | --- |
| **Audit trail** | Evidence of actions, decisions, and changes requiring accountability. | Has actor/target/result, provenance, integrity, and retention. |
| Authentication event | Describes a specific authentication occurrence. | Event schema, outcome, and context; can serve as input to audits. |
| Application log | Debugging and application operations. | Can be verbose, short-lived, and fluctuate across code releases. |
| Metric | Measures counts, rates, and trends. | Aggregated data, not evidence of individual actions. |
| Distributed trace | Tracks requests across services. | Timing and dependencies; traces may be sampled. |
| Event sourcing | Stores domain event streams to reconstruct application state. | Serves data modeling and state replay, not automatically audit evidence. |

Not every log is an audit trail. Debug logs may be rotated, sampled, or deleted operationally; event sourcing may record domain mutations without the actor, approval, or authentication source needed for auditing.

### One action can produce multiple records

For example, an admin updates an MFA policy:

- Application log records errors or request latency.
- Authentication event records policy change initiated/completed.
- Audit trail records actor, target, before/after summary, approval, result, and policy version.
- Metric increments a policy-change counter.
- Trace links the request across Admin API and Identity Service.

These records complement one another without replacing the audit record.

## 3. Audit scope across the identity lifecycle

An audit trail must cover actions capable of altering identities, authentication evidence, privileges, or session states.

~~~mermaid
flowchart TD
    A["Account created / linked"] --> B["Credential enrolled"]
    B --> C["Authentication decision"]
    C --> D["MFA / passkey / federation"]
    D --> E["Token and session issued"]
    E --> F["Privilege / policy change"]
    F --> G["Recovery / credential change"]
    G --> H["Logout / revoke / deprovision"]
    C --> I["Audit trail"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

### Action groups to consider

| Group | Actions to Audit |
| --- | --- |
| Account lifecycle | Create, activate, suspend, restore, deprovision, merge. |
| Identity linking | Link/unlink external identity, change primary identity. |
| Credentials | Password reset/change, passkey add/remove, certificate issue/revoke. |
| Authentication | Login success/failure, step-up, MFA approve/deny, federation callback. |
| Session/token | Session create/rotate/revoke, token grant/revoke, refresh-token reuse. |
| Recovery | Recovery request, verification, completion, recovery channel change. |
| Authorization | Role/group/tenant membership change, sensitive policy decisions. |
| Administration | Change issuer, signing key, MFA policy, trusted device, risk threshold. |
| Privileged access | Elevation, break-glass, impersonation, support access. |
| Service identity | Workload credential issue/rotation/revoke, client registration change. |
| Audit administration | Query/export/delete/retention change, integrity verification. |

It is not necessary to store every routine resource read in the same audit stream. Define scope based on risk, investigative needs, privacy, and retention obligations.

## 4. Principles of a trustworthy audit trail

A sound audit trail must satisfy multiple properties simultaneously:

1. **Attributable:** the actor and originating source can be identified.
2. **Accurate:** records reflect the true committed outcome and state.
3. **Complete:** in-scope actions are captured, and gaps can be detected.
4. **Chronological:** timestamps and ordering relations suffice to reconstruct timelines.
5. **Tamper-evident:** unauthorized edits or deletions can be detected.
6. **Confidential:** only authorized parties can read the data.
7. **Available:** records remain retrievable during investigations or audits.
8. **Traceable:** actions can be linked across accounts, sessions, requests, and services.
9. **Understandable:** vocabularies, schemas, and reason codes carry stable meanings.
10. **Proportionate:** retains only necessary data for an appropriate duration.

### Audits do not prove human intent on their own

A record with an actor identity proves the system attributed the action to an authenticated principal. It does not by itself prove the human intended it or was free of malware control. When needed, combine authentication assurance, approval workflows, device context, and independent evidence.

A signature from the audit service proves the record was issued by that service/key; it is not the signature of the human who clicked the button.

## 5. Structure of an audit record

Schemas should be stable enough for multiple services to record consistent semantics.

| Field | Meaning | Notes |
| --- | --- | --- |
| `audit_id` | Unique ID of the record. | Used for deduplication and evidence references. |
| `schema_version` | Structure version. | Manages compatibility. |
| `event_type` | Action that occurred. | Controlled vocabulary. |
| `occurred_at` | Action timestamp per source. | UTC, appropriate precision. |
| `recorded_at` | Timestamp when durably recorded. | Distinguished from `occurred_at`. |
| `actor` | Principal performing the action. | User, workload, client, or operator. |
| `subject` | Principal/account represented or affected. | May differ from actor. |
| `approver` | Approving person/entity if applicable. | Store approval reference. |
| `target` | Object acted upon. | Account, credential, session, policy. |
| `action` | Action and scope. | e.g., `credential.remove`. |
| `result` | Final outcome. | `success`, `denied`, `failed`, `pending`. |
| `reason_code` | Standardized reason. | Do not use raw exceptions. |
| `source` | Service, client, device, or network context. | Per privacy policy. |
| `tenant_ref` | Verified tenant. | Never trust self-asserted client values. |
| `correlation_id` | Links workflows. | Do not use tokens/cookies as IDs. |
| `causation_id` | Record/event that caused this action. | Useful for workflow chains. |
| `policy_version` | Applied policy. | Supports reconstructing decisions. |
| `change_summary` | Permitted summary of changes. | Redact sensitive values. |
| `evidence_refs` | References to related records/evidence. | Never embed secrets. |

### JSON example

~~~json
{
  "audit_id": "aud-01J8N3R2",
  "schema_version": 1,
  "event_type": "identity.authenticator.removed",
  "occurred_at": "2026-11-22T10:21:14.120Z",
  "recorded_at": "2026-11-22T10:21:14.128Z",
  "actor": {
    "type": "operator",
    "issuer": "https://staff-id.example.edu",
    "subject_ref": "operator-ref-31"
  },
  "subject": {
    "type": "user",
    "subject_ref": "learner-ref-82"
  },
  "target": {
    "type": "authenticator",
    "reference": "auth-ref-19"
  },
  "action": "remove",
  "result": "success",
  "reason_code": "verified_account_recovery",
  "tenant_ref": "tenant-ref-12",
  "correlation_id": "corr-6a20",
  "policy_version": "recovery-policy-8",
  "change_summary": {
    "attribute": "authenticator_status",
    "from": "active",
    "to": "revoked"
  }
}
~~~

This example uses placeholder references and contains no secrets. In real systems, `subject_ref` and target references must be protected by access controls and retention policies.

## 6. Actor, subject, approver, and producer

Audit records must distinguish these roles.

- **Actor:** the principal initiating or executing the action.
- **Subject:** the affected account or identity, or whom the actor represents.
- **Approver:** the principal approving per workflow.
- **Producer:** the service recording the entry.
- **Source:** the device, client, network, or upstream component.
- **Target:** the specific resource being modified.

### Example: helpdesk recovery

A helpdesk operator assists a learner with account recovery:

- Actor: operator.
- Subject: learner.
- Approver: supervisor if required by policy.
- Producer: identity administration service.
- Target: recovery method or authenticator.
- Source: admin console and managed workstation.

Never record the learner as the actor merely because the learner's account is being modified. That distorts accountability and hampers insider-threat investigations.

### Actors must not come from the request body

Never trust an `actor` or user ID sent by a browser. The actor must come from the verified session/token principal or verified workload identity. If a gateway forwards the actor, the backend must authenticate the gateway and ensure callers cannot spoof headers/context.

## 7. Action, target, and before/after changes

Records should clearly state the action and modified object.

### Action

Use verbs or action codes from a stable vocabulary:

- `create`
- `activate`
- `link`
- `unlink`
- `verify`
- `enroll`
- `remove`
- `rotate`
- `revoke`
- `suspend`
- `restore`
- `approve`
- `deny`
- `export`
- `change_policy`

### Target

Targets may include:

- User/account.
- Credential/authenticator.
- Session/token grant.
- External identity link.
- Tenant membership.
- Role/group.
- Federation issuer or signing key.
- Authentication policy.
- Workload/service principal.

### Before/after

For state mutations, record enough delta to investigate. Do not copy entire objects or sensitive records.

Examples:

- MFA required: `false` → `true`.
- Account state: `active` → `suspended`.
- Role: `learner` → `instructor`.
- Certificate state: `active` → `revoked`.

Never log old/new passwords, private keys, OTP seeds, recovery codes, or raw tokens. For sensitive fields, record only the attribute changed and a controlled reference.

## 8. Authoritative sources and provenance

Audit records must be emitted by the component that knows the actual outcome and has authority to record it.

| Action | Authoritative Source |
| --- | --- |
| Password verification | Authentication service after performing verification. |
| MFA approval | MFA verifier after checking the challenge. |
| Passkey registration | WebAuthn RP after verifying the ceremony. |
| OIDC login accepted | RP after validating callback and tokens. |
| Session revoked | Session service/store after committing revocation. |
| Token grant issued | Authorization Server after issuing the token. |
| Role changed | Authorization/identity administration service after commit. |
| DB secret accessed | Secret manager/provider audit. |
| Audit exported | Audit service after generating the export. |

### Requested and completed are two distinct events

An admin submitting an account suspension request does not mean the account has been suspended. Record separately:

1. `account.suspension.requested`
2. `account.suspension.approved`
3. `account.suspension.completed` or `account.suspension.failed`

This distinguishes intent, approval, and final state.

### Provenance

Producer identity, service version, environment, and request source must be verified. If producers are unauthenticated or have overly broad publish rights, attackers can inject forged records into the audit trail.

## 9. Recording audits consistently with transactions

Business state mutations and audit records must stay consistent. If an account is suspended without an audit record, investigations lack evidence. If an audit succeeds before a transaction rolls back, the record describes something that never occurred.

### Transactional outbox

Write the business mutation and the audit event inside the same database transaction; a publisher then forwards the event to the audit pipeline.

~~~mermaid
flowchart TD
    R["Admin action"] --> T["Database transaction"]
    T --> S["Update identity / credential state"]
    T --> O["Insert audit outbox record"]
    S --> C["Commit"]
    O --> C
    C --> P["Outbox publisher"]
    P --> Q["Durable audit queue"]
    Q --> A["Audit store"]
    A --> V["Integrity verification"]
~~~

### Rules

- If the business transaction rolls back, the `completed` audit record must also roll back.
- If commit succeeds but publishing fails, the outbox retains the record for retry.
- Publishers may send duplicates; consumers deduplicate by `audit_id`.
- Never mark published before broker acknowledgement.
- Emit metrics for backlog, retries, dead-letters, and delivery lag.
- `requested`/`denied` events can be recorded in a separate transaction when no state mutation occurs.

Never assume exactly-once delivery across database, broker, and audit store. At-least-once delivery paired with idempotent consumers is far more practical.

## 10. Append-only and tamper-evident storage

Audit trails must resist unauthorized modification or deletion. Append-only means new records are appended; existing records are never modified in place during normal operations.

### Storage controls

- Database roles writing audits have only `INSERT`, never `UPDATE`/`DELETE`.
- Retention administration privileges are separated from record writing privileges.
- Use immutable/WORM storage where required.
- Enable versioning and retention locks per policy.
- Encrypt at rest and protect encryption keys.
- Back up to an account/region with independent permissions.
- Audit every query, export, delete, and policy change action.
- Periodically test restores and integrity verification.

When erroneous data must be corrected, insert a new correction record referencing the old record and explaining why. Never silently overwrite history.

### Append-only does not mean undeletable

A database user without `DELETE` can still be bypassed by higher-level storage operators or administrators. Combine separation of duties, immutable retention, external checkpoints, and administrative monitoring.

## 11. Hash chains and signed checkpoints

A hash chain links each record to its predecessor to detect mid-chain tampering.

~~~text
H0 = trusted_initial_anchor
H1 = HASH(H0 || canonical_record_1)
H2 = HASH(H1 || canonical_record_2)
H3 = HASH(H2 || canonical_record_3)
...
~~~

If a record mid-chain is modified, subsequent hashes fail to match stored values.

### Canonicalization

Before hashing, define deterministic serialization:

- Field ordering.
- UTF-8 encoding.
- Timestamp normalization.
- Representation of null/number/string types.
- Escaping rules and Unicode normalization if needed.
- Canonicalization version.

If the same logical record serializes two ways, hashes will diverge despite identical logical contents.

### Signed checkpoints

You can sign the start/end hash of a batch using a signing key protected inside KMS/HSM, then store the checkpoint in an independent system or retention-locked archive.

### Limitations

Hash chains alone do not prove event completeness. If an attacker deletes records and controls enough permissions to recompute the entire chain from the anchor, the new chain will still validate. Combine external anchoring, separation of duties, immutable backups, and sequence/gap checks to strengthen tamper detection.

A checkpoint signature proves the holder of the signing key signed that digest; it does not prove the business facts are true if the original producer emitted false data.

## 12. Chain of custody and evidence preservation

When audit records serve investigations or legal proceedings, ensure evidence is not altered out of control.

### Steps

1. Define the scope and data sources.
2. Record who collected the data, when, and under what authorization.
3. Produce an export with an explicit format and manifest.
4. Compute hashes over exported files/batches.
5. Store originals in read-only/immutable storage.
6. Log every copy, transfer, access, and analysis.
7. Retain timezone, schema version, and documented mappings.
8. Record tools and versions used for parsing/verification.
9. Distinguish originals, redacted copies, and analytical derivatives.
10. Record recipients and the rationale for sharing.

Never modify originals directly to mask PII. Produce a redacted copy, preserve references, and audit creation of the copy.

### Evidence references

Tickets or incident reports should reference `audit_id`, time ranges, and export manifests. Never copy tokens, passwords, or raw assertions into tickets to “preserve evidence”.

## 13. Timestamps, ordering, and correlation

Audit timelines must handle clock skew and late-arriving events.

### Time

- Use UTC and timezone-aware timestamps.
- Record `occurred_at` and `recorded_at` separately.
- Synchronize clocks across services, databases, and collectors.
- Log clock skew when thresholds are exceeded.
- Never rely on timestamps alone to determine order across machines with skewed clocks.

### Ordering

Use sequence numbers scoped per account, session, or aggregate. If the system does not guarantee global ordering, document the exact ordering scope.

### Correlation

Use `correlation_id`/`interaction_id` to link:

- Login transaction.
- MFA challenge.
- OIDC/SAML callback.
- Session creation.
- Token issuance.
- Privileged actions.
- Recovery workflows.

Never use session cookies, access tokens, or authorization codes as correlation IDs. Use protected references or random identifiers conferring no access rights.

## 14. Audit pipeline and trust boundaries

Audit data traverses multiple components before reaching long-term storage.

~~~mermaid
flowchart LR
    S["Source service"] -->|"Authenticated publish"| B["Message broker"]
    B --> C["Collector / schema validation"]
    C --> N["Normalize / redact"]
    N --> A["Append-only audit store"]
    A --> H["Integrity checkpoint"]
    A --> Q["Authorized query service"]
    Q --> SIEM["SIEM / investigation"]
~~~

### Per-hop controls

- Producers authenticate via workload identity/mTLS.
- Broker ACLs restrict producers by topic and tenant.
- Collectors verify schemas, producers, and payload sizes.
- Normalization must never alter semantics or drop vital evidence.
- Audit stores separate append, query, export, and administration permissions.
- Integrity verifiers run independently of writers.
- SIEMs consume data with read-only access.
- Dead-letter queues are secured and have an operational triage process.

### Tenant isolation

Tenant context must come from trusted sources and be verified at ingestion. Never permit tenant A consumers or analysts to query tenant B records without approved cross-tenant authorization.

## 15. Privacy and data minimization

Audit trails need sufficient detail for investigations without becoming repositories for credentials or unbounded personal profiles.

### Do not record

- Passwords or password hashes unless strictly required for a specific audit purpose.
- OTPs, TOTP seeds, or recovery codes.
- Session cookies, access tokens, or refresh tokens.
- Authorization codes or PKCE verifiers.
- Private keys, client secrets, or DB passwords.
- Raw request bodies containing credentials.
- Full assertions/tokens when issuer, subject reference, and outcome suffice.

### Data requiring consideration

- Email, phone number, and username.
- IP address, geolocation, and device fingerprint.
- Role, group, and tenant membership.
- Authentication assurance and risk signals.
- Admin/operator identifiers.
- Profile before/after contents.

Record only data necessary for audit purposes. Use subject references, HMAC pseudonyms, or internal identifiers; unkeyed email hashes remain vulnerable to dictionary attacks.

### Redaction and access

- Redact at the source prior to emission.
- Enforce field allowlists.
- Run automated tests scanning events for secrets.
- Restrict query/export permissions.
- Audit every access to audit data.
- Share redacted exports when external distribution is required.
- Enforce explicit retention and deletion policies.

Pseudonymization is not anonymization if the organization can still link references back to users.

## 16. Retention, legal hold, and lifecycle

Retention depends on purpose, risk, contracts, and legal mandates. No single duration fits all event types.

### Tiers

- Hot: fast querying and near-real-time detection.
- Warm: periodic investigations and audits.
- Archive: long-term, infrequent access with integrity protections.
- Expired: past retention or disposed per valid request.

### Policies should define

- Which event families are retained.
- Retention duration and rationale.
- Who may read/export.
- How legal holds apply.
- Whether backups/replicas follow the same lifecycle.
- Secure deletion procedures upon expiry.
- Handling of personal data deletion/correction requests.
- Preserving integrity across archival or storage migrations.

Legal holds require an owner, scope, start/end dates, and an audit trail. Never use legal hold as an excuse to retain everything indefinitely.

## 17. Audit access permissions and auditing the audit

Audit trails contain sensitive data and evidence of internal activity. Read permissions must be strictly governed.

### Separation of roles

| Role | Suggested Permissions |
| --- | --- |
| Audit writer | Append records only; cannot modify/delete old records. |
| SOC analyst | Query events within investigative scope. |
| Auditor | Read-only within approved scope. |
| Export operator | Generate exports under approval and purpose. |
| Retention administrator | Manage lifecycle without altering business contents. |
| Storage administrator | Operate storage without casually reading contents where separable. |
| Integrity verifier | Independently verify hashes/signatures. |

### Auditing audit access

These actions must also be audited:

- Audit searches/queries.
- Exports/downloads.
- Changes to query scopes or retention.
- Granting analyst/auditor permissions.
- Rotating signing keys or altering integrity configs.
- Deletions under retention/legal hold.
- Break-glass accesses.

If audit readers can query everyone's data without leaving a trace, the audit system becomes a blind spot and an insider risk.

## 18. Reviews and detections based on the audit trail

Audit trails support both post-incident forensics and proactive detection.

### Actions requiring periodic review

- Admins altering MFA, password, or recovery policies.
- Adding/removing trusted issuers or signing keys.
- Granting special privileges or cross-tenant roles.
- Helpdesk authenticator resets.
- Account merges or identity links/unlinks.
- Break-glass and impersonation usage.
- Bulk exports of user/session/audit data.
- Changes to retention or audit configurations.
- Workload credential issuance/revocation.
- Audit queries/exports outside baseline.

### Detection patterns

| Pattern | Related Audit Evidence | Action |
| --- | --- | --- |
| MFA removed followed by new login | Authenticator removal, login, session created. | Review account takeover risk. |
| Recovery channel changed then password reset | Recovery method update, reset completed. | Step-up/revoke sessions per policy. |
| Privilege escalation | Role/grant change, approval, admin action. | Alert and verify approval. |
| Cross-tenant access | Actor, tenant, target resource, decision. | Deny and investigate mapping. |
| Break-glass use | Emergency access start/end, commands/actions. | Mandatory post-incident review. |
| Unusual audit export | Query/export actor, scope, volume. | Alert, suspend export if needed. |
| Revoked identity still active | Revoke record and downstream access event. | Locate propagation gap. |

Detections are signals requiring verification; never automatically conclude wrongdoing from a single event.

## 19. Forensic timelines and incident response

Audit trails enable timeline reconstruction and impact scoping during account takeovers, insider misuse, or credential compromises.

### Investigation workflow

1. Identify the alert/incident ID, account, tenant, and time range.
2. Collect audit records from IdP, RP, session, token, admin, and downstream services.
3. Verify producers, schemas, timestamps, and integrity.
4. Link actor, subject, target, correlation, and causation.
5. Reconstruct the timeline, flagging late or missing events.
6. Identify affected credentials, sessions, tokens, roles, and resources.
7. Preserve evidence and record chain of custody.
8. Contain: revoke sessions/tokens/grants, disable identities or workloads per policy.
9. Inspect read/modified/exported data and policy changes.
10. Recover and monitor post-containment behavior.
11. Document residual risk, decisions, and lessons learned.

### Do not extrapolate beyond evidence

An audit record proves the system recorded an action attributed to that identity and source at that timestamp. It does not prove who physically sat at the keyboard or their intent. Clearly distinguish what was directly observed, what is inferred, and what remains undetermined.

## 20. Java: audit record model

Use explicit types and field allowlists to prevent accidentally serializing entire requests or credential objects.

~~~java
import java.time.Instant;
import java.util.UUID;

public record AuditRecord(
        String auditId,
        int schemaVersion,
        String eventType,
        Instant occurredAt,
        Instant recordedAt,
        String actorRef,
        String subjectRef,
        String targetType,
        String targetRef,
        String action,
        String result,
        String reasonCode,
        String tenantRef,
        String correlationId,
        String policyVersion
) {
    public static AuditRecord sessionRevoked(
            String actorRef,
            String subjectRef,
            String sessionRef,
            String tenantRef,
            String correlationId
    ) {
        Instant now = Instant.now();

        return new AuditRecord(
                UUID.randomUUID().toString(),
                1,
                "authentication.session.revoked",
                now,
                now,
                actorRef,
                subjectRef,
                "session",
                sessionRef,
                "revoke",
                "success",
                "security_policy",
                tenantRef,
                correlationId,
                "session-policy-5"
        );
    }
}
~~~

This record is illustrative only. Production requires separating real `occurredAt` and `recordedAt`, validating `actor`/`subject` from trusted contexts, schema versioning, redaction, producer identity, and durable persistence. Never permit clients to supply `actorRef` or `result`.

## 21. Java/SQL: transactional outbox

Example PostgreSQL outbox table:

~~~sql
CREATE TABLE audit_outbox (
    audit_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(200) NOT NULL,
    schema_version INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX audit_outbox_pending_idx
    ON audit_outbox (created_at)
    WHERE published_at IS NULL;
~~~

This table acts as a temporary publishing queue; the final audit store needs its own append-only and integrity policies. Payloads must be constructed from allowlisted fields, never serialized HTTP requests.

~~~java
@Transactional
public void revokeAuthenticator(
        String subjectRef,
        String authenticatorRef,
        TrustedActor actor,
        String correlationId
) {
    authenticatorRepository.revoke(
            subjectRef,
            authenticatorRef
    );

    AuditRecord record = auditFactory.authenticatorRevoked(
            actor.subjectRef(),
            subjectRef,
            authenticatorRef,
            actor.tenantRef(),
            correlationId
    );

    auditOutboxRepository.insert(record);
}
~~~

The example uses repository abstractions for illustration. Credential state updates and outbox inserts must reside in the same transaction. The publisher dispatches records post-commit; consumers deduplicate by `audit_id`.

## 22. Failure modes and resilience

Audit systems can fail as well. Classify action criticality and define behavior when the audit store is unavailable.

### Failure cases

- Database transaction commits, then the publisher stops.
- Broker receives the message, but the acknowledgement is lost.
- Audit store is full or unwritable.
- New schema version unsupported by consumers.
- Signing key/checkpoint service unavailable.
- Collector receives events late or out of order.
- Storage replication lag.
- Integrity verification detects a gap.
- Clock synchronization fails.
- Audit export times out mid-flight.

### Policies

- Audit-critical state changes should use an outbox or durable local queue.
- Never report an action completed if state has not committed.
- Retries with backoff and bounds; dead-letter queues with owners.
- Consumers idempotent by `audit_id`.
- Alerts for backlogs, gaps, drops, and integrity failures.
- Privileged actions may fail closed or wait for durable audit per policy.
- Metrics/debug telemetry may degrade independently without breaking logins.
- Maintain backups/restores and reconciliation.

Never silently discard critical audit records to preserve availability without detection or alerting.

## 23. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Recording only “success/failure” | Unknown actor, target, or policy. | Schema with actor/action/target/result. |
| Using debug logs for auditing | Logs get rotated, sampled, or edited. | Dedicated audit store and retention. |
| Writing after returning success | Records lost if process crashes. | Transactional outbox/durable writes. |
| Writing before commit | Audit describes changes that rolled back. | Commit state and outbox in one transaction. |
| Client-supplied actor | Perpetrators can spoof identities. | Trusted principal from session/token/workload. |
| Storing raw tokens/passwords | Audit leaks cause credential compromise. | Allowlists, redaction, and references. |
| Same admin writes and deletes audits | Can cover up malicious actions. | Separation of duties, WORM, external checkpoints. |
| Hash chain without external anchor | Attackers can recompute the chain. | Signed checkpoints and independent anchors. |
| Missing event IDs | Duplicates hard to identify. | Unique IDs and idempotent consumers. |
| Relying solely on timestamps | Clock skew distorts timelines. | `occurred_at`, `recorded_at`, sequences, correlation. |
| Not auditing reads/exports | Insiders access data untracked. | Audit queries/exports/permission changes. |
| Indefinite retention | Increases privacy risk and costs. | Purpose-bound and legal retention policies. |
| Overly detailed before/after diffs | Exposes PII/secrets in history. | Change summaries and data minimization. |
| Not checking completeness | Event gaps go undetected. | Sequence/gap monitoring and reconciliation. |
| Merging actor with subject | Misattributes accountability. | Model distinct roles. |
| Unversioned schemas | Consumers misparse new records. | Schema versioning and contract tests. |

## 24. Practical example: Learning Platform

The Learning Platform runs a school IdP, Learning Portal, Session Service, Enrollment API, Staff Console, and Audit Pipeline.

### Admin resetting an authenticator

1. A staff operator signs in via IdP and MFA.
2. Staff Console submits a request to reset a learner's authenticator.
3. Identity Administration verifies role, tenant, approval, and reason.
4. The service revokes the authenticator and commits state.
5. The transactional outbox inserts the audit record in the same transaction.
6. The publisher sends the record to the Audit Pipeline.
7. The Audit Store persists it append-only and updates the integrity checkpoint.
8. SOC can query by actor, subject, tenant, and correlation ID.

### Investigating account takeover

A learner reports unauthorized access. Investigators find:

- Login failures from multiple sources.
- Login success following an MFA approval.
- A new passkey added.
- A new session created.
- Recovery email changed.
- Subsequent data export.

The audit trail links these actions via subject, session reference, and interaction ID. The team verifies the enrollment event's actor/source, revokes sessions and authenticators per policy, and assesses exported data.

### Unusual audit export

An analyst downloads a large batch of audit records outside any active incident scope. The system logs the audit query/export, fires a volume alert, and requires additional approval. Audit read access is audited just like identity administration.

## 25. Testing the audit trail

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Login success | Log in with valid test fixtures. | Record includes actor, subject, method, outcome, and correlation. |
| Login failure | Use invalid test credentials. | Failure record emitted without password. |
| MFA change | Add/remove an authenticator. | Actor, subject, target, and outcome accurate. |
| Recovery admin | Operator resets a recovery method. | Operator is actor, user is subject; approval referenced. |
| Role change | Alter role/tenant membership. | Before/after summary, actor, and policy version logged. |
| Failed transaction | Roll back an identity change. | No bogus `completed` audit record created. |
| Outbox retry | Disconnect broker post-commit. | Outbox retains record and publisher retries. |
| Duplicate publish | Publish same `audit_id` twice. | Consumer deduplicates or handles idempotently. |
| Ordering | Deliver an out-of-order late record. | Timeline uses sequence/correlation; does not overwrite newer state. |
| Actor spoofing | Send forged `actorRef` in request body. | Audit takes actor from trusted principal. |
| Producer spoofing | Publish from unauthorized workload. | Broker/collector rejects. |
| Tenant spoofing | Send tenant differing from trusted context. | Record never tagged with forged tenant; request denied as needed. |
| Secret scan | Scan payloads, logs, and outbox. | No passwords, OTPs, tokens, cookies, or private keys. |
| PII review | Inspect email/IP/device fields. | Only required fields stored with protections. |
| Tamper test | Alter a record in test store. | Integrity verifier flags mismatch. |
| Deletion attempt | Writer role attempts `UPDATE`/`DELETE`. | DB/storage denies. |
| Admin separation | Storage admin attempts to alter audit content. | Lacks permissions or detected via independent controls. |
| Checkpoint verification | Modify batch after signing checkpoint. | Signature/hash verification fails. |
| Missing record | Drop one sequence entry in test stream. | Gap monitoring alerts. |
| Export audit | Analyst exports within granted scope. | Export audited; manifest/hash generated. |
| Unauthorized query | Tenant analyst queries another tenant. | Access denied and audit event emitted. |
| Retention expiry | Execute policy on expired fixtures. | Data processed per policy; legal holds honored. |
| Legal hold | Place hold on test fixture. | Record retained while hold is active. |
| Clock skew | Simulate clock drift. | `occurred_at`/`recorded_at` separated and skew alerted. |
| Storage outage | Make audit store unavailable. | Outbox/durable queue holds records; sensitive actions obey fail policy. |
| Incident timeline | Generate test login, MFA, session, and recovery chain. | Timeline reconstructible via correlation and evidence refs. |
| Audit-of-audit | Query/export/change retention. | Audit access actions themselves are logged. |

## 26. Implementation checklist

- [ ] Identity/authentication actions requiring audits are defined.
- [ ] Audit records carry schema version, ID, actor, subject, action, target, and result.
- [ ] Actor, subject, approver, producer, and source are distinguished.
- [ ] Actor/tenant derive from trusted context, never self-reported payloads.
- [ ] Records originate from authoritative services after outcomes are known.
- [ ] State mutations and audit outbox entries are transactionally consistent.
- [ ] Delivery retries, duplicates, late events, and dead-letters are handled.
- [ ] Audit store is append-only; corrections create new records.
- [ ] Hashes/signatures/checkpoints are protected with independent permissions and keys.
- [ ] Periodic gap/completeness and integrity checks are in place.
- [ ] Chain of custody is logged when exporting evidence.
- [ ] Passwords, OTPs, tokens, cookies, recovery codes, and private keys are never logged.
- [ ] PII is minimized, pseudonymized, and covered by retention policies.
- [ ] Queries/exports/deletes/retention changes are all audited.
- [ ] Writer, analyst, auditor, export, and storage admin roles are separated.
- [ ] Tenant isolation is enforced at ingestion, query, and export.
- [ ] UTC timestamps, `occurred_at`/`recorded_at`, and correlation are standardized.
- [ ] Alerts exist for privilege changes, recovery, break-glass, and audit tampering.
- [ ] Runbooks exist for account takeover, insider misuse, and credential compromise.
- [ ] Tests cover transaction rollbacks, duplicates, out-of-order events, tampering, outages, and legal holds.
- [ ] Backups, restores, retention reviews, and an audit system owner are established.

## 27. Self-check

**Question 1.** How does an audit trail differ from application logs?

**Answer:** An audit trail is structured evidence of actor, action, target, and result with explicit provenance, integrity, and retention. Application logs mainly serve debugging/operations and do not inherently meet those requirements.

**Question 2.** Why must actor and subject be distinguished?

**Answer:** The actor executes the action; the subject is the account affected or represented. Confusing the two misattributes accountability and corrupts timelines.

**Question 3.** When an admin submits an account suspension request, should an audit `success` record be written immediately?

**Answer:** No. Distinguish `requested`, `approved`, and `completed`; record `completed` only after the state change has actually committed.

**Question 4.** What problem does the transactional outbox solve?

**Answer:** It writes state changes and audit events in the same transaction, then a publisher retries delivery, reducing the risk of committed mutations losing their audit records.

**Question 5.** Why should audit writers lack permissions to modify or delete old records?

**Answer:** If writers can alter history, bugs or insiders can cover up actions. Append-only storage and separation of duties improve tamper detection.

**Question 6.** Does a hash chain guarantee the audit trail is complete?

**Answer:** No. Hash chains detect tampering within existing sequences; sequence/gap monitoring, external anchors, and independent backups are needed to detect missing records or chain recomputation.

**Question 7.** What does a checkpoint signature prove?

**Answer:** It proves the digest was signed by the corresponding key. It does not prove human actor intent or that the source data was truthful.

**Question 8.** Why must reading and exporting audit data be audited?

**Answer:** Audit trails contain sensitive data; unauthorized queries/exports may represent insider misuse or data exfiltration and must be traceable.

**Question 9.** Should raw access tokens be stored to simplify investigations?

**Answer:** No. Tokens are bearer credentials. Storing them creates a new access vector for anyone reading logs; use protected references and minimal metadata.

**Question 10.** Can an audit record prove who physically sat at the device?

**Answer:** Not by itself. Records tie actions to authenticated principals and sources; malware, shared devices, or session theft can mean the actual operator differs from the account owner.

## Key Takeaways

**Audit trails** provide structured evidence of who did what, to which object, when, from what source, and with what outcome. Reliable records require clear actor/subject/approver roles, provenance from authoritative services, stable timestamps/correlation, and transactional consistency with business mutations.

Append-only storage, separation of duties, hash chains, signed checkpoints, and chain of custody help detect or control evidence tampering; combine them with external anchors, backups, and completeness checks. Protect privacy via data minimization, redaction, retention, and auditing queries/exports. **An audit trail is valuable only when records accurately reflect actions, provenance is verifiable, actions are traceable, and it never becomes a credential repository.**
