# Leading and lagging indicators

An organization may report that security incidents dropped over the past quarter, yet that alone is insufficient to conclude that risk decreased. Detection capability may have weakened, staff may be reporting less, or monitoring scope may have narrowed. Conversely, recorded incidents may rise after an organization improves reporting channels and early detection. To understand its risk posture, an organization must track both conditions that signal future incident likelihood and outcomes that have already occurred.

**A leading indicator** reflects conditions, behaviors, or trends that may alter the likelihood or impact severity of a future risk. **A lagging indicator** records events, losses, or outcomes that have already happened. Both types complement one another: leading indicators support early action; lagging indicators reveal what actually happened and help evaluate governance outcomes.

In the SECURITY_GOVERNANCE_RISK module, leading and lagging indicators connect the risk register to controls, treatment plans, incidents, compliance, and governance reporting. Organizations must select indicators based on risk scenarios, define sources and formulas, set thresholds, assign owners, and interpret results in context. An indicator has value only when it informs understanding or concrete decisions.

## 1. What Are Leading and Lagging Indicators?

Leading indicators signal conditions that may increase or decrease risk before consequences materialize. For example, unreviewed privileged accounts, overdue critical vulnerability rates, untested vendor dependencies, or staff failing to complete role-based training can reveal weaknesses needing attention.

Lagging indicators capture outcomes that have already occurred. For example, confirmed account compromise incidents, downtime hours, affected data records, financial losses, or confirmed audit findings represent results of activities and risks within a period.

| Indicator Type | Focus | Primary Question | Example |
|---|---|---|---|
| Leading | Conditions that may alter risk | What signals rising danger or weakening control? | Unreviewed privileged accounts |
| Lagging | Events or consequences that already occurred | What happened and what was the impact? | Confirmed unauthorized access incidents |

An indicator is not inherently leading or lagging in every context. Classification depends on the risk and the question the indicator serves. For example, failed login attempts can be a leading signal of credential compromise risk; yet when measuring the volume of an attack campaign that already occurred, it can also serve as an observed outcome for the period.

## 2. Why Combine Both Indicator Types?

Relying solely on lagging indicators keeps an organization looking backward at consequences. Once damage occurs, earlier opportunities for prevention may already be lost. Relying solely on leading indicators can create an illusion that risk is controlled despite lacking evidence of actual outcomes.

Combining both helps:

- Detect conditions driving rising risk early.
- Verify whether preventive actions produce real change.
- Assess actual consequences and damage levels.
- Distinguish real improvement from measurement or data-scope shifts.
- Balance investments across prevention, detection, response, and recovery.
- Support escalation when indicators breach thresholds.
- Provide leadership and the board with deeper visibility.
- Learn from incidents to refine indicators and controls.

For example, overdue critical vulnerabilities are a leading indicator. Exploitation incidents or resulting downtime hours are lagging indicators. Tracking only incidents misses rising exposure. Tracking only overdue vulnerabilities fails to show what impact those weaknesses have caused.

## 3. Distinguishing Leading/Lagging from KRI, KPI, and KCI

Leading/lagging describes an indicator's timing relative to an event or outcome. KRI, KPI, and KCI describe a metric's governance purpose. These two classifications are not mutually exclusive.

- **KRI (Key Risk Indicator):** risk indicator tracking conditions or trends showing whether exposure is rising or falling.
- **KPI (Key Performance Indicator):** operational effectiveness metric tracking target achievement or process performance.
- **KCI (Key Control Indicator):** control metric tracking control design, deployment, or operation.

| Example | Purpose Classification | Timing Role |
|---|---|---|
| Unreviewed privileged accounts | KRI or KCI depending on definition | Typically leading |
| On-time access review completion rate | KCI/KPI | Typically leading for access risk |
| Confirmed privilege abuse incidents | KRI or outcome metric | Lagging |
| Incident resolution time | KPI | Lagging for incidents that occurred |
| Recovery exercises meeting targets | KCI/KPI | Leading for actual recovery capability |
| Unplanned outage hours | KRI/outcome metric | Lagging |

Do not call every operational metric a KPI or every alert metric a KRI without defining it. One metric can serve multiple purposes, but state how it is used in each report to prevent conflicting interpretations.

