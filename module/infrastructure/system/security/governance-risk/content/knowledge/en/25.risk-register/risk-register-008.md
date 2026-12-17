# Risk Register Data Quality

A **risk register** is a structured record used to document, track, and report risks that can affect organizational objectives. The data quality of a risk register determines whether leadership and business units can accurately understand risks, establish accountability, prioritize remediation, and justify decisions. A register packed with records that are incomplete, inaccurate, duplicated, or stale creates an illusion of control while leaving the organization blind to its actual exposure.

In the `SECURITY_GOVERNANCE_RISK` program, the risk register connects assets, risk scenarios, likelihood, impact, controls, risk owners, treatment plans, and residual risk. Data quality must therefore be governed as a formal governance requirement—with field definitions, recording rules, authoritative data sources, clear ownership, validation checks, change histories, and tracking metrics. The goal is to ensure every record is clear, consistent, and traceable enough to support sound decisions.

## 1. What Are the Risk Register and Data Quality?

A risk register is a controlled repository of identified and assessed risks. Depending on the operating model, it may reside in a GRC tool, work management platform, or access-controlled data store. Regardless of tooling, each record must convey:

- Objectives, services, processes, or assets potentially affected.
- Causes, unwanted events, and potential consequences.
- How likelihood, impact, and risk levels were assessed under approved methodology.
- Existing controls and evidence of effectiveness.
- Inherent risk, current risk, or residual risk per uniform definitions.
- Risk owner, implementers, treatment plan, and deadlines.
- Acceptance decisions, escalations, reviews, and change history.

**Data quality** is the degree to which data is fit for its intended use. A quality record is not merely one with filled fields—it must be accurate, consistent, valid, timely, non-duplicative, and clearly sourced. These qualities must be judged in context: summary data adequate for executive reporting may be insufficient for scenario analysis or audits.

### 1.1. Distinguishing Data Quality from Risk Severity

Risk register data quality and risk severity are two distinct concerns:

| Aspect | Data Quality | Risk Severity |
|---|---|---|
| Question | Is the record trustworthy and fit for use? | To what degree could the scenario affect objectives? |
| Subject of evaluation | Fields, content, sources, relationships, and history | Likelihood, impact, and assessment criteria |
| Example issue | Missing risk owner, wrong review date, vague description | Data exposure risk rated High per methodology |
| Output | Quality score, data defects, confidence level | Risk rating, trend, treatment status |
| Accountable party | Data steward / register administrator and field owners | Risk owner and authorized leadership |

A risk can be genuinely severe even when its record data is pristine. Conversely, a risk may be rated Low while poor data leaves the organization unable to trust that conclusion. Never raise or lower a risk rating simply to reflect poor data quality; record uncertainty separately and remediate information gaps.

### 1.2. Why Data Quality Matters

Risk register data is routinely aggregated to build risk profiles and report to executive management, risk committees, boards, auditors, or regulators. If each unit records entries inconsistently, rollup reports can compare apples to oranges, double-count items, or miss material risks.

High data quality enables:

- Resource prioritization aligned with actual exposure.
- Visibility into risk concentration by asset, service, vendor, or unit.
- Tracking treatment execution and residual risk over time.
- Identifying which decisions were approved and by whom.
- Detecting overdue risks, ownerless records, or unverified claims.
- Supporting audits and demonstrating accountability.
- Cutting manual data-cleanup effort prior to every reporting cycle.

## 2. Data Quality Dimensions of a Risk Register

No single metric captures quality completely. Organizations must select dimensions aligned with intended usage and establish validation rules for each.

