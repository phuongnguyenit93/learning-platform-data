# Business Impact Scoring

## 1. An Impact Score Must Explain the Consequence

Two bugs in the same payment endpoint can have vastly different consequences. One merely displays the wrong status; another creates extra refund commands; a third lets an actor change who holds approval authority across an entire organization.

If you score solely by feature name, technical complexity, or a gut feeling that "it involves money so it's critical," the team will struggle to prioritize consistently.

**Business impact scoring** is the evaluation of the severity of consequences to operations and business assets if a threat scenario succeeds, using a predefined scale.

A score should be accompanied by:

- The specific scenario and violated invariant.
- Affected assets, principals, and scope.
- Duration over which the impact can continue.
- Limiting or amplifying conditions.
- Evidence and unknowns.
- Scale version and accountable validator.

In the **Threat Modeling** chapter, the goal is to turn "this bug looks serious" into an assessment that can be inspected, debated, and updated.

This lesson uses a hypothetical internal rubric for illustration. Its monetary thresholds, durations, and score labels are neither universal standards nor commitments regarding losses in a real system.

## 2. Separating Impact, Likelihood, and Priority

| Concept | Question | Example |
| --- | --- | --- |
| **Impact** | If the scenario succeeds, what is the consequence and how large is it? | Can refund beyond total allowed amount across a group of transactions. |
| **Likelihood** | Under current conditions, how probable is the scenario to occur? | Does the caller need a rare internal account or a common customer account? |
| **Exploitability** | Which privileges, inputs, and coordination are required? | Two concurrent requests both bypassing quota checks. |
| **Confidence** | How much evidence supports the assessment? | Reproduced in integration environment, but external limits not yet verified. |
| **Priority** | When and how must the team act? | Block the abuse path immediately, then fix and add regression tests. |

A hard-to-execute scenario can still have huge impact if it succeeds. An easy-to-execute scenario may cause small individual damage yet repeat frequently.

Do not lower an impact score simply because there is no evidence of active exploitation. "Not seen exploited" can also stem from missing logs or looking for the wrong signals.

Conversely, stating only the worst imaginable consequence without supporting paths and conditions is not a good assessment either.

### 2.1. Three Statements to Write Separately

```text
Impact:
  A successful scenario creates at most N additional refund effects
  within the assumed scope and window.

Likelihood:
  The actor needs refund-request privilege and concurrent submission;
  this condition is/is not achievable in the current system.

Priority:
  Based on impact, likelihood, signs of active abuse,
  and the organization's remediation policy.
```

Separating these three statements avoids turning a scoring exercise into an overreaching claim.

## 3. The Unit of Assessment Is a Bounded Scenario

Do not score "refund API" or "payment microservice" generically. Score an action sequence tied to assets and invariants.

Example:

> A user authorized to request refunds submits multiple commands for the same transaction. The system checks only that each command does not exceed the captured amount, without atomically reserving refund budget. Multiple commands are accepted, causing total succeeded refunds to exceed the allowed amount.

Causal chain:

```mermaid
flowchart LR
    A[Check each request individually] --> B[Multiple commands accepted together]
    B --> C[Total refunded exceeds allowed limit]
    C --> D[Funds paid out beyond valid entitlement]
    C --> E[Reconciliation and customer handling]
```

### 3.1. Scenario Input Card

| Field | Content to Define |
| --- | --- |
| Actor | Who can initiate the action and with what initial privileges? |
| Asset | Money, inventory, benefits, approval rights, data, or processing capacity. |
| Path | Sequence of requests, events, or interleavings causing violation. |
| Invariant | What must hold yet is broken? |
| Scope | One object, one tenant, multiple tenants, or system-wide authority source? |
| Consequence unit | Excess payout, exposed records, downtime, unauthorized decisions. |
| Window | Over what period do effects accumulate and why do they stop? |
| Practical limits | Caps, eligible object count, throughput, effect-blocking mechanisms. |
| Recoverability | What can be stopped, reversed, and what residual consequence remains? |
| Evidence | Code, data, tests, configuration, or confirmed facts. |

A scenario can have multiple consequences. Distinguish those consequences before aggregating under the rubric.

