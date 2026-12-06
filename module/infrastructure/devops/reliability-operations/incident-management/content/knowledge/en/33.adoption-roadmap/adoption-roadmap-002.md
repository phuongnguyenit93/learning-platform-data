# Selecting a Pilot Service and Measurable Success Criteria

An organization wants to elevate its incident management capability. Teams already have alerts, dashboards, chat channels, and some runbooks, yet response practices vary across services. Some areas have clear severity classification; others only declare an incident once an outage has spread widely. Some groups have trained Incident Commanders (ICs), yet decision authority for mitigation remains unclear. Postmortems are written inconsistently, and post-incident actions often lack someone to verify them. Leadership wants to roll out a unified program, but launching simultaneously across dozens of services makes it hard to know what works, which teams need support, and what risks stem from the change process itself.

A good pilot service lets the organization test processes, roles, tools, measurement data, and training within a controllable scope. However, picking the easiest service can yield overly optimistic results, while picking the most critical service can expose the program to excessive risk before foundational capabilities are ready. Picking based solely on an enthusiastic team without a baseline makes results difficult to evaluate. Setting a goal to "reduce MTTR by 30%" without defining the calculation, incident types, and data quality can incentivize under-classifying severity or closing incidents prematurely.

**Selecting a pilot is a balancing decision across learning value, representativeness, measurability, readiness, and risk.** Before starting, define the outcomes the program aims to improve, pick a service with clear ownership and sufficiently reliable data, record a baseline, set outcome metrics alongside safety guardrails, and predefine criteria to continue, adjust, stop, or expand. A successful pilot must produce verifiable evidence and lessons applicable to other services.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, and recovery verification, while developing emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson helps establish a pilot program to put those capabilities into operation in an orderly way, with accountable owners and measurable success criteria.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define the business and operational outcomes an incident management program needs to improve.
2. Evaluate candidate services on learning value, representativeness, readiness, measurability, and risk.
3. Apply exclusion gates before scoring so you do not select a pilot lacking ownership or safe operability.
4. Choose a pilot scope small enough to control yet realistic enough to generate replicable lessons.
5. Define baselines, data sources, metric definitions, and comparison limitations.
6. Write SMART objectives and acceptance criteria for outcomes, adoption, and safety.
7. Distinguish outcome metrics, process metrics, leading indicators, and guardrails.
8. Set quantitative targets grounded in baselines and risk rather than copying arbitrary targets.
9. Design a rollout path across discovery, baseline, readiness, dry run, live pilot, and review.
10. Assign sponsors, service owners, incident leads, measurement owners, and domain owners.
11. Set go/no-go, pause, rollback, and expansion gates.
12. Evaluate results without confusing correlation with causation or incentivizing gaming.
13. Translate findings into actions with owners, deadlines, and acceptance criteria.
14. Decide whether to expand, adjust, or stop a pilot based on evidence.

## 2. Start From the Outcomes to Improve

### 2.1. Do Not Start With a Tool List

A program can purchase an incident platform, deploy paging, create postmortem templates, and write new runbooks yet still fail to improve response if the real problems are:
- No one has clear authority to coordinate.
- Alerts are not tied to customer impact or service ownership.
- Responders do not know when to escalate severity.
- System change workstreams lack coordination.
- Handoffs lose open decisions or actions.
- Recovery is declared based on technical dashboards without data/business verification.
- Postmortems have content, but actions are never completed.
- Teams have not practiced or lack time to rehearse.

Describe the desired changes in behavior and operational outcomes before selecting tools or services.

### 2.2. Select a Priority Problem

Examples of problems you might choose:
- Critical alerts are not acknowledged within the target window.
- Incidents are declared late due to unclear severity criteria.
- No IC or command structure exists when multiple teams engage.
- Customer updates lack owners or miss commitments.
- Shift handoffs lack read-back and action acceptance.
- Mitigations cause secondary incidents due to poor change coordination.
- Recovery lacks data or user-journey verification.
- Postmortem/action follow-up is inconsistent.
- Runbooks are usable only by their authors.
- Event/paging integrations produce duplicates or lack fallbacks.

Do not try to solve everything in one pilot. Pick one to three clearly related problems that have owners and can be measured with existing data or safely instrumented.

### 2.3. Write an Outcome Statement

An outcome statement should specify:
- Subject and scope.
- Current problem.
- Behavior/outcome to change.
- Evaluation timeframe.
- Metrics and guardrails.

Example:

> Within the scope of the Checkout API service, improve major incident identification and coordination through severity criteria, an IC roster, a decision log, and standardized handoffs; evaluate after the pilot period by time from qualifying alert to incident declaration, percentage of critical pages acknowledged, handoff completeness, and percentage of recoveries with business/data verification. Do not increase customer impact, false pages, or unauthorized changes.

This outcome is more concrete than a goal to "implement incident management for Checkout."

## 3. Pilot Service Selection Criteria

### 3.1. Learning Value and Representativeness

The service should help test capabilities that will be reused broadly:
- Has internal or third-party dependencies.
- Has on-call rotations and roles needing coordination.
- Has measurable customer/business impact.
- Has alerts, telemetry, and incident history.
- Has mitigation/recovery paths.
- Has at least one scenario requiring cross-team coordination.
- Allows testing runbooks, communication, and postmortems within pilot scope.

An overly simple service may not expose coordination gaps. An overly complex service may cause the pilot to be dominated by bespoke architecture. Choose a service representative of the group of services the program intends to scale to.

### 3.2. Readiness of the Service Owner and Operations Team

