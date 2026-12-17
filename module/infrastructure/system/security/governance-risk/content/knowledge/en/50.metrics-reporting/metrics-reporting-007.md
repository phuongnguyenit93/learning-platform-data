# Metric data quality

In risk governance, a single metric can sway decisions on prioritizing vulnerability remediation, accepting residual risk, allocating budget, or reporting to leadership. When input data is missing, wrong, stale, or inconsistent, calculated results can appear exact while misrepresenting reality. For example, a dashboard showing zero overdue critical vulnerabilities might stem from a server group failing to send scan data; a high control compliance rate might result from dropping unassessed controls from the denominator.

**Metric data quality** is the degree to which data used to calculate, interpret, and report a metric satisfies defined requirements for completeness, accuracy, validity, consistency, uniqueness, timeliness, integrity, and traceability. Quality must be evaluated end-to-end from source systems, collection, and transformation through calculation formulas, dashboards, and reports.

In GRC, metrics may be KPIs measuring performance, KRIs tracking risk exposure, or KCIs reflecting control operation. Data quality determines whether these metrics are trustworthy enough to inform decisions. Organizations must therefore define quality criteria, assign data and metric ownership, implement automated and manual checks, disclose limitations, and manage deviations systematically.

Data quality does not mean every field must be populated or every metric updated in real time. Fit-for-purpose data meets the measurement goal, scope, precision, and timing required. A monthly report can accept monthly data updates provided cutoff dates are disclosed; the same data cannot drive an alert requiring response within minutes.

## Learning Objectives

After this lesson, learners can:

- Explain why data quality determines the reliability of KPIs, KRIs, and KCIs.
- Distinguish data quality dimensions and select appropriate criteria for each metric.
- Identify data sources, owners, scope, and transformation flows for metrics.
- Design quality check rules at source, during processing, and prior to reporting.
- Perform reconciliations, denominator checks, and handling of missing, duplicate, and late data.
- Distinguish zero values, missing data, invalid data, and not applicable cases.
- Establish quality statuses, acceptance thresholds, and deviation handling processes.
- Manage changes to definitions, formulas, sources, and metric versions.
- Assess the impact of data errors on risks and governance decisions.
- Build evidence, quality metrics, and improvement plans.

## 1. What Is Metric Data Quality?

A metric is a measurement generated from data using a definition and calculation method. A GRC metric often combines records from multiple systems. For example, the on-time privileged account review rate may draw on IAM, the asset inventory, HR records, campaign schedules, and approval workflows.

Metric data quality is the ability of data to satisfy its intended use. It goes beyond syntax correctness. A record with a valid date format belonging to the wrong reporting period is still poor-quality data for a monthly metric. An asset list with every column filled yet omitting an entire business unit's servers is still incomplete.

### 1.1. Why Data Quality Matters

- **Prevent bad decisions:** leadership must not accept risk or cut resources based on flawed numbers.
- **Uncover blind spots:** missing data can signal unmonitored assets, systems, or controls.
- **Ensure comparability:** cross-period figures are meaningful only when definitions and scope remain equivalent.
- **Support audits:** results must trace back to sources, calculations, and validators.
- **Strengthen accountability:** owners know which data they must maintain and fix.
- **Reduce false alerts:** duplicate or bad records trigger unnecessary alerts.
- **Measure true control effectiveness:** unreliable data can make controls look better or worse than reality.

### 1.2. Data Quality Versus Metric Quality

These concepts are related but distinct:

| Concept | Focus | Example Issue |
|---|---|---|
| Data quality | Do input and intermediate data meet criteria? | Missing asset records, wrong dates, duplicate records |
| Metric quality | Are the definition, formula, scope, and interpretation suitable? | Mismatched denominator, unjustified thresholds |
| Reporting quality | Are results presented for the right period, with clear limits, to the right audience? | Dashboard displaying stale data as current |

A metric may be computed accurately from input data yet still lack meaning if its definition is flawed. Conversely, a strong definition cannot salvage a metric when source data is missing or wrong. Control all three layers.

### 1.3. Fit-for-Purpose Quality

No universal quality threshold fits all data. Acceptable levels depend on:

- Materiality of the risk or decision.
- Required refresh velocity.
- Needed precision.
- Asset or unit scope.
- Legal, contractual, and policy obligations.
- Verifiability and collection cost.

For instance, quarterly trend summaries can rely on periodically reconciled data. Anomalous privileged access alerts demand faster updates and higher source coverage.

## 2. Data Quality Dimensions

To evaluate systematically, distinguish quality dimensions. A source may score well on one dimension while failing another.

### 2.1. Completeness

Completeness reflects whether all required data is present within the measurement scope.

Examples:

- Does the asset inventory include all production servers?
- Does the account list cover service accounts and vendor accounts?
- Are control test results present for all in-scope units?
- Does every remediation action carry an ID, owner, and due date?

You can measure the rate of records containing required fields:

[
\text{Completeness} =
\frac{\text{Records meeting required field criteria}}
{\text{Total in-scope records}}
\times 100\%
\]

This ratio measures field presence only, not whether values are accurate. Check total dataset coverage too, not merely extracted records.

### 2.2. Accuracy

Accuracy reflects whether data matches real-world states or events.

Examples:

- Is the owner listed in CMDB still responsible for the asset?
- Does a remediated vulnerability status match verification results?
- Does the incident closure date reflect when closure criteria were actually met?
- Does severity align with the approved classification methodology?

Accuracy often requires reconciling against authoritative sources, sample checks, direct observation, or owner confirmation. Valid formatting does not guarantee accuracy.

### 2.3. Validity

Validity checks whether data conforms to defined value domains, formats, types, and business rules.

Examples:

- Finding status accepts only specified enum values.
- Expiration date must follow grant date.
- Percentages must fall between 0% and 100%.
- Risk severity must belong to the approved scale.
- Unit codes must exist in the active organizational directory.

### 2.4. Consistency

Consistency reflects whether data avoids contradictions across fields, systems, or reporting periods.

Examples:

- One risk ID cannot hold two primary owners simultaneously if the data model permits only one.
- A Closed incident must have a closure date and satisfied closure criteria.
- Group subtotals must sum to scope totals when groups are mutually exclusive.
- An asset should not carry two conflicting classification levels across CMDB and data reports without precedence rules.

Consistency does not require identical structures across every system. When systems use different models, define mapping rules and authoritative sources.

### 2.5. Uniqueness

Uniqueness verifies whether an entity is unintentionally recorded multiple times.

Examples:

- One vulnerability finding ingested twice from two sources.
- One vendor listed under multiple display names for the same legal entity.
- One asset assigned two IDs after system migration.
- One action duplicated after a failed sync.

Not all similar records are duplicates. Two incidents of the same type on the same day may still be two distinct events. Define business keys or deduplication rules before dropping records.

### 2.6. Timeliness and Freshness

Timeliness reflects whether data is available when needed. Freshness reflects whether data was updated within defined age limits.

Examples:

- KRI data updates weekly, yet reports publish before the weekly sync completes.
- Stale HR rosters keep terminated staff appearing as active accounts.
- Vulnerability reports rely on weeks-old scans while systems change continuously.

Data age can be measured:

[
\text{Data age} = \text{Current timestamp} - \text{Source data update timestamp}
\]

Age limits must match purpose. Do not rely solely on file upload timestamps; verify when the source data was actually recorded.

### 2.7. Integrity

Integrity reflects whether data is protected against unauthorized modification, deletion, or replacement. Apply access controls, segregation of duties, change logs, backups, and verification mechanisms where appropriate.

For approved GRC reports, retain versions and change histories. If figures change post-release without an audit trail, users cannot verify which report grounded a decision.

### 2.8. Traceability

Traceability allows navigating from metric outputs back to formulas, intermediate data, source records, timestamps, and accountable owners.

For example, when a dashboard reports 18 overdue critical vulnerabilities, viewers need to know:

- Which 18 records were counted?
- Which assets and owners correspond to them?
- Which source supplied severity?
- Which rule set due dates?
- Which records were excluded and why?
- Who verified the data and when?

### 2.9. Relevance

Data can be accurate yet unsuitable for the measurement objective. For instance, total phishing emails sent organization-wide does not directly indicate how many employees clicked links; using sent email counts as a proxy for awareness invites misinterpretation.

Relevance requires metrics and data to accurately represent the measured concept, scope, and supported decision.

### 2.10. Summary Table

| Dimension | Core Question | Example Defect |
|---|---|---|
| Completeness | Are records or required fields missing? | Entire asset group omitted |
| Accuracy | Do values match reality? | Listed owner changed roles |
| Validity | Do values obey rules? | Closure date precedes open date |
| Consistency | Do sources or fields conflict? | Conflicting statuses across two systems |
| Uniqueness | Are records duplicated? | Single finding counted twice |
| Timeliness/Freshness | Is data current and on time? | Outdated scan results |
| Integrity | Is data protected? | Report altered without logging |
| Traceability | Can it trace to source and calculation? | Unknown query generated the figure |
| Relevance | Does data measure the right thing? | Counting sent emails instead of click behavior |

## 3. Data Quality Across the Metric Lifecycle

Quality must be controlled at every stage of the data pipeline. Checking only after a dashboard is rendered makes source and transformation errors hard to diagnose.

### 3.1. Data Lifecycle

<CodeBlock language="mermaid" editable>
flowchart LR
    A["Data Sources"] --> B["Collection / Ingestion"]
    B --> C["Input Validation"]
    C --> D["Normalization and Transformation"]
    D --> E["Metric Rule Validation"]
    E --> F["Calculation"]
    F --> G["Reconciliation and Confirmation"]
    G --> H["Dashboard / Report"]
    H --> I["Decisions and Actions"]
    C --> J["Data quality issue"]
    E --> J
    G --> J
    J --> K["Controlled Remediation and Re-run"]
    K --> D
</CodeBlock>

### 3.2. Controls at the Source

Source systems should generate records with proper IDs, timestamps, statuses, and owners. For example, an action management system should enforce unique action IDs, owners, due dates, and valid statuses.

Source controls are effective because they prevent defects at creation. However, GRC teams do not directly control every source; in such cases, establish data agreements, input checks, and explicit limitation notes.

### 3.3. Controls During Ingestion

Ingestion checks should verify:

- Source connectivity and access permissions.
- Data period and extraction timestamp.
- Record counts received.
- Schema and data types.
- Duplicate records or missing keys.
- Pagination errors, API rate limits, or timeouts.
- Sync job completion status.

Partially failed ingestion must never be marked fully successful. Record which sources succeeded, which failed, and the impact on metrics.

### 3.4. Controls During Transformation

Transformations—status mapping, name normalization, deduplication, and multi-table joins—can alter data meaning. Govern:

- Mapping rules.
- Join keys.
- Filtering conditions.
- Exclusion rules.
- Null/blank handling.
- Late-arriving records.
- Time zones and period boundaries.
- Code or query versions.

### 3.5. Controls Prior to Reporting

Before publishing metrics:

- Check data quality and acceptance thresholds.
- Reconcile against sources or independent reports.
- Inspect unusual fluctuations.
- Confirm scope and cutoff timestamps.
- Confirm formula and version.
- Annotate limitations and data status.
- Review and approve under proper authority.

### 3.6. Controls After Reporting

If defects surface after release: identify affected reports, metrics, periods, and decisions; assess severity; issue a versioned correction; notify relevant recipients; archive prior reports with change evidence; and fix the root cause.

## 4. Identifying Data Sources and Ownership

GRC metrics routinely blend multiple sources. Without designated authoritative sources and owners, teams debate numbers without knowing who holds authority to validate them.

### 4.1. Common Data Sources

| Data Domain | Example Sources | Potential Metrics |
|---|---|---|
| Assets | CMDB, asset inventory, cloud inventory | Percentage of assets with owners, scan coverage |
| Identities | IAM/IGA, user directories, HRIS | Reviewed permission rate, residual accounts |
| Vulnerabilities | Vulnerability scanners, patch management | Overdue vulnerabilities, remediation time |
| Controls | Control repository, test records | Controls tested and passed rate |
| Incidents | Incident management, SIEM, SOC | Incident counts, detection and response times |
| Actions | GRC workflow, ticketing | Overdue actions, backlog age |
| Vendors | Vendor management, procurement | Overdue assessments, open findings |
| Compliance | Compliance repository, evidence store | Requirements missing evidence, due obligations |
| Recovery | Backup, DR tests, BCP records | Restore test rates, RTO/RPO achievement |

### 4.2. System of Record

For each entity, designate the authoritative System of Record. For instance, HRIS is authoritative for employment status; IAM for effective entitlements; incident management for incident status.

When two systems conflict, establish resolution rules:

- Which source is authoritative for that specific field?
- Which effective timestamp takes precedence?
- Is manual confirmation needed?
- Where are conflicts logged and tracked?

Never pick a source merely because it is easier to access or faster to query.

### 4.3. Data Owner and Metric Owner

These two roles carry distinct responsibilities:

- **Data owner/source owner:** accountable for data meaning, rules, and quality within their managed domain.
- **Metric owner:** accountable for the metric's purpose, definition, formula, interpretation, and lifecycle.
- **Data steward:** maintains metadata, data standards, and quality remediation.
- **Data engineer/analyst:** implements ingestion, transformation, calculation, and technical checks.
- **Risk owner:** accountable for the monitored risk and acting on signals.

A metric may draw from multiple data owners, yet only one metric owner holds overall responsibility for how the metric is used.

### 4.4. Data Contracts

A data contract is an agreement specifying structure, semantics, quality, frequency, and responsibilities between a data source and consumers. A data contract may specify:

- Dataset name and schema version.
- Required fields and data types.
- Business meaning of each field.
- Identifying keys and uniqueness rules.
- Update cadence and delivery schedule.
- Minimum completeness levels.
- Change notification procedures.
- Handling of malformed or delayed data.
- Contacts and data SLAs.

Data contracts are especially valuable when metrics rely on APIs, vendors, or systems run by external teams.

## 5. Metric Definitions and Quality Criteria

Quality cannot be verified without knowing what the metric measures and what qualifies as valid data.

### 5.1. Metric Definition

A metric definition must contain:

- Metric ID and name.
- Type: KPI, KRI, KCI, or other type.
- Purpose and supported decisions.
- Related risks or controls.
- Unit and formula.
- Numerator, denominator, and scope.
- Inclusion and exclusion rules.
- Data sources and cutoff date.
- Frequency and acceptable latency.
- Data and metric owners.
- Thresholds and actions.
- Limitations, assumptions, and version.

### 5.2. Quality Rules

For each metric, define testable quality rules. Example for “Percentage of privileged accounts reviewed on time”:

| Dimension | Illustrative Rule |
|---|---|
| Completeness | 100% of in-scope accounts have identity ID, account type, and status |
| Accuracy | Account status reconciled with IAM at cutoff date |
| Validity | Review date is not earlier than account creation date |
| Consistency | HRIS user status maps per approved mapping rules |
| Uniqueness | Each identity ID is counted once within scope |
| Freshness | Entitlement snapshot is no older than 24 hours at cutoff |
| Traceability | Every result traces back to IAM records and review history |

These rules are examples. Organizations set acceptance levels based on risk severity, source capability, and usage frequency.

### 5.3. Separating Mandatory and Warning Rules

Not all data defects carry equal weight:

- **Hard validation:** violations rendering data unsafe to use, such as missing IDs or wrong data types.
- **Soft validation:** data usable conditionally with warnings, such as blank optional descriptions.
- **Business exception:** technically valid data covered by an approved business exception.

Rules must specify when records are rejected, routed to quarantine, flagged for verification, or accepted conditionally.

## 6. Input Data Validation

Input checks catch issues before data is joined and aggregated.

### 6.1. Schema Validation

Schema validation checks:

- Field names and data types.
- Required fields.
- Lengths and formats.
- Allowed enum values.
- Nested structures.
- Schema version.

For example, an action record might require:

```json
{
  "action_id": "ACT-2026-0042",
  "owner_id": "EMP-0187",
  "status": "IN_PROGRESS",
  "due_date": "2026-12-20",
  "source_system": "GRC_WORKFLOW"
}
```

This is illustrative data. Schema validation checks structure and types, yet you must still verify whether the owner exists, the due date makes sense, and the status fits the action lifecycle.

### 6.2. Domain and Value Checks

Examples:

- Severity: Low, Medium, High, Critical per approved dictionary.
- Status: Open, In Progress, Blocked, Implemented, Verified, Closed.
- Percentage: between 0 and 100%.
- Dates: uniform format and time zone.
- Unit code: exists in the active organizational catalog.

### 6.3. Key and Referential Integrity Checks

Verify primary keys are non-null and unique; foreign keys must point to existing records. For instance, a finding must reference a valid risk ID or audit ID if required by the data model.

### 6.4. Volume and Scope Checks

Compare:

- Source record counts versus ingested record counts.
- Asset counts by environment.
- Account counts by identity type.
- Findings by status.
- Newest and oldest record timestamps.

When sources paginate or enforce API limits, verify all pages were read. A 200 OK API call does not prove complete extraction.

### 6.5. Data Quarantine

Records failing critical checks should be routed to quarantine for investigation. Retain:

- Record or reference ID.
- Violated rule.
- Source and receipt timestamp.
- Error details.
- Assigned handler.
- Resolution decision: fix, discard, or accept exception.

Never silently drop defective records from metrics, as doing so shrinks denominators and inflates performance artificially.

## 7. Validation During Transformation and Calculation

Data is usually normalized, joined, and aggregated before producing metrics. This phase risks losing records or altering meaning.

### 7.1. Join Validation

When joining asset lists with vulnerability scan results, check:

- Are join keys unique on each side?
- Are there assets with no matching scan results?
- Are there scan results that cannot map to an asset?
- Does the join duplicate rows?
- Are matching asset IDs and validity intervals aligned?

For instance, if one asset has multiple scans in a period, a join may generate multiple rows for the same asset. If the metric counts affected assets, specify grouping rules and avoid counting each scan row as a separate asset.

### 7.2. Filter Validation

Every filter must be explicitly documented:

- Included statuses.
- Excluded statuses.
- Environments and asset types.
- Time windows.
- Risk severity tiers.
- Rules for closed or canceled records.

Filters must not change arbitrarily across periods. When changed, version them and assess comparability.

### 7.3. Aggregation Validation

Verify arithmetic and business invariants:

- Do group subtotals match the scope total?
- Do ratios stay within valid bounds?
- Is the denominator greater than or equal to the numerator where required?
- Do action counts by status match open plus closed counts?
- Are pre- and post-deduplication counts reconcilable?

### 7.4. Reporting Period Rules

Metrics must define:

- Calendar period versus operational cycle.
- Time zone used.
- Data cutoff timestamp.
- Handling of events near period boundaries.
- Handling of late-arriving records.
- Whether snapshot-at-cutoff or current state is used.

For example, an action due at month-end is updated as completed on the first day of the next month. If the report measures state at cutoff, preserve the snapshot and do not overwrite history with current state.

### 7.5. Handling Late-Arriving Data

Late-arriving data arrives after period cutoff yet reflects events occurring in the prior period. Organizations must establish:

- Whether prior periods are reopened.
- Whether a new report version is issued or adjustments appear in the current period.
- Cutoff windows accepting late data.
- Who approves restatements.
- How pre- and post-adjustment history is retained.

