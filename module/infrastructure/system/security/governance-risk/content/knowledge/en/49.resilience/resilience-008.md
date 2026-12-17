# Post-disruption review

## Introduction: restoring service is not the end of an incident

An online transaction platform suffers an outage after a configuration change prevents the authentication system from processing logins. Operations rolls back the configuration and the service comes back online. Yet the organization still needs answers to many questions: why was the change deployed without detecting the risk, which alerts fired, did outage duration breach recovery targets, was transaction data lost or duplicated, were customers informed in time, and will remediation prevent a similar incident from recurring?

A **post-disruption review** is a structured process for examining an event that degraded or interrupted operations, systems, or services to understand what happened, what the impact was, how the organization detected and responded, whether recovery met targets, and what must improve. Depending on event type and organizational naming, this process may be called a post-incident review, post-event review, after-action review, or lessons-learned review.

Within the **SECURITY_GOVERNANCE_RISK** module, post-disruption reviews validate organizational resilience using real evidence. Results update the risk register, refine business continuity and disaster recovery plans, adjust controls, remediate weaknesses, review suppliers, and validate risk governance decisions. Reviews must look across impacts on customers, staff, data, obligations, and dependent processes.

The purpose of a review is to learn and strengthen resilience. Rushing to blame individuals discourages information sharing and obscures conditions in processes, technology, or governance that contributed to the event. Organizations still address intentional misconduct or policy breaches through appropriate channels, yet incident analysis should remain evidence-based, fair, and focused on controllable causes.

## 1. What is a post-disruption review?

A post-disruption review is an examination conducted after an event has disrupted, degraded, halted delivery of, or forced failover of operations. The review investigates both the progression of the event and the organization's ability to sustain or restore operations.

Events warranting review can include:

- Outages of critical digital services or systems.
- Cyberattacks, malware, account takeovers, or security incidents.
- Network, power, data center, or cloud infrastructure outages.
- Software defects, bad configuration changes, or failed deployments.
- Hardware failures, facility damage, or environmental incidents.
- Supplier service outages or failure to meet obligations.
- Corrupted, discrepant, lost, or inaccessible data.
- Staffing shortages, process failures, or events disrupting business operations.
- Events impacting human safety or workplace accessibility.

Reviews can follow real incidents, business continuity plan activations, exercises, failovers to standby systems, or near-miss events that nearly caused disruption. Even events with minimal loss can reveal vital insight into latent weaknesses.

### 1.1. Distinguishing review types

| Activity | Focus | Typical timing |
| --- | --- | --- |
| Incident review | Detection, triage, investigation, response, and handling of a specific incident | After containment or per investigation milestones |
| Post-disruption review | Impact on operations, service continuity, and recovery capability | After operations stabilize |
| Business continuity review | Ability to maintain critical processes and continuity plan effectiveness | After BCP activation or exercise |
| Disaster recovery review | Ability to restore systems, data, and infrastructure | After DR activation or exercise |
| After-action review (AAR) | Objectives, plan, what happened, why, and improvements | After an event, operation, or exercise |
| Root cause analysis (RCA) | Causes and contributing conditions producing an issue | During or after investigation |
| Lessons-learned review | Insights translatable into concrete changes | Once sufficient information on the event exists |

These activities can combine into a unified workflow. However, define review questions clearly so teams do not analyze technical root causes alone while ignoring business impact, communications, suppliers, and governance decisions.

### 1.2. Reviews differ from incident reports

Incident reports typically log the event, severity, duration, affected systems, response actions, and status. A post-disruption review goes deeper: examining decision quality, control effectiveness, coordination, attainment of recovery targets, root causes, and required changes.

A report reading "service down 45 minutes, restored" does not explain why the event lasted 45 minutes, whether RTO was breached, whether data was affected, or what the organization must change.

## 2. Objectives of a post-disruption review

**Understand real impact.** Determine which services, processes, customers, data, and obligations were affected, over what scope and duration.

**Assess detection and response.** Check whether alerts were recognized, triaged, escalated, and handled promptly.

**Assess continuity and recovery.** Compare actual outcomes against BIA, RTO, RPO, MTPD/MAO, and approved targets.

**Identify causes and contributing factors.** Examine technical, process, human, supplier, and governance elements.

**Verify control effectiveness.** Determine which controls worked, failed, were bypassed, or missed the scenario.

**Turn lessons into actions.** Assign owners, deadlines, priorities, evidence, and verification criteria.

**Improve risk governance decisions.** Update the risk register, risk appetite, treatments, and residual risk levels where justified.

**Increase resilience.** Shorten outage durations, limit consequences, and improve adaptability to similar events.

Reviews do not exist merely to prove procedures were followed. A procedure may be executed faithfully yet remain ineffective; conversely, teams may recover quickly through improvisation despite gaps in formal plans. Both cases merit analysis to decide what to preserve and what to fix.

