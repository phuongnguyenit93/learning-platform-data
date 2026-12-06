# Identifying Authority for Residual Risk Acceptance

Before moving a service into production, an Operational Readiness Review (ORR) may uncover areas that are not fully met: restore tests miss targets, failover has not been rehearsed, an alert lacks an escalation path, capacity headroom is tight, or a dependency lacks an alternative plan. Project teams may propose remediation, yet sometimes additional time is needed to finish it. At that point, the organization must decide whether to deploy with the remaining risk or delay.

**Residual risk acceptance** is a deliberate decision by an authorized individual or governance tier after understanding that risk persists even though existing controls are applied. This decision confirms that the organization temporarily or long-term accepts the likelihood and consequences of an adverse outcome within a specific scope, set of conditions, and timeframe. Technical practitioners can assess, propose, and provide evidence; acceptance authority must belong to the appropriate risk owner or delegated authority per policy.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, risk decisions are part of confirming a service is operationally ready. The module focuses on ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response; hence residual risk may relate to recoverability, data loss, detection, on-call coverage, vendor dependencies, security/access, or incident-handling capacity. ORR must clarify who owns the risk, who holds acceptance authority, which limits apply, and what evidence demonstrates acceptance conditions remain intact.

## 1. What Is Residual Risk?

Risk is commonly described via the relationship between cause, unwanted event, and consequence. A useful phrasing:

> Because of **[cause/condition]**, **[risk event]** may occur, leading to **[consequences for service, data, customers, or organization]**.

Example:

> Because the database replica runs asynchronously and promotion has not been rehearsed under high replication lag, failover may lose unreplicated transactions, leading to ledger discrepancies and recovery times exceeding committed RPO.

### 1.1. Inherent Risk, Current Risk, and Residual Risk

- **Inherent risk:** risk prior to accounting for controls.
- **Current risk:** risk in the present state, after accounting for operating controls.
- **Residual risk:** risk remaining after treatments are implemented or accounted for.
- **Target risk:** expected risk level after completing selected treatment actions.

Organizations may use varying terminology. What matters is stating clearly which state is being evaluated and which controls are genuinely operating. Do not credit a control in residual risk if it is only planned and not yet deployed or verified.

### 1.2. Residual Risk Does Not Mean the Defect Is Fixed

A control may lower probability or impact without eliminating risk entirely. For example, daily backups reduce the chance of total data loss, yet without restore testing, data recoverability within RTO remains unproven. If the organization accepts this portion of risk for a defined period, that is conditional risk acceptance; control status must still reflect reality.

### 1.3. Residual Risk Must Have an Owner

The person implementing a control is not necessarily the person accountable for the risk. The risk owner must have sufficient understanding and authority to weigh impacts against service or organizational objectives. If risk spans multiple services, datasets, business units, or customers, assign appropriate ownership rather than defaulting to the technical lead.

## 2. Distinguishing Risk Owner, Control Owner, and Approver

Quality decisions separate the person accountable for risk from the people executing work.

| Role | Primary Responsibility | Example |
|---|---|---|
| Risk owner | Accountable for the risk, selecting treatment, and tracking residual risk | Service Owner or delegated Business Owner |
| Control owner | Designs, operates, and provides control evidence | Platform team operating backups/monitoring |
| Action owner | Executes specific remediation tasks | DBA completing restore exercise |
| Risk assessor | Analyzes likelihood, impact, uncertainty, and residual exposure | SRE/security/data specialist |
| Recommender | Presents options and recommendations based on evidence | Technical Lead/ORR facilitator |
| Approver/accepting authority | Approves within delegated limits | Risk authority per risk tier or delegation matrix |
| Independent reviewer | Checks completeness, conflicts of interest, and decision basis | Risk, security, compliance, or assurance reviewer |

One individual may hold multiple roles for low risks if policy permits. For major risks or conflicts of interest, separate proposers/implementers from approvers. Personnel evaluated on delivery KPIs should not expand their own authority to accept out-of-limit risks just to hit a release date.

### 2.1. The Risk Owner Is Not Always the Authorized Signatory

The risk owner is responsible for managing risk within their assigned scope. If the risk level exceeds delegated limits, the risk owner must escalate the package to a higher authority. A risk owner signing off on a risk does not automatically make the decision valid if policy requires approval at another level.

### 2.2. Subject-Matter Experts Provide Assessments, Not Final Authority

