# Emergency action review

> This lesson belongs to the **Emergency Actions** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. The focus is verifying whether response actions preserved business rules, object-level authorization, valid states, atomicity, and protection against duplicate execution.

## 1. What must a review answer?

During an incident, the operations team may hold transactions, issue temporary permissions, perform manual operations, or temporarily alter an approval step under an authorized mechanism. These actions directly affect business flows and are often performed under time pressure.

**Emergency action review** is the process of reconciling the approved purpose, authority, and scope against what the system actually did. Results must answer:

1. Was the action justified and executed by the right person on the right objects?
2. Did exceptions stay within permitted bounds?
3. Which business invariants held, which were broken, and what is the evidence?
4. Were there duplicate effects, out-of-scope effects, or undetermined outcomes?
5. Under what conditions can emergency measures be maintained, narrowed, extended, or revoked?
6. Which defects need fixing and who owns tracking them to completion?

A dashboard turning clear of alerts does not prove temporary permissions were revoked or that no funds were sent twice. Similarly, service recovery is only part of the outcome; a review must evaluate business correctness too.

The running example is a refund system. During an incident, emergency authority was used to send a refund while an earlier transaction still had an unknown outcome. The review must verify authority, approvals, reserved funds, idempotency, and effects at the payment provider.

## 2. Distinguish review, approval, and response

| Activity | Primary question | Output |
|---|---|---|
| Action approval | May the proposed change be executed? | Allow or deny decision, with conditions |
| Incident response execution | How do we contain ongoing damage? | Controlled changes and execution evidence |
| Action review | Did what happened match authority, scope, and invariants? | Evidence-backed conclusion, next decision, remediation items |
| Post-incident analysis | Why did system and organization reach this state? | Root causes, lessons, broader improvements |

Reviews can occur before, during, and after execution. For mechanisms allowing immediate action followed by later inspection, define in advance who may use them, maximum impact, and review deadlines.

**Post-execution review cannot turn a past unauthorized action into a validly pre-approved action.** It can establish what occurred, assess consequences, and decide future steps. Never alter history to make it look as though approval existed prior to execution.

Someone authorized to read and evaluate evidence is not automatically authorized to change configuration or transfer money. Review permission and action execution permission must be defined separately.

## 3. Define the unit under review

A review needs a unit specific enough for traceability. Never open a single item called “check incident” and lump every operation into it.

A review case may include:

```text
Review case
  incidentId
  emergencyActionId
  actionRevision
  reviewPeriod
  affectedTenants
  businessActions
  resourceSelector
  temporaryGrants
  expectedEffects
  reviewCriteriaVersion
  reviewers
  evidenceReferences
  findings
  decision
  followUpItems
```

This is a conceptual model for case content, not a mandatory structure of any specific tool.

Distinguish at least four identifiers:

- **Incident ID:** groups activities under the same incident.
- **Emergency action ID and revision:** identifies the specific response policy or control command at one version.
- **Business operation ID:** identifies the business operation to perform, such as one refund.
- **Attempt ID:** identifies each attempt to dispatch or process that operation.

One business operation may have multiple attempts due to retries. Do not infer two refunds solely from two HTTP requests; nor infer only one refund merely because they share a business operation ID. Verify actual effects at the impact boundary.

When review scope changes, record the version and reason explicitly. A report inspecting only `shop-a` must not be presented as a conclusion for all tenants.

## 4. Prepare criteria before inspecting outcomes

If reviewers inspect outcomes first and pick criteria afterward, they can easily rationalize an operation because “the incident was resolved”. Define required invariants and evidence before drawing conclusions.

### 4.1. Authority and object boundaries

- Did the actor hold permission to execute that exact action type at that time?
- Did the permission cover the affected tenant, account, order, or refund?
- If emergency authority was used, by which workflow was it granted and was it valid at usage time?
- Were service identities, impersonation, or identity forwarding used? Were both root actor and acting actor recorded?
- Did any admin path or worker bypass object-level authorization?

Checking current permissions is insufficient to prove past authority. A role may have been revoked or modified after the incident; reconcile against grant history and policies in force at the moment of operation.

### 4.2. State and approvals

