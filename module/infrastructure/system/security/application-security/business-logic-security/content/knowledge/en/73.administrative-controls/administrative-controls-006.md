# Administrative change review

## 1. Objectives and scope

An administrative change can allow the system to keep functioning normally while losing a critical protective rule. For example, raising the mandatory refund approval threshold from 5 million to 20 million VND causes amounts from 5 million to under 20 million to skip the approval step, if the rule requires approval when the amount is greater than or equal to the threshold.

**Administrative change review** is the process of reviewing the content, scope, conditions, and impact of an administrative change before allowing it to take effect, while also verifying outcomes after application. It links the reviewer's decision to the exact change executed.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, within the **Administrative Controls** chapter. The focus is protecting business invariants, state machines, object-level permissions, transactions, idempotency, and testing logic attack scenarios in administrative change workflows.

After this lesson, you should be able to:

- Identify which changes can weaken business controls without modifying source code.
- Construct versioned change requests with sufficient scope and basis for review.
- Bind approvals to immutable content, prevent self-approval, and prevent post-approval content edits.
- Re-verify conditions at application time, including permissions, baseline configuration, and deadlines.
- Design application, auditing, retries, and recovery without falsely reporting success or overwriting newer changes.

Roles, states, and monetary thresholds in this lesson are design examples. Reviewer headcount and additional requirements must be decided based on the system's real risk.

## 2. Which changes require review?

Administrative changes go beyond granting the `ADMIN` role. Any configuration or control data capable of altering business decisions requires evaluation.

| Change category | Example | Key review question |
| --- | --- | --- |
| Permissions and scope | Adding refund permission, widening scope from one team to entire tenant | What new capabilities does the subject gain combined with existing permissions? |
| Approvals | Changing monetary thresholds, approver count, or eligible roles | Does it create a self-propose-and-self-approve path or skip steps? |
| Business limits | Increasing refund limits, recovery counts, or transaction caps | Which invariants rely on the old limit? |
| States and workflows | Allowing reopening transactions or jumping straight to completed state | Does it bypass intermediate transition preconditions? |
| Data scope | Changing default tenant, queues, data filters, or accessible groups | Does it open unexpected object-level access? |
| Integrations | Changing webhook destinations, payout accounts, or payment provider config | Does it alter where data or money is sent? |
| Operational controls | Changing grant durations, audit config, or alerting rules | Does it destroy detection and traceability? |

Separate **proposal permission**, **review/approval permission**, **application permission**, and **review-policy administration permission**. Do not implicitly bundle them into one omnipotent admin role.

Review can result in approval, rejection, or requesting revisions. Someone clicking "Approve" only has value when they have sufficient information, hold scoped permissions, and the decision binds to a specific change.

## 3. Invariants to preserve across the entire workflow

| Code | Invariant | Example violation |
| --- | --- | --- |
| R1 | Every operation checks exact authorized tenant, environment, and target object | Using staging permission to apply production configuration |
| R2 | Proposers do not self-approve their own requests per separation-of-duties policy | Using a second account of the same person to approve |
| R3 | Approval binds to exact revision, content, and reviewed scope | Approved for one tenant but applied to all tenants |
| R4 | Submitted content is never silently modified | Adding a new permission into JSON after approval |
| R5 | Review requirement policy is determined from a trusted source | Client declares `risk = LOW` to need only one approver |
| R6 | Application conditions remain valid at execution boundary | Using an expired approval or overwriting changed configuration |
| R7 | Internal changes, command outcome, and mandatory audit are consistent on commit | Config changed while audit failed to record |
| R8 | Retries do not create additional applications of the same intent | Timeout causes a permission-grant command to execute repeatedly |
| R9 | No alternative admin path bypasses the same invariants | Bulk API or background job modifies configuration directly |
| R10 | Relaxing review policy does not automatically lower approval requirements for that same change | Proposing to drop second approver and treating current request as sufficiently approved |

Separation of duties must rely on an organization-managed real subject identity, not just role names or distinct email strings. When multiple accounts link to the same staff member, policy must evaluate that relationship. For service accounts, retain both service identity and the initiator or delegator where applicable; never use machine accounts to mask the proposer.

