# Operator auditor separation

## 1. Why separate these two responsibilities?

Operators need privileges to perform their work: processing cases, adjusting a transaction within their authority, rerunning jobs, or resolving incidents. Auditors need sufficiently trustworthy evidence to evaluate whether that work complied with policy.

If the same person can make a change, select which evidence is retained, delete traces, and self-certify that everything was compliant, the system loses an independent layer of control. The problem is not merely an over-privileged account; it is that one person controls both the action and the verdict on that exact action.

**Operator auditor separation** is separating the authority to execute business operations from the authority to inspect, certify findings, and manage audit evidence within a defined scope.

In business logic protection, this separation helps mitigate scenarios such as:

- A refund processor self-certifying their own refund batch as compliant.
- A person adjusting balances also having permission to edit or delete the events describing those balance adjustments.
- An operator cherry-picking a subset of transactions that omits anomalous ones and submitting it for audit.
- A user dropping the operator role, acquiring the auditor role, and auditing the work they just performed.
- Two accounts owned by the same person being treated by the system as two independent principals.
- An administrative account granting itself permissions, performing an action, and deleting the evidence of the permission change.

This lesson uses a transaction-adjustment processing system as its example. The objective is to design object-level authorization, separation-of-duties invariants, evidence-recording paths, and an audit certification workflow that the operator cannot manipulate on their own.

## 2. Auditing is not operational approval

Three responsibilities must be distinguished:

| Responsibility | Core question | Example |
|---|---|---|
| Operations | Who is permitted to perform or propose a business change? | Creating a transaction adjustment request |
| Pre-execution approval | Who authorizes a sensitive operation to proceed? | An independent approver accepting a large refund |
| Audit or independent review | Does the evidence show the activity complied with policy? | Inspecting an adjustment batch and recording findings |

Auditing after a transaction has occurred primarily supports detection, accountability, and driving remediation. It does not by itself prevent an improper payout at the moment of disbursement. For business processes requiring preventive control, maker–checker, limits, state machines, and authorization checks on the execution path remain necessary.

Conversely, a person who approved a transaction may not be suitable to serve as the independent auditor of that transaction. Knowing the approver was not the creator proves only one specific separation requirement; it does not prove the entire control chain is independent.

In this lesson, an auditor is permitted to record findings and review conclusions. An auditor is not by default permitted to modify transactions to resolve findings, approve refunds, or execute operational tasks.

## 3. Threat model and trust boundaries

A meaningful design must state explicitly what an operator can do.

Assume the operator:

- Has operational permissions within certain tenants or organizational units.
- Can send requests outside the UI, tamper with IDs, and replay requests.
- May attempt to use secondary accounts or delegated permissions.
- May know the log structure and review workflow.
- Does not by default hold administrative privileges over all databases, the audit service, signing keys, and independent evidence replicas.

If the same principal holds full control over the application, database, log collector, signing keys, and deployment system, creating two roles inside the application does not produce real independence.

The design must identify which administrative privileges lie outside the operator's scope, which privileges require independent approval, and which evidence is shipped to a separate administrative domain. When a privileged principal cannot be prevented from altering data, accurately describe the remaining detection capabilities and limitations.

### 3.1. Two distinct types of assurance

| Assurance | Meaning |
|---|---|
| Tamper prevention | The operator has no authorized path to modify or delete recorded evidence |
| Tamper detection | Independent replicas, signatures, or checkpoints reveal certain modifications after evidence has been attested |

Tamper detection does not prove all actions were recorded in the first place. A well-formed hash chain can still contain fabricated data if the evidence producer was compromised before writing.

## 4. Defining separation scope

Do not define the rule merely as "must not hold both roles." State explicitly within which scope the two responsibilities conflict.

Common scopes include:

- Same tenant or same business unit.
- Same business object, such as an account or case.
- Same operation type, such as balance adjustments or refund processing.
- Same set of activities or defined review period.
- Same version of a sealed report and evidence bundle.

An organization may allow someone to operate in unit A and audit unit B if the two scopes are genuinely isolated. In that case, read access, certification authority, and evidence sets must all be enforced by scope, not merely filtered in a UI list.

