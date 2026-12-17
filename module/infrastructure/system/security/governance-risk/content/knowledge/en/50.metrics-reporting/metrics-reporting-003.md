# Key performance indicator

In the **Metrics and Reporting** chapter, a **Key Performance Indicator (KPI)** is a key metric selected to measure the degree to which an important objective is achieved. KPIs help an organization understand how well governance activities are performing, how trends are shifting, and when resources or actions need adjustment. In information security risk governance, KPIs can measure the effectiveness of risk identification, assessment, and treatment processes; the operational level of controls; evidence quality; vendor management capability; and operational resilience.

In the **SECURITY_GOVERNANCE_RISK** module, KPIs must tie to governance objectives, risk appetite, accountability, and decisions. A number becomes a KPI only when the organization understands what it measures, why it matters, its formula, data source, target, alert thresholds, accountable owner, and actions when results deviate from standard. Reporting many numbers does not automatically create governance capability; a KPI's value lies in helping accountable stakeholders see results and act promptly.

## 1. What Is a Key Performance Indicator?

A **Key Performance Indicator (KPI)** is a quantitative or qualitative metric chosen to monitor the achievement of a key objective or outcome over a defined timeframe.

A KPI typically includes these components:
- **Objective:** the outcome the organization wants to achieve.
- **Metric name:** short, clear, and unambiguous.
- **Definition:** what is measured and its applicable scope.
- **Formula:** how the numerator, denominator, or measurement is determined.
- **Unit:** %, count, days, hours, score, or tier classification.
- **Data source:** the system, record, or process supplying the data.
- **Baseline:** the initial reference level.
- **Target:** the desired result within the period.
- **Threshold:** the level that classifies status or triggers action.
- **Frequency:** the measurement and reporting cycle.
- **Owner:** the person accountable for the result and metric quality.
- **Action:** what must be done when the KPI meets, misses, or fluctuates unusually around target.

For example, the objective “improve key risk treatment capability” can be measured by the KPI “percentage of high risks with an approved treatment plan.” This metric requires clear definitions of what qualifies as a high risk, what counts as a valid plan, which Risk Register provides the data, and who validates the result.

## 2. What Role Do KPIs Play in GRC and Information Security?

GRC connects Governance, Risk, and Compliance. KPIs supply information to evaluate whether governance, risk management, and compliance activities meet established objectives.

KPIs support:
1. Tracking implementation of policies, procedures, and governance decisions.
2. Evaluating risk treatment progress and open backlogs.
3. Measuring the operational execution of information security controls.
4. Monitoring evidence quality and completeness.
5. Assessing vendor and third-party management effectiveness.
6. Tracking remediation of findings from audits, assessments, and incidents.
7. Measuring continuity, recovery, and response capabilities.
8. Providing data for the risk committee, leadership, and process owners.
9. Identifying where investment, training, or operational changes are needed.
10. Establishing a basis to compare results over time or across units with equivalent scope.

KPIs do not replace risk assessment. A strong KPI result does not prove the organization is free of risk; it only indicates how well a specific objective is performing under the chosen definition and data.

## 3. Distinguishing KPI, KRI, KCI, and Metric

These terms are often used together but answer different questions.

| Term | Full Name | Primary Question | Example |
|---|---|---|---|
| Metric | Measurement | What is being observed or measured? | Number of privileged accounts |
| KPI | Key Performance Indicator | Are activities meeting performance targets? | Percentage of access reviews completed on time |
| KRI | Key Risk Indicator | How are risk exposure or likelihood changing? | Number of privileged accounts without MFA |
| KCI | Key Control Indicator | Is the control designed and operating properly? | Percentage of test samples showing MFA control working |
| Target | Metric Target | What is the desired outcome? | At least 98% of reviews completed on time |
| Threshold | Threshold | When do results require attention or escalation? | Red alert below 90% |
| SLA | Service Level Agreement | What service level was committed? | Respond to requests within 4 hours |
| SLI | Service Level Indicator | What service quality is being measured? | Percentage of requests handled successfully |

A metric can be elevated to a KPI when it links directly to an important objective and informs decisions. A KRI can warn of rising risk before KPIs are impacted. A KCI shows whether controls are operating as intended.

Example:
- KPI: 95% of high-risk treatment actions completed on time.
- KRI: number of overdue high risks lacking compensating controls.
- KCI: percentage of sampled risk reviews confirming full execution of the review process.
- Metric: total number of open actions.

