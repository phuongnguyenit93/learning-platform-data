# Evidence retention policy

## 1. Why does recovery need a dedicated retention policy?

An account recovery request can start from a forgotten password, a lost phone containing MFA, a lost passkey, or no remaining authentication device. After processing, the system must be able to explain: which request arrived, which checks ran, who approved exceptions, which authenticator was replaced, and how old sessions were handled.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an **evidence retention policy** is the set of rules governing the creation, retention, use, protection, and disposal of evidence for those decisions. The policy must serve both scenarios: proving a legitimate recovery and investigating an account takeover via recovery.

For example, a user reports: "I never requested MFA removal yesterday". A log line `recovery_success=true` does not explain what happened. Conversely, retaining full request bodies, ID document images, OTPs, and reset links in an expiration-free store creates a new attack target.

This lesson aims at the ability to design a record sufficient to reconstruct decisions while limiting data and retention periods according to defined purposes.

### 1.1. Four concepts to distinguish

| Concept | Question answered | Example in recovery |
|---|---|---|
| Validity period | After what time can the data no longer be used to perform an action? | Reset token expires after a short window |
| Operational retention | How long does the system need to keep working state? | Used challenge kept short-term to handle retries |
| Evidence retention | What data must be kept to explain or investigate decisions? | Token consumption event, policy version |
| Special preservation (hold) | Which records must be paused from deletion for a specific basis? | Records related to an active dispute under preservation |

An expired token does not mean all evidence must vanish immediately. Conversely, keeping an event in an audit record does not allow the token to remain valid.

### 1.2. Learning objectives

After this lesson, the learner should be able to:

- Classify recovery evidence and separate it from authentication secrets.
- Define clock start triggers, durations, bases, and responsible owners.
- Design scoped legal holds with access restrictions and release workflows.
- Implement data lifecycles across databases, object storage, logs, replicas, and providers.
- Prove both that the right evidence was retained and that the right scope was deleted.

## 2. Foundations for building the policy

There is no single number suitable for all recovery evidence. Service scope, jurisdictions, applicable obligations, processing purposes, and risks must be determined before choosing durations.