If an audit covers both A and B, operational participation in A may disqualify that person from being independent for the entire audit under policy. Do not resolve that by silently omitting A's data from the report while keeping a title claiming a full audit.

An illustrative scope model:

```text
ReviewScope = {
    tenant,
    organizational_units,
    operation_types,
    covered_streams,
    reviewed_bounds,
    policy_revision
}
```

Scope components are validated and persisted by the server. Never let a client pass an arbitrary query filter and treat the result as the complete audit evidence.

## 5. Static and dynamic separation

### 5.1. Static separation at permission assignment

Static separation prohibits one principal from simultaneously holding conflicting permissions within the same scope.

For example:

```text
Do not grant simultaneously:
  OPERATOR_ADJUSTMENT(scope=S)
  AUDITOR_CERTIFY_ADJUSTMENT(scope=S)
to the same canonical_subject_id.
```

This check must apply across direct roles, group-inherited roles, and delegated permissions. Checking only directly assigned role names allows someone to obtain the same permission through another group.

Two concurrent role-assignment operations must also be protected. Two transactions both reading "no conflicting role yet" and then both writing can break the policy. A locking mechanism or constraint model keyed by principal and scope is required; a check in the admin UI is insufficient.

### 5.2. Dynamic separation at inspection time

Dynamic separation evaluates the principal's participation history for the object or set of activities under review.

For example:

```text
auditor_subject must not belong to the set of principals who performed
operations within the review scope that policy classifies as conflicting.
```

That history does not vanish when a role is revoked. Someone who performed an adjustment in the morning does not become an independent auditor of that adjustment simply by switching roles in the afternoon.

Static separation helps prevent dangerous permission combinations. Dynamic separation protects based on concrete data and history. Both approaches can be used together.

### 5.3. Policy must define who counts as having participated

Depending on the business domain, the conflict set may include the proposer, executor, approver, manual intervener, or the accountable principal behind a delegated action.

Do not automatically treat everyone who merely viewed a case as an operator. Nor store only the final worker account and lose the human identity who initiated the operation. What must be preserved is the level of accountability required by policy.

## 6. Canonical identity: two accounts do not mean two people

An activity record should distinguish:

| Component | Example meaning |
|---|---|
| `actor_account_id` | Technical account directly sending the request |
| `canonical_subject_id` | Canonical principal used to evaluate independence |
| `initiated_by_subject_id` | Human who initiated the intent when a worker executes on their behalf |
| `service_principal_id` | Service or bot executing an automated step |
| Delegation metadata | Who delegated, scope, and delegation evidence |
| Support or impersonation metadata | Who is actually acting on behalf of the user |

If the same person has a regular account and an administrative account, comparing `account_id` may fail to detect self-auditing. Compare canonical subjects or reliable identity relationships as appropriate.

For automation, avoid attributing all activity to a single bot and concluding all separation is lost. Retain both the executing service and the initiator or accountable principal per design. A purely scheduled job can have its own accountability model, which must be clearly defined by policy.

Do not accept `canonicalSubjectId` from the request body as the basis for checks. Identity links must come from a trusted identity-management source, and link changes must be audited.

If a later identity merge reveals that the certifying auditor was once an operator, record the impact and perform a supplementary review per policy. Do not alter old history to make it look as if the conflict never existed.

## 7. Least-privilege matrix

The matrix below is one option for the example, not a mandatory role set for every organization.

| Action | Operator | Auditor | Privilege Admin | Evidence Collector Service |
|---|---|---|---|---|
| Propose or execute business operations within authority | Yes | No | Not by default | No |
| Read evidence within scope | As needed for support | Yes | Not by default | Per collection duties |
| Edit or delete recorded events | No | No | Not via app admin privileges | Not via ordinary processing paths |
| Record audit findings | No | Yes | Not by default | No |
| Certify a review session | No | Yes if sufficiently independent | Not by default | No |
| Perform remediation operations | Yes via appropriate workflow | Not by default | Not by default | No |
| Grant or revoke roles | No | No | Yes with separation controls | No |
| Record new events per protocol | Via business app | Via audit app | Via logged admin path | Yes per duties |

