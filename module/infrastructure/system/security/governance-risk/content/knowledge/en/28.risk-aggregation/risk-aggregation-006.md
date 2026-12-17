# Risk by Business Unit

An organization may operate multiple business units with differing products, customers, processes, and levels of technology dependency. A single information security risk can affect multiple units, while each unit also faces its own distinct scenarios. Viewing only individual risks within separate systems or teams makes it difficult for leadership to see where risks are concentrating, which unit is exceeding risk appetite, or where a shared weakness could simultaneously impact multiple operations.

**Risk aggregation by business unit** (risk by business unit) is the practice of grouping, linking, and analyzing risks by the responsible or impacted unit to understand each unit's risk profile and compare them under a unified methodology. Aggregation connects risk register information with management accountability, business objectives, risk appetite, and resource allocation decisions.

In information security risk governance, the business unit view clarifies which risks affect which operations, who owns each risk, where shared risks reside, and which issues require escalation. Aggregation must preserve links to original records so managers can drill down from the overall picture to specific scenarios, evidence, and actions.

## 1. What Is Risk Aggregation by Business Unit?

A **business unit (BU)** is a part of the organization assigned responsibility for a group of products, services, customers, markets, or operations. Depending on corporate structure, a BU may be a business division, subsidiary, product department, operational unit, or regional unit.

**Risk aggregation by business unit** involves gathering risk records relevant to each BU and analyzing them by severity, risk category, asset, owner, treatment status, indicators, and unit appetite. This view can be used at the BU level, group level, and across units.

For example, an enterprise has three units:

- **Digital Services:** operates customer applications, transaction platforms, and APIs.
- **Customer Operations:** manages customer records, call centers, support processes, and interaction data.
- **Shared Services:** manages infrastructure, identity, networks, data centers, and technology vendors.

Account compromise risk may materialize in Digital Services, while the shared identity system and personnel management process under Shared Services may be root causes. A platform outage risk can simultaneously affect all three BUs. Unit-level aggregation reveals accountability, impact, and dependencies in a single picture.

## 2. Why Aggregate Risks by BU?

### Clarifying Management Accountability

BU leaders need to know which risks can affect the objectives and services under their purview. Linking risks to BUs identifies owners, contributors needed for treatment, and appropriate reporting lines.

### Comparing Risk Profiles Across Units

When using a common taxonomy, rating scales, and aggregation rules, the organization can identify which units hold more critical risks, which risks are increasing, and which areas need support. Comparisons must account for unit size, criticality, and operational characteristics; raw risk counts alone cannot prove one unit manages risk worse than another.

### Detecting Concentration Risk and Shared Dependencies

Multiple BUs may depend on the same cloud provider, identity service, network platform, or operations team. An incident at a shared point can cause simultaneous impact and make enterprise-wide risk greater than viewing each unit separately.

### Prioritizing Resources and Treatment Plans

Aggregation shows where investment in controls, staffing, or technical support is needed. Executive management can prioritize actions that reduce risks exceeding appetite or address a shared cause affecting multiple BUs.

### Supporting Executive and Board Oversight

BU-level reporting helps leadership understand which objectives are affected, which unit is accountable, and which issues require higher-level decisions. It bridges enterprise risk governance and day-to-day operations.

## 3. Defining Business Units and Mapping Rules

Before aggregating, the organization must define its BU structure and rules for attaching each risk to that structure. If each unit chooses its own naming or mapping approach, reports become hard to compare and may double-count risks.

### Defining the BU Registry

At minimum, the registry should contain:

- Unique BU ID and official name.
- Parent unit and management level in the organizational structure.
- Scope of products, services, processes, or markets.
- BU head and risk management focal point.
- Effective date of the organizational structure.
- Mapping rules when units merge, split, or rename.

BU IDs from the organizational or financial management system should be used as reference keys. Display names may change, but IDs and mapping history must be managed to preserve comparability over time.

### Distinguishing BU Relationships

A single risk can relate to multiple units in different capacities. Avoid collapsing everything into a single "unit" field.