### 3.2. Compared Against Which Valid Baseline?

Impact must be measured relative to a baseline.

If a customer is allowed one 900,000 VND refund and the system executes three, total payout is 2,700,000 VND, while the excess refund is:

```text
2,700,000 - 900,000 = 1,800,000 VND
```

If the valid refund already occurred earlier and three new commands are all invalid duplicates, the excess payout differs. The scorecard must state the baseline so readers do not misunderstand.

## 4. Choosing Meaningful Impact Dimensions

A small, consistently applied rubric is usually more useful than a long list lacking clear distinguishing criteria.

In this example, four dimensions are used:

1. **F — Financial and resource cost:** money paid out beyond valid entitlement, increased service cost, lost goods, or suitably quantifiable handling effort.
2. **O — Operations and availability:** disruption, slowdown of critical flows, backlog, and ability to continue serving.
3. **D — Data:** exposure, loss, or corruption of business-impacting data.
4. **A — Authority and decision integrity:** bypassing approvals, misgranting privileges, altering authoritative sources, or losing trust in decisions.

Customer impact, fairness, and committed obligations must be described on the scorecard. They may manifest across several of the dimensions above; organizations can add custom dimensions when needed.

Do not force every consequence into money without basis. For instance, sensitive data that has been copied does not become "minor" just because lost revenue has not been estimated.

## 5. Illustrative 0-to-4 Rubric

### 5.1. General Meaning

| Score | Illustrative Level | Meaning |
| --- | --- | --- |
| 0 | No confirmed impact in this dimension | Sufficient basis for the finding, or the dimension does not apply. |
| 1 | Minor | Narrow scope, low consequence under organizational thresholds, relatively simple recovery. |
| 2 | Significant but bounded | One business group clearly affected, with bounds and a recovery path. |
| 3 | Major | Material damage or disruption, broad scope, or critical decision broken. |
| 4 | Severe / Systemic | Exceeds highest threshold, breaks critical authority source, or causes broad irreversible consequences. |

**Unknown must not default to 0.** If data is lacking, record a score range, assumptions, and items to verify.

### 5.2. Financial Anchors for a Hypothetical Organization

Suppose the team agreed to score F based on loss/cost within the evaluation scope:

| F | Illustrative Monetary Range |
| --- | --- |
| 0 | No loss/increased cost identified in this dimension. |
| 1 | Greater than 0 and less than 5 million VND. |
| 2 | From 5 million to under 50 million VND. |
| 3 | From 50 million to under 500 million VND. |
| 4 | 500 million VND or more. |

These anchors apply only to the hypothetical organization and defined cost types. Another enterprise may require completely different thresholds.

Record:

- Whether scoring initial excess payout or net loss after recovery.
- Which handling and reimbursement costs are included.
- Currency and conversion rules if applicable.
- Impact window and limits used.

Do not mix net loss assuming recovery with initial excess payout without explanation.

### 5.3. Anchors for the Remaining Dimensions

| Score | O — Operations | D — Data | A — Authority/Decision |
| --- | --- | --- | --- |
| 0 | No identified change in service capability. | No out-of-policy data change or exposure. | No broken privilege or decision condition. |
| 1 | Minor slowdown or disruption in auxiliary feature, narrow scope. | Corruption/exposure of limited, low-sensitivity data, easy to handle. | Deviation in minor decision, clearly bounded and easy to fix. |
| 2 | Significant disruption for one group; viable workaround exists. | Bounded business data affected, requiring recovery/reconciliation. | Limited improper benefit grant or skipped check in a narrow flow. |
| 3 | Critical flow halted or severely degraded for a large tenant/group. | Sensitive data or critical records exposed/corrupted across a broad domain slice. | Bypassing financial approval, admin action, or key decision across significant scope. |
| 4 | Broad/prolonged disruption of core services, hard to work around. | Widespread sensitive data exposure, critical data loss, or hard-to-reverse impact. | Compromise of critical privilege/approval source or systemic limit bypass. |

These are qualitative anchors. Before formal adoption, an organization must calibrate "narrow scope," "large group," "critical," and "prolonged" with its own data.