A sound program combines all four to view targets, risk levels, control effectiveness, and baseline operational data.

## 4. Characteristics of a Good KPI

A useful KPI should satisfy the following characteristics:

- **Meaningful:** reflects an important objective or outcome.
- **Clearly defined:** units understand and calculate it consistently.
- **Measurable:** data can be collected with adequate reliability.
- **Actionable:** deviations from standard trigger specific decisions or actions.
- **Assigned owner:** identifies who is accountable for results.
- **Has target and thresholds:** defines what passes, needs attention, and fails.
- **Properly scoped:** measures the right unit, service, asset, or risk group.
- **Timely:** updated fast enough to support decisions.
- **Comparable:** consistent measurement periods and methodology.
- **Does not create perverse incentives:** does not encourage hiding issues or gaming numbers.
- **Reasonable cost:** collection and verification effort is proportionate to governance value.
- **Verifiable:** backed by traceable sources, history, and evidence.

Not every KPI needs to be complex. A simple metric with a strong definition, reliable data, and clear ownership is usually far more useful than an opaque composite score.

## 5. SMART and KPI Design Criteria

SMART is a way to test objectives and metrics:

| Component | Meaning | Check Question |
|---|---|---|
| Specific | Specific | Exactly which outcome or activity is measured? |
| Measurable | Measurable | Are there a formula and data? |
| Achievable | Achievable | Is the target realistic given baseline and resources? |
| Relevant | Relevant | Does the metric tie to key objectives and risks? |
| Time-bound | Time-bound | Which period is measured and by when must it be achieved? |

SMART alone is insufficient to guarantee a strong GRC KPI. Additional GRC criteria include:
- Independently verifiable.
- Defined scope and exclusions.
- Separation between actual verified outcomes and unverified data.
- Escalation thresholds.
- Safeguards against data manipulation.
- Linkage to the Risk Register, Control Register, or authoritative records.

For example, the goal “improve security” is too vague. It can be translated into “by quarter-end, at least 95% of critical vulnerability findings across critical systems are remediated or covered by an approved exception on time.” Critical systems, severity levels, start dates, and remediation evidence must all be defined.

## 6. Linking KPIs to Objectives, Risks, and Appetite

KPIs should start from governance objectives, then link to the risks and controls affecting those objectives.

Reference linkage chain:

~~~mermaid
flowchart TD
    A["Business and Information Security Objectives"] --> B["Risk Appetite and Limits"]
    B --> C["Key Risks"]
    C --> D["Controls and Governance Activities"]
    D --> E["KPI / KRI / KCI"]
    E --> F["Targets and Thresholds"]
    F --> G["Dashboards and Reports"]
    G --> H["Decisions, Actions, and Escalation"]
    H --> I["Effectiveness Review and Adjustment"]
~~~

Example:
- Objective: reduce the lifespan of critical risks.
- Risk: unaddressed critical findings may lead to exploitation.
- Control: triage, owner assignment, remediation, and verification workflow.
- KPI: percentage of critical findings remediated within SLA.
- KRI: number of overdue critical findings without compensating controls.
- KCI: percentage of sampled tickets containing complete triage, owner, approval, and verification evidence.

KPIs must reflect what the organization can manage. If results depend on vendors or external units, define each party's responsibilities, data, and escalation mechanisms.

## 7. Leading Indicators and Lagging Indicators

KPIs can measure predictive activities or outcomes that have already occurred.

| Type | Meaning | GRC Example |
|---|---|---|
| Leading indicator | Measures activities or conditions predicting future results | Percentage of critical assets receiving configuration reviews in the period |
| Lagging indicator | Measures events or results that have already happened | Number of service-disrupting incidents in the quarter |

Leading indicators allow early intervention but do not guarantee good outcomes. Lagging indicators reflect actual outcomes but usually appear after issues occur.

Combine both. Examples:
- Leading: percentage of critical vendors re-assessed on time.
- Lagging: number of data incidents involving vendors.
- Leading: percentage of critical service backups tested for restoration.
- Lagging: number of recoveries failing RTO/RPO.
- Leading: percentage of audit actions with an owner and approved plan.
- Lagging: number of repeat findings due to unresolved root causes.

## 8. KPI Design Process

A KPI design process can consist of 10 steps:

~~~mermaid
flowchart TD
    A["Define objective"] --> B["Identify decision to support"]
    B --> C["Select outcome to measure"]
    C --> D["Define KPI and formula"]
    D --> E["Identify data source and owner"]
    E --> F["Set baseline, target, threshold"]
    F --> G["Check validity and perverse incentives"]
    G --> H["Pilot and approve"]
    H --> I["Report and trigger actions"]
    I --> J["Review, calibrate, or retire"]
~~~

### Step 1: Define the Objective

Describe the desired outcome and why it matters to governance, risk, or compliance.

### Step 2: Identify the Decision to Support

Clarify what decision the KPI reader will make: resource allocation, escalation, risk acceptance, control modification, or remediation enforcement.

### Step 3: Select What Outcome to Measure

Select outcomes logically tied to the objective. Avoid picking data simply because it is easy to extract when it fails to reflect the objective.

### Step 4: Define the KPI

Document name, definition, formula, unit, scope, calculation rules, and exclusions.

### Step 5: Identify Data Sources and Owners

Specify source systems, data providers, validators, and approvers of the numbers.

### Step 6: Set Baseline, Target, and Thresholds

Use historical data, obligations, risk appetite, operational capacity, and desired posture to set targets.

### Step 7: Check Validity and Perverse Incentives

Evaluate whether the KPI could be gamed, induce avoidance behaviors, degrade quality, or obscure risk.

### Step 8: Pilot and Approve

Run test calculations over one or more periods; validate formulas, data, and interpretation before formal release.

### Step 9: Report and Trigger Actions

Publish results on schedule; threshold breaches must trigger an owner, root-cause analysis, and action.

### Step 10: Review, Calibrate, or Retire

When objectives, processes, or data change, evaluate whether the KPI remains appropriate. All definition changes must be versioned with effective dates.

## 9. KPI Definitions and Measurement Formulas

Every KPI requires a specification so report preparers and readers share the same understanding.

Minimum components:
- KPI ID and name.
- Associated objective.
- Definition and selection rationale.
- Scope of business units, systems, or processes.
- Numerator, denominator, and calculation rules.
- Unit and rounding rules.
- Measurement period, data cutoff time, and time zone if needed.
- Data source and source query or report.
- Exclusion rules and missing-data handling.
- Baseline, target, threshold, and desired trend direction.
- KPI owner, data owner, and reviewer.
- Actions when target is met or missed.
- Effective date, version, and change history.

Example ratio formula:

\[
KPI(\%) = \frac{\text{Cases meeting criteria}}{\text{Total cases in scope}} \times 100
\]

Clearly define “cases meeting criteria” and “total cases in scope.” If the denominator is 0, display “N/A” or follow an approved rule; never default to 100%.

## 10. Baseline, Target, and Threshold

These three concepts serve distinct roles:

- **Baseline:** the current or historical reference level showing where the organization stands.
- **Target:** the desired outcome to achieve within the period.
- **Threshold:** the boundary classifying status, triggering warnings, or requiring escalation.

Example:
- Baseline: 82% of critical vendor risk assessments completed on time.
- Target: reach at least 95% in the next quarter.
- Threshold: below 85% is Red; 85% to below 95% is Amber; 95% and above is Green.

Values above are illustrative only. Actual thresholds must be grounded in risk appetite, obligations, baseline, and capacity. For metrics where lower values are better, such as overdue findings, reverse the color rules.

Do not set targets merely to look ambitious. Targets need an owner, resources, a deadline, and a plan if the current state is far from the goal.

## 11. Selecting Good/Bad Direction and Interpretation

Not every KPI is better when it goes up. State the desired direction explicitly.

| Direction | Example | Interpretation |
|---|---|---|
| Higher is better | Percentage of critical controls tested successfully | Rising values are generally positive |
| Lower is better | Number of overdue critical risks | Falling values are generally positive |
| Within range | False positive rate or evidence backlog level | Must stay within a reasonable band |
| Binary / milestone | Policy approval completed | Achieved or not achieved per criteria |
| Time-based | Request handling time | Typically lower is better, without sacrificing quality |

For time-based metrics, evaluate complexity and quality alongside speed. Shortening risk assessment time by skipping due diligence can make KPIs look good while increasing actual risk.

## 12. Data Sources and KPI Data Governance

Data sources must match the metric and be traceable.