| Quality Dimension | Meaning | Error Example | Verification Method |
|---|---|---|---|
| Completeness | Mandatory fields and required information are populated | Risk lacks an owner or consequence | Check required fields and status-based completion gates |
| Accuracy | Data reflects reality and has factual basis | Wrong affected system or wrong expiration date | Cross-check authoritative sources, owner confirmation, and evidence |
| Validity | Data conforms to formats, allowed values, and constraints | Likelihood holds a value outside the approved scale | Validate data types, dropdown enumerations, and constraints |
| Consistency | Identical concepts are recorded under shared definitions | Same “High” label applied with differing unit criteria | Compare against data dictionary, taxonomy, and methodology |
| Timeliness | Data is updated when needed | Risk shifted but record remains in old state | Check update timestamps, review dates, and trigger events |
| Uniqueness | Record represents one distinct risk without unintended duplicates | Same scenario logged under three Risk IDs | Detect similar records, inspect links, and run controlled merges |
| Integrity | Data cannot be altered or deleted unauthorizedly; links stay intact | Approval history altered or risk loses control link | Access control, audit trails, referential checks, and backups |
| Traceability | Origin, creator, editor, and rationale can be determined | Unknown which assessment produced the rating | Verify source, version, history, and evidence links |
| Relevance | Data answers governance questions within scope | Record stuffed with technical trivia omitting affected objectives | Review against reporting and decision needs |
| Granularity | Breakdown is detailed enough to manage without fragmentation or bloat | Mixing unrelated scenarios in one record or splitting one into clones | Review boundaries, causes, consequences, and owners |

### 2.1. Completeness Does Not Mean Stuffing Every Field at All Costs

Certain fields may not apply to specific risk types. For example, a vendor field need not hold a value if the scenario involves no third party. Rather than letting users type arbitrary “N/A” strings, define when fields may remain blank and require an applicability rationale where needed.

Completeness should be evaluated by record type and lifecycle status. A “Draft” record may lack final ratings; an “Approved” record must have a risk owner, assessment rationale, and authorized approver. Applying one blanket completeness metric across all statuses creates misleading numbers.

### 2.2. Accuracy Requires Authoritative Sources

A populated field is not automatically an accurate field. For instance, “Risk owner” may name someone who transferred roles; “Asset” may point to a decommissioned system. Define authoritative sources, confirmers, and conflict-resolution procedures.

### 2.3. Consistency Without Stripping Context

Standardization enables cross-unit comparisons, yet shouldn't force disparate scenarios into rigid boilerplate. Standardize definitions and scoring criteria while letting descriptions capture unique asset, process, and consequence details.

## 3. Data Structure of a Risk Register

A risk register may span many fields, but its structure must mirror the risk management lifecycle. Group fields logically so contributors grasp their purpose and systems can enforce stage-gated checks.

### 3.1. Identification Group

| Field | Quality Requirement |
|---|---|
| Risk ID | Unique, stable, never reused after closure |
| Risk title | Concise, states risk topic rather than just a control gap |
| Risk statement / scenario | States cause, event, and consequence to objectives |
| Risk category / taxonomy | Selected from a managed catalog with definitions and owner |
| Business objective | Linked to affected objective, service, or process |
| Asset / service | References asset or service using valid identifiers |
| Source / trigger | Identification source, trigger event, or supporting document |
| Date identified | Actual discovery date, distinct from system entry date if different |

### 3.2. Assessment Group

| Field | Quality Requirement |
|---|---|
| Likelihood | Follows approved scale and time horizon |
| Impact | Specifies impact dimensions, criteria, and related consequences |
| Inherent rating | Calculated per methodology prior to factoring in controls |
| Existing controls | Links Control IDs and actual coverage scope |
| Control effectiveness | Records design, deployment, and operating evaluations with date and evidence |
| Current / residual rating | Follows organizational definitions and control state as of assessment date |
| Risk criteria / rationale | Preserves rationale, assumptions, data, and justification |
| Confidence / uncertainty | Records confidence level or information limits when required by methodology |

### 3.3. Accountability and Treatment Group