SREs can confirm failover failure probabilities; Data Owners can assess transaction loss exposure; Security can analyze threat exposure; Legal/Compliance can clarify mandatory obligations. These assessments are vital inputs. The risk acceptor must weigh these perspectives and hold authority over the accepted consequences.

## 3. Determining Risk Acceptance Authority

Authority must be defined before an exception arises in ORR. Do not wait until the review meeting to debate who has signing authority.

### 3.1. Based on Policy and Delegated Authority

Consult official organizational governance sources, such as:

- Enterprise risk management policy.
- Technology/operational risk policy.
- Security exception or vulnerability acceptance policy.
- Data governance/privacy policy.
- Business continuity/disaster recovery policy.
- Change/release governance and production readiness policy.
- Delegation of authority or risk approval matrix.
- Applicable contracts, SLAs, or legal requirements.

Do not invent job titles or risk/financial limits if the organization has not specified them. When clear policy or delegation is missing, the appropriate status is escalation/authority verification—not assuming the Service Owner can accept any risk.

### 3.2. Factors Determining Approval Level

Authority typically depends on:

- Severity and blast radius.
- Potential impact on customers, data, or multiple services.
- Recovery difficulty and irreversibility.
- Security, privacy, or compliance risk.
- Financial, contractual, and reputational impact.
- Degree of deviation from risk appetite/tolerance.
- Required independence of approval.
- Conditions or duration of the exception.

A risk may have low probability yet massive consequence, such as irreversible data loss. Do not rely solely on average scores to determine approval tiers.

### 3.3. Reference Authority Matrix

The table below illustrates tiering; replace it with actual organizational policies and titles.

| Risk Scope | Assessor/Proposer | Reference Review/Acceptance Tier |
|---|---|---|
| Low, confined to one service, easily reversible | Technical Lead/Control Owner | Service Owner within delegated limits |
| Medium, affects SLO or one critical workflow | SRE/Service Owner/Domain Owner | Service Owner or Technology Risk Owner per delegation |
| High, may affect multiple services/customers or data recovery | Technical, Data, Security, and Business owners | Technology/Business Risk Authority per policy |
| Very High, potential major data loss, security breach, or obligation breach | Domain owners and independent risk reviewer | Designated executive tier/committee; may require legal/compliance review |
| Non-waivable under law, contract, or mandatory policy | Legal/Compliance/Security identifies obligation | Cannot be accepted via routine risk waiver; must satisfy requirement or stop/change scope |

Do not use this illustrative table as an official approval matrix. Each organization must specify real role/group names, thresholds, risk types, and escalation paths.

### 3.4. Verifying Authority at Decision Time

Before acceptance, verify:

- The approver currently holds the authorized role.
- Delegation is active and covers this risk type.
- The risk level sits within the signatory's limits.
- Approval has not expired or been revoked.
- The approver has no unresolved conflicts of interest.
- Additional approvals exist if policy requires multi-party sign-off.

An email agreement or verbal remark in a meeting does not replace an auditable decision record when policy requires formal approval systems.

## 4. Risk Appetite, Tolerance, and Acceptance Criteria

Authorized decision makers need to know what risks the organization is willing to accept and within what bounds.

- **Risk appetite:** overall level and types of risk an organization is willing to pursue/accept to achieve objectives.
- **Risk tolerance:** acceptable variation or deviation around an objective.
- **Risk capacity:** maximum risk an organization can bear without threatening survival or core obligations.
- **Acceptance criteria:** specific conditions under which a risk may be accepted in a decision.

### 4.1. Translating Principles into Measurable Criteria

Examples for a service:

- Maximum RTO approved by Business Owner.
- Maximum RPO by data class.
- Availability/latency SLOs and error budget burn limits.
- Time to detect and acknowledge incidents.
- Maximum backlog age or data reconciliation deadline.
- Limit on affected tenants/regions.
- Maximum duration for an unresolved exception.

Thresholds must come from actual business impact analyses, service tiers, contracts, and policies. Do not invent a universal number for all services.

### 4.2. Unacceptable Risks

Certain obligations or controls may be mandatory and ineligible for routine risk acceptance—for instance, legal mandates, contractual terms, data protection regulations, safety controls, or explicitly prohibited policies. When such risks arise, consult the appropriate Legal/Compliance/Security authority and meet the requirement, adjust scope, or halt the release per procedure.

