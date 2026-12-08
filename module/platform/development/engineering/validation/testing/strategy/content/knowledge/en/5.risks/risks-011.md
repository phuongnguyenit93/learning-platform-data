# Presenting Accepted Risks and Identifying Decision Authorities

## Learning Objectives

After completing this lesson, learners can:

- Distinguish accepted risks, mitigated risks, residual risks, and transferred risks.
- Evaluate residual risk after applying control measures.
- Present risks clearly with details on cause, likelihood, impact, and blast radius.
- Identify the risk owner, risk acceptance authority, and parties needing consultation or notification.
- Record risk acceptance decisions with rationale, boundaries, duration, and re-review conditions.
- Transparently incorporate accepted risks into test reports and release decisions.

## 1. Why Must Accepted Risks Be Presented Explicitly?

Within **VALIDATION_TESTING_STRATEGY**, testing provides evidence about product quality and unmet conditions. However, not every risk can be completely eliminated prior to release. Minor defects may remain, rare scenarios may be untestable, a dependency may lack complete evidence, or a mitigation measure may need additional time to implement.

In such situations, the organization must decide whether to proceed while the risk persists. That decision must be made by an authorized person based on clear information about consequences and options. If a team merely writes "risk accepted" without stating who decided, what was accepted, within what scope, and until when, accountability cannot be verified and nobody knows when to revisit it.

Presenting accepted risks explicitly helps:

- Decision-makers understand unassured quality gaps and potential impacts.
- Development, testing, operations, and business teams share the same awareness of residual risk.
- Separate test evidence from governance decisions: a Failing test does not turn into a Pass simply because someone accepted the risk.
- Clearly assign who monitors and acts if conditions change.
- Support release decisions, phased rollouts, feature limitations, or release holds.
- Maintain records for audits, incident investigations, and improving risk management in future cycles.

Risk acceptance is an intentional decision regarding residual risk. It is neither evidence that the risk vanished nor proof that the product satisfied requirements.

## 2. Distinguishing Risk Treatment Statuses

Risks can be handled in several ways. Use precise terminology to avoid misunderstanding work status.

- **Avoid risk:** change plans, scope, or design to eliminate the risk-creating activity. Example: omit an unready integration from the release.
- **Mitigate risk:** apply measures reducing likelihood or impact. Example: add permission checks, bounded retries, or failed-transaction monitoring.
- **Transfer or share risk:** allocate part of responsibility or consequences to another party via contracts, insurance, or service agreements. Transferring does not mean the organization stops holding responsibility toward users or legal obligations.
- **Accept risk:** intentionally decide to proceed while residual risk is understood and falls within bounds permitted by an authorized decision-maker.
- **Monitor risk:** maintain observation of signals, thresholds, or events that could shift the assessment. Monitoring usually pairs with a defined response plan.

A risk can be mitigated yet still leave a residual portion requiring acceptance. For example, adding alerts helps spot stuck transactions sooner, yet does not eliminate the chance that a payment vendor responds slowly. When presenting, describe the initial risk, executed measures, and the remaining risk afterward.

### Residual Risk and Accepted Risk

**Residual risk** is the portion of risk still remaining after control measures have been applied. Residual risk can be proposed for acceptance, yet it counts as accepted risk only once an authorized person formally decides.

Example:

| Status | Description |
|---|---|
| Initial risk | Payment webhooks may arrive late, delaying order status updates. |
| Mitigation measures | Add retries, periodic reconciliation, and alerts for transactions pending past thresholds. |
| Residual risk | Some transactions may still require manual handling if the vendor fails to resend webhooks. |
| Proposal | Permit release on condition of a monitoring queue, on-call handler, and reconciliation deadline. |
| Decision | Authorized person approves or rejects the proposal, stating clear conditions and timeframe. |

Never infer that a risk was accepted simply because it appeared in a report, was discussed in a meeting, or raised no objections.

## 3. Assessing Risk Level Before Proposing Acceptance

To present a risk meaningfully, the team must describe what event could occur and its consequences within a concrete context.

### 3.1. Writing a Clear Risk Statement

A risk statement should show the relationship between cause, event, and impact. Use this structure:

> Due to **[cause or condition]**, **[unwanted event]** may occur, leading to **[impact on users, business, or system]**.

Example:

> Due to the test environment not fully simulating delayed payment callbacks, state handling defects may exist when callbacks arrive after a retry, leading to orders displaying inaccurate payment statuses.

This phrasing outperforms "payment risk" because it specifies what can happen and why it matters. Risk statements should not mix causes with solutions or jump to conclusions before evidence exists.

### 3.2. Considering Likelihood and Impact

The team can assess risks using factors such as:

- **Likelihood:** observed frequency, scenario complexity, third-party dependency level, and triggering conditions.
- **Impact level:** effects on users, finances, data, operations, security, legal, compliance, and reputation.
- **Blast radius:** count of users, transactions, services, regions, or processes potentially affected.
- **Detectability:** how early the organization can notice the issue and what evidence confirms it occurred.
- **Recoverability:** can actions be reversed, data restored, handled manually, or switched to a fallback?
- **Exposure duration:** how long will the risk persist and during which phases might it arise?

A likelihood and impact matrix can assist ordering priorities:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| Low | Track via standard workflow | Needs assessment of mitigation measures | Needs thorough review by authorized person |
| Medium | Review suitable control measures | Prioritize handling or mitigation plan | Usually requires mitigation and explicit approval |
| High | Needs mitigation and monitoring | Needs priority handling | May exceed acceptance limits; escalate for review or halt related activity |

A matrix aids discussion, not automated decision-making. A risk with severe consequences to safety, privacy, security, or legal obligations may be unacceptable even when likelihood is rated low. Apply relevant organizational policies, standards, and regulations.

### 3.3. Distinguishing Inherent Risk and Residual Risk

- **Inherent risk** is the risk level before accounting for control measures.
- **Residual risk** is the risk level after control measures have been deployed and evaluated.

Do not lower risk scores merely because controls are planned. Record reductions only when evidence confirms controls are deployed and operating effectively. For instance, finishing a reconciliation guide document does not prove operations staff can spot and resolve stuck transactions on time; workflows, permissions, alerts, and execution capability must be verified.

## 4. Identifying Who Owns Risk and Who Holds Acceptance Authority

The person who discovers a risk, the risk owner, and the person authorized to accept it may be different individuals. Roles must match the organization's actual governance structure and delegation matrix.

### 4.1. Common Roles

- **Finder or reporter:** testing, development, operations, security, business team member, or partner surfacing and providing evidence of the risk.
- **Risk owner:** person accountable for tracking the risk, coordinating response plans, and reporting when risk levels shift.
- **Action owner:** person or team accountable for completing mitigation work, such as fixing defects, adding monitoring, or building recovery mechanisms.
- **Risk acceptance authority:** person authorized to decide whether the organization proceeds while residual risk exists, within their delegated authority scope.
- **Consulted parties:** specialists or departments supplying expert evaluations, such as security, legal, privacy, operations, architecture, or business owners.
- **Informed parties:** release, support, product management, customers, or stakeholders needing to know decisions and attached conditions.

One person can hold multiple roles if policy allows, yet accountability must stay clear. The risk owner does not automatically hold authority to accept risks. Test report authors also do not gain acceptance authority merely by spotting issues.

### 4.2. Determining Authority by Risk Type and Level

Authority typically depends on:

- Severity and blast radius of the risk.
- Risk type: business, technical, operational, security, privacy, legal, or compliance.
- Degree of impact on customers, data, or service commitments.
- Budget, authority, and accountability delegated to each role.
- Organizational risk governance policies, release procedures, and mandatory rules.

Illustrative decision hierarchy model:

| Risk scope | Roles potentially authorized to review or decide | Notes |
|---|---|---|
| Low-impact UI defect with temporary workaround | Product owner or release manager within delegated limits | Record impact and remediation deadline. |
| Critical data or business flow risk | Business owner coordinating with service manager or delegated leadership | Examine customer and operational impacts. |
| Security or privacy risk | Role authorized under security, privacy, and risk governance policies | Never use standard business approvals to bypass mandatory requirements. |
| Legal or compliance risk | Governance or legal role authorized under applicable regulations | Acceptance may not be an option if regulations prohibit it. |
| Risk exceeding thresholds or spanning multiple services | Leadership or board delegated authority by the organization | Requires documentation and cross-functional review. |