A content hash or audit record does not enforce these invariants by itself. They aid consistency verification and traceability; business services and the storage layer must still block invalid transitions.

## 4. Change records must be sufficient for review

### 4.1. Structure of a revision

A change request may have multiple revisions. Each submitted revision is immutable and has its own set of approvals.

```text
AdministrativeChangeRevision
  changeId
  revisionId
  revisionNumber
  tenantId
  environment
  targetResourceType
  targetResourceId
  expectedTargetVersion
  proposedOperation
  normalizedPayload
  payloadDigest
  proposerSubjectId
  governancePolicyVersion
  dependencyVersions
  riskAssessment
  reasonCode
  evidenceReferences
  executionWindow
  approvalExpiresAt
  state
  version
```

`expectedTargetVersion` describes the baseline configuration used for analysis. `version` is the version of the change workflow record itself. These two values serve two different kinds of contention and must not be used interchangeably.

`dependencyVersions` may include approval workflow versions, role sets, or related policies. Capturing the entire system is unnecessary; capture dependencies that could genuinely alter the review conclusion.

Proposer identity, permitted tenant, and governance policy are resolved or verified server-side. Client-submitted values do not automatically become trusted evidence.

### 4.2. Example submitted content

```json
{
  "changeId": "change-106",
  "revisionId": "change-106-r2",
  "tenantId": "tenant-01",
  "environment": "production",
  "target": {
    "type": "refund_policy",
    "id": "refund-policy-main",
    "expectedVersion": 42
  },
  "operation": "SET_APPROVAL_THRESHOLD",
  "payload": {
    "approvalRequiredFromVnd": "20000000"
  },
  "governancePolicyVersion": "admin-review-v7",
  "executionWindow": {
    "startsAt": "2026-11-23T02:00:00Z",
    "endsAt": "2026-11-23T03:00:00Z"
  },
  "reasonCode": "REFUND_PROCESS_ADJUSTMENT"
}
```

In this example, the current configuration at version 42 has a 5,000,000 VND threshold. Monetary amounts are represented precisely as integer VND strings for this configuration. Representation and units must be clearly specified in schema—never letting the review side read VND while the apply side reads thousands of VND.

On submit, the server checks that the target belongs to the right tenant and environment, reads the baseline config, determines the diff, and computes the digest. Do not accept flags like `approved = true`, `skipReview = true`, or required approver count directly from the request and trust them.

### 4.3. What reviewers must see

A useful review screen does more than display raw new JSON. It should show:

- Before/after values and baseline configuration version.
- Tenant scope, environment, specific object, and determinable blast radius.
- Behavioral meaning: what becomes permitted, forbidden, or no longer requires approval.
- Proposer, reason, test evidence, and related changes.
- Approval requirement policy, current approvals, expiration, and execution conditions.
- Outcome monitoring plan and recovery steps if unexpected effects occur.

For the threshold increase example, the diff should state clearly: "Refunds from 5,000,000 to under 20,000,000 VND will no longer require approval under this threshold rule alone." Other controls must still be evaluated separately. A label like "process optimization" insufficiently describes security impact.

## 5. State machine for requests and revisions

A basic state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit and freeze revision
    SUBMITTED --> APPROVED: Sufficient valid approvals
    SUBMITTED --> REJECTED: Review rejected
    SUBMITTED --> WITHDRAWN: Proposer withdraws request
    SUBMITTED --> INVALIDATED: Dependencies or review content no longer valid
    APPROVED --> INVALIDATED: Conditions or dependencies changed
    APPROVED --> EXPIRED: Expired
    APPROVED --> CANCELLED: Validly cancelled
    APPROVED --> APPLIED: Internal change commits atomically
    APPROVED --> APPLYING: Asynchronous execution flow accepted
    APPLYING --> APPLIED: Effect confirmed
    APPLYING --> FAILED: Confirmed failure
    APPLYING --> RECONCILIATION_REQUIRED: Outcome unknown
    RECONCILIATION_REQUIRED --> APPLIED: Reconciliation confirmed success
    RECONCILIATION_REQUIRED --> FAILED: Reconciliation confirmed failure
