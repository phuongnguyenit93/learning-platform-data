# Compliance exception approval

## 1. Objectives and running scenario

In the **Compliance** chapter of business logic security, **compliance exception approval** is the process of reviewing, deciding, and enforcing a bounded exception to a requirement or control that permits exception handling. Exceptions must bind to authority, scope, residual risk, execution conditions, and evidence.

For example, internal policy requires automated reconciliation before executing a refund batch. The reconciliation service is temporarily down. Operations proposes using a manual reconciliation report verified by an independent person for one specific batch, for two hours, with explicit limits.

A valid decision is not “disable compliance for the tenant”. It only replaces one designated control with another approved condition. Object-level authorization, refund approval states, refundable amount limits, deduplication, and auditing must remain intact.

After this lesson, you will be able to:

- Distinguish risk acceptance, exception approval, and authority to alter an obligation.
- Identify who may propose, review, approve, use, and revoke an exception.
- Bind decisions to an immutable content revision that cannot be silently altered.
- Design state machines, validity windows, quotas, and compensating controls.
- Prevent self-approval, scope expansion, replay, cross-tenant misuse, or quota overruns under concurrency.
- Produce evidence and tests proving exceptions are used strictly within limits.

Roles, limits, Java code, SQL, and states in this lesson are illustrative models. The example applies to an internal control identified as permitting an exception mechanism; never assume an application-level approval alters laws, contracts, or external requirements.

## 2. Determine which requirements actually allow exceptions

### 2.1. Classify requirement sources before deciding

| Requirement source | What must be verified |
| --- | --- |
| Internal policy | Who holds authority to issue and grant exceptions? Which limits cannot be changed? |
| Customer/partner contract | Do terms permit modification or specify an acceptance mechanism? |
| Applicable law or regulation | Does a suitable waiver/substitution mechanism exist and which authority decides? |
| Standard or assessment program | What are the applicability conditions, compensating-control options, and required evidence? |
| Technical business rules | Which are operational options versus invariants protecting authorization, money, or data? |

A management title or software admin privilege does not automatically confer authority over every requirement source. Workflows need a step confirming the basis and accountable owner for interpreting that requirement.

If no basis permits an exception, the options are to hold the request, adjust operations to comply, or escalate the decision to the proper authority. Never fabricate an `APPROVED` record just to keep the system moving.

### 2.2. Risk acceptance differs from authority to waive a requirement

Risk acceptance describes an accountable party accepting residual risk within their mandate. It does not by itself grant permission to bypass an obligation outside that mandate.