Evaluate:
- Are a service owner and backup clearly assigned?
- Is there a primary/secondary on-call roster?
- Are there people who can serve as IC or be trained?
- Are there domain owners for application, platform, database, network, security, and business?
- Are there communication channels and backup escalation paths?
- Do current runbooks exist?
- Do on-call responders have valid access permissions?
- Is there capacity to participate in training, exercises, and reviews?
- Is there a sponsor ready to clear cross-team blockers?

Readiness does not demand perfection. A pilot can be chosen to fix some gaps, but it should not start if nobody is accountable or if it cannot be stopped safely.

### 3.3. Measurability

Prefer services with:
- Sufficiently reliable incident records and timestamps.
- Relatively consistent severity and incident-type classification.
- Paging delivery/ACK data.
- Monitoring/alert history.
- Deployment/change records.
- Customer/business impact signals.
- Action tracking and postmortem history.
- Data accessible under policy.

If data is insufficient, add instrumentation before the pilot. Explicitly document which metrics are unreliable; do not construct fake baselines from incomplete logs.

### 3.4. Risk Level and Controllability

Consider:
- Business criticality and blast radius.
- Data sensitivity, privacy, and security constraints.
- Regulatory/contractual obligations.
- Dependency complexity.
- Release/change frequency.
- Rollback or forward-fix capability.
- Architectural stability.
- Peak seasons, freeze windows, or major migrations.
- Ability to run tests/synthetic scenarios without impacting customers.

Critical services are not automatically excluded. They can be good pilots if sponsorship, guardrails, and readiness are strong enough. Conversely, a low-criticality service without an owner or telemetry may still be a poor choice.

## 4. Exclusion Gates Before Scoring

Certain conditions should act as gates rather than being offset by high scores on other criteria.

Do not select a production pilot until remediation plans exist if:
- No accountable service owner is identified.
- No one is accountable for on-call/escalation.
- No authority or contact exists to approve critical mitigations.
- Necessary evidence cannot be accessed under policy.
- There is no way to detect customer impact or verify recovery.
- Exercises/changes could cause side effects without a stop/rollback path.
- The service is undergoing a major migration or prolonged incident making the baseline unstable, unless that itself is an explicitly approved objective.
- Data/security/legal restrictions remain unresolved.
- The sponsor cannot provide minimal time and resources.

If a gate fails, log the gap, owner, and conditions to achieve readiness. Non-impacting discovery or tabletop work can still proceed during preparation.

## 5. Candidate Service Scoring Matrix

### 5.1. Scoring Scale

Score each criterion from 1 to 5:
- **1 — Very weak:** lacks capability/data, hard to control.
- **2 — Weak:** partially present but individual-dependent or unstable.
- **3 — Basic pass:** owner and minimal process exist, manageable gaps remain.
- **4 — Good:** maintained, backed by evidence and backups.
- **5 — Very good:** practiced, measured, and periodically verified.

Never use scores to override gates on safety, ownership, or authority.

### 5.2. Illustrative Criteria and Weights

| Criterion | Weight | Assessment Question |
| --- | ---: | --- |
| Learning value / representativeness | 20% | Does it represent the service types and dependencies needing expansion? |
| Ownership / leadership readiness | 15% | Are owner, on-call, IC candidates, and sponsor clear? |
| Observability / measurement readiness | 15% | Are baseline and evidence sufficiently reliable? |
| Operational process readiness | 15% | Do runbooks, escalation, change control, and recovery paths exist? |
| Cross-team coordination value | 10% | Is there enough workstream interaction to test coordination? |
| Risk controllability | 15% | Are scope, test safety, rollback, and domain authority in place? |
| Capacity / adoption commitment | 10% | Does the team have time and commitment to participate? |
| **Total** | **100%** | |

The total score can be calculated as:

\[
\text{Weighted Score}=\sum_i \left(\frac{\text{Score}_i}{5}\times \text{Weight}_i\right)
\]

Results fall in the 0–100 range. Weights are illustrative; programs must adjust them based on objectives, criticality, and service type.

### 5.3. Scoring Example

| Criterion | Weight | Service A | Service B | Service C |
| --- | ---: | ---: | ---: | ---: |
| Representativeness/learning | 20 | 5 | 3 | 4 |
| Ownership/readiness | 15 | 4 | 5 | 2 |
| Observability | 15 | 4 | 4 | 2 |
| Process readiness | 15 | 3 | 5 | 2 |
| Coordination value | 10 | 5 | 2 | 4 |
| Risk controllability | 15 | 3 | 5 | 2 |
| Capacity/commitment | 10 | 4 | 5 | 2 |
| **Weighted score** | **100** | **81** | **82** | **52** |

Services A and B have similar scores but offer different value. A has higher coordination learning value; B is more operationally ready. If the pilot goal is testing multi-workstream coordination, A may be better once risk gates pass. If the goal is validating basic processes and measuring a quick baseline, B may be better. Service C scores low and has ownership/observability/risk gaps that must be resolved first.

### 5.4. Interpreting Scores

An illustrative threshold:
- 80–100: priority candidate if all gates pass.
- 65–79: selectable with a clear readiness/action plan.
- Below 65: prioritize gap remediation first.

Do not treat this as a universal standard. A high-scoring service that fails a safety gate must still not enter a production pilot.

## 6. Choosing a Right-Sized Pilot Scope

### 6.1. Scope Must Have Clear Boundaries