## 4. Relationship Between Risk, Conditions, and Consequences

A strong indicator links to a concrete risk scenario. A useful way to build this is to trace the chain:

**Cause/condition → Risk event → Consequence → Business impact.**

Example for unauthorized access risk:

~~~text
Conditions:
- Privileged accounts are not reviewed
- MFA is not fully enforced
- Vendor access is not revoked promptly
          |
          v
Event:
Account is compromised or abused
          |
          v
Consequence:
Unauthorized access, configuration changes, or data exfiltration
          |
          v
Impact:
Service disruption, data breach, investigation costs,
notification obligations, and reputational damage
~~~

Leading indicators typically measure conditions upstream of the event. Lagging indicators typically measure the event, consequence, or impact downstream. Mapping this chain prevents choosing indicators merely because data is easy to pull without relevance to the risk scenario.

## 5. Characteristics of a Useful Leading Indicator

A good leading indicator has a plausible link to one or more drivers that alter risk. It need not predict a specific incident precisely, but it must help the organization identify conditions requiring action.

Desirable characteristics:

- Tied to a risk scenario or control objective.
- Observable or measurable before consequences occur.
- Backed by suitable data sources and update frequency.
- Has thresholds or trends requiring attention.
- Has an accountable owner and breach actions.
- Stratifiable by criticality.
- Verifiable for reliability and limitations.
- Does not create incentives to hide or polish numbers.

For example, “overdue critical vulnerabilities on critical internet-facing assets” is usually more useful than “total vulnerabilities across the enterprise” because it focuses on meaningful exposure. Still, the indicator must define severity, critical assets, overdue status, and exclusions.

## 6. Characteristics of a Useful Lagging Indicator

Lagging indicators identify events that occurred and evaluate the impact of risks or control programs.

A good lagging indicator must:

- Clearly define the counted event or consequence.
- Specify confirmation and exclusion criteria.
- Record scope, severity, and timing.
- Support grouping by asset, service, or root cause.
- Avoid double-counting one event across multiple systems.
- Have supporting sources and evidence.
- Separate confirmed impact from estimates.
- Be used for improvement rather than merely ranking performance.

For example, confirmed critical incidents in a quarter require rules defining “critical,” unique incident IDs, logging timestamps, status, and handling of incidents spanning multiple periods.

## 7. Building Indicators from the Risk Register

Do not start by gathering all collectable data. Start from the risks and decisions requiring support.

Suggested process:

1. Select the risk or control objective to monitor.
2. Describe the scenario, causes, event, and consequences.
3. Identify factors observable before the event occurs.
4. Identify outcomes to record after the event occurs.
5. Select indicators representing those factors.
6. Define data sources, formulas, and frequency.
7. Set baselines, thresholds, and escalation levels.
8. Assign data owners and indicator owners.
9. Define actions when indicators shift.
10. Verify whether the indicators actually support decisions.

A single risk may require multiple indicators. For instance, data loss risk may need indicators covering backup coverage, restore test results, backup vault access permissions, and data loss incident counts. No single metric captures every facet.

## 8. Building Leading Indicators by GRC Domain

### 8.1. Identity and Access Management

Leading indicators may include:

- Number of ownerless privileged accounts.
- Percentage of privileged accounts not reviewed on schedule.
- Number of vendor accounts active past access end date.
- Percentage of critical systems lacking policy-mandated MFA.
- Number of access entitlements lacking approval justification.
- Median time from termination event to access revocation.
- Number of service accounts with secrets not rotated per policy.

Separate user accounts, service accounts, emergency accounts, and shared accounts. Combining them all can mask high-risk groups.

### 8.2. Vulnerability Management

Leading indicators may include:

- Overdue critical vulnerabilities by asset criticality.
- Percentage of internet-facing assets unscanned in the period.
- Backlog age of exploitable vulnerabilities.
- Percentage of patches tested but not yet deployed.
- Number of systems no longer supported by vendors.
- Percentage of patching exceptions lacking compensating controls.

Do not measure total vulnerability count alone. Analyze by severity, exploitability, exposure, asset value, and backlog age.

### 8.3. Data Management

Leading indicators may include:

- Percentage of critical data lacking an owner.
- Number of unmapped sensitive data flows.
- Percentage of data stores without reviewed access rules.
- Number of data backups not verified for integrity.
- Percentage of pipelines lacking quality checks.
- Number of unresolved data retention exceptions.

Corresponding lagging indicators can include data incidents, affected records, erroneous reports caused by bad data, or confirmed obligation breaches.

### 8.4. Vendor Management

Leading indicators may include:

- Number of critical vendors with incomplete assessments.
- Percentage of contracts missing incident notification or recovery support clauses.
- Number of vendors failing to deliver control evidence on schedule.
- Number of single points of dependency lacking alternatives.
- Number of third-party access permissions lacking owner confirmation.
- Percentage of vendor exit plans not yet tested.

Lagging indicators can include third-party incidents impacting the organization, vendor-caused outage hours, or confirmed contractual SLA breaches.

### 8.5. Business Continuity and Recovery

Leading indicators may include:

- Percentage of critical activities with valid BIAs.
- Percentage of recovery plans not reviewed after changes.
- Number of critical dependencies lacking an owner.
- Percentage of scenarios not yet exercised end-to-end.
- Number of systems with backups never tested for restoration.
- Number of unmitigated single points of failure.
- Percentage of critical vendors with unverified recovery capability.

Lagging indicators can include actual outage duration, RTO/RPO achievement rate in incidents, activities forced onto manual workarounds, and outage losses.

### 8.6. Culture and Training

Leading indicators may include:

- Percentage of high-risk roles not completing mandatory training.
- Percentage of staff unaware of incident reporting channels in surveys.
- Percentage of teams not conducting role-based drills.
- Number of processes with verification steps lacking practical guides.
- Percentage of managers not confirming unit awareness accountability.

Lagging indicators can include recurring behavior-related incidents, time to report events, and confirmed procedural mishandling rates. Interpret cautiously: rising reports may reflect an improved reporting culture.

## 9. Building Outcome-Based Lagging Indicators

Lagging indicators must reflect actual events and impacts. Common groups:

| Domain | Outcome Indicator |
|---|---|
| Security incidents | Incident counts by severity and type |
| Disruption | Total service unavailability duration |
| Data | Confirmed affected records or files |
| Financial | Recorded response, recovery, and loss costs |
| Compliance | Confirmed breaches or unmet obligations |
| Audit | High findings and repeat findings |
| Access | Confirmed unauthorized access or privilege abuse cases |
| Vendors | Third-party incidents impacting operations |
| Recovery | RTO/RPO misses in tests or incidents |
| People | Recurring incidents tied to behavioral/process causes |

Separate incidents, events, near misses, and control findings. Do not lump them into a single “incidents” number when definitions and severities differ.

## 10. Designing Formulas and Definitions

Every indicator requires a definition clear enough for two independent people to compute the same result from the same data source.

An indicator specification should contain:

- Indicator ID and name.
- Purpose and associated risk.
- Type: leading or lagging; KRI, KPI, or KCI if applicable.
- Numerator and denominator definitions.
- Unit of measure.
- Scope and inclusion/exclusion rules.
- Data source and owner.
- Frequency, period, and cutoff timestamp.
- Formula and rounding rules.
- Baseline and thresholds.
- Accountable party and actions.
- Limitations and interpretation rules.

Example:

~~~text
Name: Percentage of privileged accounts not reviewed on schedule
Type: Leading / KRI-KCI
Numerator: Number of in-scope privileged accounts due
           without valid review evidence
Denominator: Total in-scope privileged accounts due
Formula: (Numerator / Denominator) x 100%
Source: IAM and access review management system
Frequency: Monthly
Owner: IAM Owner
Action: Verify list, escalate overdue cases
Limitations: Exclude test accounts only with documented
             justification and stored approval
~~~

Do not use an indicator's name as its definition. For instance, “patching rate” could mean patches installed over total patches, patched assets over total assets, or remediated vulnerabilities over total vulnerabilities. State the exact calculation explicitly.

## 11. Selecting Appropriate Units and Denominators

A metric can shift substantially depending on its denominator. Without defined scope, results mislead.

For example, the rate of patched systems can be calculated as:

- Patched assets / total in-scope assets.
- Remediated vulnerabilities / total vulnerabilities requiring fix.
- Patches deployed on time / total patches due.