Do not use "Business accepts the risk" to legitimize violating mandatory obligations.

### 4.3. Acceptance Must Have Boundaries

A sound decision defines:

- Specific risk level and consequences accepted.
- In-scope services/environments/regions/tenants/versions.
- Operating conditions and guardrails to maintain.
- Effective start and expiration times.
- Person monitoring risk indicators.
- Triggers forcing reassessment or service halt.
- Mitigation actions and completion dates.

Do not accept vague statements like "accept operational risk during early phase" without scope, conditions, and duration.

## 5. Assessing Residual Risk Before Submission

Approvers need a clear package explaining what could still go wrong.

### 5.1. Writing the Risk Statement

A risk statement should contain:

1. **Asset/objective:** service, data, workflow, or commitment to protect.
2. **Cause/condition:** current cause or weakness.
3. **Risk event:** adverse event that could occur.
4. **Consequence:** impact on users, data, uptime, finances, or obligations.
5. **Scope:** environment, region, tenant, version, and timeframe.

Avoid writing "high risk due to missing tests." Write concrete events and consequences so approvers understand what they are accepting.

### 5.2. Evaluating Likelihood and Impact

Likelihood may rely on:

- Incident frequency or history.
- Complexity and number of dependencies.
- Extent of verified controls.
- Telemetry status and detectability.
- Load conditions, failure modes, and recurrence potential.

Impact may cover:

- Customer/user impact.
- Service availability and SLOs.
- Data loss, corruption, duplication, or confidentiality.
- Business operations and revenue.
- Contractual/regulatory obligations.
- Recovery effort, RTO/RPO, and blast radius.
- Safety, trust, and reputation.

State the scoring methodology and assumptions. Do not present a score as objective fact if underlying data is merely qualitative estimation.

### 5.3. Accounting for Control Effectiveness

For each control, record status:

- Designed: newly designed.
- Implemented: deployed.
- Operating: actively running.
- Tested: verified by test.
- Effective: evidence shows likelihood/impact reduced as expected.

An unrehearsed runbook cannot count as a proven effective control. An alert rule without routing verification does not guarantee on-call notification.

### 5.4. Recording Uncertainty and Evidence Gaps

If data is missing to quantify likelihood, RPO, or blast radius, explicitly record uncertainty. Do not lower a risk score simply because incident history is empty. Missing telemetry can increase risk because the organization does not know whether incidents have occurred.

### 5.5. Defining Residual Risk and Target Risk

Document current risk after existing controls and target risk after remediation. Example:

| State | Description |
|---|---|
| Inherent | If primary database is lost, transactions may be lost and workflows interrupted |
| Current | Async replica, backups, and replication-lag alerts exist; promote under partition not rehearsed |
| Residual | Risk remains of promoting a stale replica or split-brain if fencing is unverified |
| Target | Fencing tests, promotion gates, and reconciliation exercises completed; residual risk drops per evidence |

Do not record target risk as if already achieved while actions remain pending.

## 6. Evaluating Treatment Options Before Acceptance

Risk acceptance is only one option among several. Proposers must present alternatives and rationale.

| Option | Meaning | Example |
|---|---|---|
| Avoid | Avoid the risk-generating activity | Do not enable feature or release service until control passes |
| Mitigate/Reduce | Lower likelihood or impact | Add alerts, limit blast radius, rehearse restore |
| Transfer/Share | Shift or share part of impact via contract/insurance/vendor | Support contract or service agreement; organization retains remaining accountability |
| Accept | Accept residual risk within clear bounds and conditions | Allow release with degraded mode and remediation deadline |
| Defer | Postpone decision or activity to gather further evidence | Await restore test or security assessment |

Transfer does not eliminate organizational accountability. Vendor SLAs or insurance may aid compensation/support but do not restore data or remove customer impact.

### 6.1. Comparing Options

The package should state:

- Cost and timeline for each option.
- Expected risk reduction and supporting evidence.
- Impact of not releasing.
- Impact of accepting.
- Reversibility and containment capability.
- Required dependencies or approvals.
- Legal/contractual implications, if any.

Do not present only the option the project team prefers. Acceptors need visibility into feasible options and trade-offs.

## 7. Conditions for Accepting Residual Risk

An accountable acceptance decision normally requires all of the following:

1. Specific risk statement and clear scope.
2. Evidence of current state, existing controls, and remaining gaps.
3. Assessed likelihood, impact, uncertainty, and residual exposure.
4. Considered avoid/mitigate/transfer/defer alternatives.
5. Identified risk owner.
6. Approver with the appropriate level of authority.
7. No violation of mandatory obligations or waiver-prohibited policies.
8. Defined guardrails, triggers, and stop conditions.
9. Assigned remediation/monitoring owner and deadline.
10. Defined acceptance term or review schedule.
11. Approval and rationale stored in an auditable system.
12. Impacted parties informed per policy.

### 7.1. Conditional Acceptance

Some cases may permit release under conditions such as:

- Opening only to a restricted cohort/tenant/region.
- Disabling risky features or operations.
- Capping concurrency/traffic or enabling degraded mode.
- Heightened monitoring and on-call support during launch windows.
- Tested rollback/kill switches.
- Completing remediation before a specific date.
- Halting rollout if risk indicators breach thresholds.

Conditions must be verifiable. Do not write "monitor closely" without specifying metrics, observers, cadence, and actions when thresholds breach.

### 7.2. Temporary vs. Indefinite Acceptance

For remediable gaps, favor acceptance with an expiry date and remediation deadline. Indefinite acceptance is suitable only when permitted by policy, long-term justification is proven, and the risk owner conducts periodic reviews. Do not allow temporary exceptions to quietly become permanent.

### 7.3. Declining Acceptance

Authorized parties may reject acceptance if:

- Residual risk exceeds appetite/tolerance or authority limits.
- Consequences may be irreversible or unquantifiable.
- Evidence is insufficient to understand scope.
- Mandatory controls are unmet.
- Containment, monitoring, or recovery paths are absent.
- Action owners/deadlines are infeasible.
- Conflicts of interest or non-independent approvals exist.

When declining, record the next path: remediation, deferral, scope reduction, or no-go.

## 8. Boundaries That Must Not Be Crossed

Risk acceptance is not a license to ignore every control. Explicitly check:

- Mandatory legal or regulatory requirements.
- Contractual/SLA clauses or customer commitments.
- Security policies and data-handling restrictions.
- Safety requirements or non-waivable controls.
- Delegated authority and budget/risk limits.
- Data protection, retention, and notification mandates.

If unsure whether a requirement can be waived, request confirmation from Legal/Compliance/Security authority first. Do not unilaterally turn non-compliance into routine residual risk.

## 9. Risk Acceptance Approval Workflow in ORR

A consistent workflow keeps decisions auditable and prevents them from getting lost between meetings.

```mermaid
flowchart TD
    A[ORR identifies a gap] --> B[Write risk statement and scope]
    B --> C[Collect evidence and assess residual risk]
    C --> D[Identify mandatory requirements and authority]
    D --> E{Can this risk be accepted?}
    E -->|No / unclear| F[Escalate, remediate or no-go]
    E -->|Yes| G[Compare treatment options]
    G --> H[Prepare conditions, expiry and monitoring]
    H --> I[Submit to authorized risk owner]
    I --> J{Approved within delegation?}
    J -->|No| F
    J -->|Yes| K[Record acceptance and notify owners]
    K --> L[Monitor indicators and complete remediation]
    L --> M{Trigger, expiry or material change?}
    M -->|Yes| N[Reassess and renew, reduce or close]
    M -->|No| L
```

### 9.1. Step 1 — Record the Gap

The ORR facilitator logs the criterion ID, status, evidence, and reason unmet. Do not change FAIL to N/A or PASS to avoid escalation.

### 9.2. Step 2 — Describe the Risk

The Service Owner and domain owners draft the risk statement, scope, impact, likelihood, and residual risk. Explicitly note unknowns and assumptions.

### 9.3. Step 3 — Identify Mandatory Requirements

Security, Legal, Compliance, Data Owners, or control owners confirm whether the gap can be accepted or involves non-waivable requirements.

### 9.4. Step 4 — Compare Treatment Options

Present pre-release remediation, scope reduction, temporary mitigation, deferral, or acceptance. Quantify timelines and impacts where possible.

### 9.5. Step 5 — Determine Authority

Match the risk rating against the delegation matrix. If it exceeds authority limits, escalate to a higher approval tier. Do not split a large risk into multiple small exceptions to stay below thresholds.