## 3. When is a review required?

Organizations should establish trigger criteria before events occur. Reviewing only incidents with large losses misses many early warning signals.

### 3.1. Common triggers

- Incidents reaching internal severity thresholds.
- Critical services disrupted or degraded beyond tolerance.
- Missed RTO, RPO, or MTPD/MAO.
- Activation of BCP, DRP, or alternative operating plans.
- Data lost, corrupted, discrepant, or requiring restoration.
- Impacts on customers, privacy, or reporting obligations.
- Critical suppliers failing SLAs or continuity plans.
- Recurring incidents or clusters of similar events.
- Near misses exposing a weakness capable of causing major disruption.
- Exercises showing plans, staff, or technology fell short.
- Reviews requested by leadership, customers, or regulators.

### 3.2. Review depth and scope

Not every event requires an extensive review. Tiering helps:

| Tier | Example | Review approach |
| --- | --- | --- |
| Minor | Localized incident not affecting critical processes | Brief review logging cause and action |
| Moderate | Service degraded with user impact or standby activation | Cross-functional review analyzing timeline and controls |
| Major | Multiple processes or customers impacted, potential recovery target breach | Formal review with executive sponsorship and action tracking |
| Severe | Broad impact, obligations or safety threatened, crisis activation required | Independent or deep-dive review with governance-level reporting |

Specific thresholds must reflect service criticality, risk appetite, obligations, and the organization's operating model.

### 3.3. Reviews after exercises and near misses

Exercises and near misses reveal unworkable plans before they are needed in a crisis. Record:

- Objectives and scenario established.
- Exercise assumptions and boundaries.
- What teams did vs. what plans stated.
- Which decisions were delayed or lacked information.
- Which capabilities and tools were not ready.
- What changes must finish before the next exercise.

Exercise success does not guarantee success in a live incident. Document differences between test environments and production operations.

## 4. Preparing a post-disruption review

Reviews require a facilitator, defined scope, information sources, and evidence-handling rules. Solid preparation curbs debates based on memory or unverified impressions.

### 4.1. Selecting a facilitator

Facilitators may come from resilience, business continuity, GRC, incident management, or a suitable independent function. For severe events or potential conflicts of interest, consider reviewers who were not directly responsible for the decisions under review.

The facilitator should:

- Define review objectives and questions.
- Compile the participant list.
- Gather records and preserve relevant data.
- Lead interviews and review sessions.
- Distinguish facts, assumptions, and opinions.
- Track outcomes and actions.
- Escalate issues needing decisions.

### 4.2. Defining scope

Scope must specify:

- The event and timeframe.
- Services, systems, sites, and processes.
- Affected customer, staff, or partner segments.
- Involved suppliers and dependencies.
- Recovery objectives to evaluate.
- Phases to examine: preparation, detection, response, continuity, recovery, and post-recovery checks.
- Exclusions and rationale.

Do not let scope expand indefinitely. Out-of-scope issues discovered along the way should be logged and spun off into separate reviews or actions.

### 4.3. Defining review questions

Example questions:

- What happened and when?
- Which services or processes were impacted?
- How did the organization detect the event?
- What decisions were made and based on what information?
- Which plans were activated?
- How did actual recovery times compare to targets?
- Was data lost, corrupted, or duplicated?
- How were customers and stakeholders informed?
- How did suppliers fulfill their responsibilities?
- What worked well and what did not?
- What were the causes and contributing factors?
- What must change, who owns it, and what evidence confirms closure?

### 4.4. Planning and protecting evidence

Identify sources for logs, tickets, emails, alerts, change calendars, call records, status reports, performance metrics, backup logs, and related documents. Store originals or controlled extracts with timestamps, sources, collectors, and methods.

If an event involves security investigations, disputes, or legal obligations, coordinate with authorized functions to preserve evidence and chain of custody. Never alter investigative data merely for an improvement report.

## 5. Collecting data and building a timeline

Timelines anchor event reconstruction and decision review. They distinguish when an event actually began, when it was detected, when it was reported, and when the service recovered.

### 5.1. Timestamps to collect

- Event start or first indicator.
- System or user detection time.
- Event confirmation time.
- Severity classification time.
- Escalation and response team activation time.
- Decision time to activate BCP/DRP.
- Containment action time.
- Recovery start time.
- Service restoration time.
- Confirmation of data and functional stability.
- Incident closure or transition to monitoring.
- Notification times to customers, leadership, or relevant authorities.

### 5.2. Standardizing timestamps

Systems may use different time zones, clocks, and precisions. When constructing timelines:

- State time zones or time standards explicitly.
- Check clock skew across sources.
- Distinguish system timestamps from user-reported times.
- Mark estimated times explicitly where exact data is missing.
- Never invent timestamps to fill gaps.
- Preserve supporting sources for key milestones.