| Field | Quality Requirement |
|---|---|
| Risk owner | References an active person or role holding final accountability |
| Action owner | Person executing a concrete action; may differ from risk owner |
| Treatment option | Avoid, mitigate, transfer/share, or accept per methodology |
| Treatment plan | Concrete actions, deliverables, resources, and completion criteria |
| Due date / milestones | Valid, ordered dates aligned with dependencies |
| Residual risk acceptance | Decision, approval tier, conditions, and duration if accepted |
| Status | Selected from defined status workflow |
| Escalation | Reason, receiving tier, and escalation date when applicable |

### 3.4. Monitoring and Evidence Group

| Field | Quality Requirement |
|---|---|
| Last reviewed | Date of most recent substantive review |
| Next review date | Next scheduled review based on risk level and triggers |
| Evidence references | Links to access-controlled, properly versioned evidence |
| Created / updated by | Identifier of creator and modifier |
| Change history | Before/after values, timestamp, modifier, and reason |
| Related records | Links to related incidents, audit findings, assets, controls, exceptions, or projects |

Not every organization needs all of these fields in one monolithic form. You may separate risk register, action tracker, control register, and evidence repository—provided stable IDs and links allow tracing every decision end to end.

## 4. Standardizing Risk Statements and Classification

The risk statement forms the core of the record. If the description is murky, rating, control, and treatment fields can be completely filled out yet fail to inform decisions.

### 4.1. Risk Statement Structure

Use a template such as:

> Due to [cause or condition], [unwanted event] may occur to [asset, service, or objective], leading to [consequence].

Example:

> Because vendor API permissions are overly broad and API keys are not rotated on schedule, an actor obtaining a key could extract customer data from the CRM, resulting in privacy violations, response costs, and loss of customer trust.

A strong description is specific enough for readers to pinpoint cause, event, and consequence without turning the risk statement into a lengthy investigation report. Place technical specifics, evidence, and assumptions into dedicated linked fields.

### 4.2. Distinguishing Risk from Issue and Finding

| Concept | Meaning | How to Record |
|---|---|---|
| Risk | Uncertain event that could affect objectives | Describe scenario and assess likelihood/impact |
| Issue | Adverse problem or condition already existing and needing remediation | Record status, current impact, and remediation actions |
| Audit finding | Observation from an audit or assessment measured against criteria | Record criteria, evidence, root cause, and recommendations |
| Incident | Occurred or ongoing event affecting information security or operations | Log incident record and link related risks |

A finding or issue may generate a new risk or supply evidence for an existing risk. Do not copy every finding into an independent risk if multiple findings describe the same scenario; link records and define clear boundaries.

### 4.3. Standardizing the Taxonomy

A taxonomy organizes and aggregates risks. The catalog needs:

- Stable category codes and names.
- Definitions and criteria for placing a risk into each group.
- Inclusion examples and exclusion boundaries.
- Parent–child hierarchy between broad groups and subcategories.
- Designated maintainer.
- Process for proposing, approving, and updating categories.

Avoid inventing a new category simply to suit an ad-hoc report if the concept overlaps an existing group. When multi-dimensional slicing is needed, use independent fields like `risk domain`, `asset type`, `business unit`, and `threat category` rather than overloading one overly deep taxonomy.

## 5. Standardizing Likelihood, Impact, and Rating Assessments

Rating data quality depends on every unit applying the same methodology, definitions, and time horizon. A “High” rating means something only when tied to explicit criteria.

### 5.1. Defining Scales

Each likelihood and impact level must be clearly described. Likelihood may draw on historical frequency, probability over a defined horizon, or justified expert judgment. Impact may evaluate financial, operational, customer, legal, reputational, and human safety dimensions.

Scales must specify:

- Names and codes for each level.
- Consistently applicable definitions.
- Assessment timeframe or scope.
- Data sources and assumptions.
- Handling of missing data or high uncertainty.
- Rules combining likelihood and impact into a risk rating.
- Appetite, tolerance thresholds, and escalation triggers.

