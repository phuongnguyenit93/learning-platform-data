# Board Reporting

## Scenario: Reporting Information Security Risk to the Board of Directors

The following scenario simulates how an enterprise synthesizes information security risk governance data into a report for the Board of Directors (Board). The objective is to help the Board understand risks that could affect organizational strategy, customers, services, and obligations; evaluate control effectiveness; examine trends; and make decisions regarding risk appetite, resources, or risk acceptance levels.

All enterprise names, figures, thresholds, and events in this case study are hypothetical for educational purposes. In real-world application, organizations must substitute verified data, approved risk appetite, and their own reporting requirements.

## 1. Enterprise Context

Sao Viet Company is a hypothetical enterprise providing an order management and customer data software platform for small and medium-sized businesses. The platform runs on cloud infrastructure and integrates with payment gateways, email services, customer support providers, and several partner APIs.

The business operates three critical services:

- **Order platform:** receives, processes, and updates order statuses for enterprise customers.
- **Customer profile management:** stores contact details, account configurations, and interaction histories.
- **Partner integrations:** exchanges order data and transaction statuses with external systems.

Prolonged disruptions could prevent customers from processing orders, delay deliveries, block data lookups, and surge support volume. Unauthorized data disclosure or modification could harm customers, trigger contractual liabilities, and erode trust.

Executive management handles day-to-day operations. The Board oversees strategy, risk acceptance levels, governance capability, and matters exceeding executive authority. The Risk Committee assists the Board with deep-dive reviews between meetings.

## 2. Board Requirements

Following platform changes and service expansion, the Board requires quarterly reports to answer six questions:

1. Which information security risks could significantly impact business objectives?
2. Which risks currently exceed appetite or are trending worse?
3. Are critical controls genuinely operating with supporting evidence?
4. How are incidents, audit findings, and exceptions evolving?
5. What issues is executive management addressing, who is accountable, and when will they finish?
6. What decisions or oversight directives must the Board issue?

The Board does not ask to see raw logs, full vulnerability lists, or individual operational tickets. Those datasets are inputs for management analysis. Board-level reporting must translate them into impacts, trends, threshold breaches, treatment options, and required decisions.

## 3. Reporting Scope and Principles

The Chief Information Security Officer (CISO) collaborates with GRC, risk owners, technology, operations, privacy, legal, and vendor management to prepare the report. Hypothetical quarterly scope covers:

- the three critical services listed above;
- cloud assets and applications supporting the services;
- customer data and order data;
- IAM, vulnerability management, backup, logging, change management, and third-party risk controls;
- in-period incidents, exceptions, findings, and remediation actions.

The report applies these principles:

- **Focus on impact:** express risks through effects on customers, services, data, finances, legal standing, and reputation.
- **State appetite clearly:** compare residual risk against approved thresholds.
- **Separate facts from judgment:** clearly distinguish verified figures, estimates, assumptions, and uncertainties.
- **Do not hide data gaps:** explicitly note unmeasured scope or missing evidence.
- **Link accountability and action:** every critical issue carries a risk owner, control owner, timeline, and escalation mechanism.
- **Request specific decisions:** state what the Board must approve, mandate, or acknowledge.

## 4. Input Data

The GRC team gathers data from designated sources. The table below illustrates data inputs and usage.

| Source | Input Data | Use in Report |
|---|---|---|
| Risk register | Scenarios, risk scores, owners, appetite, treatment plans | Select critical risks and identify trends |
| Control inventory | Objectives, scope, owners, frequencies, statuses | Assess coverage and control health |
| Control testing | Test samples, outcomes, findings, evidence | Verify design and operation |
| Incident register | Incidents, severities, impacts, root causes, actions | Identify occurred events and lessons |
| Vulnerability platform | Vulnerabilities, assets, severities, remediation SLAs | Assess exposure and backlog |
| IAM/PAM | Privileged accounts, MFA, permissions, review results | Assess access risk |
| Backup/DR | Backup jobs, restore tests, RTO/RPO, and failures | Assess recoverability |
| Third-party register | Critical vendors, assessments, exceptions, incidents | Assess supply chain risk |
| Audit/finding tracker | Findings, severities, root causes, remediation deadlines | Track independent issues and actions |
| Finance/business data | Costs, services, customers, operational impacts | Translate technical issues into business impact |

