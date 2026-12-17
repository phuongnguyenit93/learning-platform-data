# Avoiding metrics that drive wrong behaviors

Metrics help organizations translate information security and risk governance posture into trackable, comparable information for decision-making. Yet metrics also shape how people prioritize work. When a number is tied to targets, performance appraisals, bonuses, or reporting pressure, employees may focus on optimizing that number rather than achieving the outcome the organization actually wants.

For example, if operations teams are judged solely on ticket closure time, they may close tickets prematurely before issues are fully resolved. If security teams are judged by closed vulnerability counts, they may prioritize easy fixes over the deadliest flaws. If leadership sets a “zero incidents” target, staff may hesitate to report minor incidents and near misses. Reports then look better while actual risk remains unreduced.

This phenomenon is often explained via Goodhart's Law: when a measure becomes a target, it ceases to be a good measure. Campbell's Law similarly warns that the more any quantitative indicator is used for high-stakes decision-making, the greater the pressure to corrupt the indicator and the underlying process it represents. Neither law implies organizations should stop setting goals or measuring. Instead, they remind organizations to build balanced, verifiable measurement systems and monitor the behaviors those metrics incentivize.

This lesson focuses on identifying metrics that induce perverse behavior, designing balanced metric suites, governing how metrics are used in performance reviews and GRC reporting, and checking for unintended side effects. The ultimate goal is using data to strengthen organizational protection rather than encouraging report polishing.

## 1. How Can Metrics Alter Behavior?

Initially, a metric merely describes one slice of operations. Once placed on a dashboard or tied to accountability, it begins shaping decisions. Practitioners naturally ask:

- Which metrics does leadership watch?
- Which metrics affect appraisals or bonuses?
- What work hits targets fastest?
- What activities go unmeasured and can be skipped?
- Is there a way to improve the number without improving actual outcomes?

Measuring only closed tickets sacrifices remediation quality. Measuring only days without incidents delays incident reporting. Measuring only training completion lets learners click through without absorbing content.

### 1.1. Impact Chain of a Metric

~~~mermaid
flowchart TD
    A["Organization selects a metric"] --> B["Sets target, threshold, or reward"]
    B --> C["Staff shift priorities and behaviors"]
    C --> D["Actual outcomes change"]
    C --> E["Number-gaming behaviors emerge"]
    E --> F["Data skews or loses meaning"]
    D --> G["Organization decides based on reports"]
    F --> G
    G --> H["Inspect impact and adjust metric"]
~~~

This chain is positive when the metric reflects real outcomes and performers have authority to improve them. It turns negative when the metric measures only a fragment of the job, omits quality, or incentivizes hiding problems.

### 1.2. Metrics Are Simplified Models

No single metric captures the entirety of information security posture. Patching rates alone do not prove systems are secure; low incident counts do not prove strong detection; completed drills do not prove services can recover.

Metrics always rest on definitions, scope, data sources, and assumptions. When those shift, the number's meaning shifts too. Therefore, report context and limitations rather than presenting a number as complete truth.

## 2. Distinguishing Metric Types

Before designing a metric, identify what it measures and which decisions it serves.

| Type | Meaning | Example |
|---|---|---|
| Metric | Quantitative or qualitative measurement of a state or activity | Number of privileged accounts, incident handling time |
| KPI | Metric tracking execution effectiveness against targets | On-time access review completion rate |
| KRI | Indicator warning of risk exposure or trend | Number of overdue critical vulnerabilities |
| KCI | Indicator tracking control status or effectiveness | Percentage of privileged accounts with MFA |
| Target | Desired outcome level within a period | Complete access reviews before specified date |
| Threshold | Level triggering alerts or actions | When overdue temporary access exceeds threshold |
| Limit | Boundary not to be crossed without proper treatment decision | Approved maximum tolerable downtime |
| Guardrail metric | Metric protecting quality or limits while optimizing another goal | Reopened ticket rate after closure |

One metric can serve as a KPI or KRI depending on purpose. For example, critical vulnerability counts can be a KRI tracking exposure while feeding a KPI on resolution time. State usage clearly so viewers do not misinterpret.

### 2.1. Leading and Lagging Indicators

- **Leading indicator:** tracks conditions or behaviors signaling future risk, such as unreviewed privileged account rates.
- **Lagging indicator:** tracks realized outcomes, such as unauthorized access incidents or losses.

Leading indicators aid early action yet may be weak proxies. Lagging indicators confirm real impacts yet arrive late. Sound systems combine both and test whether leading indicators genuinely correlate with outcomes.

