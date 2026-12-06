# Resolving Disagreements Over Operational Risk or Responsibility

When preparing to promote a service into production, teams may disagree on whether a risk is acceptable, who should handle a dependency, or which team takes ownership during off-hours incidents. For instance, development thinks the platform team owns the database, while platform thinks the application should handle retries and data recovery on its own. If both sides fail to align, an operational gap can persist even when each team believes its own work is done.

**A disagreement over operational risk or responsibility** occurs when stakeholders hold differing judgments, expectations, or interpretations regarding risk severity, ownership, handling obligations, or decisions required. The goal of resolving disagreements is to clarify facts and assumptions, identify the person with decision authority, agree on controls, and record owners alongside due dates. Resolving disagreements cleanly enables safe service evaluation and handover rather than letting unresolved ambiguity slip into production.

In the DevOps Reliability Operations module, disagreement resolution supports operational readiness assessment. It connects service ownership, impact analysis, SLI/SLOs, system capacity, alerting, runbooks, and incident response to the organization's decision-making mechanisms. An Operational Readiness Review (ORR) needs a clear path forward whenever evidence or team views do not align.

## 1. Identifying the Type of Disagreement Accurately

Not all disagreements are alike. Before picking a resolver or calling a meeting, identify specifically what the parties disagree about.

| Disagreement Type | Symptoms | Example |
|---|---|---|
| Risk severity | Parties judge likelihood or consequences differently | Product believes 30 minutes of downtime is acceptable; operations believes it disrupts critical workflows |
| Ownership | Unclear which team owns a service or component | Application and platform teams each think the other should be on-call for the database |
| Responsibility scope | Differing views on who executes a task | Development wrote the runbook and expects ops to test it; ops expects the service owner to validate it |
| Readiness criteria | Parties disagree on pre-production gate requirements | One side views configured alerts as sufficient; the other requires proven routing to on-call responders |
| Decision authority | Unclear who holds authority to accept risk, delay release, or roll back | Product owner wants to proceed, yet nobody knows who can accept reliability risk |
| Evidence and assumptions | Conclusions rest on different data or unverified assumptions | One team cites an old load test while the other has newer traffic projections |
| Priority and resourcing | Parties agree on the issue but disagree on deadlines or staffing | Service team wants alerts fixed pre-release; platform can only assist in the next cycle |

Discussions easily loop if teams debate conclusions without agreeing on the exact question needing an answer. For example, "is the system safe enough?" is too broad. Reframe it into a concrete question: "When the primary database loses connectivity, does the service recover within the approved RTO, and which test results prove it?"

### Distinguishing Technical Disagreements from Authority Disagreements

Technical disagreements usually require data, testing, or domain evaluation to resolve. Authority disagreements require identifying the accountable owner and decision maker under organizational policy. A test might prove failover does not work, yet it does not determine who holds authority to delay a release. Conversely, naming an approver cannot substitute for missing technical evidence.

One situation can contain both types. For instance, teams argue over who handles database alerts because service boundaries and support models were never aligned. Resolving it requires clarifying technical design, internal operational agreements, and on-call duties together.

## 2. Principles for Resolving Disagreements

The resolution process must ensure decisions rest on real risk, carry clear accountability, and remain traceable afterward.

**Focus on the service and users.** Discussions should center on how incidents impact customers, data, and business operations. Do not turn disagreements into turf defense or personal criticism.

**Use verifiable evidence.** Prioritize telemetry, test outputs, dependency maps, contracts, rehearsed runbooks, and incident data. Clearly distinguish verified facts from assumptions, forecasts, or opinions.

**Clarify authority before deciding.** Recommending, executing, and accepting risk may belong to different roles. Decisions must come from the right authority tier and comply with active policy.

**Assess residual risk.** If risk cannot be eliminated right away, specify impact, likelihood, mitigations, due dates, and accountable owners. Never treat merely logging a risk as resolving it.