| Relationship | Meaning | Example |
|---|---|---|
| Risk-owning BU | Unit accountable for managing the risk or coordinating treatment | Shared Services owns the identity platform risk |
| Impacted BU | Unit whose operations, assets, or customers are affected | Digital Services and Customer Operations are impacted when identity fails |
| Originating BU | Unit or operation where the cause/scenario originates | Development unit deploys a faulty release |
| Reporting BU | Unit under which the record is grouped for reporting purposes | Digital Services division in quarterly reporting |
| Control-owning BU | Unit operating the relevant control | IAM team manages access provisioning and revocation |

In many cases, one BU is both owner and impacted. For shared risks, there may be one primary risk owner and multiple impacted BUs. Defining relationships clearly assigns accountability without losing visibility of impact.

## 4. Data Required for BU-Level Aggregation

Aggregation quality depends on the quality of the risk register and reference catalogs. Key fields include:

| Data Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Risk ID, title, status, date recorded | Unique identification and lifecycle tracking |
| Organizational structure | BU ID, parent BU, risk-owning BU, impacted BU | Grouping and tracing by unit |
| Scenario | Cause, event, impact, scope | Understanding substance rather than just labels |
| Classification | Risk taxonomy, domain, risk type | Consistent aggregation by risk category |
| Assets and services | Asset ID, service ID, data, vendors, dependencies | Determining scope and concentration points |
| Assessment | Inherent likelihood/impact/rating, residual likelihood/impact/rating | Comparing risk levels before and after controls |
| Appetite | BU thresholds, actual level vs. appetite | Identifying risks exceeding limits |
| Controls | Control ID, owner, effectiveness, coverage scope | Understanding what reduces or fails to reduce risk |
| Treatment | Treatment strategy, action ID, owner, deadline, status | Tracking risk reduction plans |
| Monitoring | KRI, threshold, current value, trend | Tracking changes over time |
| Evidence | Source, evidence reference, review date, verifier | Checking reliability and traceability |

Not every report must display all fields. However, source data must retain sufficient detail for aggregation, analysis, and tracing back to original records.

## 5. Risk Aggregation Principles

### Use a Common Methodology

BUs must apply the same definitions of likelihood, impact, inherent risk, residual risk, rating tiers, and statuses. If specific operations require tailored methods, approved mapping rules to the enterprise methodology must exist.

### Do Not Mechanically Sum Risk Scores

Risk scores are typically ordinal scales or matrix outputs. Summing "High" ratings or multiplying risk counts by rating scores does not automatically yield a meaningful risk metric. Reports should display rating distributions, counts exceeding appetite, exposure levels, and trends. If a composite index is needed, methodology, assumptions, and limits must be defined.

### Maintain Links to Source Risks

Every aggregated figure must trace back to risk IDs, owners, scenarios, and evidence. Do not generate a BU-level number without being able to explain which records produced it.

### Avoid Double-Counting Shared Risks

A single risk can affect multiple BUs. Individual BU reports may show that risk under every impacted unit, but enterprise reports must distinguish unique risks from BU-risk links. Do not sum the record counts shown across individual BU reports as the organization's total unique risks.

### Distinguish Inherent and Residual Risk

When comparing BUs, specify whether inherent or residual risk is being examined. Residual risk must rely on evidence of actual controls; do not present target residual risk as current reality.

### Proportional to Scale and Criticality

A larger BU may have more records because it owns more systems and processes. Include denominators or context such as number of critical services, transaction volume, asset count, data volume, or dependency level to avoid skewed comparisons.

## 6. Ways to Aggregate Risks by BU

No single metric fully describes a risk profile. Use multiple complementary views.

### Aggregation by Count and Rating Tier

Count risks by low, medium, high, and very high; distinguish open, in-treatment, accepted, overdue, or closed risks. This view is easy to understand but does not fully capture loss magnitude or correlation.

### Aggregation by Risk Appetite

Determine the count and percentage of risks exceeding appetite, near threshold, or within limits. Analysis can be sliced by BU, taxonomy, owner, product, and time.

### Aggregation by Exposure Level

Use appropriate metrics such as critical asset count, sensitive data records, downtime duration, affected customer count, or estimated financial loss. Standardize units, scope, and measurement periods.

### Aggregation by Controls and Actions