Common GRC sources:
- Risk Register and action management systems.
- Control Register and control testing results.
- GRC platforms and approval workflows.
- Vulnerability management and ticketing tools.
- SIEM, IAM, PAM, and cloud platforms.
- Vendor Register, contracts, and due diligence records.
- Audit management and finding trackers.
- Incident management and service desks.
- BCP/DR exercises and test reports.
- Data Catalog, Data Sharing Register, and privacy systems.
- Training and policy attestation systems.

Manage:
- Data source owners.
- Access permissions and segregation of duties.
- Field definitions and status codes.
- Extraction timing and data period.
- Duplicate record handling.
- Cross-system ID mapping.
- Change history and data lineage.
- Error and missing-data handling procedures.

If figures are compiled manually, establish a preparer, checker, source documentation, and cutoff timestamp. A spreadsheet lacking sources or edit logs rarely qualifies as reliable evidence.

## 13. Data Quality and KPI Accuracy Controls

KPIs are only trustworthy if input data is trustworthy. Quality dimensions to inspect:

| Quality Dimension | Meaning | Verification Example |
|---|---|---|
| Accuracy | Accuracy | Reconcile figures against source records |
| Completeness | Completeness | No in-scope units or records omitted |
| Timeliness | Timeliness | Data updated before reporting cutoff |
| Consistency | Consistency | Units apply uniform status definitions |
| Validity | Validity | Dates, severities, IDs, and values follow valid formats |
| Uniqueness | No duplicates | A finding is not counted twice |
| Traceability | Traceability | KPI result traces back to source records |

Define rules for:
- Records missing an owner or date.
- Duplicate or merged records.
- Paused actions.
- Approved exceptions.
- Out-of-period events.
- Units that have not submitted data.
- Scope changes across periods.

Do not silently drop hard-to-process records. When data is incomplete, reports must display coverage levels and confidence limitations.

## 14. Measurement Frequency and Reporting Cadence

Frequency depends on rate of change, risk severity, and decision lead time.

| Frequency | When Appropriate | Example |
|---|---|---|
| Real-time / near real-time | Immediate detection and action required | Anomalous privileged access events |
| Daily | Rapidly changing operations | New critical vulnerabilities and overdue actions |
| Weekly | Tracking backlogs and progress | High-risk remediation actions |
| Monthly | Operational and governance tracking | Control, vendor, and compliance KPIs |
| Quarterly | Management trend oversight | Maturity levels and residual backlogs |
| Annually or event-driven | Strategy, target, and methodology review | Reviewing KPI suite, targets, and appetite |

KPIs must state cutoff dates and data periods. A report issued at the start of a month may use the previous month's data; do not label it as the current month's result if data is incomplete.

## 15. KPI Catalog for Governance

Governance KPIs measure the execution of governance mechanisms and accountability.

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| On-time policy review rate | Policies reviewed on time / policies due × 100% | Keep policies current |
| Risk decisions with proper approval | Decisions with authorized approver / total in-scope decisions × 100% | Ensure accountability |
| Units with assigned risk owner | Units with risk owner / total in-scope units × 100% | Clarify ownership |
| Governance meeting action completion | Actions completed on time / actions due × 100% | Track governance decisions |
| On-schedule report delivery rate | Reports delivered on schedule / scheduled reports × 100% | Maintain governance cadence |
| Exceptions reviewed before expiry | Exceptions reviewed on time / exceptions due × 100% | Prevent indefinite exceptions |

Measure decision quality and action effectiveness, not merely meeting counts or published policy counts. Producing more documents does not improve governance if those documents go unapplied.

## 16. KPI Catalog for Risk Management

Risk management KPIs track assessment coverage, quality, and treatment progress.

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| Critical assets with valid risk assessment | Assets with valid assessment / critical assets × 100% | Assessment coverage |
| High risks with assigned owner | High risks with owner / total high risks × 100% | Clear ownership |
| High risks with approved treatment plan | High risks with valid plan / total high risks × 100% | Ensure planning |
| On-time risk action completion | Actions completed on time / actions due × 100% | Treatment progress |
| Median age of overdue risk actions | Median days overdue for open actions | Measure backlog |
| Residual risk approval rate | Risks needing approval with valid decision / total needing approval × 100% | Control acceptance |
| On-schedule risk review rate | Risks reviewed on schedule / risks due × 100% | Maintain currency |
| Reopened risk rate | Reopened risks / risks closed in period × 100% | Verify closure quality |

Do not treat low risk counts as a good KPI. Rising risk counts may reflect better identification; analyze by severity, source, scope, and trend.