Never silently alter prior-period figures without an audit trail.

## 8. Handling Missing Data, Zeroes, and Not Applicable Cases

Confusing these states is a common source of distorted metrics. Each carries distinct meaning and must be stored separately.

### 8.1. Zero

Zero means data was measured completely across scope and the actual result is zero.

Example: the scanner scanned all 200 in-scope servers and detected zero Critical vulnerabilities under defined criteria. The result can be reported as 0, provided scan coverage is confirmed.

### 8.2. Missing Data

Missing means no value exists or collection failed. For example, a unit has not submitted its asset list or a source API failed. Never replace missing with 0, because actual status is unknown.

### 8.3. Invalid Data

Invalid means data exists but violates rules—such as an incident closure date preceding its open date, or an out-of-catalog severity.

### 8.4. Not Applicable

Not applicable means a metric or field does not apply to a record under defined, justified criteria. For example, a physical access control may be N/A for a pure SaaS service if responsibility boundaries and criteria support that conclusion.

Never use “not applicable” to exclude records that are hard to measure or lack evidence.

### 8.5. Pending Validation

This is a temporary state while data undergoes checking. Assign an owner and verification deadline. Do not treat pending records as compliant.

### 8.6. Comparison Table

| Status | Meaning | Display Format |
|---|---|---|
| 0 | Measured; actual result is zero | Display 0 |
| Missing | No data available | Unknown/Missing |
| Invalid | Data present but fails rules | Invalid/Quarantined |
| N/A | Justified not applicable | N/A with reason |
| Pending | Under verification | Pending validation |
| Stale | Data past age threshold | Stale with last update time |

Dashboards must never display missing, invalid, or stale states in Green. Readers must know when results lack sufficient reliability for conclusions.

## 9. Data Reconciliation

Reconciliation compares datasets—or metric outputs against authoritative sources—to uncover missing, extra, duplicate, or skewed records.

### 9.1. Count Reconciliation

For example, privileged account counts on a dashboard must reconcile against an IAM snapshot at the same timestamp, account types, and scope. If the two counts diverge, check:

- Differing filters.
- Omitted service accounts.
- Duplicate records.
- Differing extraction timestamps.
- Uncounted inherited permissions.
- Sync or pagination errors.

### 9.2. Cross-System Reconciliation

Examples:

| System A | System B | Reconciliation Question |
|---|---|---|
| HRIS | IAM | Do terminated staff still hold active accounts? |
| CMDB | Vulnerability scanner | Which critical assets lack scan results? |
| GRC workflow | Audit finding register | Do actions and findings match statuses? |
| Vendor register | Procurement | Do contracted vendors lack risk profiles? |
| Backup platform | BCP/DR register | Which critical services lack restore test evidence? |

### 9.3. Control Totals Reconciliation

Store total record counts, value sums, or dataset hashes at extraction time to verify transit and processing integrity. Control totals do not prove content accuracy, yet they catch dropped or altered data across pipeline steps.

### 9.4. Resolving Discrepancies

Every discrepancy requires:

- Reconciliation ID.
- Sources and timestamps for both sides.
- Expected versus actual values.
- Root-cause classification.
- Metric impact.
- Owner and deadline.
- Adjustment outcome and evidence.

Never force two systems to match by editing one side blindly before determining which holds authority.

## 10. Measuring and Scoring Data Quality

Quality metrics track data health. Composite scores aid comparison, yet individual dimensions must remain visible so severe flaws are not hidden.

### 10.1. Rule Pass Rates

Example validity rate:

[
\text{Validity rate} =
\frac{\text{Records passing validity rules}}
{\text{Total records checked}}
\times 100\%
\]

Completeness can be measured across required fields; uniqueness by distinct keys versus total records. Each measure must state whether the evaluated unit is record, field, or dataset.

### 10.2. Defect Rates by Dimension

Report:

- Rate of records missing required fields.
- Duplicate record rate.
- Invalid value rate.
- Stale data rate.
- Unreconciled record rate.
- Untraceable record rate.

Do not sum these rates directly, as one record can violate multiple dimensions.

### 10.3. Composite Quality Score

If a composite score is needed, apply weights:

[
\text{DQ score} =
\sum_{i=1}^{n}(w_i \times s_i)
\]

Where (s_i) is a normalized score for one quality dimension and (w_i) is its weight, summing to 1.

Illustrative example:

| Dimension | Score | Weight |
|---|---:|---:|
| Completeness | 95 | 0.25 |
| Accuracy | 90 | 0.25 |
| Validity | 98 | 0.15 |
| Consistency | 92 | 0.15 |
| Freshness | 80 | 0.10 |
| Traceability | 96 | 0.10 |

A composite score never overrides mandatory criteria. If a critical source's completeness drops to 0 due to an outage, high scores elsewhere cannot declare the metric trustworthy.

### 10.4. Choosing Weights

Weights must reflect metric purpose and receive approval. For early-warning KRIs, freshness may carry higher weight. For audit reports, traceability and integrity take precedence. Never tune weights merely to boost composite scores.

### 10.5. Quality Thresholds

Use status tiers:

- **Trusted / Passed:** all critical criteria meet thresholds.
- **Conditional:** minor deviations documented and assessed as not altering key conclusions.
- **Pending Verification:** partial data missing or under reconciliation.
- **Failed / Unreliable:** mandatory criteria breached or insufficient basis to use the metric.

Thresholds must align with risk. A 98% completeness rate may suffice for summary reporting, yet fail if the missing 2% represents the most critical systems.

## 11. Data Lineage and Metric Reproducibility

Data lineage maps data flow from origin to output. It aids debugging, explaining figures, and reproducing reports when needed.

### 11.1. Lineage Layers

1. **Source lineage:** originating systems and tables.
2. **Field lineage:** fields consumed and mappings applied.
3. **Transformation lineage:** filters, normalizations, joins, and computations applied.
4. **Metric lineage:** metric formula and version.
5. **Report lineage:** dashboards or reports displaying results.
6. **Decision lineage:** decisions or actions taken from reports.

### 11.2. Lineage Example for Overdue Vulnerability KRI

    Vulnerability scanner
      -> Asset ID + Finding ID + Severity + First seen
      -> CMDB mapping (criticality, owner, environment)
      -> Remediation system (due date, status, exception)
      -> Filter: production + critical assets + overdue + not verified
      -> Deduplicate by Finding ID and affected asset
      -> KRI calculation
      -> Risk dashboard
      -> Remediation action / escalation

### 11.3. Snapshots and Reproducibility

To reproduce a published report, retain:

- Input data snapshots or immutable references.
- Cutoff timestamp and time zone.
- Schema and transformation rule versions.
- Metric formula version.
- Filters and parameters.
- Quality validation results.
- Dashboard/report version.
- Reviewer and approver records.

Storing only final numbers without definitions and source snapshots makes historical shifts hard to explain.

### 11.4. Metadata

Metadata must document:

- Data owner.
- Intended use.
- Classification and sensitivity.
- Source and update schedule.
- Quality rules.
- Retention period.
- Access permissions.
- Links to metrics and reports.

## 12. Handling Data Quality Incidents

Data defects distort reports, trigger false alerts, or hide risks. Treat them as formal issues with owners and severity tiers.

### 12.1. When to Open a Data Quality Issue

- Source fails to update on schedule.
- Missing or invalid records breach thresholds.
- Numbers mismatch between source and dashboard.
- Unapproved formula or schema changes occur.
- Duplicates distort outputs.
- Authoritative source or owner is missing.
- Data is altered or loses audit trail.
- Critical assets or units are missing from scope.

### 12.2. Severity Classification

| Severity | Description | Reference Response |
|---|---|---|
| Critical | Could distort major decisions or hide severe risk | Suspend publishing affected metrics, escalate immediately |
| High | Large deviation, broad scope, or prolonged duration | Fix before next reporting cycle or urgent deadline |
| Medium | Bounded deviation with assessable impact | Assign owner and remediation deadline |
| Low | Minor issue with minimal impact on conclusions | Track and resolve per plan |

Actual severity depends on the metric type, risk, and impacted decisions—not merely error record counts.

### 12.3. Resolution Process

1. Detect and log the issue.
2. Identify affected metrics, periods, and reports.
3. Assess severity and risk from relying on bad data.
4. Pause, flag warnings, or issue conditionally if needed.
5. Trace root cause at source, ingestion, transformation, or formula.
6. Fix data or rules under proper authority.
7. Re-run and verify results.
8. Review previously issued reports and decisions.
9. Notify affected recipients.
10. Verify preventive controls and close the issue.

### 12.4. When a Metric Has Already Informed a Decision

If errors surface after leadership used the metric, determine:

- Which decisions relied on the figures.
- Magnitude of variance and whether conclusions change.
- Whether recipients need notification or decision review.
- Who holds authority to approve a restated report.
- What evidence must be stored to explain the change.

Never quietly patch a live dashboard while ignoring past reports or decisions already made.

### 12.5. Root-Cause Analysis

Root causes may stem from:

- Data entry workflows.
- Source or schema design.
- Access controls and accountability.
- Integration or API defects.
- Transformation and join logic.
- Ambiguous metric definitions.
- Unannounced system changes.
- Missing checks or monitoring.
- Capacity and staffing limits.

Actions must fix root causes rather than merely patching current records.

## 13. Managing Metric and Data Changes

Metrics and data sources evolve alongside systems, processes, and governance goals. Uncontrolled changes break comparability and render historical reports meaningless.

### 13.1. Changes Requiring Control

- Adding or removing data sources.
- Changing schemas or APIs.
- Altering fields, filters, or exclusions.
- Modifying formulas, numerators, or denominators.
- Changing reporting periods and time zones.
- Adjusting thresholds or weights.
- Changing owners or Systems of Record.
- Updating asset classifications and scope.

### 13.2. Change Management Process

1. Log change request and rationale.
2. Identify impacted metrics, reports, and decisions.
3. Assess impact on history and comparability.
4. Update definitions, data contracts, and quality rules.
5. Test on sample data or execute parallel runs.
6. Review and approve.
7. Deploy with versioning.
8. Monitor post-deployment results.
9. Update documentation and notify users.

### 13.3. Parallel Runs

When changing major sources or formulas, compute metrics under both old and new methods for several periods. Compare outputs to understand variances, quantify impacts, and choose a cutover date.

### 13.4. Managing History

Never overwrite old definitions. Retain:

- Version number.
- Effective date.
- Proposer and approver.
- Change rationale.
- Test results.
- Impact on historical series.

If recalculating historical data under a new definition, label it explicitly as restated and never blend it unannotated with prior published numbers.

## 14. Security and Privacy of Metric Data

GRC data can expose weaknesses, critical assets, privileged accounts, incidents, customers, or staff. The metric repository itself requires protection.

### 14.1. Data Classification

Identify:

- Public, internal, confidential, or sensitive data.
- Personal data and identifiers.
- Vulnerability details and security configurations.
- Investigation records and audit evidence.
- Vendor and contract information.

Collect only fields necessary for the metric. Avoid duplicating personal data or sensitive details when aggregate numbers suffice.

### 14.2. Access Controls

- Role-based, need-to-know access.
- Separate read, edit, approval, and admin rights.
- Restrict access to raw source data.
- Control exports and sharing.
- Log access and edits.
- Review access periodically.
- Protect service accounts and data connections.

### 14.3. Masking and Aggregation

For leadership reports, aggregate figures instead of displaying personal names, system addresses, or investigation details. In unit-level dashboards, prevent narrow filters from exposing identities in small teams.

### 14.4. Retention and Deletion

Retention periods for source data, snapshots, logs, and reports must follow policy and applicable obligations. Delete or anonymize expired data per procedure, balancing historical traceability against data minimization.

## 15. Data Quality for KPIs, KRIs, and KCIs

Each metric type faces distinct quality risks. Criteria should reflect how the metric is used.

### 15.1. KRI

KRIs track exposure or risk conditions. Quality is especially vital for:

- Asset and data coverage.
- Signal freshness.
- Accuracy of severity and classification.
- Denominators reflecting true scope.
- Traceability to risk records.

For example, the KRI “overdue critical vulnerabilities” will understate risk if unscanned assets are dropped from scope without displaying the coverage gap.

### 15.2. KPI

KPIs measure operational outcomes or performance. Watch for:

- Clear clock start and stop definitions.
- SLA calculation rules and pause handling.
- Distinguishing task completion from record closure.
- Preventing denominator manipulation to boost rates.
- Segmenting by complexity and priority.

For instance, on-SLA ticket resolution rates can be artificially inflated if canceled or reassigned tickets are excluded from the denominator without rules.

### 15.3. KCI

KCIs monitor control design or operation. Define:

- Which controls are in scope.
- Execution period and frequency.
- Minimum evidence standards.
- Pass/fail criteria.
- Handling of unassessed controls.
- Executor and verifier roles.

Never count controls lacking evidence as passed. Nor should unassessed controls automatically count as failed; display an undetermined status instead.

### 15.4. Quality Check Matrix by Metric Type