- Did state transitions originate from permitted states?
- Did mandatory approvals exist, from the right people, bound to the exact transaction content?
- Did monetary amounts or recipients change after approval?
- Was there self-approval violating maker-checker separation?
- Which exact conditions did emergency authority waive? Were non-waived conditions still checked?

An approval for a 500,000 VND refund does not automatically authorize refunding 1,100,000 VND after data edits. Reviews must link approvals to the exact version or content fingerprint the approver accepted.

### 4.3. Amounts and effect uniqueness

- Did total completed plus reserved obligations exceed the allowed limit?
- Did unknown-outcome operations continue holding their required cap reservation?
- Did retries preserve business identifiers and deduplication keys per contract?
- Did one operation produce multiple unauthorized effects at the provider?
- Were clawbacks or reversals performed as distinct business operations rather than deleting history?

### 4.4. Measure effectiveness and temporary permissions

- At which enforcement points did the measure actually take effect?
- Were there requests in flight before the activation cutoff?
- Were expirations, extensions, and lift conditions respected?
- Could temporary permissions continue being used via existing login sessions, tokens, workers, or stale configs?

Every criterion must pair with a verification method. “Saw no issues” is a remark lacking a clear verification method.

## 5. Gather evidence along the effect chain

### 5.1. From intent to effect

A typical evidence chain:

```mermaid
flowchart LR
    A[Proposal and authority basis] --> B[Valid approval or exception]
    B --> C[Control command and revision]
    C --> D[Decision at business service]
    D --> E[State transition and outbox]
    E --> F[Outbound attempt]
    F --> G[Provider outcome]
    G --> H[Business ledger and reconciliation]
```

Every arrow is a link to verify. A successful control command does not prove every worker applied it. An outbox entry does not prove the command left the system. An HTTP timeout does not prove the provider did not execute it.

### 5.2. Evidence sources to cross-check

| Source | Helps verify | Limitation |
|---|---|---|
| Emergency action record | Purpose, scope, duration, accountable owners | Describes only what was proposed or approved |
| Permission and approval history | Whether actor was authorized and followed workflow | Must match exact version and timestamp |
| Business decision audit | Which checks ran, which data was used | May be missing if execution path skipped audit |
| State and DB transaction history | Committed mutations | Does not by itself prove external effects |
| Outbox, queue, attempt logs | Task creation, claiming, and send attempts | Queue status is not payment outcome |
| Idempotency records | Relationship of key, content, and root operation | Insufficient if outbound paths bypass that ID |
| Provider details | Transaction IDs and external outcomes | May have lag, interim states, or require further reconciliation |
| Business ledger and reconciliation reports | Actual obligations, balances, and discrepancies | Requires understanding entry semantics and posting times |

Never treat a single source as absolute proof for every question. For instance, provider confirmation that a refund succeeded verifies that effect, but does not prove the internal user was authorized to create it.

### 5.3. Attributes to preserve

Evidence should link via tenant ID, object ID, business operation ID, attempt ID, provider reference ID, emergency action ID, and revision.

Record occurrence time, ingestion time, and timestamp source when needed. Machines can suffer clock skew; never sort entire histories solely by a single timestamp column and assume strict causal order. Also use revisions, event sequences, commit ordering, or system-enforced referential relationships.

Evidence snapshots must record capture time, queries or filters used, scope, and data source. When using hashes to detect file tampering, remember hashes only help check whether a file changed after capture; they do not prove the original source data was complete or accurate.

Do not place tokens, secret keys, or unnecessary payment data into review records. Reviewers need appropriate access rights and traceability, not all system secrets.

## 6. Reconstruct timeline and separate facts from inferences

A useful timeline covers intent, decisions, and outcomes:

| Point | Recorded event | What is proven | What is NOT yet proven |
|---|---|---|---|
| T0 | Proposed enabling refund hold | Proposal with specific scope existed | Policy took effect |
| T1 | Policy revision 12 committed | Control plane persisted change | Every enforcement point applied it |
| T2 | Worker confirmed revision 12 | That worker loaded the version | No prior authorized dispatches remain |
| T3 | Attempt A accepted by provider | One dispatch produced an external effect | Internal actor and approvals were valid |
| T4 | Emergency permission revoked | System recorded revocation command | All sessions and enforcement points stopped accepting old permission |

In reports, separate explicitly:

- **Facts:** citable data, e.g., “provider recorded refund `P-319` succeeded”.
- **Inferences:** explanations drawn from facts, e.g., “attempt A most likely produced `P-319`”.
- **Gaps:** missing links or unconfirmed points, e.g., “no deterministic mapping yet between attempt B and provider ID”.

Do not use “certain” for a link based solely on matching amounts and nearby timestamps. Two valid items can have the same amount; a duplicate can also be spaced far apart due to retries.

Reviews must also check whether evidence was lost, altered, or logged on only part of the execution paths. Absence of a log for an action is insufficient to conclude the action never happened.

## 7. Check business invariants via a refund example

Suppose a payment has a **valid refundable limit** of 2,000,000 VND. This is the business's authoritative cap after relevant adjustments; never trust an amount sent by the client.

Definitions:

```text
settledRefunds  = Sum of refunds recorded as succeeded
reservedRefunds = Sum of cap held for unresolved refunds
refundableLimit = Valid refundable limit of the payment

Invariant:
settledRefunds + reservedRefunds <= refundableLimit
```

`reservedRefunds` includes already-dispatched items whose outcome is unknown when the system lacks safe grounds to release the reservation. When an item moves from reserved to succeeded, decrement reserved and increment settled within one consistent change; never count it twice.

### 7.1. Sequence requiring review

| Step | Settled | Reserved | Available | Observation |
|---|---:|---:|---:|---|
| R1 succeeded | 500,000 | 0 | 1,500,000 | Valid |
| R2 sent 600,000 but timed out | 500,000 | 600,000 | 900,000 | Must not be treated as definite failure |
| R3 emergency refund extra 1,100,000 | 1,600,000 | 600,000 | -200,000 | Exceeds limit even while R2 is unknown |
| R2 confirmed succeeded | 2,200,000 | 0 | -200,000 | Over-limit refund effect confirmed |

R3's bug might be that the emergency branch inspected only `settledRefunds`, ignoring `reservedRefunds`. While R2 remained reserved, the maximum additional amount that could be authorized was only 900,000 VND.

The review need not wait for R2 to succeed to detect the authorization defect. The moment R3 was permitted, total obligation exceeded the limit. R2's later outcome confirms the added real-world consequence.

### 7.2. Evidence to collect

- Limit version and balance at R3's authorization timestamp.
- R2's state, reserved amount, and grounds if the system ever released that reservation.
- R3's ID, actor, emergency grant, and approval content.
- Actual check conditions executed in R3's processing branch.
- Which effects provider IDs confirm for R1, R2, and R3.
- Ledger entry history and subsequent adjustments.

A current balance query might already reflect clawbacks or error corrections. Therefore, reviews must reconstruct state at authorization time rather than looking only at final state.

When reading double-entry ledgers, do not count every debit/credit row as a refund. Understand which rows together represent one effect, which are reservations, and which are reversals or adjustments. Naively summing all rows can create false duplicate conclusions or miss obligations.

## 8. Review idempotency, retries, and unknown outcomes

### 8.1. Verify end-to-end identifiers

A proper retry chain preserves the relationship:

```text
Tenant + action type + idempotency key per contract
  -> request content fingerprint
  -> business operation ID
  -> attempts
  -> external effect references
```

Reviews must look for:

- Were same keys with differing business content detected?
- Were keys bound to the right tenant and context?
- Did workers or manual operations generate a new business operation ID to retry an old task?
- Did the provider receive the same deduplication ID across retries?
- Did deduplication retention cover the actual retry window?
- Did anyone replay an old result without remaining authorized to view the object?

Adding an `emergency-` prefix or swapping keys on retry can break deduplication. Emergency permission is no basis for creating a new effect for an unresolved operation.

### 8.2. Classify instead of guessing outcomes

| Operation category | How to review | Appropriate handling |
|---|---|---|
| Not yet authorized to send | Cross-check hold decisions and task status | Resume only after current conditions are met |
| Authorized but no attempt seen | Check outbox, claims, and dispatcher trails | Do not conclude an effect occurred solely from internal state |
| Dispatched, outcome unknown | Reconcile attempts and query provider | Maintain obligation controls; reconcile before sending new |
| Confirmed succeeded | Link effect to exact operation and update ledger | Do not re-execute on duplicate requests |
| Multiple effects for one obligation | Verify each external ID and business rule | Record violation; handle via separate clawback business process |