### 9.6. Step 6 — Submit Package and Record Decision

The acceptor reviews the risk package, probes if evidence is insufficient, and approves, rejects, or returns for more information. Record actor, role, timestamp, conditions, expiry, and references.

### 9.7. Step 7 — Implement Conditions and Monitor

Action owners execute guardrails and remediation. Control owners supply evidence. Risk owners monitor indicators and report if acceptance conditions cease to hold.

### 9.8. Step 8 — Close or Reassess

Once remediation finishes, retest controls and update residual risk. Upon expiry or triggers, the risk owner must seek authorized renewal, narrow scope, stop operations, or close the exception.

## 10. Reference RACI for Risk Decisions

RACI must be tailored to organizational structure and policy.

| Activity | Service Owner | Technical/Control Owner | Risk Authority | Security/Data/Legal | ORR Facilitator |
|---|---|---|---|---|---|
| Identify gap | A | R | I | C | R |
| Collect evidence | A | R | I | C | C |
| Technical assessment | A | R | I | C | C |
| Assess mandatory obligations | C | C | I | A/R per domain | I |
| Propose treatment | A/R | R | C | C | C |
| Accept within authority limit | R or A per delegation | C | A/R | C or A if policy requires | I |
| Monitor conditions | A | R | I | C | C |
| Close exception | A | R | I | C | C |

In the table, `R` is Responsible, `A` is Accountable, `C` is Consulted, and `I` is Informed. Never leave multiple people appearing to hold final approval authority when governance requires a single clear authority.

## 11. Risk Acceptance Submission Package

Approvers need a concise yet well-substantiated information package.

### 11.1. Package Components

- Risk ID, criterion/gap ID, and discovery date.
- Service, release, environment, region, tenant, and data scope.
- Risk statement and affected business objectives.
- Inherent/current/residual risk along with assessment methodology.
- Existing controls, missing controls, and effectiveness evidence.
- Uncertainty, assumptions, and evidence gaps.
- Likelihood, impact, blast radius, and worst credible outcome.
- Relevant risk appetite/tolerance or policy thresholds.
- Mandatory/legal/contractual checks.
- Treatment options and rationale for proposing acceptance.
- Acceptance conditions, guardrails, and stop triggers.
- Risk owner, action owner, control owner, and approver.
- Expiry date, review cadence, and remediation deadline.
- Communication plan and evidence references.

### 11.2. Frame Around the Decision Required

The top of the package should state clearly what the authorized party is being asked to decide: allowing a cohort release for 14 days, accepting an RPO gap for one data class, or accepting an alert coverage gap while alternative monitoring runs. Do not force approvers to hunt for the decision across pages of technical notes.

### 11.3. State the Worst Credible Outcome

Present severe yet plausible consequences—neither exaggerating extreme hypotheticals nor showing only rosy scenarios. For data risks, state the volume/type of transactions potentially affected and detection methods. For availability risks, specify affected operations, duration, regions, and customer segments.

## 12. Conditions, Triggers, and Expiry After Acceptance

Acceptance must be actively governed throughout its validity period.

### 12.1. Monitoring Indicators

Select indicators tied directly to the risk:

- SLI/SLOs and error budget burn.
- Replication lag, backup freshness, and restore readiness.
- Queue oldest age, backlog, DLQ, and processing rate.
- Alert coverage, notification delivery, and acknowledgment time.
- Capacity headroom, saturation, and dependency errors.
- Vulnerability exposure or privileged access state.
- Vendor availability, quotas, and support entitlements.
- Remediation progress and overdue action counts.

Each indicator needs an owner, dashboard/source, threshold, review cadence, and breach action.

### 12.2. Reassessment Triggers

Reassess immediately when:

- Risk indicators breach guardrails.
- Incidents or near misses show higher likelihood/impact than expected.
- Scope, traffic, tenants, regions, or data classes change.
- Architecture, dependencies, or controls change.
- Evidence shows controls are not operating as assumed.
- Policy, regulations, contracts, or risk appetite change.
- Owners or approvers change.
- Acceptance nears expiry or remediation slips.

### 12.3. Expiry and Renewal

Renewals require updated evidence and residual risk reassessment. Do not auto-renew simply because an action owner has not finished. Escalate if renewal exceeds authority limits or total exception duration surpasses policy allowances.

### 12.4. Closure Conditions