Explicitly state:
- Services and subservices.
- Environments.
- Regions/tenants/cohorts.
- Incident types/severities covered.
- Participating teams and roles.
- Capabilities included in the pilot.
- Capabilities excluded from the pilot.
- External dependencies.
- Timeframes and support hours.
- Permitted data and channels.

### 6.2. Pick a Meaningful Slice

Example initial scope:
- One production service with an on-call roster.
- Two common incident types and one major incident scenario.
- Severity assessment, IC activation, paging/handoff, communication, recovery verification, and postmortem.
- Tabletops and staging simulations.
- No automated destructive remediation.
- Controlled fault injection in staging only after safety gates pass.

This scope suffices to test the response chain while bounding the blast radius.

### 6.3. Avoid Scopes That Are Too Narrow or Too Broad

Too narrow:
- Writing templates without testing them in incidents/drills.
- Measuring only alert ACK without examining incident declaration or actions.
- Testing a single individual without testing handoffs and backups.

Too broad:
- Simultaneously replacing the entire incident platform, paging, monitoring, org chart, and all runbooks.
- Applying a single target across multiple services with differing maturities.
- Putting all severities and all failure modes into one pilot.
- Leaving insufficient time to analyze results.

## 7. Establishing a Baseline Before Making Changes

### 7.1. Why Baselines Matter

Without a baseline, teams cannot tell whether changes produced real improvement or merely changed how events are recorded. For example, rising incident counts might reflect better detection; lower MTTR might reflect milder incidents; faster page ACKs might result from narrowing the roster while reducing coverage.

Baselines help:
- Understand the current level.
- Determine whether metrics have usable quality.
- Set realistic targets.
- Compare by incident type/severity.
- Detect side effects.
- Explain limitations during evaluation.

### 7.2. Choosing the Baseline Window

The baseline window depends on incident frequency and seasonality. A window of several weeks to several months can be used if data suffices; for low-incident services, supplement with historical data, synthetic tests, and tabletop results. Record major changes during the baseline window such as migrations, peak seasons, provider outages, or traffic shifts.

Do not extend a baseline solely to get nicer numbers if current data already answers the question. Likewise, do not compare two periods with vastly different traffic, severity mixes, or business calendars without adjustment.

### 7.3. Checking Data Quality

- Are timestamps timezone-aware and synchronized?
- Do incident start, detection, declaration, and resolution have consistent definitions?
- Is severity classified consistently?
- Have incidents been merged or split?
- Does paging data capture both delivery and ACK?
- Are action owners, due dates, and completion tracked?
- Does recovery include both technical and business/data verification?
- Is missing data explicitly noted?
- Were alerts muted/suppressed or tooling migrated during the period?

If metrics are unreliable, make data quality improvement a pilot workstream.

## 8. Designing Measurable Success Criteria

### 8.1. SMART Objectives

A good objective is:
- **Specific:** states exact behaviors/outcomes.
- **Measurable:** specifies metric, denominator, and data source.
- **Achievable:** fits baseline and resources.
- **Relevant:** ties to incident response outcomes.
- **Time-bound:** includes an evaluation milestone.

Example:

> During the 8-week pilot, at least 90% of eligible critical pages have an ACK or escalation recorded per policy; at least 90% of in-scope major incidents have an assigned IC and decision log; 100% of incidents declared recovered must include evidence satisfying recovery gates. Targets are illustrative thresholds and must be calibrated to actual baselines and policies.

### 8.2. Distinguishing Criterion Types

| Type | Answers the Question | Example |
| --- | --- | --- |
| Outcome | Are operational results better? | Reduced time from qualifying detection to mitigation start |
| Process | Is the process being followed? | Percentage of incidents with IC, scribe, and decision log |
| Adoption | Is the team using new capabilities? | Percentage of on-call staff completing training and drills |
| Quality | Is execution accurate and complete? | Handoff completeness, recovery evidence |
| Safety guardrail | Are there unacceptable side effects? | No increase in customer impact or unauthorized changes |
| Sustainability | Can this be maintained? | Owners, review cadence, action closure |

Never use a single metric to represent overall success.

### 8.3. Define Metrics Before Measuring

Each metric needs:
- Name and purpose.
- Numerator/denominator.
- Inclusion/exclusion criteria.
- Start/end timestamps.
- Severity/incident type.
- Source of truth.
- Owner.
- Frequency.
- Segmentation.
- Data quality caveats.
- Targets and guardrails.

Example:

**Critical page ACK rate**

\[
\text{ACK Rate}=\frac{\text{Critical pages acknowledged within policy window}}{\text{Total eligible critical pages}}\times100\%
\]

Define who pages are sent to, whether ACK means explicit acknowledgement rather than mere delivery, how escalations are counted, and how test/duplicate pages are handled.

### 8.4. Metrics Must Not Encourage Gaming

If you set only an MTTR reduction target, teams may:
- Declare incidents later.
- Choose lower severities.
- Close incidents before data verification finishes.
- Merge distinct incidents.
- Omit minor incidents.
- Optimize short-term workarounds instead of addressing root causes.

Pair metrics with guardrails: detection timeliness, customer impact, reopenings, data integrity, severity distribution, post-incident action quality, and customer communication.

## 9. Reference Metric Set for an Incident Management Pilot

