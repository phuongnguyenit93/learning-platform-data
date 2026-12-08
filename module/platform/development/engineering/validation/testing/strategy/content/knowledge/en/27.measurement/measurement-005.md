# Evaluating Early-Detected Defects and Production Escapes

In a validation testing strategy (`VALIDATION_TESTING_STRATEGY`), the number of executed tests or pass rate does not fully reveal a process's defect detection capability. A system can achieve a high pass rate while still letting many critical defects reach users. Conversely, the number of defects found during development may increase because the team tests better, covers a broader scope, or changes the product more frequently.

To evaluate defect detection quality, it is necessary to examine **at which stage defects are found, which defects are only detected after deployment, their impact, and the time required to detect and resolve them**. Measurement must link defects to the release or change that caused them, distinguish new defects from known ones, deduplicate records, and normalize by scale or usage when comparing.

This lesson presents how to define early-detected defects and production escapes, design lifecycle metrics, collect and classify data, interpret results in context, construct calculation examples, and turn metrics into process improvements.

## 1. Understand early-detected defects and production escapes

### 1.1. What is an early-detected defect?

An early-detected defect is a defect confirmed before the relevant version or change reaches production users. Depending on the process, defects can be found during:

- Requirements analysis or design reviews.
- Source code reviews.
- Unit tests or component tests.
- Contract tests and integration tests.
- System tests or E2E tests.
- User acceptance testing (UAT).
- Staging or pre-production environments.

Early detection reduces fix costs and limits user impact, but it is only meaningful when defects are properly logged, classified, and resolved. An unverified scanner warning should not be counted as a confirmed defect. A test failure caused by the environment is also not automatically a product defect.

### 1.2. What is a production escape?

A production escape (or escaped defect) is a product defect first detected after the relevant version has been deployed into the production environment. Defects can be detected by:

- Users or customers.
- Monitoring and alerting systems.
- Support or operations teams.
- Data or transaction reconciliations.
- Controlled production testing.
- Incident investigations or post-deployment analyses.

Not every production incident is a defect of the newly released version. Incidents can be caused by infrastructure, configuration, operational actions, vendors, or a pre-existing bug. Investigation and release attribution are required before including it in escaped defect metrics.

### 1.3. Distinguish introduction phase and detection phase

These two milestones often differ:

- **Introduction phase:** when a change creates the defect, such as during coding, schema edits, or configuration changes.
- **Detection phase:** when sufficient evidence confirms the defect.

For example, an authorization bug is introduced in the first commit, goes undetected in unit and integration tests, and is reported by a customer after two weeks in production. The introduction phase is development; the detection phase is production.

Do not conclude a defect originated in production merely because it was detected there. Distinguishing the two milestones helps identify which control opportunities were missed and which team can improve the process.

### 1.4. Distinguish newly detected defects from known shipped defects

A defect detected in staging but left unfixed before release is a known accepted or deferred defect. It is not a defect that was “undetected” before production, even though users may encounter its impact post-deployment.

Track separately:

| Category | Meaning | Example |
|---|---|---|
| Detected and fixed pre-release | Defect found before production and fix verified. | Unit test catches rounding bug; developer fixes it and regression test passes. |
| Detected earlier but released open | Known defect, possibly with a waiver or risk acceptance decision. | Display bug on one browser is temporarily accepted. |
| First detected post-release | Defect unconfirmed before production and found after deployment. | Users report being unable to complete checkout. |
| Non-product incident | Issue from infrastructure, configuration, or external factors, not attributed to a product bug if confirmed by investigation. | Production vendor outage outside the application's control. |

This categorization prevents escape metrics from being inflated or masked by inconsistent classification.

## 2. Build a lifecycle defect classification model

### 2.1. Define uniform detection phases

The organization needs a sufficiently stable list of phases to compare over time. Example:

| Phase code | Phase | Evidence example |
|---|---|---|
| REQ | Requirements analysis | Review finds conflicting business rules. |
| DESIGN | Design/architecture | Review finds missing access control at service boundaries. |
| REVIEW | Code review | Reviewer catches incorrect comparison condition. |
| UNIT | Unit/component test | Logic or boundary-value test fails. |
| INTEGRATION | Contract/integration test | Service mishandles schema or transaction. |
| SYSTEM | System/E2E test | Cross-system user flow fails to complete. |
| UAT | Acceptance testing | Business representative discovers behavior does not meet needs. |
| STAGING | Pre-production | Release candidate check catches bug. |
| PROD | Production | Users, monitoring, or operations detect bug. |

Categories can be merged or split according to actual workflows, but definitions should not change between reporting periods without a conversion mapping.

### 2.2. Record introduction phase separately

When investigating a defect, record the introduction phase at the level supported by evidence:

- Requirements or business rules.
- Design or architecture.
- Code or configuration.
- Integration or migration.
- Deployment or operations.
- Undetermined.

Do not force investigators to pick a cause if data is insufficient. `UNKNOWN` or `UNDER_INVESTIGATION` is more useful than a guessed label.

### 2.3. Classify by severity

Defect counts do not fully reflect impact. Record severity according to shared policy, based on:

- Impact on users.
- Data loss or corruption.
- Financial impact.
- Security and privacy risk.
- Service disruption level.
- Scope of affected users, tenants, or transactions.
- Recoverability and detectability.

Classification example:

| Level | Guiding description |
|---|---|
| Critical | Severe data loss, widespread unauthorized access, severe transaction errors, or core service outage. |
| High | Critical functionality heavily impaired, data or transactions may be wrong, requires major workaround. |
| Medium | Partial functionality affected, workaround available or limited scope. |
| Low | Minor impact, mostly cosmetic or convenience, does not corrupt core data. |

Severity must be assessed by real impact, not by fix difficulty or lines of code changed.

### 2.4. Identify unique defects and link incidents

One bug can generate many user tickets or alerts. Counting every ticket as a defect will double-count numbers. Define aggregation rules based on root cause or buggy behavior.

Each defect should have:

- Unique Defect ID.
- Related release or cohort.
- Affected component and feature.
- Introduction phase and detection phase.
- Severity and priority level.
- Timestamps for detection, confirmation, fix, and fix deployment.
- Related incidents, customer tickets, or alerts.
- Root cause if identified.
- Status and evidence.

If a fixed defect reappears due to regression, record the recurrence as a separate event and link it to the original defect. Counting policies must remain consistent to avoid duplication while not hiding defect recurrence.

## 3. Define cohorts for fair measurement

### 3.1. What is a cohort?

A cohort is a group of changes, features, or releases tracked as one unit. To evaluate early-detected defects and production escapes, determine which defects belong to the same cohort.

Options include:

- A release or deployment version.
- A batch of changes released together.
- A feature or epic.
- A service over a time period.
- A clearly related set of commits or deployments.

For example, all defects tied to release R-42 are tracked within a 30-day window after release deployment. State the window and attribution rules clearly.

### 3.2. Attribute defects to the causing release

Do not blame the latest release for every defect detected during the week after deployment. Bugs can exist from older versions or arise from configuration and data.

Use evidence such as:

- Commit or change ID introducing the behavior.
- First version exhibiting the defect.
- Deployment history.
- Logs, traces, and reproduction data.
- Root-cause analysis.
- Confirmation from the component owner.

If the release cannot be determined, mark attribution as unknown and do not automatically assign it to the nearest cohort.

### 3.3. Choose a post-release observation window

Defects may only surface as data accumulates, load grows, or a rare condition occurs. A 24-hour window may suit some flows, but it is too short for bugs appearing only at month-end or after a billing cycle.

Choose windows based on product characteristics, for example:

- 7 days for bugs typically surfacing right after deployment.
- 30 days for a typical operating period.
- 60 or 90 days for long-cycle workflows.
- One full business cycle for reconciliation, billing, or periodic reporting.