## 17. KPI Catalog for Compliance and Audit

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| Mapped obligation rate | Obligations with owner/control/evidence / total applicable obligations × 100% | Obligation coverage |
| Valid compliance evidence rate | Evidence meeting criteria / sampled evidence × 100% | Evidence quality |
| On-time audit finding closure | Findings closed on time / findings due × 100% | Finding remediation |
| Repeat finding rate | Repeat findings / closed findings in scope × 100% | Root-cause remediation |
| Median finding resolution time | Median days from opening to verified closure | Remediation efficiency |
| Obligations reviewed upon change | Reviewed obligations / affected obligations × 100% | Change management |
| Audit actions with verified evidence | Actions with reviewer-confirmed evidence / actions reported complete × 100% | Avoid closure on promises |

Distinguish the date a unit self-marks completion from the date a reviewer verifies it. Time metrics must state start and end points clearly.

## 18. KPI Catalog for Security Controls

Information security control KPIs must measure both coverage and actual effectiveness.

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| Privileged accounts with MFA | Privileged accounts with MFA / in-scope privileged accounts × 100% | Protect privileged access |
| On-time access review rate | Reviews completed on time / reviews due × 100% | Access governance |
| Critical assets with logging | Assets with compliant logging / total critical assets × 100% | Observability |
| Critical vulnerabilities fixed within SLA | Vulnerabilities fixed within SLA / vulnerabilities due × 100% | Reduce exposure |
| Backup restore test pass rate | Passed restore tests / executed restore tests × 100% | Verify recoverability |
| Control test pass rate | Passed test samples / total tested samples × 100% | Measure control effectiveness |
| Control findings with verified remediation | Findings with verified remediation / findings due × 100% | Track remediation |

Results must specify system scope and sampling period. “100% of accounts have MFA” is meaningless if the inventory omits service accounts or admin accounts in another tenant.

## 19. KPI Catalog for Vendor and Third-Party Risk

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| Critical vendors with valid due diligence | Critical vendors with valid assessment / total critical vendors × 100% | Assessment coverage |
| Critical contracts with security clauses | Contracts passing review / total in-scope critical contracts × 100% | Obligation governance |
| Subcontractor changes reviewed on time | Changes reviewed pre-deployment / total changes requiring review × 100% | Supply chain control |
| On-time vendor finding closure | Findings closed on time / findings due × 100% | Remediation tracking |
| Vendors with reviewed exit plans | Critical vendors with valid exit plan / total critical vendors × 100% | Reduce dependency |
| Assurance reports reviewed on schedule | Reports reviewed / reports due × 100% | Assurance oversight |

Vendor KPIs should be tiered by criticality. Do not apply identical evidence demands to auxiliary vendors and vendors processing sensitive data or running essential services.

## 20. KPI Catalog for Incident and Business Continuity

| KPI | Reference Formula | Governance Objective |
|---|---|---|
| Median incident detection time | Median time from start to detection | Evaluate detection |
| Median containment time | Median time from detection to containment | Evaluate response |
| On-time post-incident review rate | Reviews completed on time / reviews due × 100% | Post-incident learning |
| On-time post-incident action closure | Actions closed on time / actions due × 100% | Reduce recurrence |
| CBS with valid BIA | CBS with valid BIA / total CBS × 100% | Impact analysis coverage |
| Continuity exercises meeting targets | Exercises meeting criteria / executed exercises × 100% | Capability validation |
| Critical services passing restore tests | Services with passing restore test / services requiring test × 100% | Recovery verification |
| Critical vendor exercise participation | Participating vendors / required vendors × 100% | Coordination testing |

Do not measure low incident counts alone. Rising logged incidents may indicate healthier reporting transparency. Combine severity, impact, resolution time, root cause, and recurring incidents.

## 21. Designing a Balanced KPI Suite

A KPI suite should reflect multiple dimensions rather than optimizing a single activity.

Balance across:
- **Coverage:** scope covered.
- **Timeliness:** whether activities finish on schedule.
- **Effectiveness:** whether controls achieve outcomes.
- **Quality:** whether records and evidence are accurate and complete.
- **Risk exposure:** current risk levels and backlogs.
- **Resilience:** ability to sustain and recover.
- **Improvement:** remediation trends and reduction in recurrence.

For example, a vulnerability management program should not rely solely on “on-time ticket closure rate.” Combine:
- Percentage of critical assets scanned.
- Percentage of critical vulnerabilities remediated within SLA.
- Number of overdue critical vulnerabilities lacking compensating controls.
- Percentage of patches verified post-deployment.
- Percentage of recurring findings with the same root cause.