| Capability | Metric | Interpretation |
| --- | --- | --- |
| Detection | Time to detect / alert coverage | Does the system detect early and with accurate scope? |
| Declaration | Time from qualifying signal to incident declaration | Does the team recognize and activate promptly? |
| Command | IC assignment rate / time to assign | Is there a clear command owner? |
| Paging | Delivery, ACK, and escalation rates | Do the right people receive and acknowledge pages? |
| Coordination | Handoff completeness / unowned action rate | Are context and ownership maintained? |
| Decision | Decision log completeness / approval traceability | Do decisions have authority and rationale? |
| Mitigation | Time to first safe mitigation / rollback rate | Is impact reduced without introducing new risk? |
| Communication | Update timeliness, completeness, correction rate | Do stakeholders get accurate, timely updates? |
| Recovery | Recovery verification coverage / reopen rate | Are service, business, and data verified? |
| Learning | Postmortem completion / action verification rate | Do lessons turn into improvements? |
| Runbook | Independent task success / critical error rate | Can on-call staff use the runbook? |
| Readiness | Exercise coverage / competency evidence | Have roles been practiced? |

### 9.1. Use Medians, Percentiles, and Segmentation

Incident durations are heavily skewed by a few very long major incidents. Report appropriate medians and percentiles, and segment by severity, incident type, service path, and business impact. Do not rely solely on averages when outliers distort interpretation.

### 9.2. Normalize by Exposure

If traffic or transaction volumes shift significantly, absolute incident counts can mislead. Where appropriate, track:
- Incidents per service-month.
- Customer-impact minutes.
- Failed transaction rate.
- Critical pages per on-call shift.
- Incidents per million requests or another appropriate exposure unit.

Avoid complex normalization if denominators are unreliable.

## 10. Setting Guardrails and Stop Conditions

### 10.1. Guardrails Protecting Customers and Systems

Examples:
- No customer impact outside approved scope caused by pilot activities.
- No unauthorized production changes.
- No degradation of security/privacy controls.
- No increase in data loss, duplicate transactions, or reconciliation gaps.
- No reduction in alert coverage to hit ACK/MTTR targets.
- No increase in false pages to alert-fatigue levels.
- No recovery declarations before acceptance criteria are met.
- No use of real customer data in exercises without authorization.
- No degradation of shift on-call coverage due to training/drills.

### 10.2. Pause/Stop Conditions

Pause or stop the pilot if:
- A real incident occurs that could be affected by exercises/changes.
- The service owner or incident authority loses monitoring visibility.
- Out-of-scope side effects occur.
- Telemetry is insufficient to assess system health.
- An unresolved data/security/privacy concern arises.
- Key role/on-call coverage is insufficient.
- A change lacks a rollback/containment path.
- Metrics indicate a guardrail breach.

Stopping a pilot does not mean the program failed. Document the reason, containment, owner, and conditions to resume.

### 10.3. Go/No-Go Before Starting

Minimum gates:
- Sponsor and service owner confirm scope.
- On-call/IC rosters and backups are active.
- Severity, escalation, and authority matrices are published.
- Critical runbooks are reviewed.
- Source of truth and measurement owner are defined.
- Baseline and metric definitions are locked.
- Training/drills are completed for relevant roles.
- Safety, rollback, and communication plans pass review.
- Privacy/Security/Legal reviews are completed if triggered.

## 11. Designing an Evaluable Pilot

### 11.1. Choosing a Comparison Method

Options include:
- **Before/after:** compares the same service pre- and post-change; simple, but affected by seasonality, traffic, and incident mix.
- **Matched comparison:** compares against a similar unrolled service; requires strong similarity without major confounding differences.
- **Staged rollout:** deploys by capability or cohort in phases; easy to observe changes, but requires dependency management.
- **Scenario-based evaluation:** uses the same scenario set before and after to test decisions, tasks, and safety; useful when real incidents are rare.
- **Mixed evidence:** combines incident records, synthetic tests, drills, interviews, and audits.

Never withhold necessary safety capabilities from a team merely to form a control group. If no valid comparison group exists, report results as observed associations/changes rather than definitive causal claims.

### 11.2. Separating Rollout From Measurement

- Record dates of process/tool/training changes.
- Record runbook and severity policy versions.
- Track adoption by role.
- Do not include incidents prior to capability activation in the post-period.
- Record other concurrent changes.
- State sample size limits and confidence levels.

### 11.3. When Real Incidents Are Rare

Do not wait for a major incident to learn whether the pilot works. Use:
- Synthetic alert-to-page tests.
- Standard scenario tabletops.
- Independent runbook usability tests.
- Handoff role-plays.
- Recovery verification simulations.
- Integration failure tests in staging.

These tests do not replace production outcomes, but they provide evidence of process/tool readiness.

## 12. Phased Pilot Roadmap

~~~mermaid
flowchart TD
    A["1. Define outcomes and scope"] --> B["2. Select candidate and pass gates"]
    B --> C["3. Baseline and data quality"]
    C --> D["4. Design capability and measures"]
    D --> E["5. Prepare roles, runbooks and training"]
    E --> F["6. Dry run / tabletop / simulation"]
    F --> G{"Readiness gate passed?"}
    G -- "No" --> E
    G -- "Yes" --> H["7. Operate limited pilot"]
    H --> I["8. Review metrics, incidents and feedback"]
    I --> J{"Outcome and guardrails met?"}
    J -- "Adjust" --> D
    J -- "Stop" --> K["Contain, learn and close pilot"]
    J -- "Expand" --> L["9. Replicate with adaptation"]
~~~

### 12.1. Phase 1 — Define

- Define business/operational problem.
- Choose 1–3 outcomes.
- Define scope, exclusions, and sponsor.
- Define preliminary metrics and guardrails.
- Lock decision authority.

### 12.2. Phase 2 — Select

