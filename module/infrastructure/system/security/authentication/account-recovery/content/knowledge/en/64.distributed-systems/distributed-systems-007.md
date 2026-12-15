# Recovery reconciliation

## 1. What problem does reconciliation solve?

An account recovery workflow may traverse request intake, identity verification, approval, credential management, session management, and notifications. These services do not necessarily mutate state within a single transaction.

For example, the identity service changed MFA, but the response was lost. The coordinator still records "executing," while the session service has not yet confirmed revoking affected sessions. If the system treats this as a failed recovery and issues a new execution grant, it could change the credential a second time.

**Recovery reconciliation** is the process of cross-checking authoritative facts of a recovery operation, determining what is complete, what is unknown, and what discrepancies need handling, and then executing permitted remediation actions.

The goal is not to make all tables share the same status string. The goal is to bring the system to a state satisfying security invariants without creating out-of-scope grants, reviving used tokens, or overwriting a new credential with stale data.

Reconciliation is typically a supplementary recovery path to the direct processing flow. It does not replace transactions, idempotency, outboxes, or authorization at the executing service.

## 2. Distinguish reconciliation, retry, and a new recovery

| Activity | Meaning | Boundary to preserve |
|---|---|---|
| Reconciliation | Reading and comparing recorded outcomes | Does not fabricate new approval basis |
| Retry | Retrying the same command or step per contract | Keeps original identifier, content, and scope |
| Projection update | Making observation data reflect source truth | Does not turn projections into authorization sources |
| Security remediation | Performing an authorized follow-up action | Has its own authority, scope, and audit trail |
| New recovery | Creating a new business request | Must pass current verification conditions |

If the credential changed while the dashboard has not updated, updating the dashboard does not mean changing the credential again. If session handling is missing, continuing the identified revocation operation may be needed instead of issuing a new recovery token.

Conversely, an action like replacing MFA again because fraud was detected is a new security decision. It should not be hidden inside a "state sync" job lacking a clear authorization contract.

## 3. Identify the authoritative source for each fact

A reconciler needs to know which data is permitted to conclude a step occurred.

| Fact to verify | Illustrative authoritative source | Insufficient basis to conclude |
|---|---|---|
| Request content and version | Recovery workflow store | Content still open in a browser |
| Evidence accepted | Verification service or decision ledger | Unconfirmed support notes |
| Execution grant issued | Grant manager and corresponding decision | Projection only showing `APPROVED` |
| Credential changed | Operation result at the credential service | Command placed into a queue |
| Single-use grant consumed | Ledger or transaction owning consumption | A timed-out request |
| Affected sessions blocked | Revocation enforcement mechanism or security version per contract | ACK that broker received an event |
| Notification sent or delivered | Notification service outcome per published semantics | Outbox entry created |

Service names may vary across systems. What matters is that each fact has a clear owner, and other components distinguish source outcomes from what they have only observed so far.

If an authoritative source is unavailable, the appropriate outcome may be unknown. Do not use a convenient but stale replica to draw definitive security conclusions.

## 4. Invariants to verify

A design can start from the following invariants:

1. Every effect binds to the right tenant, subject, case, operation, and authorized content.
2. A single-use grant does not produce multiple credential changes outside its scope.
3. Committed outcomes are not lost merely because the coordinator missed the response.
4. Cancelled or revoked status is not made valid again by an old event.
5. Mandatory session handling conditions are met before announcing the corresponding completion level.
6. Old proof, approvals, and tokens are not reopened to fix a display discrepancy.
7. Remediation actions are traceable and do not silently alter history.

Not every discrepancy violates these invariants. A notification retrying within acceptable bounds may simply be an operational state. A changed credential where an attacker's session retains unauthorized access is a security issue requiring different priority.

## 5. Model outcomes across dimensions

A `recoveryCompleted` boolean is usually insufficient for reconciliation. Maintain separate results or references for critical steps.