Do not force a brief disruption affecting all operations into a low score solely because its duration was short. Duration, scope, and criticality must be weighed together.

Likewise, do not assume every cross-tenant access earns the same score. You need to know what data, how much can be read/edited, whether it extends to privilege sources, and how reversible the impact is.

## 6. Aggregating Scores Without Masking Severe Consequences

Retain the detailed vector:

```text
ImpactVector = (F, O, D, A)
```

With the illustrative rubric, the aggregate score is:

```text
I = max(F, O, D, A)
```

This is a governance rule chosen to avoid diluting a severe dimension. It is not a universal natural measurement formula for every organization.

Example:

```text
F = 1, O = 1, D = 4, A = 2
I = 4
```

Averaging can hide that sensitive data was widely exposed. Keeping the vector lets decision-makers see where the impact originates.

### 6.1. Do Not Treat Ordinal Scales Like Money or Probabilities

A score of 4 does not mean double the consequence of a score of 2. Intervals between levels are not guaranteed to be equal either.

An organization may use weights or another aggregation rule, provided it explains:

- What decision each weight reflects.
- Whether one high dimension may be offset by low dimensions.
- Which cases require special escalation.
- How consistency across scorers is checked.

Never call the product of two ordinal scores "expected monetary loss." Estimating expected loss requires different models and data, including properly defined probabilities.

### 6.2. Escalation Rules for Dedicated Review

Some situations should be escalated to authorized decision-makers even when estimated money is still low, such as:

- Loss of control over privilege or approval sources.
- Decision ledgers used for reconciliation can no longer be trusted.
- Data has left boundaries where it can be recalled.
- A bug may expand across multiple tenants, with boundaries not yet verified.

This is a rule for handling uncertainty and accountability. It does not permit filling in 4 for every dimension without justification.

## 7. Gathering Evidence Before Quantifying

Evidence must connect the abuse path to actual or well-founded consequences.

| Question | Useful Evidence | Inference to Avoid |
| --- | --- | --- |
| Can the effect be triggered? | Integration test results, operation records, and related state. | API returned 200 so money definitely went out. |
| How many times can it repeat? | Atomically enforced limits, business locks, and proper tests. | Reproduced three times so max is three times. |
| How many objects are affected? | Querying authorized scope, eligible data, tenant relations. | One ID was buggy so all accounts are affected. |
| After how long does it stop? | Testing blocking mechanisms, intervention time, and propagation paths. | Alert fires after five minutes so impact stops in five minutes. |
| Is it recoverable? | Payment/goods status and verified recovery procedures. | Cancel endpoint exists so every completed effect can be undone. |
| Are external costs bounded? | Budgets/caps properly scoped across all effect paths. | Rate limit exists so total cost must be small. |

### 7.1. Distinguishing Enforced Limits from Operational Assumptions

An **enforced limit** can directly halt effects, such as a finite budget reserved atomically.

An **operational assumption** might be that the on-call team disables the feature within three hours of detection.

Both may inform the assessment, yet they require different confidence ratings. Human response time must not be presented as a proven technical constraint.

### 7.2. Turning Missing Evidence into Assigned Questions

Instead of writing "unknown," be concrete:

```text
Unverified whether partner-level cap applies uniformly
to API, batch, and support tools.

Action required:
  verify cap scope and update paths.

Confirming owner:
  integration team / flow owner.

Impact on assessment:
  if no shared limit exists, raise upper bound on excess payout.
```

Do not expand data access privileges unnecessarily just to get a neat number. You can use aggregated metrics or appropriate simulations while documenting evidence limitations.

## 8. Quantification Example: Duplicate Refunds

### 8.1. Scope and Baseline

Consider a staff member authorized to request refunds for a set of transactions belonging to one unit. This privilege does not permit total refunds to exceed the accepted amount.

Explicitly separated assumptions:

- Each transaction in the example has one valid refund of 900,000 VND.
- The bug allows creating two additional 900,000 VND refunds after the valid one.
- 600 transactions belong to the eligible set within the actor's scope.
- Within the three-hour window under consideration, the processing path allows affecting at most 60 distinct transactions.
- The limit of two excess payouts per transaction has a separate enforcement basis in the illustrative model.
- Recovery or added handling costs are not yet included.