Each source has an accountable owner, data cutoff timestamp, and verification rules. If tool data omits an environment or unit, the missing scope must be noted in the report. Never infer that zero findings means zero risk.

## 5. Pre-Aggregation Data Verification

Before putting figures into the report, the GRC team executes these steps:

1. Reconcile asset scope against inventories and the critical services list.
2. Verify risk IDs, control IDs, owners, and relationship links.
3. Verify data periods, update timestamps, and authoritative sources.
4. Detect duplicate, missing, overdue, or status-inconsistent records.
5. Reconcile dashboard numbers against source evidence or test samples.
6. Confirm critical findings with owners and technical teams.
7. Document assumptions, unverified items, and data limitations.

For example, MFA coverage must use in-scope privileged accounts as the denominator, not total users in the identity directory. Backup job success rate must be distinguished from service recoverability rate, because successful backup jobs do not prove data and applications restore properly.

## 6. Risk Appetite and Rating Methodology

In this scenario, the Board approved a principle that residual information security risk for critical services must remain low or medium. Scores of 10 or higher on a 5x5 scale must be escalated for treatment plan review and decision. This is an illustrative case study threshold, not a universal standard.

GRC uses 1-to-5 scores for likelihood and impact. Risk score equals likelihood multiplied by impact. Scoring requires qualitative descriptions applied consistently; multiplication aids categorization rather than replacing scenario analysis.

| Score | Likelihood | Impact |
|---|---|---|
| 1 | Rare | Negligible |
| 2 | Unlikely | Limited |
| 3 | Possible | Significant |
| 4 | Likely | Severe |
| 5 | Almost certain or clear trend observed | Very severe |

Illustrative classification:

| Total Score | Level | Handling |
|---|---|---|
| 1–4 | Low | Manage via routine processes |
| 5–9 | Medium | Monitor periodically and maintain controls |
| 10–14 | High | Require treatment plan, owner, and deadline; report to Risk Committee |
| 15–25 | Very High | Urgent escalation, consider immediate safeguards and executive decision |

Inherent risk reflects the scenario prior to factoring in control effectiveness. Residual risk reflects risk after considering operating controls backed by evidence. Do not lower scores merely because an action was proposed or a tool was purchased.

## 7. Critical Risk Portfolio

After reconciling the risk register, GRC selects five scenarios with significant impact on critical services. Scores below are hypothetical examples for the reporting period.

| ID | Risk Scenario | Inherent Risk | Residual Risk | Vs. Appetite | Trend |
|---|---|---:|---:|---|---|
| R-01 | Ransomware or sabotage disrupts the order platform | 20 (4x5) | 12 (3x4) | Exceeds threshold | Increasing |
| R-02 | Privileged account compromise and abuse | 20 (4x5) | 8 (2x4) | Within threshold | Stable |
| R-03 | Cloud provider or shared service outage | 16 (4x4) | 12 (3x4) | Exceeds threshold | Increasing |
| R-04 | Customer data exposure via misconfiguration or improper sharing | 15 (3x5) | 10 (2x5) | Exceeds threshold | Stable |
| R-05 | Critical vulnerability exploited on Internet-facing systems | 16 (4x4) | 9 (3x3) | Within threshold, near limit | Slightly decreasing |

Three risks—R-01, R-03, and R-04—exceed the escalation threshold. R-05 sits within threshold yet needs monitoring because patch backlogs miss target. R-02 scores below threshold, yet privileged controls and exception reviews must still be sustained.

### Individual Risk Analysis

**R-01 – Disruption from ransomware or sabotage.** The order platform depends on applications, databases, identity, cloud, and backups. Existing controls include EDR, network segmentation, backups, monitoring, and DR plans. Residual risk stands at 12 because one critical service has not completed end-to-end recovery testing and several admin privileges missed review deadlines. Executive management must complete restore tests, verify copy isolation, and check containment procedures.