An auditor can append comments or conclusions, but cannot modify original operational records. Correcting errors in an audit report should create a new version or linked addendum rather than overwriting an attested certification.

An operator may need to view case history to support customers. That read permission does not mean altering evidence, dropping findings from reports, or self-closing audit certifications.

## 8. Independent evidence architecture

```mermaid
flowchart LR
    OP[Operator] --> API[Business API]
    API --> TX[Business Transaction]
    TX --> DATA[Business Data]
    TX --> JOURNAL[Mandatory Journal & Outbox]
    JOURNAL --> COLLECT[Independent Collector]
    COLLECT --> STORE[Protected Evidence Store]
    STORE --> REVIEW[Audit Service]
    AU[Auditor] --> REVIEW
    REVIEW --> CERT[Versioned Findings & Certification]
```

Every arrow requires source and scope verification. The diagram alone does not guarantee that the operator lacks a database account or deployment permission to go around it.

### 8.1. Local evidence and business data must commit together

For a successful operation requiring an audit trail, the local transaction should include:

```text
BEGIN
  check authorization and business invariants
  update business data
  write mandatory activity journal
  write outbox to forward evidence to collector
COMMIT
```

If writing the mandatory journal or outbox fails, do not return success for the business operation. If commit succeeds but the response is lost, idempotency must ensure retries do not create duplicate business side effects or unintended equivalent success records.

This provides atomicity within a single database. It does not mean the independent replica has already received the evidence at the exact moment of commit.

### 8.2. Failures and rejected attempts take a different write path

If a business operation rolls back, events written in that same transaction may also roll back. To record rejected attempts or authentication errors, use a dedicated write path and clearly distinguish them from succeeded operations.

Never emit an "adjustment succeeded" event to an external system before commit and then let the business transaction fail. The collector would then hold a false claim of success.

### 8.3. Write paths must be genuinely protected

A Java method checking roles cannot stop someone with direct SQL privileges from modifying data. Database permissions, support accounts, stored procedures, or admin APIs must be designed so they do not create paths that bypass mandatory journaling.

Likewise, if an operator can deploy new code themselves to strip out auditing, deployment controls and independent deployment evidence are required. Application-layer separation does not replace infrastructure-layer separation.

## 9. Append-only storage, signatures, and tamper-resistance limits

### 9.1. Uneditable via API does not mean uneditable at the data layer

A table exposed only via a `POST` endpoint can still be altered by a database account with `UPDATE`, `DELETE`, or schema-change rights. A storage bucket is also not independent if an operator can delete objects, shorten retention, or rotate signing keys.

Protective layers may include:

- Application accounts holding only necessary privileges; evidence write paths forbid arbitrary updates.
- Evidence stores and retention policies belonging to a separate administrative domain.
- Signing key management separated from people with business operational privileges.
- Replicas or checkpoints attested by an independent system.
- Auditing changes to permissions, schemas, collector configuration, and retention settings.

These layers must be implemented according to the capabilities of the specific system. Do not treat a technology name or an "immutable" label as proof that all administrators are unable to intervene.

### 9.2. What can a hash chain detect?

A chain may record:

```text
H[i] = Hash(stream_id || position || H[i-1] || canonical_event[i])
```

If checkpoints are stored in an independent location, altering an event within an attested prefix can be detected upon verification.

However:

- If an attacker controls both the chain and the checkpoints, they can rewrite both.
- If an action was never written to the chain at all, the hash chain itself does not prove the action was omitted.
- If the tail has not yet been independently checkpointed, detection depends on other evidence.
- If the source lies about the actor or content, the chain protects the integrity of that record, not its truthfulness.

Therefore, protect the event source, administrative permissions, completeness, and the attestation process together.

## 10. Evidence completeness and review scope

An operator does not necessarily need to alter logs to hide actions. Controlling report filters or omitting a data source from an audit can just as easily produce a false conclusion.

An audit should use a protected manifest that describes the exact evidence set:

```text
EvidenceManifest = {
    manifest_id,
    review_scope,
    source_streams,
    source_bounds,
    event_set_digest,
    accountable_subjects,
    coverage_status,
    coverage_exceptions,
    sealed_at,
    policy_revision
}
```