If in reality only two excess payouts were successfully tested, that is not yet proof of a final cap. In that case, replace the corresponding assumption with a range or an undetermined upper bound.

### 8.2. Computing Excess Payout

```text
Excess payout per transaction
    = 2 × 900,000
    = 1,800,000 VND

Affected transactions in window
    = min(600, 60)
    = 60

Initial excess payout
    = 60 × 1,800,000
    = 108,000,000 VND
```

Under the hypothetical financial anchor, F = 3.

This is a conditional consequence estimate. It does not claim the actor will definitely attack all 60 transactions, nor is it a probability estimate.

### 8.3. Applying Limits in the Right Place

Suppose after valid refunds, only a non-replenishable budget of 50 million VND remains usable by this flow. If that budget is truly enforced atomically and all invalid payouts must go through it:

```text
Max excess refunds by budget
    = floor(50,000,000 / 900,000)
    = 55

Max excess payout by budget
    = 55 × 900,000
    = 49,500,000 VND
```

Then the budget-based bound is lower than the 108 million bound. With remaining assumptions unchanged, F drops to 2.

However, do not apply this cap if:

- It is a per-request, per-credential, or per-instance limit.
- It is checked and written in two steps that can race.
- Batch/internal tools do not share the same budget.
- The budget auto-replenishes within the window unaccounted for.
- Actual payouts occur outside the counter's scope.

A lower score is justified only when the limiting mechanism genuinely caps the consequence.

### 8.4. Do Not Stop at Money

Suppose the business team further confirms:

- A group of transactions requires reconciliation and handling, yet an alternate operational path exists: O = 2.
- The scenario creates no read/write paths on data beyond the described effect records: D = 0 within this assessment scope.
- A critical financial decision limit was broken: A = 3.

Without the verified 50-million budget limit:

```text
(F, O, D, A) = (3, 2, 0, 3)
I = 3
```

Even when F drops to 2 thanks to the budget cap, I can still be 3 because of A. That is why dimensions are kept separate.

## 9. Impact Window, Blast Radius, and Recovery

### 9.1. Window Must Tie to Effective Stop Time

The impact window may depend on:

```text
detection
    → triage
    → blocking decision
    → blocking deployment
    → in-flight/queued tasks actually stop producing effects
```

An alert does not automatically stop queues, workers, or commands already accepted by partners.

In the 108-million example, the three-hour window is a key assumption. If there is no basis for stopping after three hours, a longer window must be considered.

As another illustration, if 20 transactions/hour can still be affected over 24 hours, with 600 eligible transactions and no shared budget cap:

```text
Affected transactions = min(600, 20 × 24) = 480
Excess payout = 480 × 1,800,000 = 864,000,000 VND
```

F is then 4 under the hypothetical rubric. The change comes from the window assumption, not from likelihood.

### 9.2. Blast Radius Must Have Concrete Expansion Paths

Blast radius can grow if:

- The actor swaps IDs to act on out-of-scope objects.
- A service uses broad privileges on behalf of callers without checking scope.
- The same vulnerability exists in batch or support tools.
- One account holds privileges across multiple units/tenants.
- Wrong outcomes trigger additional downstream effects.

Each expansion step needs evidence or a recorded assumption. Never multiply tenant count, user count, and transaction count independently if those sets overlap or the caller cannot access all of them.

### 9.3. Recovery Does Not Erase All Consequences

Distinguish:

- Initial impact.
- Recoverable portion and time to recover.
- Incurred handling/disruption costs.
- Irreversible residual consequences.

Revoking credentials stops new actions but does not recall copied data. Database rollback does not undo committed external transactions. Compensating refunds can also take time and create operational work.

You may present both initial excess payout and substantiated net loss; never use an optimistic recovery forecast to obscure initial impact scale.

### 9.4. Avoiding Double Counting

If 108 million is already the excess payout, do not add those exact same payouts again under another label like "payment loss."

