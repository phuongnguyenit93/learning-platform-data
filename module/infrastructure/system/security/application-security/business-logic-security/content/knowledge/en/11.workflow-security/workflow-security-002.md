# Workflow completion criteria

A multi-step workflow is only secure when the system proves that the final business outcome has been achieved. Reaching the final screen, receiving an HTTP success status, or seeing all checkboxes marked is not enough to conclude that the workflow is complete.

In business logic security, an abuser can call the completion command directly, skip an approval step, alter content after approval, reuse evidence from another transaction, or replay an old result. If the completion criterion is merely a client-sent flag or a contextless counter, the entire workflow can be bypassed even when every individual API requires authentication.

This lesson belongs to the **Workflow Security** topic and focuses on how to define, enforce, and test completion conditions. The running example is a workflow to purchase and activate an enterprise service plan, involving a quote, approval when required, payment confirmation, and entitlement activation.

## 1. Completion must have concrete business meaning

Before writing an `if` condition, answer: once the workflow is marked completed, what does the organization commit has happened?

In this example, `COMPLETED` means:

- The purchase content has been finalized using server-determined data and pricing.
- Mandatory approval decisions are valid for that exact content revision.
- The required payment has been confirmed at the level demanded by the business.
- Usage entitlement for the exact plan has actually been activated for the right customer.
- No error, cancellation request, or unknown outcome remains that blocks finalizing the workflow.

Sending a notification email is follow-up work, not a completion criterion in this example. If another business domain considers confirmed notification delivery mandatory, its criteria must state that explicitly.

### 1.1. Distinguishing commonly confused milestones

| Milestone | What is known | What is not yet guaranteed |
|---|---|---|
| Valid request | Input received in valid structure | Business rules have been satisfied |
| HTTP returned success | Endpoint handled the call per its contract | All asynchronous work has finished |
| Command enqueued | There is a request waiting to be processed | Target service has executed successfully |
| Steps have been started | Execution attempts exist | Mandatory results have been achieved |
| User opens the "success" page | Browser navigated to the page | Payment or provisioning has been confirmed |
| Workflow `COMPLETED` | All final criteria have been verified | All future lifecycle actions such as refund or renewal are done |

If an API only accepts a request, it should return a status reflecting acceptance or in-progress state. Do not use a generic "success" label for both command acceptance and business completion.

### 1.2. Defining outcome boundaries

For a physical order, "order placement complete" may only include order confirmation and payment capture, while shipping is a separate workflow. For the digital service in this lesson, activating entitlement lies within the completion criteria itself.

There is no identical list of mandatory steps for all systems. What matters is that the outcome contract is explicitly documented and matches the business effects the application asserts.

## 2. Express criteria as verifiable invariants

Let:

- `W`: a specific workflow run.
- `r`: the business content revision being finalized.
- `p`: the applicable policy version.
- `e`: the execution epoch, used to distinguish one run from restarts.
- `R(W, r, p)`: the set of mandatory requirements derived by the server from content and policy.
- `T`: the time of the completion decision.

One way to express the condition:

```text
Complete(W, r, p, e, T) if and only if:

    W is in a state that allows finalization
    AND the finalizing actor or service has authority
    AND content, policy, and execution epoch still match
    AND the set of mandatory requirements has been validly determined
    AND every mandatory requirement has acceptable evidence
    AND aggregate cross-step conditions all hold
    AND no issue remains that blocks completion
    AND the finalization decision is recorded consistently with the checked data
```

The "every requirement" condition must be evaluated semantically, not merely by row count. Two pieces of evidence for the same step cannot substitute for missing evidence of another mandatory step.

Similarly, a step's "success" only has value when bound to the exact object, content, source, and execution run. A record with `status=SUCCESS` belonging to another order does not help complete the current workflow.

### 2.1. Aggregate conditions across steps

Some rules do not belong to any single step alone:

- Total recorded amount must cover the collectible amount per policy and in the right currency.
- The beneficiary and entitlement recipient must match the finalized content.
- Approvals must involve enough independent actors with appropriate authority limits and without violating creator-cannot-self-approve rules.
- The same payment transaction must not be used to complete two different orders unless the business explicitly permits such allocation.
- The granted package must match the purchased product code, scope, and duration.

All individual steps having a success label can still produce a wrong aggregate outcome. Therefore, the finalization step must also verify relationships across pieces of evidence.

## 3. Determine mandatory steps from trustworthy sources

The requirement set must be determined by the server based on business data and policy. The client may send valid choices such as the desired package, but must not decide on its own that payment or approval is unnecessary.

Policy example:

| Requirement | When mandatory? | Acceptable evidence |
|---|---|---|
| Confirm content and pricing | Every purchase | Finalized quote still satisfying validity rules for exact content |
| Approval | When value or package type meets policy condition | Decision set meeting limit, signer count, and separation of duties |
| Payment confirmation | When amount due is greater than zero | Verified payment result reconciled per business requirements |
| Entitlement activation | Every purchase in example | Confirmation that provisioning system activated the right entitlement |
| Notification email | Follow-up work | Does not block completion under example contract |

A trial package with zero amount may not require payment. However, the zero amount must be determined by the server from valid policy. A client-sent `total=0` value is insufficient to eliminate the payment collection step.

### 3.1. Do not use input flags to exempt steps

The following input is a dangerous design smell if used directly:

```json
{
  "workflowId": "WF-410",
  "paymentRequired": false,
  "approvalRequired": false,
  "allStepsCompleted": true
}
```

These flags are merely caller assertions. The handler must load the workflow content and compute the authoritative execution plan.

If the user is allowed to choose another purchase mode, the server must verify eligibility for that mode. For example, "invoice billing under credit contract" requires an active contract and corresponding authorization; it cannot be triggered merely by changing the payment method name.

### 3.2. Policy versioning

A long-running workflow may start under policy `p1` while the system has transitioned to `p2`. How policy applies must be defined:

- Retain the policy locked at start if business rules allow it, and record that version.
- Re-evaluate under the new policy at a specific milestone if required.
- Transition the workflow to a review-needed state when policy changes make old evidence insufficient.

Do not take the step set from the old policy and accidentally check limits under the new policy. Data and policy version must form an explainable decision.

## 4. Distinguish success, exemption, and unknown outcomes

A step state model may include:

| Step state | Meaning | Automatically satisfies mandatory requirement? |
|---|---|---|
| `PENDING` | Not yet executed or no result yet | No |
| `RUNNING` | Executing | No |
| `SUCCEEDED` | Achieved step outcome per contract | Only when evidence is valid and matches context |
| `FAILED` | Execution attempt failed | No; only a valid replacement outcome can satisfy the requirement |
| `UNKNOWN` | Unknown whether external system executed | No for mandatory confirmed outcomes |
| `CANCELLED` | Cancelled | No |
| `EXEMPTED` | Exempted by an authoritative decision or rule | Only when policy permits that exemption type |

Do not let `SKIPPED` simultaneously mean "not needed," "user skipped," "error so skipped," and "admin exempted." These cases carry different evidentiary weight.

### 4.1. Step exemptions also need evidence

An exemption decision should identify:

- The exempted step or requirement.
- The rule or authority permitting the exemption.
- The exact object and content revision.
- Scope, expiration if any, and applied reason.
- The deciding person or service, along with an audit trail.

If policy does not permit payment exemption in the current case, an `EXEMPTED` record does not make payment valid. Checking the status type must go together with checking its basis.

### 4.2. Avoid empty-set and counting traps

The following code can return true even when there are no steps:

```java
boolean completed = steps.stream()
        .allMatch(step -> step.status() == SUCCEEDED);
```

On an empty collection, `allMatch` returns `true`. If step configuration is missing or a wrong-tenant query returns an empty set, the workflow may be marked completed.

Confirm a valid plan and the presence of each mandatory requirement. In domains allowing a zero-step workflow, that must be an explicitly policy-defined case, not an accidental side effect of an empty set.