### 5.3. Timeline template

| Time | Event | Source | Decision / action | Person or team |
| --- | --- | --- | --- | --- |
| 09:12 | Login failure rate rises | Monitoring dashboard | Alert generated | Monitoring |
| 09:18 | Service desk receives reports | Ticket | Routed to operations | Service desk |
| 09:27 | Issue traced to auth config | Logs and technical checks | High-severity incident opened | Incident lead |
| 09:35 | Decision to roll back | Change record | Rollback to prior version executed | Operations |
| 09:52 | Login success rate recovers | Monitoring | Continued observation | Operations |
| 10:20 | Functional stability confirmed | Business verification test | Transitioned to post-incident checks | Business owner |

Timestamps above illustrate formatting only. Actual reviews must use the event's real timestamps and data sources.

### 5.4. Distinguishing technical time from business time

Systems may report back up while users still cannot complete transactions due to queued data or an unrecovered dependency. Track:

- Infrastructure readiness time.
- Technical function restoration time.
- Normal business process resumption time.
- Backlog clearance time.
- Time customers actually regain service.

Evaluating based solely on server restart times understates actual disruption duration.

## 6. Assessing impact and blast radius

Reviews must quantify and describe impact across relevant dimensions. Do not rely solely on outage minutes or direct costs.

### 6.1. Service and operational impact

- Which processes stopped or ran in degraded mode?
- How many units, sites, and users were impacted?
- How large was the accumulated backlog?
- Was switching to manual processing required?
- Were dependent workflows or linked services impacted?
- Did recovery require transaction replay or reconciliation?

### 6.2. Customer and stakeholder impact

- Number of affected customers and critical customer segments.
- Severity of impact on service usability.
- Delayed, failed, or duplicated transactions.
- Complaints, support tickets, and reimbursements.
- Impact on partners or suppliers.
- Needs for notifications, guidance, or extra support.

### 6.3. Data impact

- Was data lost, corrupted, discrepant, or inconsistent?
- Was any data accessed or disclosed without authorization?
- Did transactions require reprocessing or reconciliation?
- Were backups sufficiently recent and intact?
- Did restored data preserve full relationships and metadata?
- Were privacy or retention obligations affected?

### 6.4. Financial, legal, and reputational impact

- Handling, recovery, overtime, and specialist consulting costs.
- Lost revenue or delayed transactions.
- Compensation, customer support, and remediation expenses.
- Statutory or contractual reporting/notification obligations.
- Dispute, penalty, or SLA breach risks.
- Impact on trust and partner relationships.

### 6.5. People and safety impact

For events at facilities, plants, or OT environments, evaluate human safety, working conditions, accessibility, and environmental impact. Service restoration must never take priority over the safety of employees, customers, or the public.

### 6.6. Documenting scope and uncertainty

Where exact counts of affected people or records cannot yet be confirmed, document estimated ranges, assumptions, and remaining verification steps. Never present estimates as confirmed figures.

## 7. Assessing recovery objectives and resilience

Compare actual outcomes against targets defined in BIA, BCP, DRP, SLAs, and governance records.

### 7.1. RTO — Recovery Time Objective

RTO is the target duration for recovering an activity or system after disruption, per organizationally approved definitions and scope.

Reviews should determine:

- Was RTO set for the service, system, or process?
- When did the RTO clock start per organizational methodology?
- Until what milestone was actual recovery measured?
- Were technical recovery and business recovery distinguished?
- Was RTO met or is an exception needed?

### 7.2. RPO — Recovery Point Objective

RPO expresses the maximum time-based data loss target the organization accepts post-incident. Reviews must compare the latest recoverable data point against the required data point while verifying integrity and usability.

Restoring a backup does not automatically prove RPO attainment. Determine what data was actually lost or needed reconstruction and the timestamp of the latest consistent data state.

### 7.3. MTPD/MAO — maximum tolerable period of disruption

Maximum Tolerable Period of Disruption (MTPD) or Maximum Acceptable Outage (MAO) describes the longest outage an organization can tolerate before consequences become intolerable under its own assessment. Terminology and usage vary across methodologies.

Reviews must evaluate whether actual downtime approached or breached this limit and whether interim measures kept operations acceptable.

### 7.4. Example target comparison

| Metric | Approved target | Actual outcome | Assessment |
| --- | --- | --- | --- |
| Service RTO | 60 minutes | 75 minutes | Missed |
| Data RPO | 15 minutes | 8 minutes of data requiring reconstruction | Met assuming verified data |
| MTPD | 4 hours | 75 minutes of service outage | Not breached, though RTO still missed |

Table values are illustrative. RTO/RPO calculation rules and sign-off criteria must be agreed upfront. Staying within MTPD does not imply all other recovery targets were met.

