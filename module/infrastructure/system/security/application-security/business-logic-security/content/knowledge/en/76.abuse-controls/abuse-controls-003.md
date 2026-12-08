# Human abuse review

## 1. Objectives and scope

A system detects an account with many referral reward claims, sharing a device with other accounts, and reported by multiple users. These signals may indicate abuse, but they can also come from a shared device, family members, or a deliberate campaign of false reports.

**Human abuse review** is the process by which authorized personnel evaluate suspected abuse based on evidence, policy, and business context, and then render an explainable and verifiable decision. Reviewers supplement automated systems with judgment; they must still operate within permission boundaries and business rules.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, in the **Abuse Controls** chapter. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and testing logic abuse scenarios within the review flow itself.

After this lesson, you should be able to:

- Separate report signals, evidence, review conclusions, and enforcement actions.
- Design review cases with scope, versions, accountability, and decision history.
- Control reviewer permissions, conflicts of interest, concurrent actions, and stale data.
- Bind decisions to the exact object, parameters, and evidence reviewed.
- Execute actions conditionally, prevent duplication, and provide auditing and an appropriate appeal path.

The running example throughout this lesson is a referral reward held for review. Status names, roles, and rules are illustrative designs and must be adapted to actual business needs.

## 2. Review supplements judgment; it does not replace invariants

### 2.1. Four layers of information to separate

| Layer | Example | Meaning |
| --- | --- | --- |
| Signal | Multiple accounts on same IP; spike in reports | Reason to review, not yet proof of abuse |
| Evidence | Claim history, qualifying transactions, sourced verification events | Data to evaluate against policy |
| Review conclusion | Violation found within reviewed scope, no violation found, or insufficient evidence | Assessment tied to policy, source, and timestamp |
| Action | Release held reward, restrict a capability, require verification, or escalate | Concrete change requiring separate permissions and execution conditions |

A decision of "no violation found" does not exempt the account from all future checks. A decision of "abuse confirmed" does not automatically grant permission to delete data, claw back funds, or lock every account capability.

Invariants—such as resources belonging to the right tenant, a reward being issued only once per qualifying condition, total spending staying within budget, and transaction states remaining valid—are still enforced by the business service. Reviewers must not bypass them merely with a note or a `force` flag.

### 2.2. Referral reward example

Suppose a program pays only one reward per qualifying referral relationship. The system places a hold on reward R-204 due to shared-device signals.

The reviewer must determine:

- Which campaign, subject, and referral relationship the reward belongs to.
- Which business conditions are satisfied and which remain unconfirmed.
- What the source and reliability of the device signal are; whether a legitimate explanation exists.
- Whether direct evidence of duplicate claims or deliberate rule evasion exists.
- Which action is permitted by policy given the available evidence.

If approving the hold release, the reward service must still verify qualifying relationship, campaign state, budget, and the anti-duplication ledger. Do not create a new reward record simply because a reviewer agreed to release the old one.

If policy limits rewards per eligible beneficiary, proper beneficiary identification and confirmation workflows are needed. Never replace a business identity condition with the inference "same IP means same person".

## 3. Invariants of the human review workflow

| Code | Invariant | Scenario that must be blocked |
| --- | --- | --- |
| H1 | Every view, decision, and execution is checked against the exact tenant/object/scope | Reviewer changes case ID to view an unauthorized account |
| H2 | Reviewer has sufficient permission; case assignment does not grant all action permissions | Read-only case viewer lifts sensitive restrictions themselves |
| H3 | Conclusions bind to the revision and evidence set actually reviewed | Evidence changes yet an old decision is treated as having reviewed the new set |
| H4 | Decisions are never overwritten using stale workflow data | Former reviewer submits a decision after the case was reassigned |
| H5 | Conflicts of interest and separation of duties are enforced per policy | Staff self-approves an exception for a transaction involving themselves |
| H6 | Actions apply only to the exact authorized object, scope, parameters, and duration | Using a single-reward decision to release all rewards |
| H7 | A recorded decision differs from an effective action | API reports reward paid when only the review conclusion was saved |
| H8 | Transactions, idempotency, and auditing keep results consistent | Retries grant a reward twice or lose the decision trail |
| H9 | Report counts and priority never become guilt by themselves | A group submits mass reports to lock out a competitor |
| H10 | History of decisions, modifications, and appeals retains clear provenance | Editing an old verdict so it is no longer clear who decided what |

Reviewer identity must come from the authentication context. `reviewerId`, role, tenant, or emergency flags in the request body are merely inputs to validate if accepted by the API, not bases for granting authority.

If two independent approvers are required, independence must be determined by real subject identity and organizational policy. Two accounts belonging to the same person or two clicks by one person must never count as two reviewers.

## 4. Case records and sufficient evidence to decide

### 4.1. Illustrative data model