This is a reference model only. Specific approving job titles cannot be inferred across every organization. Teams must consult active delegation matrices, risk governance policies, and release procedures; if unclear, escalate to responsible leadership to establish authority before recording a decision.

### 4.3. Separating Expert Opinions from Acceptance Decisions

Security specialists can conclude a vulnerability carries high impact; operations teams can describe monitoring and recovery capabilities; business owners can assess customer impact. These opinions are vital inputs, yet acceptance decisions must come from the role authorized by policy.

If a specialist unit determines a risk breaches mandatory requirements or policy forbids exceptions, a release approver cannot arbitrarily convert it into an accepted risk. Such cases must follow formal exception or compliance workflows, if applicable.

## 5. When Can Risk Acceptance Be Considered?

A risk acceptance proposal should be considered only once the organization understands the issue and has enough information to compare options.

Conditions to verify include:

1. Risk is concretely described with clear cause, event, and impact.
2. Likelihood, blast radius, and severity are assessed using current evidence.
3. Reasonable avoidance or mitigation options have been evaluated; reasons for not executing or inability to execute them are documented.
4. Residual risk falls within acceptance bounds and delegated authority.
5. No legal obligations, security, privacy, safety, or mandatory policy rules are violated.
6. Monitoring, contingency, or incident response measures match the risk level.
7. Risk owner, follow-up action owners, and re-review deadlines exist.
8. Authorized person is informed and renders an explicit decision.

Acceptance may fit when impact is low, likelihood is low, mitigation costs are disproportionate, or effective detection and remediation controls exist. However, "out of time" or "want to ship on schedule" alone does not prove risk lies inside acceptable limits. Schedule pressure must be presented as one decision factor alongside consequences and alternatives.

### Cases Requiring Halt or Escalation

The team must escalate or reject an acceptance proposal when:

- Risk could cause severe harm to people, sensitive data, finances, or customer rights.
- Signs indicate violations of laws, regulations, contracts, or mandatory standards.
- Blast radius is unknown or evidence is insufficient to estimate risk.
- No adequate detection, response, or recovery measures exist.
- The proposer cannot identify an authorized decision-maker.
- Risk exceeds thresholds or limits approved by the organization.

In these scenarios, never unilaterally mark status as "accepted". Highlight unmet criteria, missing evidence, and the accountable tier for further review.

## 6. How to Present a Risk Acceptance Proposal

Decision-makers need a concise, clear summary traceable back to detailed evidence. A complete record typically covers:

| Information field | Content to present |
|---|---|
| Risk ID | Unique identifier linking reports, defects, decisions, and actions. |
| Risk statement | Cause, event that may occur, and impact. |
| Scope | Affected features, users, services, data, version, and environment. |
| Evidence | Test results, logs, metrics, past incidents, analyses, or untested limitations. |
| Initial risk level | Pre-control assessment, including assessment method and assumptions. |
| Applied measures | Completed controls and evidence proving they work. |
| Residual risk | Remaining likelihood and impact after measures. |
| Options | Accept, mitigate further, avoid, transfer, or delay release. |
| Proposal rationale | Why the proposed option fits organizational benefits, costs, and limits. |
| Acceptance conditions | Usage limits, disabled features, monitors, manual workflows, or extra measures. |
| Owner | Person accountable for tracking risk and updating status. |
| Decision-maker | Role and identity of authorized person per internal workflow. |
| Timeframe | Expiration timestamp or mandatory re-review date. |
| Review triggers | Metrics, incidents, system changes, or events forcing re-evaluation. |
| Decision status | Proposed, under review, accepted, rejected, expired, or closed. |

### 6.1. Expressing Impact in Business Language

Decision-makers may not read logs or source code directly. Translate impact into language tied to real operations.

Example:

- Technical: "Webhook may retry after HTTP 5xx and consumer lacks a deduplication key."
- Business: "In certain cases where the vendor resends payment notifications, the system may record the same transaction multiple times, leading to inaccurate order statuses or manual reconciliation work."

Retain technical details in the evidence section, while the summary helps readers grasp who may be affected, what may happen, and the consequences.