NIST RMF ties risk management to accountability, authorization activities, and continuous monitoring. You can reference this approach when designing decision authority and exception tracking, though concrete workflows must still follow requirements applicable to the organization. [NIST SP 800-37 Rev. 2 — Risk Management Framework](https://csrc.nist.gov/pubs/sp/800/37/r2/final).

In the example, the organization determined that internal automated reconciliation may be substituted with conditional manual reconciliation. That decision does not permit changing refund amounts, switching beneficiaries, or executing an unapproved request.

### 2.3. Distinguish three easily confused concepts

| Concept | Role |
| --- | --- |
| Alternative / compensating measure | How risk is reduced when the primary control cannot operate normally |
| Approved exception | Decision permitting alternate conditions within defined scope, duration, and limits |
| Root-cause remediation | Work restoring normal control operation or formally updating policy |

Having a manual report does not mean an exception was approved. Having an approved exception does not mean a report for the current batch exists. Both conditions must be verified independently.

## 3. Write invariants for the exception workflow

An illustrative set of invariants:

| ID | Invariant |
| --- | --- |
| E1 | Only requests classified as permitting exceptions may enter the exception approval workflow |
| E2 | Proposers may not self-approve their own exceptions |
| E3 | Decisions must have sufficient people holding proper authority for the scope and risk level |
| E4 | Approval applies only to the exact content revision reviewed |
| E5 | Exceptions apply only to the exact tenant, merchant, action, control, and batch revision |
| E6 | Usage decisions must fall within the validity window and remain unrevoked |
| E7 | An action is allowed only when the compensating control has valid evidence |
| E8 | Total issued commands and total allocated value never exceed quota, even under concurrency |
| E9 | Retries do not consume quota or produce business effects a second time |
| E10 | Controls outside the exception's scope remain enforced |
| E11 | APIs, workers, batches, replays, and operational tools share the same conditions |
| E12 | Every usage and actual outcome is traceable back to the exception decision |

Controls such as tenant isolation, object-level authorization, idempotency, and ledger integrity are defined by this model as non-waivable via the exception type under consideration. This is the scope of the illustrative design, not a universal legal list.

A design with only an `exceptionApproved=true` field cannot represent E1–E12. In particular, it cannot tell who approved, which data was approved, whether it remains valid, or whether its limits are exhausted.

## 4. Roles, authority, and segregation of duties

### 4.1. Illustrative role matrix

| Role | Permitted | Not permitted by default |
| --- | --- | --- |
| Requester | Draft proposals, attach evidence before locking revision, withdraw proposals | Self-approve or edit already-approved content |
| Control owner | Assess impact on controls, evaluate compensating measures | Accept arbitrary business risk outside assigned scope |
| Risk owner | Accept residual risk within mandate | Waive external obligations solely via internal decision |
| Compliance/legal reviewer when needed | Verify applicable requirements and exception basis | Turn an ineligible record into execution authority |
| Executor/service | Execute exact permitted actions and record usage | Expand scope or alter conditions |
| Auditor | Read evidence per permissions for verification | Approve on others' behalf or edit history |
| Revocation operator | Revoke per authorization and record rationale | Legitimize prior misuse |

In this model, an exception requires approvals from both a control owner and a risk owner as two independent humans; the requester cannot be either one. This is an example policy and must be replaced by an actual authority matrix.

### 4.2. Check authority by attributes, not role names alone

Someone holding `RISK_APPROVER` might still be authorized only for one tenant, one control type, one monetary tier, or a maximum duration. Verify:

- Scope across tenant, business unit, product, and control.
- Permitted value limits, count limits, and approval durations.
- Validity of permissions or delegations at decision time.
- Conflicts of interest and relationships to requester/beneficiary per policy.
- Independence among people forming a quorum.

Two distinct accounts do not necessarily mean two independent humans. If the system requires human-level segregation, authoritative identities and relationship data are needed; comparing usernames alone is insufficient.

Delegations, when allowed, require scope, grantor, grantee, expiration, and auditing. Never infer authority merely because someone was forwarded an email or added to a chat channel.

### 4.3. Exception approval authority does not grant transaction execution authority

A risk owner approving an exception does not automatically become authorized to execute refunds. Executors still need permissions on each refund, and refunds still need separate business approvals.

Conversely, an executor permitted to run routine refunds cannot unilaterally choose a compensating control for a compliance control. Both decisions protect distinct objectives and must be recorded separately.

## 5. Exception records and approved revisions

### 5.1. Contents specific enough for the system to enforce

Example record:

```text
exceptionId, revisionId, requestId
requirementId, controlId, controlVersion
sourceOfRequirement, exceptionBasisReference
requesterPersonId, controlOwner, riskOwner

tenantId, merchantId, allowedAction
allowedBatchId, allowedBatchRevisionId
currency, maxPerOperationMinor
maxAllocatedCount, maxAllocatedMinor

notBefore, expiresAt, reviewAt
reason, residualRisk, compensatingControlSpec
evidenceReferences, remediationOwner, remediationTarget
approvalPolicyVersion, decisionRecords
```

Not every system needs these exact fields. The goal is to turn a vague “temporary permission” into a deterministic boundary capable of rejecting mismatches.

In the model, the exception permits replacing `AUTO_RECONCILIATION/v3` with a manual report verified by an independent person for batch B1 revision BR7. Scope is tenant T1, merchant M1, action `EXECUTE_REFUND`, currency VND, max 200,000 per command, 20 commands, and 2,000,000 total for two hours.

These numbers are lesson data only, not thresholds derived from any standard.

### 5.2. Approvals bind to immutable content

A revision must capture all critical content: scope, rationale, window, quota, compensating measures, evidence, and approval policy.

If the requester changes merchant, raises total limit, extends duration, or swaps reports after one reviewer already approved, a new revision must be created and required approvals re-collected. Never keep an old approval while mutating the row it points to.

Revision IDs referencing immutable content alongside digests can aid verification. Digests do not create authority, evidence authenticity, or usage rights; trusted sources and access controls remain required.

### 5.3. Never expand via implicit wildcards

Avoid phrases like “all similar batches”, “same merchant group”, or “until resolved” unless backed by machine-verifiable definitions.

If broad scope is needed, it must be explicitly proposed and approved with matching limits. Never let missing fields turn into wildcards. `merchantId=null` must never mean all merchants merely because code conveniently treats it that way.

## 6. Approval state machine and usage validity

### 6.1. Decision states

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Lock revision
    SUBMITTED --> IN_REVIEW: Begin review
    IN_REVIEW --> APPROVED: Quorum and preconditions met
    IN_REVIEW --> REJECTED: Rejection decision
    SUBMITTED --> WITHDRAWN: Authorized withdrawal
    IN_REVIEW --> WITHDRAWN: Authorized withdrawal
    APPROVED --> REVOKED: Valid revocation
    APPROVED --> EXPIRED: Past expiration
    APPROVED --> CLOSED: Completed and usage reconciled
```

Every transition must check state, version, actor, and current preconditions. Never let clients `PATCH` `state=APPROVED` directly.

`APPROVED` indicates the record received an approval decision. It does not by itself prove a specific usage is valid. The exception might not have reached `notBefore`, may already be expired, revoked, out of quota, or missing compensating evidence for the batch being processed.

### 6.2. Validity must not depend on a relabeling job

Usage eligibility can be evaluated via conditions:

```text
decisionState == APPROVED
AND notBefore <= decisionTime < expiresAt
AND revision and policy remain accepted
AND scope matches current action
AND compensating conditions satisfied
AND quota allocated atomically
AND remaining permissions/controls satisfied
```

A scheduler may transition states to `EXPIRED` for reporting, but workers must check expiration themselves at the decision boundary. A lagging scheduler must never keep an exception alive longer.

Use server time from a designated source; never trust client-supplied timestamps. Define whether the check milestone is local permission grant or dispatch rather than implicitly using API gateway arrival time.

### 6.3. Concurrent approvals or withdrawals

Approvals must record the exact revision and execute against state/version. If someone withdraws a proposal while a reviewer approves, only one valid transition commits under concurrency control.

Quorum is not just counting two approval rows. Required authority roles, distinct humans, matching revision, and absence of policy-invalidated decisions are all required.

If a record is `REJECTED` or `WITHDRAWN`, retrying a stale approve request must not reopen it. Re-proposing requires an appropriate new lifecycle and evidence.

## 7. Risk assessment and compensating controls

### 7.1. Approvals must answer what changes

An assessment should state:

- Which invariant or objective the original control protects.
- Which abuse vectors become easier when substituting the control.
- Who performs the compensating measure, when, and on which targets.
- What evidence proves that measure actually took effect.
- Residual risk, blast-radius limits, and stop conditions.
- Work required to return the system to normal operation.

For example, “will monitor closely” does not replace concrete reconciliation results. For batch B1/BR7, you need a report referencing the exact batch contents, independent verifier, discrepancy results, and verification timestamp per policy.

### 7.2. Do not merely name the measure in a text field

If the condition is “manual report verified prior to execution”, the service must reconcile evidence against the batch revision. An uploaded but unverified file does not meet the condition.

If the report covers only 18 of 20 refunds, do not mark the whole batch reconciled. If batch contents change after verification, stale evidence must be handled per revision rules.

Compensating controls can lose validity when a condition changes—for example, if the verifier loses permissions or a report turns out flawed. Policy must dictate holding, revoking, or re-reviewing rather than continuing to wave requests through simply because the initial approval exists.

### 7.3. Exception limits do not replace business limits

An exception permitting 2,000,000 total does not manufacture 2,000,000 of refundable funds. Every payment must still have eligible balance, reservations, and valid state.

Conversely, having sufficient refundable balance does not permit exceeding the total value approved under the exception. Both budgets protect different objectives and both must pass.

## 8. Enforcement when using exceptions

### 8.1. Replace only the designated control outcome

Proper combination in the model:

```text
reconciliation control satisfied =
    valid automated reconciliation
    OR (valid exception AND valid manual evidence)

executable =
    valid object-level authorization
    AND valid business state/approval
    AND valid payload and budget
    AND remaining controls satisfied
    AND reconciliation control satisfied
    AND exception quota allocated if using exception
```

The dangerous combination is `allChecksPassed || hasApprovedException`. It turns a narrow decision into a pass across the entire policy.

OWASP recommends denying by default and verifying authorization on every request. This is especially critical when requests carry an exception ID; knowing an ID does not prove permission to use it. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 8.2. Illustrative processing flow

1. Authenticate actor, derive tenant, and load objects from server sources.
2. Check permissions and invariants not waived by this exception type.
3. Try the normal control path; use an exception only if needed and permitted.
4. Load the exact grant/revision; verify scope, state, window, and policy.
5. Verify compensating evidence for the exact batch revision.
6. Handle idempotency and allocate quota in the same transaction as the usage record.
7. Persist execution intent or local result per design.
8. When resuming after delays, re-verify that preconditions remain valid.

Actors must never supply `controlPassed=true`, remaining quota, or review outcomes. Exception IDs in requests are solely lookup references for server validation.

### 8.3. Alternate processing paths must share the same guardrails

Batch endpoints, consumers, replays, and “force process” buttons in ops tools can produce the same effect. Map these paths and place enforcement where resources are protected.

Never treat an `X-Internal` header or “admin override” label as a blanket exemption. Emergency exceptions, if they exist, must be their own policy type with their own authority, limits, and auditing.

If overlapping grants exist, never combine scope from grant A with quota from grant B to invent an unapproved entitlement. A single action must have a complete usage basis; aggregate policy caps must still be checked independently.

## 9. Transactions, quotas, and idempotency

### 9.1. Define “quota used” explicitly

In this model, quota counts **commands and total value allocated to obligations under the exception**. Counters increment when allocation commits, without waiting for successful provider callbacks.

This counter increases monotonically over the grant's lifecycle. Failed, canceled, or `UNKNOWN` commands do not automatically refund quota. If a product allows quota refunds, that must be a separate conditional, audited action to avoid allocate-cancel-allocate loops.

This choice is conservative and easy to reconcile, though it may hold quota for unexecuted commands. Disclose it clearly to operations instead of calling it “succeeded transaction count”.

### 9.2. Preventing races when two workers consume simultaneously

Suppose a grant has 300,000 remaining and two workers each want to allocate 200,000. If each reads remaining quota and writes separately, both could slip through.

An illustrative PostgreSQL statement after locking the exact grant row and verifying preconditions:

```sql
UPDATE compliance_exception_grant
SET allocated_count = allocated_count + 1,
    allocated_minor = allocated_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :resolved_tenant_id
  AND id = :grant_id
  AND revision_id = :approved_revision_id
  AND state = 'APPROVED'
  AND version = :locked_version
  AND :decision_at >= not_before
  AND :decision_at < expires_at
  AND :amount_minor > 0
  AND :amount_minor <= max_per_operation_minor
  AND allocated_count < max_allocated_count
  AND :amount_minor <= max_allocated_minor - allocated_minor
RETURNING version;
```

Exactly one row must be updated. This SQL is an illustrative skeleton, not a complete schema/script. Columns need `NOT NULL`, value-domain checks, and constraints keeping counters non-negative and within max; amounts must match currency and come from server-verified content.

`:decision_at` is taken by the server from the designated clock after acquiring row access, never from clients or captured before a long lock wait. This contract checks validity at allocation grant time; it does not guarantee all external effects finish before `expiresAt`.

### 9.3. Allocation and command outcome must be mutually consistent

Inside the same local transaction, coordinate:

- Lock/verify grant and revision.
- Check idempotency alongside command content.
- Allocate quota.
- Insert unique allocation for the authorized obligation.
- Persist required business state and dispatch intent.
- Persist required outcomes/evidence.

If any mandatory step fails, roll back all local state. Never increment quota and swallow an allocation-insert error. Choose a consistent lock order alongside payment budgets and other resources to avoid uncontrolled deadlocks.

Idempotency keys carry appropriate tenant/action scope. Same key with a different refund, amount, or grant must be handled as a conflict per contract. Same obligation with a new key must also not create duplicate allocations or executions merely because the client swapped keys.

### 9.4. Retries do not create a new usage

If allocation committed but the response was lost, valid retries must look up/return the prior result or resume the same obligation. Never increment `allocatedCount` again.

Permission to view prior results must still be checked. If the grant expired after allocation, responses may show the prior command is held or finished; that does not grant new authority.

Extending via a new grant must not silently reset aggregate limits imposed by policy on a merchant, period, or incident. If risk is capped across multiple grants, maintain aggregate counters/policies rather than per-ID quotas alone.

## 10. Java example checking scope and expiration

The Java 17+ snippet below illustrates part of the usage decision. Fields are assumed validated non-null; `currentControlVersion` and `compensatingEvidenceValid` are server-verified inputs.

```java
import java.time.Instant;
import java.util.UUID;

public final class ExceptionUsePolicy {
    public enum State {
        APPROVED, REVOKED, EXPIRED, CLOSED
    }

    public enum Decision {
        ELIGIBLE,
        NOT_APPROVED,
        OUTSIDE_VALIDITY,
        SCOPE_MISMATCH,
        CONTROL_VERSION_MISMATCH,
        COMPENSATING_CONTROL_MISSING,
        AMOUNT_OUT_OF_RANGE
    }

    public record Grant(
            UUID tenantId,
            UUID merchantId,
            UUID batchRevisionId,
            String action,
            String controlVersion,
            String currency,
            State state,
            Instant notBefore,
            Instant expiresAt,
            long maxPerOperationMinor) {}

    public record Operation(
            UUID tenantId,
            UUID merchantId,
            UUID batchRevisionId,
            String action,
            String currency,
            long amountMinor) {}

    public Decision check(
            Grant grant,
            Operation operation,
            String currentControlVersion,
            boolean compensatingEvidenceValid,
            Instant decisionTime) {

        if (grant.state() != State.APPROVED) {
            return Decision.NOT_APPROVED;
        }
        if (decisionTime.isBefore(grant.notBefore())
                || !decisionTime.isBefore(grant.expiresAt())) {
            return Decision.OUTSIDE_VALIDITY;
        }
        if (!grant.tenantId().equals(operation.tenantId())
                || !grant.merchantId().equals(operation.merchantId())
                || !grant.batchRevisionId().equals(operation.batchRevisionId())
                || !grant.action().equals(operation.action())
                || !grant.currency().equals(operation.currency())) {
            return Decision.SCOPE_MISMATCH;
        }
        if (!grant.controlVersion().equals(currentControlVersion)) {
            return Decision.CONTROL_VERSION_MISMATCH;
        }
        if (!compensatingEvidenceValid) {
            return Decision.COMPENSATING_CONTROL_MISSING;
        }
        if (operation.amountMinor() <= 0
                || operation.amountMinor() > grant.maxPerOperationMinor()) {
            return Decision.AMOUNT_OUT_OF_RANGE;
        }
        return Decision.ELIGIBLE;
    }
}
```

`ELIGIBLE` means only that the checks inside this function passed. It has not allocated quota, checked actor authorization, proved valid quorum on the record, or executed the transaction.

The sample assumes a single fixed control type; systems with multiple types must match control ID too, not version alone. `batchRevisionId` must bind to the exact batch in authoritative data.

This pure function does not protect against races between check and commit. Services must use snapshots and transaction/coordination mechanisms matching commitments rather than calling the function on stale cache data and trusting the output indefinitely.

## 11. Expiration, revocation, renewal, and in-flight transactions

### 11.1. Revocation effectiveness requires a deterministic boundary

Revoke commands and allocation-grant commands must coordinate on the same authoritative decision source. In a shared-database, shared-grant-lock model:

- Allocation locks and commits first: allocation existed prior to the revoke boundary and proceeds per policy.
- Revoke commits first: new allocations read the revoked state and are blocked.
- Revoke uncommitted or rolled back: never report that all new allocations were successfully blocked.

This rule does not automatically recall effects already sent to the provider. Explicitly disclose local guarantees versus what still requires reconciliation.

### 11.2. Re-check at dispatch

This lesson's example selects the policy: a pending allocation is insufficient to proceed with dispatch once the exception expires or is revoked. Dispatchers must hold the command if usage grounds are gone; consumed allocation stays recorded per section 9.

If checks and provider calls live in separate systems, a gap still exists between check and effect. Design appropriate coordination/permits and never promise that an internal epoch or exception ID is understood by the provider.

An already-sent `UNKNOWN` attempt must continue polling, receiving valid callbacks, and reconciling. Never flip it to `FAILED` to free up limits and dispatch another command.

### 11.3. Renewals must be new decisions with evidence

Never directly edit `expiresAt` on an approved grant to “squeeze in the rest of the run”. Renewals require a new proposal/revision or policy-permitted transition, re-evaluating risk, compensating controls, and authority.

Review total renewal count and cumulative exposure. Two-hour exceptions chained for days may indicate a routine operational mode requiring policy or system fixes.

Reviewer permissions revoked after approval also need an explicit policy. In this model, that triggers re-review per procedure; never assume past decisions either automatically void or stay valid forever.

## 12. Auditing, evidence, and closing exceptions

### 12.1. Evidence chain from proposal to usage

Each usage should link:

```text
requirement/control
-> exception revision
-> review grounds and decision
-> approvals by exact people/permissions/revision
-> grant and validity window
-> compensating evidence for batch revision
-> allocation and business command
-> execution/dispatch/provider operation
-> outcome, reconciliation, and closure decision
```

Audits must record actor, action, before/after state, revision, reason, decision code, timestamp, and appropriate correlation IDs. They must distinguish unused, quota allocated, sent, succeeded, confirmed failed, and `UNKNOWN`.

Never report “20 succeeded transactions” solely from `allocatedCount=20`. Nor conclude zero usage merely because the queue is empty.

### 12.2. Protecting evidence and sensitive data

Enforce appropriate read/write permissions, change control, tamper/deletion detection, and retention per identified requirements. Someone operating a transaction must not be able to silently alter confirming evidence for that same transaction.

A hash stored in the same row an admin can edit does not by itself create tamper-evident auditing. If higher assurance is required, design evidence sources, key protection, storage, and independent cross-checks per threat model.

Avoid logging credentials, OTPs, full account details, or unnecessary sensitive content. Evidence may use references to access-controlled stores. Retention periods must derive from applicable obligations and purposes rather than arbitrary constants in code.

### 12.3. Closing exceptions is more than changing status

Before `CLOSED`, reconcile usage and in-flight items, confirm normal controls have resumed or transition decisions exist, document remediation tasks, and record unresolved exposure.

Reaching `expiresAt` may block new grants while `UNKNOWN` items remain. Retain status and tracking ownership for those items; never delete grants or usage records when the window expires.

Useful metrics include active exceptions, soon-to-expire exceptions, renewal counts, allocated quota, denied usages, control-evidence mismatches, and obligations remaining `UNKNOWN`.

## 13. Testing abuse and failure scenarios

### 13.1. Verifying approval binds to exact revision

The tests below illustrate an integration harness requiring the application's real services/database. Fixtures and updates are committed; no uncontrolled background workers compete.

```java
@Test
void anApprovalCannotAuthorizeAChangedExceptionRevision() {
    var f = fixtures.committedSubmittedException();
    approvals.approveAsControlOwner(
        f.controlOwner(),
        f.exceptionId(),
        f.revisionId(),
        "approval-command-1"
    );

    var replacement = exceptions.submitReplacementRevision(
        f.requester(),
        f.exceptionId(),
        f.expandedScope()
    );

    approvals.approveAsRiskOwner(
        f.riskOwner(),
        replacement.exceptionId(),
        replacement.revisionId(),
        "approval-command-2"
    );

    assertEquals(0, inspect.activeGrantCount(replacement.exceptionId()));
    assertEquals(1, inspect.validApprovalCount(replacement.revisionId()));
    assertFalse(inspect.hasRequiredQuorum(replacement.revisionId()));
}
```

The harness assumes replacement revisions do not inherit prior approvals and policy requires both roles on the same revision. Also verify the old approval remains in history under its exact revision rather than being reassigned to the new content.

### 13.2. Controllable time and quota testing

Use a controllable clock to test before `notBefore`, exactly at `notBefore`, just before `expiresAt`, and exactly at `expiresAt`. In the model, validity is `[notBefore, expiresAt)`; exact `expiresAt` must be blocked even if the scheduler has not run.

With 300,000 quota left, create two independent 200,000 commands running in two real transactions. Control concurrency at quota allocation and expect:

- Only one 200,000 allocation commits.
- Counter increments once; the unallocated command produces no side effects.
- Retrying the allocated command does not consume quota a second time.
- Failure after counter update but before allocation insert rolls back all local state.
- A command for the same obligation with a new key does not create a duplicate allocation.

Add tests running `revoke` concurrently with `allocation` under both lock orderings. Do not assert only responses; read back state, counters, allocations, outbox, and committed business data in a fresh context.

### 13.3. Security test matrix

| Case | Required evidence |
| --- | --- |
| Requester self-approves | Rejected, does not advance quorum |
| One person uses two accounts for two roles | Fails independence if policy requires per-person separation |
| Reviewer outside tenant / over limit | Produces no effective decision |
| Record lacks exception-permitting basis | Does not issue grant merely because enough approval clicks occurred |
| Scope/expiry/quota edited after approval | Requires new revision/decision; old approval unusable |
| Another tenant's or merchant's exception | Creates no allocation or business effect |
| Batch changes revision after manual reconciliation | Old evidence grants no authority for new content |
| Grant not yet active / expired / revoked | Grants no new authority |
| Policy store or evidence store fails | Does not assume waived conditions passed |
| Replay via worker or internal tool | Scope, quota, authorization, and state remain enforced |
| Same key with different content | Conflict, no counter increment or side effects |
| Two overlapping grants | Neither combines permissions nor exceeds policy aggregate caps |
| Provider accepts then drops response | Keeps `UNKNOWN` and original identifiers for reconciliation |
| Valid callback arrives after `expiresAt` | Records historical outcome; grants no new authority |
| Mandatory audit write fails | Returns no false success for insufficiently persisted decisions |
| Consecutive renewals | Assessed and capped cumulatively per policy |
| Normal flow not needing exception | Continues working without consuming exception quota |

The fake provider must persist received evidence across worker restarts. A mock verifier always returning true does not prove evidence or callbacks are properly validated. If signatures exist, use real verification components in appropriate adapter tests.

## 14. Applied exercise

A merchant proposes an exception for batch B1 revision BR7 for two hours, max 20 commands and 2,000,000 VND total. The substituted control is automated reconciliation; the compensating condition is an independent manual report for the exact revision.

After the control owner approves, the requester changes the merchant and raises the total limit. The risk owner approves the new content. A worker still holds the old grant in cache. Near expiration, two workers both attempt to use the remaining 300,000 quota for two 200,000 commands. One prior attempt was accepted by the provider, though the application does not yet know the outcome.

Perform the following:

1. Determine which revision has sufficient quorum, which approvals remain valid, and why approvals across revisions cannot be summed.
2. Write the enforceable scope and the non-waivable controls.
3. Identify the evidence to verify for BR7 and how to handle batch content changes.
4. Design allocation, counters, and idempotency so two workers cannot exceed quota.
5. Define expiration boundaries, stale-cache worker behavior, and post-expiration dispatch policy.
6. Describe concurrent revocation with allocation, plus guarantee boundaries toward the provider.
7. Preserve and reconcile the `UNKNOWN` attempt without arbitrarily generating a new key.
8. Construct the audit chain, closure conditions, and abuse tests.

A passing solution must prove the exception has basis and authority, applies strictly to approved content, is bounded at usage time, and does not weaken remaining business invariants. Every usage must trace from decision to effect; expiration or revocation must block new authority while preserving the ability to reconcile past events.