A single KPI can be locally optimized. A balanced suite reveals progress, quality, and residual risk together.

## 22. Aggregating KPIs and Avoiding Misinterpretation

When rolling up multiple KPIs into a composite score, disclose the calculation method and limitations.

Key cautions:
- Do not directly average percentages with different denominators.
- Do not average across units of differing size and criticality without justification.
- Do not apply arbitrary weights without approval.
- Do not let a Green KPI offset a Red KPI tied to a mandatory obligation.
- Do not combine KPIs with different good/bad directions without normalization.
- Do not compare units with differing scopes and definitions.
- Do not hide outliers behind averages.
- Do not ignore missing data or non-reporting units.

If a composite score is required, normalize onto an approved scale, weight by objectives, and publish the methodology. Critical risks or mandatory obligations should be presented separately so composite scores do not mask them.

## 23. KPI Dashboards and Reporting

Dashboards must serve specific readers and decisions. Avoid showing every number to every audience.

A KPI report should include:
1. Reporting objective and scope.
2. Current results, targets, and thresholds.
3. Baseline and multi-period trends.
4. Coverage levels and data quality.
5. Root-cause analysis for off-target metrics.
6. Associated risks and impacts.
7. Actions, owners, and deadlines.
8. Decisions or support needed from readers.
9. Exclusions, assumptions, and limitations.
10. Data sources and cutoff timestamps.

Report structure can vary by tier:

| Audience | Priority Content | Suggested Cadence |
|---|---|---|
| Board / Risk Committee | Risks above appetite, key trends, decisions for approval | Quarterly or event-driven |
| Executive management | Targets, Red/Amber KPIs, resources, and cross-functional actions | Monthly |
| CISO / GRC leadership | Controls, risks, findings, vendors, and incidents | Monthly or weekly |
| Control owner | Test results, errors, actions, and evidence | Per operational cycle |
| Operations team | Alerts, backlogs, and near-real-time metrics | Daily or real-time |

Frequencies are suggestions only. Align them with policy, risk velocity, and organizational decision needs.

## 24. Color Thresholds and Escalation Rules

Green, Amber, and Red indicators help readers recognize status quickly, but require clear quantitative or qualitative rules.

Example for a higher-is-better KPI:
- Green: meets or exceeds target.
- Amber: below target but not yet breaching the alert threshold.
- Red: below the minimum threshold or breaching a mandatory requirement.

Example for a lower-is-better KPI:
- Green: at or below target.
- Amber: above target but below the Red threshold.
- Red: exceeds the Red threshold or involves a critical risk.

Escalation rules must state:
- Who receives notifications.
- Notification deadline.
- Who conducts root-cause analysis.
- Who decides actions or risk acceptance.
- When higher governance tiers must be notified.
- When customers, partners, or regulators must be notified per obligations.
- How actions are tracked to closure.

A Red KPI caused by missing data means something different from a Red KPI caused by poor actual performance. Dashboards should distinguish “missed,” “no data,” and “not applicable.”

## 25. Root-Cause Analysis and Turning KPIs into Action

A missed KPI is a signal to investigate, not automatically a root cause.

Analysis approach:
1. Confirm data and formula.
2. Identify the scope, group, and period causing deviation.
3. Compare against baseline and prior periods.
4. Check changes in process, technology, staffing, or vendors.
5. Analyze direct and root causes.
6. Determine impact on risks and controls.
7. Select corrective or improvement actions.
8. Assign an owner, deadline, and success criteria.
9. Monitor the KPI post-action.
10. Verify whether actions sustainably improved outcomes.

Methods such as 5 Whys, fishbone diagrams, or Pareto analysis can be used where helpful. Do not blame individuals before examining process design, tooling, capacity, and workload.

## 26. KPI Governance: Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Executive sponsor | Approves targets and uses results for decision-making |
| KPI owner | Accountable for definition, target, interpretation, and action |
| Data owner | Ensures data sources are governed and meet quality standards |
| Data producer | Generates or supplies data per process |
| Data steward / analyst | Validates, normalizes, calculates, and explains figures |
| Control owner | Confirms control results and improvement actions |
| Risk owner | Interprets KPIs in risk context and decides treatment |
| GRC function | Manages methodology, catalog, reporting schedule, and aggregation |
| Reviewer | Independently checks formulas, data, and reports per tier |
| Internal audit | Assesses design and reliability of the measurement system |