**R-02 – Privileged account compromise.** MFA, PAM, access approvals, and sign-in monitoring have substantially reduced likelihood. However, four privileged accounts still do not meet internal MFA standards; these accounts are governed by time-bound transitional safeguards. Exceptions must be eliminated or alternative controls proven effective before expiration.

**R-03 – Cloud provider or shared service outage.** Critical services rely on shared cloud components, DNS, and identity services. Redundancy exists, yet has not been fully tested under multi-dependency degradation scenarios. Residual risk is 12. Executive management must present concentration-reduction plans, failover testing, and confirmed vendor coordination responsibilities.

**R-04 – Customer data exposure.** Risk stems from storage configurations, sharing permissions, APIs, and support accounts. Classification, encryption, access reviews, and export monitoring are deployed, yet review evidence for several partner integrations is incomplete. Access assessments, data flow reviews, and sharing conditions require completion.

**R-05 – Vulnerability exploitation.** Vulnerability scanning and patching operate, yet in-SLA remediation falls short of target. Residual risk is 9, near the escalation threshold. Prioritize Internet-facing assets, exploitable vulnerabilities, and systems supporting critical services.

## 8. Critical Control Health

GRC compiles control metrics from source systems. The goal is showing whether risk-reducing measures operate across required scope.

| Control / Metric | Current Result | Target | Rating | Risk Implication |
|---|---:|---:|---|---|
| MFA for privileged accounts | 196/200 = 98% | 100% | Needs improvement | 4 exempted accounts remain, linked to R-02 |
| Critical vulnerabilities fixed within SLA | 87/100 = 87% | >=95% | Weak | Backlog increases exposure, linked to R-05 and R-01 |
| Critical service restore tests passed | 9/10 = 90% | 100% | Partially effective | One service lacks proven recoverability, linked to R-01 |
| Timely privileged access reviews | 94% | 100% | Needs improvement | Several privileges unconfirmed, linked to R-02 and R-04 |
| Critical vendors with valid assessments | 8/10 = 80% | 100% | Weak | Two vendors lack updated assessments, linked to R-03 and R-04 |

Results should not be collapsed into one average score. Each metric has distinct denominators, criticality, and meaning. For example, 98% MFA looks strong, yet the remaining four accounts are privileged and require scrutiny of privilege level, access scope, and compensating measures.

### Findings and Remediation Actions

During the period, the organization has 14 open high-severity findings; 5 are overdue and 3 are repeat findings from last period. Two involve recovery testing, two involve access reviews, and one involves vendor files. The rest span vulnerability management and cloud configuration.

Executive management assigned owners and deadlines to findings. However, actions count as complete only after implementation evidence and retest or appropriate independent verification. Closing a ticket alone does not prove a control is restored.

## 9. In-Period Incidents and Warning Signals

The incident register logs seven security and operational events relevant to reporting scope:

- one 38-minute integration outage caused by a fault at a vendor-dependent component; service recovered within defined impact tolerance, though the event underscored concentration risk in R-03;
- two improper data-sharing configurations detected during reviews before any evidence of unauthorized access;
- four anomalous sign-in attempts detected and blocked by monitoring, with no successful access recorded within investigation scope.

In the hypothetical period, no confirmed material customer data breach occurred. However, do not interpret this as proof that data risk is zero. Configuration findings and access review gaps still demand remediation.

### Period-over-Period Trends

| Indicator | Prior Period | Current Period | Interpretation |
|---|---:|---:|---|
| Residual risks exceeding threshold | 2 | 3 | Increased due to cloud dependencies and recovery test results |
| Open high-severity findings | 11 | 14 | Increased; examine causes and timely closure capacity |
| Overdue high-severity findings | 3 | 5 | Declining remediation discipline |
| Privileged account MFA | 96% | 98% | Improved yet short of 100% target |
| Critical service restore tests passed | 100% | 90% | Dropped due to one service failing criteria |
| Critical vendors with valid assessments | 90% | 80% | Two assessment files outdated |

