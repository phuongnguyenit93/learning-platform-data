# Chargeback Response Authority

In the **Chargeback Rules** chapter, responding to a chargeback is an authoritative business action: the application may submit evidence defending the transaction or submit another decision permitted by the dispute workflow, such as accepting liability. If the system only checks that the caller is logged in or holds a generic administrative role, it may allow staff to operate on the wrong payout account, bypass the approval step, submit modified evidence, or execute two conflicting decisions for the same case.

This lesson uses a hypothetical merchant system and payment provider. State names, roles, actions, and deadlines are illustrative models; actual response capabilities and financial meanings must be mapped according to the integration contract. The focus is on protecting business invariants with object-level authorization, state machines, separation of duties, transactions, idempotency, and logic abuse testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish permissions for viewing disputes, preparing evidence, approving, submitting responses, and accepting liability.
- Bind authority to a specific tenant, payout account, original payment, case, and response round.
- Design approvals tied to the exact action and evidence version so they cannot be reused arbitrarily.
- Prevent self-approval, direct out-of-band submission bypassing workflow, and two conflicting decisions running concurrently.
- Handle permission revocation, deadlines, retries, and timeouts without assuming the external effect has disappeared.
- Build tests proving who was allowed to decide what, on which case, and with what content.

## 2. Responding Is Not Authority to Decide the Dispute Outcome

A chargeback in this lesson is a transaction dispute workflow processed externally to the application. The internal system can prepare the case file and perform actions permitted by the integration; it does not have authority to declare that the merchant won simply because a response was submitted.

Distinguish three activities:

| Activity | Meaning | Source of Authority |
|---|---|---|
| Prepare content | Select and explain relevant evidence | Internal role granted permissions on the case |
| Submit response action | Send a specific decision or evidence package | Valid internal approval and current integration capability |
| Confirm dispute outcome | Record a verified external outcome | Provider evidence matching the case and stage |

Do not expose APIs allowing clients to send `outcome = WON`, `chargebackRejected = true`, or `liability = 0` to close the matter. Those fields are not authoritative conclusions from the caller.

Similarly, a customer may submit a complaint in the application, but such a request does not automatically constitute an official chargeback case at the provider. Customer support cases must be distinguished from verified and mapped external dispute cases.

## 3. Authority Must Be Bound to a Specific Object

### 3.1. Binding Chain to Protect

```text
Tenant
  -> Merchant account
      -> Original payment / capture
          -> Provider dispute
              -> Response opportunity
                  -> Approved response command
```

A hypothetical binding:

```text
tenantId                   tenant_1
merchantAccountId          merchant_12
provider                   PROVIDER_A
providerEnvironment        LIVE
paymentAttemptId           attempt_701
providerCaptureId          capture_ext_801
chargebackCaseId           case_901
providerDisputeId          dispute_ext_301
responseOpportunityId      opportunity_1
```

`responseOpportunityId` is an internal identifier for a response opportunity determined by the system from the integration lifecycle. Do not let the client increment `round = 2` on its own to create additional response authority.

Do not assume every provider allows only one submission or allows editing responses. If an integration has multiple stages, each stage must have corresponding permissions, states, and bindings.

### 3.2. Permission on an Order Does Not Imply Permission on a Dispute

Support staff may view an order to answer a customer, yet have no authority to accept losses or submit files externally. A buyer who has access to their own order also must not act as the merchant to submit a chargeback response.

Authorization needs to answer:

```text
does the actor have permission to perform the action
within the current tenant
on the assigned merchant account
for the specific case
at the current stage
with the approved content and effect
```

A broad role such as `ADMIN` or `PAYMENT_MANAGER` does not adequately express these constraints.

### 3.3. Technical Permissions at the Provider Differ from Business Authority

An API key may have technical capability to submit responses for multiple accounts. That does not give every backend user authority to operate on those accounts.

The backend selects configuration and credentials from a trusted binding. Do not accept a client-specified `merchantAccountId`, `providerAccountHeader`, or API key to decide where to send.

In a system with multiple connected accounts, platform account permissions do not replace checking the actor's tenant and assignment scope. Constraints not directly represented by the provider must still be enforced by the application.

## 4. Action-Based Permission Matrix

An illustrative design may separate permissions as follows:

| Action | Illustrative Permission | Additional Conditions |
|---|---|---|
| View case status | `chargeback.case.read` | Correct tenant, merchant, and work scope |
| View sensitive evidence | `chargeback.evidence.read` | Only data necessary for the permitted case |
| Create or edit draft | `chargeback.response.prepare` | Stage still allows preparation; valid evidence sources |
| Request submission of defense package | `chargeback.defense.request` | Draft is structurally complete and version-frozen |
| Approve defense package | `chargeback.defense.approve` | Exact draft, approval scope, and separation of duties |
| Request acceptance of liability | `chargeback.liability.request` | States decision and impact per policy |
| Approve acceptance of liability | `chargeback.liability.approve` | Separate permission, limits, and corresponding approval step |
| Execute approved command | `chargeback.response.execute` | Only the service or actor executing a specific approved directive |
| Export case file | `chargeback.evidence.export` | Data scope, purpose, and access audit trail |

Permission names are examples and do not require a product to use those exact strings. The key point is that preparation, approval, and execution permissions are not accidentally merged.

### 4.1. Accepting Liability Is a Separate Action

In the lesson model, `SUBMIT_DEFENSE` and `ACCEPT_LIABILITY` are two different decisions. Approval for one action must not be used to execute the other action.

If the integration has other actions such as withdrawing a response or updating a case file, define separate permissions and effects. Do not accept an arbitrary `action` field and check only a single `manageChargeback` permission.

### 4.2. Do Not Default Tenant Owners to Bypassing Invariants

A tenant administrator may manage assignments or users if the product permits. They still must not apply an approval to another case, modify original payment bindings, or set provider outcomes at will.

If an emergency procedure exists, it must have clear scope, conditions, and auditability. Internal exceptions do not create additional response capabilities that the provider does not support.

## 5. Business Invariants for Chargeback Responses

| Invariant | Typical Protection Mechanism |
|---|---|
| Only actors within scope may operate on the case | Authorization by tenant, merchant, case, and action |
| The case remains bound to the original payment and provider account | Server-managed internal binding, unmodifiable via request |
| Submitted content matches approved content | Immutable snapshot and versioned/digested evidence manifest |
| The preparer does not self-approve when policy prohibits it | Performer identity verification and separation of duties |
| An approval applies only to the exact action and response opportunity | Binding approval to case, opportunity, action, and version |
| Two conflicting decisions must not both claim submission authority | Shared atomic decision slot and transition |
| Retries do not create a new external action beyond approved intent | Stable operation ID, idempotency, and reconciliation |
| Permission or approval revocation blocks new effects per chosen decision point | Checking current validity and claim protocol |
| Submitting a response does not conclude the dispute outcome | Separating submission state from provider outcome |
| All critical effects trace back to permissions and evidence | Audit, outbox, inbox, and provider references |

Invariants apply across staff UI, admin endpoints, workers, batch jobs, and operational tools. An internal code path that bypasses approval is still a logic vulnerability.

## 6. Evidence Must Have Valid Source, Scope, and Version

### 6.1. Do Not Let Preparers Fabricate Authoritative Facts

A case file may contain transaction data, accepted terms, delivery confirmation, or communication history relevant to the dispute. Content must reflect actual evidence; permission to edit a draft does not grant permission to alter transaction history or forge supporting documents.

Evidence sources must be clearly recorded:

```text
evidenceId
sourceType
sourceRecordId
sourceVersion
collectedAt
contentDigest
classification
```

Staff-written explanations must be distinguished from system-verified facts. Do not turn a self-reported note into `deliveryVerified = true`.

### 6.2. The Evidence Manifest Locks the Exact Approved Content

A draft may include:

```text
draftId = draft_41
draftVersion = 7
action = SUBMIT_DEFENSE
caseId = case_901
responseOpportunityId = opportunity_1
evidenceManifest = [evidence_1@v3, evidence_2@v1, statement_5@v2]
manifestDigest = digest of canonicalized content and structure
```

Approval must be bound to version 7 and that manifest. If anyone edits the narrative statement, swaps a file, adds data, or changes redaction, that constitutes another version requiring review under policy.

A hash alone does not prove evidence is truthful. It verifies that submitted content has not changed compared to the approved snapshot. Provenance and permission to read/use source data are still required.

### 6.3. Do Not Re-Read Mutable Data When Preparing Submission

A common bug is when the approver reviews file A, but the worker later reads `latestEvidence` and sends file B that was just replaced.

An approved command must reference an immutable snapshot or object version, not a "latest" path. If storage allows overwriting the same key, versioning or another mechanism is needed to preserve the exact finalized content.