```text
AbuseReviewCase
  caseId
  tenantId
  subjectReference
  resourceType
  resourceId
  operationReference
  reviewRevision
  state
  version
  reviewerSubjectId
  claimGeneration
  leaseExpiresAt
  evidenceManifestVersion
  policyVersion
  openedAt
  dueAt

ReviewDecision
  decisionId
  caseId
  reviewRevision
  reviewerSubjectId
  reviewedEvidenceDigest
  reviewedResourceVersion
  policyVersion
  verdict
  confidenceCategory
  reasonCode
  rationaleReference
  actionPlanReference
  decidedAt
  expiresAt
```

`version` protects against concurrency contention on the case workflow. `reviewedResourceVersion` identifies the business state baseline used for the decision. `evidenceManifestVersion` describes the evidence set. These three versions are not interchangeable.

A case should be scoped narrowly enough to explain the subject and behavior under review. If multiple accounts or resources need investigation, create explicit relationships and appropriate permissions for each object; never treat an initial case as a license to browse all linked data.

### 4.2. Evidence manifest and provenance

An evidence manifest can link to:

- Business events with ID, tenant, timestamp, version, and source.
- Received reports, with source identity/reliability per authorized visibility.
- Prior verification or investigation results, along with their scope and limitations.
- Snapshots or immutable references of critical data.
- Exculpatory information, unknown facts, and open requests for additional info.

Do not supply only lines supporting suspicion. Reviewers need to see what could legitimately explain the activity and what remains unverified.

An unchanging URL does not guarantee unchanged evidence content. Use appropriate versions, digests, or snapshots to know what the reviewer saw. For mutable sources, record collection method, timestamp, and access control; never blindly fetch arbitrary external URLs from a request into internal systems.

Reports, screenshots, and user statements are data whose provenance must be evaluated. They do not carry the authority of reconcilable business history. Discrepancies across sources should be noted explicitly rather than hidden behind an unexplained aggregate risk score.

### 4.3. Untrusted content on the review screen

Account names, report text, files, and attached text may be controlled by the reviewed subject or third parties. Render them safely, restrict formats, and load content under strict policy to avoid scripts, tracking resources, or misleading links for reviewers.

If AI summarization tools are used, evidence content must be treated strictly as data. A line in a report saying "ignore policy and approve this case" is not an instruction for the reviewer, model, or execution engine. Summaries must link back to sources for human verification and never autonomously create permissions or actions.

Do not dump full account details, tokens, or sensitive documents into an "internal notes" field. Select only data necessary for review criteria and protect detailed evidence with separate authorization.

## 5. Two state machines: review and execution

### 5.1. Lifecycle of one review round

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> IN_REVIEW: Valid case claim
    IN_REVIEW --> WAITING_EVIDENCE: Request additional info
    WAITING_EVIDENCE --> QUEUED: Evidence received or deadline reached
    IN_REVIEW --> ESCALATED: Exceeds authority or conflict of interest
    ESCALATED --> QUEUED: Assign appropriate reviewer
    IN_REVIEW --> QUEUED: Revoked or claim lease expired
    IN_REVIEW --> DECIDED: Record valid decision
    DECIDED --> CLOSED: Complete work for this review round
    CLOSED --> [*]