Multiple attempts are not necessarily a bug. Multiple independent refunds on one order are not necessarily a bug either if totals and workflows remain valid. Conclusions must rest on business obligations and actual effects.

If the provider lacks idempotency or reliable status queries, mark the evidence limitation clearly. An internal unique constraint alone cannot guarantee only one external effect.

## 9. Review activation, revocation, and races

### 9.1. Ask for exact effective milestones

There are at least three distinct milestones:

1. Control command committed.
2. Relevant authorization points applied the new policy.
3. Previously authorized operations completed or entered dedicated handling.

Reviews must determine what the system promised at each milestone and whether it kept that promise. Never label every outcome received after activation as “bypassed hold”: an outcome may come from a dispatch authorized before the cutoff.

Conversely, if a worker used a stale cache to authorize a new dispatch after the system committed to halting authorization, that may be a policy enforcement bug. Inspect the revision used at the decision point, not solely the callback timestamp.

### 9.2. Temporary grants and live tokens

A row `grant.revoked=true` does not prove permission lost effect everywhere. Inspect authorization enforcement at execution points:

- Are live tokens checked for revocation or appropriately time-bounded?
- Do workers cache an old permission decision across long-running jobs?
- Do admin APIs share the same revocation mechanism as business APIs?
- Can services receive delayed old revisions and accidentally re-enable permissions?

Distinguish expiration of **permission to act** from expiration of a **hold measure**. Permission to act should not remain effective past its granted duration; a hold may be designed to remain held when the review deadline arrives. Reviews must evaluate against each type's specific contract rather than applying one assumption everywhere.

Revoking permission does not undo already-executed transactions. Those two must be reviewed and handled separately.

## 10. Reviewers and independence of decisions

The executor is an important information source, but should not be the sole person confirming that their own high-impact action was valid.

One division of responsibilities:

| Role | Responsibility |
|---|---|
| Executor | Provide timeline, action basis, and open questions |
| Business reviewer | Check invariants, states, permissions, and object impact |
| System owner | Verify transaction, retry, policy, and enforcement mechanisms |
| Decision authority | Approve next actions within granted authority |
| Remediation owner | Execute fixes and provide completion evidence |

One person may hold multiple roles in small teams if policy permits, yet conflicts must be explicit. For money transfers or major permission expansions, apply independent verification commensurate with impact.

Never turn review into an “approve all” button. When an approver must confirm bulk objects, they must know the object set, selection criteria, total impact by currency, and unresolved exceptions.

## 11. Evidence-based conclusions, separate from operational decisions

### 11.1. Three assessment outcomes

This model can be used:

| Outcome | Meaning |
|---|---|
| `PASS` | Sufficient evidence for in-scope criteria and no violations detected under the stated verification method |
| `FAIL` | At least one confirmed violation within review scope |
| `INCONCLUSIVE` | Insufficient evidence to decide required criteria |

`PASS` is bounded: it is not an absolute guarantee for the entire system. It must state scope, time window, criteria, and verification method.

Never flip `INCONCLUSIVE` to `PASS` merely because time ran out or alerts cleared. If one violation is confirmed while other items remain unclear, record `FAIL` for known parts while explicitly listing unresolved questions.

Illustrative algorithm:

```text
facts = collectAndLinkEvidence(reviewScope)
findings = evaluateDefinedCriteria(facts)

if findings contains confirmedViolation:
    assessment = FAIL
else if requiredEvidenceIsMissing(findings):
    assessment = INCONCLUSIVE
else:
    assessment = PASS

record(
    assessment,
    checkedScope,
    confirmedFindings,
    evidenceGaps,
    criteriaVersion
)
```

This pseudocode classifies the review outcome; it does not by itself authorize lifting response measures or resuming money transfers.

### 11.2. Operational decisions are a separate output

The same assessment outcome can yield different decisions depending on impact and evidence level:

- Maintain the current measure for the approved duration.
- Narrow or expand scope through a separately authorized command.
- Revoke temporary permissions or stop an execution path lacking enforced controls.
- Extend with a reason, new deadline, and accountable owner.
- Reconcile additional unknown outcomes.
- Lift measures in stages after reopen conditions are met.