### 2.2. Input, Activity, Output, and Outcome

| Category | What Is Measured? | Information Security Example |
|---|---|---|
| Input | Resources supplied | Budget, specialist headcount, training hours |
| Activity | Work executed | Number of access reviews, number of tests |
| Output | Direct deliverables of work | Assessment reports, remediation tickets |
| Outcome | Meaningful change in risk or capability | Reduced unneeded access, recovery within RTO |
| Impact | Effect on organizational objectives | Reduced outages, reduced customer impact |

Counting activities or outputs is easier than measuring outcomes and impacts. However, measuring activities alone lets organizations complete lots of work without reducing risk.

## 3. Mechanisms That Induce Perverse Behavior

Metrics distort behavior in predictable ways. Recognizing these mechanisms lets organizations anticipate side effects before setting targets.

### 3.1. Optimizing Proxies Instead of Outcomes

A proxy substitutes for an outcome that is hard to measure directly. For instance, training completion rates serve as a proxy for security awareness. Yet finishing a course does not mean staff can spot phishing or handle data properly.

When a proxy becomes the sole target, performers optimize the proxy without improving outcomes. Pair proxies with evidence of actual behavior or outcomes.

### 3.2. Picking Easy Work Over Important Work

When targets rely on counts, performers pick tasks that close quickly, prove easily, or carry few dependencies. Patch teams may close numerous low-severity vulnerabilities to lift completion rates while exploitable flaws on critical systems remain open.

Solve this by classifying by risk severity, exposure, asset criticality, and exploitability, while reporting backlog age and severity profiles.

### 3.3. Shifting Problems Out of Measurement Scope

If a unit is judged only on tickets inside its queue, it may bounce tickets to other teams or close old tickets and open new ones. Unit numbers look better while the issue persists.

Measure end-to-end outcomes, handoff histories, reopened tickets, and total lifespan across teams.

### 3.4. Hiding, Delaying, or Downgrading Classifications

If incident counts rank teams, staff may delay reporting or classify incidents as routine support tickets. The organization then loses visibility into exposure and detection performance.

Separate reducing harmful incidents from encouraging transparent reporting. Reporting a near miss early is positive behavior even when total report counts rise.

### 3.5. Short-Term Period Optimization Causing Long-Term Harm

Month-end or quarter-end target pressure can push teams to delay upgrades, skip testing, silence alerts, or apply fragile workarounds. Current-period reports look cleaner while technical debt and future risk accumulate.

Track long-term trends, exception age, repeat findings, and maintenance costs of temporary workarounds.

### 3.6. Distorting Data or Calculation Logic

Metrics can be manipulated by altering timestamps, tweaking denominators, dropping hard records, narrowing scope, or picking favorable snapshot timings. This may stem from intentional gaming or vague definitions.

Govern definitions, sources, versions, data edit rights, and audit trails. When methods change, document comparability impacts.

## 4. Goodhart and Campbell in Information Security Governance

### 4.1. Goodhart's Law

Once a measure becomes a target, participants face incentives to improve the number. The link between the metric and original outcome weakens as behavior shifts.

Example: low average incident handling time initially signals fast response. When hardened into a strict target, teams may close incidents before verifying root causes or split one major incident into many small tickets. Reported times drop while response quality stagnates.

### 4.2. Campbell's Law

Campbell's Law highlights risks when quantitative metrics heavily govern organizational decisions. Performance pressure corrupts data and damages the very processes the metric seeks to represent.

Example: if units are penalized for audit findings, they may shrink audit scope or avoid logging findings. Finding counts drop without improving assurance.

### 4.3. Applying Both Warnings

- Never let a single metric represent a complex goal.
- Identify what behaviors a metric might incentivize.
- Add guardrails and counter-metrics to monitor downsides.
- Use qualitative reviews and independent evidence.
- Never apply rewards or penalties mechanically on unverified numbers.
- Check whether metrics still correlate with desired outcomes.
- Review periodically as behaviors or contexts evolve.

## 5. Metrics Prone to Inducing Perverse Behavior