These figures are examples. Use the same window when comparing equivalent cohorts and flag cohorts that have not yet reached full observation duration.

### 3.4. Handle late-detected defects

If a bug from release A is only detected while release B is live, attribute it to cohort A when evidence exists. If unattributable, record attribution unknown and report separately.

Do not close a cohort too early and ignore late-detected defects. Reports can display provisional numbers and update as more defects are confirmed.

## 4. Early detection and escape metrics

### 4.1. Defect distribution by detection phase

This is the count or share of defects first confirmed at each phase. It shows where the process is catching defects.

Can be presented in a table:

| Detection phase | Defect count | Share |
|---|---:|---:|
| Requirements/design/review | 12 | 15% |
| Unit/component | 28 | 35% |
| Integration/API | 20 | 25% |
| System/UAT/staging | 12 | 15% |
| Production | 8 | 10% |
| **Total** | **80** | **100%** |

Shares must be calculated over the same cohort and counting rules. If phase counts or scopes change, add notes so readers understand.

### 4.2. Pre-production detection rate

Pre-production detection rate can be defined as:

\[
\text{Pre-production Detection Rate}
=
\frac{\text{Defects first detected before production}}
{\text{Total unique defects in cohort}}
\times 100\%
\]

This metric reflects the proportion of defects caught before the version reached production. It does not by itself prove all defects were fixed or the release is safe.

### 4.3. Production escape rate

A commonly used definition:

\[
\text{Production Escape Rate}
=
\frac{\text{Defects first detected in production}}
{\text{Total unique defects in cohort}}
\times 100\%
\]

When pre-production and production groups are mutually exclusive, share the same cohort, and share the same observation window, the two rates sum to 100%.

Specify the denominator clearly. If counting only confirmed defects, exclude unverified alerts; if a production defect cannot yet be attributed, report it separately instead of silently omitting it.

### 4.4. Defect Removal Efficiency (DRE)

DRE measures the percentage of defects detected pre-production out of total confirmed defects for the cohort:

\[
\text{DRE}
=
\frac{D_{\text{pre}}}
{D_{\text{pre}} + D_{\text{prod}}}
\times 100\%
\]

Where:

- \(D_{\text{pre}}\): unique defects first detected before production.
- \(D_{\text{prod}}\): unique defects first detected after production deployment within the observation window.

This definition measures pre-production detection effectiveness. It does not directly measure the percentage of defects fixed and verified pre-release. If resolution needs evaluation, also track closure status and fix verification.

Some organizations use DRE or defect leakage with different definitions. When implementing, publish the official formula and keep it consistent to avoid flawed comparisons.

### 4.5. Pre-release resolution rate for early-detected defects

To know whether early-found defects were actually resolved, measure:

\[
\text{Pre-release Closure Rate}
=
\frac{\text{Pre-release defects fixed and passed retest}}
{\text{Pre-release defects detected}}
\times 100\%
\]

Waived defects or those shipped open must not be counted as closed. Count only when fix and retest evidence exists.

### 4.6. Known-open release rate

Separately track defects detected pre-release that remain open at deployment time:

\[
\text{Known-open Release Rate}
=
\frac{\text{Known defects remaining open at release}}
{\text{Pre-release defects detected}}
\times 100\%
\]

This metric makes release decisions with known bugs visible. Segment by severity and link waivers if applicable.

### 4.7. Severity-weighted escape rate

Two releases may have the same count of production defects yet vastly different impacts. An agreed severity weighting can be used:

\[
\text{Weighted Escape Score}
=
\sum_{i=1}^{n} w(s_i)
\]

Where \(w(s_i)\) is the assigned weight for the severity of defect \(i\). For example, an organization might choose Critical = 10, High = 5, Medium = 2, Low = 1.

A weighted rate can be computed:

\[
\text{Weighted Escape Rate}
=
\frac{\text{Total weight of production defects}}
{\text{Total weight of cohort defects}}
\times 100\%
\]

Weights are governance conventions, not absolute objective measures. Publish assignments, do not change them arbitrarily across periods, and always inspect Critical/High defect counts separately.

### 4.8. Escaped defect density by usage

Absolute production defect counts can rise when user or transaction volume grows. To compare products of different scales, normalize by a suitable denominator:

- Production defects per 10,000 transactions.
- Production defects per 1,000 active users.
- Production defects per request volume.
- Production defects per agreed unit of change size.

Example:

\[
\text{Escaped Defects per 10,000 Transactions}
=
\frac{\text{Confirmed production defects}}
{\text{Transactions within the same window}}
\times 10,000
\]

The denominator must reflect opportunities for the bug to occur. For a bug affecting only report exports, payment transaction count may not be an appropriate denominator. Choose exposure tied to the at-risk behavior.

### 4.9. Detection and resolution times

In addition to rates, measure times:

- **Time to Detect (TTD):** from when the buggy change enters the relevant environment until the defect is detected.
- **Time to Confirm:** from initial detection to defect confirmation.
- **Time to Fix:** from confirmation until the fix is ready.
- **Time to Verify:** from fix readiness until retest passes.
- **Time to Mitigate/Restore:** time to reduce impact or restore service in production.

For production defects, you can measure from impact start until monitoring or users detect it. Distinguish introduction time, impact start time, and detection time; all three are not always precisely known.

## 5. Collect reliable data

### 5.1. Data sources

You can combine:

- Issue tracker or defect management.
- Test management and CI/CD results.
- Deployment records and release metadata.
- Incident management.
- Customer support tickets.
- Monitoring, alerts, logs, and traces.
- Root-cause analyses.
- Security findings and vulnerability management.
- Change/release approval records.

Do not rely on a single source if that source does not record detection phase or release attribution.

### 5.2. Minimum data fields

Each defect should have these fields:

| Field | Purpose |
|---|---|
| Defect ID | Unique identifier, prevents double counting. |
| Summary and affected behavior | Describes the erroneous behavior. |
| Product/module/service | Defines scope. |
| Release/cohort | Links to the version causing the bug. |
| Introduction phase | Phase of origin if known. |
| Detection phase | Phase of initial detection. |
| First detected at | Timestamp of initial detection. |
| Confirmed at | Timestamp of defect confirmation. |
| Severity/priority | Impact assessment and priority level. |
| Status at release | Closed, open, waived, or unknown. |
| Fix version | Version containing the fix. |
| Verified at | Timestamp of retest verification. |
| Customer/transaction impact | Actual impact scope if available. |
| Root cause | Cause after investigation, may be undetermined. |
| Evidence links | Related test runs, incidents, logs, traces, or tickets. |

### 5.3. Rules for recording detection phase

Use the first phase with sufficient evidence to confirm the defect. If a warning is raised in unit tests but only confirmed as a product bug after investigation, specify whether detection phase uses warning time or confirmation time.

A practical rule is to store both timestamps:

- First observed: first signal observed.
- Confirmed: first confirmation of a product defect.

Primary reports can use confirmation time to avoid counting false positives, while detection-speed metrics can track from first observed to evaluate alerting capability. Align and document usage clearly.

### 5.4. Handle duplicates and false positives

Before feeding into metrics:

1. Merge tickets with the same root cause per agreed rules.
2. Keep links to all related incidents or customer reports.
3. Exclude confirmed false positives, but store counts separately if tool quality needs evaluation.
4. Do not delete a defect because it is hard to reproduce; mark status undetermined and retain evidence.
5. Separate product bugs from infrastructure or operational issues if investigation provides sufficient grounds.

Do not merge two defects solely because they share an error message if their root causes or affected behaviors differ.

### 5.5. Data quality checks

Periodically review:

- Does the defect have a release/cohort?
- Is the detection phase valid?
- Does severity follow the shared rubric?
- Are duplicate tickets linked?
- Are timestamps consistent in time zone?
- Are production defects attributed?
- Do closed statuses have retest evidence?
- Are active waivers recorded separately?
- Have cohorts reached full observation windows?

If data is missing, display the unknown portion or data coverage. Do not fill in guesses just to make dashboards look complete.

## 6. How to read and interpret results

### 6.1. High DRE does not automatically mean high quality

High DRE indicates most known defects were detected before production. However, the metric can rise because:

- Pre-release test scope improved.
- The product had fewer risky changes.
- Production defects went unreported or unattributed.
- The observation window was too short.
- The team logs pre-release defects more thoroughly than production ones.
- Many minor bugs were caught early while severe defects still escaped.

Therefore, read DRE alongside severity, customer impact, coverage, known-open defects, and observation duration.

### 6.2. Rising pre-release defect counts can be a good sign

Rising pre-production defect counts do not necessarily show declining development quality. They can reflect:

- Expanded testing.
- Reviews catching more issues.
- More complex features.
- More consistent bug logging.
- New observability or scanning tools.

Examine escape rate, severity, and trends by cohort. If pre-release defects rise while severe production defects fall, that may signal more effective early control.

### 6.3. Few production defects does not equal low risk

Defects may go unreported because:

- Users have not exercised the affected behavior.
- Monitoring cannot observe the failure.
- Users do not report issues.
- The feature has low usage.
- The observation window is not long enough.
- Defects have not been identified or attributed yet.

Combine support, monitoring, transaction, user feedback, and proactive testing data to understand observability depth.

### 6.4. Compare by trend and equivalent cohorts

Comparing releases requires examining:

- Change size and complexity.
- User count and transaction volume.
- Number of modified services or components.
- Feature adoption level.
- Test scope and environment.
- Observation window.
- Severity and defect deduplication rules.
- Data completeness.

Do not rank development teams solely on absolute production defect counts. Products with higher traffic and broader scope have more opportunities to surface defects.

### 6.5. Inspect severe defects separately

One Critical defect can matter more than dozens of Low defects. Reports should include:

- Critical/High defects detected pre-production.
- Critical/High defects escaped to production.
- Customer or data impact.
- Detection and resolution times.
- Root cause and missed controls.
- Status of preventive actions.

Do not let a good aggregate percentage hide a severe defect.

## 7. Calculation example for a release

Suppose release R-42 has a 30-day observation window. After deduplication and attribution confirmation, the team records:

- 72 defects detected pre-production.
- 8 defects first detected in production.
- Out of 72 pre-release defects, 66 were fixed and passed retest before deployment; 6 remained open and conditionally accepted.
- Out of 8 production defects: 1 High, 3 Medium, and 4 Low.
- Total transactions during the observation window: 120,000.

### 7.1. Calculate pre-production detection rate

Total unique defects in cohort:

\[
D_{\text{total}} = 72 + 8 = 80
\]

Pre-production detection rate:

\[
\frac{72}{80} \times 100\% = 90\%
\]

### 7.2. Calculate production escape rate and DRE

\[
\text{Production Escape Rate}
=
\frac{8}{80} \times 100\% = 10\%
\]

Per the stated definition:

\[
\text{DRE}
=
\frac{72}{72+8} \times 100\% = 90\%
\]

DRE and escape rate sum to 100% in this example because the two groups are mutually exclusive and cohort data is complete.

### 7.3. Calculate pre-release defect closure rate

\[
\text{Pre-release Closure Rate}
=
\frac{66}{72} \times 100\% \approx 91.7\%
\]

The six open defects must be tracked separately. They are not counted as fixed simply because they have waivers.

### 7.4. Calculate escaped defect density

\[
\frac{8}{120,000} \times 10,000
\approx 0.67
\]