A risk acceptance can be closed when:

- Remediation finishes and controls are verified.
- The risk no longer exists due to controlled scope/architecture changes.
- The service or feature is retired.
- The risk is validly transferred and a new owner assumes accountability.

Record closure evidence, updated residual risk, and status of any remaining actions. Do not close merely because the expiry date arrived.

## 13. Example: Accepting Risk of an Incomplete Restore Test

A service uses a managed database. Backups are configured and the provider reports successful jobs, yet the team has not run a restore exercise in a production-like configuration.

### 13.1. Risk Statement

Because end-to-end restore is unverified, if the database becomes corrupted or requires recovery after an operational error, data may fail to recover within committed RTO/RPO, disrupting workflows and impacting customers.

### 13.2. Evidence and Uncertainty

- Backup policies and retention are configured.
- Provider backup jobs report success.
- Encryption/access policies are verified.
- No restore exercise has measured duration or verified consistency.
- Access to backups during a production identity-provider outage is unproven.

### 13.3. Treatment Options

- Delay release until the restore exercise passes.
- Run restore testing in sandbox first, then controlled testing with representative data.
- Limit release/cohort and heighten monitoring briefly.
- Accept temporarily if policy allows and Business/Risk Authority understands the consequences.

### 13.4. Conditions if Accepted

- Acceptance carries a short policy-compliant expiry date.
- Backup owner verifies jobs/retention daily.
- Restore exercise has an assigned action owner and concrete deadline.
- Do not expand data volume/tenants before the test passes if that is an approved guardrail.
- Incident runbooks and provider contacts are in place.
- If backup jobs fail or evidence goes stale, trigger escalation and evaluate pausing rollout.

Backup/restore controls cannot be marked PASS merely because an exception was accepted. Control status and risk acceptance must be tracked separately.

## 14. Example: Accepting Capacity Limits During Rollout

A service has been load-tested at current traffic levels but has not proven sufficient headroom for expected peaks. Business wants to release early to a limited tenant group.

The package must state:

- Baseline traffic, peak forecast, and load test evidence.
- Bottlenecks: CPU, DB connections, queues, provider quotas, or network.
- SLI/latency/error rates across load levels.
- Maximum permitted cohort/traffic share.
- Autoscaling limits and downstream capacity.
- Kill switch/rollback and on-call owners during the launch window.
- Thresholds for automatically pausing rollout.
- Criteria for cohort expansion and deadline to complete capacity testing.

The risk owner may accept a limited rollout if authority policy permits and guardrails are measurable. If peak demand could exceed capacity even in the first cohort or downstream dependencies lack protection, the right decision may be defer/no-go.

## 15. Example: Unverified Alert/On-Call Risk

A service has error-rate alert rules but has not rehearsed notifications to primary/secondary on-call. This is a detection/response risk: incidents could drag out because accountable responders never receive alerts.

Before submitting acceptance, verify:

- Do alert rules fire properly on test events?
- Does the routing matrix point to the right service owners?
- Are primary and secondary schedules staffed?
- Does the notification provider provide receipt/ack evidence?
- Can on-call responders open the runbook with their permissions?
- Are fallback channels and escalation paths present?

If only the drill is missing while components were verified individually, a short-term acceptance paired with an end-to-end exercise before a fixed date may be proposed if policy allows. If there is no on-call owner or alerts route nowhere, this is a severe gap unsuitable for acceptance in critical production.

## 16. Risks Spanning Multiple Domains

Residual risk frequently crosses team boundaries. Identify who holds acceptance authority for each type of consequence.

| Domain | Residual Risk Example | Parties Needed |
|---|---|---|
| Reliability/availability | Unmet SLO, untested failover, single-point dependency | Service Owner, SRE, Business Risk Owner |
| Data | Unproven RPO, incomplete reconciliation | Data Owner, DBA, Business Owner |
| Security | Broad credential scope, patch gap, incomplete access review | Security/Risk Authority, System Owner |
| Privacy/compliance | Unassessed data flow or unclear retention | Privacy/Legal/Compliance and Data Owner |
| Capacity/performance | Untested peak load, low provider quota | Service Owner, Platform Owner, Business Owner |
| Vendor/contract | Unclear support entitlement/renewal/exit | Procurement/Legal, Vendor Owner, Service Owner |
| Operations | Missing runbooks, unrehearsed on-call, unclear owner | Operations Manager, Service Owner, Incident Management |