| Standalone Metric | Potential Resulting Behavior | Additional Measures Needed |
|---|---|---|
| Closed ticket count | Premature closure, splitting tickets, cherry-picking easy work | Reopened tickets, handling quality, risk severity |
| Average MTTR | Closing incidents before full recovery | Time to true recovery, recurrence, impact severity |
| Incident count | Underreporting or downgrading classification | Near misses, severity, report quality, detection trends |
| Vulnerability patch rate | Prioritizing easy patches | Exposure, exploitability, critical assets, vulnerability age |
| Training completion rate | Clicking through without learning | Knowledge checks, real behavior, role-based outcomes |
| Phishing simulation click rate | Dodging emails or ignoring simulations | Reporting rate, verification behavior, simulation design |
| Audit finding count | Narrowing scope or avoiding logging | Severity, repeat findings, remediation quality |
| Days without incidents | Hiding events or delaying reports | Transparency, near misses, losses, detection capability |
| Compliance rate | Checking boxes superficially | Evidence, scope, operational effectiveness, exceptions |
| Number of exercises | Running easy drills to hit counts | Test objectives, findings, retests, recovery capability |
| Overall uptime | Ignoring failures in critical user groups or functions | Journey-based SLIs, regional errors, service tiers |
| Composite risk score | Tweaking scores or weights to look good | Component scores, method changes, above-appetite risks |

None of these metrics are inherently bad. They turn dangerous when used in isolation, without clear definitions, without guardrails, or tied to rewards that push performers to optimize numbers.

## 6. Principles for Designing Safe Metrics

### 6.1. Start from Decisions to Support

Before picking a metric, ask:

- Who will use these numbers?
- What decision must they make?
- How early is that decision needed?
- What concrete action can the metric change?
- If the figure rises or drops, what will users do?

If no decision or action links to it, the metric may not need frequent collection.

### 6.2. Measure Outcomes Whenever Possible

Prioritize meaningful outcomes—data recoverable within RPO, unneeded access revoked, high-risk vulnerability exposure reduced, or non-recurring incidents. When measuring only outputs, state limitations clearly and tie them to verified outcomes.

### 6.3. Use Balanced Metric Suites

Every major objective needs complementary lenses:

- Speed and quality.
- Volume and risk severity.
- Prevention and detection.
- Outcomes and user experience.
- Compliance and control effectiveness.
- Short-term results and long-term trends.

Avoid metric sprawl. Pick a small set of meaningful metrics and understand how they interact.

### 6.4. Add Guardrails and Counter-Metrics

Guardrails protect boundaries or quality that must not be sacrificed while optimizing a primary metric. Counter-metrics offer a counterweight revealing side effects.

For instance, if targeting lower MTTR, guardrails can track reopened incident rates and verified recovery rates. If targeting faster on-time patching, a counter-metric can track change-induced outages or rollbacks.

### 6.5. Segment by Risk

Never lump all systems, data, and incidents into one rate. Segment by:

- Asset and service criticality.
- Data sensitivity.
- Internet exposure.
- Exploitability and severity.
- Business unit, environment, and region.
- Vendor tier and dependency.
- Roles and user groups.

An enterprise-wide average can conceal a small, high-risk pocket.

### 6.6. Avoid Creating Blame Incentives

Metrics should uncover systemic issues and improve capability. If every defect triggers personal blame, staff stop reporting and sharing lessons. Distinguish honest mistakes, process flaws, resource gaps, and deliberate violations.

## 7. Designing Metrics with a Standard Structure

Every metric needs a specification before entering dashboards or targets.

| Field | Question to Answer |
|---|---|
| ID and name | Does the metric have a stable ID and clear name? |
| Purpose | Which decision or goal is supported? |
| Definition | Exactly what is counted or measured? |
| Formula | What are the numerator, denominator, unit, and exception rules? |
| Scope | Which systems, groups, timeframes, and objects are in scope? |
| Source | Which systems or records supply the data? |
| Frequency | When is it collected and reported? |
| Owner | Who owns definition, quality, and response? |
| Target | What is the desired level and its rationale? |
| Threshold/limit | When do alerts or escalations trigger? |
| Guardrail | What quality or boundary must be protected? |
| Action | What do recipients do when the metric shifts? |
| Limitations | What does the metric fail to measure? |
| Version | When did definitions or formulas change? |
| Evidence | Can raw data and calculation history be traced? |

### 7.1. Metric Specification Example

**Name:** Percentage of overdue critical vulnerabilities on critical assets.