**Maintain safety while awaiting decisions.** When a disagreement involves potentially major impact, apply appropriate interim controls—such as traffic caps, feature flags, release delays, or heightened monitoring—within proper authority.

**Record and revisit.** Decisions need rationale, evidence, approvers, action owners, and review checkpoints. Whenever conditions shift, revisit prior decisions.

## 3. Defining Roles and Decision Authority

A frequent cause of disagreements is listing only team names without specifying who executes, who holds ultimate accountability, and who approves. A RACI matrix clarifies assignments, provided it is paired with decision and escalation rules.

### Commonly Involved Roles

| Role | Responsibility in Resolving Disagreements |
|---|---|
| Service owner | Overall service accountability, coordinates involved teams, ensures every gap has an owner |
| Technical lead / engineering owner | Supplies technical, architectural, limit, and remediation assessments |
| Operations / SRE | Evaluates monitoring, on-call, response, recovery, and runbook feasibility |
| Business owner / process owner | Confirms business impact, tolerable disruption, and business priorities |
| Security / privacy / compliance | Assesses specialist risks, policies, and mandatory obligations within their remit |
| Incident commander | Coordinates response during active incidents, prioritizes impact reduction, and assigns actions |
| Risk owner | Tracks operational risks and ensures remediation controls are executed |
| Risk approver / accountable executive | Accepts or rejects risks within delegated authority limits |
| ORR facilitator | Facilitates review, ensures positions, evidence, decisions, and actions are logged |

One person may wear multiple hats in small organizations, provided they state clearly which role they are exercising in each decision. Proposing to accept a risk does not automatically grant authority to approve it.

### Sample RACI Matrix

RACI indicates Responsible (R), Accountable (A), Consulted (C), and Informed (I). The table below is a reference example to tailor to your organization's governance model.

| Activity | Service owner | Operations / SRE | Business owner | Security | Risk approver |
|---|---|---|---|---|---|
| Describe service risk | A/R | C | C | C | I |
| Evaluate operability | A | R | C | C | I |
| Confirm business impact | C | C | A/R | C | I |
| Evaluate security risk | C | C | I | A/R | I |
| Propose mitigations | A | R | C | C | I |
| Accept residual risk | R (proposes) | C | C | C | A |
| Track post-ORR actions | A | R | C | C | I |

A matrix does not create legal or approval authority by itself. Organizations must reference active risk management, security, change management, and incident management policies to verify final decision rights.

### Distinguishing Operational Authority from Risk-Acceptance Authority

On-call responders may need authority to execute emergency actions like isolating a component or rolling back per runbook. That differs from authority to accept residual business risk when deciding to proceed with a release. An engineer may spot a risk and recommend delaying deployment, whereas accepting that risk may belong to a business owner or executive under policy.

Similarly, an incident commander coordinates active incident response without necessarily holding authority to accept legal, financial, or security consequences. Clearly document emergency action rights, change approval rights, and risk-acceptance rights in relevant procedures.

## 4. Step-by-Step Disagreement Resolution Process

A clear process prevents drawn-out debates and ensures each disagreement ends in a decision or a concrete escalation step.

1. **Log the issue neutrally.** State the blocked decision, involved parties, deadline needed, and affected services or users. Avoid attributing motives or blaming teams.
2. **Clarify the decision question.** Narrow broad claims into scoped questions, such as "Who receives off-hours P1 alerts?" or "Can we release before restore testing finishes?"
3. **Gather facts and assumptions.** Record current evidence, sources, timestamps, limits, and missing data. Have each side present the basis for its view.
4. **Assess impact and risk severity.** Consider users, business workflows, data, security, dependencies, detectability, and recovery duration. Evaluate inherent risk and residual risk after controls.
5. **Identify options.** Options include fixing pre-release, narrowing scope, applying interim mitigations, running extra tests, postponing release, or accepting risk within permitted bounds.
6. **Select the authorized decision maker.** Check responsibility matrices and policies. If the decision exceeds team authority, escalate rather than striking an informal compromise.
7. **Record decision and conditions.** Log conclusion, rationale, evidence, residual risk, approver, action owner, due date, and re-evaluation conditions.
8. **Track to closure.** Verify action completion with evidence. If deadlines slip or new facts emerge, trigger escalation or revisit the decision.