### 6.2. Presenting Clear Alternatives

Do not present only an "accept" option. Describe realistic options and their main implications:

- Release on schedule with added monitoring measures.
- Restrict users, regions, or features to narrow exposure scope.
- Temporarily toggle off the risky feature via feature flags.
- Delay release to complete mitigation measures.
- Phased rollout with clear halt and rollback criteria.

Authorized stakeholders need to know cost, time, and risk for each choice. If impact can be sharply cut by narrowing scope, evaluate that option before accepting broader risk.

## 7. Recording Decisions and Acceptance Conditions

Acceptance decisions must be stored in writing or in an access-controlled management system. Verbal chats or scattered messages do not preserve decision history unless logged into formal records.

A decision should clearly state:

- **Outcome:** accepted, rejected, or additional measures required.
- **Scope:** exact version, environment, feature, user group, or timeframe evaluated.
- **Rationale:** basis and evaluation of the decision-maker.
- **Conditions:** mandatory pre-release or post-release measures.
- **Accountable owners:** risk owner and action owner.
- **Validity period:** expiration date or reassessment milestone.
- **Revocation conditions:** signals or events invalidating the decision.
- **Approval trail:** decision-maker, role, timestamp, and links to evidence.

Risk acceptance should carry a deadline or review event, especially when granted solely for a specific release. Never let a temporary exception silently become a permanent waiver.

### Tracking Conditions Post-Acceptance

If the decision mandates monitoring failed transaction rates, operations needs alert thresholds, recipients, and breach actions. If it requires manual handling, an on-call responder, operating instructions, and confirmation steps are needed. If it permits phased rollout, clear expansion or halt criteria must exist.

Whenever a condition is unmet, the risk must be revisited immediately. Past acceptance by an authorized person does not permit ignoring attached conditions.

## 8. End-to-End Example: Delayed Payment Callback Risk

Suppose testing reveals some payment callbacks arrive past the application's timeout window. The app keeps orders in pending status and runs a periodic reconciliation job. The team cannot completely eliminate this scenario before release date.

### 8.1. Risk Statement and Assessment

> Due to the payment provider potentially sending callbacks late or failing to resend after network errors, some orders may remain pending even though transactions completed, leading to buyers missing timely confirmations and operations performing manual reconciliation.

The team logs evidence: sandbox runs with delayed callbacks, arrival timestamps, order statuses, and reconciliation job outcomes. The team also explicitly notes sandbox runs do not prove live production frequency.

### 8.2. Mitigation Measures

- Store provider transaction IDs and order IDs for reconciliation.
- Run a status polling job for orders pending past thresholds.
- Create alerts when pending transaction counts or ages breach thresholds.
- Provide an authorized, auditable manual handling workflow.
- Monitor delayed callback rates post-release.

After testing measures, the team reassesses residual risk. For example, rare cases may still need manual handling when the provider fails to return a final status.

### 8.3. Proposal and Decision

A proposal may include:

- Acceptance scope: applies only to the described release version and payment journey.
- Conditions: reconciliation job and alerts must be active before enabling the feature; an owner is assigned to handle pending transactions.
- Monitoring: track pending transaction counts, transaction ages, and lag between provider completion and app status updates.
- Re-review threshold: if pending counts or ages exceed agreed thresholds, pause rollout expansion and investigate.
- Timeframe: revisit after initial rollout phase or upon vendor contract changes.

The risk owner presents the record and evidence. Business, technical, operations, and specialist parties share input. The authorized person per delegation matrix decides whether to accept, require more mitigation, or delay release. Job titles and approval thresholds must follow real organizational rules, never inferred from this example.

If approved, the test report still notes the failed or unverified delayed-callback cases alongside the approved decision and conditions. Test execution status never changes simply because risk was accepted.

## 9. Linking Risk Acceptance to Release Decisions

Test reports should contain a dedicated section for residual risks and corresponding decisions. This section helps readers distinguish:

- Verified and passed requirements.
- Failed requirements or requirements lacking sufficient evidence.
- Residual risks accepted by an authorized person.
- Unaccepted risks or risks awaiting decisions.
- Conditions mandatory before or after release.