Review ineffective controls, active exceptions, overdue actions, control gaps, and remediation times. This view explains why residual risk remains high.

### Aggregation by KRIs and Trends

Track key risk indicators by BU such as overdue critical vulnerabilities, access review completion rates, alert handling time, service incidents, and recovery test results. Display thresholds, current values, and trends.

### Aggregation by Concentration Risk and Dependencies

Group risks by vendor, platform, geographic region, technology, privilege group, or shared service. A BU may have few standalone risks yet rely heavily on a single shared point with major impact.

## 7. Distinguishing Risk Counts, Risk Links, and Loss Allocation

These three representations serve different purposes and must not be confused.

| Representation | Question | Example |
|---|---|---|
| Unique risk count | How many distinct risk scenarios does the organization face? | One unique risk ID for a cloud provider outage |
| Links by BU | How many relationships exist between risks and impacted units? | The same risk ID links to Digital Services, Customer Operations, and Shared Services BUs |
| Loss / exposure allocation | What share of impact or cost is attributed to each unit and by what method? | Estimating loss share by impacted transactions or services |

Do not automatically split losses equally across impacted BUs. If financial allocation is needed, the organization must establish an objective basis such as transaction share, impacted revenue, remediation cost, service consumption, or internal accounting rules. Retain both total enterprise loss and allocated shares so parts neither exceed nor fall short of the actual total.

## 8. Managing Shared Risks Across Multiple BUs

Shared risks arise when multiple units depend on the same asset, service, vendor, process, or control. Examples include:

- Multiple BUs using the same cloud provider.
- Centrally managed identity, DNS, or core network services.
- An enterprise-wide onboarding and access revocation process.
- A software library or integration platform used across multiple products.
- A data center or geographic region supporting multiple critical services.

### Appropriate Governance Model

1. Create one primary risk record for a shared scenario when it represents the same event and same root cause.
2. Designate one primary risk owner authorized to coordinate the shared cause or service.
3. Link impacted BUs and describe specific impacts for each BU.
4. Assign control owners and action owners in the appropriate operating units.
5. Track dependency levels, concentration, and propagation potential.
6. Count once in the enterprise total of unique risks, while displaying under impacted BU views.

If the same weakness creates independent events across multiple BUs, separate records may be needed while linking them to a common cause. The decision to split or merge should be based on differences in scenario, owner, impact, controls, and treatment options.

## 9. Concentration Risk and Correlation

BU aggregation must consider not just counts, but also the likelihood of multiple risks occurring together or sharing a cause.

### Concentration Risk

Concentration risk occurs when multiple operations or BUs depend on a shared element. For instance, three BUs rely on the same identity provider. If the provider goes down, all three BUs may lose login capability.

### Correlated Risk

Risks can be related or amplify each other. For example, a cloud provider outage can simultaneously disrupt applications, backup systems, and monitoring tools. Assessing each system independently underestimates combined impact.

### How to Detect

- Group records by vendor, platform, geographic region, technology, and shared service.
- Cross-check dependency diagrams and data flows.
- Find controls with the same owner or same failure point.
- Examine events that can occur simultaneously or propagate.
- Conduct combined scenario analysis and cross-unit exercises.

Do not sum scores of correlated risks as though they were independent. For critical scenarios, describe the event chain, dependencies, and aggregated impact scope; if quantifying, use models with appropriate correlation assumptions and loss distributions.

## 10. Comparing Risk Profiles Against Each BU's Appetite

Each BU may have different objectives, criticality, and tolerance thresholds within the enterprise risk appetite framework. The organization must specify which elements can be tailored per BU and which are non-negotiable common limits.

For example:

- The payment operations BU has very low downtime tolerance due to continuous transaction dependency.
- The internal research BU may tolerate longer downtime for certain non-critical tools.
- All BUs must comply with common limits on personal data, privileged access, and legal obligations.

### Fields to Compare

| Item | Governance Question |
|---|---|
| Risk appetite | What types and levels of risk is the BU permitted to accept? |
| Risk tolerance / threshold | What threshold triggers alerts or escalation? |
| Actual residual risk | What is current residual risk based on evidence? |
| Target residual risk | What is the post-treatment target level and by when? |
| Exception / acceptance | Are any exceptions or risk acceptances currently in effect? |
| Escalation | When limits are exceeded, who must be notified and within what timeframe? |