```

`APPROVED` means review criteria were met on record, not yet confirming application. The direct path to `APPLIED` is for changes that can commit atomically within the internal database. The path through `APPLYING` is for asynchronous or external flows; do not use one state to mask two different guarantee types.

After submission, requests to edit content must create a new revision in `DRAFT`. The old revision is withdrawn or marked non-applicable; its approvals do not carry over to the new revision. The new revision requires its own diff and review.

Scheduling does not exempt checking expiration or conditions at runtime. In this model, the execution schedule is data attached to a reviewed revision, not permission for the scheduler to alter content itself.

Invalidation can be detected immediately when a dependency changes or when attempting to apply. Even if UI labels have not updated, the execution service must reject revisions whose conditions are stale. Never treat a stored `APPROVED` status in a table as the sole check.

## 6. Reviewing business meaning, not just diff syntax

### 6.1. Evaluating impact and boundaries

Reviewers should walk through a sequence of questions:

1. **Which rule changes?** Identify before/after conditions and edge cases, including greater-than versus greater-than-or-equal operators.
2. **Who gains new capabilities?** Evaluate existing permissions combined with post-change permissions or limits.
3. **Which objects are affected?** Tenants, environments, transaction types, operational teams, and related resources.
4. **Which control step is reduced?** Approvals, limits, state checks, audits, or alerts.
5. **Which execution paths use this config?** Do main APIs, background tasks, batch jobs, and integrations read the same rules?
6. **How do other changes interact?** Do not treat two proposals as independent if combining them creates extra permissions.
7. **Are evidence and recovery sufficient?** Testing on the exact revision, observability, and concrete recovery procedures.

The approval threshold example earlier needs checking at least:

| Amount VND | Old threshold 5,000,000: approval needed? | New threshold 20,000,000: approval needed? |
| --- | --- | --- |
| 4,999,999 | No under threshold rule alone | No under threshold rule alone |
| 5,000,000 | Yes | No under threshold rule alone |
| 19,999,999 | Yes | No under threshold rule alone |
| 20,000,000 | Yes | Yes |

Continue examining total refunds on the same order, splitting one amount into multiple small requests, currency-specific rules, and other approval conditions. Checking those four boundary points helps understand the diff, but does not prove the entire business flow is safe.

One change granting refund-proposal permission and another permitting the same group to approve can create a conflict of duties even if each proposal looks valid alone. Review cumulative impact on the same subject, not merely whether each permission exists in the catalog.

### 6.2. Classifying risk from a trusted source

Reviews can be tiered by blast radius and sensitivity. For instance, changing display descriptions may require fewer controls than changing production approval thresholds. However, classification results must be computed by the server from operation type, target object, before/after data, and governance policy.

Client-supplied `risk`, `requiredApprovals`, or `isEmergency` fields are only input hints if the system allows them, never the final conclusion. An operation reducing auditing or loosening approvals must not self-declare as low risk to evade review.

Policies governing changes to review rules must have an administrative source independent of the data being proposed for modification. A request to drop a second approver must still satisfy current governance requirements for that change type. Never read required approver count from the proposed new value and apply it retroactively to the pending request.

If a change falls outside modeled administrative operations, do not turn it into an arbitrary payload to run SQL or invoke arbitrary methods. Define an operation type with explicit schema, permissions, and conditions before admitting it into the review workflow.

### 6.3. Evidence must match the revision

Test results, impact assessment reports, and recovery docs must link to the exact revision or digest. A report for revision 1 does not validate revision 2 merely because they share `changeId`.

If documents reside in an editable external repository, store the version or content digest to verify against, along with appropriate access permissions. Reviewers must recognize when appendix changes could affect decisions. An unchanged URL does not mean unchanged content.

Automated reviews can verify schema, forbidden-field lists, tenant scope, and test results. Human reviews add judgment on intent, impact, and abuse potential. Both must specify exactly which checks ran; a generic "checked" label is insufficient basis.

## 7. Binding approvals to immutable content

### 7.1. Review envelope and digest

A **review envelope** can be constructed containing all immutable data defining a change's meaning: tenant, environment, target, operation, normalized payload, baseline version, dependencies, execution window, and locked governance policy.

The server validates schema, normalizes, and computes a digest over that envelope. Approval decisions reference `revisionId` and the digest. Workflow state or subsequent approval lists are excluded from hashed content so as not to cause circular references.

Clearly specify:

- Data types, currency units, timezones, and representation of missing/null values.
- Rejecting unsupported fields, duplicate JSON keys, and invalid data.
- Object normalization rules; never reorder arrays when order carries business meaning.
- Bound target scope: one specific target differs from whole-tenant or all-environment scope.
- Envelope algorithm/format version so it remains interpretable later.

Do not hash only the new monetary field while leaving tenant, environment, or target outside. Approved content could be transplanted to a completely different scope with the exact same hash.

Digests detect content mismatches; they neither prove a reviewer had permission nor authenticate the sender. If signatures are used, still manage keys and verify identities, scopes, and expirations. If database records are used, protect creating/modifying decisions and restrict administrative paths.

### 7.2. Recording review decisions

A decision may contain:

```text
ReviewDecision
  decisionId
  revisionId
  reviewedDigest
  reviewerSubjectId
  decision             // APPROVE or REJECT
  reviewerScope
  governancePolicyVersion
  decidedAt
  expiresAt
  evidenceReferences
  reasonCode