The manifest is not a list of event IDs cherry-picked by the operator and handed to the auditor. It must be generated for the authorized scope using evidence from all sources required by policy.

### 10.1. Do not use log ingestion time intervals as proof of completeness

An event occurring at 10:00 that reaches the collector at 10:05 may be omitted if a report closes at 10:01 based solely on ingestion time.

The set received up to a timestamp does not prove all activity for that period has been received. You need source-scope metadata, source watermarks, and visibility into gaps lacking sufficient evidence.

### 10.2. Monotonic IDs are not automatically gap-free counters

A standard database sequence can have gaps due to rollbacks or allocation mechanisms; allocation order is also not necessarily commit order. Therefore, never assume every missing ID is a deleted log, nor assume seeing the highest ID means all preceding events are present.

One design uses a dedicated managed stream position: updating a stream counter inside the same transaction as the business update and journal, with appropriate serialization locking. If the transaction rolls back, both counter and event roll back together. The collector verifies positions according to that exact protocol.

This approach carries locking and throughput costs; streams may need partitioning by scope. Completeness can only be claimed under the assumptions the protocol actually guarantees, especially if write paths exist outside the application.

### 10.3. Sealing the inspected set

The certification must bind to an immutable manifest, policy, and the corresponding findings snapshot. If late events arrive or new findings emerge, create a supplementary review or next version rather than modifying the old manifest while keeping the certification signature.

A certification for a specific evidence bundle does not prove no activity occurred outside that bundle. If the scope is missing data, the conclusion must state those limitations or be blocked per policy, rather than being labeled complete.

## 11. Audit and remediation workflow

An illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> EVIDENCE_READY: Seal evidence and scope
    EVIDENCE_READY --> IN_REVIEW: Assign sufficiently independent reviewer
    IN_REVIEW --> CERTIFIED: Record conclusion on locked set
    CERTIFIED --> [*]
```

If scope changes or extra evidence is added before certification, invalidate the prior assignment or snapshot version per the model, and re-verify independence. Never swap the set under review in the background so the auditor signs over a different digest than what they inspected.

After certification, findings can open a separate remediation workflow:

```text
Finding → Remediation plan → Authorized operational action
       → Outcome evidence → Remediation verification check
```

The auditor can confirm they reviewed the remediation evidence, but must not modify transactions themselves to make findings disappear. The operator performs remediation through the appropriate business workflow, with approval if required.

Concluding "audit complete, findings identified" differs from "all findings remediated." Never mass-close findings simply because the report was signed.

## 12. Java example: blocking operator self-certification

### 12.1. Assumptions

This example resides in the audit service, not the transaction-update service. This service has no repositories or credentials to adjust business data.

Key assumptions:

- The manifest has been sealed by a protected evidence-generation path.
- The set of participating principals is derived from trusted identity and history data, not declared by the client.
- Current permissions and role conflicts are checked against a source with appropriate consistency.
- Review, certification, audit, and outbox in the example share the same transaction manager.
- Changes to findings, scope, and conclusions follow the same review-locking protocol.
- Each review version has only one final certification; amendments create a new version or separate addendum.

### 12.2. Guard conditions

```text
can_certify =
    has_certify_permission_on_scope
    AND no_role_conflict_per_policy
    AND no_operational_participation_in_conflict_scope
    AND manifest_valid_and_protected
    AND conclusion_matches_findings_snapshot
    AND review_at_expected_version_and_state