Similarly, `successfulRows == requiredCount` does not prove all distinct steps are present. Match by requirement identifier and required attributes.

## 5. Designing completion evidence

Evidence is data that can verify an outcome, not merely a status flag. For example, payment evidence must be distinguished from merely having sent a charge request.

A reference structure may include:

```text
Evidence:
    evidenceId
    tenantId
    workflowId
    stepId
    contentRevision
    executionEpoch
    source
    sourceOperationId
    outcome
    verifiedAt
    business attributes needed for reconciliation
```

Not all evidence has the same fields or lifetime. A quote may need to remain valid at purchase acceptance; recorded transaction evidence has a different lifecycle. Validity milestones should be defined according to the semantics of each evidence type rather than applying one uniform expiration to all.

### 5.1. Constraints to verify

| Constraint | Question to answer |
|---|---|
| Scope | Does the evidence belong to the right tenant and right workflow? |
| Content | Does it prove the outcome for the right price revision, product, and recipient? |
| Execution run | Does it belong to the current epoch or a cancelled run? |
| Source | Did the outcome come from an authoritative component and get verified? |
| Uniqueness | Is this evidence being improperly reused for another object? |
| Semantics | Does `accepted`, `authorized`, `captured`, or `active` match the outcome contract? |
| Validity | Is the result still valid at the policy-specified check milestone? |

For example, a result confirming payment authorization hold does not itself prove funds were captured if the criterion requires capture. Specific status names depend on the payment system; the application must map them into its chosen business semantics.

### 5.2. Callbacks and browser redirect pages

A browser redirect page is not a trustworthy confirmation source for a payment. The client can open the URL directly or replay parameters.

Results from external services must be processed through a verified channel per the integration contract. After source verification, you must still reconcile the right transaction, merchant or associated account, amount, currency, recipient, and business object.

Source verification answers "who sent the notification"; business reconciliation answers "what does this notification prove for which workflow." Both are needed.

## 6. Parallel branches and composite conditions

A workflow may have multiple branches running concurrently:

```mermaid
flowchart TD
    A[Finalize purchase content] --> B{Approval required?}
    B -->|Yes| C[Collect approval]
    B -->|No| D[Record basis for no approval]
    C --> E[Confirm payment per policy]
    D --> E
    E --> F[Activate entitlement]
    F --> G[Evaluate completion criteria]
    G -->|Evidence sufficient| H[COMPLETED]
    G -->|Missing or mismatch| I[Wait, reject finalization, or handle error]
```

The diagram only illustrates one ordering choice. If approval and another check run in parallel, the join point must know clearly whether all branches are required or any valid choice suffices.

### 6.1. AND joins and OR choices

- **AND:** every mandatory result must be present. Payment success does not replace entitlement activation.
- **Conditional OR:** one of the policy-allowed alternatives can satisfy the requirement. For example, prepayment or a valid credit contract.
- **Quorum:** enough independent actors must meet the criteria, not just enough records.

Where two approvers are required, two requests from the same person or two duplicate events do not form two independent decisions. Verify approver identities, authority levels, scope, content revision, and relationship constraints between them.

### 6.2. Selecting the outcome from multiple attempts

A step may fail and then succeed on retry. You should not require every historical record of the step to succeed; nor should you arbitrarily pick any old success record.

Determine the effective outcome of a step by operation identifier, execution epoch, and superseding rules. Attempt history is kept for investigation, while the finalization decision uses only evidence valid in the current run.

## 7. Lock content before finalizing the workflow

If price, product, or recipient changes after evidence has been collected, old evidence may no longer prove the right transaction.

Example:

```text
Content revision 12:
    BASIC plan, amount 100, customer A
    → approved and paid

Content modified to revision 13:
    ENTERPRISE plan, amount 1,000, customer B
    → client requests completion using revision 12 evidence
```

The server must refuse to finalize revision 13 with mismatched evidence. Do not merely check "there was an approval" or "there was a payment transaction."