### 7.5. Assessing real capability

Beyond timings, examine:

- Capacity to handle post-recovery load surges.
- Data integrity and consistency.
- Manual operation or workaround capability.
- Staffing capacity and emergency access rights.
- Dependencies on suppliers and other services.
- Ability to sustain service over extended durations.
- Ability to safely fail back to normal operations.

## 8. Assessing detection, response, and communications

An organization with strong technology can still suffer prolonged outages if detection lags, command is unclear, or communications misfire.

### 8.1. Detection and confirmation

- Did alerts fire promptly?
- Did monitoring cover the service and its dependencies?
- Were alerts false or ignored?
- Did staff know how to report the event?
- Was incident confirmation time reasonable?
- Were pre-incident warning signs missed?

### 8.2. Triage and escalation

- Did severity ratings reflect actual impact?
- Were criteria clear for activating response or crisis teams?
- Were decision-makers reachable and empowered?
- Was information exchange complete across SOC, IT, business, GRC, and leadership?
- Were there bottlenecks or unclear handoffs?

### 8.3. Response and containment

- Did initial actions reduce impact?
- Were risks assessed before isolating or shutting down systems?
- Were evidence and investigative data preserved?
- Did actions avoid spreading the incident or causing further data loss?
- Were emergency change procedures followed properly?
- Were workarounds available to sustain service?

### 8.4. Internal and external communications

- Who owned message approval?
- Did employees and customers receive actionable guidance?
- Were messages consistent with verified facts?
- Were suppliers, partners, or regulators notified as required?
- Were updates issued as conditions evolved?
- Were notices, timestamps, recipients, and channels archived?

Notifications must be accurate and timely per applicable obligations. When root cause is still unknown, share confirmed status and guidance, then update as new facts emerge. Never speculate on causes or promise unverified recovery times.

## 9. Assessing coordination and roles

Disruptions routinely cross team boundaries. Reviews must establish who coordinated, who decided, and who supplied information.

### 9.1. Typical participating roles

- Incident commander or incident lead.
- IT, cloud, network, and application operations.
- SOC and cybersecurity response teams.
- Business continuity and disaster recovery.
- Business process owners.
- CISO, CIO, and relevant executives.
- GRC, risk management, compliance, and privacy.
- Communications, customer care, and legal.
- Suppliers, partners, and data processors.

### 9.2. Coordination assessment questions

- Were contact lists and deputies up to date?
- Were roles clear before the event occurred?
- Were emergency decision authorities understood?
- Did multiple teams take conflicting actions?
- Was status updated in a single source of truth?
- Did suppliers engage per responsibilities and timelines?
- Were handoffs clear across response, recovery, and normal operations?

### 9.3. Illustrative RACI

| Activity | Incident lead | IT / Operations | Business owner | GRC / Resilience | Executive |
| --- | --- | --- | --- | --- | --- |
| Triage and coordinate incident | A/R | C | C | C | I |
| Technical recovery | C | A/R | C | I | I |
| Validate business processes | C | R | A | C | I |
| Assess impact and obligations | C | C | R | A/R per scope | I |
| Major crisis decisions | R | C | C | C | A |
| Coordinate post-disruption review | C | C | C | A/R | I |
| Approve improvement actions | C | R | R | C | A per authority |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Actual matrices must fit the organization's structure and do not replace approved incident command procedures.

## 10. Analyzing root causes and contributing factors

Root cause analysis seeks to explain why the event happened and why preventive, detective, response, or recovery layers did not curb impact as intended.

### 10.1. Distinguishing proximate causes from systemic causes

For example, a service stops after an authentication config change:

- **Proximate event:** service fails to authenticate login requests.
- **Contributing condition:** new config is incompatible with a dependent component.
- **Control gap:** pre-deployment testing omitted cross-system auth flows.
- **Governance factor:** change workflow did not require sign-off from dependent service owners.
- **Detection factor:** alerts generated but did not escalate quickly due to poorly tuned thresholds.

Writing only "staff misconfigured" fails to explain why the change reached production, why testing missed it, and why impact persisted.

### 10.2. 5 Whys method

Ask "why" sequentially to probe beneath surface symptoms:

1. Why could users not sign in? Because auth configuration was incompatible.
2. Why did an incompatible config enter production? Because testing omitted the dependent component.
3. Why was the dependent component untested? Because dependency diagrams were outdated.
4. Why were diagrams outdated? Because change workflows did not require dependent owner confirmation.
5. Why did the workflow lack that requirement? Because dependency management ownership was undefined.

Answers remain hypotheses until corroborated by records, interviews, and data. Exactly five questions are not required; stop once actionable, evidenced causes are identified.

### 10.3. Fishbone / Ishikawa