These three measurements answer three different questions. Do not compare them as if they were the same metric.

Specify:

- Whether the counting unit is account, asset, vulnerability, incident, transaction, or day.
- Whether the denominator includes inactive assets.
- How out-of-scope assets are treated.
- How duplicate or missing records are handled.
- Whether denominator changes across periods are explained.
- Whether late-arriving data alters closed periods.

For ratios, display both numerator and denominator whenever it helps readers grasp scale. 50% can mean 1/2 or 500/1,000—two very different situations.

## 12. Baselines, Targets, and Alert Thresholds

These concepts must be distinguished:

- **Baseline:** initial state or reference point used for comparison.
- **Target:** desired outcome within a timeframe.
- **Threshold:** level triggering warning, investigation, or action.
- **Tolerance:** acceptable range of variance per policy or appetite.
- **Escalation trigger:** condition requiring reporting to a higher authority.

For example, the baseline may be 12% unreviewed privileged accounts at program launch. The target is reducing below the approved limit within two quarters. Warning thresholds can trigger on consecutive increases or limit breaches. Targets and thresholds must reflect risk levels rather than copying other organizations.

### Thresholds Are Not Always Single Numbers

Some indicators require conditional thresholds:

- Any ownerless privileged account requires review.
- An incident affecting sensitive data may require escalation regardless of record count.
- A critical system failing recovery testing may require immediate action.
- A consecutive upward trend can matter even before crossing an absolute limit.

Clearly define quantitative thresholds, qualitative conditions, and escalation authority.

## 13. Measurement Frequency and Data Latency

Measurement frequency must match risk velocity and action lead times.

| Frequency | Appropriate When | Example |
|---|---|---|
| Near real-time | Risk shifts rapidly and needs immediate action | Anomalous privileged access alerts |
| Daily | Tracking queues or processing states | Newly discovered critical vulnerabilities |
| Weekly | Tracking progress and exceptions | Unreviewed accounts |
| Monthly | Suitable for program trends or periodic controls | Control completion rates |
| Quarterly | Suitable for governance oversight | Key risks, trends, and appetite levels |
| Event-driven | Upon material change or incident | Vendor incident or regulatory change |

Data latency can render an indicator useless for action. A monthly report cannot warn about a privileged account currently being abused. Conversely, continuously measuring a slow-changing metric raises cost without adding value.

Record creation time, collection time, calculation time, and report cutoff date. If data is incomplete, state it clearly rather than presenting it as final.

## 14. Analyzing Trends Instead of Single Periods

A single point-in-time snapshot is rarely enough to understand direction. Organizations should examine time series, volatility, seasonality, and scope changes.

Analyze:

- Multi-period upward/downward trends.
- Absolute and relative changes.
- Percentage change from baseline.
- Mean and median values.
- High percentiles such as P90 or P95 where appropriate.
- Case backlog age.
- Recurrence rates.
- Differences across units, asset types, and criticality.
- Shifts caused by policies, tools, or measurement changes.

For example, overdue vulnerabilities dropping from 100 to 60 looks like an absolute improvement. Yet if in-scope assets doubled, check normalized rates and risk levels per asset. Similarly, average handling time can be skewed by a few long outliers; median and high percentiles add clarity.

Do not cherry-pick timeframes just to make results look positive. Use consistent comparison windows and explain methodology or scope changes.

## 15. Segmentation and Criticality Analysis

Aggregate metrics can hide concentrated risk. Segment by meaningful attributes.

Examples:

- By asset criticality.
- By internet-facing versus internal environment.
- By data type and sensitivity.
- By business unit.
- By vendor or subcontractor.
- By account type.
- By incident severity.
- By geography or legal entity.
- By backlog age.
- By exception status.

For example, enterprise-wide access review completion may hit 98%, while the missing 2% sits entirely on critical payment systems. Aggregate reporting dulls urgency. Segmentation pinpoints meaningful risk and prioritizes action.

Avoid over-segmenting into tiny groups that expose personal data or produce noisy conclusions from tiny sample sizes. When counts are small, use qualitative descriptions or appropriate groupings.

## 16. Combining Leading and Lagging Indicators in One Suite