There are approximately 0.67 confirmed production defects per 10,000 transactions in the observation window. This metric is only comparable if cohorts share similar exposure and attribution rules.

### 7.5. Interpreting results and taking action

Do not conclude the release was good simply because DRE reached 90%. The team must check:

- Did the High production defect affect transactions or data?
- Were the six known-open defects accepted under proper authority?
- Do production defects cluster in a particular layer, service, or data type?
- Did monitoring catch them before customers, or after customer reports?
- Should new regression tests be added?
- Was the 30-day window sufficient for business cycles?

If the High defect stemmed from payment callbacks not being tested with duplicate data, actions might include adding idempotency integration tests, improving contract tests, and adding alerts on anomalous transaction states.

## 8. Turn metrics into process improvements

### 8.1. Analyze defect patterns by phase

If many bugs are found in system tests while few are caught in unit/integration, examine:

- Are business rules placed in the appropriate testing layer?
- Are modules too tightly coupled, making local tests hard to write?
- Are service contracts tested?
- Does test data cover states and boundary values?
- Do reviews focus on high-risk logic?
- Is observability sufficient for diagnosis?

The goal is not to push every bug down to unit tests. Some bugs only emerge when components interact and must be caught at integration or system layers.

### 8.2. Analyze escapes by risk category

Group production defects by:

- Authorization and security.
- Data integrity.
- Calculation or transaction logic.
- Performance and load.
- External integration.
- UI and usability.
- Configuration and deployment.
- Asynchrony, retries, and concurrency.

If bugs cluster in one category, adjust the strategy accordingly. Examples:

| Defect pattern | Suitable improvement actions |
|---|---|
| Cross-account access | Add role/object ownership matrix tests at API layer and review policies. |
| Incorrect amounts or rounding | Add boundary tests, property-based tests, and total reconciliation checks. |
| Duplicate or out-of-order callbacks | Strengthen integration tests for idempotency, retries, and final state. |
| Browser-specific bugs | Expand browser matrix and targeted UI checks. |
| Timeouts under load | Add performance tests, verify quotas, and add latency alerts. |
| Migration data loss | Add upgrade, rollback, backup, and data reconciliation tests. |
| Production config differs from staging | Improve config validation, drift detection, and post-deploy smoke checks. |

### 8.3. Update test strategy and test suite

Each significant defect should be reviewed to determine:

- What regression test needs to be added?
- Should the test live at unit, API, integration, or E2E layer?
- Are new data or states needed?
- Should readiness checks or environments change?
- Should monitoring or alerts be added?
- Should completion criteria or the risk register be updated?

Not every defect warrants adding an E2E test. Choose the testing layer that reproduces the root cause with appropriate cost and stability.

### 8.4. Measure effectiveness after action

After changing processes, monitor subsequent cohorts to see:

- Do target defect types decrease?
- Are defects caught at earlier stages?
- Were new false positives or flaky tests introduced?
- Did feedback time increase excessively?
- Is test cost proportional to risk reduction?
- Did customer impact decline?

Do not conclude an improvement succeeded just because one release had zero bugs. Sufficient data across multiple cycles or direct evidence of the new controls is required.

## 9. Dashboards and reporting

### 9.1. Dashboards should answer governance questions

A useful dashboard can display:

- Defects by detection phase.
- Production escape rate and DRE by cohort.
- Production defects by severity.
- Known-open defects at release time.
- Defect density by suitable exposure.
- Detection and resolution times.
- Detection source: tests, monitoring, support, or users.
- Incomplete or unattributed data scope.
- Improvement actions and statuses.

Do not show a single aggregate number without drill-down by release, service, severity, and detection phase.

### 9.2. Reports must state definitions

Every report should publish:

- Formulas and denominators.
- How unique defects are identified.
- Observation window.
- Release attribution rules.
- Severity rubric.
- Data sources.
- Count of unclassified or unconfirmed defects.
- Excluded items and rationale.
- Data update timestamp.