```text
recoveryCaseReference
caseVersion
tenantReference
securitySubjectReference
operationReference
commandDigest
authorizationReference
credentialResultReference
sessionEffectReference
notificationReference
lastObservedSourceVersions
reconciliationState
lastReconciledAt
nextReconcileAt
```

Reconciliation states may distinguish:

- `CONSISTENT_PENDING`: incomplete, but consistent with expected progress.
- `UNKNOWN_SOURCE_RESULT`: required authoritative outcome not yet obtained.
- `PROJECTION_LAG`: source fact exists, but projection does not reflect it yet.
- `SECURITY_EFFECT_PENDING`: mandatory security effect remains unconfirmed.
- `CONFLICT_REQUIRES_REVIEW`: conflicting outcomes require authoritative review.
- `REMEDIATION_PENDING`: a permitted remediation plan is awaiting execution.
- `RECONCILED`: reconciliation criteria satisfied for the defined scope.

`RECONCILED` does not necessarily mean recovery succeeded. An operation rejected at the source with no effect and accurately reflected everywhere can still be reconciled completely with a business outcome of rejected.

## 6. Identify the operation before querying status

A reconciler must use stable identifiers, not look up operations by current email or approximate timestamp.

A command should be identified with constraints such as:

```text
authorityDomain
tenantReference
securitySubjectReference
operationId
action
commandDigest
requestVersion
```

`operationId` alone is not permission to view results. The lookup service must authenticate the reconciler and verify it is querying within the authorized scope.

Same idempotency key with different account, action type, or digest must be treated as a conflict. Do not take an existing result and attach it to another case just because the key matches.

For credentials shared across tenants, preserve the correct security subject domain. A case belonging to tenant A may reference an operation at the underlying identity service, but that does not permit A's reconciler to view or modify B's unrelated operations.

## 7. Observing multiple services does not form a global snapshot

Suppose the reconciler reads the credential service at T1 and the session service at T2. Between the two reads, the workflow may have advanced a step. The collected outcomes may never have coexisted at one instant.

Therefore, preserve source versions, outcome identifiers, and causal relationships. Timestamps help measure age or lag, but are insufficient to deduce decision ordering across independent services.

Useful principles include:

- Compare versions within the exact domain that issued that version.
- Do not compare the session service's sequence against the credential service's sequence as one counter.
- Use operation or causation references to connect effects to original decisions.
- Re-read when outcomes may change and evidence is insufficient for action.
- Distinguish unobserved state from state confirmed by the source as terminal.

A credential operation with an immutable result at security version 44 remains a historical fact even if the account is now at version 45 due to another change. Do not rerun the old operation simply because the current credential no longer matches the state at 44.

Similarly, a newer revocation watermark only satisfies an old effect when the scope and semantics of the mechanism guarantee it covers the sessions needing blocking. Do not simply see a larger number and conclude all requirements are met.

## 8. Distinguish unknown outcomes from confirmed failures

A timeout means the caller does not know the outcome within the wait period. It does not prove the receiving service failed to commit.

An operation-not-found response must also be interpreted per contract. It could mean querying the wrong tenant, reading a lagging replica, or the command still being ingested. Only when the authoritative source provides sufficiently strong semantics can a command be concluded unexecuted or terminally rejected.

| Observation | Appropriate conclusion |
|---|---|
| HTTP timeout after sending command | Outcome unknown; look up the same operation |
| Broker accepted command | Corresponding transport milestone reached; does not prove effect |
| Source confirms operation committed | Source effect can be recorded per result scope |
| Source confirms terminal rejected, no effect per contract | Record rejection outcome and reconcile related parts |
| Search index lacks operation | Insufficient basis if index is not a decision source |
| Automatic retries exhausted | Operational handling change needed; do not infer no effect |

When unknown, restrict subsequent steps and move to time-bounded reconciliation or authoritative intervention. Do not transition to `COMPLETED` just to free a stuck job.