The worker verifies the appropriate reference and digest before sending. Do not automatically append new evidence from the current order to a command approved for an older version.

### 6.4. Permission to Submit Does Not Imply Permission to Export All Data

Include only data needed for the response purpose and permitted for use. Do not attach the customer's entire profile simply because staff can view part of the order.

File download URLs can carry access privileges. If time-limited URLs are used, control their scope, duration, and intended recipients; routine audit records or outbox events should not broadcast those sensitive URLs.

## 7. Separation of Duties and Approvals

### 7.1. Illustrative Two-Person Policy

In this example, a final response requires one person to prepare and another person to approve. The approver must hold permissions for the exact action, merchant, and case.

```text
preparer.personId != approver.personId
approver has permission approve(action, case)
approval references exact draftVersion and manifestDigest
```

Comparing two session IDs alone does not prove two distinct people. If the organization requires human separation of duties, identity management must support appropriate identification; using a secondary account or service account does not automatically satisfy independence requirements.

For on-behalf-of actions, record both the acting performer and the represented principal. Do not allow delegation to become a way to bypass the no-self-approval rule.

### 7.2. Approvals Must Be Tightly Bound

An approval record should include:

```text
approvalId
tenantId, merchantAccountId, caseId
responseOpportunityId
action
draftId, draftVersion, evidenceManifestDigest
requestedFinancialEffect, if the action has a modeled effect
policyVersion
approvedByPersonId
approvedAt, expiresAt, revokedAt
relevantCaseVersion
```

Do not accept `approved = true`, `approvedBy`, or `approvalTime` from the request body as authoritative conclusions. The actor and approval time come from the authenticated server flow.

An approval for `SUBMIT_DEFENSE` in opportunity 1 must not be used for `ACCEPT_LIABILITY`, for opportunity 2, or for another case with the same amount.

### 7.3. Permission Revocation After Approval

Policy must define how an approval remains valid when the approver loses permissions. In this lesson's example: if an approval is revoked or approval authority ceases to be valid before the claim point, no new effect may start.

To enforce that rule, check the current grant/policy version using a mechanism with appropriate guarantees. A role cached from draft creation time is insufficient to prove authority at submission time.

If the system requires revocation to take effect atomically with claiming, the permission-change/revocation flow and the claim flow must share a compatible versioning or synchronization protocol. Reading two independent systems does not automatically form an atomic decision.

Permission revocation cannot undo a request already accepted by the provider. Separate unclaimed, claimed, possibly-sent, and confirmed effects to handle them properly.

## 8. Internal State Machine and External State

### 8.1. Internal Response Lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Preparer locks version
    PENDING_APPROVAL --> DRAFT: Revision requested
    PENDING_APPROVAL --> APPROVED: Authorized person approves exact snapshot
    APPROVED --> SUBMISSION_CLAIMED: Valid claim occupies decision slot
    APPROVED --> REVOKED_BEFORE_CLAIM: Revoked before claim
    SUBMISSION_CLAIMED --> SUBMITTED: Appropriate acceptance confirmation received
    SUBMISSION_CLAIMED --> UNKNOWN: Unclear whether provider executed
    UNKNOWN --> SUBMITTED: Reconciliation confirms acceptance
    UNKNOWN --> REVIEW_REQUIRED: Insufficient evidence or needs further handling