If definitions change, record the effective date and do not directly compare pre- and post-change numbers without adjustment.

### 9.3. Avoid using metrics to assign individual blame

Metrics reflect the process system, complexity, environment, scope, and detection opportunities. Using escape counts to rank individuals can make people reluctant to log bugs, downgrade severity, or write many low-value tests.

Use data to find control gaps, prioritize investments, and improve collaboration. Individual accountability evaluation requires context and separate processes, not inference from a single rate.

## 10. Common limitations and pitfalls

- **Counting tickets instead of unique defects:** multiple reports for the same bug inflate numbers.
- **Blaming the latest release for all post-release bugs:** wrong attribution leads to wrong conclusions.
- **Lacking an observation window:** new and old cohorts cannot be compared fairly.
- **Treating every production issue as a product defect:** ignores infrastructure, configuration, and external factors.
- **Treating high DRE as absolute high quality:** the metric does not fully capture severity or usage levels.
- **Looking only at counts, not impact:** one Critical bug can outweigh many Low bugs.
- **Ignoring known shipped defects:** waivers and known-open defects must be reported separately.
- **Not measuring usage levels:** absolute bug counts can rise with transaction volume.
- **Omitting unclassified data:** hiding unknowns makes dashboards look more accurate than reality.
- **Changing formulas between periods:** trends lose meaning.
- **Using rates to punish teams:** incentivizes hiding bugs or avoiding logging them.
- **Failing to turn numbers into actions:** measurement becomes reporting without improving controls.

## 11. Data templates and review workflow

### 11.1. Defect logging template

~~~text
Defect ID:
Title:
Product / module / service:
Release cohort:
Related commit / change / build:

Introduction phase:
Detection phase:
First observed at:
Confirmed at:
Severity / priority:
Status at release:
Fix version:
Verified at:

Erroneous behavior:
Reproduction conditions:
Affected users / transactions:
Related incident / customer ticket:
Root cause:
Missed test or control:
Evidence:
Regression test to add:
Owner and next action:
~~~

### 11.2. Cohort report template

~~~text
Release / cohort:
Deployment date:
Observation window:
Transactions / users / exposure count:
Total unique confirmed defects:

Defects detected pre-production:
- By phase:
- By severity:
- Fixed and passed retest:
- Open at release:

Defects first detected in production:
- By severity:
- By detection source:
- By impact type:
- Attributed / unattributed:

Pre-production Detection Rate:
Production Escape Rate:
DRE:
Pre-release Closure Rate:
Known-open Release Rate:
Weighted Escape Rate (if used):
Escaped Defects per exposure:

Detection / confirmation / resolution times:
Data limitations:
Notable root causes:
Improvement actions:
Owner / deadline:
Updated at:
~~~

### 11.3. Pre-publication checklist

- [ ] Detection phase and introduction phase are distinguished.
- [ ] Defects are linked to releases/cohorts with evidence.
- [ ] Duplicates and false positives are handled per rules.
- [ ] Known-open defects are tracked separately.
- [ ] Severity uses a consistent rubric.
- [ ] Observation windows and exposure are published.
- [ ] Formulas and denominators are clearly documented.
- [ ] Unattributed defects are not assigned by guesswork.
- [ ] Data from tests, incidents, support, and monitoring is reconciled.
- [ ] Cohorts with full observation windows are distinguished from provisional cohorts.
- [ ] Aggregate figures do not mask Critical/High defects.
- [ ] Improvement actions have owners and deadlines.

## Conclusion

Evaluating defect detection capability requires tracking detection phase, introduction phase, severity, and the relationship between defects and releases. DRE and production escape rate are only meaningful when definitions, cohorts, observation windows, and counting rules are aligned; known-open bugs, pre-release closure levels, exposure, and detection times must also be tracked separately. When reliable data is combined with root-cause analysis and improvement actions, teams can spot opportunities to detect defects earlier, reduce production impact, and adjust testing strategy based on evidence.