- Build service longlist.
- Apply exclusion gates.
- Perform weighted scoring.
- Interview service/on-call owners.
- Select primary pilot and backup candidate.
- Document rationale and risk acceptance.

### 12.3. Phase 3 — Baseline

- Audit historical data.
- Standardize severity/timestamps/incident types.
- Measure paging, handoff, update, recovery, and action metrics.
- Document data quality gaps.
- Lock targets based on baseline.

### 12.4. Phase 4 — Design

- Define roles/authority.
- Update incident lifecycle and escalation.
- Select critical runbooks.
- Define communication templates.
- Establish decision/action registers.
- Define recovery gates and postmortem workflow.
- Design dashboards and measurement ownership.

### 12.5. Phase 5 — Prepare

- Train roles.
- Verify access and rosters.
- Validate runbooks with independent users.
- Run tabletops and simulations.
- Test fallbacks.
- Close critical safety findings.
- Complete go/no-go review.

### 12.6. Phase 6 — Operate

- Apply processes within approved scope.
- Monitor metrics and guardrails.
- Review relevant incidents/drills after each event.
- Log deviations and actions.
- Prevent unapproved scope creep.
- Hold weekly reviews to clear blockers.

### 12.7. Phase 7 — Evaluate

- Compare against baseline and context.
- Evaluate outcomes, adoption, quality, and guardrails.
- Analyze qualitative feedback.
- Verify action completion/verification.
- Document limitations and uncertainty.
- Issue recommendation: expand, adjust, pause, or stop.

### 12.8. Phase 8 — Expand

- Select next service group by archetype.
- Keep core standards while adapting to the domain.
- Transition owners and coaches.
- Train new facilitators/ICs.
- Monitor drift and sustainability.
- Do not replicate templates without validating them in the new context.

## 13. Pilot Roles and Governance

| Role | Responsibilities |
| --- | --- |
| Executive Sponsor | Sponsors goals, priorities, and resources; resolves org-level blockers |
| Program Owner | Designs framework, scope, cadence, and overall reporting |
| Pilot Service Owner | Accountable for service adoption and operational outcomes |
| Incident Management Lead | Severity, command model, role training, and response practice |
| On-call/IC Lead | Rosters, readiness, handoffs, and exercises |
| SRE/Technical Lead | Monitoring, runbooks, mitigation/recovery, and technical evidence |
| Measurement Owner | Metric definitions, baselines, data quality, and analysis |
| Business Owner | Customer/business impact and business recovery criteria |
| Security/Privacy/Legal | Domain reviews, data classification, and obligations |
| Communications/Support | Audience, update cadence, message quality, and feedback |
| Change/Platform Owner | Change control, tooling, integration, and fallbacks |
| Independent Reviewer | Validates runbooks, scorecards, and conclusions against evidence |

One person may wear multiple hats in a small pilot, but the person responsible for implementation must not self-certify all guardrails and outcomes without appropriate review.

## 14. Complete Example: Selecting Checkout API as a Pilot

Hypothetical scenario. Scores, figures, and targets below solely illustrate planning; calibrate them against actual policies and baselines.

### 14.1. Selection Rationale

Checkout API has:
- Business impact observable via transaction success.
- On-call rotation and service owner.
- Dependencies on payment provider, queue, database, and platform.
- Sufficient incident history for analysis.
- Monitoring and paging data.
- Opportunity to test coordination across application, platform, database, business, and support.

Risks requiring control:
- Payment/data integrity.
- Retry/replay side effects.
- Customer communication.
- Peak traffic and provider dependencies.

### 14.2. Scope

Over 8 weeks:
- Two incident patterns: elevated checkout errors and payment confirmation pending.
- Severity classification, IC activation, paging/ACK, workstream coordination, handoff, customer updates, recovery verification, and postmortem.
- One major incident tabletop.
- Staging simulation for alert-to-incident-to-page.
- No destructive production fault injection in the initial pilot.
- Production mitigations strictly follow existing change/approval policies.

### 14.3. Illustrative Baseline and Targets

| Metric | Hypothetical Baseline | Illustrative Pilot Target | Guardrail |
| --- | --- | --- | --- |
| Critical page ACK within policy window | 78% | >= 92% | Do not reduce backup coverage |
| Major incidents with recorded IC | 70% | >= 95% | IC has clear authority and roster |
| Handoffs with read-back and owner ACK | 35% | >= 90% | Do not transfer command with unresolved critical gaps |
| Recoveries with business/data verification | 50% | 100% in scope | Do not close while reconciliation is unknown |
| Independent critical runbook task success | 60% | >= 85% | Zero critical unsafe actions |
| Actions with owner and due date | 65% | >= 95% | Do not create actions solely to hit numbers |
| Unauthorized changes | 0 | 0 | Stop/review if any occur |

Baselines and targets are illustrative assumptions, not organizational data. If a baseline lacks a reliable source, re-measure before locking targets.

### 14.4. Outputs to Collect

- Incident records with severity, IC, and timestamps.
- Paging delivery/ACK logs.
- Handoff records and read-backs.
- Decision/action register.
- Recovery verification evidence.
- Independent runbook test report.
- Tabletop/simulation observer notes.
- Postmortem/action closure data.
- Policy-compliant customer/business feedback.

### 14.5. End-of-Pilot Decisions

- **Expand:** outcomes met or improved with evidence, guardrails met, owners and capacity ready, critical findings closed.
- **Adjust:** some outcomes unmet with identifiable causes, risks remain controlled, and actions have owners.
- **Pause:** data, staffing, safety, or system changes render evaluation unreliable.
- **Stop:** key guardrail breached or pilot model unsuitable; contain and review before proceeding.

