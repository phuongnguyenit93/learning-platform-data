# Abuse control appeal

## 1. Why does the appeal flow also need business logic protection?

A referral reward is held because two accounts share a device. The recipient explains it is a family device and provides additional information. The system needs to allow reviewing mistaken decisions, while preventing a user from changing a reward ID, spamming submissions, or impersonating someone else to get restrictions lifted without authorization.

**Abuse control appeal** is the workflow for receiving and evaluating requests to review an applied or pending abuse control measure. The outcome may uphold, modify, or overturn the measure within the reviewed scope. An appeal is a business workflow with its own permissions, states, evidence, and history; a "submit appeal" button does not carry authority to lift restrictions.

This lesson belongs to the **Abuse Controls** chapter, module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is on protecting business invariants, state machines, object-level authorization, transactions, and idempotency within the appeal flow. The statuses, roles, and schemas below are illustrative models to adapt to actual products and policies.

After this lesson, you should be able to:

- Bind an appeal to the exact subject, object, and version of the appealed measure.
- Separate intake submission, review conclusion, and effective remediation action.
- Block skipping approvals, reusing stale decisions, and sending duplicate requests to improperly lift restrictions.
- Design an intake path for restricted accounts without granting system-wide usage permissions back.
- Test object-level authorization, concurrency races, and failures across multiple services.

Running example: reward **R-204** currently has hold **H-81**, originating from decision **D-17**. Appeal **A-42** only requests reviewing H-81; it does not grant permission to alter R-204's value or lift all measures on the account.

## 2. Distinguishing objects and outcomes

| Object | Example | Role |
| --- | --- | --- |
| Suspicious signal | Shared device, anomalous reward-claiming behavior | Input for evaluation; does not by itself prove violation |
| Initial decision | D-17 determined R-204 must be held for verification | States reasons, evidence, and policy at decision time |
| Control measure | H-81 holds R-204 specifically until a defined expiration | Restriction state capable of affecting business behavior |
| Appeal | A-42 requests reviewing H-81 | Request record, subject, reasons, and additional evidence |
| Appeal conclusion | Overturn H-81 due to insufficient grounds to keep holding | Conclusion with reviewed scope and version |
| Remedy action | Lift H-81 via operation OP-61 | Change requiring verification and application by business service |

The three notices "appeal received", "appeal approved", and "restriction lifted" denote three distinct milestones. If the system only recorded a conclusion while the action awaits execution, it must not notify as though the reward were paid.

A conclusion to lift a hold does not confirm every payout condition is valid. The reward service must still verify reward eligibility, budget, recipient, transaction status, and anti-duplication keys. If another independent hold exists, the resource may remain restricted after H-81 is lifted.

## 3. Invariants of the appeal flow

| Code | Invariant | Abuse to block |
| --- | --- | --- |
| A1 | Subjects only appeal measures within their ownership or verified representation scope | Swapping `controlId` to view or lift someone else's hold |
| A2 | Tenant, resource, and target control are cross-checked server-side | Combining a valid tenant with another tenant's resource ID |
| A3 | Appeals and conclusions bind to exact decision, control, and evidence versions | Using an old conclusion to cancel a newly created restriction |
| A4 | Accepting an appeal does not automatically alter the control's effectiveness | Spamming appeals to self-lift or continuously pause a hold |
| A5 | Only sufficiently authorized, validly assigned reviewers may record conclusions | Calling decision API from a tab whose assignment was revoked |
| A6 | Remedy actions affect only the exact approved control and scope | Lifting one hold yet unlocking all account permissions |
| A7 | Retries never create multiple conclusions or multiple business effects | Resending requests to receive a reward twice |
| A8 | Expiration, cancellation, or superseded decisions are checked at execution | Applying a revoked plan still sitting in a queue |
| A9 | History and error-correction paths are preserved | Editing old conclusions or deleting ledgers to hide mishandling |
| A10 | Overload and technical failures have predefined handling | Defaulting to guilt or extending restrictions indefinitely when services fail |