```

When a reviewer clicks approve, the request must specify the revision and digest they inspected. The server re-checks reviewer permissions, relationship to proposer, revision state, and workflow version. If the screen is stale, return a conflict so they re-inspect; never silently approve the latest revision.

Approval counts must tally still-valid decisions from independent subjects per policy. Two clicks from one person are not two approvers. If two different groups are required, two people from the same group do not necessarily satisfy the condition.

Appropriate unique constraints on reviewer/revision and version control or workflow locks handle concurrent duplicate approvals. Never simply count decision rows while ignoring revoked, expired, or mismatched-digest decisions.

In this lesson's model, application time also checks that reviewers remain active and sufficiently scoped; related changes invalidating eligibility must require re-evaluation. A system may choose different semantics for historical approvals, but must explicitly document revocation and permission-verification timing rather than varying per endpoint.

## 8. Applying changes: closing the gap between review and execution

### 8.1. Re-verifying after approvals are gathered

Between review and application, baseline config, staff permissions, or governance policies can change. `APPROVED` status does not automatically freeze those conditions.

Before applying, confirm:

- Executing actor still has permission on the exact tenant, environment, and target.
- Exact approved revision, matching digest, not already applied or canceled.
- Sufficient valid decisions, with no self-approval or conflict of duties.
- Expiration and execution window still satisfy contract.
- Target version and dependencies still match the reviewed baseline.
- Operation still satisfies mandatory business constraints, not just review requirements.

Define clearly when expiration is evaluated. For example, this lesson uses the server timestamp when execution is accepted after acquiring needed locks and immediately before mutating; record that decision timestamp. For delayed tasks, the scheduler must re-evaluate at this step rather than relying on when the task was scheduled.

### 8.2. Transaction pseudocode for internal changes

The following is Java-like pseudocode describing component responsibilities, not directly compilable code:

```java
ApplyReceipt apply(Principal actor, ApplyChangeCommand cmd) {
    Tenant tenant = tenantAccess.requireAuthorizedTenant(actor, cmd.tenantId());
    validateRequest(cmd);

    return transaction.execute(() -> {
        // Lock following a uniform protocol/order, then re-read data to verify.
        LockedApplyContext ctx = applyLocks.loadAndLock(
            tenant.id(), cmd.changeId(), cmd.revisionId()
        );
        ChangeRevision revision = ctx.revision();
        policy.requireVisible(actor, revision);

        CommandEntry command = idempotency.reserveOrLoad(
            tenant.id(), actor.id(), "APPLY_ADMIN_CHANGE", revision.id(),
            cmd.idempotencyKey(), canonicalFingerprint(cmd)
        );
        if (command.isCompleted()) {
            policy.requireCanReadReceipt(actor, revision, command);
            return command.savedReceipt();
        }

        revision.requireVersion(cmd.expectedChangeVersion());
        revision.requireState(APPROVED);
        policy.requireCanApply(actor, ctx);
        governance.requireUnchangedAndValid(ctx);
        dependencies.requireReviewedVersions(ctx);
        approvals.requireValidForExactRevision(ctx);
        digestVerifier.requireMatchesReviewedEnvelope(revision);
        revision.requireExecutionAllowedAt(clock.instant());

        RefundPolicy target = ctx.refundPolicy();
        target.requireVersion(revision.expectedTargetVersion());
        target.applyAllowedOperation(revision.operation(), revision.normalizedPayload());
        refundPolicies.saveWithVersionCheck(target);

        revision.markApplied(target.version(), command.operationId());
        changes.saveWithVersionCheck(revision);
        AuditEvent applied = auditFactory.changeApplied(actor, ctx, command.operationId());
        auditRepository.append(applied);
        outbox.append(applied);

        ApplyReceipt receipt = ApplyReceipt.applied(revision, target.version());
        idempotency.complete(command, receipt);
        return receipt;
    });
}
```

The executed payload comes from the verified immutable revision, never a new payload from the `apply` request. Policy and input checks must still restrict operations and editable fields; an approved revision is not a license to write arbitrary attributes.

`loadAndLock` must be implemented per the real concurrency model, covering target, governance, or permission records needing protection. Locking only the revision does not prevent another transaction from revoking a reviewer or changing policies. Revocation/update paths must coordinate with the locking protocol or versioning mechanism capable of preventing interleaved changes at the chosen boundary.

Keep transactions short and lock order consistent. Never fetch reports from URLs, send emails, or wait on slow services while holding locks. If evidence resides outside the database, fetch and verify an immutable version via an appropriate mechanism beforehand, then bind the verified reference to the revision.

### 8.3. Conditional updates

The SQL example below illustrates an overwrite guard for threshold config, after checking permissions and approvals inside the transaction:

```sql
UPDATE refund_policy
SET approval_required_from_vnd = :approved_value,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :authorized_tenant_id
  AND environment = :reviewed_environment
  AND id = :reviewed_target_id
  AND version = :reviewed_target_version