## 15. Go/No-Go and Decision Gates

### 15.1. Gate 0 — Candidate Selection

GO when:
- Outcomes and scope are clear.
- Service owner/sponsor confirm.
- Exclusion gates pass.
- Risk and representativeness are assessed.
- Measurement path exists.

NO-GO if ownership/authority or safety paths remain unclear.

### 15.2. Gate 1 — Baseline Readiness

GO when:
- Metric definitions are agreed.
- Source of truth has an owner.
- Baseline includes sufficient context.
- Data quality caveats are recorded.
- Targets do not create perverse incentives.

If data is missing, complete instrumentation/data cleanup first.

### 15.3. Gate 2 — Operational Readiness

GO when:
- Rosters/backups and IC roles are ready.
- Severity/escalation and decision rights are clear.
- Critical runbooks are tested.
- Communication paths and fallbacks work.
- Training/drills are complete.
- Critical findings are closed or risks accepted with proper authority.

### 15.4. Gate 3 — Pilot Operation

GO when:
- Scope and change controls are approved.
- Measurement/dashboards are operational.
- On-call coverage is not degraded.
- Stop/rollback/communication plans are ready.

### 15.5. Gate 4 — Expand

GO when:
- Outcome metrics show meaningful improvement.
- Guardrails are not breached.
- Results do not rely on a single individual.
- Critical actions are verified.
- Owners, capacity, and plans exist for the next group.
- Limitations and differences across service archetypes are understood.

## 16. Evaluating Results and Avoiding False Conclusions

### 16.1. Distinguish "Target Met" From "Real Improvement"

A target might be met because:
- Incident sample size is too small.
- Severity mix shifted.
- Traffic dropped.
- Teams missed recording incidents.
- Alerts were suppressed.
- Handoffs were marked complete without read-back.
- Recoveries were closed prematurely.
- Actions were closed by ticket status without evidence.

Read metrics alongside case samples and audit evidence.

### 16.2. Combine Quantitative and Qualitative Evidence

Use:
- Incident data and telemetry.
- Paging/handoff/communication records.
- Runbook test results.
- Tabletop/simulation evidence.
- Interviews with on-call engineers and stakeholders.
- Postmortem and action verification.
- Customer/business feedback where appropriate.

Quantitative data shows what changed; qualitative data explains why and illuminates what is hard to measure.

### 16.3. State Limitations Explicitly

Reports must record:
- Sample size and severity mix.
- Time period.
- Concurrent changes.
- Missing data.
- Metric definitions and caveats.
- Untested scenarios.
- Confidence/uncertainty.
- What cannot yet be concluded.

If a pilot saw few real incidents, you can conclude process readiness improved via drills and synthetic tests, but you lack sufficient evidence regarding production outcomes.

## 17. Expanding to Other Services

### 17.1. Replicate by Archetype

Group services by characteristics:
- Customer-facing synchronous API.
- Asynchronous/event-driven service.
- Data pipeline or batch job.
- Stateful database/storage.
- Identity/security-critical service.
- Internal platform/shared dependency.
- Third-party integration.

Each archetype has different recovery criteria, signals, dependencies, and risks. Core incident lifecycles can be unified; runbooks and metrics must adapt.

### 17.2. Expand in Waves

- Wave 1: services with high readiness and strong representativeness.
- Wave 2: services with more complex dependencies/coordination.
- Wave 3: critical or specially constrained services after governance and safety are proven.
- Wave 4: shared platforms and cross-service scenarios.

Never use one pilot as proof that all services are ready. Each wave needs gates and owners.

### 17.3. Core Standard vs. Local Adaptation

Core standard may include:
- Severity model.
- Incident roles and command principles.
- Decision/action/timeline records.
- Communication expectations.
- Recovery verification principles.
- Blameless postmortems.
- Training and exercise governance.

Local adaptation may include:
- Service-specific alert thresholds.
- Domain approvers.
- Recovery/data integrity checks.
- Vendor contacts/escalation.
- Runbook commands and dependency maps.
- Business impact metrics.

## 18. Sustainability After the Pilot

### 18.1. Long-Term Ownership

After the pilot ends, assign:
- Who owns the incident process?
- Who updates severity criteria?
- Who maintains IC/on-call rosters?
- Who verifies runbooks and access?
- Who manages the training/drill calendar?
- Who tracks action and postmortem quality?
- Who is accountable for metric/data quality?
- Who approves changes and exceptions?

If all maintenance depends on the program owner, the pilot cannot scale sustainably.

### 18.2. Review Cadence

A reference cadence:
- Weekly during pilot: review blockers, adoption, safety, and metric anomalies.
- After each relevant incident/drill: debrief and assign actions.
- Monthly: review trends, data quality, and action closure.
- Quarterly or risk-based: verify rosters, runbooks, access, integrations, and exercises.
- After major architecture/owner/tooling changes: retest affected capabilities.

Adjust cadence based on criticality, incident frequency, and policy.

### 18.3. Monitoring for Drift

Signs of drift:
- Stale on-call rosters.
- IC candidates leaving teams.
- Broken runbook links/commands.
- Changed vendor contacts.
- Severity criteria no longer fitting.
- Handoffs missing ACKs.
- Overdue actions piling up.
- Dashboards no longer reflecting user journeys.
- Exercises repeatedly postponed.
- Metrics measured differently from original definitions.