- Purpose: Warn of prolonged technical exposure on high-impact assets.
- Definition: Percentage of vulnerabilities rated critical and past remediation SLA out of total critical vulnerabilities on in-scope critical assets.
- Numerator: Vulnerabilities meeting critical severity, overdue status, and critical asset criteria.
- Denominator: Total open critical vulnerabilities on critical assets at snapshot time.
- Source: Vulnerability management and asset inventory.
- Segmentation: By Internet exposure, production systems, exploitability, and owner.
- Guardrail: Do not reduce counts by downgrading severity without justification and approval.
- Action: Owners evaluate exposure-reduction measures; security escalates per thresholds.
- Limitations: Does not fully reflect undiscovered vulnerabilities or uninventoried assets.

## 8. Formulas, Denominators, and Scope

Much gaming stems from vague formulas. Specify numerators, denominators, snapshot timings, eligibility rules, and missing-data handling.

### 8.1. Ratios

A general ratio:

\[
\text{Rate} = \frac{\text{Cases meeting criteria}}{\text{Total eligible cases}} \times 100\%
\]

For instance, the percentage of privileged accounts with MFA must cover active in-scope privileged accounts. Define handling for service accounts, emergency accounts, locked accounts, and approved exceptions. Never drop hard-to-handle items from the denominator arbitrarily.

### 8.2. Shifting Denominators

If denominators shift across periods, rates may improve or worsen without real control changes. For example, on-time patching rises if teams exclude uninventoried assets from scope.

Report together:

- Numerator and denominator.
- Rate.
- Count of out-of-scope assets or cases.
- Inventory coverage rate.
- Scope changes and rationales.

### 8.3. Averages and Percentiles

Averages hide slow outliers. For incident resolution or vulnerability remediation times, consider median, high percentiles like P90 or P95, and distributions by severity.

For instance, a 4-hour average MTTR can mask 5% of incidents dragging on for days. Reports must expose high percentiles and target breaches.

### 8.4. Time Definitions

For processing times, define:

- Start point: detection, confirmation, ticket creation, or workflow trigger?
- End point: ticket closure, containment, service restoration, or full verification?
- Does it count vendor or user wait time?
- Are non-business hours excluded?
- How are paused or reopened tickets handled?

Never use a label like MTTR without specifying whether R stands for response, repair, or recovery. Keep names and definitions consistent across reports.

### 8.5. Rates Are Not Probabilities

A completion rate or detection rate is not automatically a risk probability. Do not interpret ordinal scores or operational rates as loss probabilities without validated models and data.

## 9. Designing Balanced Metric Suites

An information security objective should be tracked via complementary metrics rather than one standalone number.

### 9.1. Example: Vulnerability Management

| Perspective | Metric | Question |
|---|---|---|
| Exposure | Critical vulnerabilities on Internet-facing assets | What is current danger level? |
| Speed | Time to exposure reduction or remediation | How fast does the organization respond? |
| Quality | Re-emergence or rollback rate post-patching | Are fixes durable? |
| Coverage | Percentage of critical assets scanned | Are assets being missed? |
| Backlog | Age of overdue vulnerabilities by risk tier | What issues linger? |
| Impact | Incidents or outages caused by vulnerabilities | What is the end outcome? |

### 9.2. Example: Incident Response

| Perspective | Metric | Question |
|---|---|---|
| Detection | Time from anomalous activity to detection | Are threats spotted early? |
| Response | Time to first containment action | Is spread halted promptly? |
| Recovery | Time until service meets required operational level | How well do services recover? |
| Quality | Recurring incident rate with same root cause | Are root causes fixed? |
| Culture | Near misses reported and handled | Do staff report proactively? |
| Impact | Impact on customers, data, and operations | What were actual consequences? |

### 9.3. Example: Awareness Training

| Perspective | Metric | Question |
|---|---|---|
| Coverage | Percentage of target group reached | Who remains untrained? |
| Knowledge | Scenario-based test results | What do learners understand? |
| Behavior | Suspicious email reporting rate via right channel | How do staff act under risk? |
| Impact | Preventable human-behavior incidents and losses | Is risk falling? |
| Guardrail | False reports or disruption from simulations | Does the program cause side effects? |

Never use phishing simulation click rates as the sole gauge or a basis for ranking individuals. Simulation design, audience mix, and reporting ease heavily skew results.

## 10. Avoiding Perverse Incentives Through Targets and Rewards

When metrics link to personnel appraisals or bonuses, gaming risk climbs. Carefully govern usage.

### 10.1. Never Reward Based on a Single Metric

Rewarding closed ticket counts sacrifices quality. Rewarding patched vulnerability counts encourages picking easy flaws. Penalizing incident counts suppresses reporting.

Security outcomes often depend on factors beyond one individual's control. Never tie an entire risk outcome to one employee or team without accounting for authority, resources, complexity, and dependencies.