One individual may accept operational risk without holding authority to accept legal or privacy risk. Domain-specific approvals must be collected prior to the final decision.

## 17. Risk Aggregation and Cumulative Risk

Multiple small exceptions can combine into major aggregate risk. For example, individual services might each accept missing a backup test, yet if all critical services share one backup platform without a restore exercise, risk concentrates at the platform tier.

When assessing:

- Group risk records by shared dependency/failure domain.
- Check whether multiple exceptions share the same control owner or remediation resource.
- Examine total exposure by tenant, region, data class, and business process.
- Avoid splitting one risk into multiple small tickets to stay under approval thresholds.
- Escalate when cumulative exposure exceeds appetite even if individual exceptions sit within limits.

Risk registers should link service risks to platform/enterprise risks rather than storing isolated tickets alone.

## 18. Audit Trail and Decision Evidence

An acceptance decision must be reconstructible months later or after owners change.

### 18.1. What Must Be Retained

- Risk ID and links to ORR criteria/gaps.
- Risk statement, scope, and assessment version.
- Evidence references and limitations.
- Existing controls and residual risk.
- Treatment options considered.
- Risk appetite/tolerance and authority references.
- Proposer, reviewer, approver, and roles at decision time.
- Decision: accept/reject/defer/return.
- Conditions, guardrails, expiry, review date, and remediation deadline.
- Notifications to owners/stakeholders.
- History of reassessments, extensions, escalations, and closure.

### 18.2. Integrity and Access Control

Store decisions in an organization-approved risk/exception/change management system. Restrict edit/delete rights, retain version history, and link RBAC-protected evidence. Do not store secrets, tokens, or unnecessary sensitive data in risk records.

### 18.3. Verbal Agreement Is Insufficient

If a decision is made on an incident bridge or emergency call, document actors, timestamp, rationale, and authority basis as soon as possible, then complete the formal record per policy. Never assume "ok, go ahead" in chat constitutes full approval for every action.

## 19. Example Risk Acceptance Record

```yaml
risk_acceptance:
  risk_id: RISK-ORR-[identifier]
  related_service: "[service name]"
  related_criterion: "[ORR criterion ID]"
  release: "[release/version]"
  scope:
    environments: [production]
    regions: ["[approved regions]"]
    tenants_or_cohorts: ["[approved scope]"]
  risk_statement:
    cause: "[condition/control gap]"
    event: "[what may happen]"
    consequence: "[service/data/business impact]"
  assessment:
    inherent_level: "[method and rating]"
    current_controls:
      - "[implemented and evidenced control]"
    residual_level: "[method and rating]"
    uncertainty: ["[known evidence limitation]"]
    worst_credible_outcome: "[credible impact]"
  treatment:
    options_considered:
      - avoid: "[option and consequence]"
      - mitigate: "[option and residual effect]"
      - transfer_or_share: "[option and remaining responsibility]"
      - defer: "[option and delivery impact]"
    proposed: accept_with_conditions
  acceptance:
    status: pending  # accepted | rejected | deferred | expired | closed
    risk_owner: "[role/team]"
    authorized_by: "[authorized role/identity]"
    authority_reference: "[delegation/policy reference]"
    decision_at: "[UTC timestamp]"
    expires_at: "[UTC timestamp]"
    rationale: "[why this residual risk is within approved tolerance]"
    conditions:
      - "[guardrail or scope limitation]"
    stop_triggers:
      - "[measurable trigger and required response]"
  actions:
    - id: ACT-001
      description: "[remediation]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      evidence_required: "[verification]"
      status: open
  monitoring:
    indicator: "[metric/dashboard/source]"
    threshold: "[approved threshold]"
    review_cadence: "[cadence]"
    reviewer: "[risk owner/delegate]"
  evidence:
    - "[restricted evidence reference]"
  reassessment_triggers:
    - "[incident, scope change, control failure or expiry]"
```

This is a reference metadata template, not a schema for a specific risk management platform. Replace ratings, roles, approval states, and fields with official taxonomy/policy values. Do not populate `accepted` before authorized approval is actually recorded.

## 20. Sample Agenda for a Risk Acceptance Review Meeting