~~~mermaid
flowchart TD
    A["Disagreement identified"] --> B["Define question and scope"]
    B --> C["Gather evidence and assumptions"]
    C --> D["Assess impact and risk"]
    D --> E["Identify options and controls"]
    E --> F{"Does group hold decision authority?"}
    F -->|"Yes"| G["Issue decision and log conditions"]
    F -->|"No"| H["Escalate to authorized tier"]
    H --> G
    G --> I["Assign owner and due date"]
    I --> J["Verify actions"]
    J --> K{"Risk addressed?"}
    K -->|"Yes"| L["Close disagreement"]
    K -->|"No"| D
~~~

### Keeping Discussions Structured

The facilitator should ask every side to answer the same question set:

- What is the specific issue and which services are impacted?
- What data or policy supports this position?
- What is verified versus still assumed?
- What is the plausible worst-case scenario and who bears the impact?
- What short-term measures can reduce risk?
- Who holds decision authority and when is the decision needed?

If a disagreement stems from terminology, align on definitions first. For example, "backups exist" may mean the backup job ran, while operations is asking whether restore has been tested. Clarifying the question often narrows disagreements without needing escalation.

## 5. Escalation When Alignment Cannot Be Reached

Escalation routes an issue to a higher tier or role with authority when the current group cannot resolve it within their remit. Escalation should not be used as a threat or a way to dodge technical discussion—it is a normal part of risk governance.

### When to Escalate

Escalate whenever any of the following occur:

- The disagreement exceeds the authority or risk-acceptance limits of current participants.
- Severe potential impact exists on safety, security, data, customers, or compliance obligations.
- No owner can be identified or no team accepts responsibility for an essential operational capability.
- Parties cannot align on impact severity or evidence reliability.
- Decision delays threaten release timelines or risk containment.
- Interim mitigations are insufficient or unsustainable safely.
- Business objectives conflict with mandatory policy.

### Routing Escalation by Issue Type

| Issue | Appropriate Escalation Path |
|---|---|
| Technical details or component boundaries | Technical lead, service owner, and relevant platform owner |
| On-call model, alerts, and recoverability | Operations lead / SRE lead and service owner |
| Impact on business processes | Business owner or process owner |
| Security, privacy, or compliance | Security, privacy, or compliance owner per process |
| Risk exceeding team acceptance threshold | Risk owner and delegated approval authority |
| Cross-team resource conflicts | Engineering manager, platform lead, or accountable leadership |
| Active production incident | Incident commander and incident escalation chain |

Not every disagreement needs executive escalation. Route to the exact role with expertise and authority. An unclear technical issue may need testing; a risk-appetite question needs an authorized approver; an active outage needs incident command for immediate coordination.

### Information Required When Escalating

Escalation requests should be brief yet complete enough for the recipient to decide:

- Affected service and business process.
- The blocked decision and deadline needed.
- Involved parties and each side's position.
- Evidence, assumptions, and missing data.
- Impact scenarios, severity, and residual risk.
- Options along with costs or consequences of each.
- Active interim mitigations.
- Specific decision or resources requested from the escalation tier.

If urgent action is needed, use the organization's designated urgent escalation channels. Tickets or ORR docs provide an audit trail, not a replacement for emergency comms during a user-impacting outage.

## 6. Managing Risk While Awaiting a Final Decision

Not every disagreement settles right away. In the meantime, the organization must judge whether the service can continue running or deploy within controlled bounds.

Interim measures can include:

- Postponing release or limiting exposed user cohorts.
- Using feature flags to disable risky functionality.
- Capping traffic, request rates, or batch sizes.
- Heightening dashboards, alerts, and staffed manual monitoring.
- Preparing rollback, failover, or degraded-mode fallback.
- Adding data checks, reconciliation, or pre-change backups.
- Designating on-call responders, decision makers, and re-evaluation checkpoints.

