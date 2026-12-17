# Finalizing an Improvement Plan

## Lesson Objectives

Upon completing this lesson, learners can:

- Explain the purpose of an improvement plan in information security risk governance and GRC.
- Consolidate data from the risk register, audits, control assessments, incidents, suppliers, and operational metrics.
- Analyze current state, identify gaps, and describe a verifiable target state.
- Prioritize initiatives based on risk, obligations, impact magnitude, dependencies, cost, and feasibility.
- Translate recommendations into objectives, initiatives, actions, milestones, resources, and acceptance criteria.
- Assign ownership, approval accountability, monitoring mechanisms, and escalation paths.
- Establish metrics to track progress, control effectiveness, and risk reduction outcomes.
- Finalize a plan ready for leadership review, execution, verification, and updating.

## 1. What Is an Improvement Plan?

**An improvement plan is a governance document translating verified issues, risks, and gaps into a coordinated set of objectives, initiatives, actions, resources, accountabilities, timelines, and outcome measures.** The plan helps the organization decide what must change, why it must change, who is accountable, in what order to execute, and what evidence proves the improvement is effective.

In information security risk governance, improvement needs arise from many sources: out-of-appetite risks, ineffective controls, audit findings, incidents, supplier assessments, obligation changes, recovery exercise results, or breached KRIs/KPIs/KCIs. These sources often describe different facets of the same underlying issue. The improvement plan must weave them into a coherent direction of action.

For instance, an organization discovers privileged accounts missed timely reviews, several accounts lack owners, and session logs are not centralized. Treating each finding as isolated tickets might patch individual symptoms yet miss the shared root cause: privileged access governance is under-designed. An improvement plan can target end-to-end privileged access lifecycle governance, then break into initiatives covering inventory, approvals, PAM/JIT, monitoring, reviews, and verification.

An improvement plan is not merely a to-do list. It must demonstrate links connecting issues, objectives, actions, and risk outcomes. Finishing tasks does not equate to improving security posture. For example, deploying a tool yet leaving critical assets uncovered or alerts unaddressed leaves risk intact.

## 2. Distinguishing the Improvement Plan from Other Plans

Governance documents may share common fields yet serve distinct purposes.

| Document Type | Purpose | Example |
|---|---|---|
| Improvement plan | Coordinates multiple changes to uplift a capability, control, or governance outcome. | Mature privileged access management capability over six months. |
| Risk treatment plan | Addresses one or more specific risks via avoid, mitigate, transfer/share, or accept. | Reduce administrative account compromise risk. |
| Corrective action plan | Remediates the root cause of a deviation or occurred finding. | Fix missed access review workflow and prevent recurrence. |
| Project plan | Manages scope, schedule, resources, dependencies, and deliverables of one project. | Deploy PAM platform. |
| Remediation tracker | Tracks individual findings or remediation tasks. | List of overdue vulnerabilities and assignees. |
| Business continuity/DR plan | Sustains or restores operations during disruptions. | Identity service recovery plan. |

An improvement plan may encompass multiple risk treatment plans, corrective actions, and project plans. Link documents together rather than duplicating info and spawning inconsistent versions.

For example, an audit finding on missing access approval evidence may require a corrective action. If root causes involve IAM processes, ticketing systems, and owner accountability, fold those actions into an access governance improvement initiative. If the initiative requires deploying a new platform, an IT project manages technical delivery.

## 3. Starting from Verified Evidence and Issues

A sound plan starts by accurately understanding the current state. Never place a solution into the plan simply because a tool or approach is trendy.

### Input Information Sources

| Source | Information to Extract | Questions to Answer |
|---|---|---|
| Risk register | High risks, out-of-appetite risks, owners, residual risks, and treatment plans. | Which risks need reduction or decisions? |
| Audit findings | Unmet criteria, evidence, causes, and recommendations. | Which gaps were independently verified? |
| Control assessment | Control design, operation, scope, and exceptions. | Which controls are missing or ineffective? |
| Incident/near miss | Causes, impacts, response, and post-incident actions. | What must change to reduce recurrence? |
| KRIs/KPIs/KCIs | Trends, threshold breaches, data quality, and outcomes. | Which capabilities or risks are deteriorating? |
| Vulnerability/configuration review | Assets, vulnerabilities, drift, and age. | Which weaknesses need exposure-based treatment? |
| IAM/PAM review | Permissions, accounts, SoD conflicts, and recertification results. | Which rights exceed need or lack accountability? |
| Vendor assessment | Obligations, findings, SLAs, and subprocessor dependencies. | Which third-party risks need handling? |
| BIA/DR exercise | MTPD, RTO, RPO, and recovery outcomes. | Which recovery capabilities miss targets? |
| Regulatory/contract review | Obligations, deadlines, and requirement changes. | Are there compliance gaps to prioritize? |
| Business feedback | Friction, bottlenecks, and change needs. | Which behaviors or processes hinder controls? |

### Verifying Information Quality

Before adding issues to the plan, verify:

- Is the source reliable and current?
- Is the scope of assets, data, units, and timeframe clear?
- Is the finding verified or merely a hypothesis?
- Are there duplicate records or multiple findings sharing one root cause?
- Were risk levels and impacts evaluated consistently?
- Do owners, audit, and engineering hold differing views?
- Are there mandatory obligations or statutory deadlines needing immediate priority?

Where information is incomplete, document assumptions, verifiers, and deadlines. Never treat an assumption as established fact just to finish a table.

### Distinguishing Symptoms from Root Causes

One issue can generate many symptoms. For example, many overdue access revocation tickets might stem from HR failing to emit staff transfer events promptly, IAM lacking automated integration, or owners lacking review accountability. Merely adding headcount to close tickets clears short-term backlog without removing the root cause.

Use iterative "why" questioning, process analysis, causal diagrams, or incident data reviews to uncover root causes. Conclusions must rest on evidence and receive confirmation from process-knowledgeable owners.

## 4. Defining Current State and Target State

A plan must articulate the gap between where the organization stands today and where it aims to reach.

### Describing Current State

Current state should cover:

- Active processes, policies, and roles.
- Tools, systems, assets, and coverage scope.
- Execution levels and operating evidence.
- Current measurements and trends.
- Inherent risks, existing controls, and residual risks.
- Constraints in staffing, skills, budget, and suppliers.
- Exceptions, bottlenecks, and dependencies.

Avoid vague lines like "processes are poor." Describe observable facts, such as "35% of sampled privileged accounts lack confirmed owners; IAM does not yet cover two critical apps; last quarter's review records lack revocation decisions for several unnecessary permissions."

### Describing Target State

Target state must be concrete, verifiable, and linked to governance outcomes. Example:

"All in-scope privileged accounts have confirmed owners, follow authority-matrix approvals, enforce MFA and suitable session management; temporary permissions carry expiration dates; periodic reviews complete on schedule with retained evidence."

This statement conveys scope, outcomes, and required evidence. Quantitative targets can follow once baselines are verified.

### Gap Analysis

| Component | Current State | Target State | Gap |
|---|---|---|---|
| Policy | Scattered rules, some outdated content. | Policies approved, with owners and review cycles. | Lacks unified standards and version control. |
| Process | Email approvals, hard to trace. | Workflows with routing, authority, and decision history. | Lacks digital workflows and stage gates. |
| Technology | Incomplete IAM coverage. | Critical accounts and rights centrally managed or equivalently controlled. | Lacks integration and visibility. |
| People | Owners unclear on duties. | Owners guided and fulfilling periodic responsibilities. | Lacks role-based training and reminders. |
| Measurement | Manual reporting, inconsistent definitions. | KPIs/KRIs/KCIs have formulas, sources, and thresholds. | Lacks metric catalog and data quality checks. |
| Evidence | Records scattered across locations. | Evidence carries references, access rights, and retention periods. | Lacks central repo or evidence governance rules. |

Gaps must link to root causes and risks. Not every difference between today and the desired state warrants equal priority.

## 5. Defining Improvement Objectives

Improvement objectives must describe the change the organization seeks to achieve, not merely the activities to perform.

### Using SMART Objectives

- **Specific:** concrete regarding capability, scope, or outcome.
- **Measurable:** equipped with measurement and evidence.
- **Achievable:** feasible given resources and dependencies.
- **Relevant:** tied to risks, obligations, or business objectives.
- **Time-bound:** carries deadlines or milestone dates.

Poor example: "Improve access management."

Clearer example: "Within two quarters, assign owners for all privileged accounts across in-scope critical systems, onboard accounts into approval and periodic review workflows, and verify via IAM reports and live permission sampling."

### Distinguishing Objectives, Initiatives, and Actions

| Level | Meaning | Example |
|---|---|---|
| Strategic objective | Overall desired outcome. | Reduce unauthorized access risk on critical systems. |
| Improvement initiative | Coordinated change bundle achieving objective. | Establish end-to-end lifecycle governance for privileged access. |
| Workstream | Specialized or dependency-bound sub-track. | Policy & process; IAM/PAM; monitoring; training. |
| Action/task | Concrete task with owner and deadline. | Inventory administrative accounts and confirm owners. |
| Deliverable | Inspectable output produced. | Owner-confirmed privileged account inventory. |
| Outcome | Real-world shift post-adoption of deliverable. | Zero unowned privileged accounts within verified scope. |

An initiative may span multiple workstreams and actions. Avoid turning a high-level objective into a single task or spawning hundreds of tasks unlinked to outcomes.

## 6. Prioritizing Improvement Initiatives

Resources are always finite. The plan must justify why one initiative precedes another.

### Prioritization Criteria

Consider:

- Residual risk level and appetite breach severity.
- Severity of findings or incidents.
- Legal, regulatory, contractual obligations, and mandatory deadlines.
- Criticality of assets, data, and services.
- Likelihood of recurrence or spread.
- Dependencies of other activities.
- Number of units or customers protected.
- Risk-reduction potential and safeguard effectiveness.
- Cost, time, staffing, and complexity.
- Deployment feasibility and readiness.
- Risks introduced by making the change.