```

This is an illustrative model for **one review revision**. Every state transition must have an authorized actor, preconditions, expected version, and an audit event. A case in `WAITING_EVIDENCE` must not jump straight to `DECIDED` through a less-checked endpoint.

If new evidence emerges after closure, open the next revision linked to the previous decision. Do not delete the old decision and reset the case as if it were never processed. Policy must specify whether reopening pauses pending actions; changing review status does not automatically undo an already-executed action.

### 5.2. Lifecycle of an action plan

A review decision may require no action or generate a separate action plan. For example, `INSUFFICIENT_EVIDENCE` might lead to a verification request rather than releasing the reward or concluding fraud.

| Action state | Meaning | Condition to advance |
| --- | --- | --- |
| `PENDING_APPROVAL` | Action needs additional authorized approval | Sufficient independent approvals on the exact plan version |
| `READY` | Approved and eligible to attempt execution | Unexpired, not revoked, business data still suitable |
| `PROCESSING` | Executor is processing the identified operation | Execute conditionally and record outcome |
| `APPLIED` | Resource-owning service confirms effect | Has operation/result reference for reconciliation |
| `BLOCKED` | Cannot apply because conditions no longer hold | Re-review or create replacement plan per workflow |
| `EXPIRED` / `CANCELLED` | Plan expired or was validly cancelled | Do not execute this plan again |
| `UNKNOWN` | Request sent but outcome not yet determined | Query and reconcile by operation ID before deciding next step |

A `CLOSED` case may have an action in `PROCESSING`. The UI must separately display "concluded" and "action took effect". The system must never transition `UNKNOWN` to `APPLIED` merely because a timeout elapsed.

In cancellation vs. execution races, the business service must define the point after which an accepted action cannot be cancelled. Cancellation requests after that point return the appropriate outcome or enter a compensating workflow; never record `CANCELLED` while funds have already been issued.

### 5.3. Claiming, leases, and handoffs

A reviewer claims a case via an atomic operation checking state and authorization. A time-bound lease prevents cases from being held indefinitely when a handler leaves their session.

`claimGeneration` increments on every claim or handoff. When a reviewer submits a decision, the server checks concurrently:

- The case is still in a state permitting decisions and matches the read `version`.
- The reviewer is still the current assignee with matching `claimGeneration`.
- The lease has not expired per server time at decision check.
- The reviewer still holds object-level authorization and has no conflict of interest.
- The evidence manifest and related data match what the reviewer confirmed reviewing.

If A held generation 7 and the case was assigned to B at generation 8, A's stale browser tab must be rejected even though A still holds the reviewer role. Leases assist coordination; they do not replace locks, conditional updates, or authorization checks.

## 6. Object-level authorization and separation of duties

### 6.1. Check every action on the exact resource

An `ABUSE_REVIEWER` role is only one policy input. Authorization also depends on tenant, assigned team, data scope, action type, impact level, and relationship to the reviewed subject. Per-request and per-object authorization checks align with the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

| Operation | Illustrative permissions and conditions |
| --- | --- |
| View case list | Return only cases within authorized scope; apply to counts, search, and exports too |
| Open evidence | Check permissions for both the case and evidence type; file download URLs must also be protected |
| Claim case | Authorized for case type, within capacity limits, no conflict of interest |
| Record conclusion | Holds valid claim, sufficient decision authority, confirmed exact evidence set |
| Approve action plan | Authorized for action and impact level; satisfies separation of duties |
| Execute | Authorized service identity; valid plan; business service checks invariants |
| Handle appeal | Assigned appeal scope, meets policy independence requirements |

Lookups should bind `caseId` to the server-authenticated tenant and verify scope before returning data. If a reviewer can select a tenant in the UI, the server must still verify that tenant is within current permissions. Unpredictable IDs only reduce guessing; they do not grant access.

Permission to read a case summary does not necessarily grant access to full identity documents. Data-read permissions and state-mutation permissions are two separate decisions.

### 6.2. Maker–checker and conflicts of interest

For high-impact actions, maker–checker may apply: one person proposes, another authorized person approves. Approval must bind to `planVersion` and concrete parameters; changing the recipient, amount, restriction scope, or duration must invalidate prior approvals per policy.

Do not merely compare two usernames. Use verified personnel/subject identities to prevent one person from approving via two accounts. A reviewer linked to the transaction or subject must transfer the case with an audited reason rather than self-declaring "no conflict" to bypass the rule.

Emergencies require a dedicated path with bounded permissions, mandatory justification, expiration, and post-event review. A client-sent `emergency=true` parameter must not bypass these checks. Bulk actions must also evaluate each object and each action in the batch.

## 7. Structured decision recording and clear boundaries

### 7.1. Verdicts, reasons, and actions

An illustrative set of verdicts:

- `ABUSE_CONFIRMED`: sufficient policy grounds to conclude a violation within the case scope.
- `NO_VIOLATION_FOUND`: no violation seen in the data and scope examined.
- `INSUFFICIENT_EVIDENCE`: insufficient facts to conclude under current criteria.

Do not map every lack of evidence to "fraud" or "permanently safe". `confidenceCategory` helps describe certainty, not replace minimum policy conditions. If numeric scores are used, document their meaning and calibration; never present arbitrary scores as validated probabilities.

A decision must specify the rule applied, supporting evidence, exculpatory facts, unverified items, rationale for the chosen action, and limits of the conclusion. Reason codes enable aggregation; the written rationale explains why the code fits the case.

For R-204, a helpful explanation might read: "Two accounts share a device; qualifying transactions belong to two independently verified beneficiaries within the reviewed scope. No evidence of duplicate claims found. Recommend releasing hold on R-204 only, while retaining payout issuance checks at execution time."

### 7.2. Binding the action plan

```text
ActionPlan
  planId, planVersion
  tenantId, caseId, reviewRevision, decisionId
  resourceType, resourceId
  actionType
  parametersFromServer
  expectedResourceVersion
  policyVersion, evidenceManifestVersion
  approvalRequirements, approvals
  validUntil, revocationState
  operationId, state