Content can be frozen during finalization, or changes can be allowed by creating a new revision and re-evaluating affected requirements. Editing an unrelated description field versus changing the entitlement recipient may require different policies.

### 7.1. Three useful version types

| Value | Purpose |
|---|---|
| `rowVersion` | Detect concurrent writes on the root record |
| `contentRevision` | Bind evidence to the business content under review |
| `executionEpoch` | Reject late outcomes from a cancelled or superseded run |

The three values can be implemented differently depending on the system, but their purposes should not be conflated. Incrementing a version when updating callback receipt timestamp does not mean all old content evidence must be invalidated.

When a run is cancelled or restarted, an old callback must not resurrect the workflow. It may be stored for reconciliation, but must be excluded from the evidence set used to finalize the new run.

## 8. Consistent finalization under concurrency

Suppose one transaction is checking sufficient evidence while another transaction cancels the workflow or alters the entitlement to be granted. If the completion decision relies on an unprotected snapshot, both may be recorded in conflicting ways.

A design can use the workflow row as the coordination point:

1. Every operation modifying content, state, and effective evidence locks the same root row in a defined order.
2. The finalization handler loads content and evidence in the same transaction after acquiring the lock.
3. The handler evaluates criteria on a consistent dataset.
4. Write the completed state, summary record, audit, and outbox event in the same transaction.
5. Only expose the success result after commit.

Locking the workflow row alone only has this effect if related write paths actually follow the same protocol. If a callback can modify evidence without coordinating, the finalization handler holding the root row lock will not prevent that change.

### 8.1. Conditional updates

Even with locking, the write statement can reinforce assumptions:

```sql
UPDATE workflow
SET state = 'COMPLETED',
    completed_at = :completed_at,
    completion_id = :completion_id,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :workflow_id
  AND state = 'COMPLETING'
  AND row_version = :expected_row_version
  AND content_revision = :content_revision
  AND execution_epoch = :execution_epoch
  AND policy_version = :policy_version;
```

Placeholders represent bound parameters. The handler must verify that exactly one row was updated and roll back related records if not met.

This statement does not by itself prove sufficient evidence exists in child tables or other services. Correctness still depends on the checks and chosen coordination mechanism.

### 8.2. Do not call external services while assuming a global transaction

A local database transaction does not automatically span the payment system and the entitlement system. You cannot call two external APIs and expect a database rollback to undo every effect that occurred.

A `COMPLETING` state can be used to coordinate final work:

```text
RUNNING
    → COMPLETING
    → send entitlement command via durable delivery
    → receive and verify activation result
    → re-evaluate criteria
    → COMPLETED
```

Recording an outbox entry to send the activation command proves the intent to dispatch work was saved. It does not yet prove the entitlement is active. In the example contract, activation confirmation must be awaited before finalization.

If one part succeeded while the rest failed, the workflow must retry, reconcile, or compensate per policy. Do not change the label to completed just to avoid a prolonged in-progress state.

## 9. Java example: evaluating criteria with plan and evidence

The snippet below is pseudocode in Java syntax focusing on the order of checks. Data types and verification ports are described by contract, not as a standalone runnable application.