Trends show some controls improved, yet overall risk did not fall correspondingly. Higher MFA coverage does not offset weaker recoverability and vendor assessments. The Board must examine both leading indicators and actual outcomes rather than relying on one positive metric.

## 10. Sample Executive Summary

Below is sample text suitable for the front page of a Board report.

### Information Security Risk Report – Hypothetical Quarter

**Overall Assessment: Strengthen oversight and address three risks exceeding appetite.**

Five critical risks are tracked. Three carry residual scores of 10 or above, centered on ransomware resilience, cloud vendor dependencies, and customer data protection. Two remain within thresholds while still requiring control maintenance and trend tracking.

Controls progressed on privileged MFA, reaching 98% versus 96% previously. However, in-SLA critical vulnerability remediation hit 87% against a 95% target; critical service restore testing reached 90% versus 100%; valid critical vendor assessments stood at 80%. Fourteen high-severity findings remain open, with five overdue.

In-period events included a 38-minute integration outage, two improper data-sharing configurations caught prior to unauthorized access evidence, and four blocked anomalous sign-ins. No material data breach was confirmed. Events nevertheless highlight the need to improve vendor, configuration, and access controls.

**Matters Requiring Board Attention:**

1. Direct executive management to present funded, owned, milestone-tracked remediation plans for the three risks exceeding appetite.
2. Prioritize end-to-end recovery testing for critical services and address shared cloud dependencies.
3. Require completion of assessments for the two critical vendors and reporting on concentration-reduction options.
4. Track resolution of the five overdue high-severity findings and privileged exceptions before the next reporting cycle.

**Proposed Decision:** The Board notes the three risks exceeding threshold and directs executive management to submit prioritized treatment plans and budgets at the next meeting; any risk acceptance exceeding executive authority must be escalated per policy.

## 11. From Operational Data to Board Messaging

GRC should not copy raw technical lists into executive sections. Interpret along the chain:

**Facts → controls → risk scenario → business impact → trend/appetite → action → decision needed.**

Backup example:

- **Facts:** 9/10 critical services passed restore tests.
- **Control:** one service has not proven recoverability against criteria.
- **Scenario:** ransomware or operational error prevents timely restoration of data and apps.
- **Impact:** customers cannot process orders; backlogs grow; transaction data may need reconciliation.
- **Appetite:** residual risk on a critical service exceeds approved threshold.
- **Action:** complete testing, fix procedures, and verify backups.
- **Decision:** Board prioritizes resources and requires milestone progress reports.

Vendor example:

- **Facts:** only 8/10 critical vendors hold valid assessments; one shared component caused an outage.
- **Control:** third-party assessment and fallback plans lack full coverage.
- **Scenario:** vendor or subprocessor goes down, impacting multiple services simultaneously.
- **Impact:** disrupted integrations, delayed order handling, and higher operating costs.
- **Appetite:** residual score is 12, exceeding escalation threshold.
- **Action:** update assessments, test failover, map shared dependencies, and plan alternatives.
- **Decision:** Board directs management to report concentration-reduction options and needed investment.

## 12. Board Decisions and Oversight Directives

The Board must focus on decisions within its oversight and resource allocation mandate. Technical configuration choices, ticket assignments, and server patching sequences belong to executive management and control owners per authority.

| Issue | Governance Options | Management Proposal | Board Role |
|---|---|---|---|
| Critical service resilience | Add test/remediation resources; accept interim risk; or limit service | Prioritize end-to-end tests, fix failed restore test, and report results | Approve priority funding if exceeding budget; oversee threshold breaches |
| Cloud and shared dependencies | Keep architecture; add redundancy; or invest to cut concentration | Map dependencies, test failover, and present options with costs | Require concentration-reduction plan and track execution milestones |
| Critical vendors | Accept delayed assessments; increase monitoring; or switch vendors | Complete two missing assessments and review recovery/incident clauses | Oversee critical vendor remediation and residual risk |
| Privileged accounts | Renew exceptions; deploy workarounds; or revoke access | Bring four accounts to standard; require fresh review/approval for extensions | Confirm zero-tolerance principle for overdue exceptions if within Board remit |
| Overdue high findings | Increase resources; accept risk; or reduce operating scope | Plan remediation by impact and verify independently | Demand owners, deadlines, and escalations for appetite-breaching issues |