### 5.2. Never Mix Risk States

Inherent risk, current risk, residual risk, and target residual risk must be separately defined under the organization's methodology. If a tool has only one “Risk score” field and users sometimes enter inherent and other times residual scores, historical trends become incomparable.

If a system uses a single point-in-time rating field, record the rating type, assessment date, and control posture as of that date. If separate fields are used, document formulas and update conditions to avoid confusion.

### 5.3. Checking Consistency Across Likelihood, Impact, and Rating

Automated checks can verify whether a rating conforms to the approved matrix. However, automated validation checks only the lookup mapping—it cannot verify whether the input likelihood or impact ratings are accurate. Expert review, evidence checks, and cross-unit calibration remain essential.

For example, if the matrix maps “Possible” likelihood and “Major” impact to “High,” the record must not allow manually choosing “Low.” Yet the organization still needs to verify that the underlying evidence actually supports “Possible” and “Major.”

## 6. Data Validation Rules

Data quality rules turn high-level expectations into concrete automated or manual checks. Every rule requires an owner, scope, cadence, severity level, and error-handling workflow.

### 6.1. Mandatory Field Checks

Examples:

- Records in “Submitted” status must include `risk title`, `risk statement`, `category`, `asset` or `objective`, `risk owner`, and `identification source`.
- “Assessed” records must include `likelihood`, `impact`, `rating`, `assessment date`, and `rationale`.
- “Approved” records must include `approver`, `approval date`, and `decision`.
- “Treatment in progress” records must include `treatment plan`, `action owner`, and `due date`.
- “Closed” records must include `closure reason`, `evidence`, and `confirmer`.

### 6.2. Domain and Format Checks

- Risk ID conforms to approved syntax and is unique.
- Likelihood, impact, and rating belong to valid enumerations.
- Dates follow a standard format with time zones where required.
- Owners reference active users or roles in the directory.
- Categories and statuses pull from controlled lists rather than free text where standardized lists exist.
- Numeric fields specify units, valid ranges, and rounding rules.

### 6.3. Cross-Field Checks

Individual fields may look valid alone while contradicting each other. Examples:

- Status is “Closed” while open actions remain incomplete.
- Status is “Accepted” without a recorded decision or approver.
- Expiration date precedes start date.
- Residual rating is lower than inherent rating without explaining controls or treatment.
- Category is “Third-party” with no vendor or external service linked.
- Risk marked “No impact” while impact rationale describes severe losses.
- Due date has passed while status remains “On track” without updates or explanation.

Cross-field checks should enforce explicit business rules while offering a governed exception path for approved special cases.

### 6.4. Reference and Relationship Checks

The risk register commonly links to the asset register, control register, org hierarchy, incidents, audit findings, and action trackers. References must point to active records or preserve historical states for retired objects. Never store free-text names when canonical IDs exist, since names change or collide.

### 6.5. Semantic Checks

Some defects surface only when reading content. For instance, the risk statement describes “data loss due to missing backups” while consequences cite “data disclosure”—likely two distinct scenarios. Or controls list “staff awareness training” for an “API misconfiguration” risk—requiring review of whether the control actually mitigates the scenario.

Semantic checks rely on peer review, sampling, calibration workshops, or automated assistance. Treat automated suggestions as prompts for human verification, never final judgment.

## 7. Governance Workflow for Risk Register Data Quality

Data quality must be sustained continuously across the risk lifecycle—not scrubbed once before reporting deadlines.

```mermaid
flowchart TD
    A[Identify risk and create record] --> B[Validate fields, formats, and references]
    B --> C{Data passes rules?}
    C -->|No| D[Return to owner for completion or fix]
    D --> B
    C -->|Yes| E[Assess and calibrate risk]
    E --> F[Approve and assign accountability]
    F --> G[Track actions, controls, and residual risk]
    G --> H[Periodic or event-driven review]
    H --> I[Quality check and reporting]
    I --> J[Remediate data defects and refine rules]
    J --> B
```