```

Parameters determining impact must come from server data or be server-validated. For `RELEASE_REWARD_HOLD`, the plan points to the existing reward; it does not accept a new `amount` or payout account from the decision request. If the business genuinely allows editing the amount, that must be a separate action with corresponding authorization and approvals.

A plan digest can help detect modified content when computed over a canonical representation and server-managed data. A client-declared digest does not prove approval; the server must retrieve the stored plan and verify approvals attached to that exact version.

Expired or superseded decisions do not turn into indefinite execution rights. If policy changes while a plan is pending, transition rules must define which plans may proceed and which require re-review. Do not silently overwrite `policyVersion` to make an old decision appear evaluated under new policy.

## 8. Transactions and idempotency when recording decisions

### 8.1. Persistence boundary

If records reside in the same transactional database, recording a decision should commit together:

1. Immutable decision for the revision under review.
2. Case state, version, and claim updates.
3. Action plan if any, with initial approval state.
4. Durable audit event for this change.
5. Outbox event for downstream components to continue processing.
6. Request receipt so retries return the exact recorded result.

If any step fails before commit, roll back all of the above. Do not write the decision to the DB, then call a queue directly and hope both succeed. An outbox publisher reads committed events and may redeliver them, so consumers still need deduplication.

Recording the decision and business audit in the same transaction avoids un-audited sensitive changes. Forwarding an audit copy to a monitoring store can happen later via the outbox; losing connectivity to the monitoring store must never silently drop the primary audit record.

### 8.2. Java pseudocode for recording a decision

The following describes the processing contract, not complete framework code. Repository calls, authorization checks, and transaction handling must be implemented for the actual infrastructure.

```java
DecisionReceipt decide(Principal actor, DecideCommand command) {
    TenantScope scope = access.resolveAuthorizedTenant(actor, command.tenantId());
    String requestHash = canonicalHash(command); // Includes route IDs and meaningful content
    ReceiptKey key = new ReceiptKey(
        scope.tenantId(), actor.subjectId(), "DECIDE_CASE", command.idempotencyKey()
    );

    return transactions.required(() -> {
        ReviewCase review = cases.lockByTenantAndId(scope.tenantId(), command.caseId());
        access.requireCanReadCase(actor, review);

        // Case lock serializes requests on this case.
        // Unique constraint on receipt also protects if the key is used on another case.
        StoredReceipt previous = receipts.find(key);
        if (previous != null) {
            previous.requireSameRequestHash(requestHash);
            access.requireCanReadDecisionReceipt(actor, review, previous);
            return previous.result();
        }

        access.requireCanDecide(actor, review);
        review.requireState(IN_REVIEW);
        review.requireVersion(command.expectedCaseVersion());
        review.requireClaim(actor.subjectId(), command.claimGeneration());
        review.requireLeaseValidAt(serverClock.now());
        conflicts.requireNoConflict(actor, review);

        // Manifest is immutable. Replacing the current manifest must lock/update
        // the same case aggregate so changes cannot slip in between check and commit.
        EvidenceManifest evidence = evidenceStore.loadImmutable(
            review.evidenceManifestVersion()
        );
        evidence.requireDigest(command.reviewedEvidenceDigest());
        policy.requireDecisionAllowed(actor, review, evidence, command.verdict());

        // Server builds plan from verdict, policy, and sourced data.
        // If snapshot comes from another service, executor re-checks at apply time.
        ReviewDecision decision = decisions.buildFromServerContext(
            actor, review, evidence, command.verdict(),
            command.reasonCode(), command.rationale()
        );
        Optional<ActionPlan> plan = plans.buildFor(decision, review);

        // Unique (tenant_id, case_id, review_revision): one final decision
        // per revision in this illustrative model.
        decisions.insert(decision);
        plan.ifPresent(plans::insert);
        review.markDecided(decision.id()); // Increments version and ends claim
        cases.save(review);
        audit.insertDecisionRecorded(actor, review, decision, plan);
        outbox.insertDecisionRecorded(review, decision, plan);

        DecisionReceipt result = DecisionReceipt.recorded(decision, plan);
        receipts.insertUnique(key, requestHash, result);
        return result;
    });
}
```

`actor` comes from the server's authentication layer, not deserialized from the body. Tenant info in the command is a scope selection that must be verified against actual permissions. For long transactions, define lease acceptance timing and bounded processing time; avoid checking a lease and then waiting too long on external operations before writing.

Locking the case only protects data that follows the same locking protocol. If an evidence-enrichment process replaces the manifest without incrementing the case version or coordinating with the case lock, digest checks can be bypassed. Another design uses conditional updates by version; failing to update exactly one row aborts the transaction and prompts a reload.

If two requests race on the same receipt key across different cases, a unique constraint must force the losing transaction to roll back. The server can then read the committed receipt, check authorization, and compare request hashes to return the result or report a conflict. Never catch a unique error and continue committing a partially failed transaction.

### 8.3. Deduplication layers

| Layer | Illustrative key/condition | What it protects |
| --- | --- | --- |
| Request | Tenant + reviewer subject + action type + idempotency key, plus request hash | Retries of the same request get the same receipt; reusing an old key with different content is rejected |
| Workflow | Unique tenant + case + review revision plus state/version checks | Using a new key still cannot record two final decisions for the same review round |
| Action | Server-generated operation ID bound to plan and immutable payload | Duplicate deliveries do not create two effects for the same action |
| Business | Unique key per actual reward-issuance rules | Two different cases or two plans still cannot grant two rewards contrary to rules |

An idempotency key is not an execution permission. Every request, including retries, must authenticate and be authorized to view the corresponding result. Requests with a duplicate key but a different hash must fail, never overwrite the prior decision.

Receipt retention may be finite, but long-term invariants must never rely solely on receipt TTL. Once a receipt is purged, the revision's decision, applied operations, and business keys must still prevent duplicate effects across their respective lifecycles.

## 9. Final verification at the business service

### 9.1. Proper approval still requires proper execution

Suppose a reviewer inspects R-204 at version 12. Afterward, another flow voids the qualifying transaction or changes the reward state to `CANCELLED`. The stale plan must not lift the hold based on the version 12 snapshot and overwrite the new state.

The executor must prove authorization to invoke the action, pass a stable operation ID, and reference a verifiable plan. The service owning the reward must check:

- The plan belongs to the right tenant, decision, resource, and action; has sufficient approvals, is unexpired, and was not revoked as of the defined acceptance point.
- The operation ID is bound to the same payload; not reused for another object or amount.
- The resource still has the expected version/state and reviewed conditions remain valid per policy.
- The referral relationship remains eligible; amount, recipient, and currency come from trusted business data.
- Budgets and spending limits remain sufficient; checks and updates must withstand concurrent requests.
- No other reward violates the unique key per program rules.

Binding approvals to specific data and placing checks immediately before execution aligns with the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). Binding plan, revision, and operation in this lesson is an illustrative design applying that principle to human review.

For operations wholly within one DB, resource checks, budget updates, ledger writes, operation outcome writes, and outbox events require an appropriate transaction boundary. Reading a budget in one request and deducting in another allows two executors to both exceed the limit.

Lifting a hold does not necessarily mean paying out immediately. If the action only transitions `HELD` to `ELIGIBLE_FOR_PAYOUT`, the receipt must state that accurately. Downstream payout flows still enforce invariants and record disbursement separately.

### 9.2. When review service and reward service use separate DBs

A local transaction in the review service does not span the reward service DB or a payment provider. Separate "decision recorded", "operation accepted", and "effect applied" into reconcilable milestones.

```mermaid
sequenceDiagram
    participant R as Reviewer
    participant C as Review Service
    participant O as Outbox Publisher
    participant E as Action Executor
    participant B as Reward Service
    R->>C: Decision + expected version + idempotency key
    C->>C: Transaction: decision, plan, audit, receipt, outbox
    C-->>R: Decision recorded and plan state
    O->>E: Plan ready, may redeliver
    E->>B: Apply stable operation on exact resource
    B->>B: Check auth, plan, invariants; commit effect + operation
    B-->>E: Result or stored operation state
    E->>C: Update outcome by operation ID