### 10.2. Combine Outcomes and Desired Behaviors

In performance evaluations, consider:

- Remediation quality and thoroughness.
- Risk-based prioritization.
- Transparency and early reporting.
- Cross-team collaboration.
- Root-cause discovery and recurrence prevention.
- Evidence quality and process adherence.
- Verified improvement actions.

Never penalize staff simply for reporting more incidents or findings. Assess whether reports are honest, evidence-backed, and help reduce organizational risk.

### 10.3. Use Target Bands and Thresholds

For some metrics, staying within a band or below a ceiling makes more sense than maximizing or minimizing at all costs. For instance, near-miss reports should not target “as low as possible”; track participation, report quality, and action completion rates instead.

### 10.4. Distinguish Accountability from Controllability

Accountable owners need authority, resources, and data to influence a metric. If a team is judged on a vendor-dependent SLA without contractual leverage or escalation paths, the metric feels unfair and encourages timestamp manipulation.

## 11. Detecting and Controlling Metric Gaming

Metric gaming is optimizing or manipulating figures to hit reporting targets without advancing actual goals. Not every distortion is fraud; many arise from process gaps or vague definitions. Controls must catch both.

### 11.1. Warning Signs

- Metrics jump suddenly with no matching control changes.
- Closed tickets rise while reopen rates also climb.
- Incident counts fall while near misses and staff reports drop abnormally.
- Denominators or scopes shift at period-end.
- Compliance rates rise while evidence is missing or stale.
- Many cases move into exception statuses or drop out of reports.
- Resolution times show clustered timestamps or odd edits.
- Vulnerability counts fall while inventory or scan rates fall too.
- Teams show near-perfect metrics while major incidents keep hitting.
- Performers can edit raw data without an audit trail.

### 11.2. Data Controls

- Restrict edit rights and separate data entry from approval where needed.
- Retain lineage, timestamps, and change histories.
- Reconcile against independent source systems.
- Save data snapshots and formula versions per reporting period.
- Audit deleted, excluded, reassigned, or reopened records.
- Track denominator and scope shifts.
- Sample raw records to verify outputs.

### 11.3. Behavioral Checks

During reviews, ask not only “Are the numbers right?” but also:

- How did performers alter their work to meet targets?
- Were important unmeasured tasks neglected?
- Was work split or re-statused to improve stats?
- Do reporters feel pressured to conceal problems?
- Does the metric harm customers, safety, or quality?
- Can targets be met by subverting original intent?

## 12. Data Quality and Comparability

Metrics are trustworthy only with adequate data quality. Mathematically exact dashboards still mislead if sources are incomplete or scopes unrepresentative.

### 12.1. Data Quality Dimensions

| Dimension | Meaning | Question |
|---|---|---|
| Completeness | Completeness | Are systems, groups, or records missing? |
| Accuracy | Accuracy | Does data reflect real-world state? |
| Timeliness | Timeliness | Is data fresh enough for decisions? |
| Consistency | Consistency | Do sources apply uniform definitions and units? |
| Validity | Validity | Do values fit allowed domains and formats? |
| Lineage | Traceability | Can sources, transforms, and versions be traced? |

### 12.2. Data Freshness

Dashboards must show when data was last updated. If connectors fail or data expires, display stale or unavailable statuses instead of leaving Green indicators as if data were live.

### 12.3. Definition Changes

When modifying formulas, scope, or source systems:

1. Record old and new versions.
2. State change rationale.
3. Identify affected periods.
4. Recalculate historical series where feasible and appropriate.
5. If incomparable, mark a break in the time series.
6. Notify dashboard users.

Never splice two series with different definitions without annotations.

## 13. Designing Dashboards That Discourage Wrong Behaviors

Dashboards should help readers grasp status, trends, confidence levels, and required actions.

### 13.1. Displaying Multiple Perspectives

A GRC dashboard can include:

- Primary metrics alongside balanced metrics.
- Segmentation by criticality and scope.
- Trends over time.
- Distributions and percentiles rather than averages alone.
- Denominators, absolute counts, and coverage.
- Refresh timestamps and data quality statuses.
- Thresholds, limits, and breach actions.
- Exceptions, unverified data, and measurement limits.

### 13.2. Avoid Context-Free Rankings

Ranking units or individuals encourages hiding problems, picking easy scopes, and unhealthy competition. If comparing is necessary, normalize for scale, exposure, complexity, and scope of control. Reports should spotlight trends, root causes, and improvement opportunities.