The KPI owner and data owner can be two different people. The person accountable for outcomes is not necessarily the person operating the data-producing system. Define who may edit data, who checks it, and who approves final figures.

## 27. Preventing Manipulation and Perverse Optimization

Metrics can create unintended incentives if tied to rewards or penalties without controls.

Examples:
- Measuring closed ticket counts may push teams to close tickets early before resolving issues.
- Measuring low incident counts may discourage staff from reporting minor incidents.
- Measuring review completion rates may lead to superficial rubber-stamping.
- Measuring short handling times may encourage skipping quality checks.
- Measuring fewer audit findings may push auditors to narrow test scope.
- Measuring high compliance rates may encourage dropping exceptions from the denominator.

Risk reduction measures:
- Combine outcome and quality metrics.
- Perform independent sample checks.
- Retain data and definition histories.
- Disclose denominators, scope, and exclusions.
- Separate data entry, checking, and approval roles.
- Monitor unusual behaviors and data edits.
- Avoid tying bonuses/penalties to a single isolated KPI.
- Encourage honest reporting and learning from incidents.

A KPI should improve actual outcomes, not merely improve displayed numbers.

## 28. Managing KPI Lifecycle Changes

KPIs may need updates when objectives, organization, technology, or measurement methods change. All changes must be controlled to preserve comparability.

Events requiring review:
- Changes in objectives or risk appetite.
- Unit mergers or splits.
- Changes in source systems or GRC tools.
- Updates to risk or control taxonomies.
- Changes in legal or contractual obligations.
- Discovery that a formula no longer reflects the objective.
- Unreliable data or excessive collection costs.
- The KPI no longer informs decisions.
- Emergence of perverse optimization behaviors.

When making changes:
1. Document reason and impact.
2. Assess impact on baseline and historical comparison.
3. Update definition, formula, or target.
4. Test and verify data.
5. Approve under proper authority.
6. Assign version and effective date.
7. Retain old formulas and report histories.
8. Notify users.

Never silently change a denominator or definition mid-period to make results appear better.

## 29. Example: Calculating KPIs for a Risk Treatment Program

An organization has 50 active high risks. It sets an objective to ensure every high risk has an approved treatment plan and due actions are tracked.

### 29.1. KPI 1 — Percentage of High Risks with Approved Treatment Plans

Out of 50 high risks, 42 have treatment plans meeting criteria and approved at the right authority level.

[
KPI_1 = \frac{42}{50} \times 100 = 84\%
]

Assuming a target of at least 95%, the KPI currently misses target. The owner must identify the 8 records lacking plans or approvals, classify the reasons, and set completion deadlines.

### 29.2. KPI 2 — On-Time Action Completion Rate

During the period, 24 risk treatment actions come due; 18 are completed and verified on or before their due date.

[
KPI_2 = \frac{18}{24} \times 100 = 75\%
]

With a target of 90%, the result falls short. Examine which actions are overdue, associated risk levels, vendor dependencies, resource shortages, or unrealistic plans.

### 29.3. Accompanying KRI — Overdue High Risks Without Compensating Controls

Suppose 5 high risks are overdue without approved compensating controls. This is a risk signal requiring escalation and should not be blended into the completion-rate KPI.

### 29.4. Accompanying KCI — Percentage of Sampled Treatment Plans Complete

Inspect 20 random records; 17 contain proper owner, deadline, treatment measure, residual risk, and approval.

[
KCI = \frac{17}{20} \times 100 = 85\%
]

Combining all three metrics shows: the approved-plan rate falls short, action progress is low, and record quality has gaps. Focusing solely on increasing approved plan counts will not solve the problem if plans lack quality or feasibility.

These numbers are illustrative examples; organizations must set targets and thresholds based on baselines, risk appetite, and approved methodology.

## 30. KPI Specification Template

The following structure can record a KPI in the metric catalog:

~~~yaml
kpi:
  id: KPI-RISK-004
  name: "Percentage of high-risk treatment actions completed on time"
  objective: "Improve progress in treating key risks"
  definition: "Percentage of High-risk actions due in the period that are completed and verified no later than the due date"
  scope:
    risk_level: "High"
    status_included: ["Open", "In progress", "Completed"]
    period: "Monthly"
  formula:
    numerator: "Number of due High-risk actions completed and verified on time"
    denominator: "Total High-risk actions due in the period"
    calculation: "numerator / denominator * 100"
  unit: "%"
  direction: "Higher is better"
  baseline: 75
  target: 90
  thresholds:
    green: ">= 90"
    amber: ">= 80 and < 90"
    red: "< 80"
  frequency: "Monthly"
  source: "GRC risk action register"
  kpi_owner: "Head of GRC"
  data_owner: "GRC Operations"
  reviewer: "Risk Management Lead"
  escalation: "Report to Risk Committee if KPI is Red for two consecutive periods or if a critical risk is overdue"
  version: 1
  effective_date: "2026-12-01"
~~~

This template is illustrative. When implementing, use codes, statuses, roles, and date formats aligned with your organization's systems. If due actions equal 0, display N/A with an explanation instead of defaulting to 100%.

## 31. Common Mistakes

- **Measuring what is easy to collect:** numbers do not reflect important objectives.
- **Treating every metric as a KPI:** catalogs become bloated and lack priority.
- **Confusing KPIs with KRIs:** operational performance results are misread as risk levels.
- **No formula:** units calculate the same metric name differently.
- **Undefined denominator:** percentages look good while scope remains unknown.
- **No baseline:** targets lack grounding.
- **Arbitrary targets:** ignoring resources, obligations, and risk appetite.
- **Using only lagging indicators:** problems are spotted only after impact occurs.
- **Using only leading indicators:** assuming executed activities guarantee good outcomes.
- **No owner:** KPIs stay Red with no one accountable for action.
- **Reporting too many metrics:** readers cannot identify needed decisions.
- **Improper aggregation:** averaging percentages with differing denominators and criticality.
- **Ignoring missing data:** presenting results as if coverage were complete.
- **Unlogged definition changes:** losing historical comparability.
- **Polishing numbers:** closing tickets early, underreporting incidents, or dropping records from denominators.
- **Not tracking actions:** repeatedly reporting Red KPIs without fixing root causes.

## 32. KPI Design and Operations Checklist

Before placing a KPI in official reports, verify:

1. Is the KPI tied to a governance objective or important outcome?
2. What decision must readers make from this KPI?
3. Is the KPI clearly distinguished from metrics, KRIs, and KCIs?
4. Are the definition, scope, unit, and formula clear?
5. Are the numerator, denominator, and exclusion rules documented?
6. Are baseline, target, thresholds, and good/bad direction justified?
7. Are data sources, owner, reviewer, and cutoff time defined?
8. Is data complete, accurate, consistent, and traceable?
9. Does measurement frequency match risk velocity and decision needs?
10. Are leading and lagging indicators combined where needed?
11. Have perverse optimization behaviors and manipulation risks been checked?
12. Does the report show scope, trends, missing data, and limitations?
13. Are Red/Amber/Green thresholds linked to escalation and actions?
14. Is someone accountable for root-cause analysis and action tracking?
15. Do KPI definitions and changes have versioning, approval, and audit trails?
16. Is the KPI reviewed periodically for usefulness and collection cost?

## 33. Practical Exercise

An organization aims to improve its information security risk governance program. Currently, it faces several issues: many high risks lack treatment plans; some access reviews are overdue; vendor due diligence reports are inconsistent; audit findings recur; and restore test results are not consolidated.

Design a KPI suite of at least six metrics:
1. Two KPIs for risk governance and risk treatment.
2. One KPI for access reviews or control effectiveness.
3. One KPI for vendor risk.
4. One KPI for audit findings.
5. One KPI for business continuity or restore testing.

For each metric, document:
- Objective and decision to support.
- Definition, scope, and formula.
- Baseline, target, thresholds, and good/bad direction.
- Data source, owner, and reviewer.
- Measurement frequency and reporting period.
- Complementary KRIs or KCIs.
- Actions when results are Amber or Red.
- Manipulation risks and controls.

After designing, test-calculate the KPIs on a sample dataset, checking denominators, missing records, duplicates, and exclusions. Present a one-page executive dashboard highlighting three issues requiring decisions rather than merely listing numbers.

KPIs turn governance objectives into trackable, actionable information. When metrics have clear definitions and formulas, reliable data, justified targets, accountable owners, and thresholds linked to decisions, the organization gains visibility into progress, control quality, and areas needing improvement. KPI suites must be reviewed alongside risks and operational shifts so reporting reflects actual outcomes rather than easily collected data.