```java
CompletionManifest evaluateCompletion(
        WorkflowSnapshot workflow,
        CompletionPlan plan,
        Instant decisionTime) {

    if (workflow.state() != WorkflowState.COMPLETING) {
        throw new CompletionRejected("WORKFLOW_NOT_COMPLETABLE");
    }

    if (!plan.belongsTo(workflow.tenantId(), workflow.id())
            || plan.contentRevision() != workflow.contentRevision()
            || plan.executionEpoch() != workflow.executionEpoch()
            || !plan.policyVersion().equals(workflow.policyVersion())) {
        throw new CompletionRejected("COMPLETION_CONTEXT_MISMATCH");
    }

    // Plan is built by the server; do not take step lists from the client.
    if (!plan.isValid() || plan.requiredSteps().isEmpty()) {
        throw new CompletionRejected("INVALID_COMPLETION_PLAN");
    }

    Map<StepId, String> acceptedEvidence = new EnumMap<>(StepId.class);

    for (StepId requiredStep : plan.requiredSteps()) {
        StepEvidence evidence = workflow.effectiveEvidence(requiredStep)
                .orElseThrow(() ->
                        new CompletionRejected("REQUIRED_EVIDENCE_MISSING"));

        evidenceVerifier.requireAcceptable(
                workflow, plan, requiredStep, evidence, decisionTime);

        acceptedEvidence.put(requiredStep, evidence.id());
    }

    // Reconcile amounts, recipients, quorum, and cross-evidence relationships.
    aggregateRules.requireSatisfied(workflow, plan, acceptedEvidence);

    if (workflow.hasBlockingIssue()) {
        throw new CompletionRejected("UNRESOLVED_BLOCKING_ISSUE");
    }

    return CompletionManifest.from(
            workflow, plan, acceptedEvidence, decisionTime);
}
```

Component contracts:

- `CompletionPlan` is built by the server from authoritative content and policy. `isValid()` must detect missing mandatory requirements or conflicting configuration, not merely check for a non-empty list.
- `effectiveEvidence` selects valid evidence according to attempt and execution epoch rules, not an arbitrary successful row from history.
- `evidenceVerifier` checks source, tenant binding, workflow, step, content, epoch, outcome, and validity per evidence type.
- For `EXEMPTED`, the verifier also checks the basis permitting exemption; for `SUCCEEDED`, it verifies the outcome carries the exact semantics the requirement demands.
- `aggregateRules` checks relationships that cannot be inferred from a single piece of evidence alone.
- `hasBlockingIssue` reflects issues that actually block finalization in the consistent data model, not a flag sent by the request.
- `CompletionManifest` stores references to the evaluation outcome; creating the manifest does not mean the transaction has committed.

In this example, the plan requires at least one step, so an empty set is rejected. If a domain allows a step-free workflow type, it needs a dedicated policy branch describing the corresponding reason and outcome.

### 9.1. Finalization handler

```java
CompletionResult finalizeWorkflow(
        FinalizeCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        Workflow workflow = repository
                .findForUpdate(actor.tenantId(), command.workflowId())
                .orElseThrow(ResourceNotFound::new);

        authorizer.requireFinalizeAccess(actor, workflow);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "FINALIZE_WORKFLOW",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedCompletionResult();
        }

        workflow.requireRowVersion(command.expectedRowVersion());

        // Same transaction and same locking protocol as write paths.
        WorkflowSnapshot snapshot = snapshotLoader.load(workflow);
        CompletionPlan plan = planner.requiredFor(snapshot);
        CompletionManifest manifest = evaluateCompletion(
                snapshot, plan, clock.instant());

        String completionId = completionIds.newId();

        int changed = repository.completeIfUnchanged(
                workflow, manifest, completionId);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        completionStore.insert(completionId, manifest);
        audit.appendCompleted(completionId, actor.userId());
        outbox.appendWorkflowCompleted(completionId, workflow.id());

        CompletionResult result = CompletionResult.completed(completionId);
        commandLog.complete(claim, result);
        return result;
    });
}
```

This is the handler for the finalization step after the required external results are present. It does not send charge or provisioning commands directly inside this transaction.

Implementation requirements to maintain:

- Verify object-level permissions before returning a replay result or revealing progress.
- `transactions.required` only returns the result after commit; validation or write errors must roll back transaction changes.
- Loading the snapshot and writing the result use the same consistency mechanism. Concurrently changing permissions or policies also require clear validity rules.
- `commandLog` has a unique constraint for the key scope and rejects the same key with a different fingerprint.
- Completion result, success audit, outbox, and idempotency result are written in the same local transaction in this design.
- Input evidence must not be created by copying `verified=true` or `success=true` flags from the client.

## 10. Completing exactly once at the business level

An idempotency key handles replays of the same command. It is insufficient to prevent the same workflow from being finalized twice when two requests use different keys.

Combine:

| Control layer | Responsibility |
|---|---|
| Command idempotency | Identify retries with the same scope and same content |
| Workflow state and version | Only allow a valid transition from a finalizable state |
| Result unique constraint | Prevent two completion results for the same business run identifier |
| Side-effect identifier | Allow consumers to deduplicate when events are redelivered |

For example, if a workflow can be restarted, the result constraint might be `UNIQUE(tenant_id, workflow_id, execution_epoch)`. If each workflow may only be completed once in its entire lifetime, the constraint scope must match and must not accidentally allow a second time just by incrementing the epoch.

### 10.1. Lost response scenario

```text
Server commits COMPLETED and saves command result
    → connection drops
    → client does not receive response
    → client resends with same key and same content
    → server checks permission and returns saved result
```

The replay branch must be identified before guards meant only for new executions, such as checking a stale client version. Otherwise, a valid retry could report a conflict because the first successful call already incremented the version.

For a new command targeting an already-completed workflow, the API must clearly define whether to return the existing result or reject the new finalization. Whichever is chosen, it must not create additional completion audits or generate extra business effects for the same result.

Outbox events may be delivered multiple times on retry. Consumers must deduplicate by an appropriate identifier; one should not assume the whole system guarantees exactly-once delivery.

## 11. Unknown outcomes and post-completion changes

### 11.1. Timeout does not prove failure or success

When calling an external system times out, the request may have executed while the response was lost. Marking it successful to proceed lacks evidence; creating a new request with a different identifier can also cause duplicate charges or provisioning.

Retain the unknown state, reconcile using the saved operation identifier, and retry per the integration contract. Until sufficiently strong evidence arrives, the workflow does not meet the completion criterion for that outcome.

### 11.2. Late success callback after cancellation

A source-valid callback may still belong to a cancelled run. The handler must match `executionEpoch`, operation identifier, and current state.

A late callback may create a need to refund or revoke granted entitlements, but it does not itself permit transitioning a cancelled workflow to completed. Compensating actions must be coordinated and tracked separately.

### 11.3. Refunds, revocations, and disputes

`COMPLETED` records that criteria were met at the decision point under the contract. Afterward, refunds, entitlement revocations, or disputes may occur.

Define a post-completion model, such as a separate refund workflow or a new operational state with clear history. Do not silently edit old evidence to make it appear completion never happened.

Conversely, do not use a historical completion flag as permanent access rights. Current usage entitlement must reflect valid subsequent revocations or expirations.

## 12. Responses and decision explainability

When conditions are missing, the API should reflect true state:

| Scenario | Appropriate business response |
|---|---|
| Waiting for external system confirmation | Processing; not yet completed |
| Missing a mandatory evidence item | Not yet eligible, indicating the step if the caller is authorized to know |
| Evidence belongs to an old revision | Content conflict, affected parts must be re-evaluated |
| Insufficient authority to finalize | Access denied per contract and disclosure policy |
| Cancelled or requiring compensation | Cannot be finalized via normal command |
| Committed successfully but supplemental notification failed | Workflow remains completed; track notification failure separately |

Domain error codes might include `REQUIRED_EVIDENCE_MISSING`, `COMPLETION_CONTEXT_MISMATCH`, `UNRESOLVED_BLOCKING_ISSUE`, or `WORKFLOW_NOT_COMPLETABLE`. Mapping to HTTP depends on the API contract; semantics should remain consistent.

A completion decision record might store:

```json
{
  "completionId": "CMP-880",
  "workflowId": "WF-410",
  "tenantId": "tenant-A",
  "contentRevision": 12,
  "executionEpoch": 3,
  "policyVersion": "policy-7",
  "evidenceRefs": {
    "PRICE_CONFIRMED": "EV-Q12",
    "APPROVAL_COMPLETED": "EV-A21",
    "PAYMENT_CONFIRMED": "EV-P44",
    "ENTITLEMENT_ACTIVE": "EV-E18"
  }
}
```