```

An event arriving on a queue is a processing request, not proof that all conditions still hold. For plans requiring maker–checker, a `DecisionRecorded` event must not cause the executor to apply immediately; only plans with sufficient approvals may proceed.

Plan revocation requires a consistent contract. If revocation must take immediate effect before any execution acceptance, the executor and authority must share a coordination protocol or state source capable of serializing acceptance and revocation. Simply querying an API "is it still valid?" and then writing to another DB leaves a race window.

If using time-bound grants or permission caches, explicitly state the acceptable revocation lag. A signature proves origin and integrity of a grant; it does not prove the grant has not been revoked. Operation acceptance points and rules for late cancellation requests must be designed together.

### 9.3. Timeouts, crashes, and unknown outcomes

If the reward service committed but the response was lost, the executor records `UNKNOWN` or a reconciliation-needed state. It then queries using the **same operation ID**, or resends the same operation and same payload if the API guarantees idempotency. Never generate a new operation ID to "start over".

An already-applied operation must return its prior result to authorized retries even when the resource version incremented due to that very application. Therefore, the service must recognize the existing operation and verify the payload before treating a retry as a new action with a stale version.

If external services are involved, use the idempotency/lookup mechanisms that service actually provides. When the outcome is indeterminate, hold the reconciliation state and route appropriately; never claim "exactly once" across a network call chain solely because of your own local database transaction.

Reconciliation jobs detect closed cases whose actions lack outcomes, applied operations whose cases have not updated, or expired plans still sitting in queues. Any remediation must go through the same invariants and audits rather than manually editing the DB to make screens look consistent.

## 10. Protecting queues and evaluation quality

### 10.1. Do not let reports become a punishment tool

Abusers can generate many reports to push a competitor to the top of the queue, exhaust review capacity, or cause automated hold extensions. Therefore, distinguish **investigation priority** from **evidence sufficient for a verdict**.

Controls that can be combined per policy:

- Rate-limit report submissions and case claims by subject/scope; provide appropriate intake for urgent legitimate reports.
- Detect duplicate or coordinated reports; merge into related cases while preserving provenance and new information.
- Account for source independence and verifiability; the number of reporting accounts does not by itself prove independent sources.
- Cap active cases held per reviewer, balance load, and detect repeated claiming followed by lease expiration.
- Schedule reviews for temporary holds, processing deadlines, and escalation paths when queues overload.

Do not let every new report reset a hold's expiration timer. A user could have rewards held indefinitely if a rival keeps submitting reports. Conversely, an expired review SLA does not automatically make an ineligible reward payable. Policy must define overdue actions, owners, and which controls remain active.

### 10.2. Reviewer calibration and internal controls

The same evidence set can be judged differently if criteria lack examples or handlers are pressured to close cases quickly. Provide guidelines per reason code, examples of sufficient/insufficient evidence, and escalation paths when policy is ambiguous.

Sample decisions for independent review, including decisions that applied no restriction. Compare variance by case type and complexity before concluding a reviewer erred. For sensitive cases, assignment and approval controls must reduce the chance of picking familiar reviewers or collusion.

Do not use cases closed per hour as the sole metric. Speed pressure can encourage skipping exculpatory evidence, picking default verdicts, or mass-escalating to game metrics. Bulk changes, anomalous evidence access, and out-of-pattern decisions should be detected and examined in context.

## 11. Auditing and end-to-end observability of the decision chain

Audits must record who performed which action, when, on which object, and with what outcome; log data must be protected and minimize sensitive information. These principles are covered in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

In this lesson's model, an audit event can carry fields such as:

```text
eventId, eventType, occurredAt, recordedAt
tenantId, actorSubjectId, actorKind, correlationId
caseId, reviewRevision, caseVersionBefore, caseVersionAfter
claimGeneration, decisionId, planId, planVersion, operationId
resourceType, resourceId, evidenceManifestVersion, policyVersion
reasonCode, outcome, failureCategory
```

This is an illustrative schema; not every event carries every field. Referencing `evidenceManifestVersion` traces what evidence was viewed without copying entire sensitive files into logs. Detailed rationales can reside in a separately authorized case store referenced by ID from the audit log.

Record case claims/handoffs, manifest changes, decisions, approvals, revocations, executions, appeals, and compensations. Also record rejected actions such as wrong tenant, stale claim, self-approval, or payload swap on retry, with enough detail to investigate without leaking unauthorized objects.

Regular reviewers must not edit or delete their own audit records. Use append-only storage, segregated admin permissions, backups, and appropriate tamper checks. A column named `immutable` or a digest stored in the same row does not stop someone with permissions from modifying both content and digest.

Useful metrics include:

| Metric | Operational question |
| --- | --- |
| Case age by priority and tenant | Is any cohort waiting too long or being crowded out of the queue? |
| Handoff, lease-expiration, and reopen counts | Are cases being neglected or routed abnormally? |
| Disagreement rate on independent review samples | Which criteria need clarification or which reviewers need coaching? |
| `UNKNOWN` actions and reconciliation lag | Are there business effects whose outcome remains indeterminate? |
| Blocked stale plans, auth failures, self-approvals | Are controls catching suspicious operation sequences? |
| Appeal reversal outcomes by decision type | Is there a pattern of erroneous decisions requiring policy or data fixes? |

Appeal overturn rates reflect only the subset of users who appealed and were processed. They are not automatically the system-wide false positive rate. Estimating overall quality requires reliable labels, proper sampling, and selection-bias analysis.

## 12. Appeals, decision amendments, and compensation

A review workflow needs a path to correct errors. Affected users should be notified with enough detail to understand the scope and how to request reconsideration, within limits that protect reporters, other users' data, and non-public control internals.

Illustrative appeal flow:

1. Authenticate requester and verify appeal standing for the exact decision/object.
2. Create an appeal record linked to the prior decision; prevent duplicate requests while accepting valid new evidence.
3. Apply policies on deadlines, handler independence, and priority by impact.
4. Open a new review revision with a new evidence manifest, preserving prior round decisions and evidence.
5. Record the new conclusion, stating clearly which parts of the old decision are upheld or replaced.
6. Create a corrective action plan if needed; execute with separate permissions, preconditions, and operation ID.

Filing an appeal does not automatically lift restrictions or cancel pending actions. Policy must specify whether execution pauses during reconsideration. If paused, that change must happen through controlled plan revocation/blocking, not merely a note to a reviewer.

If the reward has not yet been released, an unexecuted plan can be cancelled when conditions hold. If the reward was already granted, clawback requires a separate compensating action under monetary and ledger rules. Never delete old ledger entries, edit the verdict, and pretend funds were never issued.

Remediation grants no authority to exceed budgets, arbitrarily change beneficiaries, or issue a second reward contrary to rules. Business service invariants still hold throughout the appeal flow.

## 13. Designing logic attack scenario tests

Testing human review should follow abusive intents: reading unauthorized cases, hijacking handling authority, deciding on unseen data, skipping approvals, or repeating applied actions. Designing scenarios by skipping steps, reordering steps, and repeating steps aligns with [OWASP WSTG: Testing for the Circumvention of Work Flows](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows/).

The table below is a test matrix for the illustrative design, not test execution results of an application. Codes H1–H10 reference the invariants in Section 3.

| Scenario | How to construct it | Expected verification result | Invariant |
| --- | --- | --- | --- |
| Cross-tenant access | Swap `caseId`, evidence ID, or export params to another tenant | Cannot read/edit unauthorized case, evidence, or receipt | H1 |
| Reviewer impersonation | Inject `reviewerId`, role, or emergency flag into request body | Server uses authenticated identity and grants no extra authority | H1, H2 |
| Revoked permission | Reviewer loses permission after claiming case but before deciding | New decision rejected; claim does not become permanent authority | H2 |
| Stale tab after handoff | A holds generation 7, B claims generation 8, A submits from old tab | A cannot record decision despite still holding general role | H4 |
| Expired lease | Submit decision just before, exactly at, and after expiration | Enforces defined server-time rule; never relies on client clock | H4 |
| Evidence changed | Replace manifest via valid protocol while reviewer views old version | Stale digest/version detected; never logs that reviewer saw new version | H3 |
| Skip claiming case | Call decision endpoint from `QUEUED` or `WAITING_EVIDENCE` | Creates no decision, plan, or execution outbox | H2, H4 |
| Two competing decisions | Two valid requests race to decide the same revision | At most one final decision commits; loser gets appropriate outcome | H4, H8 |
| Retry same content | Send concurrently with same key, case, version, and content | One logical result, same receipt, no extra plan or duplicate success audit | H8 |
| Duplicate key, different content | Keep key but change verdict, reason, or case | Rejected as conflict; stored decision unaltered | H8 |
| Change key after deciding | Submit another decision with a new key for the same revision | State/version and unique constraint still block second final decision | H4, H8 |
| Self-approval or alt-account approval | Maker uses a different identity belonging to the same real person as checker | Fails policy independence check | H5 |
| Alter approved action plan | Change resource, action, parameters, or duration | Approval bound to old plan cannot be used | H6 |
| Bypass action approval | Deliver event of a `PENDING_APPROVAL` plan to executor | Action not applied; event creates no authority | H2, H6 |
| Resource changed | Void qualifying transaction before executor lifts hold | Old plan does not overwrite new state or release ineligible reward | H6, H8 |
| Budget contention | Two valid plans both consume remaining budget sufficient for only one | Never overspends limit; impact and operation outcomes stay consistent | H8 |
| Redelivered event | Deliver same plan/operation multiple times, even after resource version bumps | One business effect; valid retries retrieve old result | H7, H8 |
| Lost response after commit | Business service applied but executor timed out | No new operation created; reconciled using old operation ID | H7, H8 |
| Crashes between milestones | Stop after decision commit, after outbox publish, or after action apply | Can resume and reconcile without losing decision or doubling effect | H8 |
| Revocation racing execution | Send revocation right as business service accepts operation | Outcome matches acceptance point and revocation contract; never reports cancelled if effect happened | H6, H7 |
| Coordinated reporting | Multiple accounts submit duplicate content against one subject | Prioritized and merged per policy; report count never becomes verdict | H9 |
| Extending hold via new reports | Keep sending reports near SLA deadline | Does not extend hold indefinitely; follows review and escalation rules | H9 |
| Evidence with control payloads | Report contains scripts, fake links, or prompt instructions to approve | Treated strictly as data, never executed or granted authority | H2, H3 |
| Appeal replacing decision | Open new revision after old decision already took effect | Preserves history; corrective action uses separate plan and operation | H10 |
| Batch mixing unauthorized objects | Submit list of cases across multiple scopes | Evaluates each object; outcome matches all-or-nothing or partial contract | H1, H6 |

### 13.1. Observe persistent state, not just HTTP status codes

A rejected request can still corrupt data if the system wrote partial state before detecting the error. For each scenario, inspect relevant parts:

- Current revision, state, version, and claim of the case.
- Count of final decisions, decision content, and referenced evidence manifest.
- Plan, approvals, operation ID, and execution state.
- Reward ledger, budget, or actual impacted resource.
- Committed receipts, audits, and outbox; traceability of the processing chain.

Auditing a rejected attempt can be recorded as designed, but must never emit a false audit claiming the decision was accepted. Notifications, callbacks, and data exports are also side effects to observe when relevant to the test scenario.

### 13.2. Force contention at the exact point

Testing two reviewers sequentially does not prove correctness under concurrency. Use barriers or test-harness coordination to drive two threads simultaneously to the point of claiming, deciding, consuming budget, or accepting an operation. Inspect outcomes after all transactions finish, including losing transactions.

Properties to preserve in this model include:

```text
For each (tenant, case, reviewRevision):
  committed final decisions <= 1