An indicator suite should show conditions, events, and impacts together. Do not force a strict one-to-one pairing for every metric; one risk can have multiple causes and multiple consequences.

| Risk | Leading Indicator | Lagging Indicator |
|---|---|---|
| Account compromise | Privileged accounts lacking MFA or unreviewed | Confirmed account compromise incidents |
| Vulnerability exploitation | Overdue critical vulnerabilities on critical assets | Exploitation incidents and downtime |
| Data leakage | Uncontrolled sensitive data flows | Data incidents and affected records |
| Vendor outage | Critical vendors with untested recovery plans | Vendor-caused outage hours |
| Data loss | Backups not tested for restoration | Data loss events or failed restores |
| Payment fraud | Unverified information change requests | Confirmed fraudulent transactions |
| Non-compliance | Obligations lacking owner or evidence | Confirmed breaches or unmet findings |
| Weak response capability | Key roles lacking drills | Detection/coordination times in incidents |

View the suite as a system. If leading indicators worsen while lagging indicators stay flat, there is an opportunity for early intervention. If leading indicators improve yet lagging indicators stay poor, check impact lag, control effectiveness, or other causes.

## 17. Distinguishing Signals, Correlation, and Causation

An indicator shifting alongside incidents does not prove it caused them. Correlation may stem from a third factor or measurement changes.

For example, training sessions and phishing reports may rise together. One cannot conclude training caused more phishing; staff may simply recognize and report phishing better.

When analyzing, ask:

- Did the indicator precede the event?
- Is there a plausible mechanism linking the indicator to the risk?
- Did other factors change concurrently?
- Did measurement scope or definitions change?
- Are suitable comparison groups or historical data available?
- Does the pattern repeat across multiple periods or scenarios?
- Does evidence from investigations or testing support it?

Use cautious phrasing such as “associated with,” “may reflect,” or “warrants further investigation” when causal proof is lacking. Avoid claiming “indicator X reduced incident Y” based solely on correlation.

## 18. False Signals, False Positives, and False Negatives

Indicators can trigger inaccurate warnings or miss real issues.

- **False positive:** the indicator alerts when no actionable issue exists.
- **False negative:** the indicator fails to alert even though risk or an issue emerged.

For example, automated detection of ownerless accounts may misfire because directories are out of sync. Conversely, shared accounts may never appear if the source fails to capture that account type.

Track:

- Confirmed alert rate.
- Dismissed alert rate and reasons.
- Issues discovered via other channels that the indicator missed.
- Time from condition emergence to alert.
- Backlog of unreviewed alerts.
- Post-verification adjustment rate.

Do not optimize an indicator by suppressing alerts if doing so increases miss risk. Balance sensitivity, precision, and response capacity.

## 19. Avoiding Metric Gaming

When indicators tie to performance reviews or rewards, teams may optimize numbers rather than reducing risk.

Examples:

- Closing tickets to meet SLA before resolving the underlying issue.
- Dropping hard-to-fix assets from the denominator.
- Reclassifying incidents downward to lower critical counts.
- Splitting or merging incidents to alter statistics.
- Logging training completion without comprehension.
- Approving prolonged exceptions to cut overdue counts.
- Fixing easy vulnerabilities first while neglecting critical systems.

Mitigation measures:

- Independently audit data samples and classifications.
- Track both quality and quantity.
- Publish calculation and exclusion rules.
- Never tie bonuses/penalties to a single isolated indicator.
- Review results by criticality and backlog age.
- Retain change histories and rationales.
- Combine leading, lagging, and qualitative assessments.
- Encourage honest reporting even when numbers worsen.

## 20. Indicator Data Quality

An indicator is trustworthy only when its source data meets quality requirements.

Verify:

- **Accuracy:** numbers reflect actual events or states.
- **Completeness:** required scope and records are not missing.
- **Consistency:** definitions match across sources and periods.
- **Timeliness:** data updates quickly enough.
- **Validity:** values conform to rules.
- **Uniqueness:** events or objects are not double-counted.
- **Traceability:** figures trace back to sources and transformations.

For instance, incidents can be double-counted if one event appears in the SIEM, ticketing system, and vendor report without a correlation ID. Define the counting unit and deduplication rules.

When data sources are incomplete, reports must display coverage or an “insufficient data” status. Never convert missing data into zero.