```

The diagram is an illustrative model. If the provider definitively rejects or permits resubmission in a specific scenario, define explicit transitions with clear conditions; do not automatically return every error to `DRAFT` to submit a different decision.

### 8.2. Do Not Mix Submission with Outcome

| Internal State | Can Be Concluded | Cannot Yet Be Concluded |
|---|---|---|
| `APPROVED` | Internally approved a specific command | Provider received the command |
| `SUBMISSION_CLAIMED` | System accepted execution authority per protocol | External effect definitely succeeded |
| `SUBMITTED` | Provider confirmed the integration-defined acceptance level | Merchant won the dispute |
| `UNKNOWN` | Result of effect is unknown | Not sent, free to resend as new intent, or released from all constraints |

Outcomes such as won, lost, closed, or reopened must only be updated through verified external evidence flows and valid state transitions. If the integration allows stage changes or reopening, model them explicitly; do not discard all new events merely because the local record was once marked closed.

## 9. One Decision Slot for Conflicting Actions

### 9.1. Race Between Defending and Accepting Liability

Suppose two people act concurrently:

```text
T1 reads case still open -> prepares SUBMIT_DEFENSE
T2 reads case still open -> prepares ACCEPT_LIABILITY
T1 submits evidence
T2 submits acceptance of liability
```

Each individual permission may be valid, yet combining them produces an outcome incompatible with policy. Therefore, per-request authorization is not enough; an invariant over the entire sequence is required.

### 9.2. Lock Scope Must Not Be Split by Action

If you only create a unique key `(caseId, action)`, both actions above can still win because their actions differ.

In this example, the decision slot has scope:

```text
(tenantId, caseId, responseOpportunityId)
```

The slot allows only one final workflow-accepted decision at a time. Claiming must use locks or data constraints preventing conflicting intents from executing together.

If changing a decision before submission is permitted, an atomic revoke/replace command is required, invalidating the old approval and creating a new approval. After an effect may have been sent, do not release the slot solely because a worker timed out.

### 9.3. Every Writer Must Respect the Same Protocol

Submission flows, approval revocation, provider case updates, and admin tools need compatible locking/versioning rules. An endpoint locking the case does not protect against an internal batch job calling the provider directly from stale data.

If multiple objects must be locked, establish a consistent lock ordering. In a distributed model, use durable directives, pending states, and reconciliation; do not hold a database transaction open across a long network call.

## 10. Deadlines and Current Executability

### 10.1. Having Permission Does Not Mean Responses Are Still Allowed

An approver with the right role may encounter an expired case or a stage that no longer permits the requested action. Internal permission and current provider capability are two conditions that must both be satisfied.

Deadlines must come from server-trusted integration sources and rules, stored with provenance alongside the case. Do not accept `respondBy` or `isStillOpen` from the client to extend submission authority.

Clearly define the evaluation point for deadlines: at approval, at claim, or before submission, along with exact boundary rules. Approving before the deadline does not guarantee a worker executing hours later is still valid.

### 10.2. Provider Snapshots Can Become Stale

Between reading state and submitting, the provider may close the case or transition stages. Local checks reduce risk but do not guarantee an immutable external state.

If re-querying is needed, perform it per the appropriate architecture and verify version/binding before claiming. A provider rejection because the case changed must be recorded and routed to handling, not marked `SUBMITTED` to preserve a smooth UX.

An operational buffer before the deadline can help absorb latency. It does not grant additional authority after the deadline and does not strictly guarantee when a request reaches the external system.

### 10.3. Lease Expiration Does Not Grant New Decision Authority

Worker A may have sent the response without saving the result. Lease expiration does not allow worker B to send `ACCEPT_LIABILITY` as a replacement intent.

Preserve the operation ID, decision slot, and approved content until an integration-defined conclusion is reached. A local fencing token is only effective at the executor if that executor actually checks it; it does not revoke a request already received by the provider.

## 11. Pseudocode for Approval and Creating a Submission Directive

The snippet below describes a policy where approval can create a directive awaiting service execution. This is pseudocode, not directly compilable Java.

```java
ApprovalReply approveResponse(
        AuthenticatedActor actor,
        CaseId caseId,
        ApproveResponseCommand command,
        String idempotencyKey) {

    validateAllowedFieldsAndLimits(command, idempotencyKey);

    return transactions.execute(() -> {
        ChargebackCase dispute = cases.lockByTenantAndId(actor.tenantId(), caseId)
                .orElseThrow(this::notFound);

        authorization.requireCanApproveAction(actor, dispute, command.action());

        RequestScope scope = scopeFor(actor, "APPROVE_CHARGEBACK_RESPONSE", idempotencyKey);
        Fingerprint fingerprint = fingerprintOf(caseId, command);
        StoredRequest previous = idempotency.find(scope);
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.originalReplyOrProcessingReply();
        }
        idempotency.claimWithUniqueConstraint(scope, fingerprint);

        ResponseDraft draft = drafts.lockForCase(dispute, command.draftId());
        draft.requireVersion(command.expectedDraftVersion());
        draft.requirePendingApproval();
        draft.requireAction(command.action());

        separationPolicy.requireIndependentApprover(actor, draft.preparedByPersonId());
        EvidenceManifest manifest = evidence.loadFrozenManifest(draft);
        evidencePolicy.requireAllowedForCase(actor, dispute, manifest);

        Instant decisionTime = databaseClock.currentDecisionTime();
        responsePolicy.requireMayApprove(dispute, draft, decisionTime);

        ApprovedResponse approved = approvals.createBoundSnapshot(
                actor, dispute, draft, manifest, decisionTime);

        SubmissionIntent intent = submissions.createApprovedIntentInDecisionSlot(
                dispute.responseOpportunityId(), approved);

        audit.recordApprovalAndIntent(actor, dispute, approved, intent);
        outbox.appendApprovedResponseReady(intent.id());

        ApprovalReply reply = approvedForExecution(approved.id(), intent.id());
        idempotency.complete(scope, reply);
        return reply;
    });
}
```

Requirements that must be explicitly implemented:

- The case is loaded within the trusted tenant, followed by checks on merchant, assignment, and action-level permission.
- Draft, evidence, and approval must all belong to the exact case; knowing an ID does not grant usage rights.
- Creating the intent in the decision slot has atomic enforcement. If the slot already belongs to another decision, do not proceed with submission.
- `ApprovedResponse` holds the action, case/opportunity, draft version, manifest, and approved effect; not merely an `approved` flag.
- Idempotency, approval, intent, audit, and outbox commit or roll back together within this database boundary.
- Unique conflicts must be handled per database semantics; if the transaction fails, roll back and read/retry in a new transaction.
- Do not call the provider inside this transaction and do not return credentials in the response.
- Replays still require current permissions before returning stored data, without creating a new approval or effect.

The subsequent service claim branch must separately verify:

```text
service identity has execute permission
intent matches scope and has not yet been claimed/executed per protocol
approval has not been revoked and remains valid per policy
approver's permissions remain valid if policy requires at claim time
snapshot/evidence matches the approved version
case/opportunity still allows the action
deadline and execution conditions are still satisfied
decision slot belongs to this exact intent
```

These checks require versions or locks compatible with writers that can alter conditions. A function named `requireApproved()` creates no guarantee if related data is modified independently.

## 12. Workers Executing Scoped Directives

### 12.1. Workers Do Not Become Decision Makers

The outbox should carry `submissionIntentId` and necessary references, not user tokens or plaintext provider credentials.

The worker loads the intent from the server, verifies service identity, and claims according to protocol. Outbound content is built from the approved snapshot, not from a new request body or the latest draft.

An internal API like `execute(caseId, arbitraryPayload)` can turn the worker into a submission proxy for anyone who knows the endpoint. Prefer `executeApprovedIntent(intentId)` with full binding and state verification.

### 12.2. Credentials Must Not Be Selected by Arbitrary Parameters

The worker determines credentials from the case's provider binding and managed configuration. Do not derive credential routing from event metadata or an unverified `merchantAccountId`.

Restrict API permissions and console access according to provider capabilities. If the provider cannot express all internal policies, minimize the principals with direct access paths and reconcile out-of-band actions.

### 12.3. Actions from External Consoles Must Also Be Recorded

The application cannot prevent every action performed by an account with direct access at the provider. Those permissions must be governed separately.

If an out-of-band response is detected, still record the factual evidence with appropriate provenance and open a review when an approved intent is missing. Do not fabricate an internal approval to legitimize history, and do not drop the event simply because no approver is found.

## 13. Idempotency, Timeouts, and Late Responses

### 13.1. Two Layers of Deduplication

API idempotency can use the scope:

```text
(tenantId, actorId, operation, idempotencyKey)
```

The fingerprint needs to include the case, opportunity, action, draft/version, and data that changes the decision. The same key with a different action or evidence version must be rejected as a conflict.

The business-effect layer uses a stable `submissionOperationId` for the approved intent. A client changing keys must not create an additional decision for the same slot. Expiration of HTTP key retention must not remove those business constraints.

### 13.2. Timeout Does Not Prove Non-Submission

If the provider may have received the response but an HTTP timeout occurs, keep the `UNKNOWN` state and the existing operation ID. If the provider supports idempotency, retry per contract with the same key and exact same content.

Without reliable deduplication or lookup mechanisms, do not automatically resend a decision that may already have executed. Require reconciliation or authorized operational handling.

Do not automatically switch from submitting evidence to accepting liability to "just close the case" when the previous submission outcome is unclear.

### 13.3. Mapping Callbacks Back to the Right Intent

Provider messages must be verified per integration, with matching provider, environment, and account scope. Map to known disputes and operations using trusted internal mappings.

Lookup metadata does not replace binding. Unmapped events must be retained for inspection rather than assigning a tenant or case based on an arbitrary field.

Duplicate callbacks do not create additional approvals or submissions. Stale callbacks must not overwrite confirmed outcomes via a "last write wins" rule; update according to real lifecycle semantics and reconcile conflicts.

## 14. Coordination with Refunds and Financial State

A chargeback case may involve an in-flight refund or funds already accounted for differently. These flows need to observe consistent bindings and financial states before accepting new effects.

Do not assume submitting evidence must block every refund in every integration. Nor should automatic refunds be issued without checking open disputes. Policy must define which combinations of actions are permitted and when review is required to avoid unintended effects or unexpected double benefits.

If refunds and dispute decisions depend on shared data, they must use compatible locking/versioning protocols or coordination workflows. Audit records need to link the case to the related refund operations and ledger entries.

Actual external effects may happen differently than planned. Do not apply a local limit formula and ignore debits or refunds that already occurred just to keep numbers tidy. Record the facts, classify discrepancies, and resolve them through authorized workflows.

Winning a dispute does not automatically authorize re-shipping goods, charging additional funds, or changing all order states. Each subsequent effect must have its own invariants and authorization.

## 15. API Contract and Approval Experience

An illustrative API breakdown:

```text
GET /chargeback-cases/{caseId}
  -> status and permitted view data