Interim measures must carry an owner, expiration, and exit criteria. Monitoring alerts must specify recipients and response steps. Feature flags are meaningful only if you have verified who can toggle them, how to check state, and how dependent systems behave when toggled.

Never use interim measures to bypass mandatory safety, security, or compliance obligations. If risk exceeds policy boundaries, halt or restrict activity per process and route to an authorized decision maker.

### Conditional Risk Acceptance

Risk acceptance is a deliberate decision by an authorized role that a residual risk can stay within permitted boundaries. It is not a way to rename an unresolved defect so deployment proceeds.

A risk-acceptance decision needs:

1. Risk description and impact scenario.
2. Likelihood, consequence severity, and affected user scope.
3. Existing controls and residual risk after controls.
4. Rationale for acceptance, alternatives considered, and consequences if realized.
5. Risk owner, approver, and authority basis.
6. Acceptance duration, mitigation actions, and review date.
7. Conditions that invalidate acceptance, such as traffic growth or related incidents.

If policy forbids accepting the risk, the decision must be remediation, scope reduction, or non-deployment. A project manager cannot unilaterally accept risks reserved for security or compliance approval if policy disallows it.

## 7. Handling Pre-Release Disagreements in ORR

ORR is a crucial stage for surfacing disagreements over readiness criteria, responsibilities, and residual risk. Facilitators must ensure disagreements are captured as trackable items rather than writing "teams did not agree".

For example, an ORR for a payment service produces these views:

- Development thinks retries and idempotency suffice to handle provider timeouts.
- Operations requires a reconciliation runbook for indeterminate transactions and alerts routed to on-call.
- Business owner wants to release on schedule ahead of a sales campaign.

To resolve this, the team frames the question: when the provider charges funds but the response times out, can the system determine transaction state and prevent duplicate charges? Evidence may include timeout tests, status-lookup checks, idempotency verification, dashboards, and runbook drill results.

If tests prove transactions can land in an indeterminate state with no reconciliation workflow, that gap must be weighed by financial and customer impact. Options include completing status-query handling, building the runbook, narrowing rollout, or delaying launch. If risk acceptance is still proposed, the business owner and risk approver must review within authority, specifying controls and expiration.

ORR should conclude with an accurate status:

| Outcome | Disagreement Handling |
|---|---|
| Ready | Key conditions verified; no unresolved disagreements capable of altering the decision remain |
| Ready with actions | Residual risk sits within permitted bounds with approver, controls, owner, and due date |
| Not ready | Blockers remain, risk acceptance authority is missing, or needed evidence is absent; remediate and re-review |

Release dates or schedule pressure must not dictate acceptable risk automatically. If no authorized individual has decided, log the decision as pending and maintain the appropriate operational status per process.

## 8. Handling Disagreements During Production Incidents

During an active outage, decision latency directly affects damage. Handling must prioritize restoring service and containing impact while preserving clear authority.

For example, a release spikes error rates. Development wants to keep observing to isolate root cause; operations wants immediate rollback because SLOs are burning. The incident commander must:

1. Assess severity, user blast radius, and impact trend.
2. Gather telemetry, release timestamps, and related changes.
3. Check rollback criteria defined in runbooks or change plans.
4. Assign technical investigation, coordination, and stakeholder comms clearly.
5. Decide per authority in the incident procedure; escalate immediately if beyond authority.
6. Log timestamps, evidence, rationale, and action outcomes.

When runbooks define clear rollback triggers and the incident commander holds authority, follow the procedure rather than re-debating from scratch. If criteria are missing or data conflicts, the incident commander chooses reversible impact-reduction measures within authority and escalates when needed.

Once the service stabilizes, teams can analyze root causes, ownership, and decisions deeply. Do not prolong blame debates while users are still impacted.

## 9. Recording Decisions and Tracking Actions

