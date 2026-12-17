# Hands-On Capstone: Building an Information Security Risk Governance Dashboard

A governance dashboard enables leadership and risk owners to see risk posture, appetite breaches, treatment progress, control effectiveness, and decisions requiring action. A strong dashboard is more than a collection of charts. It must transform data from the risk register, treatment plans, controls, KRIs, and exception records into consistent, traceable, action-oriented information.

Within the SECURITY_GOVERNANCE_RISK curriculum, the dashboard supports the full cycle: identifying assets and risks, assessing impact, choosing response measures, monitoring residual risk, reporting accountability, and retaining evidence for decisions or audits. This capstone guides building a governance dashboard from business requirements through data modeling, metrics, layout, testing, and operations.

The scenario, enterprise, figures, thresholds, and codes in this lesson are hypothetical practice data. In real deployment, substitute owner-confirmed data, metric definitions, and approved risk appetite.

## 1. Capstone Objectives and Deliverables

You act as a risk governance team member at Minh Hai Company, an enterprise providing an order management and customer care platform. Executive management wants a unified dashboard to track technology, data, supplier, and compliance risks.

Upon completing this exercise, you must deliver:

1. Dashboard requirements document specifying users and supported decisions.
2. Data source inventory and data model with identifiers, owners, and refresh timestamps.
3. KPI and KRI definitions and calculation rules.
4. Dashboard layout designs tailored per user group.
5. Sample dashboard or prototype featuring filters and drill-down.
6. Rules for data quality checks, role-based access, and information protection.
7. Test scenarios, operating procedures, and report templates.
8. List of decisions, assumptions, limitations, and backlog items.

The dashboard is deemed complete when users can answer governance questions with sourced data, understand data limitations, and know who owns the next action.

## 2. Minh Hai Enterprise Scenario

Minh Hai has roughly 300 employees delivering an order processing platform for enterprise customers. The service runs on cloud infrastructure and integrates with payment systems, CRM, and operational support suppliers. The company comprises product, engineering, operations, information security, legal, compliance, and customer care units.

Governance data currently lives across separate places:

- Risk register maintained by risk governance.
- Risk treatment plans inside a project management tool.
- Control review results inside individual unit folders.
- KRIs aggregated from monitoring, IAM, vulnerability management, and operations.
- Security exceptions approved via a separate workflow.
- Incidents tracked in an incident management system.

Executive management receives monthly spreadsheet reports. Units use different naming conventions and data cutoff timestamps. In some cases, a risk was closed in the risk register while remediation actions remained open; expired exceptions were omitted from reports; KRI values arrived late without showing data freshness status.

Executive management requires the dashboard to answer five questions:

1. Which risks threaten business objectives or breach risk appetite?
2. How have risk levels and trends shifted compared to the prior period?
3. Are treatment actions and critical controls finishing on schedule?
4. Which exceptions are expiring soon or need re-approval?
5. Who is accountable and which decisions must be made?

## 3. Identifying Users and Decisions

Before picking charts, define who will use the dashboard and what actions they must take.

| User Group | Key Questions | Needed Information | Action |
|---|---|---|---|
| Board / Risk Committee | Are critical risks within appetite? Which trends need attention? | Top risks, threshold breaches, trends, impacts, and pending decisions. | Oversee, demand accountability, or approve per authority. |
| Executive management | Where to prioritize resources or unblock issues? | Risks by unit, overdue actions, dependencies, and budget. | Allocate resources, adjust priorities, direct cross-unit efforts. |
| Risk owner | How are my risks changing? Are plans meeting targets? | Scenarios, current risk, target residual risk, actions, KRIs, and deadlines. | Update assessments, execute, or propose treatment changes. |
| Control owner | Which controls need execution or evidence? | Control schedules, execution status, failures, exceptions, and missing evidence. | Execute controls, remediate, and update evidence. |
| Information security / Operations | Which technical findings and controls need attention? | Assets, vulnerabilities, accounts, alerts, incidents, and technical status. | Investigate, remediate, monitor, and verify. |
| Compliance / Legal | Which obligations have gaps or pressing deadlines? | Obligations, linked controls, status, evidence, and deadlines. | Verify obligations, advise, and track remediation. |
| Audit / Assurance | What evidence supports conclusions? | Criteria, scope, sources, data periods, change history, and source records. | Independently inspect and log findings. |

Avoid forcing one single view onto every role. Build a shared data model feeding multiple views tailored to permissions, granularity, and responsibilities of each group.

## 4. Defining Scope and Design Principles

### 4.1. Data Scope

Version one of the dashboard covers:

- Open risks and risks closed within the reporting period.
- Inherent risk, current risk, and target residual risk levels.
- Status relative to appetite and tolerance.
- Treatment actions, assignees, deadlines, and progress.
- Critical controls, operating statuses, and test results.
- KRIs, thresholds, current values, and trends.
- Exceptions, timeframes, and risk acceptance decisions.
- Critical incidents linked to in-scope risks.