### Qualitative Priority Matrix

| Priority Level | Characteristics | Handling |
|---|---|---|
| P1 – Urgent | Critical risk, out of appetite, mandatory obligation, or severe impact needing immediate action. | Assign sponsor and owner; set interim measures; escalate and track closely. |
| P2 – High | Substantial control gap, could affect key systems/data or requires near-term completion. | Place on priority roadmap, allocate resources, and track by milestone. |
| P3 – Medium | Capability uplift, controlled risk reduction, or non-urgent weakness. | Schedule per quarter or appropriate phase. |
| P4 – Low | Optimization, standardization, or convenience improvement with limited risk impact. | Address as capacity allows or bundle with other initiatives. |

Priority levels coordinate execution rather than replacing risk ratings. A high risk may receive immediate interim measures even while a long-term project proceeds.

### Decision-Support Scoring

Organizations may build a scoring model combining risk impact, urgency, obligations, dependency, cost, and feasibility—e.g., 1–5 per criterion where higher points signify higher priority. Weights and rules require approval.

Illustrative model:

Priority score = 0.35R + 0.25C + 0.20D + 0.10B + 0.10F

Where R represents residual risk or appetite breach; C represents urgency and obligations; D represents dependencies and cascade impacts; B represents expected risk-reduction benefit; F represents feasibility within period.

This is a methodological example only. Never let composite scores override mandatory obligations, critical thresholds, or authorized leadership decisions. Record data, weights, assumptions, and missing-info rules explicitly.

### Distinguishing Priority from Feasibility

An initiative may rank high priority yet require months to deploy. That does not justify delaying all action. Split into:

- Interim measures to cut exposure immediately.
- Foundational actions to fix root causes.
- Verification activities to prove effectiveness.

For instance, while awaiting PAM deployment, trim admin permissions, enforce MFA, review owners, and increase session monitoring using current tools.

## 7. Building the Initiative and Action Catalog

Post-prioritization, translate each gap into concrete initiatives and actions.

### Components of an Initiative

Each initiative should contain:

- Initiative ID and name.
- Addressed issue or risk.
- Objectives and expected outcomes.
- In-scope and out-of-scope boundaries.
- Deliverables and acceptance criteria.
- Sponsor, initiative owner, and specialist owners.
- Workstreams, actions, and milestones.
- Budget, headcount, and other resources.
- Dependencies and assumptions.
- Implementation risks and mitigations.
- Metrics, baselines, targets, and reporting cadence.
- Required evidence and verifiers.

### Writing Verifiable Actions

Actions must use clear verbs and produce inspectable outputs.

| Vague Action | More Specific Action |
|---|---|
| Improve IAM. | Inventory privileged accounts on in-scope systems, reconcile against CMDB, and confirm owners. |
| Increase training. | Run role-based access approval workshops for managers and system owners; measure pre/post scenario accuracy. |
| Upgrade monitoring. | Define mandatory log sources, configure alerts for privileged activity, and test detection scenarios. |
| Work with supplier. | Require DR exercise results from supplier, compare SLAs against internal RTOs, and log gaps. |
| Finalize process. | Publish procedure with owner, approval conditions, SLAs, escalation, evidence, and effective date. |

### Defining Acceptance Criteria

Every deliverable needs acceptance criteria before work starts. For instance, an account inventory counts as complete when it covers confirmed system scope, unique IDs, owners, privilege types, statuses, and reconciliation evidence. Never accept merely because a file was uploaded.

## 8. Building the Roadmap and Execution Sequence

The roadmap shows when each initiative runs, what it depends on, and what outcomes each phase must hit.

### Reference Phases

| Phase | Focus | Example Outputs |
|---|---|---|
| 0 – Stabilize | Address urgent risks and interim controls. | Trim rights, block risky configs, triage threshold-breaching findings. |
| 1 – Discover | Verify scope, data, owners, and baselines. | Asset/permission inventories, dependency maps, assessment results. |
| 2 – Design | Design policies, processes, architecture, and control models. | Reviewed procedures, target architecture, and acceptance criteria. |
| 3 – Implement | Deploy tech, processes, training, and integrations. | Configurations, workflows, guides, and operating records. |
| 4 – Validate | Test, sample, verify effectiveness, and fix deviations. | Test reports, evidence, and updated residual risk. |
| 5 – Sustain | Hand over to operations, measure, and continuously review. | Ongoing owners, dashboards, review schedules, and improvement loops. |

Not every initiative marches sequentially through every phase. Activities can run in parallel; however, critical dependencies must clear before downstream steps launch.

### Identifying Dependencies

For example, deploying automated access provisioning/revocation may depend on:

- Sufficiently accurate identity and asset inventories.
- Approved role rules and authority matrices.
- Integrations across HR, IAM, and target systems.
- Exception and service-account handling processes.
- Manager and application-owner training.
- Security testing and rollback plans.