## 9. Discrepancy matrix and permitted actions

| Coordinator observes | Source reality | Appropriate reaction |
|---|---|---|
| Executing | Credential committed | Record operation outcome; do not change credential again |
| Completed | Mandatory session effect pending | Record discrepancy; apply restriction rules or permitted remediation |
| Waiting for event | Outbox has unsent event | Continue delivering stored event per contract |
| No result received | Source temporarily unavailable | Keep unknown and schedule re-query |
| Token consumed | Missing link to operation | Investigate consumption source; do not reopen token |
| Case cancelled | Credential has committed result | Determine authoritative ordering and effect; do not assume cancel rolled back |
| Notification pending | Grant expired or revoked | Block delivering no-longer-appropriate secrets per policy |
| Approval cached as valid | Source revoked or content differs | Do not issue new authority from stale projection |

If a `COMPLETED` status was recorded erroneously, the projection may need updating to a status indicating remaining security work, along with adding a correction or discrepancy-detected event. Do not edit historical events to hide premature completion reporting.

Continuing session revocation or restricting access must rely on specific policy and authority. A reconciler must not implicitly lock every account just because one source responds slowly.

## 10. Plan scoped remediation

Separating detection from execution helps control what automation is permitted to do. A plan may contain:

```text
reconciliationPlanId
reconciliationRunId
caseReference
operationReference
observationReferences
observedSourceVersions
discrepancyCode
allowedAction
targetEffectReference
expectedWorkflowVersion
actionDigest
policyVersion
approvalReference
expiresAt
```

Automated actions may include updating projections from source outcomes, retrying delivery of a saved event, or retrying an authorized effect with the same identifier. Scope must derive from the original operation and policy, not an arbitrary target field sent by a client.

Changes like issuing a new grant, replacing a credential again, relaxing proofing conditions, or switching target accounts are usually not simple technical syncs. They require corresponding business workflows and authority.

A plan must expire or be re-evaluated when relevant conditions change. If the target or effect content changes, do not reuse an old approval simply by mutating the underlying payload.

## 11. Pseudocode for a reconciliation pass

The following example illustrates keeping boundaries between reading sources, classifying, and writing a plan. It is not a global transaction:

```java
ReconcileOutcome reconcile(WorkflowReference reference) {
    WorkflowView workflow = workflows.loadAuthorized(reference);
    SourceObservations observations = sourceReader.readRequiredAuthorities(
        workflow.boundOperationReferences());

    ReconciliationDecision decision = classifier.classify(
        workflow, observations, policies.currentRulesFor(workflow));

    return localTransaction.run(() -> {
        Workflow current = workflows.lockForUpdate(reference);
        if (current.version() != workflow.version()) {
            return ReconcileOutcome.reobserve();
        }

        ObservationRecord record = observationsRepository.append(
            current.reference(), observations, decision);

        if (!decision.hasEnoughEvidenceForAction()) {
            current.recordUnresolvedObservation(record.reference());
            schedules.planNextObservation(current.reference(), decision.retryClass());
            return ReconcileOutcome.unresolved();
        }

        projections.applyAuthoritativeFactsOnly(current, decision);

        if (decision.hasPermittedRemediation()) {
            RemediationPlan plan = planner.bindToCurrentOperation(
                current, record, decision);
            remediationPlans.insertIfAbsent(plan.effectKey(), plan);
            outbox.recordRemediationPlanned(plan);
        }

        audit.recordReconciliationDecision(current, record, decision);
        return ReconcileOutcome.recorded(decision.classification());
    });
}
```

The local workflow lock prevents two passes from writing the same projection based on a stale version. It does not lock state at the credential service or session service. The plan executor must recheck current conditions required by contract where the effect executes.

`effectKey` must be designed to identify the same effect of the same operation, with an appropriate unique constraint. Two scans detecting the same discrepancy must not create two independent change commands just because `reconciliationRunId` differs.