### 7.1. Define Purpose and Data Standards

First, determine who uses the risk register and what decisions they make. Board reports require aggregated trends, severity, and threshold breaches. Operations teams need scenario, asset, control, action, and deadline specifics. Auditors require provenance, evidence, history, and approvals.

From those needs, build the data dictionary, field definitions, controlled vocabularies, validation rules, and status-based completion criteria.

### 7.2. Collect and Create Records

Identifiers should use standardized templates, cite sources, and avoid creating duplicates. If a risk stems from an incident or audit finding, link the source record. When spinning off from an existing risk, verify whether it represents a new scenario, new cause, or merely an instance of the existing risk.

### 7.3. Verify and Confirm

The data steward or GRC focal point checks mandatory fields, formatting, references, and logic. The risk owner confirms business content, scope, ratings, and treatment plans. Specialist functions advise on security, privacy, legal, or third-party matters.

### 7.4. Cross-Unit Calibration

Hold periodic calibration sessions to compare how units apply scales and taxonomy. Run sample scenarios where units rate independently and then discuss discrepancies. The goal is clarifying criteria and reducing interpretive variance—not forcing identical score distributions across units.

### 7.5. Monitor and Review

Risk owners update records when assets, threats, vulnerabilities, controls, incidents, appetite, or treatment shift. Data stewards monitor data defects, overdue records, missing owners, and broken links. GRC aggregates trends and escalates quality issues affecting decisions.

### 7.6. Remediate Defects and Preserve History

When defects are detected, log defect type, severity, owner, deadline, and fix. Changes to risk content, ratings, owners, or decisions require rationale and an audit trail. Never overwrite history to make current snapshots look artificially tidy; retain prior/new values and timestamps.

## 8. Roles and Responsibilities in Data Quality Governance

Risk register data quality is a shared responsibility, yet each task needs a clear owner.

| Role | Data Quality Responsibilities |
|---|---|
| Governing body / executive leadership | Sets expectations for reporting, accountability, and risk governance resources |
| GRC / Risk management | Owns methodology, risk data dictionary, taxonomy, rating rules, and aggregate reporting |
| Risk owner | Ensures accuracy of risk content, ratings, treatment, action owners, and review dates |
| Data steward / register administrator | Maintains data rules, runs checks, manages vocabularies, detects duplicates, and coordinates fixes |
| Asset / service owner | Confirms assets, services, objectives, and business impacts |
| Control owner | Supplies accurate control status, coverage, and evidence |
| Action owner | Updates task progress, deliverables, and action evidence on time |
| Legal / Compliance / Privacy | Confirms obligation details and conditions recorded on risks |
| Internal Audit / Assurance | Independently evaluates data reliability and control mechanisms within assigned scope |

### 8.1. Reference RACI Matrix

| Activity | Risk Owner | Data Steward / GRC | Asset / Control Owner | Action Owner | Authorized Leadership |
|---|---|---|---|---|---|
| Define fields and taxonomy | C | A/R | C | I | I |
| Create risk record | A/R | C | C | I | I |
| Confirm assets and scope | A | C | R | I | I |
| Assess likelihood / impact | A/R | C | C | I | I |
| Validate data rules | C | A/R | C | I | I |
| Update action progress | A | C | C | R | I |
| Approve risk acceptance | R (submit) | C | C | I | A |
| Review and fix data defects | A/R on content | R on rules | R on specialist fields | R on actions | I/A when escalated |

`R` is Responsible, `A` is Accountable, `C` is Consulted, and `I` is Informed. Adapt the matrix to organizational structure; every activity must have one clear Accountable role.

## 9. Metrics for Measuring Data Quality

Metrics should capture quality dimensions and fitness for use—not merely count records. Each metric requires a definition, formula, scope, source, frequency, owner, and alert threshold.