| Metric | Common Quality Risks | Key Checks |
|---|---|---|
| KRI overdue vulnerabilities | Missing assets, duplicate findings, wrong due dates | Reconcile CMDB, finding keys, due dates, and scan scope |
| KPI ticket resolution | Inconsistent closures/cancellations | Check statuses, timestamps, and SLA rules |
| KCI control effectiveness | Missing evidence counted as pass | Check samples, criteria, and verifier |
| KRI residual permissions | Omitted service accounts or inherited access | Reconcile IAM, HRIS, and effective permissions |
| KRI overdue vendors | Incomplete vendor catalog or wrong review dates | Reconcile contracts, tiering, and review schedules |

## 16. Practical Example: Vulnerability KRI Data Quality

### 16.1. Context

An Phuc Retail tracks the KRI “Overdue critical vulnerabilities on critical production assets.” It is calculated weekly from the vulnerability scanner, CMDB, and remediation system.

Definition:

- Scope: production assets tagged Critical or High in the criticality catalog.
- Numerator: critical findings past due without verified remediation.
- Unit: unique findings by finding ID and asset ID.
- Source: scanner, CMDB, and remediation workflow.
- Frequency: weekly.
- Owner: Vulnerability Management Lead.

### 16.2. Initial Result

The dashboard reports 12 overdue vulnerabilities. Reconciliation reveals:

- CMDB holds 500 critical production assets.
- Scanner holds recent results for only 430 assets.
- 20 assets lack an owner.
- 8 findings are duplicates logged across two scan runs.
- 5 findings are marked “Resolved” without verification evidence.
- Scanner data was last updated two days before cutoff.

### 16.3. Quality Assessment

| Issue | Quality Dimension | Impact |
|---|---|---|
| Only 430/500 assets have fresh scan results | Completeness/Freshness | KRI may understate true exposure |
| 20 assets lack owners | Completeness/Accuracy | Remediation accountability unclear |
| 8 duplicate findings | Uniqueness | KRI may overcount |
| 5 unverified findings marked Resolved | Accuracy/Validity | KRI may undercount |
| Two-day-old snapshot | Timeliness | Misses changes near cutoff |

One cannot conclude 12 is right or wrong via a simple adjustment. Defects push the metric in opposite directions. Reprocess data, verify scope, and recalculate under the approved definition.

### 16.4. Corrective Actions

1. Reconcile the 70 unscanned assets and determine why scans are missing.
2. Assign owners to unowned assets via the asset management process.
3. Standardize finding keys and deduplication rules.
4. Enforce evidence before transitioning Resolved to Verified.
5. Define freshness requirements for the reporting period.
6. Display scan coverage alongside the KRI.
7. Temporarily flag the metric as pending verification until coverage meets threshold.

### 16.5. Post-Validation Reporting

Reports should state:

- Metric value based on available data with pending-verification status.
- Coverage percentage of assets with fresh scan results.
- Count of duplicates and findings awaiting status verification.
- Uncovered scope without data.
- Potential impact on conclusions.
- Remediation owners and deadlines.

Once data is processed and checked, publish updated results with a version tag explaining differences from the initial report.

## 17. Practical Example: Control KCI Data Quality

### 17.1. Context

An organization tracks the KCI “Percentage of critical controls executed with compliant evidence in the period.” An initial dashboard displays 96%.

Definition to verify:

- Numerator: critical controls with passing evaluated evidence.
- Denominator: total critical controls due in the period.
- Source: control repository and evidence store.

### 17.2. Quality Findings

- 10 controls not yet due were included in one report's denominator yet excluded in another.
- 6 controls lacking evidence were tagged “Not Applicable.”
- 4 controls reused prior-period evidence to count as executed in the current period.
- Several controls have evidence without an assigned verifier.

### 17.3. Analysis

The defect goes beyond data—the metric definition and status rules are vague. Align on:

- What defines a control as due.
- What evidence is acceptable.
- When Not Applicable may be used.
- Whether prior evidence can be reused.
- Who holds authority to evaluate and verify.

### 17.4. What to Report

Stop displaying 96% as a reliable result. Show “pending verification” and disclose affected scope until recalculated. Then store the updated definition, recalculated figures, and change rationale to preserve comparability.

## 18. Data Quality Dashboards

Beyond risk dashboards, organizations can build dedicated dashboards tracking the quality of key sources and metrics.

### 18.1. Metrics to Track

| Quality Metric | Meaning |
|---|---|
| Required-field completeness rate | Completeness |
| Rule validity pass rate | Validity |
| Duplicate record rate | Uniqueness |
| On-SLA source update rate | Timeliness |
| Max/median source data age | Freshness |
| Open reconciliation discrepancies | Consistency |
| Percentage of metrics with full lineage | Traceability |
| Quality defects by severity | Issue status |
| Quality issue resolution time | Remediation efficiency |
| Repeat defect rate | Improvement effectiveness |

### 18.2. Layout

A dashboard can include:

1. Refresh status and source coverage.
2. Key metrics rated Trusted, Conditional, or Failed.
3. Defect trends by quality dimension.
4. Stale or non-updating data sources.
5. Reconciliation discrepancies.
6. Open quality issues by severity.
7. Owners and resolution deadlines.
8. Affected metrics or reports.

### 18.3. Metric Quality Statuses

| Status | Reference Criteria | Usage |
|---|---|---|
| Trusted | Meets critical criteria; sources and lineage confirmed | Approved for intended use |
| Conditional | Bounded deviations assessed and conditionally accepted | Display with annotations |
| Pending | Undergoing verification or awaiting data | Do not interpret as passing |
| Unreliable | Critical criteria breached or insufficient coverage | Do not use as sole decision basis |
| Stale | Data past age threshold | Display last data date and limits |

Status names can be tailored, provided definitions and usage rules are clear.

## 19. Automating Quality Checks

Automation enables frequent validation, cuts manual effort, and catches errors early. Still, automated rules must be governed and tested like any other control.

### 19.1. Checks Suitable for Automation

- Schema and data types.
- Required fields and value domains.
- Unique keys and referential integrity.
- Record counts and coverage.
- Freshness and update timestamps.
- Date logic and state transitions.
- Duplicate detection.
- Cross-source reconciliation.
- Anomaly and spike detection.
- Quality threshold checks.
- Issue creation and alerting.

### 19.2. Example Validation Rules