If dependencies are unready, timelines may prove unrealistic. The plan must name dependency owners and fallback actions when delayed.

### Balancing Quick Wins and Foundational Changes

Quick wins deliver early value at modest cost and complexity—such as revoking unowned accounts, fixing default sharing settings, or standardizing approval forms. However, quick wins do not replace foundational changes when root causes sit in architecture or governance.

Plans should combine immediate risk-cutting actions with long-term initiatives to avoid merely treating symptoms.

## 9. Resources, Budget, and Business Case

A plan is feasible only when resources match scope and deadlines.

### Resource Types

- Internal staff and specialist time.
- Software, infrastructure, consulting, and testing budgets.
- Business owner and approver time.
- Training, communication, and change-support capacity.
- Supplier and subcontractor support.
- Tools for data collection, evidence management, and reporting.
- Post-completion operating capacity.

### Cost Estimation

| Cost Category | Example |
|---|---|
| One-time | Design, initial deployment, data migration, integration, and launch training. |
| Recurring | Licensing, support, operations, periodic testing, and updates. |
| Internal effort | Hours across IT, security, GRC, legal, procurement, and business units. |
| Transition | Parallel-run costs, process changes, communications, and user support. |
| Contingency | Buffer for implementation risks and uncertain dependencies. |

Never count only tool purchase prices. Total cost of ownership includes integration, data governance, operations, training, support, and upgrades.

### Business Case

A business case must explain:

- Current issues and risks.
- Consequences of inaction.
- Risk-reduction and operational benefits.
- Costs and resources.
- Alternative options.
- Assumptions, limitations, and dependencies.
- Implementation risks.
- Post-deployment value-measurement metrics.

Not every benefit translates directly to currency. Express benefits via exposure reduction, compliance improvement, faster handling times, stronger resilience, or higher evidence quality.

### Decisions When Budget Is Insufficient

If resources fall short of covering the full plan, weigh risk levels, obligations, interim actions, dependencies, and consequences of delay. Deferred items require owners, revised dates, compensating measures, and authorized risk acceptance decisions where required.

## 10. Program Governance and Accountability Assignment

A multi-initiative improvement plan needs governance mechanisms to resolve dependencies, scope changes, and escalated decisions.

| Role | Responsibility |
|---|---|
| Executive sponsor | Sponsors, sets priorities, resolves conflicts, and secures resources. |
| Steering committee | Reviews progress, risks, budget, dependencies, and major decisions. |
| Improvement program owner | Overall accountability for outcomes and cross-initiative coordination. |
| Initiative owner | Manages scope, deliverables, milestones, and initiative risks. |
| Workstream lead | Coordinates specialist teams and related actions. |
| Risk owner | Tracks risks, confirms treatment targets, and assesses residual risk. |
| Control owner | Designs/operates controls and provides evidence. |
| Action owner | Executes specific tasks and reports results. |
| GRC/security function | Guides methodology, checks consistency, and consolidates reports. |
| Finance/procurement | Supports budgets, purchasing, contracts, and supplier management. |
| Legal/compliance/privacy | Evaluates obligations and legal/privacy requirements. |
| Assurance/internal audit | Performs independent assessments within suitable scope and plans. |

### Illustrative RACI

RACI identifies Responsible (executes), Accountable (holds ultimate accountability), Consulted, and Informed.

| Activity | Sponsor | Program owner | Risk owner | Initiative owner | GRC/security | Approver |
|---|---|---|---|---|---|---|
| Approve program objectives | A | R | C | I | C | I |
| Verify current state and baseline | I | A | R/C | R | R/C | I |
| Prioritize initiatives | A | R | C | C | C | I |
| Build detailed plan | I | A | C | R | C | I |
| Approve budget/scope | A | R | C | C | C | A* |
| Execute actions | I | A | C | R | C | I |
| Verify control effectiveness | I | C | A | C | R/C | I |
| Accept residual risk | I/C | C | R | I | C | A |
| Report and close program | A | R | C | C | C | I |

Budget and approval authorities must align with real structures. Every decision needs an appropriate accountable tier; never substitute RACI tables for formal authority matrices.

## 11. Managing Risks of the Improvement Program Itself

Changes intended to lower risk can also introduce new risks—for example, deploying IAM tools could disrupt logins, mis-map roles, or grant overly broad permissions if source data is dirty.

Common implementation risks:

- Unclear scope or requirements.
- Inaccurate or missing baseline data.
- Specialist staff unavailable.
- Delayed supplier or integration dependencies.
- User resistance to new processes.
- Changes causing service outages.
- New controls misconfigured.
- Insufficient acceptance evidence.
- Post-deployment operating costs exceeding estimates.
- Competing initiatives vying for the same resources.

Every program risk needs an owner, assessment, mitigation, and escalation trigger. Never track only initial security risks while ignoring risks emerging during remediation.

### Managing Issues, Assumptions, and Dependencies

- **Issue:** problem already occurring and affecting the plan.
- **Assumption:** premise needing verification that could alter timelines or costs.
- **Dependency:** output or decision needed from another initiative or unit.