| Metric | Calculation or Interpretation | Meaning |
|---|---|---|
| Completeness rate | Valid mandatory fields / total mandatory fields by status | Measures fullness |
| Owner coverage | Open risks with valid owner / total open risks | Detects unowned risks |
| Review timeliness | Risks reviewed on time / risks due for review | Measures currency |
| Validation pass rate | Records passing validation / records checked | Tracks format and logic errors |
| Duplicate rate | Confirmed duplicate records / total open records | Detects over-counting |
| Referential integrity rate | Valid links / total links checked | Measures reference reliability |
| Evidence coverage | Risks needing evidence with valid evidence links / risks needing evidence | Tracks traceability |
| Overdue action rate | Open overdue actions / total open actions | Tracks treatment execution |
| Rating rationale coverage | Assessed risks with rating rationale / assessed risks | Measures explainability |
| Change traceability | Material changes with history and rationale / material changes sampled | Measures integrity and auditability |

### 9.1. Example of Status-Based Completeness Formula

Suppose 100 risks sit in “Assessed” status. Per rules, each record needs `risk statement`, `category`, `asset/objective`, `risk owner`, `likelihood`, `impact`, `rating rationale`, and `assessment date`. If 92 records populate all required fields, record-level completeness is 92%.

Field-level completeness can also be measured, provided the formula is disclosed. If a record misses one crucial field, field-level averages can still look high while the record remains unfit for decisions. Pair field-level scores with full-record pass rates.

### 9.2. Avoid Incentives to Game Metrics

If KPIs reward only high completion rates, users may enter placeholders like “N/A,” “TBD,” or arbitrary owners just to pass validation. Pair automated checks with semantic inspections, sample verification, and placeholder detection. The objective is trustworthy data, not flattering dashboard percentages.

## 10. Detecting Duplicates and Managing Granularity

Two records may look similar yet represent distinct risks; conversely, two records with different titles may describe the same scenario. Duplicate detection must compare cause, event, asset, consequence, owner, and scope.

### 10.1. Signs of Potential Duplication

- Same asset, same threat event, and same consequence.
- Same root cause and same affected objective group.
- New record simply renames a system while representing the exact same service or data flow.
- One risk logged from an incident and another from an audit finding describing the same scenario.
- Multiple units logging separate risks for a shared platform without distinguishing scope boundaries.

### 10.2. When to Split Risks

Split when scenarios differ substantially in causes, consequences, owners, treatment approaches, or rating criteria. For instance, API data exposure and backup failure data loss may both involve one database, yet demand different controls and treatments.

### 10.3. When to Link or Merge

If multiple records describe the same scenario across units, maintain one enterprise-level risk with child records tracking local scope. When merging, retain legacy IDs, history, owners, actions, and evidence; never erase provenance of past decisions.

## 11. Change Management and Data History

The risk register evolves as context, assets, threats, controls, assessments, or decisions change. A reliable system preserves who changed what, when, why, and who approved.

Material changes include:

- Creating, merging, splitting, or closing a risk.
- Modifying risk statement, scope, or taxonomy.
- Changing likelihood, impact, inherent, or residual ratings.
- Changing risk owner or approval tier.
- Adding, modifying, or removing linked controls.
- Changing treatment option, due date, or status.
- Approving, extending, or revoking risk acceptance decisions.

Every material change should retain before/after values, actor, timestamp, rationale, evidence, and approver where required. Segregate edit and approval permissions according to sensitivity. Closed records must remain archived per retention policies to support trend analysis, audits, and post-incident lessons.

### 11.1. Methodology Versioning

If likelihood scales, impact scales, taxonomy, or rating formulas change, record the methodology version and effective date. When comparing trends across versions, decide whether direct comparison holds or remapping is needed. Never blend scores generated under two different methodologies without clear disclosure.

## 12. Protecting Data Inside the Risk Register