## 21. Indicator Governance and Ownership

Every indicator requires an accountable party. Data ownership and risk ownership may be separate.

| Role | Responsibility |
|---|---|
| Risk owner | Defines monitoring needs, assesses meaning, and acts on risk |
| Metric owner | Maintains definition, thresholds, targets, and indicator usage |
| Data owner | Accountable for data sources and quality |
| Data steward/analyst | Normalizes, checks, calculates, and explains data |
| Control owner | Supplies control status and evidence |
| GRC/risk function | Coordinates methodology, aggregation, and escalation |
| IT/Security operations | Supplies operational data and fixes technical issues |
| Internal audit | Independently assesses methodology, data, and controls when in scope |

Define who can edit definitions, approve thresholds, validate data, and receive alerts. Never let one individual alter source data, change formulas, and approve results without proper checks.

## 22. Establishing Actions on Threshold Breaches

An indicator creates no value unless it triggers appropriate action.

A response plan should specify:

1. Trigger condition.
2. Recipients and verifiers.
3. Verification deadline.
4. Severity and scope assessment method.
5. Immediate actions.
6. Escalation tier if unresolved.
7. Remediation owner.
8. Deadline and expected outcome.
9. Tracking method until closure.
10. Criteria to return the indicator to normal status.

For example, when unreviewed privileged accounts breach threshold, the IAM owner verifies the list, classifies accounts, revokes unnecessary access, or enforces supplemental review. If an active ownerless account is found, immediate policy escalation may be required.

Distinguish alerts requiring investigation from confirmed breaches. Never assume an incident occurred solely because an indicator crossed a threshold.

## 23. Presenting Indicators in Dashboards and Governance Reports

Dashboards must help readers grasp status, trends, and actions. Never present just a row of numbers or status colors.

An indicator card should contain:

- Name and brief definition.
- Current period value.
- Baseline and target.
- Warning/escalation thresholds.
- Multi-period trend.
- Numerator/denominator or scale.
- Scope and cutoff date.
- Owner.
- Breach action.
- Data limitations or notes.

Example:

| Indicator | Current | Prior | Threshold | Trend | Action |
|---|---:|---:|---:|---|---|
| Unreviewed privileged accounts | 8/120 (6.7%) | 5/118 (4.2%) | 2% | Worsening | Verify owners and escalate |
| Overdue critical vulnerabilities on critical assets | 14 | 18 | 10 | Improving but above threshold | Prioritize fixing 14 cases |
| Recovery scenarios meeting RTO | 7/9 (77.8%) | 8/9 (88.9%) | 100% per plan | Worsening | Analyze two failing scenarios |

Table numbers illustrate presentation only. Actual reports require sources and definitions. Never use Red/Green colors without documenting thresholds or actions.

## 24. Linking Indicators to Risk Appetite and Tolerance

KRIs and related indicators must sit within the context of approved risk appetite.

An indicator may have three zones:

- **Within limits:** results lie within acceptable bounds; continue monitoring.
- **Warning:** results approach thresholds or worsen; analyze and take preventive action.
- **Breached:** limits violated; escalate, assess risk, and decide treatment.

Not every indicator requires the same three-color model. Some cases carry zero tolerance—for instance, an active privileged account without an owner. Others require combining absolute thresholds and trends.

When appetite is breached, reports must state breach duration, root cause, owner, measures, residual risk, and decision authority. Never merely change a dashboard color.

## 25. Interpreting Diverging Leading and Lagging Indicators

The two indicator types can move differently due to lag, scope, or measurement effects.

| Situation | Interpretation to Consider |
|---|---|
| Leading worsens, lagging flat | Risk may be rising while consequences have not appeared yet; verify and act early |
| Leading improves, lagging still poor | Time lag, legacy weaknesses, or ineffective controls may be at play |
| Both leading and lagging worsen | Signal of rising risk; verify cause and escalate |
| Both leading and lagging improve | Positive signal, yet verify sustainability and data quality |
| Lagging rises, leading unchanged | Leading indicators may be mismatched, incomplete, or other causes exist |
| Lagging drops, leading unchanged | Insufficient basis to conclude risk fell; may reflect luck or detection shifts |

Do not force both types to move in lockstep. Account for lag between conditions and consequences, scope shifts, detection coverage, and external factors.