Internal endpoints, bulk operations, or support accounts must also preserve these invariants. Broad roles do not replace authorization checks on the exact object and exact action.

## 4. Filing permissions and safe intake paths

### 4.1. Restricted accounts still need accurate identification

If an account is blocked from standard login, the product can provide an appeal-only session or verified support channel. That session permits only viewing relevant notices, submitting cases, and tracking requests within its granted scope.

Never re-enable purchasing, withdrawing, or changing account details solely so a user can submit an appeal. If the subject is not yet verified, intake information may be accepted at an appropriate assurance level without disclosing case files or performing sensitive edits.

Email addresses, usernames, and screenshots supplied by the submitter are data needing verification. They do not prove account ownership. For representatives, the server must verify scope, validity, and delegation authority; an `actingForUserId` field in the request body is insufficient to grant access.

### 4.2. Check every request, even after filing

The server derives identity from the authentication context and looks up controls within permitted scope. APIs to view appeals, view files, add evidence, withdraw appeals, and view outcomes all re-check permissions; knowing `appealId` does not grant access. Per-request and per-object authorization principles are detailed in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Submission bodies should allow only necessary fields such as control reference, version seen by user, reason, and IDs of validly uploaded files. Fields like `status`, `reviewerId`, `approved`, `tenantId`, or `remedyAction` must never grant permissions or dictate outcomes. If the API allows picking a tenant, the server must still verify permissions inside that tenant.

File download permissions must check that the file belongs to the exact appeal, subject, and purpose. Never use long-lived public URLs for sensitive evidence. If the UI displays that a restriction was lifted due to an appeal, that status must come from authoritative execution state, not inferred from a reviewer note.

## 5. Data model and versions to maintain

A minimal model may include:

```text
AbuseControl
  controlId, tenantId, subjectId, resourceType, resourceId
  sourceDecisionId, controlType, parameters
  state, version, effectiveAt, expiresAt

Appeal
  appealId, tenantId, appellantSubjectId
  representedSubjectId, representationGrantReference
  targetControlId, targetControlVersion, originalDecisionId
  appealRound, state, version
  assignedReviewerId, assignmentGeneration, leaseExpiresAt
  evidenceManifestVersion, originalPolicyVersion, reviewPolicyVersion
  submittedAt, responseDueAt

AppealDecision
  decisionId, appealId, appealRound
  reviewerSubjectId, verdict, reasonCode
  reviewedControlVersion, reviewedEvidenceManifestVersion
  originalPolicyVersion, reviewPolicyVersion
  rationaleReference, decidedAt

RemedyPlan
  planId, planVersion, appealDecisionId
  tenantId, targetControlId, expectedControlVersion
  actionType, serverValidatedParameters
  approvalRequirements, approvals
  validUntil, revocationState, operationId, executionState
```

`Appeal.version` protects concurrent workflow updates. `targetControlVersion` identifies the measure the appellant appealed. `reviewedControlVersion` shows which version the reviewer inspected when deciding. Evidence manifest version identifies the evaluated evidence set. Never use a single version number to stand in for all of these meanings.

Tenant–control–resource–decision links must be verified from server data. If the control changes while waiting, the case must retain a snapshot or immutable reference of what was appealed. Reviewers must see the change and confirm the new scope if the workflow allows continuing; the server never silently rewrites the appeal's target ID.

Store original policy and review policy separately. When policies change, transition rules must define which version applies and when escalation is needed. Never overwrite old versions to make prior decisions appear compliant with new policies.

### Evidence manifest

The manifest can reference the grounds for applying the measure, business events, exculpatory information, and submitter-provided evidence. Each item needs source, timestamp, version, and appropriate access controls. An unchanging path does not guarantee unchanged evidence content.

Reviewers must see both facts supporting and facts weakening the initial conclusion. A duplicated report does not become multiple independent sources. Never demand that submitters prove something only internal data can verify; the system must cross-check the data it already holds.