Assign owners and review triggers; do not wait for periodic audits if a change has already invalidated a process.

## 19. Sample Pilot Charter

~~~yaml
pilot:
  id: "IM-PILOT-001"
  service: "checkout-api"
  sponsor_role: "Executive Sponsor"
  service_owner_role: "Checkout Service Owner"
  program_owner_role: "Incident Management Program Owner"
  objective: "Improve incident detection, command, handoff and recovery verification"
  scope:
    incident_types:
      - "elevated-api-errors"
      - "payment-confirmation-pending"
    capabilities:
      - "severity-and-declaration"
      - "incident-command"
      - "paging-and-ack"
      - "workstream-coordination"
      - "handoff"
      - "stakeholder-updates"
      - "recovery-verification"
      - "postmortem-actions"
    excluded:
      - "unapproved-production-fault-injection"
  baseline:
    window: "to-be-agreed"
    source_owner: "Measurement Owner"
    data_quality_notes: []
  measures:
    - id: "critical-page-ack-rate"
      definition: "Eligible critical pages acknowledged within policy window"
      baseline: null
      target: null
      guardrail: "No reduction in responder coverage"
    - id: "handoff-readback-rate"
      definition: "Eligible handoffs with recorded read-back and owner acceptance"
      baseline: null
      target: null
      guardrail: "No transfer with unresolved critical ownership gap"
    - id: "recovery-verification-coverage"
      definition: "Recovered incidents with required technical and business/data evidence"
      baseline: null
      target: null
      guardrail: "No closure while critical verification is unknown"
  gates:
    candidate_selection: "pending"
    baseline_ready: "pending"
    operational_ready: "pending"
    pilot_start: "pending"
    expansion: "pending"
  stop_conditions:
    - "Customer impact caused by pilot activity"
    - "Unauthorized production change"
    - "Loss of required safety monitoring"
    - "Unresolved data/security concern"
  review:
    cadence: "weekly"
    final_decision: "expand | adjust | pause | stop"
~~~

This is a sample structure; actual values must be agreed and approved before use.

## 20. Candidate Service Evaluation Scorecard

~~~text
[PILOT SERVICE CANDIDATE SCORECARD]
Service:
Business owner:
Technical owner:
Sponsor:
Candidate reviewer:
Date:

Eligibility gates:
- Accountable service owner: PASS / FAIL
- On-call and backup: PASS / FAIL
- Mitigation authority: PASS / FAIL
- Recovery evidence path: PASS / FAIL
- Safe test/stop path: PASS / FAIL
- Data/security review: PASS / FAIL

Weighted criteria (1-5):
- Representativeness / learning value:
- Ownership / leadership readiness:
- Observability / measurement:
- Operational process readiness:
- Cross-team coordination value:
- Risk controllability:
- Capacity / adoption commitment:

Weighted score:
Key strengths:
Critical gaps:
Required pre-pilot actions:
Risk acceptance authority:
Recommendation: SELECT / CONDITIONAL / DEFER / REJECT
Decision and rationale:
~~~

## 21. Sample Metric Registry and Review Note

~~~markdown
# Incident management pilot metric registry

| Field | Definition |
| --- | --- |
| Metric ID / name | Unique identifier and readable name |
| Objective | Outcome/process/quality/guardrail |
| Numerator / denominator | Exact calculation |
| Inclusion / exclusion | Which incidents/pages/tasks count |
| Start / end event | Timestamp semantics |
| Segmentation | Severity, incident type, service, region |
| Source of truth | System/table/dashboard |
| Data owner | Accountable owner |
| Collection cadence | Real-time / weekly / monthly |
| Baseline window | Dates and context |
| Target / guardrail | Approved threshold |
| Caveats | Missing data and known bias |
| Review owner | Person/role responsible for interpretation |

## Weekly pilot review
- Period / attendees:
- Outcome metrics and trend:
- Adoption/process metrics:
- Safety guardrails:
- Data quality anomalies:
- Incidents/drills reviewed:
- Findings and open actions:
- Decisions / owner / due date:
- Risks and blockers:
- Continue / adjust / pause recommendation:
~~~

## 22. Anti-Patterns When Selecting and Operating a Pilot

| Anti-Pattern | Consequence | Remediation |
| --- | --- | --- |
| Picking the easiest service | Unrepresentative results | Balance readiness and learning value |
| Picking the most critical service for visibility | Risk exceeds control capacity | Apply safety/authority gates |
| Selecting based on the proposer | Lacks transparent criteria | Use scorecards and decision rationales |
| No baseline | Cannot prove improvement | Instrument and baseline before pilot |
| Setting only an MTTR target | Gaming and premature recovery | Use balanced metrics and guardrails |
| Using only averages | Outliers hide distribution | Use medians, percentiles, segmentation |
| Changing multiple capabilities at once | Cannot tell what caused impact | Staged rollout and change log |
| Ignoring data quality | False conclusions | Assign metric owners and caveats |
| No sponsor | Cross-team blockers go unresolved | Assign sponsors and escalation paths |
| No service owner | Nobody sustains the practice | Enforce accountability gate |
| Scaling after one successful drill | Conclusions exceed evidence | Combine live data, drills, and retests |
| Letting pilot run indefinitely | No decisions reached | Timeboxes and decision gates |
| Closing actions by ticket status | Changes remain unverified | Acceptance criteria and evidence |
| Applying one target to every service | Unsuited to archetypes | Core standard + local targets |
| Not defining stop conditions | Pilot may cause additional incidents | Safety plan and stop authority |