RETURNING id, version, approval_required_from_vnd;
```

Parameters `reviewed_*` and `approved_value` come from the verified record. If zero rows are updated, do not record `APPLIED` or emit a success notification. In the illustrative transaction, target mutation, revision state, audit, outbox, and idempotency result commit or roll back together.

If the target moved from version 42 to 43, do not silently grab version 43 and apply the old proposal. Create or re-evaluate a revision against the new baseline. Systems can version configuration subsections to reduce unrelated contention, provided they prove the split subsection cannot affect review conclusions.

## 9. Retries, rollouts, and distributed effects

### 9.1. Idempotency of the apply command

Idempotency scope must include tenant, actor, command type, revision, and key. The fingerprint reflects normalized command content. Same key with different content is rejected; same key and content replays the stored receipt if the caller still has view permission.

A design must handle:

- Client timeout after commit: retry returns old result, does not apply a second time.
- Two concurrent requests with same key: uniqueness and transactions coordinate so only one takes effect.
- Two different keys trying to apply the same revision: state machine and per-revision execution constraints still block the second.
- Process crash before commit: transaction created no success outcome; retry follows actual persisted state.
- Key retention expiry: key protection may expire, yet an already `APPLIED` revision still must not re-apply as new.

Never use an idempotency key as authorization evidence. Also never use one fixed key per target for all future changes, since a target can have multiple valid revisions.

### 9.2. Multi-object changes and configuration caches

A proposal to "apply to all current tenants" may affect a different target set by execution time. Bind the reviewed scope using an immutable list/manifest or a bounded selection rule with well-defined verification conditions. Never let a client-resent filter at apply time expand scope.

For a batch of targets, decide atomicity upfront:

| Model | What must be specified |
| --- | --- |
| Single transaction for whole batch | Lock contention, execution time, and rollback on partial failure |
| Commit per target | Partial states, rollout order, stop points, and retrying only unfinished parts |
| Staged configuration | How new versions publish, switch effective version, and handle unsynced consumers |

Do not mark an entire batch successful merely because commands were enqueued. For external or multi-shard execution, `APPLYING` and reconciliation-required states express inconclusive effects. Canceling a schedule does not revert targets already mutated.

If config updates in the database while nodes hold stale caches, distinguish **persisted version** from **effective version serving requests**. In section 8's internal flow, `APPLIED` confirms commit on the modeled target; it does not prove every consumer switched versions.

For sensitive controls like permission revocation or lowering limits, provide proper version distribution/checking and define behavior for nodes running stale config. Sensitive operations may need blocking when a node does not meet a minimum version. Never merely broadcast a cache invalidation message and assume the whole system is synchronized.

### 9.3. Application conditions for background tasks

Schedulers or workers must have dedicated service identities, scopes, and execution permissions. They only apply authorized revisions, re-check versions and execution windows, and log audits with both service actor and related initiator.

If authorization locks at command acceptance while effects occur later, specify cancellation/revocation during the wait window. If policy requires re-checking at execution time, workers must perform it. Either semantics can suit different business flows; do not let them differ accidentally between UI and worker.

If an external service times out, keep an undetermined state and the original command ID for reconciliation. Never label it a definitive failure and send a new command that could create a second effect.

## 10. Emergency changes and rollbacks

### 10.1. Emergency exceptions must be scoped

Incidents may require shortened review times or a different reviewer group per policy. Emergency mechanisms must specify eligible actors, change types, tenants/environments, durations, incident basis, and post-review steps.

An `emergency = true` flag in the request is insufficient. Emergency permissions must be granted from a trusted source and checked per command. A grant allowing shorter wait times does not automatically permit switching tenants, self-granting extra permissions, or disabling audits.

Non-bypassable conditions must be stated, such as operation schema, scope constraints, overwrite protection, and mandatory auditing. If reviewer count is reduced, that must come from governed exception policy, never dictated by the change payload itself.

Post-review must reconcile executed content against grant scope, actual impact, and the state of temporary measures. Grant expiration does not automatically revert changed configuration; temporary configuration needs its own termination plan.

### 10.2. Rollback is a new business change

Rollback typically means creating a new revision to restore desired behavior on top of the current baseline. It requires permissions, policy-compliant review, and corresponding audits.

For example, revision r2 changed the threshold from 5 million to 20 million on target version 42 to 43. Afterward, another valid change created version 44. A rollback command must not overwrite version 44 with the entire version 42 snapshot, as that could wipe unrelated newer changes.

Identify which fields to restore, reconcile against the current baseline, and re-evaluate dependencies. A previously accepted old value is not necessarily safe now. Restoring old permissions or auth settings could reopen a previously revoked capability.

Some effects cannot be undone via configuration: transferred funds, exported data, or permissions already used to create other resources. Those require separate compensation/reconciliation actions with matching business conditions and reviews. Never declare an incident resolved solely because a config value returned to its old number.

## 11. Auditing and post-application review

Traces must connect all stages: revision creation, submission, each review decision, invalidation/expiration, execution acceptance, commit or effect confirmation, reconciliation, and rollback.

| Evidence group | Data to link |
| --- | --- |
| Content | `changeId`, `revisionId`, digest, operation, target, and scope |
| Subjects | Real proposer, real reviewers, applying actor, executing service |
| Basis | Governance policy, permission decisions, approvals, exception grants if any |
| State | Baseline version, post version, states, and checked dependencies |
| Causality | `operationId`, `eventId`, correlation, and external command references |
| Outcome | Accepted, committed, effective within defined scope, or pending reconciliation |

Commit events must be persisted atomically with internal mutations; outboxes forward them post-commit. Relays and consumers need deduplication since events can be delivered multiple times. Replaying a receipt creates no evidence of a second application.

Never write config secrets, tokens, or authentication data into diffs or audits. For secret changes, log change type and appropriate secret version references, without exposing full old/new values to reviewers who have no need to know. Permission to read or export audits must also be restricted by tenant and investigator role.

Post-application review should verify:

- Actual target and version match the approved revision.
- Which consumers now run the effective config and whether any remain unsynced.
- Whether business metrics changed as expected or show signs of increased abuse.
- Any failed operations, partially applied targets, or undetermined external effects.
- Whether temporary permissions/grants and recovery schedules terminated as planned.

For the refund threshold example, monitor the count and total value of refunds between 5 million and under 20 million, split-request patterns, and anomalous actors. Metrics must be interpreted alongside real traffic and processes rather than treating every transaction in that band as fraud.

Also monitor the health of the review mechanism itself: effective changes lacking matching revisions/decisions, audit failures, outbox backlogs, and admin paths writing directly to config. If the same buggy code produces both bad config and bad audits, having events does not prove review worked; use an independent reconciliation source proportionate to risk.

## 12. Testing logic bypass paths

The scenarios below are test ideas for systems implementing administrative change review. Inspect API decisions, persisted state, and actual effects.

| Scenario | Result to prove |
| --- | --- |
| Proposer self-approves or uses another account linked to same subject | Separation-of-duties policy blocks defined cases |
| Reviewer holds role but wrong tenant/environment/target | Cannot create a valid decision |
| Client asserts low risk or zero required approvers | Server still enforces trusted governance policy |
| Edit payload, environment, or target set post-submit | Blocked or creates new revision; old approvals do not apply |
| Approve from stale screen when revision changed | Conflict raised; never auto-approves latest version |
| Replay decision for revision with different digest | Not counted in valid approval set |
| One person submits approve twice or two concurrent requests | Not counted as two independent reviewers |
| Revoke reviewer permission or change governance before apply | Follows chosen semantics; in this lesson, re-checks and rejects when invalid |
| Target changes from version 42 to 43 after review | Revision based on 42 does not overwrite; must re-evaluate against new baseline |
| Concurrent policy/dependency change during apply | Concurrency protocol prevents checking stale data then executing on changed conditions |
| Apply before/after window or post-expiration | Rejected per defined evaluation timestamp |
| Two different keys apply the same revision | At most one effective transition |
| Timeout after commit then retry same key | Returns old receipt if still allowed to view; does not mutate config twice |
| Induce audit/outbox failure before commit | Transaction rolls back; no new target or fake `APPLIED` state |
| Per-target batch update stops mid-batch | Accurately shows applied and unfinished parts; retry does not duplicate effects |
| Node retains stale config cache after permission-restricting change | Behavior obeys designed minimum-version/sync rules |
| Call bulk API, other admin endpoint, or background task | Same invariants and review basis still required |
| Send emergency flag without valid grant | Workflow not bypassed |
| Change review policy to waive missing required approval | Current request remains bound by trusted governance |
| Rollback while target has newer changes | Does not overwrite newer version or blindly restore full snapshot |
| Test evidence or appendix edited after review | New evidence not silently treated as reviewed content |
| Provider applies effect while response times out | Preserves reconcilability via original ID; no arbitrary conclude-and-resend |

For race condition testing, use barriers or synchronization points so transactions truly overlap. Two sequential requests do not prove concurrency safety. Locking, uniqueness, and rollback tests should run against the corresponding database engine during implementation.

Reconcile target, workflow version, review decisions, successful operation count, audit, idempotency, and outbox. For external effects, check confirmation evidence or undetermined states as well. A passing HTTP code alone is insufficient to prove invariants held.

Pseudocode and scenarios in this lesson describe designs; they are not test results of a deployed system.

## 13. Design checklist

1. Every sensitive change type has an explicit operation/schema, target, and business conditions.
2. Reviewers see the diff, behavioral meaning, scope, and evidence for the exact revision.
3. Trusted governance determines review tier; a change never lowers requirements for itself.
4. Separation of duties, reviewer scope, and exact-digest approvals are checked at appropriate boundaries.
5. Submitted content is immutable; edits, baseline changes, or lost preconditions trigger re-evaluation per policy.
6. Application enforces versioning, deadlines, concurrency, idempotency, and atomic auditing accordingly.
7. Rollouts, caches, and external services have explicit outcome, reconciliation, and recovery definitions.
8. Emergency exceptions and rollbacks have matching permissions, scope, traces, and reviews.

A trustworthy review workflow must preserve the link between inspected content, issued decisions, and changes that actually take effect. That link must be protected across data models, permissions, state machines, and transactions across every administrative path.