Granular details such as raw logs, credentials, restricted investigation files, or unnecessary personal data should not surface directly on overview pages. The dashboard can link out to an access-controlled evidence repository.

### 4.2. Design Principles

- **One definition per metric:** formulas, units, periods, and sources must stay consistent.
- **Display status with context:** scores must pair with impact, trends, and appetite.
- **Separate actual from expected:** never replace current risk with unachieved target residual risk.
- **Traceability:** aggregate figures must drill down to source records and evidence.
- **Accountable updates:** metrics carry clear owners and update timestamps.
- **Data minimization:** show only information needed for decisions.
- **Action-oriented design:** every alert needs an owner, threshold, and response path.
- **Avoid false precision:** qualitative scores must never masquerade as exact probabilities or monetary losses.

## 5. Building the Data Source Inventory

A dashboard is trustworthy only when users know where data originates, who owns it, and how fresh it is.

| Source | Key Data Fields | Source Owner | Expected Refresh Cadence |
|---|---|---|---|
| Risk register | Risk ID, description, owner, likelihood, impact, risk level, status, assessment date. | Risk management lead | Upon change and periodic reviews. |
| Treatment plan | Action ID, Risk ID, action, owner, due date, status, completion evidence. | Action owner / project manager | Weekly or upon status change. |
| Control register | Control ID, objective, scope, owner, frequency, operating and test results. | Control owner | Per control schedule. |
| KRI repository | KRI ID, definition, value, threshold, period, status, and source. | KRI owner | Per each metric's frequency. |
| Exception register | Exception ID, scope, rationale, approver, expiry date, compensating measures. | Security governance | Upon creation, change, and review. |
| Incident system | Incident ID, type, severity, timestamp, service, and status. | Incident manager | Event-driven. |
| Asset inventory | Asset ID, system, environment, owner, criticality, and data classification. | Asset owner / IT operations | Upon change and periodic inventory. |

### 5.1. Recording Source Metadata

For each source, store:

- System name and managing unit.
- Contact person and data owner.
- Extraction or integration method.
- Field definitions and transformation rules.
- Creation, update, and dashboard ingestion timestamps.
- Expected cadence and maximum allowed delay.
- Rules for handling duplicate, missing, or invalid records.
- Data classification and access rights.

If a source lacks an API or integration mechanism, start with version-controlled standardized templates. Define uploader, confirmer, data period, and error handling for malformed files.

## 6. Designing the Data Model

Avoid flattening everything into one wide table when one risk has multiple actions, controls, and KRIs. Direct joins across one-to-many tables duplicate rows and distort counts.

### 6.1. Core Entities

| Entity | Primary Key | Key Attributes |
|---|---|---|
| Risk | Risk ID | Name, scenario, category, owner, likelihood, impact, score, appetite status, residual risk, status, review date. |
| Treatment Action | Action ID | Risk ID, action, owner, due date, status, completion date, evidence reference. |
| Control | Control ID | Objective, owner, scope, frequency, status, test result, evidence reference. |
| Risk-Control Link | Risk ID + Control ID | Control role, support level, and related notes. |
| KRI | KRI ID | Definition, unit, thresholds, owner, frequency, good/bad polarity. |
| KRI Observation | Observation ID | KRI ID, value, period, timestamp, source, quality status. |
| Exception | Exception ID | Risk ID or Control ID, rationale, approver, start date, expiry date, compensating control. |
| Incident | Incident ID | Timestamp, type, severity, service, status, risk linkage. |
| Asset | Asset ID | Name, owner, system, criticality, data type, environment. |
| Snapshot | Snapshot ID | Reporting date, source timestamp, refresh timestamp, data quality status. |

### 6.2. Data Relationships

One risk can have multiple treatment actions and controls. One control can support multiple risks. One KRI can measure a condition spanning multiple risks. Hence, use bridge tables or an explicit relational model rather than repeating all risk fields on every action row.