These items need IDs, owners, deadlines, and statuses. If a critical assumption breaks, re-evaluate the plan rather than clinging to stale dates.

## 12. Change Management and Communication

Improvement plans typically alter workflows, permissions, tools, and duties. If affected people miss the rationale or lack support, changes risk workarounds or superficial compliance.

### Change Impact Analysis

Identify:

- Affected user groups and units.
- Changing tasks, workflows, and tools.
- New permissions, duties, and approval lines.
- Required skills and capability gaps.
- Transition periods and parallel operations.
- Operational, security, and privacy risks.
- Support, documentation, and feedback channels.

### Communication Plan

Messages should explain:

- Why improvement is needed and which risks must fall.
- What changes and what users must do.
- Timing, scope, and where to get help.
- Impacts on roles and accountability.
- How to feed back issues or report deviations.

Tailor communication per audience. Leadership needs decisions and resources; managers need rollout duties; end users need operational guides; operations needs technical docs and escalation paths.

### Training and Reinforcement

Training should target required behaviors or capabilities. For example, after launching access approval workflows, managers practice evaluating purpose, scope, and duration; provisioners practice cross-checking decisions; owners learn how to review and handle exceptions.

Do not measure merely attendance counts. Verify users execute workflows properly and common errors decline.

## 13. Building KPIs, KRIs, and KCIs for the Plan

Plans require metrics tracking execution progress and confirming whether improvements produce outcomes.

### Distinguishing Metric Types

- **KPI:** tracks execution performance of objectives or activities.
- **KRI:** alerts to risk levels or trends.
- **KCI:** tracks control design and operation.
- **Outcome measure:** measures real-world change post-transition.

Never rely on one metric to represent overall effectiveness. High task completion rates do not prove risk fell; combine control and outcome metrics.

### Example Metric Set

| Objective | Metric | Type | Reference Measurement |
|---|---|---|---|
| Complete roadmap | On-time accepted milestone rate. | KPI | Milestones meeting criteria / total milestones due. |
| Asset coverage | Share of critical systems with owners and full permission inventories. | KCI | Systems meeting criteria / total in-scope critical systems. |
| Reduce access risk | Count of unowned privileged accounts. | KRI | Count active accounts lacking confirmed owner. |
| Improve approvals | Share of access requests with authorized approvals. | KCI | Requests with valid records / sampled requests. |
| Lift control effectiveness | Share of critical controls passing operating tests. | KCI | Passing controls / tested controls. |
| Reduce backlog | High risks with overdue actions. | KRI | Count open, overdue records at cutoff date. |
| Sustain behavior | Share of target groups following new workflow. | Outcome/KPI | Compliant cases / total valid observed cases. |
| Lift evidence quality | Share of records with verified evidence. | KCI | Records with sufficient evidence / in-scope records. |

### Defining Metrics

Each metric requires:

- Name and objective.
- Metric type.
- Scope and measured subjects.
- Numerator, denominator, or calculation.
- Data source and provider.
- Measurement frequency and cutoff timing.
- Baseline, target, and threshold.
- Owner and report recipients.
- Limitations, assumptions, and verification method.
- Actions upon threshold breach.

### Setting Baselines and Targets

Baselines must be measured using agreed definitions. Targets depend on risk levels, obligations, capacity, and timelines. Where reliable data is missing, dedicate an initial phase to baseline verification and record interim decisions explicitly.

Thresholds must trigger action. For example, any single unowned privileged account on a critical system may trigger immediate remediation even if overall percentage hits target.

## 14. Tracking Progress and Reporting

Reports must show readers where the plan stands, which risks are rising, which decisions are needed, and which outcomes are verified.

### Initiative Statuses

Statuses may include:

- Not started.
- On track: progressing in line with baseline.
- At risk: signs threatening milestones or outcomes.
- Delayed: milestone missed.
- Blocked: dependency or decision halting progress.
- Completed pending validation: work reported complete yet unverified.
- Validated: deliverables and acceptance criteria verified.
- Closed: handed over to operations and closure conditions met.

Never assign "Completed" based solely on executor attestation. Distinguish activity completion from acceptance and effectiveness verification.

### Leadership Reporting

Core contents should cover:

- Program objectives and scope.
- Overall progress and trend vs baseline.
- P1/P2 initiatives, key milestones, and dependencies.
- Program risks and residual information security risks.
- Budget consumed, forecast, and resource needs.
- KPIs/KRIs/KCIs and breached thresholds.
- Overdue actions and decisions needing approval.
- Verified benefits and remaining limitations.

### Owner Reporting

Owners need action lists, deadlines, dependencies, acceptance criteria, required evidence, and escalation items. Reports should aid daily execution rather than merely showing stoplight colors.

### Governance Cadence

Meeting and reporting frequency scales with size, risk level, and phase. Urgent initiatives may need weekly or milestone tracking; steady programs may report monthly. Out-of-threshold risks escalate immediately per policy rather than waiting for regular cycles.