User-submitted text, filenames, and images are untrusted data. Render safely, control file uploads, and never treat instructions embedded in evidence as operational commands. If AI summarizes cases, outputs must link back to sources and must never self-authorize decisions or trigger remedy actions.

## 6. State machine: intake does not mean lifting restrictions

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> TRIAGED: Validate scope and triage
    TRIAGED --> IN_REVIEW: Valid reviewer claim
    IN_REVIEW --> WAITING_INPUT: Additional info needed
    WAITING_INPUT --> TRIAGED: Info received or review due
    IN_REVIEW --> TRIAGED: Escalated or reassigned
    IN_REVIEW --> DECIDED: Valid conclusion
    DECIDED --> CLOSED: Case handling finished
    SUBMITTED --> WITHDRAWN: Valid withdrawal
    TRIAGED --> WITHDRAWN: Valid withdrawal
    WAITING_INPUT --> WITHDRAWN: Valid withdrawal
    IN_REVIEW --> WITHDRAWN: Withdrawal wins race against decision
    WITHDRAWN --> [*]
    CLOSED --> [*]
```

This is the lifecycle of one appeal round. Out-of-scope submissions receive a policy-appropriate handling outcome rather than pretending to be substantive review conclusions. Expiring input-wait deadlines return the case to a defined handling step; never assume the submitter is abusive by default.

Every state transition requires an actor, preconditions, version, and audit. On reassignment, increment `assignmentGeneration`. Decisions from a stale tab must fail if the reviewer no longer holds the right generation, the lease expired, or current permissions no longer qualify.

Withdrawal and decision submission can arrive concurrently. The server must serialize via locks or conditional updates; only one valid transition commits. Withdrawing after a decision does not automatically undo already-executed actions.

Additional evidence during an open round attaches to a new manifest and increments the case version. If a case is already closed, further reconsideration must create a server-authorized new round clearly linked to history. Never let clients self-increment `appealRound` or edit old decisions.

### Execution state stays separate

A remedy plan may go from `PENDING_APPROVAL` to `READY`, then `PROCESSING`, and finally `APPLIED`, `BLOCKED`, `CANCELLED`, or `EXPIRED`. `UNKNOWN` indicates a request was sent whose effect is not yet known; this state requires reconciliation.

A saved appeal conclusion can exist while the remedy plan still awaits approval. The UI must display those states separately. Report `APPLIED` only when the control-owning service confirms the change committed; for hold-lifting actions, never infer payout completion.

## 7. What do reviewers decide, and within what bounds?

### 7.1. Structured conclusions

| Illustrative verdict | Meaning | Potentially needed action |
| --- | --- | --- |
| `UPHOLD` | Maintain measure within reviewed scope and grounds | Notify reason, duration, and further review path if any |
| `MODIFY` | Alter scope, duration, or parameters of the measure | Create remedy plan for the exact adjusted part |
| `OVERTURN` | Discontinue maintaining measure per this conclusion | Lift the exact control or execute authorized remedy |

Insufficient evidence to decide can route to `WAITING_INPUT` or escalate per policy. Never turn data-access errors or unread cases into a fake `UPHOLD` verdict pretending full inspection occurred. If grounds to keep the measure no longer suffice, the outcome must reflect that instead of forcing users to prove innocence at all costs.

Conclusions must state applied rules, reviewed evidence, exculpatory facts, limits, and rationale for the chosen action. Confidence levels or risk scores do not replace mandatory policy conditions.

### 7.2. Independence and separation of duties

Depending on impact, policy may require the appeal reviewer to differ from the original decider, or require an extra approver for the remedy plan. Independence must be verified against real authenticated subjects, not merely two usernames.

Reviewers with a conflict of interest regarding the subject or transaction must transfer the case per workflow. Case assignment never grants blanket permission to lift all control types. High-impact actions may require distinct authority, step-up authentication, and maker–checker.

Approvals bind to the exact `planVersion` and parameters. Changing from "lift H-81" to "lift all holds on account" is a scope change requiring re-evaluation; old approvals cannot be reused. The server builds or validates remedy parameters; never trust a complete client-submitted JSON plan.

Where emergency override authority exists, require explicit scope, justification, expiration, and post-event review. `force=true` or a note saying "discussed with manager" never replaces authorization and approval proof.

## 8. Transactions and idempotency

### 8.1. Prevent duplicates at both request and business levels

One user may click submit repeatedly or lose responses after server commit. Idempotency keys identify retries of the same request, yet do not prevent sending new keys or filing multiple appeals against one control.

| Control layer | Illustrative design |
| --- | --- |
| Request | Receipt keyed by tenant + subject + action type + idempotency key; stores hash of meaningful content, including route IDs |
| Intake | Detect open appeal for same subject, control, and round; allow appending to valid open case rather than spawning arbitrary parallel ones |
| Decision | One final conclusion per `appealId` and `appealRound` in this model |
| Action | Stable operation ID bound to remedy plan and exact payload |
| Business | Unique keys, states, and limits of the resource-owning service remain enforced |

Reusing an old key with identical content returns the prior receipt after checking result-read permissions. Reusing an old key with different content must be rejected, never overwriting the prior request. When receipts expire, decision, operation, and business constraints must still prevent duplicate effects.

A "one open case" rule must be protected by data constraints or equivalent transaction guards. Unprotected `exists` then `insert` steps let two concurrent requests both create cases. This rule must also not become "one appeal per person forever"; new rounds with new evidence or grounds need a policy-defined path.

### 8.2. Commit conclusion and next work in one transaction

If sharing a transactional DB, commit together: conclusion, case update, remedy plan if any, business audit, receipt, and outbox event. On rollback, leave no half-decided state or execution job lacking a valid case.

The Java pseudocode below illustrates a protocol; repositories and APIs are conceptual, not a runnable library:

```java
DecisionReceipt decide(Principal actor, DecideAppeal command) {
    TenantScope scope = access.resolveAuthorizedScope(actor, command.tenantId());
    ReceiptKey key = receiptKey(scope, actor, "DECIDE_APPEAL", command.key());
    String requestHash = canonicalRequestHash(command);

    return transactions.required(() -> {
        Appeal appeal = appeals.lockByTenantAndId(scope.tenantId(), command.appealId());
        access.requireCanReadAppeal(actor, appeal);

        StoredReceipt old = receipts.find(key);
        if (old != null) {
            old.requireSameRequestHash(requestHash);
            access.requireCanReadReceipt(actor, appeal, old);
            return old.result();
        }

        access.requireCanDecideAppeal(actor, appeal);
        appeal.requireState(IN_REVIEW);
        appeal.requireVersion(command.expectedAppealVersion());
        appeal.requireAssignment(actor.subjectId(), command.assignmentGeneration());
        appeal.requireLeaseValidAt(serverClock.now());
        conflicts.requireAllowedReviewer(actor, appeal);

        EvidenceManifest evidence = evidenceStore.loadImmutable(
            appeal.evidenceManifestVersion()
        );
        evidence.requireDigest(command.reviewedEvidenceDigest());
        appeal.requireReviewedControlVersion(command.reviewedControlVersion());
        policy.validateDecision(actor, appeal, evidence, command.verdict());

        AppealDecision decision = decisions.buildValidated(
            actor, appeal, evidence, command.verdict(),
            command.reasonCode(), command.rationale()
        );
        Optional<RemedyPlan> plan = remedies.buildFromServerData(decision, appeal);

        decisions.insertUniqueForRound(decision);
        plan.ifPresent(remedies::insert);
        appeal.markDecided(decision.id()); // Increments version and ends assignment
        appeals.save(appeal);
        audit.appendDecisionRecorded(actor, appeal, decision, plan);
        outbox.insertDecisionRecorded(appeal, decision, plan);

        DecisionReceipt receipt = DecisionReceipt.recorded(decision, plan);
        receipts.insertUnique(key, requestHash, receipt);
        return receipt;
    });
}
```

`actor` comes from server authentication. Tenant in the command is a selection to verify, not self-declared authority. Target fields, plans, and operations are built from server-verified data; commands must not directly control final state or reviewer.

All processes updating manifests, assignments, or appeal state must obey the same locking/versioning protocol. If adding evidence silently alters the manifest without incrementing version, reviewers can record conclusions on stale data. An alternative to pessimistic locking is version-based conditional updates; failing to update exactly one row rolls back and prompts a reload.

Receipt unique constraints must also prevent reusing one key across different appeals. If a unique conflict occurs, roll back the losing transaction before reading the committed receipt and checking hashes; never continue committing an errored transaction.

Outbox publishers can emit events multiple times. Consumers must handle duplicates safely and check plan status. A `DecisionRecorded` event does not mean the plan has enough approvals to execute. Never call external services inside a transaction and assume the DB transaction can roll back that call's impact.

## 9. Executing remedies on the exact control

### 9.1. Final checks must not be skipped

The control-owning service must verify the executor's service identity, authoritative plan, scope, approvals, expiration, revocation status, and business conditions at the action acceptance point. Approvals must bind to specific data and be checked pre-execution; this principle is covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

For A-42, the plan permits cancelling only H-81 at the reviewed version. If H-81 changed scope or version, the service must not apply blindly; return a conflict or needs-re-review outcome per policy. Never run a statement like "lift all holds on account" to implement a plan targeting only H-81.

Within one DB, version checks, control updates, operation outcomes, and outbox writes must share an appropriate transaction. Conditional updates must check affected row counts; never return success when the version no longer matches.

If H-81 already expired or was lifted earlier, return a no-op outcome such as `ALREADY_INACTIVE` for that exact measure. This never permits lifting H-92, a newer control from another decision. Control identities must stay stable; never reuse old IDs for new measures.

After lifting H-81, effective resource permissions are recomputed from remaining active controls and other business rules. Never write `accountEnabled=true` directly and bypass remaining restrictions.

### 9.2. Retries, timeouts, and reconciliation

The executor uses the same operation ID and same payload across retries. If the control service committed yet the response was lost, the executor records an unknown status and queries the operation or retries under the API's idempotency contract. Never generate a new operation ID to retry as a separate action.

The control service recognizes existing operations, verifies payload, and returns the stored outcome to authorized callers. This recognition must handle the fact that the control's version incremented due to that very earlier operation; retries must not be treated as a new action failing a version check.

If services use separate DBs, the appeal service transaction does not span the control service. Separately track recorded decisions, accepted operations, and confirmed effects. Delayed or duplicate result events must update the exact operation rather than overwriting a newer plan with an older plan's outcome.

Plan revocation can also race with execution. If revocation must block all not-yet-accepted actions, the authority and executor need a coordination protocol with an explicit serialization point. Simply calling an API "is plan still valid?" and writing to another DB leaves a race gap. If using time-bound grants or caches, define acceptable revocation lag; signatures alone do not prove a grant was not revoked.

### 9.3. Expiration and compensation

Control expiration and appeal SLA deadlines are two different concepts. Filing another appeal does not auto-extend a control; exceeding an SLA does not automatically grant reward eligibility. If pausing a measure during appeal, pausing requires its own scoped, time-bound action per policy.

When technical failures occur, escalation and reconciliation workflows are needed. Appeal service errors must never silently turn a finite hold into an indefinite hold. Failing closed on sensitive actions when permissions cannot be checked still requires clear control lifecycle management and service recovery.

If harm already happened, fixing it requires a separate compensating action. For example, if funds were wrongly clawed back, returning them must go through the ledger and monetary rules. Never delete old transactions or edit balances directly to hide prior handling. Any reward issuance or refund post-appeal still checks budgets, eligibility, and anti-duplication.

## 10. Prevent the appeal flow itself from becoming an abuse tool

Abusers can spam appeals, trickle evidence across batches, or repeatedly withdraw and resubmit to hog queues and shop for lenient reviewers. Intake controls should curb load while preserving legitimate error-correction paths.

Apply rate limits by subject, control, and relevant scope; detect duplicates; link rounds of the same case; allocate capacity by impact and case age. Do not rely solely on IP because many legitimate users share networks. Provide escalation paths for high-impact cases or users unable to use standard channels.

An open case can accept supplemental evidence through workflow rather than creating parallel cases. Closed cases can be reconsidered when new policy-valid grounds arise. Never let users pick reviewers; reviewer changes go through dispatch with auditing and conflict-of-interest checks.

Outcome notifications should explain which measure was reviewed, main grounds, what changed, current effective state, and next steps. Protect reporter identities, others' data, and sensitive control details. Restricting certain internal details is no excuse for vague messages leaving users unsure how to respond.

Reviewers need shared guidelines on criteria and sufficient/insufficient evidence examples. Sample independent reviews to spot habitual upholding or overly lenient overturning. Never optimize solely on cases closed per hour, as that incentivizes rushing past complex cases.

## 11. Auditing, data protection, and operational metrics

Audits must show who did what, on which object, when, and with what outcome; avoid logging secrets or unnecessary personal data. These principles are outlined in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

The event chain in this lesson's model should link:

```text
controlId -> originalDecisionId -> appealId + appealRound
          -> appealDecisionId -> planId + planVersion -> operationId