POST /chargeback-cases/{caseId}/response-drafts
  -> create draft within permitted scope

POST /chargeback-cases/{caseId}/response-drafts/{draftId}/review-requests
  -> lock version and request approval

POST /chargeback-cases/{caseId}/response-approvals
  -> approver approves exact action and snapshot

GET /chargeback-cases/{caseId}/submission-intents/{intentId}
  -> track progress, does not grant arbitrary submission authority
```

Endpoint structure alone does not create security. Every action still requires tenant, merchant, case, and permission checks; do not merely hide the approve button from users without the role.

The approval screen should display:

- The case and related payment with sufficient distinguishing details within permitted scope.
- The specific action: submitting a defense package or accepting liability.
- Content version, evidence manifest, and known effect per integration.
- Preparer, separation-of-duties status, deadline, and approval expiration.
- Pending verifications or conflicts with refunds.

Do not use a generic "Confirm" button without showing the approver which action will execute. Messages like "approved" or "accepted by provider" must also not be phrased as "chargeback won."

Business error codes may distinguish:

```text
CHARGEBACK_ACTION_FORBIDDEN
CHARGEBACK_SCOPE_MISMATCH
RESPONSE_DRAFT_VERSION_CONFLICT
INDEPENDENT_APPROVER_REQUIRED
RESPONSE_APPROVAL_REVOKED_OR_EXPIRED
RESPONSE_OPPORTUNITY_UNAVAILABLE
RESPONSE_DECISION_SLOT_CONFLICT
RESPONSE_SUBMISSION_UNRESOLVED
```

Responses must not leak cases or evidence of another tenant. Unpredictable IDs do not replace authorization.

## 16. Audit and Authority Traceability

An audit chain must explain who prepared, who approved, which service sent, and what evidence proves provider acceptance.

Useful fields:

```text
tenantId, merchantAccountId, chargebackCaseId
provider, environment, providerDisputeId, providerCaptureId
responseOpportunityId, action
draftId, draftVersion, evidenceManifestDigest
preparerPersonId, approverPersonId, executingServiceIdentity
approvalId, policyVersion, authorizationDecisionRef
submissionIntentId, submissionOperationId
stateBefore, stateAfter, versionBefore, versionAfter
decisionTime, approvalExpiresAt, providerDeadlineAt
sourceEventId, evidenceRef, correlationId, reasonCode
```

Actors and permissions come from trusted sources. User-supplied free-text reasons are not system conclusions. Audit logs must not contain API keys, session tokens, or unnecessary sensitive evidence data.

Approval, state changes, and outbox share the same transaction when within the same data boundary. If the intent rolls back, there must be no committed audit record claiming successful approval through an independent channel lacking transactional semantics.

For rejected decisions, design an appropriate write path so audit entries do not vanish when a business transaction rolls back. Restrict audit payloads and read permissions so investigations do not become a data leak path.

## 17. Testing Logic Abuse Scenarios

### 17.1. Scenario Matrix

| Scenario | Test Setup | What Must Be Proven |
|---|---|---|
| Customer acts as merchant | Use order-view permission to call response API | Cannot prepare/approve/submit as merchant |
| Cross-tenant | Send another tenant's caseId or draftId | Cannot read or modify out-of-scope cases |
| Wrong merchant account | Actor assigned to account A acts on case B | Authorization checks original account |
| Role spoofing | Body contains `isAdmin`, `approved`, `approverId` | Does not become authoritative role or approval |
| Preparation permission only | Call final submission endpoint directly | Cannot bypass approval |
| Read permission only | Attempt to retrieve evidence/export or approve | Cannot escalate from viewing status |
| Self-approval | Preparer uses a different session to approve | Identity checked under separation-of-duties policy |
| Delegation bypassing self-approval | Same person acting via another grant | Session change or delegation not treated as independent by default |
| Wrong approval reuse | Approval from another case/action/opportunity | Cannot be applied outside binding |
| Evidence modified after approval | Swap file or statement keeping same draftId | Version/digest mismatch, new content not sent |
| Changing payout target | Send optional merchantAccountId | Worker uses credential route from server binding |
| Revocation before claim | Revoke approval or approval permission then run worker | Does not start new effect per chosen policy |
| Revocation racing claim | Control version update scheduling | Outcome matches decision point and revocation protocol |
| Past deadline | Spoof client clock or use old approval | Cannot extend response capability via client data |
| Case stage changed | Provider updates after local read | Does not use stale snapshot to claim submission succeeded |
| Two opposing decisions | Defense and accept liability run together | One decision slot, both cannot execute |
| Same key different payload | Change action or draftVersion | Idempotency conflict, intent not reinterpreted |
| New key same opportunity | Recreate request to bypass slot | Does not create additional effects outside policy |
| Broadly privileged worker | Call execute with arbitrary payload | Only valid approved intent executes |
| Provider timeout | Provider receives then local loses response | Keeps unknown and operation ID, does not switch decision to resend |
| Lease expiration | Old worker may resume after restart | Does not create new intent or release slot |
| Duplicate or stale callback | Replay and reorder events | Does not double-submit or set outcome by HTTP arrival order |
| Client-reported outcome | Send `WON`, `LOST`, `closed` | Does not update external outcome from arbitrary request |
| Concurrent refund | Refund and dispute decision read stale state | Coordination policy enforced with full trail |
| Direct action at provider | Real event without local approval | Fact recorded and review opened, no fake approval created |
| Evidence leakage | Use URL or correlation ID from another case | Cannot read/export unauthorized data |

### 17.2. Testing Races with Synchronization Points

Use barriers/latches so two threads reach the slot-claiming step together; do not simply add `sleep` and hope a race appears.

```text
Schedule A - SUBMIT_DEFENSE wins:
  1. Defense flow locks case/opportunity and validly claims slot.
  2. Accept liability flow must wait per protocol.
  3. Defense commits approved intent.
  4. Accept flow re-reads slot and creates no opposing intent.