### Template for Recording Decisions

Each decision should be documented concisely with an owner and checkpoint. Example:

- **Decision:** direct executive management to complete end-to-end recovery testing for the failing critical service.
- **Accountable owner:** COO coordinating with CIO and service owner.
- **Deadline:** present results and evidence at the next Risk Committee meeting.
- **Completion criteria:** testing passes approved criteria, including data integrity, core functions, access rights, logging, and operability.
- **Escalation:** if milestone missed, present root cause, impact, workarounds, and residual risk decision.

## 13. Delineating Accountability Between Board and Management

Good reporting enables Board oversight without replacing management execution. A reference model:

| Role | Responsibility in Board Reporting |
|---|---|
| Board of Directors | Approves strategy and risk appetite; oversees critical risks; demands accountability; decides matters within authority |
| Risk/Audit Committee | Conducts deep reviews, challenges assumptions, tracks findings, and recommends Board actions |
| CEO/Executive management | Holds overall accountability for risk management, resources, and executing decisions |
| CISO | Synthesizes info-sec posture, challenges assessments, reports trends, and proposes treatments |
| CRO/GRC | Maintains methodology, risk register, controls, data quality, and reporting workflows |
| CIO/CTO | Provides platform, operations, architecture, remediation, and recovery capacity data |
| Risk owners | Accountable for assessing and treating risks within assigned scope |
| Control owners | Maintain control design, operation, and evidence |
| Internal audit | Independently assesses and reports findings per audit charter |

The Board must receive complete, timely information to exercise oversight. Executive management is accountable for data accuracy, action effectiveness, and escalations. Neither the CISO nor GRC should own all information security risks; accountability belongs with business units owning services, processes, and assets.

## 14. Escalation Thresholds and Off-Cycle Reporting

Quarterly reporting cannot handle every event. Organizations must define triggers for immediate or off-cycle escalation, such as:

- residual risk exceeding Board-approved thresholds;
- incidents likely to materially affect data, critical services, or customers;
- critical control failure lacking effective compensating controls;
- overdue or repeat critical findings without viable plans;
- critical vendor outage or data-impacting incident;
- expired exceptions remaining active in production;
- new information materially altering risk assessments or organizational obligations.

Thresholds must specify who evaluates, who triggers reporting, communication channels, notification deadlines, and recipients. When legal or contractual notification obligations arise, legal and relevant functions must determine timelines and content per applicable requirements.

## 15. Reporting Cadence and Action Tracking

An illustrative reporting cadence model:

| Cadence | Content | Recipients |
|---|---|---|
| Weekly | Severe incidents, high-exposure vulnerabilities, urgent actions | Executive management, CISO, relevant owners |
| Monthly | KRIs, control health, exceptions, overdue findings, and trends | Executive management, Risk Committee per thresholds |
| Quarterly | Top risks, appetite posture, trends, incidents, assurance, and decisions | Board / Risk Committee |
| Off-cycle | Incidents or changes breaching thresholds, critical risks, notification obligations | Authorized roles per escalation process |

Every Board-mandated action must enter an action tracker with ID, description, owner, due date, status, evidence, and verification mechanism. At the next meeting, reports must distinguish completed, in-progress, overdue, and revision-requested actions. Overdue actions must state root cause, risk impact, and required decision.

## 16. Structuring an Effective Board Pack

A Board pack may follow this sequence:

1. **Executive summary:** overall assessment, three key issues, decisions required.
2. **Risk landscape:** top risks, inherent/residual scores, appetite, trends, and owners.
3. **Control health:** critical controls, coverage, testing, evidence, and findings.
4. **Incidents and changes:** critical events, impacts, causes, lessons, and actions.
5. **Vendors and resilience:** critical dependencies, test results, concentration points, and alternatives.
6. **Treatment plan:** actions, owners, deadlines, dependencies, resources, and statuses.
7. **Decisions/proposals:** items needing approval, acknowledgment, or follow-up reporting.
8. **Appendices:** metric definitions, scoring methodology, scope, sources, and evidence references.

An executive page should limit highlighted issues. Technical details belong in appendices or pre-reads. If every metric is colored and emphasized equally, the Board cannot tell what truly demands attention.

### Writing Messages by Maturity Level

| Less Useful Phrasing | Decision-Oriented Phrasing |
|---|---|
| There are 14 high-severity findings | 14 high-severity findings are open, 5 overdue; two impact critical service recoverability. Management must finalize plans and verify prior to the next meeting. |
| Backup rate reached 99.5% | Backup jobs succeeded 99.5%, yet one critical service failed restore testing; end-to-end recoverability remains unproven. |
| Vendors pose high risk | Two of ten critical vendors lack updated assessments; one shared component caused an outage. Residual risk exceeds threshold and requires a concentration-reduction plan. |
| MFA reached 98% | Four privileged accounts still lack MFA; time-bound exceptions must be eliminated and access verified. |

Effective messaging states numbers, denominators, impacts, limitations, and actions. Avoid terms like "resolved" without verification evidence or "secure" when only partial scope was checked.

## 17. Questions the Board May Ask

The Board can use these questions to test analysis quality and readiness:

- Which risk could cause the greatest disruption to services and customers? What changed since last period?
- Do the three appetite-breaching risks have viable treatment plans? Where will residual risk land post-action?
- Which critical controls remain untested or lack evidence?
- Why is vulnerability remediation at 87%? Which assets hold the backlog, and do compensating controls exist?
- How can the service failing restore testing maintain operations? How do impacts escalate if downtime lengthens?
- Which cloud dependencies could affect multiple services simultaneously? Have failover scenarios been tested?
- Do the two unassessed vendors process data or support critical services?
- Do privileged exceptions have verified owners, expiration dates, and alternative controls?
- What systemic causes underlie the five overdue high findings? Who owns closure and who verifies?
- Must the Board make any immediate decisions to prevent risks from exceeding thresholds?

Executive management must respond with facts, options, and actions. Where answers are unavailable, state missing data, accountable persons, and delivery dates.

## 18. Common Mistakes in Board Reporting

- **Excessive technical detail:** listing logs, CVEs, server names, or tickets without explaining impact and decisions.
- **Reporting scores alone:** showing heatmaps without scenarios, trends, assumptions, and owners.
- **Omitting risk appetite:** presenting high/low ratings without stating approved thresholds.
- **Hiding missing data:** presenting partial coverage rates as representative of the whole enterprise.
- **Equating zero incidents with zero risk:** having no confirmed incidents does not prove controls work.
- **Focusing on easy-to-count metrics:** reporting patch counts or backup jobs without checking scope and end-to-end outcomes.
- **Averaging disparate issues:** average scores conceal failed critical controls.
- **Blurring ownership:** failing to separate risk owners, control operators, and verifiers.
- **Reporting actions instead of outcomes:** closing tickets without retesting or proving risk dropped.
- **Omitting required decisions:** giving the Board numbers without clarifying what to approve or direct.
- **Skipping off-cycle updates:** waiting for quarterly meetings despite threshold breaches or severe incidents.
- **Using overly certain language:** concluding controls are strong despite small samples, stale data, or incomplete evidence.

## 19. Practical Exercise

You are a GRC specialist tasked with preparing a one-page report for the Risk Committee prior to Board submission. Using the case study's hypothetical data, complete these tasks:

1. Select three risks for the top of the page. Justify based on residual score, appetite, trend, and impact.
2. Write an executive message of at most 120 words stating overall assessment and key in-period changes.
3. Select three control metrics to highlight. For each, state result, target, denominator, linked risks, and action.
4. Propose two decisions or oversight directives within Board authority.
5. Build an action tracker for three priority actions with owners, deadlines, closure evidence, and escalation triggers.
6. Identify at least two data limitations or assumptions to disclose in the report.