A BU must not unilaterally adjust its appetite to make current risk appear within limits. Appetite changes require defined governance approval and assessment of impact on enterprise appetite.

## 11. Business Unit Risk Aggregation Process

A process can be implemented in eight steps:

### Step 1: Define Objectives, Scope, and Reporting Period

Select organizational level, BU list, data cut-off date, and reporting objectives. Clarify whether the report supports resource allocation, appetite monitoring, management review, or board decisions.

### Step 2: Standardize BU Catalog and Mapping Rules

Confirm BU IDs, parent units, owners, and relationships between risk-owning BUs and impacted BUs. Handle history when BUs merge, split, or transfer operations.

### Step 3: Collect and Validate Risk Register Data

Gather period records and check unique IDs, statuses, owners, classifications, ratings, evidence, and review dates. Flag records with missing or outdated data.

### Step 4: Link Risks to BUs

Map each risk to its owning BU and impacted BUs. For shared risks, maintain one primary record and appropriate link relationships.

### Step 5: Aggregate Across Multiple Dimensions

Analyze rating distributions, appetite breaches, taxonomy, critical assets, vendors, controls, action items, KRIs, and trends. Do not add ordinal scores without a valid methodology.

### Step 6: Analyze Concentration Risk and Dependencies

Identify shared points that can affect multiple BUs, propagation scenarios, correlated risks, and simultaneous disruption potential.

### Step 7: Validate with Owners and Analyze Root Causes

Send results to BU leaders, risk owners, and relevant functions for confirmation. Clarify data discrepancies, duplicate risks, exceptions, overdue actions, and trend drivers.

### Step 8: Report, Decide, and Track

Present critical risks, units exceeding appetite, shared issues, required resources, and decisions needing higher authority. Assign actions, owners, deadlines, and next review dates.

```mermaid
flowchart TD
    A[Finalize scope and reporting period] --> B[Standardize BU catalog]
    B --> C[Collect and validate risk register]
    C --> D[Map risk-owning BU and impacted BU]
    D --> E[Aggregate ratings, appetite, KRIs, and actions]
    E --> F[Analyze shared and concentration risks]
    F --> G[BU owners confirm and explain trends]
    G --> H[Report, decide, and track actions]
```

## 12. Example: Aggregating Risks Across Three Business Units

An online service organization has three BUs: Digital Services, Customer Operations, and Shared Services. The risk function aggregates quarter-end risk records using a unified internal scale.

### Risk Picture by BU

| Illustrative Metric | Digital Services | Customer Operations | Shared Services |
|---|---:|---:|---:|
| Unique risks assigned as owning BU | 12 | 9 | 8 |
| Open High/Very High risks | 4 | 2 | 3 |
| Risks exceeding appetite | 2 | 1 | 2 |
| Overdue treatment actions | 3 | 1 | 2 |
| KRIs exceeding threshold | 2 | 1 | 2 |
| Risks due for review next period | 5 | 3 | 4 |

The figures above illustrate presentation only. Risk counts alone do not prove one BU has weaker governance; asset scale, criticality, operational scope, identification quality, and exposure levels must be examined.

### Identifying Shared Risk

During the review, the organization discovers all three BUs depend on the same cloud provider. A vendor outage could halt Digital Services transactions, prevent Customer Operations staff from accessing customer records, and block Shared Services from using administration tools.

The organization creates a shared risk record with Shared Services as the risk-owning BU, while linking Digital Services and Customer Operations as impacted BUs. Individual BU reports show relevant impacts; the enterprise report counts this risk ID once in unique risks and displays three BU links.

### Governance Decisions

- Require Shared Services to evaluate vendor redundancy options and test independent recovery capability.
- Require Digital Services to define alternative transaction workflows and tolerable disruption levels.
- Require Customer Operations to prepare support procedures when the platform is unavailable.
- Track one joint action plan alongside BU-specific actions.
- Escalate if test results show recovery time exceeds approved thresholds.