```

### 12.3. Illustrative service

Types and repositories must be implemented for the specific system. Constructor injection is omitted to focus on processing order.

```java
@Service
public class AuditCertificationService {
    private final AuditReviewRepository reviews;
    private final EvidenceManifestRepository manifests;
    private final CertificationRepository certifications;
    private final IdempotencyRepository idempotency;
    private final AuditEventRepository auditEvents;
    private final OutboxRepository outbox;
    private final AuditAuthorization authorization;
    private final SeparationPolicy separation;
    private final ManifestVerifier manifestVerifier;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public CertificationReceipt certify(
            Actor actor,
            CertifyReviewCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        AuditReview review = reviews.lockForUpdate(
                actor.tenantId(), command.reviewId())
            .orElseThrow(AuditReviewNotFoundException::new);

        // Object-level authorization, not just generic AUDITOR role.
        authorization.requireCertificationPermission(actor, review.scope());

        CommandScope scope = new CommandScope(
                actor.tenantId(), review.id(),
                actor.canonicalSubjectId(),
                "CERTIFY_REVIEW", command.idempotencyKey());
        String fingerprint = fingerprints.forCertification(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (review.version() != command.expectedVersion()) {
            throw new StaleReviewVersionException();
        }
        if (review.state() != ReviewState.IN_REVIEW) {
            throw new ReviewNotCertifiableException();
        }

        EvidenceManifest manifest = manifests.loadImmutable(
                review.manifestId());

        manifestVerifier.requireAuthenticAndSealed(manifest);
        manifestVerifier.requireMatchesReview(review, manifest);
        manifestVerifier.requireCoverageAllowedForConclusion(
                manifest, command.conclusion());

        separation.requireNoCurrentRoleConflict(
                actor.canonicalSubjectId(), review.scope());
        separation.requireNoHistoricalOperatorParticipation(
                actor.canonicalSubjectId(), manifest);

        review.requireConclusionMatchesFindingsSnapshot(
                command.conclusion(), command.findingsSnapshotId());

        UUID certificationId = UUID.randomUUID();

        Certification certification = certifications.append(
                certificationId,
                review.id(),
                manifest.id(),
                manifest.digest(),
                command.findingsSnapshotId(),
                command.conclusion(),
                actor.canonicalSubjectId(),
                separation.policyRevision());

        int changed = reviews.markCertified(
                actor.tenantId(), review.id(), review.version(),
                certification.id());
        if (changed != 1) {
            throw new ConcurrentReviewChangeException();
        }

        auditEvents.appendReviewCertified(actor, review, certification);
        outbox.appendReviewCertified(
                UUID.randomUUID(), actor.tenantId(), certification);

        CertificationReceipt receipt = new CertificationReceipt(
                certification.id(), review.id(),
                manifest.digest(), review.version() + 1);
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

In real code, `final` fields must be initialized via a constructor. With standard proxy-based Spring transactions, calls must pass through the managed bean for `@Transactional` to take effect.

A unique constraint on `review` or `review_revision` in the certification table prevents two different keys from creating two competing final conclusions. The idempotency scope must be defined with a corresponding unique constraint; in this design, every command for the same review locks the review before reading or writing idempotency.

Retries with the same key return the existing certification after checking current permissions. They do not create a new certification or alter signed content. If the conclusion or findings snapshot differs, the same key must be rejected.

### 12.4. What `@Transactional` alone does not solve

The annotation does not merge an external IAM source, an external manifest store, and the review database into one shared transaction.

If permissions are checked against local data, permission grant and revocation paths need consistency aligned with the certification point. If tokens or lagged permission replicas are used, clearly state the revocation-lag bounds; do not claim IAM changes take effect instantaneously across every service.

Similarly, the manifest must be an immutable, verified version, not a URL whose contents an operator could swap after verification. Signatures or digests can be verified locally within the transaction; avoid holding database locks while calling an external network system without bounded timeouts.

## 13. Common separation bypass paths

### 13.1. Dropping the operator role and acquiring the auditor role

Checking only current roles misses history. Determining independence must examine activities already performed within the review scope, using canonical principals and the relevant policy.

### 13.2. Using a second account or a delegated account

Checking that account IDs differ is insufficient. Check the accountable identity and delegation source; a request running through a worker does not make the initiator disappear.

### 13.3. Choosing filters to omit one's own activity

If an auditor is allowed to narrow scope, the system must persist the actual scope and phrase the conclusion strictly for that scope. Never let a hidden filter or query parameter turn a unit-wide report into a report containing only favorable rows.

### 13.4. Altering source data instead of logs

Even when logs are uneditable, an operator could alter business state and ask the auditor to look only at current state. Reviews must inspect action history and evidence, not merely a final snapshot presented by the operator.

### 13.5. Using admin privileges for temporary role grants

Self-granting a role, performing an action, and revoking the role still leaves a duty conflict. Evidence must include role changes, delegation grants, deployments, and related privileged operations.

### 13.6. Exploiting logs that lack human actors

If every event records only `system`, the auditor cannot tell who requested the operation. Preserve an appropriate accountability chain from the initiator to the executing service. Never allow clients to arbitrarily alter that chain to shift blame onto someone else.

## 14. Emergency accounts and exception handling

Emergency privileges may be needed for system recovery, but must not become a routine operational path bypassing separation.

A process may require:

- Specific scope and expiration for emergency privileges.
- Justification, activator, and approval evidence per policy.
- Recording privilege usage to an independent location not managed by the activator.
- Post-incident review by someone who did not participate in the actions under review.
- Revoking privileges and tracking remaining remediation obligations.

If an emergency user performed actions, they must not self-certify independently that those actions were fully compliant. They may supply explanations and evidence; independent certification is a separate responsibility.

When a small team lacks enough independent people, use an explicitly governed exception and an appropriate review mechanism from another scope. Never create a second account for the same person to pretend two independent principals exist.

## 15. Observability and recovery when auditing fails

### 15.1. Collector disconnected

If the journal and outbox committed with the business operation, the application may retain local evidence while the independent replica has not yet received it. The system must monitor lag and unconfirmed backlog volume.

Policy may allow continuing within defined bounds or block certain sensitive operations when evidence durability requirements are no longer met. Either way, never claim data is independently protected while it still sits only in the outbox.

A health check can become stale; it does not create an atomic commit with the collector. If mandatory confirmation from an independent party is required before an action, a dedicated authorization or confirmation protocol is needed for that requirement.

### 15.2. Incomplete audit data

Do not allow operators to clear missing-data statuses themselves or mark outcomes as clean. Reviews must be blocked or record explicit limitations per policy, with tracked obligations to backfill evidence.

### 15.3. Detecting tampered data

When a digest, signature, or checkpoint mismatches, preserve the comparison evidence and open an investigation workflow. Never recompute all hashes and overwrite checkpoints just to turn dashboards green again.

### 15.4. Signals worth monitoring

| Signal | Question to investigate |
|---|---|
| Operator calls certification endpoint | Is this a misconfiguration or an attempt to bypass separation? |
| Conflicting role appears via group or delegation | Did the effective-permission evaluator miss a grant path? |
| Repeated certification rejections due to operator overlap | Is there an assignment or identity-linking issue? |
| Growing audit outbox backlog or missing source at collector | Is there an evidence gap not yet independently protected? |
| Access to edit, delete, or alter evidence retention policies | Is an administrative privilege exceeding the trust model? |
| Manifest or findings snapshot changes after certification | Is there an immutability bypass or versioning bug? |
| Spike in emergency privilege usage | Are exceptions becoming routine operations? |

Logs and reports also contain sensitive data. Auditors need enough information to perform their duties, but audit privileges should not automatically expose all application secrets, tokens, or unrelated personal data.

## 16. Testing separation invariants

### 16.1. Permission and identity tests

| Scenario | Outcome to prove |
|---|---|
| Operator calls certification API directly | No certification created and review unchanged |
| Auditor calls transaction-adjustment API | Rejected unless holding a separate valid business permission; never allowed by default via audit role |
| Tenant A auditor uses tenant B review ID | Cannot read or certify outside scope |
| Auditor authorized only for unit A, review covers A and B | Cannot sign full scope without sufficient permission |
| Two accounts share the same canonical subject | Not treated as two independent people |
| Worker executes on behalf of operator | History retains initiator or accountable principal |
| Drops operator role then receives auditor role | Participation history still triggers dynamic conflict |
| Conflicting role originates from group or delegation | Still detected via effective permissions |
| Client spoofs actor or canonical subject in body | Does not alter identity used for authorization and independence evaluation |

### 16.2. Evidence and certification tests

| Scenario | Outcome to prove |
|---|---|
| Operator tries to edit or delete events | Blocked across defined permission paths, not only in the UI |
| Operator submits manifest omitting own transactions | Not accepted as complete evidence for the required scope |
| Well-formed manifest with invalid signature or digest | Cannot be certified |
| A mandatory source has not synced sufficiently | No complete conclusion issued against policy |
| Findings snapshot changes after auditor reviewed | Never signs a snapshot different from the verified version |
| Certification with findings recorded | Does not auto-close remediation workflows or modify transactions |
| Late events arrive after certification | Creates appropriate supplementary review; never silently edits old manifest |
| Two different certification keys sent concurrently | Only one final conclusion for the same review revision |
| Retry with same key and payload | Returns old certification; adds no new conclusion |
| Same key with different conclusion | Idempotency conflict |

### 16.3. Transaction and concurrency tests

Meaningful tests must control execution schedules using independent transactions and barriers or latches. Do not use `sleep` as proof that a race condition was reproduced.

Schedules to verify:

```text
A. Two administrators concurrently grant two conflicting roles
   to the same principal and scope.
   Outcome: policy-violating permission combination cannot commit.

B. One transaction modifies findings snapshot while another
   certifies the review.
   Outcome: certification binds to the exact protected snapshot,
   or the competing operation is rejected by version.

C. Two requests certify the same review with different keys.
   Outcome: no two competing final conclusions exist.
```

Inject failures after business updates but before mandatory journal writes to verify full rollback. Inject failures after commit but before returning the response to verify retries do not duplicate business effects. Do the same for the audit certification transaction.

Mocked repositories do not prove database permissions, locking behavior, unique constraints, or real commit boundaries. Those guarantees must be tested at a layer matching the deployed system.

### 16.4. Testing admin paths and privilege boundaries

Test paths that bypass the business UI: support accounts, authorized SQL tools, operational scripts, schema-modification privileges, key management, and collector configuration.

Compare outcomes against the threat model: which privileges are blocked, which require independent approval, and which can alter data while necessarily leaving external evidence. Never run a single test showing "cannot edit via API" and conclude that someone with full infrastructure control cannot intervene.

## 17. Design pitfalls to avoid

| Practice | Why it is insufficient | Alternative |
|---|---|---|
| Creating two roles but one person holds both | No independence within the same scope | Conflicting-permission policy and history checks |
| Comparing only account IDs | One person may hold multiple accounts | Canonical identities and accountability chains |
| Checking only current roles | Misses work performed before switching roles | Dynamic separation by history and scope |
| Letting operators export their own audit datasets | Adverse evidence may be omitted | Protected, scoped, completeness-tracked manifest |
| Allowing auditors to edit data to close findings | Certification and remediation are no longer separate | Dedicated remediation workflow and independent verification |
| Append-only logs where the same person administers every replica | Data, configs, or attestation keys can be altered | Appropriate separate admin domains and independent evidence |
| Having a hash chain and assuming nothing can be omitted | Hashes do not prove an action was ever recorded | Protect write sources and completeness verification protocols |
| Assuming gaps in log IDs definitely mean deletion | Sequences can have legitimate gaps | Proper understanding of position and commit protocols |
| Modifying manifest content after signing | Certification no longer binds to the reviewed set | Immutable versions and supplementary reviews |
| Sending success logs before commit | May record a business operation that actually failed | Mandatory journal and outbox inside the same transaction |
| Self-auditing emergency privilege usage | Exceptions eliminate independent control | Review by a principal who did not participate in the actions |

## 18. Design exercise

Design a system allowing an operator to propose transaction adjustments within an assigned unit, an independent approval role to authorize execution when needed, and an auditor to inspect an activity period within a sealed scope.

Describe:

1. Within which scopes do operational, approval, and audit privileges conflict?
2. How are two accounts of the same person and operations run through a worker attributed?
3. What prevents someone who operated during the period from switching roles and self-auditing that period?
4. How does the business transaction guarantee journal writes, and what evidence confirms the collector received all required data?
5. Who is permitted to generate manifests, change scopes, and seal evidence bundles?
6. Which manifest version, findings snapshot, and policy does certification bind to?
7. If late evidence arrives or irregularities are discovered in an old certification, how does the system append history?
8. If an operator holds emergency privilege to edit data directly, what assurance limits remain and who performs the independent review?

A satisfactory design must explain who may alter business state, who evaluates those changes, where the evidence originates, and what prevents a single principal from controlling the entire chain of actions through to the conclusion.