A risk register can hold sensitive details regarding vulnerabilities, system weaknesses, incidents, critical assets, vendors, and risk acceptance decisions. Hence, the register itself is a high-value asset requiring protection.

Requirements should cover:

- Classifying the register and sensitive fields per data policy.
- Granting role-based access on a least-privilege basis; restricting bulk exports or full-register sharing.
- Enforcing strong authentication and periodic access reviews.
- Logging access, modifications, downloads, and report exports.
- Protecting data at rest, in transit, and in backups.
- Governing exports, screenshots, attachments, and emailed reports.
- Defining retention and secure disposal rules per requirements.
- Controlling vendor access if using an external GRC platform.

Reports shared with leadership or other units should follow need-to-know principles. Aggregate or redact technical details when recipients do not need them to make decisions.

## 13. Real-World Example: Improving Data Quality of a Phishing Risk Record

An organization logs a risk titled “Phishing.” Currently, the record has only category “Cyber,” rating “High,” and a note “staff trained.” It lacks asset, owner, consequence description, assessment basis, and review date. Executives cannot tell which services are threatened, why it is rated High, or who is handling it.

### 13.1. Data Quality Diagnosis

| Field | Current State | Quality Defect |
|---|---|---|
| Risk title | Phishing | Too generic; fails to convey scenario |
| Risk statement | Blank | Cause, event, and consequence undefined |
| Asset / objective | Blank | Unclear which assets or objectives are affected |
| Category | Cyber | Possibly valid, but requires taxonomy definition |
| Likelihood / impact | Missing | Rating cannot be explained |
| Risk rating | High | Lacks rationale and methodology version |
| Existing controls | Staff trained | Missing owner, scope, frequency, and evidence |
| Risk owner | Blank | No final accountability |
| Treatment / due date | Blank | Actions and deadlines unknown |
| Review date | Blank | Impossible to know if data is current |

### 13.2. Rewriting the Risk Statement

> Because employees may receive tailored phishing emails and enter credentials into spoofed pages, threat actors could compromise email or business application accounts, leading to unauthorized data access, internal phishing propagation, and operational disruption.

### 13.3. Completing the Record

The responsible team identifies affected assets and objectives—such as the email platform, identity provider, and business apps. A risk owner is assigned based on service or process accountability. Likelihood and impact are assessed against approved scales, backed by phishing metrics, drill results, exposure levels, and potential consequences.

Controls are itemized separately: MFA, email filtering, domain protection, suspicious-email reporting, login monitoring, and response procedures—each with a control owner, scope, frequency, and evidence. The treatment plan defines supplemental actions, action owners, and due dates. Next review date is set per risk level.

### 13.4. Governance Outcome

Once complete, leadership understands the scenario, assets, consequences, rating basis, active controls, accountability, and open actions. If the rating later changes following MFA effectiveness testing or new incident data, change history explains why and who approved. This represents a data quality improvement because the record becomes usable and traceable—not because the risk rating necessarily dropped.

## 14. Data Quality Remediation Plan

When numerous defects surface, do not fix them in an arbitrary order. Prioritize based on impact on decisions and risk materiality.

### 14.1. Defect Severity Classification

- **Critical:** missing owner or rating on material risks; unapproved risk acceptance; erroneous data likely to severely distort executive reports.
- **High:** unclear risk statement; missing evidence; broken asset or control links; overdue review dates.
- **Medium:** inconsistent taxonomy usage, unstandardized phrasing, or missing data in secondary fields.
- **Low:** formatting glitches, typos, or fields not directly impacting decisions.

Defect severity levels must be defined by real impact and approved within data governance procedures.

### 14.2. Remediation Workflow

1. Detect and log the data defect, affected record, and violated rule.
2. Assess impact on reporting, decisions, obligations, and risk ratings.
3. Assign a data owner or risk owner responsible for fixing it.
4. Identify authoritative sources and required evidence.
5. Correct the data and record change history.
6. Re-run validation rules and confirm with relevant owners.
7. Analyze root causes to prevent recurrence.
8. Update rules, guidance, tooling, or training as needed.