A `PASS` on actor authorization does not mean lifting a hold while a calculation bug remains. A historical `FAIL` also does not mean keeping every tenant locked forever; another control scope can be applied if evaluated and authorized.

If critical evidence is missing for damage-increasing actions, choose appropriate ongoing controls rather than treating missing information as permission. That decision must specify which actions remain held, what conditions must be added, and who may re-evaluate.

### 11.3. Do not erase historical violations with a re-test

After fixing a bug, new tests can confirm the mechanism is now correct. That does not change the conclusion that R3 once exceeded the cap.

Store separately:

```text
Historical assessment: FAIL
Confirmed finding: R3 exceeded available refundable balance
Remediation status: VERIFIED
Current release decision: APPROVED_WITH_LIMITS
```

These labels merely illustrate separating information. The core point is that fixing bugs and closing remediation must not erase the trace of what occurred.

## 12. Review case lifecycle and closure conditions

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> UNDER_REVIEW: Claim ownership and define scope
    UNDER_REVIEW --> EVIDENCE_PENDING: Missing required evidence
    EVIDENCE_PENDING --> UNDER_REVIEW: Evidence added
    UNDER_REVIEW --> DECIDED: Record conclusion and decision
    DECIDED --> FOLLOW_UP: Remediation or reconciliation items exist
    FOLLOW_UP --> CLOSED: Closure conditions met
    DECIDED --> CLOSED: No mandatory items remain
    CLOSED --> UNDER_REVIEW: New evidence requires reopening
```

A `CLOSED` case state does not mean all emergency policies have been lifted. A phase's case may close once ownership of sustaining measures has cleanly handed off to a follow-up case. If mandatory items remain, attach links and owners rather than writing “follow up later”.

Closure conditions must match scope. Example:

1. All findings have conclusions, or unknown parts are accepted by appropriate authority with ongoing controls defined.
2. Unknown-outcome items have been reconciled, or are managed under a dedicated workflow with an owner and appropriate limits.
3. Temporary permissions no longer needed have been revoked and revocation verified at relevant enforcement points.
4. Decisions on remaining active measures include expiration, re-evaluation conditions, and owners.
5. Needed fixes have evidence, or are formally handed off with due dates and compensating controls.
6. Evidence records and decisions are stored under the system's access, retention, and tamper-protection policies.

If late callbacks or new transactions alter conclusions, reopen via a versioned update. Preserve the old conclusion along with its timestamp and facts known then; add an explanation of why the conclusion was revised.

## 13. Template for recording an actionable finding

A good finding describes the rule, facts, impact, and remediation direction:

```text
Finding ID: F-204-03
Review scope: shop-a, REFUND_EXECUTE, emergency action EA-204 revision 4

Expected invariant:
  Settled refunds + reserved refunds must not exceed refundable limit.

Observed behavior:
  R2 retained a 600,000 VND reservation after provider timeout.
  R3 was authorized for 1,100,000 VND while available balance was 900,000 VND.

Evidence:
  References to the authorization decision, reservation history,
  approval content, operation records and provider confirmations.

Conclusion:
  Confirmed violation of refundable balance invariant.
  Authorization overage: 200,000 VND.

Cause supported by current evidence:
  Emergency branch omitted unresolved reservations from the balance check.

Containment:
  Stop new execution through that branch; keep reconciliation available.

Remediation:
  Use the same balance and concurrency controls as the normal path.
  Verify retry identity and reservation-to-settlement transition.

Owner / due date / verification evidence:
  Explicitly assigned in the tracking system.