Reconciliation staffing cost may be a separate item, though it requires its own methodology and data. Delayed revenue recognition is not automatically permanent lost revenue. Do not sum every cited consequence into one monetary figure without reconciling units and relationships.

## 10. Comparing Different Logic Scenarios

The following table uses the same rubric and separate illustrative assumptions per row:

| Scenario | F | O | D | A | I | Primary Rationale |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Duplicate refunds within window causing 108M excess payout as in example | 3 | 2 | 0 | 3 | 3 | Large excess payout and broken financial decision limit. |
| Bypassing approval on a 2M transaction, single-unit scope | 1 | 1 | 0 | 3 | 3 | Small amount, yet a critical approval step was bypassed. |
| Heavy report export blocking pool shared with period-close tasks for four hours | 1 | 3 | 0 | 2 | 3 | Critical-flow disruption dominates, despite low resource cost. |

The O/A scores in these examples depend on criticality confirmed by the organization. Do not assume all reports or all approval steps carry equal criticality.

Identical aggregate scores do not imply identical mitigations:

- Duplicate refunds require budget reservation, state machines, and idempotency.
- Approval bypass requires state transition guards and binding decisions to content.
- Resource exhaustion requires admission control, quotas, runtime caps, and capacity isolation.

The scorecard must preserve the causal chain so the team picks the right controls.

## 11. Using Impact to Inform Priority, Not Replace Risk Decisions

After determining I, evaluate likelihood and current posture in separate fields.

Examples of information affecting priority:

- Whether the scenario is actively being abused.
- Whether the actor needs common or special privileges.
- Whether the effect path is still open in production.
- Whether a temporary block can hold the invariant.
- Whether upcoming changes will add objects or onboard more tenants.
- Whether delay makes the impact harder to reverse.

An organization may adopt internal rules such as:

| Situation | Illustrative Handling Direction |
| --- | --- |
| High impact with signs of ongoing consequences | Prioritize stopping effects, preserving evidence, and executing appropriate recovery. |
| High impact with many unverified conditions | Prioritize critical verification highly while considering exposure reduction. |
| Bounded impact yet easily repeatable at large scale | Verify accumulation rate and thresholds; do not look at only a single execution. |
| Low impact, rare preconditions, proven limits | Schedule according to remediation policy and opportunity cost. |

This table does not prescribe universal SLAs for all organizations. Business owners must clearly understand assumptions, residual risk, and re-evaluation triggers.

### 11.1. Avoid Multiplying Two Scores and Forgetting the Substance

An ordinal matrix or calculation can help order a work queue. It does not replace the scenario card.

Two scenarios with the same numerical outcome can differ completely in reversibility and containment needs. An active data exposure must not be treated like a display glitch merely because a priority calculation yielded the same number.

### 11.2. Do Not Use Confidence to Downplay Consequences

If it is unclear whether cross-tenant actions are possible, the right approach is to record a range and verify object-level authorization.

Multiplying I by a "50% confidence" factor can push a severe consequence to the bottom of the list. Low confidence is a reason to clarify or apply appropriate containment, not proof of low consequence.

## 12. Handling Uncertainty with Ranges and Conditional Cases

### 12.1. Recording Ranges Instead of Picking Arbitrary Numbers

Example:

```text
Current F: 2–4.

Lower bound:
  finite shared budget exists and genuinely blocks all effect paths.

Upper bound:
  no shared cap; flow can continue over a longer window.

Information to verify:
  budget scope, update mechanism, and effective stop time.
```

An overly wide range signals a critical unconfirmed assumption. It helps prioritize evidence collection.

### 12.2. Splitting Assessments by Condition

For the refund example, two cases can be stored:

- **Three-hour window case:** I = 3 under the stated assumptions.
- **Unstopped for 24 hours, no shared budget case:** F = 4 and I is at least 4 under the rubric.

Do not average the two cases into "3.5" and treat it as an objective result. Determine which conditions reflect the current system or use an annotated range.

### 12.3. Classifying Confidence by Basis