```text
DATASET: critical_asset_vulnerability
REQUIRED_FIELDS:
  - asset_id
  - finding_id
  - severity
  - first_seen
  - due_date
  - status
VALID_SEVERITY:
  - HIGH
  - CRITICAL
UNIQUE_KEY:
  - asset_id
  - finding_id
FRESHNESS_MAX_AGE_HOURS: 24
RECONCILIATION:
  asset_scope: CMDB.critical_production_assets
  scan_scope: vulnerability_scanner.latest_completed_scan
ON_FAILURE:
  - mark_metric_quality: PENDING
  - create_data_quality_issue
  - notify_metric_owner
```

This illustrates logic only, not any specific tool's syntax. Real rules must specify handling for unscannable assets, exceptions, and authoritative sources.

### 19.3. Pipeline Monitoring

Pipelines should monitor:

- Successful/failed runs.
- Execution duration and latency.
- Input/output record counts.
- Quarantined record counts.
- Errors by validation rule.
- Latest data timestamp.
- Schema and processing code versions.

When a pipeline fails, retain error status and alert. Never silently display stale numbers without flagging them stale.

### 19.4. Automated Fixes and Limits

Minor defects like date formatting or trimming whitespace can be fixed safely automatically. Changes affecting business meaning—merging duplicates or auto-filling owners—require strict rules and often human confirmation.

Automated fixes must log original values, modified values, rules applied, timestamps, and executing actors/processes. Never silently alter source data.

### 19.5. Human-in-the-Loop

Ambiguous or high-impact cases need authorized verification. For example, a system may flag two similarly named vendors without auto-merging legal entities; a Data Steward or Vendor Owner must confirm.

## 20. Data Quality Governance Roles and Responsibilities

Data quality is not solely an engineering responsibility. Data creators, owners, transformers, and consumers all share accountability.

### 20.1. Roles

| Role | Responsibility |
|---|---|
| Data owner | Defines meaning, rules, and source data quality |
| Data steward | Maintains metadata, dictionary, and resolves quality issues |
| Metric owner | Accountable for metric definition, formula, and purpose |
| Risk owner | Evaluates signals and acts on risks |
| Data engineer | Builds pipelines, technical checks, and lineage |
| Analyst/Report preparer | Calculates, analyzes, and presents reports |
| GRC operations | Coordinates issues, reconciliations, and evidence |
| Reviewer/Approver | Reviews outputs and approves under authority |
| Internal Audit | Independently assesses data control design and effectiveness |

### 20.2. Illustrative RACI

| Activity | Data owner | Data steward | Metric owner | Data engineer | Risk owner |
|---|---|---|---|---|---|
| Define source data | A | R | C | C | I |
| Define metric | C | C | A/R | C | C |
| Build quality rules | A | R | A/C | R | C |
| Ingest and transform | C | C | C | A/R | I |
| Confirm metric result | C | R | A | C | C |
| Assess risk impact | I | C | C | I | A/R |
| Fix source data defects | A | R | C | C | I |
| Approve report | I | C | R | I | A/C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Organizations may combine roles, yet avoid conflicts where one person generates, edits, and self-validates critical metrics.

## 21. Data Quality Evidence and Audit

Organizations must demonstrate that metrics derive from controlled data, errors are resolved, and reports follow process.

### 21.1. Evidence to Retain

- Metric dictionary and versions.
- Data contracts and schemas.
- Source and owner inventories.
- Quality rules and validation outputs.
- Ingestion and pipeline logs.
- Reconciliation outputs.
- Quarantined records and resolution decisions.
- Data snapshots and calculation parameters.
- Pre-release quality reports.
- Approvals and restatement logs.
- Data lineage and report linkages.
- Corrective action records.

### 21.2. Evidence Requirements

Evidence needs source, timestamp, scope, version, and accountable party. Store it securely against tampering with role-based access. When using screenshots, include filter context, capture date, and source; standalone images rarely suffice to reproduce calculations.

### 21.3. Independent Checks

For critical metrics, sample-test to:

- Recalculate outputs from source data.
- Reconcile records against Systems of Record.
- Inspect formulas and filters.
- Verify data edit permissions.
- Confirm quality issues closed properly.
- Evaluate reproducibility of published reports.

Independent checks should be risk-based and do not replace routine operational ownership by data and metric owners.

## 22. Metrics for Tracking Data Quality

Data governance programs must measure quality performance itself, not merely resolved error counts.

| Metric | Reference Measurement | Meaning |
|---|---|---|
| Record completeness rate | Complete records / total records | Completeness |
| Rule validity pass rate | Records passing rules / checked records | Validity |
| Duplicate rate | Duplicate records / total records | Uniqueness |
| On-SLA source refresh rate | Timely refreshes / scheduled refreshes | Timeliness |
| Metrics with full lineage | Metrics with full lineage / critical metrics | Traceability |
| Open reconciliation discrepancies | Count of unresolved discrepancies | Consistency |
| Data quality issue resolution time | Time from detection to verified closure | Remediation efficiency |
| Repeat defect rate | Repeat issues / total closed issues | Root-cause effectiveness |
| Metrics with assigned owners | Owned metrics / catalog metrics | Accountability |
| Restated report rate | Restated reports / total reports | Pre-release control quality |

Metrics need definitions and scope. For instance, repeat defect rates require rules defining “same root cause”; otherwise teams classify differently.

## 23. Roadmap for Improving Metric Data Quality

Improve incrementally, starting with metrics carrying the greatest decision impact.

1. **Catalog metrics:** list KPIs, KRIs, KCIs, owners, and consuming reports.
2. **Identify critical metrics:** prioritize metrics tied to above-appetite risks, key controls, or obligations.
3. **Map sources:** identify Systems of Record, data owners, and data flows.
4. **Standardize definitions:** formulas, scope, periods, filters, and statuses.
5. **Set quality criteria:** select relevant dimensions and thresholds.
6. **Deploy validations:** schema, completeness, validity, uniqueness, freshness, and reconciliation.
7. **Establish issue workflows:** owners, severities, deadlines, and verification.
8. **Govern lineage and versions:** retain snapshots, formulas, and changes.
9. **Report quality:** surface status, limitations, and impacts.
10. **Measure improvement:** track repeat defects, resolution times, and supported decisions.

Do not wait for enterprise-wide data perfection before starting. Begin with a core set of critical metrics while disclosing limitations and avoiding conclusions exceeding available evidence.