This example illustrates how BU aggregation clarifies accountability while preserving an enterprise-level view of a shared dependency.

## 13. Designing BU Reports and Dashboards

An effective report should provide an executive overview with drill-down capability to source records.

### Executive Overview Layer

- Unique risk counts by severity and trend.
- Number of risks exceeding appetite by BU.
- High/Very High risks and scenarios with strategic impact.
- Shared risks and vendor/platform concentration points.
- Overdue actions, expiring exceptions, and KRIs exceeding thresholds.
- Decisions, resources, and support needed from executive leadership.

### Detail Layer for BU Leaders

- Risks owned by and risks impacting the BU.
- Inherent risk, actual residual risk, and target residual risk.
- Control status, exceptions, KRIs, and treatment plans.
- Owners, deadlines, dependencies, and evidence.
- Changes compared to the prior period and root causes.

### Deep-Dive Layer for Risk/GRC

- Duplicate records, missing fields, or overdue reviews.
- Unconfirmed or obsolete BU mappings.
- Many-to-many dependencies and concentration risks.
- History of rating, owner, appetite, and decision changes.
- Data sources, aggregation methodology, and analysis limitations.

### Example Report Layout

| View | Question the Report Must Answer |
|---|---|
| Risk distribution | Which BUs have open critical risks? |
| Appetite | Which BUs have risks exceeding limits and require decisions? |
| Trends | Which changes drove risk increases or decreases? |
| Dependencies | Which risks simultaneously affect multiple BUs? |
| Controls | Which gaps keep residual risk high? |
| Actions | Who is accountable, what is overdue, and what support is needed? |

## 14. Metrics for Monitoring BU Risk Profiles

Metrics must have definitions, formulas, data sources, frequency, owners, and thresholds. Reference examples:

| Metric | Calculation / View | Meaning and Notes |
|---|---|---|
| Open High/Very High risks | Count unique risk IDs belonging to BU by current level | Tracks number of critical scenarios |
| Appetite breach rate | Risks exceeding appetite / assessed risks in BU | Must standardize denominator and handling of unassessed risks |
| Overdue action rate | Overdue action items / open action items | Reflects treatment progress, does not directly measure risk level |
| Control pass rate | Controls passing test / controls tested | Must consider sample scope and testing method |
| KRIs exceeding threshold | Number of indicators breaching threshold in period | Must tie to response and owner |
| Risk resolution time | Time from logging to treatment/closure per criteria | Analyze by severity and risk type |
| On-time review rate | Records reviewed on time / records due for review | Evaluates governance timeliness |
| Dependency concentration | Number of BUs or critical services dependent on one vendor/platform | Must define measurement method and criticality |

Do not use a single KPI to rank units without context. For example, a BU that proactively identifies risks may have more records than one that rarely reviews. Combine quantitative figures with record quality, evidence, and owner explanations.

## 15. Responsibilities and Governance Mechanisms

| Role | Responsibility in BU Risk Aggregation |
|---|---|
| BU Leadership | Accountable for the unit's risk profile, prioritizing resources, and addressing risks exceeding appetite within scope |
| Risk owner | Describe, assess, monitor, and propose responses for assigned risks |
| Asset/service owner | Confirm assets, services, scope, and business impact |
| Control owner | Provide control status, effectiveness, coverage scope, and evidence |
| BU risk coordinator | Consolidate data, coordinate reviews, and validate BU reports |
| Enterprise Risk/GRC | Maintain methodology, taxonomy, appetite, mapping rules, and enterprise aggregation |
| Information Security | Provide specialist perspective on threats, controls, and information security risks |
| Finance | Support financial impact analysis and cost allocation rules when needed |
| Executive management / Risk committee | Review trends, shared risks, out-of-authority issues, and resource decisions |
| Internal Audit | Independently evaluate suitability and effectiveness of governance and reporting |

### Review Mechanism

- BUs update the risk register periodically and upon triggering events.
- BU risk coordinators check completeness and confirm data prior to aggregation cycles.
- Enterprise Risk/GRC checks consistency across BUs and analyzes concentration points.
- BU leaders validate critical risks, exceptions, and actions needing support.
- Executive management / risk committee reviews issues exceeding appetite or having cross-unit impact.