~~~mermaid
erDiagram
    RISK ||--o{ TREATMENT_ACTION : has
    RISK ||--o{ RISK_CONTROL_LINK : mitigated_by
    CONTROL ||--o{ RISK_CONTROL_LINK : supports
    RISK ||--o{ EXCEPTION : may_have
    RISK ||--o{ INCIDENT_LINK : related_to
    INCIDENT ||--o{ INCIDENT_LINK : linked_to
    KRI ||--o{ KRI_OBSERVATION : measured_by
    ASSET ||--o{ RISK_ASSET_LINK : exposed_by
    RISK ||--o{ RISK_ASSET_LINK : affects
~~~

### 6.3. Mandatory Data Fields

A risk record requires at minimum:

- Unique Risk ID, immutable when renamed.
- Scenario description with cause, event, and consequence.
- Risk owner and accountable unit.
- Category, related assets, or services.
- Likelihood, impact, methodology, and assessment period.
- Inherent risk and current residual risk.
- Appetite/tolerance status.
- Treatment strategy and associated actions.
- Last assessment date and next review date.
- Status, closure date if closed, and rationale.

If an owner, assessment date, or scenario description is missing, flag the record for data quality rather than silently dropping it from the dashboard.

## 7. Standardizing Scales and Risk Appetite

The dashboard must use the organization's approved assessment methodology. The example below uses a 1–5 qualitative scale for practice.

### 7.1. Likelihood

| Score | Illustrative Description |
|---|---|
| 1 – Rare | Unlikely within assessment period; no significant signs and access conditions restricted. |
| 2 – Unlikely | Possible yet requires multiple conditions; supporting controls exist. |
| 3 – Possible | Realistic scenario; some favorable conditions or similar events occurred. |
| 4 – Likely | Multiple conditions already present; similar events or signs observed. |
| 5 – Almost certain | Event occurring or very high probability within period per internal criteria. |

### 7.2. Impact

| Score | Illustrative Description |
|---|---|
| 1 – Insignificant | Minor effect, handled within team, negligible impact on customers or services. |
| 2 – Minor | Limited disruption or deviation, routine workarounds available. |
| 3 – Moderate | Affects one process or customer group; requires multi-unit coordination. |
| 4 – Major | Significant impact on services, data, finances, or obligations. |
| 5 – Very High | Could cause severe harm to essential services, many individuals, the organization, or critical obligations. |

### 7.3. Scoring and Banding

Under the illustrative method:

Risk score = Likelihood × Impact

| Score | Illustrative Level |
|---|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–14 | High |
| 15–25 | Critical |

Scores are classification conventions on the chosen scale, not occurrence probabilities or monetary loss amounts. Never compare raw scores between organizations using different definitions of likelihood, impact, and thresholds.

### 7.4. Status Relative to Appetite

Minh Hai assumes risk appetite specifies:

- Critical risks always breach thresholds and require escalation.
- High risks involving customer data or critical services must be reviewed by the risk committee.
- Medium risks may be maintained only with an owner, controls, and review schedule.
- Low risks still require monitoring upon material changes.

These are illustrative rules, not universal standards. The dashboard should hold an appetite status field determined by policy rather than inferring solely from colors or composite scores.

### 7.5. Distinguishing Inherent and Residual Risk

- Inherent risk is pre-control risk level.
- Current residual risk is the present level accounting for operating, evidenced controls.
- Target residual risk is the expected level post-treatment plan completion.

The dashboard must display all three values separately. If an action sits in "in progress," never lower current residual risk merely because plans target lower levels.

## 8. Building KPI and KRI Sets

Every metric must have a definition, formula, unit, scope, source, owner, frequency, thresholds, and breach action. Unowned or inconsistently defined metrics should never drive governance decisions.

### 8.1. Risk Overview Metrics

| Metric | Illustrative Formula | Meaning |
|---|---|---|
| Total open risks | Count Risk IDs with open-group status. | Current risk portfolio size. |
| High/Critical risks | Count open risks rated high or critical per approved thresholds. | Concentration of priority risks. |
| Out-of-appetite risks | Count open risks with appetite status = outside tolerance. | Cases requiring escalation or decision. |
| Overdue risk reviews | Count risks with next review date prior to report date and un-updated. | Monitoring quality and stale assessment risk. |
| New risks in period | Count risks created within reporting period. | Portfolio movement. |
| Closed risks in period | Count risks with close date in period meeting closure criteria. | Treatment progress; check closure criteria. |

### 8.2. Treatment Action Metrics

| Metric | Illustrative Formula | Meaning |
|---|---|---|
| Action completion rate | Completed actions / total actions due or in period scope. | Execution progress. |
| Overdue actions | Count incomplete actions with due date prior to report date. | Items needing intervention. |
| Unowned actions | Count open actions lacking a valid assignee. | Accountability gaps. |
| Median remediation time | Median days from open date to verified completion date. | Remediation speed; analyze by severity. |
| Verified action rate | Completed actions with verified evidence / actions marked complete. | Closure quality. |

### 8.3. Control Metrics

| Metric | Illustrative Formula | Meaning |
|---|---|---|
| Control test coverage | Tested controls in period / controls due for testing in period. | Assurance coverage. |
| Control pass rate | Passed controls / validly tested controls. | Pass rate within tested scope. |
| Failed critical controls | Count critical controls with fail result. | Priority gaps. |
| Overdue evidence | Count controls due for evidence lacking valid records. | Proof deficiency risk. |

Never divide passing controls by total controls when many controls went untested and call it an effectiveness rate. Report test coverage and pass rate among tested controls separately.

### 8.4. KRI Metrics

KRIs track conditions signaling rising or falling risk. Examples:

| KRI | Measured Value | Illustrative Threshold | Action on Breach |
|---|---|---|---|
| Unreviewed privileged accounts | Accounts unconfirmed by owner | Above 5 accounts | Demand review, lock accounts lacking business need per process. |
| Overdue critical vulnerabilities | Vulnerabilities past remediation SLA | Above 0 | Escalate, assess exposure and compensating measures. |
| Backup failure rate | Failed jobs / total scheduled jobs | Above 2% in period | Investigate root cause and verify recovery capability. |
| Expiring exceptions | Exceptions expiring within 30 days | Above 3 | Require renewal, remediation, or termination decision ahead of expiry. |
| Critical suppliers lacking review | Suppliers overdue for review | Above 0 | Escalate to vendor owner and update review plan. |

Thresholds must align with appetite, historical data, business needs, and authorized decisions. Every KRI must specify polarity; for example, backup success rate is higher-is-better, whereas expiring exceptions is lower-is-better.

## 9. Initial Period Dataset Example

Minh Hai locks hypothetical data as of November 30. Portfolio overview:

| Metric | Assumed Value |
|---|---:|
| Open risks | 24 |
| High/Critical risks | 6 |
| Out-of-appetite risks | 3 |
| Tracked treatment actions | 40 |
| Completed actions | 31 |
| In-progress actions | 6 |
| Not-started actions | 3 |
| Overdue actions among 9 incomplete actions | 3 |
| Controls due for testing in period | 80 |
| Tested controls | 72 |
| Passing controls among tested | 61 |
| Breached KRIs | 2 of 10 |
| Exceptions expiring within next 30 days | 4 |
| Share of records with complete mandatory fields | 94% |

From these figures:

- Action completion rate = 31 / 40 = 77.5%.
- Control test coverage = 72 / 80 = 90%.
- Control pass rate among tested = 61 / 72 ≈ 84.7%.
- KRI breach rate = 2 / 10 = 20%.

The first three ratios carry different denominators and measure distinct facets. Do not sum or average them into an "overall compliance score" without an approved methodology.

### 9.1. Illustrative Risk Sample

| Risk ID | Summary Scenario | Likelihood | Impact | Score | Appetite Status | Owner |
|---|---|---:|---:|---:|---|---|
| R-01 | Customer data repository permissions broader than needed | 4 | 5 | 20 | Outside threshold | Cloud platform lead |
| R-02 | Privileged accounts not thoroughly reviewed | 4 | 4 | 16 | Outside threshold | IAM lead |
| R-03 | Critical service recovery not exercised | 3 | 5 | 15 | Outside threshold | Service owner |
| R-04 | Supplier incident notification contacts outdated | 3 | 3 | 9 | Conditionally within threshold | Vendor manager |
| R-05 | Data retention periods not automated | 3 | 4 | 12 | Needs monitoring | Data owner |
| R-06 | Single-supplier dependency for integration service | 2 | 4 | 8 | Within threshold | Product owner |

The table shows a subset of six risks. The overall dashboard holds 24 open risks; never infer that six sample rows represent the full portfolio.

## 10. Metric Calculation and Validation

### 10.1. Action Completion Rate

Completion rate must specify the period clearly. With 40 tracked actions and 31 confirmed complete:

31 / 40 × 100 = 77.5%

If the dashboard intends to measure only actions due within the period, filter by due date and state the denominator explicitly. Never shift denominators across months without disclosure.

### 10.2. Overdue Actions

An action is overdue when:

- Status is incomplete or unverified complete.
- Due date precedes the reporting cutoff date.
- No valid active extension decision exists.

Never mark an action complete simply because an assignee entered a completion date. Require closure criteria and evidence per control requirements.

### 10.3. Control Coverage and Effectiveness

Test coverage = tested controls / controls due for testing in period.

Pass rate = passed controls / validly tested controls.

Using the example:

- Coverage = 72 / 80 = 90%.
- Pass rate = 61 / 72 ≈ 84.7%.

The eight untested controls and eleven failing controls must be surfaced separately. Sample pass rates do not prove every organizational control is effective.

### 10.4. KRI Status

KRIs must be evaluated by threshold and polarity. For "overdue critical vulnerabilities," values above threshold are bad. For "backup success rate," values below threshold are bad. Never apply a single comparison direction to every KRI.

A KRI record requires:

- Current value and unit.
- Green, amber, red thresholds or corresponding alert rules.
- Polarity: higher-is-good or higher-is-bad.
- Measurement period and update timestamp.
- Owner, source, and data quality status.
- Triggered action upon breach.

## 11. Designing Dashboard Layout

The dashboard can be organized into four layers: executive overview, risk portfolio, treatment/control effectiveness, and data quality. This structure guides users from high-level questions down to actionable records.

### 11.1. Executive Overview Page

Top KPI cards should include:

- Total open risks.
- High/Critical risks.
- Out-of-appetite risks.
- Overdue actions.
- Breached KRIs.
- Expiring exceptions.

Directly below KPI cards, display:

- Risk trend by period.
- Risk distribution by severity.
- Top risks needing decisions.
- Actions or exceptions needing escalation.
- Data cutoff date and refresh status.

Avoid crowding the top page with too many cards. Retain only metrics leading to clear decisions or actions.

### 11.2. Risk Portfolio Page

Suggested content:

- Likelihood × impact matrix.
- List of top risks by severity and appetite status.
- Distribution by category, unit, service, and owner.
- Trends in new, escalating, decreasing, and closed risks.
- Filters by period, unit, owner, category, severity, and status.

Clicking a cell in the matrix should open the corresponding risk list. Colors must pair with text labels rather than relying solely on color distinction.

### 11.3. Treatment and Controls Page

Suggested content:

- Action completion rate and trend.
- List of overdue actions by owner.
- Critical controls failing or untested.
- Missing or overdue evidence.
- Risks carrying target residual risk without achievement evidence.

### 11.4. KRIs and Exceptions Page

Suggested content:

- Current KRI values vs thresholds.
- KRI trends over time.
- Breached KRIs and triggered actions.
- Expiring, expired, and pending-decision exceptions.
- Risk owners, approvers, and next review dates.

### 11.5. Data Quality Page

Suggested content:

- Share of records with complete mandatory fields.
- Count of records missing owners or assessment dates.
- Duplicate IDs or broken links.
- Late-updating data sources.
- Ingestion errors and latest refresh timestamp.

This page is vital. When data is incomplete or stale, the dashboard must flag warnings so users do not mistake figures for complete truth.

## 12. Filters and Drill-Down Capability

Filters should share consistent definitions across linked pages:

- Reporting period or cutoff date.
- Business unit.
- Risk owner.
- Risk category.
- Risk severity.
- Appetite status.
- Treatment status.
- Service or asset.
- Supplier.

Drill-down should support the chain:

1. From overview card to matching risk group.
2. From risk group to Risk ID list.
3. From Risk ID to scenario, assessment, owner, and history.
4. From risk to linked actions, controls, KRIs, exceptions, and incidents.
5. From record to original evidence per granted permissions.

Filters must apply consistently. For instance, selecting a business unit should align totals for risks, actions, KRIs, and exceptions—or explicitly note where a metric carries a different scope.

## 13. Wireframe Template for Overview Page

The diagram below depicts logical layout rather than a rigid UI design:

~~~text
+------------------------------------------------------------------+
| RISK GOVERNANCE DASHBOARD                         Period: Nov    |
| Data refreshed: 30/11 18:00 | Data quality: 94% | Scope: Prod    |
+---------------+---------------+---------------+------------------+
| Open risks    | High/Critical | Outside       | Overdue actions  |
| 24            | 6             | appetite: 3   | 3                |
+---------------+---------------+---------------+------------------+
| KRI breach: 2/10              | Exceptions due in 30 days: 4     |
+----------------------------------+-------------------------------+
| Risk trend by month              | Risk distribution             |
| [Line chart]                     | [Heat map / stacked bar]      |
+----------------------------------+-------------------------------+
| Top risks requiring attention                                    |
| Risk ID | Scenario | Owner | Current risk | Appetite | Due        |
+------------------------------------------------------------------+
| Treatment progress               | Control effectiveness         |
| [Progress chart]                 | [Coverage and pass rate]      |
+----------------------------------+-------------------------------+
| Decisions / escalations due                                      |
| Decision | Accountable | Required by | Status                    |
+------------------------------------------------------------------+
~~~

### 13.1. Presentation Rules

- Chart titles must state metric, unit, and period.
- Every KPI card must carry a definition or link to one.
- Figures require update timestamps.
- Threshold-breaching states need clear labels and actions.
- Top risk lists must indicate prioritization rationale.
- Avoid exposing individual names or sensitive details when viewers lack need.
- Never rely on color as the sole signal.

## 14. Step-by-Step Dashboard Construction

### Step 1: Gather Requirements

Interview leadership, risk owners, control owners, operations, compliance, and audit representatives. Record questions they must answer, decisions within their authority, usage cadence, and detail granularity.

Output: user list, governance questions, functional requirements, and security requirements.

### Step 2: Inventory Sources and Assess Quality

Catalog sources, fields, owners, frequencies, access methods, and limitations. Sample data to spot missing owners, duplicate IDs, non-standard statuses, and invalid dates.

Output: data inventory, data dictionary, and baseline data quality report.

### Step 3: Standardize Model and Definitions

Harmonize risk IDs, statuses, categories, likelihood/impact scales, appetite statuses, overdue action rules, and KPI/KRI calculations. Design relations to avoid row duplication.

Output: logical data model, data dictionary, and metric catalog.

### Step 4: Design UI and Navigation Flows

Sketch overview, risk, action/control, KRI/exception, and data quality pages. Define filters, drill-down paths, permissions, and evidence links.

Output: wireframes, user stories, and planned access matrix.

### Step 5: Build Data Pipelines

Ingest source data, normalize, validate, stamp update times, and log errors. Generate periodic snapshots to enable trend comparisons and reproduce past reports.

Output: ingestion pipeline, error logs, refresh schedule, and snapshots.

### Step 6: Build Metrics and Visuals

Compute KPIs/KRIs from normalized data. Validate every metric against sample records and independent calculations. Publish onto the official dashboard only after reconciliation.

Output: metric layer, charts, filters, and drill-down.

### Step 7: User Acceptance Testing

Have representative users run real tasks: spot out-of-appetite risks, find overdue actions, check breached KRIs, inspect evidence, and prepare decisions.

Output: UAT results, issues, and required fixes.

### Step 8: Approval and Operations

Data owners confirm sources; metric owners confirm definitions; managers approve permissions; leadership confirms governance fit. Post-launch, monitor quality and feedback.

Output: approval minutes, runbook, operating schedule, and support contacts.

## 15. Managing Data Quality

A polished dashboard still drives bad decisions if data is wrong, stale, or incomplete. Data quality must be designed in.

### 15.1. Quality Dimensions

| Dimension | Verification Question | Example Defect |
|---|---|---|
| Completeness | Are mandatory fields populated? | Risk lacks owner or review date. |
| Accuracy | Do values match sources and reality? | Score mismatches likelihood × impact per approved method. |
| Consistency | Do systems share identical definitions? | Two sources interpret "closed" status differently. |
| Validity | Do values sit within permitted domains? | Likelihood equals 7 on a 1–5 scale. |
| Uniqueness | Are duplicate records present? | Two distinct Risk IDs describe the same scenario without distinction. |
| Timeliness | Is data updated on schedule? | Current month's KRI still shows prior month's value. |
| Traceability | Are sources and change histories known? | Value edited without capturing editor and timestamp. |

### 15.2. Automated Validation Rules

Checks executable prior to publishing data include:

- Risk ID, Action ID, Control ID, and KRI ID non-null and unique.
- Likelihood and impact sit within permitted scales.
- Risk owners, action owners, and control owners exist in valid user directories.
- Completed actions carry completion dates and evidence if mandated by procedure.
- Closed risks carry close dates and closure rationales.
- Active exceptions carry approvers and expiry dates.
- KRI observations carry measurement periods, units, and source timestamps.
- Refresh dates do not exceed defined stale-data thresholds.
- Risk–Action–Control links point to existing records.

### 15.3. Displaying Missing or Stale Data

Never substitute 0 for missing data when 0 carries business meaning. For example, a missing KRI observation does not mean KRI equals 0; it may mean unmeasured or ingestion failure.

The dashboard must distinguish:

- No data.
- Period not yet due.
- Source delayed.
- Ingestion or validation failure.
- Not applicable to scope.

If critical data is overly stale, display a warning and restrict using the metric for decisions until verified.

## 16. Access Control and Dashboard Protection

The dashboard centralizes risks, weaknesses, incidents, and organizational dependencies. Viewing rights must be designed by role and job need.

### 16.1. Access Control Principles

- Users view only data needed for their duties.
- Risk owners can update records within assigned scope.
- Control owners can update control results and linked evidence.
- Leadership views aggregated data within delegated scope.
- Auditors hold read access to evidence per approved plans and scope.
- Dashboard administrators do not inherently hold authority to make risk decisions or alter business data.

### 16.2. Protecting Data and History

The dashboard should:

- Enforce organizational authentication and authorization.
- Log accesses, exports, configuration changes, and updates.
- Protect data in transit and at rest per internal standards.
- Restrict downloads containing sensitive details.
- Mask or aggregate personal data when identification is unnecessary.
- Retain snapshots and logs per retention schedules.
- Revoke access when employees change roles or leave.

If users can export reports, apply identical access rules to exported files. Downloading a summary table off the dashboard must not bypass security controls.

## 17. Testing the Dashboard

Testing must verify calculations, data, permissions, and usability—not merely whether the dashboard loads or charts render.

### 17.1. Metric Calculation Testing

| Test ID | Scenario | Expected Result |
|---|---|---|
| T-01 | Risk has likelihood 4, impact 5. | Score = 20 per illustrative rule. |
| T-02 | Incomplete action has due date before report date. | Action counted as overdue. |
| T-03 | Action completed with valid evidence. | Excluded from overdue; counted complete per definition. |
| T-04 | Control untested during period. | Not counted pass or fail; shown as untested. |
| T-05 | KRI has "lower is better" polarity and breaches upper threshold. | Alert status correctly reflects polarity. |
| T-06 | Exception expired prior to report date. | Shown as expired unless valid renewal exists. |
| T-07 | Risk lacks owner. | Record surfaces in data quality alerts. |
| T-08 | KRI source fails to update on time. | Shows stale data or unavailable status. |

### 17.2. Reconciliation Testing

Pick a reporting period and reconcile:

1. Total Risk IDs on dashboard against the risk register using identical filters.
2. Total actions against the treatment plan, verifying no row duplication from one-to-many joins.
3. Tested control counts against assurance reports.
4. KRI values against measurement sources and formulas.
5. Expiring exceptions against the exception register.
6. Refresh date against source update timestamps.

Every variance needs an explanation, such as differing cutoff times, scope differences, or rule-based exclusions. Never alter source figures merely to force dashboard reconciliation.

### 17.3. Access Control Testing

- Users outside a unit cannot view restricted data of that unit.
- Risk owners can update only assigned risks.
- Control owners cannot self-approve exceptions exceeding authority.
- Read-only users cannot edit data.
- Exports contain no data outside permitted scope.
- Revoked users lose access completely.

### 17.4. Usability Testing

Ask users to perform tasks:

- Identify three out-of-appetite risks.
- Locate overdue actions by owner.
- Identify KRIs requiring escalation.
- View exceptions expiring within 30 days.
- Drill down to a control's evidence.
- Identify which data is un-updated.

Measure time, interaction errors, unanswered user questions, and areas needing improvement. A dashboard rich in data that fails to guide users to needed actions misses its purpose.

## 18. Dashboard Operations and Update Procedures

Post-launch, processes are needed to sustain dashboard trustworthiness.

### 18.1. Illustrative Operating Cadence

| Frequency | Activity | Accountable Role |
|---|---|---|
| Daily | Check ingestion errors and critical source outage alerts. | Data/dashboard operator |
| Weekly | Review overdue actions, breached KRIs, and nearing exception expiries. | Risk coordinator |
| Monthly | Lock snapshot, reconcile metrics, and publish governance report. | Compliance/risk lead |
| Quarterly | Review definitions, owners, thresholds, and user needs. | Risk committee and metric owners |
| Event-driven | Update on critical incidents, system changes, or appetite updates. | Relevant owners |

### 18.2. Report Cutoff Procedure

1. Announce data cutoff date and time.
2. Confirm sources updated or log delayed sources.
3. Run quality checks and resolve errors.
4. Metric owners confirm critical values.
5. Generate snapshot stamped with reporting date and source timestamps.
6. Review top risks, KRI breaches, overdue actions, and expiring exceptions.
7. Approve report per authority.
8. Distribute to intended recipients and archive version.
9. Track decisions and actions arising from the report.

### 18.3. Handling Data Errors

When a source fails to update or figures look anomalous:

- Flag data and identify affected scope.
- Notify source owner and dashboard operator.
- Never plug in fabricated values to make charts look complete.
- If urgent reporting is required, clearly state data limitations and affected periods.
- Restore from valid sources or snapshots per procedure.
- Log error, root cause, fix, and post-remediation confirmation.

## 19. Phased Implementation Plan

A governance dashboard does not need every feature in release one. Minh Hai phases rollout across three stages.

| Phase | Scope | Deliverable |
|---|---|---|
| MVP | Risk register, appetite status, overdue actions, basic KRIs, snapshots, and overview page. | First dashboard with reconciled figures and viewing rights. |
| Expansion | Control effectiveness, exceptions, incident links, drill-down, and data quality page. | Dashboard supporting deep governance and assurance. |
| Optimization | Source automation, long-term trends, alerting, unit analytics, and workflow integration. | Reduced manual effort; stronger detection and tracking. |

Each phase requires acceptance criteria. Never onboard new data sources before defining owners, definitions, and quality checks.

### 19.1. MVP Acceptance Criteria

- All critical metrics have definitions, sources, and owners.
- Total risks and actions reconcile with sources within explained variances.
- Zero duplicate records from relational joins.
- Out-of-appetite risks and overdue actions render accurately.
- Missing or stale data is flagged.
- Viewing and export permissions tested.
- Representative users complete core tasks.
- Runbook, support contacts, and update schedule exist.

## 20. Common Dashboard Design Mistakes

**Too many charts, no decisions.** Users see numbers yet do not know what to act on. Pair every critical metric with thresholds and actions.

**One composite score for all risks.** Ordinal scores are not currency. Summing or averaging scores masks single very-high-impact risks.

**Merging inherent and residual risk.** Readers cannot tell whether controls reduced risk. Display each state clearly.

**Calculating ratios over unstable denominators.** Rates shift due to scope or period changes rather than better controls. Always state denominators and filters.

**Treating missing data as zero.** Missing KRI observations do not mean zero risk. Maintain distinct states for missing, stale, and not applicable.

**Double-counting from table joins.** One risk with multiple actions and controls inflates risk counts. Use relational models and distinct ID counts.

**Lacking data owners.** When numbers are wrong, nobody fixes them. Every source and metric needs an owner.

**Uncontrolled data exports.** Users download files beyond permissions or share externally. Apply permissions and classification to exports too.

**Skipping snapshots.** When metrics change, prior period reports cannot be reproduced. Save cutoffs and versions.

**Skipping user task testing.** Dashboards may work technically yet fail real workflows. Test with representative users.

## 21. Required Capstone Deliverables

Learners completing the exercise prepare the following package:

| Code | Deliverable | Minimum Content |
|---|---|---|
| D-01 | Dashboard requirements | User groups, questions, decisions, scope, and security requirements. |
| D-02 | Data inventory | Sources, fields, owners, frequencies, timestamps, and limitations. |
| D-03 | Data dictionary | Field definitions, data types, valid values, and relationships. |
| D-04 | Metric catalog | KPIs/KRIs, formulas, denominators, thresholds, owners, and actions. |
| D-05 | Data model | Entities, keys, relationships, and anti-duplication rules. |
| D-06 | Wireframes | Overview, risks, treatment/controls, KRIs/exceptions, and data quality pages. |
| D-07 | Dashboard prototype | Charts, filters, drill-down, and data status indicators. |
| D-08 | Test evidence | Calculation, reconciliation, access, and usability test results. |
| D-09 | Operating runbook | Refresh schedule, data cutoffs, error handling, and support contacts. |
| D-10 | Management note | Summary of findings, limitations, trends, and needed decisions. |

If no BI tool is available, submit wireframes and sample spreadsheets with explicit formulas. Still describe how access control, refreshes, and drill-down work in production.

## 22. Capstone Grading Rubric

| Criterion | Weight | Passing Standard |
|---|---:|---|
| Understanding users and decisions | 10% | Dashboard reflects each group's needs and supported actions. |
| Scope and data sources | 10% | Sources, owners, timestamps, and limitations defined. |
| Data model | 15% | Accurate keys and relations; zero record duplication. |
| KPI/KRI definitions | 15% | Clear formulas, denominators, thresholds, polarity, and owners. |
| Dashboard design | 15% | Intuitive layout with filters, drill-down, and clear prioritization. |
| Quality and traceability | 10% | Includes data checks, snapshots, lineage, and error handling. |
| Permissions and protection | 10% | Appropriate roles, logging, and export protection. |
| Testing and operations | 10% | Includes test cases, reconciliation, runbook, and update cadence. |
| Presenting decisions | 5% | Governance note states impacts and concrete decisions. |
| **Total** | **100%** | |

Suggested evaluation tiers:

- 90–100%: board-ready with only minor polish needed.
- 75–89%: meets most requirements, with some gaps needing remediation.
- 60–74%: basic model present yet needs improvements in data, metrics, or testing.
- Below 60%: foundational components require rework before acceptance.

Graders must cite evidence for scores. Do not award high marks purely for visual polish if formulas or data lack trustworthiness.

## 23. Extension Exercises

After completing the MVP, work through these extensions:

1. Add a supplier risk page linked to contracts, review cycles, and incidents.
2. Add privacy metrics, such as overdue data subject requests or unowned processing activities.
3. Design an alert when a KRI breaches thresholds across two consecutive periods.
4. Add change history for likelihood, impact, and appetite status.
5. Design a dedicated audit view displaying evidence and verification history.
6. Simulate a KRI source stopping updates and describe how the dashboard warns users.
7. Build a rule flagging closed risks whose linked actions or exceptions remain open.
8. Compare unit reports while guaranteeing identical metric definitions and data periods.

## 24. Discussion and Self-Assessment Questions

1. Why must a dashboard start from user decisions rather than charts?
2. If one Risk has five Actions and three Controls, what must the data model do to avoid counting the Risk eight times?
3. Why must current residual risk not drop immediately when an action moves to "in progress"?
4. What does an 84.7% control pass rate mean when test coverage is only 90%?
5. Should a KRI with zero observations in a period show 0 or missing data status? Why?
6. How do readers know figures are stale and unfit for decision-making?
7. Why do board dashboards and technical team dashboards require different granularity?
8. Which fields are needed to trace an aggregate number back to Risk ID and evidence?
9. When should snapshots be saved, and why keep both reporting date and source timestamp?
10. If the dashboard shows actions complete yet controls still fail, what must be checked?

## 25. Conclusion

A risk governance dashboard holds value when data reflects true posture, metrics carry consistent definitions, users see issues within their accountability, and decisions remain traceable. Building one combines data governance, risk assessment methodology, control design, access control, testing, and operations.

This capstone walked through the workflow from defining users, data sources, and relational models to KPIs/KRIs, layouts, drill-down, data quality, security, testing, and runbooks. When deploying inside an organization, start with a sensible scope, confirm figures with owners, publish limitations, and scale based on proven needs. The dashboard then becomes an instrument of decision-making and accountability across the information security risk governance program.