## 15. Evidence Management and Benefit Verification

Every major action requires evidence proving execution and compliance with criteria.

### Evidence Types

- Approved policies, procedures, and decisions.
- System configurations and coverage reports.
- Provisioning, revocation, and privileged activity logs.
- Scan, test, and independent assessment results.
- Training logs and role-based practice outcomes.
- Tickets, minutes, owner confirmations, and acceptance results.
- Exercise, recovery, and business confirmation results.
- Metric reports and reproducible source data.
- Supplier attestations and SLA records.

### Evidence Criteria

Evidence requires source, timestamp, scope, provider, verifier, and action linkage. Inspect completeness, accuracy, relevance, and integrity.

For example, an MFA config screenshot for one account fails to prove all admin accounts are protected. Require scope reports, identity reconciliations, and verification sampling.

### Verifying Effectiveness

Post-deployment, verify:

- Do deliverables meet acceptance criteria?
- Are controls applied across full intended scope?
- Do controls operate in practice?
- Were side effects or new risks introduced?
- Did metrics improve toward targets?
- Was residual risk reassessed?
- Are supplemental actions or plan tweaks needed?

Verifiers should possess independence matching risk severity. For material changes, implementers should not be the sole party certifying success.

## 16. Handing Over to Operations and Sustaining Improvement

A plan does not finish simply because a project wraps up. Hand over accountability and capability to ongoing operational owners.

### Handoff Contents

- Approved procedures and policies.
- Updated inventories of assets, permissions, controls, and owners.
- Configurations, operating guides, and support documentation.
- Accounts, administrative rights, and contacts.
- Schedules for testing, reviews, and maintenance.
- KPIs/KRIs/KCIs, dashboards, and data sources.
- Contracts/SLAs and supplier obligations.
- Residual risk records, exceptions, and acceptance decisions.
- Open actions, owners, and upcoming deadlines.
- Contingency plans if controls fail.

### Program Closure Criteria

A program can close when:

- Objectives and scope are evaluated.
- Critical deliverables are accepted.
- Controls are verified against criteria.
- Operational owners accepted handoff and confirmed accountability.
- Metrics and reporting cadences are live.
- Residual risks are assessed with appropriate decisions.
- Open exceptions and actions have owners, timeframes, and interim controls.
- Evidence is retained per policy.
- Sponsor or authorized body approves closure.

Closing a program does not mean all risks vanished. Residual risks remain managed inside the risk register and operational routines.

### Continual Improvement Cycle

Post-handoff, the organization keeps measuring, reviewing, learning from incidents, and monitoring context shifts. When objectives turn stale or controls degrade, launch fresh improvements. A Plan–Do–Check–Act cycle applies:

1. Plan: identify issue, objectives, and options.
2. Do: implement changes.
3. Check: measure outcomes and verify evidence.
4. Act: standardize, adjust, or initiate the next improvement loop.

## 17. Integrated Example: Privileged Access Governance Improvement Plan

### Context

A digital service enterprise runs multiple critical systems on cloud and data centers. Internal assessment reveals:

- Privileged account inventory misses several systems.
- Some accounts lack confirmed owners.
- Admin access approvals sit scattered in emails.
- Temporary permissions do not always auto-expire.
- Admin session logs are not centralized.
- Access review outputs lack complete revocation evidence.

These issues elevate compromise or privilege abuse risks, erode traceability, and hinder proving controls.

### Program Objective

Within two quarters, establish privileged access governance with clear scope, confirmed owners, authority-aligned approvals, time-bound temporary rights, monitored admin activity, and evidenced periodic reviews.

### Illustrative Initiatives and Roadmap

| ID | Initiative | Key Actions | Illustrative Timing | Owner |
|---|---|---|---|---|
| I-01 | Inventory and ownership | Reconcile accounts with systems, assign owners, find and handle orphaned accounts. | Month 1 | IAM owner |
| I-02 | Policy and process | Standardize privilege tiers, approvals, exceptions, timeframes, and recertification. | Months 1–2 | IAM governance |
| I-03 | Technical controls | Expand MFA, PAM/JIT, secrets management, and session recording by risk level. | Months 2–5 | Infrastructure/security |
| I-04 | Monitoring and response | Centralize logs, define alert use cases, and build investigation workflows. | Months 3–5 | SOC owner |
| I-05 | Training and change | Train owners, approvers, operators, and privileged users. | Months 2–6 | HR/L&D and IAM |
| I-06 | Verification and sustainment | Test, sample, recertify, launch dashboard, and hand over to operations. | Months 5–6 | GRC/assurance |

Timelines are illustrative only. Actual plans must verify system counts, integration effort, procurement lead times, and production change windows.

### Acceptance Criteria