According to the "Records Retention Policy" section of NIST SP 800-63B-4, verifiers must comply with applicable retention requirements; when choosing to retain records beyond mandatory requirements, privacy and security risks must be assessed to determine duration and notify subscribers of the policy. This document does not set a universal retention period for all recovery records. [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#records-retention-policy)

If GDPR applies, Article 5 relates to purpose limitation, minimization, and storage limitation; Article 13(2)(a) addresses information on retention periods or criteria to determine them. Article 17 covers the right to erasure and exceptions, including legal claims under the conditions of the article. An internal "legal hold" label must not be treated as an automatic exception. [GDPR — Articles 5, 13, and 17](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng)

To translate those principles into technical design, an organization should maintain an obligation catalog:

| Component | Content to record |
|---|---|
| Scope | User groups, markets, service types, and data |
| Obligation source | Statutes, contractual clauses, or substantiated internal decisions |
| Purpose | Fraud investigation, dispute handling, control demonstration |
| Evidence classes | Actual record classes within scope |
| Time conditions | Start trigger, minimum duration, or limits to comply with |
| Confirming owner | Legal, privacy, security roles, and data owner |
| Review record | Review date, applicable version, and approved changes |

Intervals such as 14, 30, 90, or 180 days appearing below are **assumptions for an educational example system**, not durations mandated by law, NIST, or OWASP. When implementing, replace them with an assessed policy for the specific service.

## 3. Classify evidence before deciding durations

### 3.1. Typical data catalog

| Data type | Evidentiary value | Handling in the example design |
|---|---|---|
| Recovery initiation request | Timestamp, flow, and requested account scope | Keep transaction ID, flow type, and timestamp; limit direct identifiers |
| Challenge outcome | Which checks ran and which outcomes the system accepted | Keep outcome code, method, and check version |
| Risk engine decision | Why the request was allowed, delayed, or denied | Keep reason code, policy/model version, and minimal features needed for explanation |
| Support approval | Who authorized an exception and under which workflow | Keep internal actor, role, structured reason, and approval evidence |
| Authenticator change | Which MFA/passkey was removed or re-enrolled | Keep appropriate internal references; avoid copying key material |
| Session revocation | Which scopes were revoked and whether it completed | Keep request, result, counts, or generation; do not keep bearer tokens |
| Security notification | What the system requested to send and what status the provider reported | Keep template version, channel, and status; do not keep reset URLs |
| Raw verification artifact | Content used in an enhanced verification step | If genuinely needed, store separately with tighter periods and permissions |
| Evidence access history | Who viewed, exported, or changed hold permissions | Keep as a separate record class with its own policy |
| Disposal receipt | Which copies were processed, when, and with what outcome | Keep minimal metadata to prove the operation, without re-copying payload |

Not every recovery system needs ID documents or biometrics. Losing a password or MFA does not automatically create a need to collect government IDs. A retention policy must not turn a low-data verification option into a default document-collection workflow.

### 3.2. Data excluded from routine evidence records

An evidence schema should actively exclude:

- Old or new passwords, OTPs, recovery codes, and MFA secret keys.
- Reset tokens, full magic links, cookies, and access/refresh tokens.
- Unfiltered request/response bodies from recovery endpoints.
- Document images, verification videos, or biometric templates in logs, traces, and support tickets.
- Unbounded or unescaped user-supplied input containing control characters.

OWASP recommends excluding or appropriately protecting secrets and sensitive data in logs, restricting access, and monitoring log usage. This lesson applies that principle via an explicit per-field allowlist schema instead of serializing entire HTTP objects. [OWASP Logging Cheat Sheet — Data to exclude and Protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

If correlation of token usage is needed, generate a random `challengeId` without authentication capability. The operational store holds the verifier needed for token checking during its short lifecycle; the audit store records only events tied to `challengeId`. Do not place raw tokens into audit logs for "easier lookup".

### 3.3. Raw artifacts and outcome records can have different periods

Suppose a special verification workflow needs to collect documents via a provider. After the check, the service may need:

- Outcome `VERIFICATION_ACCEPTED`.
- Provider transaction reference.
- Applied workflow version.
- Timestamp and approver if an exception applied.

These fields may suffice to prove the check was performed, while the raw document is deleted earlier per the corresponding policy. However, do not assume a boolean outcome is always sufficient for every dispute. The required level of explainability and the ability to obtain evidence from the provider within valid deadlines must be assessed.

## 4. Designing an enforceable retention schedule

### 4.1. Each policy row must answer the full set of questions

A retention rule can be represented by the tuple:

```text
(recordClass, purpose, scope, trigger, duration,
 deletionDeadline, holdBehavior, policyVersion, owner)
```

Where:

- `recordClass`: evidence category, not an arbitrary table name.
- `purpose`: defined purpose, optionally with applicable basis.
- `scope`: relevant tenant, region, product, or user group.
- `trigger`: event starting the clock.
- `duration`: normal retention window.
- `deletionDeadline`: target time or maximum lag to complete expiration processing.
- `holdBehavior`: how preservation decisions are received and checked.
- `policyVersion`: version used to explain computed schedules.
- `owner`: role accountable and approving exceptions.

A database TTL alone solves only a small part of this tuple.

### 4.2. Choose triggers matching record nature

| Record type | Suitable trigger that may be used | Common mistake |
|---|---|---|
| Standalone failed check event | `eventOccurredAt` | Calculating from when the dashboard was opened |
| Recovery case with manual handling | `caseClosedAt` | Calculating from creation time and deleting while the case is still open |
| Raw artifact for verification | Policy-defined completion or termination of verification step | Resetting the timer every time staff view it |
| Approval decision | Clearly defined decision time or case closure time | Updating `updatedAt` causing indefinite extension |
| Investigation export | Export creation or export-purpose closure time | Forgetting that exports are copies with lifecycles too |
| Disposal receipt | Deletion job completion time | Keeping receipts forever without a policy |

If `caseClosedAt` is chosen, there must be a process to close abandoned requests, an age limit for open cases, and alerting. "Not yet closed" must not become a way to retain data indefinitely.

Client-sent timestamps should not be the sole source for determining expiration. The system needs server-recorded ingestion time, event time if trustworthy, and skew info when sources lag. Late-arriving data does not automatically receive a full extra retention cycle if policy measures from occurrence time.

### 4.3. Illustrative retention schedule table

Assuming a service has evaluated the purposes below and has no other overriding requirements:

| Record class | Purpose | Clock trigger | Illustrative retention |
|---|---|---|---|
| `RECOVERY_CHALLENGE_EVENT` | Recent retry and abuse lookup | Event occurrence | 30 days |
| `RECOVERY_DECISION` | Decision explanation and dispute handling | Case closure | 180 days |
| `RAW_VERIFICATION_ARTIFACT` | Support special verification step | End of verification | 14 days |
| `SECURITY_NOTIFICATION_EVENT` | Notification reconciliation | Event occurrence | 90 days |
| `EVIDENCE_EXPORT` | Fulfill an approved investigation request | Export time | 7 days, unless within approved hold scope |
| `DISPOSAL_RECEIPT` | Prove policy enforcement | Disposal completion | 180 days with minimal payload |

This table is a design example. Do not adopt numbers merely because they look common. Rejected attempts, nonexistent accounts, and abused requests also need explicit rules; not only successful recoveries have retention limits.

### 4.4. Computing deadlines and resolving conflicts

For a simple rule:

```text
normalDeleteAfter = triggerAt + approvedDuration
```

If minimum retention periods or mandatory deletion deadlines exist, the system must verify the feasibility of confirmed constraints. Do not collapse all obligations into a `max()` function and consider it solved.

For instance, one requirement asks to keep for 180 days, while another requires removing the same data after 30 days. Check whether both truly refer to the same field, purpose, subject, and region. It may be possible to separate raw payloads from minimized decision records; or an authorized role may need to resolve the conflict. The retention engine does not interpret laws on its own.

When a policy changes, the new version must specify how existing records are handled. Do not silently extend all old data. Shortening retention requires a migration pass that checks holds, runs a dry run, and verifies outcomes—not merely altering a production table's TTL.

## 5. Evidence data model

### 5.1. An illustrative record

The JSON example below uses synthetic values only:

```json
{
  "evidenceId": "ev_demo_841",
  "schemaVersion": 1,
  "tenantId": "tenant_demo",
  "subjectRef": "subj_random_275",
  "recoveryCaseId": "rc_demo_542",
  "recordClass": "RECOVERY_DECISION",
  "purposeCode": "RECOVERY_DISPUTE_REVIEW",
  "eventType": "RECOVERY_APPROVED",
  "occurredAt": "2026-11-24T02:10:00Z",
  "receivedAt": "2026-11-24T02:10:01Z",
  "caseClosedAt": "2026-11-24T02:20:00Z",
  "decision": {
    "outcome": "APPROVED",
    "reasonCodes": ["REGISTERED_CHANNEL_CONFIRMED"],
    "recoveryPolicyVersion": "recovery-policy-v7",
    "verifierVersion": "channel-verifier-v3"
  },
  "retentionPolicyVersion": "retention-demo-v2",
  "deleteAfter": "2027-05-23T02:20:00Z",
  "dispositionState": "ACTIVE",
  "revision": 1
}
```

`subjectRef` is a separately managed pseudonymous reference, not a directly hashed email. A mapping may be needed to handle legitimate data subject requests or authorized investigations. As long as it remains linkable, pseudonymous data still requires protection; replacing a name with an ID does not automatically make records anonymous.

If HMAC is used to generate correlation keys, there must be a defined purpose, tenant scope, key management, and retention for the correlation data itself. Unkeyed hashes of emails can be probed against predictable email lists.

### 5.2. Separate immutable events from orchestration metadata

Distinguish between:

- **Event content**: describes what happened, recorded in a tamper-evident manner.
- **Lifecycle metadata**: disposal state, schedule version, hold references, per-copy processing progress.
- **Metadata change log**: who changed a schedule, under which approval, before and after values.

If `deleteAfter` is updated without an audit trail, the organization cannot explain why records of the same type have different deadlines. Packing all metadata into long-term immutable locked objects makes deletion orchestration and handling legitimate updates harder.

### 5.3. Separating storage zones

An illustrative architecture:

```mermaid
flowchart LR
    R[Recovery service] --> S[Schema allowlist and secret filtering]
    S --> E[Decision event store]
    R --> A[Short-lived raw artifact store]
    E --> I[Access-controlled lookup index]
    E --> D[Retention orchestrator]
    A --> D
    H[Hold decision ledger] --> D
    D --> C[Per-copy disposal receipts]
```

The raw artifact store should not share read permissions with operational dashboards. Support agents may need to see "verified via registered channel" without viewing raw documents or authentication session details.

## 6. Protecting the evidentiary value of records

Useful evidence must accurately reflect observation limits. An "email delivered" webhook only proves the status reported by the provider, not that the rightful user read the email. Similarly, passing a challenge only proves that check passed; it does not prove the actor is the rightful owner in every scenario.

### 6.1. Record enough context to reconstruct decisions

For a sensitive recovery, a timeline may include:

1. Initiation request, recovery type, and transaction ID.
2. Required checks, methods, and outcome codes.
3. Policy version, delay decisions, or step-up verification.
4. Exception approval if any, actor, and approver.
5. Accepted password, MFA, or passkey change.
6. Session revocation request and actual outcome.
7. Security notification and observed status.
8. Case closure, applied retention policy, and disposal schedule.

Do not infer step 6 completed merely because step 5 succeeded. If revocation runs asynchronously, evidence must show both the request and the outcome or missing status.

### 6.2. Integrity, provenance, and time

Write permissions, append-only logs, checksums, batch signatures, trusted timestamps, and export manifests can be combined. Each mechanism solves a different problem.

A standalone hash does not prove provenance: someone who can alter both the file and the hash can still forge it. Hash chains can help detect reordering or content edits, but require checkpoints protected independently to detect chain rewrites or truncation.

Records should include `sourceSystem`, schema version, and ingestion time. Clock synchronization helps compare timelines; when skew occurs, record confidence levels instead of forcing an artificial ordering.

If choosing WORM or object lock, verify lock durations and object scopes beforehand. An unshortenable lock can hinder enforcing approved deletion deadlines. Do not place raw artifacts and minimal events with different retention periods into the same long-term locked object.

### 6.3. Access and chain of custody

Each view or export of records must bind to requester, tenant, purpose, and approved scope. Exports should produce a manifest listing evidence IDs, timestamp, exporter, filters, checksums, authorized destination, and export expiration.

This chain of custody helps explain where records traveled, though it does not replace assessing legal weight in a given context. Investigation exports must also have access control, transit protection, and a disposal schedule after the export purpose ends.

Do not grant access to view evidence simply because an account just completed recovery. An attacker who took over the account could use that access to inspect investigation details or erase traces. Requests to access, export, or delete evidence require appropriate verification and authorization workflows.

## 7. Legal hold: scoped preservation with an endpoint

**Legal hold** in this design is an authoritative decision requiring suspension of destruction for specified data to serve a particular matter. The system must receive the confirmed decision and scope; do not fabricate a legal basis from a boolean flag.

A hold needs at least:

| Field | Meaning |
|---|---|
| `holdId` | Preservation decision identifier |
| `matterRef` | Matter reference, without writing sensitive details into logs |
| `scope` | Relevant tenant, cases, data classes, and time ranges |
| `authorityRef` | Organizationally verified approval or basis |
| `activatedAt` | Timestamp when the hold takes effect |
| `custodian` | Role accountable for preservation |
| `reviewAt` | Date when review is required |
| `releasedAt` | End timestamp once validly released |
| `accessRestriction` | Who may use the data and for what purpose |

### 7.1. Hold affects deletion, not authentication privileges

Preserving records does not keep reset tokens, recovery codes, or sessions active. Secrets must still expire, be consumed, or be revoked per authentication flows.

Do not preserve an entire tenant's history if the decision concerns only one case. Do not use held records for product experiments or model training simply because the data still exists. Any further use must be evaluated against proper purpose and authority.

### 7.2. Multiple holds and release

A record may fall under multiple holds. Removing one hold must not clear remaining holds. When the final hold is released, recompute eligibility according to the approved normal schedule.

If the normal deadline has already passed, the record becomes eligible for processing immediately per workflow—do not add another 180 days from release date by default. If the organization genuinely needs a post-matter grace period, that must be an explicit, versioned, justified rule, not implicit code behavior.

Holds past their review date require alerts and an owner to act. Do not auto-release simply because the custodian left the company or `reviewAt` passed.

### 7.3. Preventing races between hold and deletion

A sequence of "read `hold=false`, then delete" can lose evidence if a hold activates in between. The design must have a clear decision point:

- Receiving holds and granting deletion authority must be serialized over the same data scope.
- Deletion jobs acquire a short-lived versioned lease or execution authorization.
- An effective confirmed hold must block uncommitted deletion grants and manage in-flight jobs.
- If deletion committed before the hold arrived, the system must accurately report remaining data; do not report successful preservation for data that no longer exists.

When multiple physical stores do not share a single transaction, the orchestrator needs durable state and defined precedence rules. Re-checking is helpful, but cannot replace a proper concurrency protocol.

## 8. Deletion lifecycle must cover all copies

A `DELETE` statement on the primary table is insufficient if the same evidence remains in indexes, object versions, error logs, support tickets, exports, or provider stores.

### 8.1. States to distinguish

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ELIGIBLE: Normal deadline reached
    ACTIVE --> HELD: Hold active
    ELIGIBLE --> HELD: Hold active before deletion commit
    HELD --> ACTIVE: Released and before deadline
    HELD --> ELIGIBLE: Released and past deadline
    ELIGIBLE --> PURGING: Valid deletion lease granted
    PURGING --> PARTIAL: One target not yet verified
    PARTIAL --> PURGING: Retry same job
    PURGING --> DISPOSED: Scope completion evidence sufficient
    DISPOSED --> [*]
```

This is a conceptual model. Real implementations also need error states, lease expiration, and hold handling during multi-target jobs. Do not mark `DISPOSED` merely upon sending a deletion request or receiving HTTP 202.

### 8.2. Processing workflow for an expired record

A deletion job can follow this sequence:

1. Select candidates by `deleteAfter`, data class, and tenant scope.
2. Check policy version, case state, holds, and related processing restrictions.
3. Acquire concurrency-controlled execution authority from the orchestrator.
4. Block normal access to data undergoing removal.
5. Process copies in the manifest: database, object storage, index, cache, managed exports, and providers.
6. Record per-target outcomes; retry failed targets under the same `jobId`.
7. Verify completion criteria; issue a minimal receipt.
8. Update final state and close the job.

Step 4 restricts access during transition; it does not itself prove physical removal. Step 7 must use criteria suited to each target, not solely the worker's internal state.

A worker crashing after deleting an object but before updating the database must be safely retryable. `NOT_FOUND` may be accepted as absent at a target if querying the exact object, exact tenant, with valid permissions; auth errors or timeouts must not be treated as `NOT_FOUND`.

### 8.3. Reconciling every location where data can exist

| Storage location | What must be handled |
|---|---|
| Primary database and read replicas | Delete records, verify propagation, and restrict access while pending |
| Object storage | Inspect all versions, cross-region replicas, locked objects, and incomplete multipart uploads |
| Search indexes | Remove documents, snippets, and secondary lookup indexes |
| Caches | Invalidate entries and prevent stale sources from repopulating after deletion |
| Queues or dead-letter queues | Bound payloads, retention limits, and prevent replays from resurrecting deleted data |
| Logs, traces, error reports | Prevent sensitive data from entering at the source; enforce lifecycle on collected data |
| Support tickets | Manage attachments and staff-uploaded copies |
| Provider stores | Deletion requests, processing status, subprocessors within controlled scope |
| Exports, emails, or handoff files | Define authorized destinations and post-purpose disposal |
| Backups | Expiration schedules, access controls, and restore-time handling |

OWASP notes that disposal periods must include logs, debug logs, and related copies, extracts, and backups. Therefore, in this design the manifest tracks all targets rather than treating the primary table as the entirety of the data. [OWASP Logging Cheat Sheet — Disposal of logs](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs)

### 8.4. Deletion deadlines and job latency

If policy requires data to be removed no later than a given timestamp, the scheduler must run early enough to allow time for propagation, asynchronous providers, and retries. Do not add 24 hours past the deadline and treat that as the new retention period.

A system should measure at least two milestones:

```text
logicalInaccessibilityAt = time when serving data under normal permissions stops
verifiedDispositionAt   = time when defined disposal obligations are verified complete
```

These names represent distinct completion levels. If an isolated backup remains awaiting expiration, status and disclosures must reflect that reality.

## 9. Backup, restore, and conditional cryptographic erasure

### 9.1. Do not promise "deleted everywhere" while recovery copies remain

Some backup mechanisms do not allow modifying individual records while preserving backup integrity. Handling must be assessed against policy and applicable obligations; do not assume all backups are exempt from deletion requirements.

A design may include:

- Backups isolated from routine serving or analytics.
- Approved lifecycle limits, without auto-renewal outside recovery purposes.
- A managed minimal exclusion list to scrub data before reopening service after restore.
- Restore drills to verify removed data does not return to indexes, caches, or portals.
- Tracking backups that fall under holds and resolving conflicts prior to expiration.

The exclusion list is itself a data class. It needs a duration sufficient to cover the restore window and related replay lag, along with identifier minimization, access controls, and its own policy. A list keeping plaintext emails forever recreates the problem deletion tries to solve.

### 9.2. Illustrative restore workflow

```text
Restore into an isolated environment
    -> load active removal decisions and holds
    -> recompute which data has expired
    -> purge data slated for removal before serving
    -> rebuild indexes/caches from the filtered dataset
    -> verify access controls and outcomes
    -> only then allow live traffic
```

Do not use backups as a source to "recover evidence" outside authority and policy. A new hold request cannot bring back data that has already vanished from all copies.

### 9.3. Conditional cryptographic erasure

Key destruction can help eliminate ciphertext readability when key architecture and copy management meet requirements. To make that claim, one must know:

- Which data uses which keys, and whether keys are shared with records that still must be kept.
- Whether plaintext copies, content-bearing indexes, exports, or decrypted caches exist.
- Where key copies, wrapped keys, key backups, or key recovery mechanisms reside.
- Whether destruction status is completed or merely scheduled pending.
- Whether any hold applies to data under the same key.

If a key encrypts an entire tenant, destroying it to delete one case could destroy evidence still under preservation. If the key remains recoverable, do not record "cryptographically erased" merely because a destruction-scheduling API was called.

Encryption is an important protection layer, but decryptable ciphertext remains retained data in this model.

## 10. Java example: pre-orchestration eligibility evaluation

The following example uses Java 17+. It is a pure function illustrating a **preliminary decision**; it does not perform deletion and does not itself solve races with legal holds. Revoking access, issuing leases, and processing copies belong to a separate orchestrator.

```java
import java.time.Instant;
import java.util.Objects;

public final class EvidenceRetention {
    private EvidenceRetention() {
    }

    public enum HoldState {
        CLEAR,
        ACTIVE,
        UNKNOWN
    }

    public enum Action {
        RETAIN,
        RETAIN_UNDER_HOLD,
        REVIEW_REQUIRED,
        REQUEST_PURGE_LEASE
    }

    public record Snapshot(
            String tenantId,
            String evidenceId,
            Instant deleteAfter,
            String retentionPolicyVersion,
            long revision,
            HoldState holdState
    ) {
    }

    public record Evaluation(Action action, String reasonCode) {
    }

    public static Evaluation evaluate(
            Snapshot snapshot,
            String authorizedTenant,
            String approvedPolicyVersion,
            Instant now
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        Objects.requireNonNull(now, "now");

        if (authorizedTenant == null
                || !authorizedTenant.equals(snapshot.tenantId())) {
            throw new SecurityException("TENANT_SCOPE_MISMATCH");
        }

        if (snapshot.evidenceId() == null
                || snapshot.evidenceId().isBlank()
                || snapshot.deleteAfter() == null
                || snapshot.revision() < 0
                || approvedPolicyVersion == null
                || !approvedPolicyVersion.equals(
                        snapshot.retentionPolicyVersion())) {
            return new Evaluation(
                    Action.REVIEW_REQUIRED, "INVALID_RETENTION_METADATA");
        }

        if (snapshot.holdState() == null
                || snapshot.holdState() == HoldState.UNKNOWN) {
            return new Evaluation(
                    Action.REVIEW_REQUIRED, "HOLD_STATUS_UNAVAILABLE");
        }

        if (snapshot.holdState() == HoldState.ACTIVE) {
            return new Evaluation(
                    Action.RETAIN_UNDER_HOLD, "ACTIVE_HOLD");
        }

        if (now.isBefore(snapshot.deleteAfter())) {
            return new Evaluation(
                    Action.RETAIN, "WITHIN_RETENTION_WINDOW");
        }

        return new Evaluation(
                Action.REQUEST_PURGE_LEASE, "RETENTION_WINDOW_ENDED");
    }
}
```

Key points to read accurately:

- `now` is passed in so time boundaries can be clearly described and tested; do not rely on client clocks.
- The function treats `now == deleteAfter` as due, matching the "retain before this timestamp" convention.
- Missing metadata or unknown hold status leads to a review task, not automatic deletion.
- `REQUEST_PURGE_LEASE` is only a request to the orchestrator. The snapshot may already be stale immediately after the function returns.
- Policy version is compared against the approved rule for the corresponding record, not necessarily the newest system-wide version.

An operational system must have an SLO for handling `REVIEW_REQUIRED`, alerts, and an accountable owner. Choosing to temporarily hold on missing metadata prevents evidence loss, but does not permit indefinite retention or ignoring deletion deadlines.

### 10.1. Minimal orchestrator contract

The subsequent task may carry:

```text
tenantId
evidenceId
expectedRevision
retentionPolicyVersion
jobId
requestedAt
```

The orchestrator must confirm the snapshot remains valid, no hold blocks the operation, and the worker is authorized for that tenant. When granting execution authority, it must bind to a revision or fencing token so a stale worker cannot proceed after losing authority.

For object storage or external providers, access permissions must be narrow, object keys must come from a trusted manifest, and the hold protocol must span the actual deletion commit point. Simply putting an `if` before an API call does not eliminate races.

### 10.2. Idempotency and partial failures

Suppose a job deleted from the database and index, but the provider has not yet responded:

```text
jobId=purge_demo_41
database=VERIFIED_REMOVED
searchIndex=VERIFIED_REMOVED
provider=AWAITING_CONFIRMATION
overall=PARTIAL
```

Retries must resume the exact job and unfinished targets. They must not create extra exports "as backup", must not reopen blocked data, and must not log raw documents in error messages.

A job in `PARTIAL` state must be reviewed if it exceeds the allowed window. Success on early targets does not eliminate the obligation for remaining targets.

## 11. User rights, deletion requests, and retention notices

When receiving a data access or deletion request, the system must identify the exact data scope, authority, and processing basis. In account recovery, this is also an anti-takeover issue: someone who just regained access via a suspicious flow should not be able to immediately request deletion of all traces of that very flow without appropriate checks.

A technical workflow may include:

1. Verify the request via an appropriate channel and link it to a dedicated case record.
2. Identify relevant evidence classes and copies.
3. Apply decisions regarding deletion scope, processing restriction, or continued retention as evaluated by an authorized role.
4. Separate data eligible for deletion from data requiring retention under confirmed bases.
5. Orchestrate processing and return outcomes reflecting actual completion levels.
6. Retain minimal evidence that the request was handled, under a dedicated limit.

Do not treat every deletion request as grounds to bypass a hold. Neither treat every fraud suspicion as grounds to refuse deleting all data. The design must express decisions per data class and scope rather than a single "account deleted" flag.

User notices should explain in plain language:

- Which data categories are created in the recovery workflow.
- Purposes of use and how retention periods are determined.
- That external verification entities or providers may be involved.
- Channels for requests and mechanisms when valid grounds exist to continue retention.

There is no need to expose risk-scoring algorithms or internal paths in notices. However, notices should also not promise "immediate complete deletion" when the real architecture still involves backups, exports, or scope evaluation procedures.

## 12. Multi-tenant systems and external providers

### 12.1. Tenant is part of every operation

In a multi-tenant platform, `evidenceId` should not be the sole query predicate. Users or workers of tenant A must not view, export, place holds on, or delete records of tenant B.

Scope enforcement must exist across APIs, queries, object keys, leases, job queues, and manifests. A cron job with global admin privileges should be partitioned into explicitly scoped tasks to reduce the blast radius of a misconfiguration across all tenants.

Tenant-supplied configuration must stay within platform-approved bounds. Do not let a tenant set "0 days" to wipe evidence under mandatory retention, or "forever" for all raw documents without evaluation.

### 12.2. Provider receipts and reconciliation duties

A `delete_request_accepted` response only proves the provider received the command. Technical policy and contracts should distinguish acceptance, completion, and unrecoverability within the agreed scope.

It is necessary to know:

- Whether the provider retains raw payloads, verification results, or both.
- Whether secondary copies, backups, or subprocessors exist within the service scope.
- Completion timeframes and how to obtain outcome evidence.
- How holds are propagated and how inability to preserve is communicated.
- What happens when contracts end or providers change.

Keeping the provider transaction ID in the primary system helps reconciliation; that ID must not contain authentication secrets or become a public path to documents. Changing providers does not reset the retention clock of old records.

## 13. End-to-end scenario: dispute after MFA removal

Suppose the educational service has two illustrative rules:

- Raw verification documents: 14 days from verification completion.
- Recovery decision records: 180 days from case closure.

Timeline:

| Illustrative timestamp | Event | Impact on retention |
|---|---|---|
| 2026-11-24 | User reports lost MFA device; a special verification step completes | Raw documents have a normal deadline of 2026-12-08 at the corresponding time |
| 2026-11-24 | Recovery approved, authenticator changed, and case closed | Decision record has a 180-day limit, independent of raw document deadline |
| 2026-12-07 | Dispute arises; hold decision approved for the exact case | Blocks deletion of in-scope records; reconciles with provider as well |
| 2026-12-08 | Raw documents reach normal deadline | Retained under hold with restricted use; reason for skipping deletion logged |
| 2027-01-12 | Final hold validly released | Overdue raw documents become eligible for immediate workflow processing |
| After processing | One provider has not yet confirmed completion | Deletion record stays in partial state with an assigned tracker |

On 2027-01-12, do not restart a 14-day timer simply because the hold ended. The decision record is also not deleted alongside raw documents if its 180-day limit has not elapsed and no other valid request alters the decision.

If a dispute arises only after documents have been deleted on schedule everywhere, the system must clearly state the limits of remaining evidence. That is why the value of outcome summaries and decision reconstruction capability should be assessed upfront rather than extending all raw documents indefinitely.

When reviewing the incident, investigators need to connect the recovery decision to the MFA change, session revocation outcomes, and security notifications. Retaining evidence does not fix a recovery flow that lacked verification or session revocation; it only helps detect and explain that failure.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Same TTL for all data | Sensitive documents kept too long or decisions deleted too early | Classify and schedule by purpose |
| Using `updatedAt` as trigger | Every ticket view or edit extends expiration | Use defined business milestones |
| Deleting account while skipping recovery evidence | Actual state mismatches disclosures | Orchestrate by inventory, decide per data class |
| Legal hold is just a boolean | Unknown basis, scope, approver, and review date | Use versioned hold ledger with permissions and review schedule |
| Clearing final hold resets entire timer | Keeps data longer without an approved rule | Return to normal schedule or explicit post-hold rule |
| Logging tokens or reset links in audit | Evidence store becomes an account takeover source | Use correlation IDs without authentication capability |
| Provider returning 202 marks job done | Copies persist outside the primary system | Track status until appropriate outcome |
| Restoring backup and serving traffic immediately | Deleted data reappears | Filter and verify before serving |
| WORM lock too long for all payloads | Cannot enforce per-class deletion schedules | Design objects and lock durations per policy |
| Labeling mapped data "anonymized" | Misjudges linkability risks | Distinguish pseudonymous from true anonymous data |
| Hashing files without protecting hash source | Someone altering data can alter checksums too | Protect manifests, signing keys, and checkpoints |
| Job fails and skips to next cycle | Overdue lag grows with no accountable owner | Durable retries, SLOs, and lag-based alerts |

## 15. Design verification criteria

The following scenarios test an account recovery retention implementation. They are design requirements for the learner, not a claim that a specific system has passed testing.

| Scenario | Expected outcome |
|---|---|
| One time unit before `deleteAfter` | Deletion lease not yet granted under normal rules |
| Exactly at `deleteAfter`, no hold | Processing lease may be requested without bypassing concurrency checks |
| Hold confirmed before deletion commit | Deletion authorization blocked or revoked per protocol |
| Two holds apply, only one released | Record remains preserved |
| Final hold released past normal deadline | Record returns to processing queue without resetting duration |
| Hold ledger unreachable | Transitions to review-required; alerting and lag limits apply |
| Tenant A submits tenant B's ID | Cannot view, export, hold, or delete that record |
| Worker crashes between two targets | Retries same job and resumes only unfinished parts |
| Provider only acknowledges receipt | Not yet reported as fully processed |
| Backup restored | Removed data does not return to serving surfaces |
| Request contains OTP and reset URL | Generated evidence still excludes those values |
| Policy version changes | Existing records have migration decisions and explanatory audit trails |
| Abandoned request never closed | Case-age alerts and policy-driven handling exist |
| Object retains prior version | Outcome not considered complete merely because current version was deleted |

### 15.1. Operational metrics

Metrics to track may include:

- Count of overdue records not yet completed, broken down by class and target.
- Latency from deadline to verified outcome, including high percentiles and worst-case outliers.
- Count of `PARTIAL` jobs, job age, and provider error types.
- Count of holds overdue for review and unowned holds.
- Count of denied accesses or exports by tenant and role.
- Count of incidents detecting sensitive data in logs.
- Results of restore drills involving disposed data.

Metrics should not carry labels with emails, document numbers, or individual recovery cases. Injecting detailed identifiers into metric systems can create a new data store outside the designed retention schedule.

### 15.2. Minimal disposal receipt

A receipt may include `jobId`, record class, policy version, start/end timestamps, set of processed targets, counts, and pending states. Links to specific records should be kept only when justified by purpose and proper permissions.

Do not attach raw documents to a receipt to "prove deletion". Neither record "unrecoverable" if only logical deletion finished. Receipts must describe the actual operation and verification level.

## 16. Practice exercise

A platform supports recovery for lost passwords, lost MFA, and lost passkey devices. Support teams can approve exceptions; external providers handle certain enhanced verification cases.

Design policies for three scenarios:

1. Password reset request denied because channel checks failed.
2. User lost MFA, manually approved, and old sessions were revoked.
3. User reported lost passkey, case disputed after processing, and partial data resides at a provider.

For each scenario, identify required evidence classes, data to exclude from logs, triggers, time-selection rationale, copies, access controls, and deletion completion criteria. Where preservation is needed, specify authority, scope, review schedule, and release handling.

A good design must answer two questions using the same inventory: "What evidence remains to explain the recovery decision?" and "What data was disposed per policy, and with what proof?".

## 17. References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): refer to the Records Retention Policy section within digital identity guidelines scope.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): refer to Data to exclude, Protection, and Disposal of logs.
- [Regulation (EU) 2016/679 — text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng): refer to cited articles when the service falls within scope.

The schemas, state machines, schedule tables, and Java examples in this lesson are illustrative designs for learning how to turn an approved policy into system behavior.