Factors can be grouped across:

- People and capability.
- Processes and standards.
- Technology and architecture.
- Data and monitoring.
- Suppliers and dependencies.
- Environment and external conditions.
- Governance, resources, and decisions.

### 10.4. Event-chain analysis

Examine:

- Triggering event.
- Preventive layers that could have stopped the event.
- Detective layers that could have recognized it sooner.
- Containment actions that could have capped impact.
- Continuity options that could have sustained operations.
- Recovery capabilities that could have shortened disruption.

### 10.5. Avoiding hindsight bias

After outcomes are known, prior warnings look obvious and people seem certain others should have known. Reviews must inspect what information was actually available at each decision point, what authority decision-makers held, what pressures existed, and what operating conditions applied. This supports fair evaluation and targeted improvements.

## 11. Evaluating control effectiveness

Reviews must verify whether controls operated as designed, covered the scenario, and delivered intended outcomes.

### 11.1. Preventive controls

Examples:

- Change approvals and pre-deployment testing.
- Environment and admin privilege segregation.
- Redundant architecture and single-point removal.
- Standard configuration management.
- Supplier change controls.

Question: did controls prevent the triggering condition? If not, what flaws existed in design, scope, or execution?

### 11.2. Detective controls

Examples:

- Availability and performance monitoring.
- Error and anomaly alerting.
- Post-recovery data reconciliation.
- Supplier SLA tracking.
- Capacity or backup failure alerts.

Question: did the organization detect early? Did alerts reach the right people with clear escalation criteria?

### 11.3. Response and recovery controls

Examples:

- Incident response plan.
- Business continuity plan.
- Disaster recovery plan.
- Runbooks and contact lists.
- Backup/restore and failover.
- Manual operating procedures.

Question: were plans activated on time, adequately resourced, sequenced properly, and executable under live conditions?

### 11.4. Governance and oversight controls

Examples:

- Risk and resilience reporting.
- BIA, RTO/RPO, and dependency reviews.
- Exercise result reviews.
- Remediation action tracking.
- Exception and risk acceptance approvals.

Question: did leadership receive necessary information, were decisions documented, and were actions tracked to verified closure?

### 11.5. Checking both design and operation

A DR plan may be well written yet lack fresh backups; a backup job may succeed yet fail to restore the application; failover may work yet fail to sync data. Reviews must examine real evidence and dependencies, not merely verify document existence.

## 12. Assessing recovery and return to normal operations

Recovery does not end when the service restarts. Confirm stable operation, consistent data, cleared backlogs, and safe removal of temporary controls.

### 12.1. Technical validation

- Systems and dependent components operate normally.
- Configurations are verified and documented.
- Monitoring, alerting, and logging are active.
- Fresh backups run on schedule.
- Emergency accounts or temporary privileges are revoked.
- Vulnerabilities or makeshift configs introduced during recovery are resolved.

### 12.2. Business validation

- Users can complete workflows.
- Backlogged transactions are processed and reconciled.
- Data is accurate, complete, and consistent.
- Customers receive needed guidance or support.
- Manual workflows are concluded or handed back.
- Operations teams confirm service stability.

### 12.3. Failing back from standby to primary

Failback can create new risks. Define:

- Conditions permitting failback.
- Who approves and coordinates.
- How data synchronizes across environments.
- Rollback plan if failback fails.
- Post-cutover monitoring approach.
- When emergency status concludes.

### 12.4. Removing temporary controls

During incidents, organizations may grant emergency privileges, open temporary firewall rules, or use manual workarounds. Once stabilized, review and revoke temporary privileges, configs, or measures no longer needed.

## 13. Assessing suppliers and external dependencies

Many disruptions start in an external component yet impact organizational services. Reviews must check both supplier accountability and internal dependency management.

### 13.1. Assessment questions

- When did the supplier detect and notify the event?
- Was provided information sufficient to assess impact?
- Were SLAs and recovery commitments met?
- Were standby options or alternative suppliers available?
- Was support access properly controlled?
- Could logs and investigative evidence be obtained?
- Was data restored completely?
- Did contracts specify responsibilities and escalation paths?
- Does the organization periodically review supplier continuity plans?

### 13.2. Second-tier dependencies and supply chains

A supplier may depend on cloud platforms, data centers, telecom networks, or other subprocessors. Examine critical dependencies and check whether the supplier's continuity plans cover them.

### 13.3. Evidence from suppliers

Request incident reports, timelines, root cause analyses, recovery results, scope details, remediation measures, and retest evidence. Cross-check consistency against the organization's own monitoring data and observed impacts.

## 14. Lessons learned and turning lessons into actions

A review creates value only when findings translate into concrete, tracked changes.

### 14.1. Distinguishing lessons from actions

**Lesson:** "Authentication failure alerts did not escalate because monitoring thresholds tracked only system-wide error rates."