## 26. Practical Example: Phishing and Account Compromise Risk

An organization wants to monitor phishing risk leading to account takeover.

### Leading Indicators

- Percentage of staff not completing phishing awareness training.
- Percentage of accounts lacking required MFA.
- Percentage of simulated phishing messages reported by users.
- Median time from receiving suspicious messages to reporting.
- Percentage of email systems lacking proper protection controls.

### Lagging Indicators

- Number of confirmed account compromise incidents.
- Number of unauthorizedly accessed accounts.
- Number of incidents requiring credential resets.
- Time from detection to containment.
- Number of affected systems or datasets.

### Interpretation

If phishing reporting rates rise, do not immediately conclude risk rose. Staff may simply recognize threats better. Read alongside simulation click rates, actual incidents, reporting speed, and email protection coverage.

If MFA gaps grow among critical accounts, address that condition immediately even before any compromise occurs. Leading indicators prioritize action ahead of impact.

## 27. Practical Example: Service Disruption Risk

An online transaction service depends on cloud infrastructure, IAM, DNS, databases, and a payment provider.

### Leading Indicators

- Number of critical dependencies lacking tested failover plans.
- Percentage of backups not tested for restoration.
- Number of open misconfigurations or vulnerabilities on critical components.
- Percentage of vendors with unconfirmed recovery capability.
- Number of major changes lacking completed dependency reviews.

### Lagging Indicators

- Total service outage duration.
- Number of failed transactions.
- Number of RTO/RPO misses.
- Recovery and customer support costs.
- Number of recurring incidents from the same root cause.

If backup tests fail, act before data loss occurs. If real incidents still miss RTO despite healthy redundancy metrics, verify whether indicators measure true end-to-end capability rather than isolated components.

## 28. Practical Example: Third-Party Risk

A SaaS vendor stores customer data and provides essential support services.

### Leading Indicators

- Vendor has not delivered assurance reports on schedule.
- Number of open high control findings.
- Percentage of vendor access permissions unreviewed.
- Unassessed subcontractor dependencies.
- Untested data export or transition plans.
- Unconfirmed incident notification clauses.

### Lagging Indicators

- Number of vendor incidents affecting data or services.
- Total outage duration caused by the vendor.
- Number of confirmed SLA breaches.
- Costs or losses from third-party incidents.
- Number of emergency data recoveries or failovers required.

A high percentage of assessed vendors is insufficient to conclude risk is low if the most critical vendors remain unassessed. Segment by criticality and access scope.

## 29. Exercise: Building an Indicator Suite

For each risk, build a table linking conditions, events, and impacts.

| Component | Question |
|---|---|
| Risk scenario | What unwanted event could occur? |
| Drivers | Which conditions increase likelihood or impact? |
| Leading indicators | Which data can measure those conditions? |
| Lagging indicators | If the event occurs, what outcomes must be recorded? |
| Data source | Which source is authoritative and sufficiently reliable? |
| Threshold | When must investigation, action, or escalation occur? |
| Owner | Who validates data and who owns treatment? |
| Response | What actions execute when indicators shift? |
| Limitations | What missing data, lag, or assumptions affect conclusions? |

Example for data loss risk:

- Risk scenario: transaction data is lost or unrecoverable after an incident.
- Drivers: incomplete backups, compromised backup access, unavailable encryption keys, failing restore tests.
- Leading indicators: backup success rate, age since last restore test, backup vaults sharing fault domains, access exception counts.
- Lagging indicators: data loss events, unrecoverable data volume, actual restore time, and financial loss.
- Response: investigate failed backups, fix permissions, retest restoration, and escalate when targets are breached.

## 30. Common Mistakes

**Relying solely on lagging indicators.** Organizations look only at past consequences and miss preventive opportunities.

**Relying solely on leading indicators.** Conditions look good while lacking proof of real outcomes and impact.

**Treating leading indicators as guaranteed forecasts.** Indicators reflect signals or conditions, not certainty that events will occur.

**Confusing correlation with causation.** Two metrics moving together do not prove one caused the other.

**Using aggregate metrics to hide key risks.** Segment by asset, data, vendor, and severity.

**Failing to define denominators.** Ratios distort due to scope or exclusion shifts.