| Initiative | Acceptance Criteria |
|---|---|
| I-01 | Privileged account catalog covers confirmed system scope, owners, statuses, privilege types, and handling records for unidentified accounts. |
| I-02 | Policy and workflow approved; authority matrix, SLAs, exception conditions, and review dates established. |
| I-03 | In-scope accounts meet approved MFA/PAM/JIT standards; coverage reports and sample tests documented. |
| I-04 | Logs from critical sources collected; alerts tested; owners and handling workflows active. |
| I-05 | Target groups complete role-based exercises; results and feedback evaluated. |
| I-06 | Independent check outputs, updated residual risks, live dashboard, and operational owner handoff sign-off. |

### Metrics

| Metric | Illustrative Baseline | Illustrative Target | Type |
|---|---:|---:|---|
| Privileged accounts with confirmed owners | 78% | 100% within verified scope | KCI |
| Privileged accounts meeting MFA | 82% | 100% excluding approved exceptions | KCI |
| Temporary rights expiring on time | 70% | At least 98% | KPI/KCI |
| Reviews completed on time with sufficient evidence | 75% | At least 95% | KCI |
| Unowned privileged accounts | 14 | 0 accounts lacking owner or valid disposition | KRI |
| Unresolved SoD conflicts | 6 | 0 conflicts lacking valid decision/mitigation | KRI |

Figures are assumed to illustrate presentation, not real organizational baselines or targets. Targets require validation against scope, risk, obligations, and capacity.

### Program Risks

- Incomplete account data narrows inventory coverage.
- Legacy systems lack PAM integration support.
- Auth changes could disrupt shift operations.
- Managers delay approvals or owner confirmations.
- Suppliers slip implementation or lack test evidence.

Mitigations include multi-source reconciliation, controlled manual workflows for legacy systems, cohort rollouts, change scheduling, backup approvers, and embedding contract conditions in the plan.

### Reporting and Decisions

The steering committee reviews progress monthly, focusing on uninventoried systems, MFA/PAM exceptions, supplier dependencies, out-of-appetite risks, and resource needs. Risk acceptance decisions belong in dedicated records specifying scope, owner, timeframe, and review dates.

## 18. Another Example: Improving Vulnerability Management

An organization carries many critical vulnerabilities past SLA. Current reports show only ticket counts without separating critical assets, exploitability, or scanner coverage. Operations routinely closes tickets upon patching without rescan results.

An improvement plan might include:

1. Standardize asset inventory and ownership.
2. Define scan scope and address unscanned assets.
3. Build SLAs tiered by severity, exposure, and asset criticality.
4. Integrate scanner, CMDB, and ITSM via stable asset IDs.
5. Establish exception approvals, timeframes, and compensating controls.
6. Require rescan evidence or configuration verification prior to closure.
7. Report vulnerability age, overdue rate, coverage, and recurring findings.
8. Review residual risk with owners when patching misses deadlines.

The plan must measure security outcomes and process quality. Dropping open ticket counts proves nothing if assets sit outside scan scope or tickets close unverified.

## 19. Common Mistakes When Finalizing Improvement Plans

- **Starting from off-the-shelf solutions:** buying tools before confirming causes and requirements.
- **Lacking baselines:** unaware of starting states and unable to prove progress.
- **Overly vague objectives:** failing to define outcomes, scope, or acceptance criteria.
- **Treating only symptoms:** closing isolated findings while ignoring root causes.
- **Not prioritizing by risk:** allocating resources by convenience or loudest team.
- **Confusing priority with feasibility:** stalling urgent controls waiting on long-term projects.
- **Unowned actions:** tasks lack ultimate accountability.
- **Unfounded deadlines:** timelines ignore dependencies, capacity, and obligations.
- **Lacking acceptance criteria:** reporting done yet unable to verify outcomes.
- **Omitting operating budgets:** finishing rollout yet lacking maintenance resources.
- **Ignoring change risks:** improvements cause outages or bad access grants.
- **Excluding business teams:** technical fixes miss real operational impacts.
- **Tracking only progress:** reporting completed tasks instead of control effectiveness and residual risk.
- **Scattered evidence:** unable to trace from objectives to actions and outcomes.
- **Skipping handoff:** project closes yet operational owners never accept accountability.
- **Implicit risk acceptance:** actions slip without decisions, interim measures, or new dates.
- **Failing to update plans:** context shifts yet roadmaps and assumptions stay frozen.

## 20. Comprehensive Exercise: Finalizing a GRC Improvement Plan

### Context

A digital service platform enterprise completed an information security risk governance review. Results show:

- Risk register holds records missing owners and statements unclear on cause – event – impact.
- Overdue high risks escalate inconsistently.
- Privileged permissions on several systems lack reviews and approval evidence.
- Critical vulnerabilities are tracked across spreadsheets, poorly reconciled with inventories.
- Critical suppliers lack recovery exercise evidence.
- Several post-incident actions closed without effectiveness verification.
- GRC metrics lack unified definitions and reports omit residual risk.
- Staff lack clarity on suspicious-email reporting channels and post-report feedback lags.

Leadership demands a two-quarter improvement plan under constrained budget and staffing. Legacy systems resist immediate integration; contractual and data protection obligations remain mandatory.

### Tasks