Do not hold local transactions open across network calls to sources. Versioned observations and re-checks avoid holding long locks, but must not be described as a cross-service atomic snapshot.

## 12. Safe retries and queryable effect outcomes

A retry executor must keep the same operation or effect reference, scope, and digest. If the source already has an outcome, it receives that outcome per permissions rather than creating a new effect.

When retrying session revocation effects, know the session set or generation to process. Do not turn a scoped revocation command into full-account revocation without policy authorization.

When redelivering an outbox entry, resend the saved logical event with a stable event ID. Do not generate a new event claiming the credential just changed if the reconciler merely discovered an old change. If backfilling or correcting missing history is needed, use an authoritative mechanism clearly stating the source and supplemental recording time.

Consumers must also deduplicate and control ordering per contract. Using an idempotency key on the reconciler's sending side does not automatically guarantee the target system handles it properly.

A committed operation result may be queried without re-consuming the grant. However, querying results must still be authorized and must not treat knowing an operation ID as access permission. Conditions for viewing results differ from conditions for executing a new change.

## 13. Do not reopen tokens or roll back credentials to make states match

If a grant is consumed while the coordinator still reads "not executed," the first action is finding the authoritative result. Do not set `usedAt` to null to let the flow run again.

If the credential changed while notifications failed, do not restore the old password or MFA just to return the system to its prior state. The old credential may be compromised, and old sessions may belong to an attacker.

Remediation actions usually need to advance toward a new safe state:

```text
Substantiated credential change
    + missing session effect
    → record source outcome
    → continue permitted session effect
    → apply policy restrictions when needed
    → confirm remaining completion conditions
```

If the original decision is found invalid, handle it as a new security event. Revoking grants, temporarily restricting operations, or re-verifying via a permitted workflow may be needed. Do not delete commit records to make it look as if the action never happened.

Cancelling a case post-commit also does not automatically undo the effect. The reconciler must determine actual state and follow-up mechanisms rather than treating cancellation event receipt time as the sole basis.

## 14. Periodic, event-driven, and scoped execution

Reconciliation can be triggered by timeout events, stuck operations, discrepancy alerts, or periodic scans. Multiple triggers can find the same case, so the design must tolerate duplicate deliveries.

A scan needs a checkpoint or cursor and an explicit tenant scope. Do not assume scanning an entire table observes a consistent snapshot of the whole system; state continues changing during the scan.

Operational options may include:

- Prioritizing cases with unknown mandatory security effects.
- Batching and limiting concurrency according to source capacity.
- Backoff and jitter when sources fail, avoiding retry storms.
- Scheduling next observations based on state type, not just one fixed interval.
- Thresholds for escalating to an authoritative human when automated resolution is impossible.

Operation age is a signal for review, not a basis for granting authority. An overdue job does not mean expired proof can be skipped or approvals automatically extended.

Leases can help prevent multiple workers from processing one case simultaneously, but an expired lease does not prove the old worker stopped. Writing plans and executing effects still require versioning, idempotency, or fencing at the corresponding boundaries.

## 15. Reconciler privileges and tenant protection

A reconciler often needs to read multiple sources, making its service account a high-value target. Separate observation privileges, planning privileges, and privileges to execute specific remediations.

For example, permission to look up credential results should not equate to permission to reset arbitrary credentials. An executor permitted to retry an existing session revocation operation should also not accept arbitrary payloads and revoke across any tenant.

Tenant, subject, and operation references must be checked at both read sources and effect receivers. Do not rely on a queue being called "internal" to skip scope checks.

Support permission to view a case also does not automatically grant permission to view all identity evidence or memberships in another tenant. Observation records should store the minimum necessary data, using protected references when appropriate.

Do not store raw recovery tokens, passwords, MFA secrets, recovery codes, or cookies in reconciliation records. A hash of a small-space secret also does not become safe data to expose in logs.

## 16. Audits, corrections, and quality observability