### 13.3. Pair Numbers with Narrative

Major reports should explain:

- What changed?
- Why did it change?
- How reliable is the data?
- Which risks or impacts require attention?
- Are there side effects or trade-offs?
- Who must act and by when?

Never display Red/Amber/Green colors without commentary and action.

## 14. Practical Example: MTTR and Incident Handling Quality

### 14.1. Initial Metric

A SOC targets reducing Mean Time to Resolve (MTTR) below four hours. After two quarters, reports show MTTR dropped from eight hours to three hours. Leadership concludes response capability improved.

However, sample record reviews reveal:

- Tickets were closed once initial indicators were contained without verifying full scope.
- Incidents awaiting vendors moved to “pending external,” stopping the clock.
- Recurring incidents opened fresh tickets, keeping each ticket's duration short.
- High-impact incidents were downgraded to avoid hurting KPIs.

MTTR dropped, yet the time until risk was actually controlled did not drop accordingly.

### 14.2. Redesigned Measurement Suite

| Perspective | New Metric | Guardrail / Counter-Metric |
|---|---|---|
| Response speed | Time from confirmation to first containment action | Percentage of verified containment actions |
| Recovery | Time until service reaches required operational level | Reopened and recurring incident rates |
| Investigation quality | Percentage of incidents with confirmed scope, cause, and impact | Rate of records missing evidence |
| Risk exposure | Exposure duration of high-severity incidents | Breakdown by severity and asset |
| Learning | Percentage of verified root-cause remediation actions | Repeat finding count |

### 14.3. Reporting Rules

- Keep original tickets intact and link follow-on tickets.
- Never drop vendor wait time from total exposure duration; optionally report internal time and dependency time separately.
- Separate containment, eradication, recovery, and closure.
- Use median and P90 by severity tier.
- Sample-verify closed tickets.
- Never tie bonuses solely to MTTR.

### 14.4. Conclusion

MTTR remains useful when completion states are clearly defined and paired with recovery quality, recurrence, and exposure metrics. The goal is shrinking risk lifespan, not merely ticket open time.

## 15. Practical Example: Training Completion Rate

### 15.1. Initial Metric

An enterprise targets 100% staff completion of security awareness training. The training team sends reminders and reports 99% completion.

Post-course feedback reveals employees left lessons playing in background tabs; sales teams cannot verify bank-account change requests; support staff do not know how to report suspicious emails.

### 15.2. Balanced Measurement Suite

- Coverage: percentage of target group reached.
- Completion: role-based course completion rate.
- Knowledge: scenario question scores.
- Behavior: suspicious email reporting rate via proper channel.
- Outcome: percentage of sensitive procedures executed properly in sample checks.
- Guardrail: training duration, accessibility, and content feedback.

### 15.3. Actions

Build role-based tracks, add payment and customer-data scenarios, check comprehension briefly post-course, run controlled drills, and measure reporting behavior. Never use standalone phishing simulation scores to rank individuals or make staff fear reporting.

## 16. Practical Example: Vulnerability Patching Rate

### 16.1. Initial Metric

Infrastructure teams receive a target to patch 95% of vulnerabilities within SLA. Reported compliance hits 97%, yet key assets remain poorly inventoried and exploitable flaws on public systems stay open.

### 16.2. Replacement Suite

| Metric | Purpose |
|---|---|
| Percentage of critical assets scanned | Measure coverage |
| Exploitable vulnerabilities on Internet-facing assets | Measure exposure |
| Age of overdue critical vulnerabilities | Measure lifespan |
| Time to exposure reduction | Measure risk-reducing action |
| Percentage of patching changes causing rollbacks | Measure change quality |
| Re-emergence rate | Measure fix durability |
| Exception counts and ages | Measure temporarily accepted risk |

### 16.3. Anti-Gaming Rules

- Never remove assets from scope without approval and justification.
- Preserve severity history and any classification edits.
- Report both counts and rates.
- Segment by exploitability, exposure, and criticality.
- Track time to exposure mitigation when immediate patching is impossible.
- Sample-verify closed records.

## 17. Practical Example: Incident Counts and Reporting Culture

One unit aims to report “zero incidents” for the quarter to hit targets. Staff avoid logging near misses out of fear of evaluation penalties. Consequently, governance teams lose data on phishing behavior and configuration mistakes.

Organizations should separate:

- Confirmed incidents.
- Near misses.
- Suspicious activity reports.
- Rate of timely reporting via proper channels.
- Severity and impact.
- Remediation action completion rate.
- Same-root-cause recurrence levels.

Rising report counts can signal a healthier, more transparent culture—especially as staff report earlier. Evaluate reporting quality and handling outcomes rather than assuming high report counts mean weak performance.

## 18. Process for Evaluating a Metric Before Adoption

~~~mermaid
flowchart TD
    A["Identify decision to support"] --> B["Select appropriate outcomes and proxies"]
    B --> C["Write definition, scope, and formula"]
    C --> D["Anticipate potential induced behaviors"]
    D --> E["Design guardrails and counter-metrics"]
    E --> F["Verify data sources and quality"]
    F --> G["Pilot without rewards/penalties"]
    G --> H["Observe figures and actual behaviors"]
    H --> I{"Gaming or side effects?"}
    I -->|Yes| J["Adjust metric, target, or usage"]
    I -->|No| K["Approve and deploy into operations"]
    J --> G
    K --> L["Review periodically"]
~~~

### 18.1. Pre-Release Checklist Questions

1. Does the metric measure outcomes or merely activities?
2. Is it a proxy, and has that proxy been validated?
3. Can performers improve the number without improving outcomes?
4. Can targets be met by excluding difficult cases from scope?
5. Does the metric encourage hiding, delaying, or downgrading classifications?
6. Could it degrade quality, safety, or customer experience?
7. Are appropriate guardrails and counter-metrics in place?
8. Can data be verified independently?
9. Do accountable owners have authority and resources to influence it?
10. How will the metric be used in individual or unit evaluations?

## 19. Metric Lifecycle Governance

Metrics require owners and lifecycles just like any other governance asset.

### 19.1. Lifecycle States

- **Proposed:** proposed with supported decisions stated.
- **Designed:** equipped with definition, formula, scope, and guardrails.
- **Piloting:** undergoing trials to validate data and behavioral impact.
- **Approved:** approved for formal use.
- **Active:** collected and reported.
- **Under review:** examined due to context shifts or gaming signs.
- **Deprecated:** no longer suitable; retired with history preserved.

### 19.2. Roles

| Role | Responsibility |
|---|---|
| Metric owner | Accountable for purpose, definition, and breach actions |
| Data owner | Ensures data sources, quality, and access controls |
| Analyst / reporting team | Calculates, checks, and presents metrics |
| Control / risk owner | Explains control state and related risks |
| HR / performance management | Reviews metric usage in staff appraisals |
| Risk / compliance governance | Reviews impacts on appetite, obligations, and governance |
| Internal audit | Independently assesses measurement system design and reliability |
| Executive sponsor | Approves targets and governance-tier usage |

### 19.3. Change Rules

Changes to definitions, formulas, denominators, sources, or targets require logging and approval matching impact level. If changes affect performance appraisals or compliance status, announce in advance and reassess historical data where appropriate.

### 19.4. When to Retire a Metric

Consider retiring or redesigning when:

- The metric no longer informs decisions.
- Proxies no longer correlate with outcomes.
- Data is unreliable or collection cost outweighs value.
- The metric repeatedly induces perverse behaviors.
- Better outcome metrics exist.
- Context or processes shift so historical series lose comparability.

Never keep a metric simply because it has been collected for years or fills out a dashboard.

## 20. Reporting Metrics to Leadership

Leadership reports should focus on exposure, shifts, decisions, and actions—avoiding leaderboards meant merely to pressure units.

A report can include:

1. Reporting period objective and scope.
2. Three to five key risks or major trends.
3. Core metrics paired with guardrails.
4. Segmentation by critical assets or services.
5. Anomalous events and root causes.
6. Data quality and unverified portions.
7. Required actions, owners, and deadlines.
8. Decisions or resources needing leadership approval.

### 20.1. Narrative Example

Instead of merely reporting “on-time patching reached 97%,” state:

> On-time patching improved from last period, yet two exploitable vulnerabilities on Internet-facing assets remain overdue. Scan coverage on critical assets reached 92%; unscanned gaps sit in a vendor-managed environment. Teams applied temporary exposure-reduction measures and pressed the vendor to finish scanning. Leadership must decide whether to allocate resources to replace legacy components this period.

This narrative surfaces the denominator, unmeasured gaps, specific risk, and needed decision.

## 21. Role of Culture and Psychological Safety

Well-designed metrics cannot compensate for a culture where staff fear reporting. Organizations must enable raising issues, admitting mistakes, and sharing near misses without unjustified blame.