1. Define plan scope and governance objectives to protect.
2. Group findings by shared root cause, avoiding duplicate initiatives.
3. Describe current state, target state, and gaps per domain.
4. Define at least five measurable improvement objectives.
5. Prioritize initiatives by risk, obligations, dependencies, cost, and feasibility.
6. Build a two-quarter roadmap distinguishing urgent measures, quick wins, and foundational changes.
7. For each initiative, list deliverables, action owners, deadlines, dependencies, and acceptance criteria.
8. Design RACI and steering committee mechanisms.
9. Propose budget/resources and state assumptions.
10. Design KPIs, KRIs, and KCIs with baselines, targets, thresholds, and data sources.
11. Identify implementation risks and compensating measures.
12. Build plans for evidence, effectiveness verification, and operational handoff.
13. Prepare an executive brief detailing needed decisions, resources, and residual risks.

### Plan Summary Template Table

| ID | Issue/Risk | Improvement Objective | Initiative/Action | Priority | Owner | Milestone | Evidence/Criteria |
|---|---|---|---|---|---|---|---|
| IMP-01 | Enter issue and verification source. | Describe target state. | Enter concrete initiative and actions. | P1–P4 | Accountable role. | Date/milestone. | Deliverable and acceptance criteria. |
| IMP-02 |  |  |  |  |  |  |  |
| IMP-03 |  |  |  |  |  |  |  |
| IMP-04 |  |  |  |  |  |  |  |
| IMP-05 |  |  |  |  |  |  |  |

### Analysis Hints

- Risk register gaps—missing owners, weak statements, and missing escalations—belong together under a risk governance process uplift initiative.
- IAM and privileged access issues need inventory, authority, recertification, technical controls, and evidence.
- Vulnerability management needs inventory, scanner, SLA, ticket, and post-patch verification links.
- Suppliers need tiering by criticality and dependency; require recovery evidence and contract clauses.
- Post-incident actions need closure criteria and risk-appropriate independent verification.
- Metrics must capture progress, control quality, and risk outcomes—not merely closed task counts.
- For unintegrated legacy systems, design time-bound compensating controls and replacement roadmaps.
- Budget gaps require transparent prioritization decisions, never silent obligation waivers or implicit residual risk acceptance.
- Plans finish only when operational owners accept handoff and monitoring keeps running.

## 21. Pre-Approval Submission Checklist

### Rationale and Objectives

- [ ] Scope, plan period, and business objectives defined.
- [ ] Finding sources and evidence verified.
- [ ] Root causes and impacts clearly described.
- [ ] Current state and baselines backed by data or documented limitations.
- [ ] Target state verifiable.

### Prioritization and Design

- [ ] Initiatives linked to risks, obligations, or control gaps.
- [ ] Priorities justified and explained.
- [ ] Interim measures exist for urgent risks.
- [ ] Concrete actions carry owners and deadlines.
- [ ] Dependencies, assumptions, and acceptance criteria defined.
- [ ] Implementation risks and contingencies assessed.

### Resources and Governance

- [ ] Sponsor, program owner, and initiative owners assigned.
- [ ] RACI and approval authority clear.
- [ ] Budget, staffing, and operating capacity confirmed.
- [ ] Change, communication, and training plans suitable.
- [ ] Reporting, escalation, and exception mechanisms established.

### Measurement and Evidence

- [ ] KPIs/KRIs/KCIs carry definitions, baselines, targets, and thresholds.
- [ ] Data sources and owners assigned.
- [ ] Evidence and verifiers specified.
- [ ] Criteria exist for assessing residual risk and appetite.
- [ ] Handoff and post-deployment monitoring plans exist.
- [ ] Open actions and exceptions have owners, timeframes, and dispositions.

This checklist aids submission readiness. It does not replace specialist judgment, obligation reviews, or authorized risk acceptance decisions.

## Key Takeaways

- An improvement plan converts findings, risks, and gaps into verifiable objectives, initiatives, actions, resources, accountability, and outcomes.
- Start from verified evidence and root causes; separate symptoms from root causes.
- Clearly articulate current state, target state, and gaps.
- Objectives must be specific, measurable, achievable, relevant, and time-bound.
- Prioritize by risk, obligations, impact, dependencies, cost, and feasibility; never let composite scores mask mandatory thresholds.
- Plans require initiatives, workstreams, actions, deliverables, owners, deadlines, and acceptance criteria.
- Roadmaps balance urgent fixes, quick wins, and foundational changes.
- Budgets must cover deployment, transition, and long-term operations.
- RACI, sponsors, steering committees, and escalation paths sustain accountability.
- KPIs/KRIs/KCIs measure progress, control effectiveness, and risk reduction.
- Verify evidence; closing tasks does not prove residual risk dropped.
- Operational handoff, exception tracking, and periodic reviews ensure improvements endure.

Finalizing an improvement plan turns scattered findings into a sequenced, resourced, accountable change roadmap. When objectives tie to risks, actions carry acceptance criteria, outcomes are measured with trustworthy data, and residual risks receive authorized review, the plan becomes a verifiable GRC steering instrument sustainable over time.