## 23. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing Between Three Services

- Service A: representative, many dependencies, enthusiastic owner, decent telemetry; some runbooks need improvement.
- Service B: very ready, few dependencies, rare incidents.
- Service C: critical, missing backup owner, unclear recovery evidence.

**Suggested Answer:** A can be a strong pilot if owner, authority, and safety gates pass; B fits a basic process pilot or comparison but offers lower coordination learning value; C needs ownership/recovery fixes before being chosen for a production pilot.

### Exercise 2 — 30% MTTR Reduction Target

Baseline had three major incidents; post-period had only one minor incident.

**Suggested Answer:** Insufficient sample size or severity comparability to conclude MTTR improved. Report sample size and incident breakdown; add scenario-based evidence and process metrics. Do not claim causal effects.

### Exercise 3 — ACK Rate Rises While False Pages Rise

**Suggested Answer:** Surface outcome improved, but alert-quality guardrail degraded. Check page eligibility, routing, and duplicates; optimize responder coverage without increasing alert fatigue.

### Exercise 4 — Zero Incidents During the Pilot

**Suggested Answer:** Production outcomes cannot be measured during the window. Run synthetic events, tabletops, runbook usability tests, and integration simulations; clearly state that readiness evidence differs from production outcomes.

### Exercise 5 — Service Owner Leaves Mid-Pilot

**Suggested Answer:** Pause expansion; activate backup owner, confirm authority/rosters, transfer knowledge, and re-evaluate gates. Do not let the program owner become the service owner by default.

### Exercise 6 — Recovery Verification Metric Hits 100%

Some incidents were closed while transaction reconciliation remained unknown.

**Suggested Answer:** Metric definition or auditing is insufficient. Inspect evidence and reopen findings; fix the numerator/denominator to count only incidents meeting business/data gates. Do not keep 100% merely because the dashboard says resolved.

### Exercise 7 — Picking Targets From External Benchmarks

An external benchmark states a 2-minute ACK is good.

**Suggested Answer:** Benchmarks are inputs, not default targets. Review response policies, rosters, channels, time zones, severities, and baselines; test and approve an appropriate target.

### Exercise 8 — Pilot Meets Metrics While Team Is Overloaded

On-call staff spend excessive hours on reporting and ceremonies.

**Suggested Answer:** Adoption is not yet sustainable. Measure operational overhead, simplify templates/automation, adjust cadence and resources; do not scale when workload creates risk for shifts.

### Exercise 9 — Another Service Wants Immediate Adoption

The other service is event-driven, and recovery depends on data replay.

**Suggested Answer:** Do not copy runbooks and targets directly. Classify archetype, map dependencies/data integrity, choose recovery metrics, and validate in tabletops/sandboxes before piloting.

### Exercise 10 — Sponsor Wants to Scale Despite Guardrail Breach

During the pilot, an unauthorized change occurred, though outcome metrics looked good.

**Suggested Answer:** Do not expand. Contain and investigate, log the finding, fix authority/change controls, retest, and require risk acceptance under proper authority. Good outcomes do not offset safety gate breaches.

### Exercise 11 — Baseline Affected by Migration

The service recently changed databases and traffic surged during the baseline window.

**Suggested Answer:** Flag the confounder, pick a more stable baseline window if available, segment pre/post migration, or supplement with synthetic tests. If no reliable comparison exists, report uncertainty.

### Exercise 12 — Closing Actions by Ticket Status

An "update runbook" action was marked Done without an independent test.

**Suggested Answer:** The action is not verified. Require evidence, testing by an appropriate user, acceptance criteria, and version updates. Close only once results are confirmed.

### 45-Minute Pilot Charter Drill

- **Minutes 0–5:** Facilitator states program goals and three candidate services.
- **Minutes 5–12:** Team evaluates exclusion gates.
- **Minutes 12–20:** Team computes weighted scores and discusses representativeness/risk.
- **Minutes 20–27:** Team defines scope and writes the outcome statement.
- **Minutes 27–34:** Team selects baselines, metric definitions, targets, and guardrails.
- **Minutes 34–40:** Team defines roles, gates, stop conditions, and timeline.
- **Minutes 40–45:** Team presents select/conditional/defer decision with rationale and unknowns.

Observer evaluates:
- Are gates separated from weighted scores?
- Does the selection balance learning value and risk?
- Do baselines include sources and caveats?
- Do metrics include numerators/denominators and owners?
- Are guardrails measurable with stop authority?
- Is scope controllable?
- Does go/no-go have authority?
- Do conclusions document uncertainty?

## 24. Key Takeaways

Selecting a pilot service is not a contest to find the easiest or most critical service. Start from the outcomes you need to improve, and choose a representative service with proper ownership, telemetry, capacity, and risk controls. Use exclusion gates to filter out services that cannot yet operate safely; then score candidates on learning value, readiness, measurement, coordination, and adoption commitment. Keep scope small enough to control yet realistic enough to exercise the incident lifecycle.

Measure baselines before making changes. Every success criterion needs a definition, source, owner, target, and guardrail. Combine outcome, process, adoption, quality, and sustainability metrics. Use medians/percentiles and segmentation where appropriate; document sample sizes, confounders, and data quality caveats. Define stop conditions and go/no-go gates before the pilot. Expand only when outcomes have evidence, safety guardrails hold, critical findings are addressed, and ongoing owners exist.

**A good pilot does more than prove one service can follow a new process. It reveals what works, what conditions are required, what risks remain, and how to adapt lessons for the next service.**