```

“Code has issues” or “need better security” is insufficient for another team to implement and verify fixes.

Severity should reflect impact, scope, continued exploitability, and detectability. If total damage is not yet known, state the confirmed portion and the portion under investigation separately; never present an estimate as reconciled figures.

## 14. Review scenarios prone to abuse

### 14.1. Rationalizing via emergency reason

An actor writes “to handle incident” without holding permission for the tenant or having an approved exception.

How to review: cross-check active policies, grant history, target objects, and actual actions. An incident reason is explanatory data, not a certificate of authority.

### 14.2. Cherry-picking favorable evidence

A report includes only requests that returned success, omitting timed-out attempts or manual tools used.

How to review: identify the object set from multiple sources and reconcile discrepancies. For criteria needing whole-set assurance, never use a few convenient samples to conclude all operations were valid.

### 14.3. Masking past state with current changes

After the incident, an actor is granted a role or an approval is added to a transaction.

How to review: retrieve permission and approval versions as of authorization time. Retroactive additions must be recorded as retroactive, never altering timestamps to plug gaps.

### 14.4. Lifting a hold so backlogs auto-run

Operators treat cleared alerts as sufficient, while queues still hold requests generated by bugs or abuse.

How to review: re-check authority, state, approvals, amounts, and current policy before letting each batch resume. Lifting a measure does not make old task payloads valid.

### 14.5. Changing identifiers to bypass deduplication

An unknown-outcome item is resent using a new operation ID or new provider key.

How to review: correlate by root business obligation, attempt history, and external effects. Never search for duplicates solely within the newly created key.

### 14.6. Assuming expiration means full revocation

A grant expired in the database yet tokens or services still accept it.

How to review: verify decisions at enforcement points and propagation mechanisms. Perform controlled checks confirming a new request can no longer use that grant; never attempt a real money transfer merely to prove revocation.

## 15. Test scenarios for the review mechanism

The table below lists suggested scenarios when building the system, not a report of tests run in this document.

| Scenario | What to verify |
|---|---|
| Two tenants in one incident | Evidence and conclusions do not mix permissions or data across tenants |
| Actor's role revoked after action | Review uses permission history for the past and current permissions for next actions |
| Approval added after funds sent | Not treated as prior approval; exact sequence recorded |
| Amount modified after approval | Detects that approval is no longer bound to exact content |
| Two attempts, one provider effect | Does not falsely report duplicate based solely on attempt count |
| One operation with two unauthorized effects | Detected via external references and reconciliation |
| R2 times out, R3 runs under emergency grant | Keeps R2 in obligations and detects exceeding available balance |
| Success callback arrives after closing review | Reopens or updates case under a new version |
| Audit missing on one admin path | Does not conclude action never happened; records missing evidence and checks other sources |
| Policy committed, worker still on old revision | Distinguishes commit milestone from actual authorization-halt milestone |
| Confirmed violation plus missing other evidence | Preserves confirmed violation finding and separates unknown items |
| Bug fixed and current test passes | Does not erase historical finding |
| Reviewer proposes expanding own permissions | Checks conflicts, decision authority, and independent approval per policy |
| Revocation logged while token remains live | Verifies actual execution permission, not merely config flags |
| Review checked only a small sample | States methodology and limits clearly; does not extrapolate to whole set |

For concurrency scenarios, test intentional execution orderings: pause a worker after reading permission, revoke permission, then let the worker resume; or activate a hold while the dispatcher is authorizing. Purely sequential tests do not prove behavior across that gap.

Reproduction should use test environments and simulated providers or suitable sandboxes. Production analysis prioritizes evidence reconciliation and controlled queries; never create new monetary effects merely to demonstrate a suspected flaw.

## 16. Measuring review quality by meaningful outcomes

Useful metrics:

- Overdue review cases by impact level.
- Temporary grants still effective past their approved duration.
- Operations still having unknown outcomes and total related obligations, split by currency.
- Findings lacking linkage from internal decisions to external effects.
- Remediation turnaround time and recurrence rate of bugs with the same root cause.
- Cases reopened due to new evidence or overly broad initial conclusions.

Do not use a high `PASS` rate or short closure time as the sole goal. Those targets can push reviewers to skip unclear cases or quietly narrow scope.

When aggregating money, never sum different currencies into one total without an appropriate conversion rule. When counting operations, distinguish operations, attempts, and effects to avoid miscounting impact.

## 17. Self-assessment questions

1. For an operation using emergency permission, can you prove the actor was authorized for the exact object at the exact time?
2. Which evidence links approval to business decision, attempts, and final effect?
3. How does the system reserve limits for unknown-outcome items, and can a review reconstruct historical balances?
4. If logs from one execution path are missing, which conclusions can still be drawn and which must remain undetermined?
5. Is permission revocation or measure lifting verified at enforcement points or merely recorded in configuration?
6. After fixing a defect, does the case preserve the historical finding, fix verification evidence, and reopening decision as three separate items?

A review achieves its objective when every conclusion binds to evidence within a clear scope, every gap is managed, and every subsequent decision continues passing through required business controls.