A disagreement is resolved only when the outcome can be understood and executed by people who skipped the meeting. Decision records should live in risk management systems, tickets, change records, or organizationally designated stores, linked from service profiles and ORR records.

### Sample Decision Record

~~~yaml
decision:
  id: ORR-DEC-001
  service: payment-api
  topic: "Responsibility for handling timed-out transactions"
  status: accepted_with_actions
  question: "Who coordinates reconciliation when payment state is indeterminate?"
  positions:
    - party: engineering
      position: "Application can re-query transaction status"
      evidence: "Status-query test results"
    - party: operations
      position: "Need runbook and alert routing for indeterminate transactions"
      evidence: "On-call procedure and drill scenario missing"
  risk:
    impact: "Transactions may face delayed confirmation or need manual reconciliation"
    residual_risk: "medium"
  controls:
    - "Alert on transactions stuck in pending past threshold"
    - "Reconciliation and escalation runbook"
  owner: commerce-payments
  approver: business-risk-approver
  due_date: "YYYY-MM-DD"
  review_date: "YYYY-MM-DD"
  conditions:
    - "Test status query before expanding traffic"
~~~

This is an illustrative template, not a mandatory schema. Risk levels, approvers, and statuses must conform to organizational taxonomy and governance tooling. Do not treat placeholder names, statuses, or dates as an approved decision.

### Sample Action Log

| ID | Action | Owner | Due | Closure Evidence | Status |
|---|---|---|---|---|---|
| A-01 | Add reconciliation runbook | Service team | Agreed date | Runbook reviewed and rehearsed | Open |
| A-02 | Configure pending transaction alert | Operations | Agreed date | Alert test reaches right on-call responder | Open |
| A-03 | Confirm risk acceptance threshold | Business owner | Agreed date | Approved decision record | Open |

Each action needs one ultimately accountable owner, even when multiple teams execute. Upon completion, attach evidence such as test results, runbook links, access confirmations, or approval minutes. Do not close actions simply because a meeting occurred or an email was sent.

### When to Close a Disagreement

Close when:

- The decision question is answered or converted into a clear conditional decision.
- An authorized individual approved within policy limits.
- Residual risks and controls are recorded.
- Actions carry owners, due dates, and verification criteria.
- Accountable parties received and understood the decision.
- Review date or re-evaluation triggers are defined.

If a decision permits continuation only for a bounded window, records must stay monitored and trigger re-review on the set date or condition. "Closing a disagreement" does not mean the risk vanished forever.

## 10. Preventing Recurring Disagreements

Many disagreements repeat because root causes go unaddressed. For instance, teams keep arguing over alert ownership because the service catalog lacks an on-call owner field, or debate risk ratings without a shared taxonomy.

Organizations can curb recurrence by:

- Maintaining a service catalog with clear owners, dependencies, support models, and contact channels.
- Standardizing definitions of criticality, incident severity, risk ratings, and ORR statuses.
- Publishing decision-authority matrices, risk-acceptance limits, and escalation paths.
- Baking on-call duties, alert routing, runbooks, and rollback into service completion criteria.
- Storing decision records and action logs in a searchable location across teams.
- Reviewing recurring disagreements during post-incident reviews and ORR retrospectives.
- Updating processes when teams, platforms, vendors, or business requirements change.

Process metrics—such as time from logging to decision, overdue actions, accepted risks awaiting re-review, or repeated ownership disputes—help locate governance bottlenecks. Never use these metrics to pressure rapid closure via unsupported decisions.

## Conclusion

Disagreements over operational risk or responsibility require a transparent process: clarify the question, separate evidence from assumptions, assess impact, pinpoint proper authority, select controls, and record decisions. When a group lacks authority or expertise to conclude, escalation must route the issue to the right accountable role.

In an Operational Readiness Review, unresolved disagreements must surface as trackable risks or blockers. Risk-acceptance decisions require approvers, conditions, owners, and review dates. This approach keeps cross-team coordination clear, protects users, and maintains operational accountability across the service lifecycle.