Never auto-fill speculative values merely to close defects. If an accurate value is not yet known, explicitly record it as unknown along with an owner and deadline to verify. Honest acknowledgment of uncertainty is far better than polished-looking false data.

## 15. Common Mistakes

- **Measuring quality solely by populated field counts:** ignoring accuracy, semantics, and evidence.
- **Applying identical completeness rules across all statuses:** judging drafts by approved-record standards.
- **Allowing free-text entry for all categories:** creating inconsistent labels for identical concepts and skewing reports.
- **Failing to define authoritative sources:** different systems displaying conflicting owners, assets, or statuses.
- **Recording ratings without rationale:** making it impossible to justify why a risk received its rating.
- **Confusing risks with issues or control gaps:** creating records lacking events and consequences.
- **Double-counting scenarios:** inflating risk counts and perceived exposure.
- **Over-merging records:** masking differences in causes, owners, or treatments.
- **Editing data without an audit trail:** destroying traceability and accountability.
- **Closing defects by just patching values:** failing to address root causes so errors recur.
- **Creating KPIs that incentivize cosmetic data:** prompting users to enter placeholders instead of verifying facts.
- **Failing to protect the risk register:** exposing organizational weaknesses, assets, and governance decisions.

## 16. Self-Check for Risk Register Data Quality

When reviewing a record or the entire register, ask:

- Does every risk have a unique ID, clear title, and clear risk statement?
- Does the scenario describe cause, event, and consequence to objectives?
- Do assets, services, taxonomy, and identification sources hold valid references?
- Do likelihood, impact, and ratings follow a shared methodology with documented rationale?
- Are inherent, current, and residual risks distinguished under uniform definitions?
- Do controls specify owners, scope, status, and appropriate evidence?
- Are risk owners, action owners, and approvers properly designated?
- Do treatment plans specify actions, milestones, and completion criteria?
- Does status align with related fields and actual progress?
- Are records reviewed on schedule and upon trigger events?
- Are there duplicate records, broken links, or inconsistent data?
- Do material changes carry reasons, editors, and approval histories?
- Do quality reports highlight defects affecting decisions alongside remediation plans?
- Is the risk register protected commensurately with content sensitivity?

## 17. Applied Exercise

A unit holds the following three records:

| Risk ID | Title | Description | Rating | Owner |
|---|---|---|---|---|
| R-101 | Data leakage | Employees may accidentally send customer files to external recipients | High | Head of Customer Care |
| R-208 | Data leakage | Files containing customer data could be mistakenly emailed externally | Medium | Head of Customer Care |
| R-315 | Email security | Phishing emails could compromise employee accounts and access CRM | High | Blank |

Complete the following:

1. Identify which records may be duplicates and what information should be compared before merging.
2. Identify data quality defects in each record across completeness, accuracy, consistency, validity, and traceability.
3. Rewrite the risk statement for R-315 using the cause, event, and consequence structure.
4. Propose mandatory fields and validation rules for the “Assessed” status.
5. Identify evidence sources to verify ratings and owners.
6. Propose quality monitoring metrics for these three records and ways to avoid incentivizing placeholder entries.
7. Describe how to preserve history if R-101 and R-208 are merged into one enterprise-level risk.

A solid solution preserves provenance and history, avoids merging based solely on similar titles, and refrains from arbitrarily altering ratings without a methodology-backed reassessment.

Risk register data quality is the foundation of trustworthy risk governance decisions. When data is status-appropriately complete, accurate, valid, consistent, timely, non-duplicative, and traceable, the organization gains an accurate view of scenarios, accountabilities, controls, and residual risk. Sustaining quality requires combining system rules, owner confirmations, expert calibration, evidence checks, and continuous improvement; a record holds real value only when decision-makers understand it and can explain its basis.