### Suggested Answers

**Three priority risks:** R-01 and R-03 both have residual scores of 12 and upward trends; R-04 scores 10, breaches the escalation threshold, and affects customer data. R-05 scores 9, within threshold yet near the limit, requiring monitoring alongside vulnerability backlogs.

**Sample executive message:** Three of five critical risks exceed thresholds, centered on resilience, cloud dependencies, and data protection. MFA coverage improved to 98%, yet in-SLA vulnerability remediation reached 87%, restore testing 90%, and vendor assessments 80%. Fourteen high-severity findings remain open, five overdue. Management must prioritize recovery testing, reduce shared dependencies, complete vendor assessments, and resolve privileged exceptions.

**Three metrics to highlight:** restore testing 9/10 because one critical service lacks proven recoverability; vulnerability remediation 87/100 because it misses the 95% target; vendor assessments 8/10 because two critical vendors lack valid files. MFA 196/200 may replace one metric if the report focuses on privileged access.

**Two Board decisions:** require a funded, time-bound plan for the three risks exceeding thresholds; require cloud concentration-reduction options and failover test evidence at the next meeting. The Board may approve budgets if exceeding executive authority.

**Sample action tracker:**

| Action | Owner | Illustrative Deadline | Closure Evidence |
|---|---|---|---|
| Complete end-to-end restore test for failing service | CIO and service owner | Before next Risk Committee meeting | Test results, data reconciliation, functional sign-off, and retest |
| Update assessments for two critical vendors and concentration plan | Vendor manager and cloud owner | Within 30 days | Assessment records, dependency map, failover results, and treatment plan |
| Eliminate four MFA exceptions or submit pre-expiry re-reviews | IAM owner and CISO | Prior to exception expiration | MFA report, revoked/configured rights, approvals, and verification |

**Data limitations:** risk scores and thresholds in the scenario are hypothetical; vendor assessment scope covers only ten designated critical vendors; MFA coverage applies only to 200 inventoried privileged accounts; zero confirmed material data breaches in-period does not mean zero risk.

## 20. Exercise Evaluation Criteria

A practice report meets standards when it:

- selects risks by impact, trend, and appetite rather than merely top scores;
- presents metrics with denominators, targets, periods, and scope;
- distinguishes facts, assumptions, and judgments;
- connects weak controls to risk scenarios and business consequences;
- specifies owners, actions, deadlines, and verification evidence;
- proposes Board-level decisions without pushing operational tasks to the Board;
- discloses data limitations and avoids absolute security claims.

## 21. Reporting Aggregation and Submission Flow

The diagram below depicts how information flows from operational data to Board decisions and follow-up cycles.

~~~mermaid
flowchart TD
    A[Collect GRC and operational data] --> B[Verify scope, quality, and evidence]
    B --> C[Assess risks and control health]
    C --> D[Link impact, appetite, and trends]
    D --> E[CISO and executive management review]
    E --> F[Risk Committee reviews and challenges]
    F --> G[Board notes or makes decisions]
    G --> H[Assign owners, resources, and deadlines]
    H --> I[Track, verify, and reassess]
    I --> A
~~~

The diagram emphasizes that reporting is a governance cycle. Presenting to the Board does not end accountability; decisions must turn into actions, be verified, and feed into the next reporting cycle.

## Case Study Conclusion

Board reporting delivers value when it turns risk and control data into a clear view of objective readiness, appetite breaches, and decision choices. In the Sao Viet scenario, attention belongs not only to the three threshold-breaching risks, but also to the interconnections among resilience, vendor dependencies, access rights, data, and remediation discipline. The Board sets direction, appetite, and oversight; executive management owns execution and accountability; risk and control owners provide outcome evidence. The reporting cycle is complete only when decisions are tracked until actions prove effective and risks are reassessed.