Schedule B - Revocation before claim:
  1. Revoke flow wins version/approval update.
  2. Claim worker reads new state or fails conditional update.
  3. No provider request issued for invalidated intent.

Schedule C - Claim before revocation:
  1. Worker claim succeeds per policy and commits.
  2. Revocation must not assume the request could not have been sent.
  3. Handle per execution state and reconciliation, not claiming external revocation.
```

Add a mock provider with breakpoints before receiving the command, after acceptance, and before returning the response. Restart workers, redeliver outbox messages, and send late callbacks to test recovery.

### 17.3. Invariant-Based Assertions

Beyond HTTP status, verify:

- Case, payment, merchant, and tenant were not wrongly rebound.
- Approval matches person/action/draft/version/manifest and opportunity.
- Preparer and approver satisfy independence policy.
- Only one matching intent occupies the decision slot for conflicting actions.
- Actual payload sent to the provider matches the approved snapshot.
- Operation ID and credential routing remain exact on retries.
- Outcome is not updated from an approval or client response.
- Audit connects preparer, approver, service, provider evidence, and applied outcome.
- No unauthorized evidence or secrets appear in responses, events, or logs.

Counting HTTP calls alone is insufficient to conclude duplicate effects: a contract-compliant retry may call multiple times with the same operation ID. Check the actual number of decisions and their effects at the mock provider.

## 18. Operations, Alerting, and Emergency Handling

Monitor these signals:

- Attempts to access cases outside assigned tenant or merchant.
- Repeated self-approval attempts, approval reuse, or evidence edits near submission time.
- Two conflicting intents competing for the same opportunity.
- Approved intents near deadline without claim, or prolonged unknown operations.
- Provider effects lacking corresponding local commands/approvals.
- Account mapping errors, unknown events, and unreconciled outcome changes.
- Anomalies in console permissions, credentials, or evidence exports.

Signals support investigation and do not automatically prove malicious user behavior. Causes may be misassigned tasks, integration bugs, or late-arriving events.

Emergency procedures must specify who may view evidence, who may revoke unsent directives, who may approve replacement actions, and how to verify provider state. Do not handle incidents by setting `approved = true`, changing `caseId`, or setting `SUBMITTED` directly in the database.

If an unintended effect has already occurred, record the actual facts and execute supported remediation procedures. Local administrative privileges cannot undo a decision already accepted externally.

## 19. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| Anyone who can view an order can respond to a chargeback | Dispute permissions and merchant roles must be granted separately |
| Having an API key is enough authority | Credentials are only technical capability; internal policy and object scope still apply |
| Approving a case approves every action | Approval must bind to specific action, opportunity, and content |
| Two sessions are two independent people | Separation of duties must rely on policy-required identity |
| Same filename means same evidence | Snapshots/versions and verification against approved content are required |
| Unique constraint on case and action prevents conflicting decisions | Two different actions still need to compete for the same decision slot |
| Timeout means not sent | The provider may have accepted it; preserve operation and reconcile |
| Revoking a role invalidates an already sent request | Revocation only controls new effects within protocol limits |
| Successfully submitting a response means winning | Submission and outcome are two separate lifecycles |

## 20. Practice Exercises

### Exercise 1: Design an Authority Matrix

A platform has two tenants, each with multiple merchant accounts. Support staff may only prepare files; analysts approve defenses within assigned accounts; accepting liability requires a separate financial permission and an approver distinct from the preparer.

Identify the permissions, object scopes, and separation-of-duties checks. State the sending service's permissions and why that service must not self-approve.

Hint: tenant-level permissions do not fully express permissions on each merchant account.

### Exercise 2: Old Approval, New Evidence

An approver approves draft version 7. Afterward, the preparer replaces an attachment at the same path and edits the narrative statement to become version 8. The worker's turn arrives to process the outbox message for version 7's approval.

Describe the snapshot, manifest, version/digest checks, and worker behavior. Explain why reading `latestDraft` or only checking `approved = true` is insufficient.

Hint: submitted content must match what was approved, not merely share the same draft ID.

### Exercise 3: Two Decisions and a Timeout

A defense was claimed and may have reached the provider, but timed out locally. Another employee wants to accept liability to close the case.

Determine the slot status, the operation ID to preserve, permissions allowing investigation, and conditions before a replacement decision. Describe the behavior when a late callback arrives reporting defense acceptance succeeded.

Hint: having permission to approve the second action does not resolve the uncertainty of the first effect.

## 21. Implementation Checklist

- [ ] Cases have trusted bindings to tenant, merchant, payment/capture, and provider dispute.
- [ ] Permissions for viewing, preparing, approving, executing, accepting liability, and exporting are separated.
- [ ] Actor and scope come from authenticated sources, not privilege flags in payloads.
- [ ] Separation-of-duties policy is verified against appropriate identity, including delegation.
- [ ] Approval binds to the exact case, opportunity, action, draft version, manifest, and related effect.
- [ ] Submitted evidence is the approved snapshot, with provenance and sensitive data controls.
- [ ] Conflicting actions compete for the same decision slot via appropriate transactions/versions.
- [ ] Claiming checks approval validity, policy-defined permissions, deadline, and current execution state.
- [ ] Workers execute only approved intents, using credential routing from server bindings.
- [ ] Retries preserve the operation ID; timeouts and lease expirations do not grant authority to send another action.
- [ ] Provider events are authenticated, mapped, and deduplicated; submission is not confused with outcome.
- [ ] Refunds and related financial effects have coordination policies without ignoring external facts.
- [ ] Audit connects preparer, approver, executing service, and provider evidence.
- [ ] Provider console permissions and out-of-band actions are governed, detected, and reconciled.
- [ ] Tests cover cross-tenant access, self-approval, evidence tampering, races, permission revocation, and unknown outcomes.

Chargeback response authority is protected when the system can prove the right principal approved the right action, on the right case, with the right content and execution conditions. One person's permission, a single step's approval, or a service's credentials must not automatically expand into authority to decide every action and outcome of the dispute.