A summary table can follow this structure:

| Risk ID | Residual risk | Level | Decision | Authorized role | Conditions and review deadline |
|---|---|---|---|---|---|
| `RISK-014` | Some payment callbacks may arrive late | Medium (illustrative) | Conditionally accepted | Role delegated per policy | Reconciliation active; monitor pending transactions; revisit after initial phase |
| `RISK-018` | Rarely used report flow lacks full performance evidence | Low (illustrative) | Pending decision | Unassigned | Must finish load test or escalate to confirm authority |

Before release, responsible leads must confirm:

1. All above-threshold risks have been handled or escalated to the right authority.
2. Acceptance decisions have clear records, scope, and conditions.
3. Pre-release mandatory conditions are complete and backed by evidence.
4. Undecided risks are never treated as implicitly accepted.
5. Monitoring, incident handling, and re-review plans have assigned owners.

Accepting one specific risk does not mean accepting all risks of the release. Every risk must be evaluated within its own scope and authority.

## 10. Common Mistakes

- **Failing to identify the decision-maker:** reports say "accepted" without role or approval trail. Decisions must link to policy-authorized individuals.
- **Confusing owner with approver:** the risk tracker unilaterally logs acceptance despite lacking authority. Separate management duty from decision authority.
- **Accepting risks without stating impact:** descriptions contain only technical jargon without showing who is affected. Translate consequences into business language.
- **Assessing risks by gut feel:** writing low or high without basis. State data, assumptions, scope, and evaluation method.
- **Treating mitigation plans as completed controls:** lowering risk scores before measures deploy. Reassess only after operational evidence exists.
- **Indefinite acceptance:** exceptions lack re-review dates and persist across releases. Bound validity by time or expiration events.
- **Omitting monitoring conditions:** risk is accepted yet nobody watches worsening signs. Define metrics, thresholds, alert recipients, and actions.
- **Using approvals to bypass mandatory requirements:** legal, security, or compliance risks treated like normal product bugs. Route to specialist roles and formal exception workflows.
- **Changing test status after accepting risk:** flipping a Fail to Pass because approval was granted. Keep execution results untouched and record governance decisions separately.
- **Failing to update when conditions shift:** user scope, versions, or dependencies change while old decisions stay applied. Re-review upon trigger events.

## 11. Workflow for Presenting and Deciding Risks

The team can follow this sequence:

1. **Log risk:** describe cause, event, impact, scope, and evidence.
2. **Assess initial risk:** evaluate likelihood, impact level, blast radius, detectability, and recoverability.
3. **Evaluate treatment options:** avoid, mitigate, transfer/share, or accept; identify costs and limits.
4. **Implement and verify controls:** count only deployed measures backed by evidence.
5. **Assess residual risk:** clearly state what can still happen post-control.
6. **Identify authority:** consult roles delegated per risk type and level; escalate if exceeding authority.
7. **Present proposal:** supply business impact, evidence, alternatives, conditions, and timeframe.
8. **Record decision:** save decision-maker, role, timestamp, scope, rationale, conditions, and status.
9. **Monitor and review:** verify acceptance conditions, update upon changes or incidents, and close risks once no longer applicable.

## 12. Self-Check

Before placing a risk into a test report or release proposal, ask:

- Is the risk described with specific cause, event, and impact?
- What evidence supports the likelihood and severity ratings?
- Which controls have genuinely been deployed and verified?
- What is the residual risk and which scope does it cover?
- Are there alternative mitigation, scope-limiting, or delay options?
- Who owns the risk and who holds authority to accept it under policy?
- Are there mandatory requirements forbidding acceptance of this risk?
- Does the decision record clear rationale, conditions, timeframe, and approval trail?
- Who monitors the risk and what conditions trigger reassessment or release halt?
- Are test results preserved intact, separate from risk acceptance decisions?

## Conclusion

Accepted risk is the residual risk an organization intentionally decides to continue bearing within a defined scope and set of conditions. To decide responsibly, the team must clearly present cause, impact, evidence, applied measures, and residual risk levels, while specifying the owner, decision authority, timeframe, and re-review conditions. Transparent recording ensures release decisions accurately reflect verified quality and the boundaries the organization proactively chose to accept.
