# Approval workflow

## 1. Approval Is a Precondition for Executing a Specific Action

An approval workflow is a process defining who may propose a change, who may decide, which conditions make a decision valid, and how the system executes that change. In business logic security, approval must bind to a specific action and content; an "Approve" button or a boolean field `approved = true` is insufficient to describe secure conditions.

For example, a learning platform requires two independent people to approve modifying a published grade. If the requester can change the learner or the new grade after gathering enough votes, the workflow still records two clicks yet no longer controls the right change. If a worker trusts an `approved=true` message alone, callers can find paths executing without passing through approval.

In the security requirements module, the goal is to translate those risks into verifiable conditions: right subject, right scope, right content and revision, sufficient valid decisions, right state, and only permitted side effects. Link them to execution architecture, audit evidence, and test plans across the development lifecycle.

[CWE-841 — Improper Enforcement of Behavioral Workflow](https://cwe.mitre.org/data/definitions/841.html) describes weaknesses where a system fails to ensure required steps occur in the required order or timing. Approval workflows can suffer this weakness via step skipping, decision reuse, state tampering, or executing when conditions no longer hold.

This lesson uses a multi-tenant learning platform with modifying a published grade as the primary scenario. Role IDs, approver counts, deadlines, and thresholds in this lesson are hypothetical policies illustrating specification writing; they must be decided per real risks and organization.

## 2. Identifying Sensitive Actions, Assets, and Abuse Chains

Do not start with "every operation needs two approval levels." First identify impact, beneficiaries, reversibility, and who could abuse existing permissions. One action may need content approval; another may need step-up identity verification or automated policy checks. Each mechanism addresses a different condition.

| Action in Platform | Critical Content Requiring Approval | Asset to Protect |
|---|---|---|
| Modify published grade | Learner, class, old/new grade, reason, evidence, and record version | Integrity of academic records |
| Exception tuition refund | Charge, amount, currency, recipient, reason | Transaction integrity and permitted limits |
| Export learner data | Tenant, learner set, data fields, destination, purpose, expiration | Data confidentiality and sharing scope |
| Grant administrative role | Recipient subject, tenant/resources, permission set, duration | Prevent privilege escalation |
| Publish special material | Content version, publication scope, and usage conditions | Prevent accidental disclosure or unapproved content |

Cross-cutting risks:

| ID | Abuse Chain or Flaw | Invariant to Preserve |
|---|---|---|
| R-APP-01 | Creator uses another account or multiple roles to self-approve | Positions requiring independence are not held by the same subject |
| R-APP-02 | Altering payload, target, or evidence file after approval | Decision applies only to the exact reviewed content and version |
| R-APP-03 | Calling execution API directly or setting state from client | All side effects pass mandatory approval conditions |
| R-APP-04 | Reusing ticket, callback, or message to execute repeatedly | One decision grants execution authority within permitted scope and count only |
| R-APP-05 | Concurrent approve/cancel/edit creates contradictory state | State transitions and execution rights have consistent ordering |
| R-APP-06 | Role revoked, request expired, or policy changed yet still executes | Final gate enforces current validity conditions per contract |
| R-APP-07 | Delegation, escalation, or override bypasses independence requirements | Exception paths have dedicated conditions, scope, and evidence |
| R-APP-08 | Missing or tampered logs; approval screen hides critical data | Reconcilable who approved what content and actual outcomes |

Multi-person approval reduces some single-actor abuse possibilities but does not eliminate collusion, multi-account compromise, or rubber-stamp approvals without review. Threat models must document residual risks alongside identity, authorization, content-display, and investigation controls.

## 3. Separating Roles and Defining Required Independence

Roles typically include requester creating proposals, approver making decisions, executor running the task, policy administrator managing rules, and auditor reading evidence. One person may hold multiple roles in an organization but must not necessarily exercise all of them on the same request.

[AC-5 in NIST SP 800-53 Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf#page=63) requires organizations to identify duties requiring separation and define access authorizations supporting that separation. Applied to design here, specify conflicting duty pairs and how to verify them on a concrete request; never infer a generic approver count from the control name.

| Role | Illustrative Permissions | Constraint on Grade-Change Request |
|---|---|---|
| Requester | Create, edit draft, submit, and request cancel per state | Cannot contribute an approval vote for requests they proposed |
| Academic supervisor | Approve academic grounds within assigned classes/tenants | Cannot self-approve own requests; cannot fill the other control slot with same identity |
| Records controller | Approve record and workflow compliance | Differs from academic supervisor and requester |
| Execution service | Apply exact command meeting all conditions | Cannot cast human approval votes; cannot alter approved payload |
| Policy admin | Propose/deploy rule changes via separate workflow | Cannot lower quorum for a single request to bypass controls |
| Auditor | Read records within assigned scope | Cannot alter decisions or execution states |

"Two different people" must be determined via subjects with trustworthy identifiers. Two usernames can belong to the same employee; one account can be delegated from the requester. If the organization requires person-level separation, the system must link accounts to appropriate subjects and control link lifecycles. Never use display names, self-entered emails, or client-sent claims to judge independence.

Static separation can prevent one subject from concurrently holding two conflicting roles. Dynamic separation can allow holding multiple roles while forbidding exercising them in the same transaction. The grade-change profile uses dynamic separation per request: requester and two approvers must be three distinct subjects; one subject holding both approval roles counts for at most one slot.

Permission scope is also mandatory: holding academic role in tenant A does not suffice to approve tenant B, another class, or out-of-authority change types. Task assignees do not necessarily hold approval authority at action time. Assignment aids coordination; authorization decides whether the action is permitted.

A service account does not become a "second person" merely by having a distinct ID. If an organization permits automated decisions under certain conditions, explicitly call it an automated policy, naming data sources, scope, and audit; never use it to satisfy human independence counts required by the specification.

## 4. Freezing Approval Content and Managing Versions

A submitted request needs a snapshot containing decision-relevant data. For grade changes, this includes tenant, class, learner, grade object, expected current value, proposed value, reason, and evidence. Important references must point to exact content versions, not merely mutable URLs.

Example server-managed snapshot:

```json
{
  "requestId": "apr-731",
  "requestVersion": 3,
  "tenantId": "tenant-a",
  "operation": "CHANGE_PUBLISHED_GRADE",
  "requesterSubjectId": "staff-21",
  "target": {
    "gradeRecordId": "grade-918",
    "classId": "class-12",
    "expectedRecordVersion": 52
  },
  "change": {
    "expectedCurrentGrade": "7.0",
    "proposedGrade": "8.0",
    "reasonCode": "RECHECK_RESULT"
  },
  "evidenceRefs": [
    {
      "documentId": "review-report-44",
      "documentVersion": 2
    }
  ],
  "approvalPolicyVersion": "grade-policy-v5"
}
```

Grade values and scales here are illustrative data only. The server must fetch and verify baseline data; clients must not self-declare `requesterSubjectId`, tenant, or policy version to gain permissions. If the API accepts target IDs or expected versions, those are data to cross-check and authorize.

Snapshots need canonicalization rules and storage protection. Digests help verify content, yet a hash sitting alongside a mutually editable payload does not prove integrity. If using signatures, manage keys and verify exact context; if using server storage, enforce permissions, edit controls, and appropriate history. Choose mechanisms based on real risk and architecture.

Every decision-meaningful change must create a new version without inheriting prior-version votes. For instance, changing learner, new grade, business reason, evidence, data destination, or amount alters approved content. This profile allows editing certain non-decision display metadata only via an explicit allowlist and still with audit; never assume every field named "note" is harmless.

When a submitted request needs edits, the old version is preserved and marked no longer executable via a valid state transition. Create a new draft version and resubmit. Once execution starts, changing outcomes requires a new adjustment or compensation workflow; never rewrite old request history to look as if different content was approved.

Evidence files also need access controls, content controls, and versioning. A document keeping the same ID while replaced with another revision must not carry over votes based on the old revision. Never require approvers to open macros or download executable content merely to complete an approval.

## 5. Specifying the State Machine and Permitted Transitions

Separating review state from execution state prevents confusing "eligible for approval" with "executed successfully." The example profile uses per-version review states as follows:

| State | Meaning | Main Permitted Actions |
|---|---|---|
| `DRAFT` | Drafting, no valid votes yet | Edit per permissions; submit to create review snapshot |
| `PENDING` | Collecting decisions for current snapshot | Approve/reject/return per permissions, cancel/expire per guards |
| `APPROVED` | Met review policy at evaluation time | Eligible for final gate; does not assert side effects occurred |
| `RETURNED` | Additional content requested | Create new version to edit and resubmit |
| `REJECTED` | Received effective rejection decision | Must not execute this version |
| `CANCELED` | Successfully cancelled before point of no cancellation per contract | Do not start new side effects from this version |
| `EXPIRED` | Expired before accepted for execution | Do not start execution; must resubmit per policy |
| `SUPERSEDED` | Replaced by a valid newer version | Do not use old version votes to execute new version |

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit snapshot and select policy on server
    PENDING --> APPROVED: Sufficient valid decisions
    PENDING --> REJECTED: Accept rejection decision
    PENDING --> RETURNED: Request additions
    PENDING --> CANCELED: Valid cancel
    PENDING --> EXPIRED: Timed out
    PENDING --> SUPERSEDED: Replaced by valid new version
    APPROVED --> PENDING: Approval conditions no longer met before execution
    APPROVED --> CANCELED: Cancel before execution claim
    APPROVED --> EXPIRED: Expired before execution claim
    APPROVED --> SUPERSEDED: Version replaced before execution claim
```

After `RETURNED` or `SUPERSEDED`, editing creates a new version; never move a closed version back to draft and overwrite content in history. Request-level lifecycle management may display the current version, yet data and votes must remain separated by version.

Separate execution states may include `NOT_STARTED`, `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED_FINAL`, and `UNKNOWN`. `QUEUED` means only that work was saved per contract, not that conditions hold when the worker runs. `UNKNOWN` means side effects are undetermined, not automatically safe failure to retry.

Each transition needs actor, source state, permissions, version, data conditions, and allowed side effects. Clients must not pick target state by patching generic entities. The `approve` API also must not skip checks merely because an earlier request returned sufficient permissions.

Define races among decisions. In this profile, normal approve/reject are accepted only in `PENDING`. If a rejection commits first, subsequent approvals are rejected. Once the final decision moved to `APPROVED`, a later rejection must not silently rewrite history; a separate recall/stop action prior to execution claim may be needed. Never promise "any reject always wins" without specific ordering and decision points.

## 6. Quorum Rules, Step Ordering, and Policy Validity

Approval policy must answer who is needed, how many independent people, in what sequence, within what scope, and for how long. "Two levels" may mean two distinct role groups; "two votes" may mean any two qualified subjects in one group. Those two meanings are not interchangeable.

The published-grade-change profile requires one approval from academic supervision and one approval from records control. Both belong to the exact tenant/class, differ from the requester, and differ from each other. Both roles may approve in parallel; each subject occupies at most one slot, even if holding both roles. If business rules require the second step to view the first step's decision, switch to a sequential policy and enforce that condition server-side.

```text
eligible_decision(d, request_version, now) requires:
  exact request, version, and compatible policy;
  exact content snapshot;
  actor authorized in scope per policy;
  actor does not conflict with requester or filled slots;
  decision unrevoked/uninvalidated and unexpired;
  authentication/step-up method met requirements at decision time.

quorum_met requires two valid APPROVE decisions:
  one for academic slot and one for records control slot;
  by two independent subjects;
  no terminal or blocking states per policy.
```

Do not merely count rows of `APPROVE` in a table. Retries can create multiple events for one subject; one person can hold multiple accounts; two decisions can belong to two different versions. Counters are meaningful only after filtering eligibility and independence constraints under the same snapshot and policy.

Policy version is selected server-side upon submission and stored to explain history. This example still checks current safety conditions before execution: an old policy version must not proceed if emergency invalidation occurred or it is no longer permitted. When policy changes, define rules for pending requests: retain old policy with bounds, migrate to new policy and re-approve, or cancel. Never guess based on when the client opened the screen.

Thresholds by money, data type, or privilege level must use verified data and consider request splitting to evade thresholds. If controls target aggregate related changes over a time window, specify the aggregation scope; a per-request threshold alone does not protect totals across many requests.

Cases with no eligible approvers left need an operational state and owner. Never auto-lower quorum or allow requester self-approval merely due to staffing shortages. Exception rules need separate identifiers and controls rather than becoming an unrecorded default branch.

## 7. Decisions Must Bind to Identity and Data Viewed by Approver

Approval screens must display decision-impacting attributes: who is modified, what changes, in which scope, before/after values, reason, evidence, and version. Never display only a title editable by the requester. Critical data must come from the server snapshot; free-text descriptions must render safely, avoiding misleading content or scripts.

[OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) details principles for binding decisions to critical data, enforcing controls server-side, and performing final checks before side effects. Applied to this profile, approvers submit decisions for a specific request ID/version; the server re-verifies scope, state, and related data.

Example decision API accepts only:

```json
{
  "requestVersion": 3,
  "decision": "APPROVE",
  "reasonCode": "EVIDENCE_CHECKED",
  "expectedWorkflowVersion": 18
}
```

Request ID resides in the API path or context per schema. Subject, tenant, actual roles, and authentication level come from trusted context and policy, not from client-sent `approverId` or `isAdmin` fields. `expectedWorkflowVersion` guards against updates from stale screens and must be matched server-side; it grants no permissions itself.

Sensitive operation profiles may require step-up authentication fresh within five minutes at decision time. Specify accepted methods and how they bind to the exact action; an earlier login session with MFA does not prove the user consented to this content. If expired or unverifiable, record no valid vote.

If using cookie sessions, decision endpoints need architectural CSRF protection; all methods must prevent actor spoofing and verify permissions server-side. Never perform approve/reject via side-effecting GETs. Email links should lead recipients to a view/authentication page; link-scanning bots or browser previews must not accidentally cast decisions.

If a design allows decisions via specialized tokens, tokens must have scope, expiration, request/version/action/subject bindings, and single-use/anti-reuse per contract. Never put sensitive data in URLs or let request A's token approve request B. "Task assigned" notifications or sent emails are not decision evidence.

Bulk approval must check every request, version, and scope; responses must specify which items were accepted. Never apply an "approve all" checkbox to search results that changed after the screen opened without reconciliation conditions. Content and confirmation flows must suffice for the approver to know the exact set of actions they are deciding on.

## 8. Concurrency Control, Expiration, and Permission Revocation

Workflows must preserve safety conditions when multiple requests act simultaneously. Transactions, locks, version-conditional updates, or equivalent mechanisms may be used; acceptance criteria require consistent ordering of decisions and side effects at the authoritative source.

| Contention | Outcome to Specify |
|---|---|
| Two approvals by same subject/version | Does not increment approver count; retries do not extend validity |
| Two approvers update from same old workflow version | Does not overwrite decisions; conflicts returned clearly or merged safely |
| Approve and edit payload | Votes do not apply to other payloads/versions; old version cannot execute after valid supersede |
| Final approval and reject | Outcome follows defined state-transition order; never both rejected and started execution |
| Cancel and worker claim execution | Clear cutoff where cancel still succeeds; never return cancel success and start new side effects |
| Two workers claim same job | Only one valid execution right; retries produce no second change |

The illustrative profile chooses a 24-hour max approval wait from submission. Once quorum is met, execution-start authority lasts until the earlier of the original wait deadline and 30 minutes after the quorum-completing decision. At the boundary `now == expiresAt`, starting execution is disallowed. Timestamps are determined by the server and persisted durably; never use browser-reported timestamps.

In this verification profile, grade-change decisions require valid step-up no older than five minutes when deciding. The 30-minute execution-start window does not mean users must repeatedly tap MFA throughout the entire waiting period; those are distinct conditions. If policy requires re-authentication at execution time, add that condition and specify which actor performs it.

Expiration jobs may run late; the final gate must still compare real time against stored deadlines. A row still reading `APPROVED` is insufficient if expired. Wall-clock time for durable deadlines needs controlled sources and skew bounds; internal processing durations may use monotonic clocks. Test plans must state clock sources and acceptable tolerances.

The profile also requires re-evaluating scope permissions of the requester and approvers prior to starting execution. When an approver loses effective role authority before the final gate, historical votes stay as evidence yet no longer count toward active quorum; the request returns to awaiting evaluation per policy. Never delete votes to hide changes, and never keep relying on JWTs carrying old roles without meeting freshness contracts.

Clearly define when revocation takes effect in the architecture. If permissions sync asynchronously, one cannot promise instant blocking across all services via a single cache check. To guarantee revocation takes effect prior to the final gate, the gate must use authoritative state/epoch or an equivalent mechanism with designed consistency boundaries. If only a bounded lag window is achieved, state that limit and accepted risk.

A final gate that already accepted execution does not automatically undo tasks because roles changed immediately after. Distinguish "preventing start after effective revocation" from "revoking already-started tasks." The latter may require fencing, target-side cancellation, or compensation workflows. The grade-change profile places the decision point close to data mutation and claims no automatic cross-system rollback.

## 9. Placing the Final Gate Where Side Effects Occur

Workers, internal APIs, cron jobs, and admin tools can all be execution paths. If only the public controller checks approval, another path can bypass it. The side-effect-creating component must verify execution authority for the exact request/version and current conditions; workflow notifications must not replace authoritative evidence.

Before changing grades, the profile's final gate checks at minimum:

1. Request/version is executable, matches tenant, operation type, and snapshot integrity.
2. Review state, timing, and blocking conditions still allow execution; not cancelled, superseded, rejected, or expired before execution acceptance.
3. Sufficient votes exist matching snapshot/policy, scope, and independent subjects; current revocation/policy conditions evaluated per contract.
4. Target grade record still sits at expected version and current value. If another modification occurred, never apply a decision based on old data to the new state.
5. Executor holds least privilege for exact target and action; never substitute client-supplied targets for snapshot targets.
6. Execution authority/idempotency key has not been consumed in ways producing duplicate side effects; mandatory audit can persist with required guarantees.

When request, grade record, and audit/outbox share a database, a transaction can bind condition checks, conditional grade updates, execution outcome recording, and evidence records. Verify isolation levels and conflict handling; merely saying "has transaction" does not prevent lost updates if inner operations are wrong.

If the grade record moved from version 52 to 53 due to another valid change, the request targeting version 52 must halt for reconciliation/re-approval per policy. Never auto-swap `expectedRecordVersion` to 53 and execute the same votes. That is a decision-meaningful context change.

For external targets, workflow database transactions do not cover remote side effects. Commands need identity, scope, integrity-protected content, execution deadlines, and target-side deduplication or equivalent reconciliation. Consumers must not merely verify message signatures and trust long-stale states. Execution paths must uphold the final gate contract and exact point where execution authority is claimed.

Enqueuing a notification does not mean executed. An outbox ensures dispatch intent persists alongside internal state, yet does not automatically create exactly-once semantics for every service. If response is lost when a remote task may have completed, record `UNKNOWN`, query/reconcile under stable identifiers, and never resend with a new identifier merely to "try just in case."

Successful cancellation is defined prior to effective execution claim. If a worker won the claim and contract no longer permits cancellation, the API must return too late or ongoing-handling status rather than returning a false `CANCELED`. When stopping post-claim is required, design cancellation/fencing and verify target enforcement. Already-occurred side effects need dedicated adjustment workflows rather than rewriting history as "never executed."

## 10. Delegation, Escalation, and Emergency Exceptions

Delegation must be a scoped authority: who delegates to whom, in which tenant/request type, up to what limit, for what duration, and whether sub-delegation is permitted. An employee on leave does not authorize team members to use their identity or shared login sessions to approve on their behalf.

When a delegate decides, store both the actual acting actor and delegation basis. Verify both delegation validity and conflict-of-interest per policy. Never let a requester delegate to another of their own accounts and count as an independent approver. If the same delegator represents two roles requiring independence, clarify whether policy permits two delegates from that same source of authority; the grade-change profile does not allow it by default.

Reassigning tasks must not copy the old person's vote to the new person. Recorded votes are historical decisions of the original actor; continued validity when actors or delegations change follows published rules. Updating task assignees without checking eligibility creates a gap between coordination and authority.

Escalation typically means reminders, reassigning to another eligible person, or moving up management chains per policy. SLA expiration must never auto-approve. If 18 hours pass inside a 24-hour window without enough votes, the system may alert and reassign; original deadlines and quorum must not silently relax.

Emergency exceptions require an explicit workflow type: permitted actions, authorized activators, verification conditions, narrow scope, expiration, evidence, and post-review. For example, operational recovery paths need not allow editing grades or exporting all data. Never use a requester-sent `emergency=true` field to bypass controls.

Post-incident review supports detection and remediation but does not replace pre-execution preventive controls. If an organization accepts an emergency flow with fewer votes, record it explicitly as an exception carrying distinct risk, rather than reporting normal quorum was met. Never let administrators silently flip rows to `APPROVED` to dodge workflows.

Policy administration, role assignment, and delegation granting also require authorization and audit. One person can defeat two-person controls if allowed to self-grant roles, edit policies, and delete history unchecked. Protection scope must cover the administrative chain, not just vote-recording endpoints.

## 11. Audit, Record Read Access, and Operability

Records must answer: who proposed, which content version, who viewed and decided what, under which policy, any delegation/step-up, when conditions were met, what the executor did, and which outcomes remain undetermined. A log line saying "approved" lacking request version and actor fails reconciliation.

Illustrative decision record:

```json
{
  "eventType": "approval_decision_accepted",
  "eventId": "evt-9921",
  "occurredAt": "2026-11-27T09:00:00Z",
  "tenantId": "tenant-a",
  "requestId": "apr-731",
  "requestVersion": 3,
  "workflowVersionBefore": 18,
  "workflowVersionAfter": 19,
  "policyVersion": "grade-policy-v5",
  "actorSubjectId": "staff-32",
  "approvalSlot": "academic-supervision",
  "decision": "APPROVE",
  "reasonCode": "EVIDENCE_CHECKED",
  "snapshotDigestRef": "protected-snapshot-record-731-v3",
  "delegationRef": null,
  "authenticationEvidenceRef": "auth-context-551"
}
```

Authentication evidence IDs are not raw OTPs, cookies, access tokens, or biometric data. Records retain only policy-necessary data; learner data, grades, documents, and personal reasons require appropriate read permissions and retention. Request lists, search screens, notifications, audit exports, and file links must all maintain tenant isolation and role scope.

Event logs must be protected against unauthorized modification or deletion and reconcilable with authoritative state. Hash chains or signatures aid tamper detection if keys/anchors and admin rights are protected; they do not prove actors reviewed carefully or input data was truthful. Never call every hashed record non-repudiation evidence.

Mandatory audit for decisions and side effects must persist durably per contract. If using an outbox to forward to an audit store, audit intent records must save under appropriate conditions; temporary transport failure does not allow dropping events. If mandatory evidence cannot be created, this profile does not silently continue sensitive transitions or execution.

Operational metrics should separate requests by state, request age, missing eligible approvers, version conflicts, permission-rejected votes, pending executions, `UNKNOWN` states, and resolution times. Never treat fast high approval rates as a sole sign of health; it may indicate automation or rubber-stamping.

Alerts should detect execution events lacking valid evidence, repeated self-approval attempts, policy edits near transactions, and stuck unreconciled work. Notification failures must not alter stored decisions. When identity/policy services lack data to verify mandatory conditions, never default approve; hold in pending or handleable transient error state.

## 12. Writing Requirements with Conditions, Scope, and Evidence

A specification saying "needs two approvers" must expand into linked requirements. The table below uses the lesson's grade-change profile:

| ID | Verifiable Requirement | Main Risk | Evidence |
|---|---|---|---|
| APP-01 | All published-grade-change paths verify eligible request/version at execution point | R-APP-03 | Test public API, internal API, worker, and data side effects |
| APP-02 | Snapshot holds exact target, change, evidence, and version; meaningful edits create new version without reusing old votes | R-APP-02 | Reconcile snapshot/decisions and test post-approval edits |
| APP-03 | Requester, academic approver, and records approver are three independent subjects in scope; one subject cannot fill two slots | R-APP-01 | Test multi-account, multi-role, and delegation |
| APP-04 | Server computes quorum from valid votes matching snapshot/policy, not total event rows or client fields | R-APP-01, R-APP-04 | Replay votes, mix versions, and spoof state params |
| APP-05 | Decisions record only on allowed transitions, matching expected version and current permissions | R-APP-03, R-APP-05 | Test step ordering and updates from stale screens |
| APP-06 | Sensitive decisions in profile require step-up no older than five minutes at decision time | R-APP-01 | Test missing, expired, and wrong-actor/action auth contexts |
| APP-07 | Wait for approval at most 24 hours; execution-start authority expires at earlier of that deadline and 30 minutes post-quorum | R-APP-06 | Clock-controlled tests before, at, and after deadline |
| APP-08 | Cancel/supersede and execution claim serialize at authoritative source; successful cancel allows no new side effects | R-APP-05 | Multi-instance race and target state inspection |
| APP-09 | Revocation effective before final gate renders vote ineligible per profile; history preserved | R-APP-06 | Revocation tests per published consistency boundary |
| APP-10 | Final gate checks target version and snapshot; altered target must halt for re-processing | R-APP-02, R-APP-06 | Two valid requests concurrently editing one grade record |
| APP-11 | Retries/duplicate messages cause no second grade edit; undetermined outcomes reconciled via stable ID | R-APP-04 | Post-commit timeout, worker replay, and callbacks |
| APP-12 | Delegation/escalation never auto-reduces quorum; emergency exceptions have separate policy and audit | R-APP-07 | Expired delegation, staffing shortage, and emergency parameter tests |
| APP-13 | Decision/execution audit persists durably, binds versions, and protects read/edit access | R-APP-08 | Audit transport failure and cross-tenant access tests |
| APP-14 | Policy/admin-permission changes are versioned, have clear effect on pending items, and are traceable | R-APP-06, R-APP-07 | Policy migration and role-change drills |

A core requirement can be written in YAML as follows; this is not configuration to load into a workflow engine:

```yaml
id: APP-01
scope: change_published_grade
risk_refs: [R-APP-02, R-APP-03, R-APP-06]
preconditions:
  - execution_targets_a_specific_request_and_request_version
required_checks_at_execution_gate:
  - authoritative_request_is_executable_and_not_previously_consumed
  - snapshot_and_target_match_the_approved_version
  - two_required_approval_slots_have_distinct_eligible_subjects
  - requester_is_not_an_approver_for_this_request
  - current_scope_and_revocation_conditions_meet_the_policy_contract
  - now_is_strictly_before_effective_execution_expiry
  - target_grade_record_matches_expected_version
  - executor_authority_and_required_durable_audit_are_available
on_failed_check:
  - do_not_modify_grade
  - do_not_publish_a_command_that_bypasses_the_failed_check
  - record_the_outcome_without_exposing_sensitive_data
acceptance:
  - every_successful_grade_change_has_a_matching_authoritative_execution_record
  - rejected_or_expired_or_canceled_versions_produce_no_new_grade_change
  - stale_target_or_payload_does_not_inherit_old_decisions
verification:
  - observe_request_decisions_target_state_and_execution_ledger
  - include_direct_worker_and_internal_api_paths
  - define_the_revocation_and_cancellation_linearization_boundary
owner: academic_domain_team
```

Criteria must state test data and environments: which tenant/class, instance count, identities and roles, timestamps, initial versions, fault-injection points, and observation sources. Never substitute a UI `PASS` label for evidence in grade records and execution ledgers.

## 13. Illustrative Decision-Recording and Execution Flow

The pseudocode below describes constraints, not a complete implementation or specific framework API. Assume grade updates and ledgers reside in the same database; permissions/epochs are evaluated per designed boundaries, without assuming local transactions lock remote identity services.

```text
acceptDecision(actor, requestId, requestVersion, command):
    requireAuthenticatedContextAndRequestProtection(actor)
    validateDecisionSchema(command)
    requirePermissionToAccessThisRequest(actor, requestId)

    transaction:
        request = loadAuthoritativeRequestForUpdate(requestId, requestVersion)
        if sameCommandAlreadyCommitted(actor, command.id):
            return permittedViewOfOriginalOutcomeWithoutExtendingExpiry()

        requireCurrentState(request, PENDING)
        requireMatchingWorkflowVersion(command.expectedWorkflowVersion)
        requireSnapshotIntactAndVersionCurrent(request)
        requireBeforeDecisionDeadline(authoritativeNow(), request)
        requireEligibleActorScopeAndIndependence(actor, request)
        requireStepUpContextIfPolicyRequires(actor, request)

        appendDecisionOnce(actor, request, command)
        evaluateRequiredSlotsFromEligibleDecisions(request)
        applyOnlyPermittedStateTransition(request)
        appendRequiredAuditAndOutboxRecords()
    commit

executeGradeChange(requestId, requestVersion, executionCommandId):
    requireAuthorizedExecutorAndTrustedCommandContext()

    transaction:
        request = loadAuthoritativeRequestForUpdate(requestId, requestVersion)
        if executionAlreadySucceededForThisOperation(request):
            return existingExecutionOutcome()

        grade = loadTargetGradeForUpdate(request.snapshot.target)
        requireCurrentApprovedStateAndNoCancellationOrSupersession(request)
        requireValidQuorumScopePolicyAndRevocationGuard(request)
        requireBeforeEffectiveExecutionExpiry(authoritativeNow(), request)
        requireExpectedTargetVersionAndAllowedGradeChange(grade, request)
        requireUnusedExecutionAuthority(request, executionCommandId)

        # Execution decision point and update are linked in the transaction.
        claimExecutionAuthority(request, executionCommandId)
        applyExactApprovedChangeWithConditionalUpdate(grade, request.snapshot)
        recordExecutionSuccessAndConsumeAuthority(request)
        appendRequiredAuditAndOutboxRecords()
    commit
```

`command.id` in the pseudocode is the decision command's idempotency identifier, not proof of authority. The illustrative HTTP schema above can pass this identifier via separate request metadata per API contract. Bind the key to actor/request/version and detect same key with different content. When returning old outcomes, preserve appropriate read permissions; never use idempotency to leak others' records.

If commit succeeds and caller connection drops, retries must locate the persisted state. If the transaction rolls back, grade and ledger must not land in a split state where one succeeded and the other failed within committed guarantees. When calling other services outside the transaction, add state/reconciliation flows rather than assuming the pseudocode creates cross-system atomicity.

BPMN gateways, human tasks, or rule engines can aid orchestration but do not automatically cover target authorization, snapshot integrity, and business side effects. Adapters and domain services must still enforce specified guards. Admins clicking "complete task" in an engine tool must obey corresponding permissions and audits.

## 14. Abuse-Case Testing and End-to-End Verification

[OWASP WSTG — Circumvention of Work Flows](https://wstg.owasp.org/latest/14-Business_Logic/06-Circumvention_of_Work_Flows/) guides testing step skipping, reordering, state reuse, and parallel operations to uncover workflow bypasses. For this profile, observe authoritative decisions and actual grade mutations, not just the review UI.

| Case | Stimulus | Outcome to Prove |
|---|---|---|
| T01 — Happy path | Three independent subjects create and approve two roles | Quorum met for exact version; edits only exact target per snapshot |
| T02 — Self-approval | Requester calls decision API using same subject | No valid vote recorded; does not reach execution |
| T03 — Multiple accounts | Two accounts mapped to same subject attempt both slots | Not counted as two independent people |
| T04 — Multiple roles | One subject holds both approval roles | Cannot fill both slots simultaneously in profile |
| T05 — Cross-scope | Approver holds role but wrong tenant/class | Cannot read or approve outside scope |
| T06 — Client tampering | Send fake approved, approverId, state, or policyVersion | Client fields alter neither outcome nor scope |
| T07 — Step skipping | Call execute directly while draft or pending | Grade unmodified, including via worker/internal API |
| T08 — Mixing votes | One version-2 vote and one version-3 vote | Quorum not met for either version by mixing |
| T09 — Payload edit | Change target/grade/reason/evidence after one or two votes | New version inherits no old votes; old version executes no more after valid supersede |
| T10 — File altered | Keep document ID while swapping document version | Not treated as approved evidence |
| T11 — Decision replay | Resend same vote multiple times | Subject count unchanged; validity unextended |
| T12 — Stale screen | Two users act with stale expectedWorkflowVersion | No lost votes or bad state transitions; conflicts handled explicitly |
| T13 — Approve/reject | Synchronize two commands racing state transition | Outcome follows defined order; never executes from rejected version |
| T14 — Cancel/execute | Cancel and worker run concurrently across multiple instances | Successful cancel blocks new side effects; too-late returns no false cancel |
| T15 — Two workers | Same job redelivered or two execution commands | Never modifies grade twice or uses out-of-scope execution rights |
| T16 — Step-up | Missing, wrong context, or older than five minutes | Records no valid decision per profile |
| T17 — Deadlines | Before, at, and after wait/execution deadlines | Exact `now < expiresAt`, not relying on timely expiry jobs |
| T18 — Revocation | Approver loses effective role prior to final gate | Vote not counted toward quorum per freshness contract |
| T19 — Post-gate revocation | Role changes after execution acceptance point | Outcome matches commit boundary; claims no unreal rollback |
| T20 — Target changed | Two approved requests both target record version 52 | Decision based on old version not applied to modified record |
| T21 — Policy changed | Invalidate old policy or migrate while pending | Client cannot pick weaker policy; pending items handled properly |
| T22 — Delegation | Expired, wrong scope, requester or alias receives delegation | Independence not bypassed; records actual actor and basis |
| T23 — Escalation | Nobody approves, SLA exceeded, emergency=true | No auto-approval/quorum drop; exceptions follow dedicated policy |
| T24 — Email/CSRF | Bot opens GET link; forged cross-origin request | Creates no unintended decision or unverified request |
| T25 — Bulk approval | List contains version-changed/out-of-scope requests | Per-item guards, clear response, approves no unconfirmed items |
| T26 — Dependency fault | Identity/policy/audit fails conditions | Never default-approves or creates unsubstantiated side effects |
| T27 — Lost response | Post-commit timeout or remote outcome unknown | Retries/reconciles under same ID; no duplicate execution |
| T28 — Evidence/read access | Cross-tenant log/file access, audit edit attempts | No out-of-scope leaks/edits; snapshot reconcilable to outcomes |

State-model testing or action-sequence generation can supplement to catch missed combinations. Key properties are: zero side effects from ineligible versions at the gate; every decision carries actor/version/policy; no subject fills two independent slots; content changes inherit no prior decisions; and succeeded outcomes have matching ledger/evidence.

Concurrency tests require barriers or synchronization so commands genuinely contend on the same data across a meaningful topology. Two sequential commands do not prove races are controlled. Revocation cases must state exact effective revocation instant, permission source, and maximum lag; never flip a cache variable in a unit test and conclude the whole system blocks instantly.

An end-to-end drill can submit a request, receive the first vote, change an approver's permissions, receive another vote, concurrently edit the target via a valid workflow, and drop a worker response. Then reconcile requests, decisions, grade records, execution ledgers, outboxes, and audits to prove zero unauthorized mutations occurred.

Evidence must accompany application/policy versions, environment, simulated actors and scopes, initial state/versions, timestamps, command sequences, and before/after data. Cases in this lesson are acceptance plans on permitted data and environments, not assertions of having been run on a real production system.

## 15. Maintaining Workflows Across the Development Lifecycle

During requirements, business owners identify decisions needing independent people, critical data, and reversible cases. Security turns risks into invariants on permissions, content, state, and evidence. Engineering identifies authoritative sources, final gate points, and inside/outside-transaction guarantees.

In design and implementation, link each state transition to guards, APIs, workers, and mutated data. Check workflow engine admin tools, migrations, data imports, operational scripts, and emergency fix paths; one out-of-process write path can nullify all approval conditions.

When changing staffing structures, subject/account models, delegations, approval levels, tenant scopes, deadlines, MFA, or policies, update rules for in-flight requests and test criteria. Retain historical versions to explain past decisions, yet never keep a security-invalidated policy active indefinitely.

Signs of incomplete specifications include: "two approvers" without defining independence by whom; "run after approval" without a gate at side effects; "no edits after approval" while evidence files still mutate; "cancel succeeded" without checking worker claims; or "safe retry" without ledgers and reconciliation. Turn each phrase into concrete conditions, boundaries, and evidence.

An approval workflow delivers security value when the system proves that exact-content side effects were decided by authorized subjects under active policy at the committed boundary. Task coordination, status display, and notifications must all serve that evidence chain during normal operations as well as under concurrency, revocation, and system failures.