**Ignoring latency.** Slowly updated indicators arrive too late to guide action.

**Double-counting events.** One incident logged across multiple systems gets counted repeatedly.

**Setting arbitrary thresholds.** Thresholds must tie to appetite, impact, and response capacity.

**Optimizing numbers instead of reducing risk.** Closing tickets or dropping records polishes metrics without reducing risk.

**Lacking owners and actions.** Indicators breach thresholds with nobody accountable for action.

**Failing to disclose data limitations.** Readers trust conclusions stronger than the evidence supports.

## 31. Case Study Exercise

A digital service provider monitors information security risk quarterly. The current report shows:

- Security incidents declined for two consecutive quarters.
- Unreviewed privileged accounts increased.
- On-time remediation rate for critical vulnerabilities improved.
- One group of critical systems still holds many overdue vulnerabilities.
- Staff reporting of suspicious emails increased.
- Actual recovery time for one service exceeded target.
- One critical vendor has not completed recovery plan testing.

### Tasks

1. Classify each given metric as leading or lagging in its appropriate context.
2. Identify which risks have worsening leading signals.
3. Explain why declining incident counts alone cannot prove risk dropped.
4. Propose at least two additional leading indicators for recovery risk.
5. Identify the denominator and scope details needing clarification for the patching rate.
6. Propose thresholds and actions for unreviewed privileged accounts.
7. Explain how to interpret the rising phishing report rate.
8. Propose how to escalate the vendor risk.
9. Identify data and evidence to verify before presenting to the Board.
10. Draft a brief governance commentary based on these indicators.

### Analysis Hints

Declining incidents is a lagging indicator; unreviewed privileged accounts, overdue vulnerabilities, and untested vendor recovery are typically leading indicators. Actual recovery time exceeding target is an outcome observed in an exercise or incident, hence lagging for recovery capability. Rising phishing reporting can reflect healthier reporting behavior—evaluate alongside simulation data and confirmed incidents.

Patching rates require segmentation by critical assets, severity, exploitability, and overdue duration. A strong overall rate does not offset backlogs on critical systems. For unreviewed privileged accounts, identify owners, review deadlines, exception grounds, and actions where access is unneeded.

The Board report should present both positive signals and gaps: declining incidents and higher phishing reporting alongside unreviewed privileged access and recovery gaps. State data confidence, action owners, and next update dates.

## 32. Knowledge Self-Check

**Question 1.** What does a leading indicator primarily reflect?

- A. Consequences that have already occurred.
- B. Conditions or trends that may change risk likelihood or impact.
- C. Program costs only.
- D. Closed ticket counts only.

Answer: **B**. Leading indicators support recognizing conditions and acting early.

**Question 2.** What role do lagging indicators play?

Suggested answer: Record events or outcomes that occurred, supporting assessment of impact, effectiveness, and lessons learned.

**Question 3.** Does a drop in incidents prove risk decreased?

Answer: **No**. Check alongside detection capability, monitoring coverage, reporting behavior, incident severity, and leading indicators.

**Question 4.** Do leading indicators predict incidents with certainty?

Answer: **No**. They reflect risk-linked signals or conditions; interpret with confidence levels and context.

**Question 5.** Why must a ratio's numerator and denominator be disclosed?

Suggested answer: To understand actual scale, scope, and calculation; identical ratios can represent vastly different counts.

**Question 6.** How does a KRI differ from a leading indicator?

Suggested answer: KRI describes the purpose of tracking risk; leading describes an indicator's timing relative to an event. A KRI can be leading or lagging depending on definition.

**Question 7.** What should be done when leading indicators worsen while lagging indicators remain flat?

Suggested answer: Verify data, evaluate the risk linkage mechanism, investigate root causes, and take preventive action per defined thresholds.

**Question 8.** Why track false positives and false negatives?

Suggested answer: To know whether indicators create unnecessary alerts or miss real issues, enabling tuning of data, rules, and thresholds.

---

Leading and lagging indicators offer two complementary views of risk: predictive conditions and realized outcomes. When built from risk scenarios with clear definitions, reliable data, thresholds, owners, and actions, indicators enable organizations to spot weaknesses early, assess real impacts, and make evidence-based GRC decisions.