This is an audit reference example, not a payload the client is allowed to self-submit as proof of completion. Decision timestamp, finalizing actor, check results, and exemption decisions must also be recorded per the actual model.

If hashes are used to detect tampering, understand that a hash does not itself prove an authoritative source. Integrity, source authentication, and write permissions are requirements that must be protected in storage and processing design.

A progress projection may lag behind the transactional source. It can be used to display progress, but decisions permitting entitlement consumption must rely on a source with appropriate guarantees, not on a UI-held flag.

## 13. Testing completion criteria against abuse paths

### 13.1. Scenario matrix

| Scenario | Expectation |
|---|---|
| Call finalization command directly before any step | Rejected; no completion result created |
| Configuration or query returns an empty step set | Detects invalid plan in the example domain |
| Two payment evidence records but missing entitlement evidence | Do not treat row count matching step count as completion |
| Client self-sends `paymentRequired=false` | Server still applies requirement per policy |
| Submit evidence from another tenant or workflow | Rejected, no cross-scope data disclosure |
| Approval evidence belongs to an old revision | Cannot be used for modified content |
| Two approval decisions from the same person | Does not satisfy a two-independent-approver quorum |
| Authorization hold result present but required capture not reached | Not treated as payment satisfied |
| Provisioning outbox written but no activation result yet | Still pending under the example contract |
| A mandatory step is `UNKNOWN` after timeout | Reconcile, do not assume completion |
| Callback from an old epoch arrives after cancellation | Does not resurrect or finalize the current run |
| All conditions valid | Finalize exactly one result with full evidence references |
| Retry same command after lost response | Return saved result, create no extra side effects |
| Two finalization commands using two different keys | Business constraints still prevent completing twice |

### 13.2. Concurrency and failure-point testing

Valuable integration cases:

1. **Completion vs. cancellation:** synchronize two threads to contend on one workflow; outcome must match a valid order and not create contradictory state.
2. **Completion vs. content edit:** must not finalize a new revision with a stale evidence snapshot.
3. **Callback vs. finalization:** handler must not read step state and evidence details from two inconsistent points in time.
4. **Two concurrent finalizations:** only one business outcome created, even with different idempotency keys.
5. **Failure after updating root but before writing manifest or outbox:** roll back all local finalization results.
6. **Commit succeeds then response is lost:** retry creates no extra result or independent business notification.
7. **Completion event replay:** consumer does not grant entitlement or recognize revenue a second time just because the event was redelivered.

Transaction and concurrency tests should use a database matching the deployment environment's characteristics. Mocks returning a canned step list rarely catch bugs between reads and writes.

### 13.3. Verify data that must not change

After a rejected finalization, verify:

```text
workflow does not transition to COMPLETED
completedAt and completionId are not newly assigned
no successful completion manifest is created
no audit entry reporting successful completion is written
no WorkflowCompleted outbox event is added
no payment capture or provisioning occurs from the rejected command
evidence and content are not altered to make conditions appear met
a rejection trail exists per the chosen observability policy
```

Valid results of earlier steps already recorded may remain. Rejecting finalization does not mean deleting payment history or automatically compensating every step; that requires a separate handling flow.

## 14. Applied exercise

Design completion criteria for a package purchase workflow with two customer types: prepaid and contract-based credit billing.

1. Write one sentence describing precisely what `COMPLETED` commits to for each customer type.
2. Build a table of mandatory requirements, conditional requirements, and supplemental work.
3. Specify the required evidence for pricing, approval, payment or credit billing, and entitlement activation.
4. Choose which content fields invalidate evidence when changed.
5. Describe how to handle timeouts, late callbacks, cancellation, and finalization command retries.
6. Point out local transaction boundaries and control mechanisms for steps in external services.
7. Define constraints preventing two completion results for the same business run.
8. Write three attack cases: swapping the evidence's target object, skipping a step, and sending two concurrent finalization commands.

A satisfactory design must explain which workflow completed, what content it completed, under which policy, and based on what evidence. The final status is only trustworthy when it is the outcome of that decision and is recorded consistently with verified facts.