## 24. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Treating missing data as 0 | Creates false sense of low risk | Separate zero, missing, and unknown |
| Checking format only | Syntactically valid yet factually wrong data | Validate accuracy and business rules |
| Skipping coverage checks | Omits assets or units | Reconcile against authoritative inventories |
| Double-counting records | Inflates metrics | Define business keys and deduplication rules |
| Dropping defective records silently | Shrinks denominator and skews results | Quarantine, log reasons, and report impact |
| Omitting data timestamps | Readers mistake old data for new | Display data-as-of and freshness status |
| Using non-authoritative sources | Conflicting numbers across reports | Designate Systems of Record |
| Unversioned formula edits | Breaks comparability | Change management and versioning |
| Masking severe defects via average quality scores | Untrustworthy metrics still get published | Enforce hard rules and exclusion criteria |
| Failing to save snapshots | Cannot reproduce past reports | Retain data, parameters, and versions |
| Untracked automated fixes | Original values and editors unknown | Log before/after values and audit trails |
| Dumping all errors on IT | Definition and business gaps go unfixed | Split roles across data, metric, and tech owners |
| Closing issues once data is patched | Root causes persist | Verify prevention and track recurrence |
| Ignoring impacted decisions | Flawed reports remain relied upon | Trace recipients and affected decisions |

## 25. Metric Data Quality Profile Template

Use the template below to document definitions and quality criteria:

```text
METRIC_ID:
METRIC_NAME:
METRIC_TYPE: KPI / KRI / KCI
PURPOSE:
RELATED_RISK_OR_CONTROL:
METRIC_OWNER:
REPORT_OWNER:

1. METRIC DEFINITION
   Description:
   Formula:
   Numerator:
   Denominator:
   Unit:
   Scope:
   Inclusion_rules:
   Exclusion_rules:
   Reporting_period:
   Timezone:

2. DATA SOURCES
   Source_system:
   System_of_record:
   Source_owner:
   Dataset/table:
   Required_fields:
   Refresh_frequency:
   Data_as_of:
   Data_contract_reference:

3. QUALITY RULES
   Completeness:
   Accuracy:
   Validity:
   Consistency:
   Uniqueness:
   Timeliness/Freshness:
   Integrity:
   Traceability:
   Relevance:

4. VALIDATION
   Schema_checks:
   Business_rules:
   Reconciliation:
   Duplicate_handling:
   Missing_value_handling:
   Late_arriving_data:
   Quarantine_rule:

5. QUALITY STATUS
   Acceptance_threshold:
   Hard_fail_conditions:
   Current_status:
   Known_limitations:
   Open_data_quality_issues:

6. REPORTING AND GOVERNANCE
   Calculation_frequency:
   Thresholds:
   Report_recipients:
   Escalation_rule:
   Evidence_location:
   Version:
   Approved_by:
   Effective_date:
   Last_review:
   Next_review:
```

Not every field applies to all metrics. Document definitions, sources, owners, quality rules, status, and limitations fully enough for others to reproduce and assess outputs.

## 26. Checklists

**Before Using a Metric**

- Are the metric's purpose and supported decisions clear?
- Have formula, scope, period, and filters been approved?
- Are authoritative sources and data owners identified?
- Is there an adequate data contract or schema specification?
- Are quality rules defined for critical dimensions?
- Have denominator and coverage been verified?
- Are missing, stale, and invalid data clearly separated?
- Can calculations trace back to sources and be reproduced?

**Before Publishing**

- Did the pipeline finish completely?
- Were input and output record counts reconciled?
- Does data pass quality thresholds?
- Have unusual fluctuations been explained?
- Are formula or source changes annotated?
- Do any critical issues affect conclusions?
- Are data status and limitations displayed?
- Have reviewers and approvers signed off?

**During Operations**

- Do sources update within SLA?
- Are defects assigned owners and deadlines?
- Are reconciliations run on schedule?
- Are formulas and schemas version-controlled?
- Do restated reports retain history?
- Are closed issues verified for root cause and prevention?
- Are access rights and data retention periods reviewed?

## 27. Self-Check

### Question 1

A dashboard shows 0 critical vulnerabilities, yet 20% of critical servers lack recent scan results. Can we conclude vulnerability risk is Green?

**Hint:** No. Zero reflects only measured assets. Incomplete coverage can conceal vulnerabilities. Display coverage, data status, and assess the impact of unscanned servers.

### Question 2

A record has complete ID, date, and valid status fields. Does that prove the data is accurate?

**Hint:** No. Schema and validity verify only structure and rule compliance. Reconcile against authoritative sources or physical/system evidence to confirm accuracy.

### Question 3

Two systems report different counts of privileged accounts. Should we pick the larger number to be conservative?

**Hint:** Insufficient basis. Compare timestamps, scope, account types, inherited permissions, and authoritative sources. The higher count can trigger investigation, but do not treat it as verified truth.

### Question 4

A metric scores 97/100 overall on data quality, yet one critical system's source failed completely. Can it be published as Trusted?

**Hint:** No if the failure drops critical scope coverage. Hard-fail rules override composite averages. Mark the metric pending or unreliable and disclose limitations.

### Question 5

A published monthly report is updated after late-arriving data arrives. What is needed to preserve traceability?

**Hint:** Keep the prior version, log source and arrival timestamp, assess impact, approve the adjustment, publish an annotated new version, and notify affected recipients.

### Practical Exercise

Select a GRC metric such as access review completion rate, overdue vulnerabilities, control pass rate, or overdue critical vendor assessments. Build a quality profile:

| Element | Requirement |
|---|---|
| Definition | State purpose, formula, scope, numerator, and denominator |
| Source | Identify System of Record and data owner |
| Quality | Define rules for at least six quality dimensions |
| Validation | Design schema, logic, duplicate, and coverage checks |
| Reconciliation | Select an independent source for reconciliation |
| Missing data | Define display rules for zero, missing, invalid, and N/A |
| Freshness | Set data age limits and stale-data actions |
| Lineage | Diagram flow from source to dashboard |
| Issue handling | Create a hypothetical defect and resolution workflow |
| Evidence | List snapshots, logs, versions, and approvals to retain |

Then create a sample dataset containing at least one duplicate record, one missing owner, one invalid date, one stale source, and one unscanned asset. Compute the metric before and after cleanup; explain the variance, quality status, and whether the result is reliable enough to report.

## Key Takeaways

Metric data quality determines whether KPIs, KRIs, and KCIs can support reliable decisions. Evaluate data across completeness, accuracy, validity, consistency, uniqueness, timeliness, integrity, traceability, and relevance. Controls must span source, ingestion, transformation, calculation, and reporting. Zero values differ from missing, invalid, or non-applicable data; stale data must never be presented as fresh. Every metric requires a clear definition, authoritative source, owner, quality rules, lineage, thresholds, and defect-handling workflow. When quality falls short, disclose limitations, assess affected decisions, and republish only after data and calculations are verified.