**Action:** "Monitoring owner updates alerts per critical auth flow, tests alerting in staging, and verifies escalation to incident lead before the approved due date."

A lesson states what to understand; an action specifies a verifiable, executable change.

### 14.2. Identifying action types

- Fixing technical root causes.
- Improving architecture or eliminating single points of failure.
- Updating BIA, BCP, DRP, or runbooks.
- Improving monitoring and alerting.
- Clarifying decision authority and responsibilities.
- Adding training or exercises.
- Modifying supplier contracts or monitoring.
- Improving change, configuration, and release management.
- Updating risk appetite, risk register, or triage criteria.

### 14.3. Prioritizing actions

Prioritize based on:

- Risk severity if left unaddressed.
- Likelihood of recurrence.
- Scope of impacted systems and processes.
- Mandatory obligations or deadlines.
- Dependency depth and cascading potential.
- Required time and resources.
- Availability of interim risk reduction.

Do not prioritize merely by ease of implementation. A quick documentation update may reduce far less risk than a longer technical improvement.

### 14.4. Criteria for strong actions

Each action should specify:

- Action ID linked to the event/review.
- Description of issue and root cause.
- Expected outcome.
- Owner with authority and resources.
- Due date and interim milestones.
- Interim risk during remediation.
- Completion evidence.
- Verifier and verification criteria.
- Status, extension history, and closure decision.

### 14.5. Verifying post-remediation effectiveness

Do not close actions simply because a document was edited or a ticket closed. Verify the change is deployed, works properly, and is sustainable. For recovery actions, re-exercising, restore tests, failover tests, or recovery-time checks may be necessary.

## 15. Updating risk registers and resilience plans

Review findings may show prior risk assessments underestimated likelihood, impact, or control effectiveness.

### 15.1. Updating the risk register

Examine:

- Need risk scenarios be added or revised?
- Has inherent risk shifted due to new conditions?
- Did existing controls perform as expected?
- Does residual risk require adjustment?
- Are there supplier or data risks?
- Are owners and remediation deadlines clear?
- Does risk require acceptance or escalation?

Do not automatically raise or lower risk scores simply because one incident occurred. Evaluate frequency, impact, scope, controls, and new evidence.

### 15.2. Updating BIA

Reviews may reveal:

- Process criticality has changed.
- Unrecorded data or supplier dependencies exist.
- Cumulative impact escalates faster than assumed.
- MTPD/MAO are no longer appropriate.
- A manual procedure cannot be sustained as expected.

### 15.3. Updating BCP and DRP

Review:

- Activation triggers.
- Roles and contact lists.
- Alternative operating plans.
- Recovery priority sequences.
- Runbooks and emergency privileges.
- Backup, restore, failover, and failback.
- Backup communication channels.
- Supplier dependencies.
- Recovery verification criteria.

### 15.4. Updating risk appetite and thresholds

If the organization repeatedly breaches disruption thresholds or misses recovery targets, evaluate whether risk appetite, service targets, resilience budgets, and control investments remain aligned. Changes to risk appetite must be decided by authorized leadership and never used to legitimize ignoring mandatory obligations.

## 16. Running the After-Action Review session

Sessions need structure so stakeholders build a shared picture of the event and agree on actions.

### 16.1. Pre-session preparation

- Circulate objectives, scope, and agenda.
- Share preliminary timeline and verified facts.
- Invite participants across event phases.
- Prepare questions, records, and decision logs.
- Communicate rules for fair discussion and confidentiality.
- Define how disputed points will be handled.

### 16.2. Session structure

1. Reiterate objectives and scope.
2. Confirm impacts and timeline.
3. Review pre-event readiness.
4. Review detection, triage, and escalation.
5. Review response, continuity, and recovery.
6. Review communications and coordination.
7. Identify what worked well.
8. Identify gaps and causes.
9. Agree on lessons and actions.
10. Assign owners, deadlines, evidence, and reporting cadence.

### 16.3. Questions supporting fair discussion

- What was expected to happen?
- What actually happened?
- What information was available at decision time?
- What conditions helped the team perform well?
- What slowed or complicated the response?
- Which plan assumptions proved wrong?
- Were any warning signs visible beforehand?
- What small change could substantially cut risk?
- What leadership support or decisions are needed?

### 16.4. Recording disagreements

If teams hold differing interpretations, record viewpoints, evidence, and items needing verification. Do not force consensus when facts are insufficient. Assign follow-up investigation actions and set a review checkpoint.

## 17. Reporting review outcomes

Reports must equip leadership to understand the event, impact severity, root causes, recovery capability, and required action decisions.

### 17.1. Report structure