A reconciliation decision must be explainable in terms of which sources were read, which versions, what classification was made, and what action was chosen.

Distinguishable events:

```text
RECOVERY_RECONCILIATION_STARTED
RECOVERY_AUTHORITATIVE_RESULT_OBSERVED
RECOVERY_STATE_DISCREPANCY_DETECTED
RECOVERY_REMEDIATION_PLANNED
RECOVERY_REMEDIATION_APPLIED
RECOVERY_RECONCILIATION_UNRESOLVED
RECOVERY_RECONCILIATION_COMPLETED
```

`AUTHORITATIVE_RESULT_OBSERVED` may record observation time and reference the original commit time. Do not describe newly observing an old commit as a new commit.

If erroneously published state must be corrected, audits should preserve both detection and correction. Historical events are not rewritten to erase traces of the interval when the system displayed or acted improperly.

Useful metrics include count of operations with unknown outcomes, age of pending security effects, re-reconciliation counts, version conflict rates, and remediation plan backlog. Do not measure only jobs marked complete, as that metric can hide improperly closing unresolved cases.

A widespread source outage must be handled as a systemic issue, avoiding creating thousands of duplicate interventions. Conversely, a source coming back online does not by itself prove every stuck operation has finished reconciling.

## 17. Combined scenario: MFA replacement committed but session handling missing

A user loses their MFA device and completes a recovery case. Operation R is authorized to re-enroll the factor at the proposed version. The credential service commits the change, stores R's result, and creates an outbox event. The response to the coordinator is lost.

Initially, the workflow still reads executing. The reconciler looks up R using the original tenant, subject, and operation reference. The credential source returns a committed result at security version 44. The reconciler records that outcome without requesting another MFA change.

It continues checking the session effect required by the original plan. The session service has only recorded the command and has not yet confirmed completion criteria. The appropriate status is pending security effect, neither entire recovery failed nor complete under required criteria.

If the event remains in the outbox, the delivery mechanism continues forwarding that exact event. If the session operation must be retried, the executor uses the same permitted effect identifier and scope, rechecking current conditions per contract.

Meanwhile, the account undergoes another valid change bringing the version to 45. The reconciler does not rewrite R's credential to force the account back to 44. It reconciles R's historical outcome and determines whether the required session effect is covered by the new state or still missing per proper semantics.

Once sufficient evidence exists for the credential and mandatory session conditions, the workflow updates to match confirmed facts. Email may still retry separately if policy permits; email retries do not reopen the grant or send an expired recovery link.

## 18. Common reconciliation mistakes

| Mistake | Risk | Appropriate handling direction |
|---|---|---|
| Timeout treated as unexecuted | Issues extra grants and changes credential twice | Look up the same operation at the source |
| Setting all tables to completed | Hides incomplete security work | Reconcile per invariant and component |
| Reopening used tokens to retry | Single-use grant gets replayed | Keep ledger and look up authoritative outcome |
| Rewriting because current credential differs from old result | Overwrites a newer valid change | Keep historical result; check version and purpose |
| Not found in index means definitely uncommitted | Concluding from lagging replica or wrong scope | Use decision source's contract |
| Replaying event with new ID as a new commit | Consumers mistakenly think extra effect occurred | Preserve event ID and result origin |
| Fabricating approvals to fix discrepancy | Reconciler becomes an authorization bypass path | Remediate only within defined authority |
| Case cancellation treated as rolling back all effects | Misses changed credentials or sessions | Determine ordering and handle actual consequences |
| Comparing timestamps across services to decide truth | Wrong under clock skew or non-simultaneous reads | Combine versions, source outcomes, and causal relations |
| Exhausting retries closes as success | Loses track of unknown operations | Keep unresolved state and route appropriately |

Safe recovery reconciliation relies on authoritative facts, stable operation identification, and bounded remediation actions. It helps the system complete missing portions after timeouts or failed event deliveries without turning state repair into unintended re-issuance of account recovery privileges.