```

Important events record tenant, authenticated actor, server time, operation type, before/after versions where applicable, reason code, outcome, and correlation ID. Reference manifests or explanation stores instead of copying entire evidence into general logs.

Log rejected actions too, such as wrong scope, stale assignment, self-approval, swapped operation payload, and attempting expired plans. Reviewers must never edit their own history. Audit admin access, retention, tamper checks, and evidence read rights must be defined separately.

In decision flows, business audits can commit in the same transaction as changes. Copies sent to monitoring systems go via outbox later; losing monitoring connectivity must never lose the primary trail of a committed decision.

| Metric | Meaning and limitations |
| --- | --- |
| Case age by impact level | Spots backlogs and cohorts waiting too long |
| Lease expirations, reviewer changes, reopens | Spots neglected cases or abnormal routing |
| Uphold/modify/overturn rates by control type | Suggests where policies or initial decision quality need review |
| Disagreement rate on independent review samples | Aids criteria calibration; must account for difficulty and sample mix |
| Remedies blocked by version/revocation/expiration | Spots changing data or attempts to push stale controls through |
| `UNKNOWN` operations and reconciliation duration | Spots indeterminate effects to avoid blind duplicate handling |

Appeal overturn rate is not automatically the system's false positive rate. Appellants are a self-selected subset, not everyone impacted; overall quality estimates require proper evaluation data and sampling.

## 12. Testing logic attack scenarios

Tests must exercise APIs and authoritative data boundaries, not just verify hidden UI buttons. For concurrency scenarios, coordinate requests at contention points using barriers or test-environment controls; avoid relying on random `sleep` timing.

| Scenario | Observable outcome required |
| --- | --- |
| Subject A swaps in B's `controlId` or `appealId` | Cannot read/edit unauthorized cases; response leaks no details of B |
| Select authorized tenant yet pair with another tenant's control ID | Rejected; creates no cross-tenant link |
| Body injects `status=DECIDED`, `approved=true`, `reviewerId` | Fields grant no authority or out-of-band state transition |
| Appeal-only session calls reward-claim API | Granted no normal business permissions |
| Two submissions with same key and same content | Returns same receipt; creates no duplicate appeal/conclusion |
| Same key yet changes control, verdict, or evidence | Conflict reported; old outcome unaltered |
| Two different keys create appeals concurrently on same open scope | Intake constraints enforce allowed case count; valid evidence not lost |
| Old reviewer decides after reassignment | Assignment generation or version fails the request |
| Evidence added while reviewer submits conclusion | Does not commit conclusion as having reviewed new manifest; requires reload/re-review |
| Reviewer self-approves remedy needing two independent people | Fails approval check; never executes |
| Plan scope changes post-approval | Old approval insufficient for new plan |
| H-81 changed version or new H-92 appeared | Old plan neither overwrites new H-81 nor lifts H-92 |
| Control expires while appeal pending | Control lifecycle follows policy; never auto-extended just because appeal is open |
| Executor receives duplicate or late stale event | No duplicate business effect; stale result does not overwrite newer operation |
| Control service commits then loses response | Reconciles or retries same operation; receives exact stored outcome |
| Withdrawal races decision submission | Only one valid transition wins; history reflects exact commit order |
| Lift H-81 while another independent control remains active | Only H-81 lifted; effective permissions still computed from remaining controls |
| Reward already granted by another flow | Successful appeal creates no extra payout violating invariants |

Additionally test transaction failure points:

- Failure before decision commit: no partially committed conclusion, plan, or outbox.
- Commit succeeds then response lost: retry returns prior receipt, creates no new decision.
- Publisher redelivers after crash: consumer keeps one effect for the same operation.
- Action already effective yet appeal service un-updated: status reconciled by operation, not re-applied with a new ID.

Do not demand log row count equals one across all retries: logging multiple attempts may be needed. What must hold is one final conclusion per round, business effects obeying invariants, and traceability of every attempt.

## 13. Tracing the full A-42 flow

1. Recipient of R-204 submits appeal for H-81 from an authenticated session. Server verifies ownership, tenant, and appeal standing; records links to D-17 and the stated version of H-81.
2. Request is retried due to flaky network. Same idempotency key and content returns existing A-42 without spawning A-43. Sending a new key still obeys open-case rules.
3. Reviewer claims A-42 at assignment generation 3, opening a manifest containing both the hold reason and family shared-device info. Device sharing is not treated as proof of duplicate claims.
4. Reviewer cross-checks business events, confirms insufficient grounds to continue holding H-81, and records `OVERTURN`. Transaction saves conclusion, plan lifting H-81 only, audit, receipt, and outbox. If maker–checker applies, the plan waits for independent approval.
5. Before applying, control service checks plan, version, expiration, and authority. If H-81 changed due to new facts, the plan blocks for re-review; if unchanged and eligible, the service lifts H-81 and saves operation OP-61.
6. Response for OP-61 is lost. Executor queries or retries the same operation; service returns the stored result. System creates no second lift and never treats timeouts as grounds to open all holds.
7. User is notified H-81 was lifted after confirmation of effectiveness. If R-204 still lacks payout eligibility or has other controls, status explains that accurately. Reward service still protects budgets and anti-duplication ledgers.

If the conclusion later needs correction, open a linked reconsideration round and create a new plan with proper authority. Decision D-17, A-42's conclusion, and operation OP-61 remain preserved to explain history.

## 14. Pre-launch checkpoints

- Are eligible appellants, representation scopes, and intake paths for restricted accounts clearly defined?
- Does every API and evidence file check exact tenant, subject, and object?
- Do appeals bind by version to the control, decision, and evidence set?
- Do filing, conclusion, and effective remedy have separate states displayed accurately?
- Are stale reviewers, self-approvals, tampered plans, and expired decisions blocked?
- Are retries, crashes, and duplicate deliveries safe across requests, operations, and business invariants?
- Are control expiration, SLA overruns, withdrawals, reopens, and plan revocations governed by clear race rules?
- Are reconciliation, audits, data protection, and remediation paths present when decisions or execution fail?

A well-designed appeal flow enables error correction while preserving permission boundaries and business rules. Correct conclusions must pair with execution on the right object, right version, right scope, and full traceability.