1. State the decision needed and deadline.
2. Confirm service, release, scope, and relevant ORR criteria.
3. Present risk statement and business impact.
4. Review evidence, current controls, uncertainty, and residual rating.
5. Confirm mandatory obligations and waiver limits.
6. Compare treatment options and recommendations.
7. Confirm risk owner, authority, and required independent review.
8. Lock conditions, monitoring, expiry, action owner, and deadline.
9. Approve/reject/defer or request additional evidence.
10. Record the decision and notify stakeholders.

The review should not merely rubber-stamp a list of exceptions. Approvers must have the opportunity to question assumptions, consequences, scope, and alternatives.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Technical lead accepts all risks unilaterally | Decision exceeds authority and business accountability | Determine risk owner/authority per delegation |
| Missing risk owner | No one tracks consequences or remediation | Assign owner before submitting for approval |
| Stating only a risk score | Approvers do not grasp event/consequences | Write risk statement, scope, and worst credible outcome |
| Counting unimplemented controls as active | Artificially low residual risk estimate | Distinguish designed/implemented/operating/tested/effective |
| Indefinite acceptance | Exceptions become permanent state | Set expiry, review cadence, and remediation deadline |
| Omitting alternative options | Approvers cannot compare trade-offs | Present avoid/mitigate/transfer/defer/accept |
| Using acceptance to skip mandatory obligations | Creates non-compliance | Verify Legal/Compliance/Security first |
| Splitting risks to evade limits | Cumulative risk exceeds appetite | Aggregate by shared dependency and failure domain |
| Chat approval without formal records | Unauditable and authority unverifiable | Store formal decision records |
| Missing triggers/monitoring | Unclear when acceptance ceases to be safe | Define indicators, thresholds, owner, and stop triggers |
| Auto-renewing because remediation slipped | Prolongs exposure without reassessment | Reassess and seek fresh approval at right tier |
| Closing risk at expiry | Risk persists without tracking | Revoke acceptance, remediate, or escalate upon expiry |

## 22. ORR Checklist for Residual Risk Acceptance Authority

Reviewers must verify:

1. Each gap has a risk statement describing cause, event, consequence, and scope.
2. Inherent/current/residual risks are distinguished with an assessment methodology.
3. Credited controls have status/evidence proving active operation.
4. Uncertainty, evidence gaps, and worst credible outcomes are stated.
5. Risk owner and control/action owners are identified separately.
6. Authority/delegation matrices provide appropriate roles and limits.
7. Approvers hold authority for the specific risk type and scope.
8. Independent/security/data/legal reviews are completed when policy requires.
9. Legal, contractual, and mandatory controls are not improperly waived.
10. Avoid, mitigate, transfer/share, defer, and accept options were weighed.
11. Acceptance specifies scope, conditions, guardrails, expiry, and reassessment triggers.
12. Monitoring indicators, thresholds, owners, and responses are defined.
13. Remediation actions have owners, deadlines, and required evidence.
14. Cumulative risk/shared dependencies are examined across the platform/service portfolio.
15. Approvals, rationale, and authority references reside in an auditable system.
16. Renewal, rejection, escalation, and closure processes are defined.
17. Stakeholders needing visibility into the risk are notified per policy.

Blockers to a decision include: unable to identify an authorized party; risk exceeds delegation limits; insufficient evidence to understand residual exposure; acceptance potentially violates mandatory obligations; missing guardrails/monitoring; or missing owner and remediation timeline. In those cases, escalate, remediate, reduce scope, or issue no-go per organizational governance.

## 23. Completion Criteria

A residual risk acceptance decision is sufficiently clear and auditable when an independent reviewer can answer:

- Which specific risk remains and which objective is affected?
- Which controls are deployed/verified, and what remains missing?
- What are the likelihood, impact, uncertainty, and worst credible outcome?
- Who is the risk owner and who holds acceptance authority per delegation?
- Is the risk within appetite/tolerance, and are any requirements non-waivable?
- How were treatment options compared?
- What are the conditions, scope, guardrails, expiry, and stop triggers?
- Who tracks indicators, remediation, and review dates?
- Where are approvals and evidence stored?
- What would trigger revocation, reassessment, or closure of the acceptance?

Accepting residual risk is an accountable governance decision, not a checklist status toggle. When the right risk owner and appropriate authority tier clearly understand evidence, consequences, boundaries, duration, and monitoring conditions, the organization can make transparent release decisions, preserve clear accountability, and continue reducing risk throughout production operations.