1. Executive summary.
2. Review objectives, scope, and methodology.
3. Event description and classification.
4. Timeline and evidence sources.
5. Impact on services, customers, data, and obligations.
6. Comparison of RTO, RPO, MTPD/MAO, and SLAs.
7. Evaluation of detection, response, communications, and recovery.
8. Root cause and contributing factor analysis.
9. Effective controls and weaknesses.
10. Lessons and recommendations.
11. Action plan, owners, deadlines, and priorities.
12. Residual risk, limitations, and required decisions.

### 17.2. Distinguishing facts, analysis, and conclusions

Reports should separate:

- **Fact:** verified data with cited sources.
- **Assumption:** assumptions used in analysis.
- **Analysis:** interpretation of relationships among facts.
- **Finding:** weakness or unmet criterion.
- **Conclusion:** conclusion within review scope.
- **Recommendation / action:** proposed or agreed change.

Separating these layers shows readers which conclusions are proven and which items require further verification.

### 17.3. Distribution and security

Reports may expose architectures, vulnerabilities, customer details, or response internals. Classify, restrict recipients, use approved channels, and determine which portions may be shared with customers or external parties.

## 18. Post-disruption metrics

Metrics must be interpreted in context. Optimizing one metric in isolation can drive unintended behavior.

| Metric | Meaning | Notes |
| --- | --- | --- |
| Time to Detect (TTD) | Time from event start to detection | Define start milestone and time source |
| Time to Acknowledge | Time from alert to human acknowledgment | Does not mean the incident is understood |
| Time to Respond | Time until meaningful response action begins | Define qualifying actions |
| Time to Contain | Time to bound scope or impact | Depends on incident type |
| Time to Recover | Recovery duration per defined criteria | Distinguish technical vs. business |
| RTO attainment | Rate of meeting RTO targets | State scope and calculation method |
| RPO attainment | Rate of meeting RPO targets | Verify data consistency |
| Service availability | Service availability during the period | Include functional degradation |
| Data reconciliation rate | Share of data/transactions reconciled post-recovery | Define denominator and discrepancies |
| Repeat incident rate | Rate of recurring events by root-cause group | Classify causes consistently |
| Action closure effectiveness | Share of actions verified effective | Do not count closed tickets alone |
| Exercise success rate | Attainment of exercise objectives | Factor in scenario limits |
| Supplier recovery performance | Degree suppliers met recovery commitments | Cross-check contracts against real data |

### 18.1. Metrics require definitions

Each metric should specify:

- Objective and formula.
- Start and end milestones.
- Service or process scope.
- Data source and owner.
- Reporting period and missing-data handling.
- Alert threshold and breach action.

### 18.2. Do not confuse speed with quality

Fast recovery leaving corrupted data or unrevoked emergency privileges remains a poor outcome. Pair recovery speed with data quality, service level, customer impact, security, and post-recovery sustainability.

## 19. Records and evidence to retain

A review record package should allow others to reconstruct the event and verify actions.

It may include:

- Incident ID, timestamps, severity, and event description.
- Applicable versions of BIA, BCP, DRP, and runbooks.
- Alerts, logs, tickets, and timeline.
- Activation and escalation decisions.
- Communication and notification logs.
- Impact data, customer scope, and transaction records.
- Backup, restore, failover, and failback outputs.
- Supplier reports and SLAs.
- Interview notes and AAR session minutes.
- Root cause analysis and assumptions.
- Control evaluation results.
- Lessons list and action tracker.
- Risk acceptance or extension decisions.
- Verification evidence and closure approvals.

### 19.1. Metadata for review records

| Field | Content |
| --- | --- |
| Review ID | Post-disruption review identifier |
| Incident / Event ID | Linked event identifier |
| Service / Process | Affected service or process |
| Review owner | Facilitator |
| Review scope | Scope and period |
| Severity | Event severity |
| Timeline reference | Timeline record and sources |
| Impact summary | Summary of impacts |
| Recovery objectives | Applicable RTO, RPO, MTPD/MAO |
| Root cause status | Verified cause or remaining hypothesis |
| Risk IDs / Control IDs | Links to risk and control registers |
| Action IDs | Improvement actions |
| Approval | Report approver |
| Evidence location | Storage repository location |
| Classification / retention | Classification tier and retention period |

### 19.2. Protecting data and evidence

Logs, reports, and review records may contain personal data, credentials, vulnerabilities, or architecture details. Restrict access, minimize unnecessary data, protect integrity, and enforce retention limits. If records relate to investigations or disputes, coordinate preservation requirements with legal and authorized functions.

## 20. Practical scenario: transaction platform disruption

An online transaction platform goes down after an authentication service configuration change. Users cannot sign in, and several submitted transactions receive unclear responses. Operations rolls back the config and restores the service. A review is opened because a critical service was disrupted with potential transaction data impact.

### 20.1. Scoping