| Confidence | Illustrative Signs |
| --- | --- |
| High | Effect path, scope, and key limits have appropriate evidence; data owners confirmed facts. |
| Medium | Violation path proven, yet some limits or recovery times still rest on grounded assumptions. |
| Low | Based mainly on diagrams or descriptions; several consequence-determining steps unverified. |

High confidence does not mean absolute certainty. Data, configuration, and privileges can change after the assessment.

If two scorers disagree, compare:

1. Are they evaluating the exact same scenario?
2. Are the baseline, target object set, and window identical?
3. Is one calculating gross payout while the other calculates net loss?
4. Are they using the same rubric version?
5. Do they differ on facts or on threshold interpretation?

Resolve the root cause before seeking a compromise number.

## 13. Linking Scores to Controls and Residual Impact

Every control must be linked to the chain link it alters.

| Control | Possible Effect | What Must Not Be Assumed |
| --- | --- | --- |
| Object/tenant authorization | Blocks expansion paths or narrows reachability. | One check on the main API protects batch and internal tools too. |
| State machine and version binding | Blocks invalid state use or stale approval versions. | An `approved` flag proves content matches. |
| Atomic budget reservation | Caps cumulative effects possible. | Separate read-then-write counters provide the same guarantee. |
| Idempotency and business keys | Blocks repeated effects of the same request/obligation. | Caller changing keys leaves all effects safe. |
| Runtime caps and concurrency limits | Bounds resource consumption per contract. | HTTP timeout means work has stopped. |
| Alerts and verified auto-blocking | May shorten the effect-creation window. | Having an alert means consequences stopped. |
| Audit and reconciliation | Improves detection, explanation, and recovery. | Having logs lowers the loss ceiling by itself. |
| Evidence-based compensation/recovery | May reduce net impact or restore operations. | Every effect is fully reversible. |

### 13.1. Prevention and Consequence Reduction Can Differ

A new check may make an exploit path harder or block it completely. Yet if considering only the case where the check is bypassed and impact scope is unchanged, consequence upon success may remain just as high.

Conversely, an independent enforced budget can cap consequences even while a buggy path still exists.

Describe accurately:

- Whether the original scenario is still feasible.
- If proven blocked, what evidence closes that path.
- Which other abuse paths remain.
- Which controls bound the consequences of remaining paths.

Do not keep a closed scenario unchanged and mechanically call it "residual risk." Equally, do not zero out all dimensions simply because a patch was just deployed.

### 13.2. Re-scoring Against the Same Baseline

When re-evaluating after fixes:

- Keep scenario and rubric versions clear.
- Change only assumptions that the control genuinely affects.
- Inspect alternate paths.
- Distinguish deployed controls from unapplied proposals.
- Retain before/after scores and reasons for changes.

If F drops from 3 to 2 due to a budget cap, yet the budget has not been concurrency-tested or applied to batch, that is only a conditional expectation.

## 14. Completed Scorecard Example

The following sample is an illustration in this lesson, not an assessment result of any production system:

```text
Scenario:
  Duplicate refunds exceeding allowed total.

Asset:
  Refund budget and integrity of financial decisions.

Actor:
  Staff member authorized to request refunds on one unit's transaction set.

Invariant:
  Total refunded and reserved to refund never exceeds allowed amount.

Violation path:
  Per-request check separated from reserving aggregate budget.

Baseline:
  One 900,000 VND refund already accepted per transaction.

Scoring assumptions:
  Two excess payouts/transaction have a verified cap.
  At most 60 transactions affected within a three-hour window.
  50-million shared budget not yet verified.
  Scope does not expand beyond the unit in the current scenario.

Results:
  Initial excess payout: 108 million VND.
  F=3, O=2, D=0, A=3.
  I=max(F,O,D,A)=3.
  Confidence: medium, as stop window remains an operational assumption.

Key uncertainties:
  Actual time to halt effects, including queues and external commands.
  Whether any batch/support tool bypasses the same limit.

Alternate case:
  If continuing 24 hours under described conditions, F could reach 4.

Actions:
  Protect aggregate budget, idempotency, and state transitions.
  Verify effective blocking time and alternate paths.
  Re-score after integration testing.

Responsibilities:
  Refund flow owner confirms baseline and consequences.
  Engineering team confirms mechanisms and bounds.
  Risk owner decides priority under internal policy.

Governance metadata:
  Rubric version, scenario version, assessment date,
  evidence references, and re-evaluation triggers.
```