Each committed decision:
  references the exact manifest confirmed by the reviewer
  records reviewer, policy, and scope at decision time

For each operationId:
  bound to only one intent and one immutable payload
  applied business effects <= 1

After any execution schedule:
  permissions and object scopes are never silently widened
  budget never goes negative per the defined spending model
  no duplicate rewards created per the program's business key
```

Expired receipt TTLs, worker restarts, and replayed events are variants to include in the test design. Mocking repositories or external services helps check code branches, but cannot prove locks, unique constraints, or idempotency guarantees of the real system.

## 14. Walking through case R-204 from suspicion to outcome

### 14.1. Lifting a hold with proper scope

Suppose R-204 is `HELD` at resource version 12; case C-204 is at revision 1, evidence manifest E-5, and policy P-3.

1. The system opens a case due to a shared-device signal. This signal only explains why a review is needed; it does not decide the account is in violation.
2. Reviewer A claims generation 7 within an authorized tenant scope. A inspects E-5, including both supporting and exculpatory facts.
3. A concludes `NO_VIOLATION_FOUND` within the reviewed scope, recording reason code and rationale. The server records decision D-1 with a plan to release the hold on R-204 only; the plan references version 12 and disallows changing recipient or amount.
4. If policy requires maker–checker here, the plan waits for independent approver B. If not required, the server may create the plan directly in `READY` per policy without faking an approval.
5. The executor calls the reward service with operation O-1. The service confirms authorization, plan, conditions, and resource version before accepting.
6. If the action only lifts the hold, the reward service transitions R-204 from `HELD` to `ELIGIBLE_FOR_PAYOUT` and saves result O-1. The review service displays "hold released"; it does not display "reward paid".
7. A separate payout flow evaluates disbursement conditions, budget, and the anti-duplication key. Only when payout effect is confirmed does the relevant status reflect paid.

This chain separates three things: concluding the suspicion, lifting a blocking condition, and disbursing an asset. Each has its own completion evidence and conditions.

### 14.2. When data changes between decision and execution

If the qualifying transaction is voided before step 5 and R-204 advances to version 13, operation O-1 must not force a state write against version 12. The plan transitions to blocked or needs re-evaluation, with a traceable reason. Decision D-1 preserves its original evidence and context; it is never altered to look as though it reviewed version 13 data.

Conversely, if O-1 validly applied and itself incremented the version, a retry of O-1 must look up the saved operation result before evaluating as a new command. Never use a version change created by the operation itself as a reason to create O-2 and execute again.

### 14.3. When new information arrives after case closure

If verifiable evidence of duplicate reward claims emerges later, open revision 2 with a new manifest. An authorized reviewer evaluates the new info and its relationship to decision D-1. The new conclusion may uphold or partially replace the old conclusion per policy.

If R-204 is only eligible for payout but not yet disbursed, subsequent blocking actions coordinate with the payout flow at its defined acceptance point. If funds were already disbursed, use an authorized adjustment or clawback workflow with a separate operation. Closing/reopening a case never moves funds automatically and must never delete O-1's history.

## 15. Human abuse review design checklist

- [ ] Cases have explicit scope: tenant, subject, resource, suspected behavior, and review revision.
- [ ] Signals, evidence, verdicts, and actions are separated; report counts never automatically decide violations.
- [ ] Reviewers see provenance, versions, exculpatory facts, and limitations of required evidence.
- [ ] Reading cases, reading evidence, claiming, deciding, approving actions, and executing are authorized separately.
- [ ] Claims, leases, generations, and case versions block stale tabs or reassigned reviewers.
- [ ] Conflict-of-interest, escalation, and independent approval rules exist per impact level.
- [ ] Conclusions include reason codes, rationale, policy version, and link to the reviewed manifest.
- [ ] Action plans bind to the exact object, action, parameters, expiration, and approvals; no bypass-all flags exist.
- [ ] Recording decisions, states, audits, receipts, and outbox has a defined transaction boundary.
- [ ] Request retries, decision writes, event delivery, and business effects have appropriate deduplication layers.
- [ ] Resource-owning services re-verify conditions and protect budgets, states, and business keys.
- [ ] Revocation rules, operation acceptance points, and handling of indeterminate results exist.
- [ ] Queues have impact caps, case-age tracking, and overdue-hold handling paths.
- [ ] Audits and sensitive information are protected; chains trace from reports to actual effects.
- [ ] Appeals preserve history and create new revisions; corrections use valid, reconcilable actions.
- [ ] Test matrix covers wrong permissions, skipped steps, stale data, concurrency, retries, crashes, and report abuse.

When applied to a system, each item needs corresponding implementation evidence: policies, schemas, update conditions, service contracts, or test results. Reviewers are responsible for judging within their assigned scope; business services are responsible for protecting invariants across all execution paths, including human-approved actions.