The review covers the authentication platform, transaction APIs, transaction ledger, monitoring, change workflow, and supporting suppliers. The window examined runs from the first indicator until queued transactions are reconciled.

### 20.2. Building the timeline

The team gathers auth logs, monitoring alerts, change records, service desk tickets, incident team chats, and transaction data. Timestamps normalize to a single time zone; unverified milestones are marked as estimates.

### 20.3. Assessing impact

The team quantifies affected users, login outage duration, failed or replayable transactions, support ticket volume, and SLA impact. Transaction data is reconciled to confirm zero duplicates or losses.

### 20.4. Comparing recovery objectives

Approved RTO was 60 minutes, yet recovery took 75 minutes. RPO was set at 15 minutes; data requiring reconstruction spanned roughly 8 minutes and was reconciled. Results show RTO missed while RPO met based on verified data. The review documents calculation rules and scope.

### 20.5. Root cause analysis

The config change was untested against a dependent auth component. Dependency maps were outdated; the change workflow did not require dependent service owner approval. Error-rate alerts fired yet failed to escalate because monitoring thresholds checked only aggregate error rates.

### 20.6. Control evaluation

Rollback worked and enabled fast recovery. However, gaps existed in pre-deployment testing, dependency management, alert triage, and post-recovery data validation. Emergency communications worked well yet lacked unified customer notice templates.

### 20.7. Actions

- Update dependency maps and owners for auth components.
- Add integration testing before critical changes.
- Tune alerts by business workflow.
- Periodically drill rollback and failback.
- Add post-recovery transaction reconciliation steps.
- Update communication templates and contact lists.
- Revalidate RTO targets against current capabilities and architecture.

Each action receives an owner, deadline, evidence, and verifier. The review closes after report approval; improvement actions continue tracking until completed and verified effective.

## 21. Common mistakes

- **Confirming only that the service came back online.** Neglecting data, backlogs, and business operations.
- **Looking only at technical causes.** Ignoring impacts, decisions, communications, and suppliers.
- **Relying on memory.** Timelines lack sources and invite hindsight bias.
- **Blaming individuals prematurely.** Missing systemic conditions and control gaps.
- **Equating server recovery with service recovery.** Users may still be unable to finish workflows.
- **Not comparing against RTO/RPO/MTPD.** Organization cannot tell if resilience targets are realistic.
- **Logging lessons without assigning actions.** No changes occur post-review.
- **Actions lacking verification criteria.** Tickets close while risks persist.
- **Ignoring emergency access and temporary configs.** Temporary rights become permanent.
- **Overlooking supplier dependencies.** Internal plans stall when external parties fail.
- **Failing to preserve evidence.** Hard to verify progression or satisfy investigative demands.
- **Not updating BIA/BCP/DRP.** Plans continue resting on flawed assumptions.
- **Not extending lessons to similar systems.** Weaknesses remain elsewhere.
- **Closing the review before actions are verified.** Equating reporting with remediation.
- **Measuring success solely by recovery time.** Neglecting data quality and customer impact.

## 22. Self-check for a post-disruption review

When preparing or reviewing a post-disruption review, ask:

1. Are triggers, objectives, and review scope clearly defined?
2. Is the facilitator suitable and sufficiently independent from the subject under review?
3. Does the timeline cite sources, time zones, and confidence levels per milestone?
4. Have impacts on services, customers, data, finances, and obligations been assessed?
5. Is outage duration measured from a business perspective?
6. Are RTO, RPO, and MTPD/MAO compared against actual outcomes?
7. Have detection, escalation, response, and communications been examined?
8. Was data reconciled and integrity verified post-recovery?
9. Were suppliers and external dependencies assessed?
10. Are root causes and contributing factors backed by evidence?
11. Were preventive, detective, response, and recovery controls evaluated?
12. Have lessons turned into actions with owners, deadlines, and criteria?
13. Do the risk register, BIA, BCP, and DRP need updates?
14. Were emergency access, configs, and temporary measures reviewed post-recovery?
15. Are review records and evidence protected, approved, and retained properly?

Where answers remain unclear, log gaps, accountable owners, and next verification steps. Never conclude resilience improved merely because a review report was completed.

## Conclusion

Post-disruption reviews help organizations understand how events affected operations, whether detection and response worked effectively, whether recovery met objectives, and what must improve. Reviews must rest on sourced timelines, multi-dimensional impact assessments, actual vs. target RTO/RPO/MTPD comparisons, root cause analysis, and evaluations across preventive, detective, response, and recovery control layers.

Outcomes must convert into actions with owners, deadlines, evidence, and verification criteria while updating the risk register, BIA, BCP, DRP, controls, and supplier agreements as needed. A fair, structured review process followed through to completion helps organizations learn from events, cut recurrence, and improve service continuity across future disruptions.