Practices include:

- Leadership responds constructively to early, honest reporting.
- Distinguish honest errors, capability gaps, system flaws, and willful violations.
- Never judge individuals on standalone report counts.
- Share incident lessons without exposing unnecessary personal details.
- Allow challenging metric definitions and formulas.
- Include metric side effects in periodic reviews.
- Disclose transparently how data is used in performance reviews.

Psychological safety does not mean waiving accountability. Deliberate fraud, cover-ups, or policy violations still follow disciplinary processes. The goal is ensuring good-faith reporters are never punished for surfacing problems the organization needs to see.

## 22. Common Mistakes

- **Using one metric for complex goals:** ignores quality, scope, and impact.
- **Setting targets before verifying data:** creates baseless targets.
- **Counting volume only:** encourages easy work over important work.
- **Omitting denominators:** pretty percentages with unknown scope.
- **Using averages alone:** conceals extreme outliers.
- **Tying rewards/penalties mechanically:** heightens gaming and concealment incentives.
- **Lacking guardrails:** optimizes speed by sacrificing quality.
- **Equating high reporting with poor performance:** weakens reporting culture.
- **Skipping source verification:** dashboards rest on stale or incomplete data.
- **No version control:** invalid cross-period comparisons.
- **No segmentation:** hides risks on critical assets.
- **Failing to retire obsolete metrics:** maintains low-value collection overhead.

## 23. Self-Check and Applied Exercises

Before approving a metric, ask:

1. Which decision does this metric support?
2. Does it measure outcome, output, or merely activity?
3. Has the proxy been validated?
4. What wrong behaviors might arise once it becomes a target?
5. Can numerators, denominators, timestamps, or scope be gamed?
6. Which guardrails protect quality and safety?
7. Is segmentation by risk level needed?
8. Is data lineage and quality sufficiently trustworthy?
9. Who owns it and holds authority to act?
10. When should the metric be reviewed or retired?

### 23.1. Capstone Exercise

An organization sets three goals for its information security department:

- Reduce incident resolution time.
- Increase on-time vulnerability patching rate.
- Reach 100% staff training completion.

After two quarters, dashboards show all three goals met. Yet an independent audit reveals incident tickets closed early, vulnerabilities on critical assets unaddressed, and staff unable to remember how to report suspicious emails.

Complete these tasks:

**Part A – Behavioral Diagnosis**

- Identify which metrics acted as proxies.
- List at least two ways each metric can induce gaming or side effects.
- Distinguish data defects, metric design flaws, and cultural issues.

**Part B – Redesigning the Suite**

- Design balanced metric suites for incident response, vulnerability management, and training.
- Include at least one outcome metric, one leading indicator, and one guardrail per goal.
- Define numerator, denominator, scope, source, frequency, and owner.

**Part C – Governance**

- Specify how metrics are used in leadership reporting and performance reviews.
- Propose data controls and audit trails to catch gaming.
- Design a review workflow when metrics improve suddenly while outcomes stagnate.

**Part D – Pilot**

- Pick one metric and run a pilot without rewards/penalties.
- Interview performers about how their behavior changed.
- Compare figures against a sample of source records.
- Document side effects and propose adjustments.

### 23.2. Evaluation Rubric

| Criterion | Weight | Satisfactory Evidence |
|---|---:|---|
| Identifying proxies and wrong behaviors | 20% | Clearly explains gaming mechanisms and side effects |
| New metric quality | 25% | Clear definitions, formulas, scope, and sources |
| Balanced metric suite | 20% | Appropriate outcome, leading, lagging, and guardrail metrics |
| Governance and data | 15% | Clear owners, audit trails, change control, and reviews |
| Pilot and verification | 15% | Evidence comparing metrics against actual behavior/outcomes |
| Accountability | 5% | Explicit assumptions, limitations, and decisions |

### 23.3. Deliverables

- List of current metrics and behavioral risks.
- Metric specifications for the new suite.
- Table of primary metrics, guardrails, and counter-metrics.
- Data, denominator, segmentation, and versioning rules.
- Pilot plan and verification methodology.
- Sample dashboard or narrative report.
- Decision log and review schedule.

Metrics are useful when they sharpen risk understanding and drive better action. To avoid metrics that induce wrong behaviors, organizations must evaluate definitions, data, targets, rewards, culture, and side effects together. Good measurement is not about crafting pretty numbers; it is about producing trustworthy evidence to strengthen controls, protect operations, and make accountable decisions.