The card is clear enough for someone else to review the calculation and identify which facts could alter the score.

## 15. Verifying Assumptions Through Testing and Reconciliation

Scoring is an analytical activity, yet many inputs require technical evidence.

| Assumption | Appropriate Verification | Effect on Assessment |
| --- | --- | --- |
| Only one tenant is affected | Test object-level auth, tenant relations, and list/batch paths. | Determines scope bound. |
| Only a limited number of repeats can occur | Inspect locks/state machine and reproduce concurrency at integration level. | Avoids confusing attempt count with true limit. |
| Shared budget blocks all paths | Test API, batch, worker, and concurrent updates. | Determines financial/resource consequence bound. |
| Effects stop after blocking | Monitor queued jobs, running jobs, and outbound commands. | Determines effective window. |
| Retries create no new effects | Simulate lost response post-commit, duplicate messages, and different keys. | Checks amplification sources. |
| Recovery possible within stated window | Rehearse runbook with suitable simulated data and systems. | Confirms O and net-consequence assumptions. |
| No additional data impact | Inspect read/write scope and returned payload in scenario. | Supports D score within scope. |

Evidence from simulated environments must state its limits. A limit configured in tests does not prove production uses the same configuration or processing path.

### 15.1. Checking Rubric Consistency

A standard set of benchmark scenarios can be used to compare scoring across teams:

- 49.5 million falls in F = 2; 50 million falls in F = 3 per illustrative thresholds.
- 500 million falls in F = 4.
- Unknown loss does not automatically become F = 0.
- A dimension scoring 4 is not pulled down when other dimensions are low under the max rule.
- Increasing scope or window, with other conditions unchanged and no new limits, must not arbitrarily lower the impact bound.
- Reproducing one additional time increases evidence of repeatability only; it does not prove a ceiling was hit.

If different scorers give markedly different levels for the same scenario, clarify anchors and assumptions before broad rollout.

### 15.2. Triggers for Re-evaluation

Scores may change when:

- Onboarding more tenants, products, or actor groups.
- Changing transaction values, quotas, or benefit periods.
- Increasing processing capacity so effects accumulate faster.
- Adding new APIs, imports, jobs, or admin tools.
- Changing approval, idempotency, or authorization mechanisms.
- Discovering an assumed limit does not actually exist.
- Improving or degrading detection/recovery capabilities.

A score is not a permanent label attached to an endpoint.

## 16. Practice Exercise

An application allows customers to use a 100,000 VND discount coupon. Policy is once per customer per campaign. The system marks the coupon used only after payment completes and does not link multiple accounts belonging to the same person under policy.

You receive two assessments:

> Only 100,000 VND is lost so impact is low.

> All customers can use it infinitely so impact is definitely highest.

Re-evaluate:

1. Write out the actor, baseline, asset, and invariant.
2. Separate the single-account concurrency path from the multi-account path.
3. Determine order count, eligible principal count, and how long it can continue.
4. Look for a campaign budget or mechanism that can genuinely cap total benefits.
5. Distinguish granted discount, affected margin, and other costs to avoid double counting.
6. Score the F/O/D/A vector using explicitly stated assumptions.
7. Record a range when limits are unknown, along with questions to verify.
8. Propose tests for concurrent updates and idempotency behavior.
9. State which conditions change the score after adding an atomic budget.

A good answer does not have to match one unique number. It needs causal chains, bounds, and evidence sufficient for others to verify.

## 17. Key Takeaways

Business impact scoring begins with a **scenario and invariant**, then establishes assets, baseline, scope, accumulation rate, window, and recoverability.

Scores must reflect substantiated consequences, keep critical dimensions separate, and never be confused with likelihood or confidence. Use ranges and conditional cases when data is incomplete.

The value of scoring does not lie in an isolated number. It lies in connecting **abuse path → consequence → evidence → controls → residual impact**, so remediation decisions can be explained and updated as the system evolves.