Risk/GRC coordinates methodology and challenges data, while risk owners and BU leaders remain accountable for managing risks within their operations. Internal Audit maintains an independent assurance role.

## 16. Data Quality and Bias Control

BU aggregation can easily err if data is inconsistent or organizational changes go unrecorded.

Key checks:

- Every risk ID is unique; duplicate records are linked or merged per rules.
- Every open risk has a valid risk owner and risk-owning BU.
- Impacted BUs are recorded when cross-unit impact exists.
- BU registry includes IDs, parent-child relationships, and effective dates.
- Inherent and residual ratings use the same scales, version, and definitions.
- Actual residual risk has an assessment date and control evidence.
- Risks exceeding appetite have a treatment or escalation decision.
- Action items, exceptions, and KRIs link to the correct risk ID.
- Reports distinguish unique risks from BU links.
- Changes to owner, rating, status, or BU mapping preserve history and rationale.

### Handling Organizational Restructuring

When BUs merge, split, or transfer operations, do not simply overwrite names on all records without keeping history. Record effective dates, old BU, new BU, receiving owner, and transition rules for risk owners, action owners, appetite, and reporting. This allows transparent comparison before and after changes.

## 17. Common Biases and Pitfalls

- **Grouping only by current department:** ignoring impacted units or units owning shared controls.
- **Confusing risk owner with impacted BU:** obscuring who manages the risk and who must participate in treatment.
- **Summing rating scores:** creating meaningless totals because scales may be ordinal.
- **Double-counting shared risks:** counting one risk ID appearing across multiple BUs multiple times in enterprise totals.
- **Arbitrarily splitting losses equally:** allocating financial impact without basis or reconciliation to actual totals.
- **Comparing BUs without context:** using risk counts to rank units despite differing scale and criticality.
- **Mixing inherent, target, and actual residual risk:** making targets look like achieved results.
- **Ignoring concentration risk:** each BU shows low standalone levels while all rely on the same platform.
- **Using differing taxonomies:** classifying the same risk inconsistently across units.
- **Not updating when structure changes:** leaving risks attached to obsolete BUs or departed owners.
- **Reporting counts only:** omitting causes, evidence, actions, and needed decisions.
- **Letting dashboards replace accountability:** displaying risks without assigned confirmation or treatment.

## 18. Relationship with Frameworks and Standards

Governance frameworks and standards help organizations establish roles, methods, and unit-level risk reporting mechanisms:

- **ISO/IEC 27001** requires organizations to define roles, responsibilities, and processes for assessing and treating information security risks. BU aggregation connects management accountability with risks and controls within operational scope.
- **ISO/IEC 27005** provides guidance on information security risk management, supporting identification, analysis, evaluation, treatment, and monitoring at appropriate levels.
- **NIST Cybersecurity Framework 2.0** supports governing and identifying cybersecurity risks aligned with organizational context, objectives, assets, and dependencies; risk profiles can be aggregated by unit to support prioritization.
- **NIST SP 800-30** guides risk assessments based on threats, vulnerabilities, likelihood, and impact; assessment outputs serve as inputs for BU aggregation.
- **COBIT** helps align IT governance and management goals with enterprise objectives, accountability, and performance monitoring.

These frameworks do not prescribe a single formula for combining risks across BUs. Organizations must define unit structures, mapping rules, aggregation methods, appetite, and rules for handling shared risks suited to their operating model.

## Conclusion

Risk aggregation by business unit helps organizations understand risks tied to each BU's objectives, assets, accountability, and operations, while detecting shared risks and concentration points at the enterprise level. Meaningful aggregation requires standardizing the BU registry, distinguishing owning units from impacted units, applying unified assessment methods, and preserving links to source risk records.

Reports should combine risk rating distributions, appetite comparisons, exposure levels, control effectiveness, actions, KRIs, and dependencies. Do not mechanically sum ordinal scores or double-count shared risks. With consistent data, clear ownership, and traceable evidence, BU leaders and executive management can prioritize resources, address gaps, and oversee information security risks aligned with business objectives.
