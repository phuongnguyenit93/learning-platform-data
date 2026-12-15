# Percentage of Data with a Clear Purpose

An ordering application collects email addresses to send transaction confirmations, phone numbers to support delivery, and interaction history to troubleshoot errors. Over time, the product adds analytics SDKs, partner data exports, and new API fields. The development team may still be able to explain the purpose of a few major fields, yet nobody is sure why certain device identifiers and behavioral events are collected, who uses them, or when they must be deleted. Without measurement, "process data only for specified purposes" easily becomes an unverifiable promise.

**Percentage of data with a clear purpose** is a governance metric indicating how many **personal data-use units** within a chosen scope have a specifically described processing purpose, an accountable owner, and confirmation that it matches how the data is actually used. The metric helps uncover ambiguities in the data inventory, prioritize processing reviews, and track improvement effectiveness.

In the **Measurement and Improvement** chapter of the **Data Protection and Privacy** module (`SECURITY_DATA_PROTECTION_PRIVACY`), this KPI connects directly to **purpose limitation**, **data minimization**, transparent notice, sharing management, retention/deletion, data subject rights, **Privacy by Design**, and PIA/DPIA. A high percentage is a useful governance signal, **but it does not by itself prove that every processing activity is lawful, necessary, or secure**.

After completing this lesson, learners can:

1. Define the metric and choose auditable measurement units, denominators, and numerators.
2. Distinguish a "documented" purpose from a purpose that is **clear, verified, and still valid**.
3. Calculate the KPI using examples, including data of unknown origin, multi-purpose processing, and third-party flows.
4. Design a data inventory, validation rules, dashboards, and evidence-verification mechanisms.
5. Interpret metric limitations accurately and execute a continuous improvement loop.

## 1. Why Measure Purpose Clarity?

A clear purpose answers critical operational questions:

- **Collection:** is this field genuinely needed for the specified feature?
- **Use:** which services are allowed to use the field and for which specific tasks?
- **Sharing:** does an API, SDK, vendor, or partner receive data to fulfill the specified purpose?
- **Transparency:** do explanations given to users reflect the processing actually occurring?
- **Retention:** when the purpose ends, can the system determine whether to delete, anonymize, or apply a valid retention exception?
- **Rights execution:** when a user objects or changes choices where applicable, is it clear which flows must stop or update?
- **Impact assessment:** is there enough information to analyze necessity, proportionality, and risks to individuals?

For example, a `device_id` field in an SDK might be broadly explained as "for app operation." That wording does not let an audit team determine whether it is needed for crash diagnostics, performance analysis, behavioral advertising, or cross-app tracking. **When purpose is vague, accompanying controls are hard to place accurately**.

### What the KPI Measures and Does Not Measure

| What the Metric Reflects | What the Metric Does Not Prove |
|---|---|
| Coverage of auditable purpose assignment across flows using personal data. | Presence of a valid legal basis/condition for each purpose under applicable law. |
| Completeness and currency of purpose records, owners, and reconciliation evidence. | That every collected field is truly necessary, proportionate, or fairly used. |
| Systems or vendors with gaps in purpose descriptions. | That users received proper notice or gave valid choice/consent where required. |
| Data governance improvement trend across periods using consistent measurement. | That data is already secured, shared per permissions, deleted on time, and free of residual risk. |

Therefore, this is a **leading governance KPI** for improving purpose management; it must be reviewed alongside minimization, rights execution, retention, sharing metrics, and audit findings.

## 2. Choosing the Right Unit of Measurement Is the Hardest Part

If you only ask "how many data fields have an attached purpose?", the same email address may be used for order confirmation, support, and marketing. One row stating "email: for sales" hides reuse for other purposes.

In this lesson, the **recommended standard measurement unit** is a *data-use unit*, identified by:

> **A clearly identified field or data group × a specific processing activity/usage flow × a system or recipient, within assessment scope.**

Examples:

| Unit ID | Field / Data Group | Activity and Consumer | Purpose to Verify |
|---|---|---|---|
| `U-001` | Customer email | Send order confirmation by Order Service | `send_order_confirmation` |
| `U-002` | Customer email | Send marketing messages by Marketing Service | `send_marketing_messages` |
| `U-003` | Customer email | Look up to handle support tickets by Support Service | `handle_customer_support_request` |
| `U-004` | Device ID | Third-party SDK sends telemetry | Not clearly specified |

The first three rows all use email but **must not be merged into one row**: purpose, recipient, processing conditions, and retention periods may differ. Conversely, `U-004` must not be split into multiple "purposed" records just to inflate numbers.

The **unit key** must be stable and independent of whether a purpose has been filled in. You can use `asset_id + field_id + processing_activity_id + recipient_or_system_id`. Making `purpose_code` a required part of the key risks dropping unpurposed activities from the denominator, artificially inflating the KPI.

### Other Valid Measurement Units

| Approach | Pros | Limitations |
|---|---|---|
| **By data field** | Easy to start from schemas and data catalogs. | Does not distinguish one field used for multiple purposes. |
| **By activity/usage flow (data-use unit)** | Clearly binds field, purpose, system/recipient, and accountability; chosen as primary KPI here. | Requires complete flow mapping and deduplication rules. |
| **By dataset** | Useful at the asset-governance level. | A large table may hold unpurposed fields yet still be marked "described." |
| **By record** | Suits certain record-lifecycle problems. | Huge volumes of homogeneous records can drown out low-volume sensitive processing. |
| **By number of subjects** | Useful for assessing impact scale. | Does not directly reflect purpose documentation quality per flow. |

Do not mix these units in the same numerator/denominator. If an organization adopts another unit, **rename the metric, publish the definition, and keep consistency across periods**.

## 3. When Is a Purpose Considered "Clear"?

Never count any arbitrary text entry in the numerator. A purpose is **clear and verifiable** when it satisfies all agreed operational criteria simultaneously:

1. **Specific:** describes the processing action and intended value—not broad phrases like "improve experience," "for business," or "for analytics."
2. **Bound to data and activity:** specifies which field/data group is used, for which processing step, and by which system/recipient.
3. **Accountable owner:** a business/data owner with authority to confirm the purpose and respond when the flow changes.
4. **Necessity rationale:** explains why the data is needed for the purpose or why less-data alternatives are unsuitable; can link to an assessment/PbD record.
5. **Formally confirmed:** active approval status, date/version, reviewer, and reference documentation.
6. **Matches live operations:** running payloads, schemas, APIs, SDKs, workflows, and recipients do not contradict the recorded purpose.
7. **Still valid:** not superseded by a new design, usage flow, or recipient without re-review.

This produces two reporting tiers:

- **Tier A – Documented:** has code, description, mapping, and owner; may not be fully verified yet.
- **Tier B – Clear and verified:** satisfies all criteria above with valid evidence. **Tier B forms the numerator of the primary KPI** in this lesson.

A separate compliance layer may examine legal grounds, consent, notices, agreements, and retention, yet **never equate** the clear-purpose KPI with legal compliance. Those items must be assessed in parallel per applicable jurisdiction and active policy.

### Comparing Vague vs. Improved Purposes

| Vague | Clearer and Verifiable |
|---|---|
| "Improve product" | "Record screen load times and pseudonymized error codes to detect buggy app versions; received only by Ops team; retained for approved period." |
| "Use customer data for operations" | "Use shipping address of active orders to generate waybills and transfer to approved carrier." |
| "Behavioral analytics" | "Count search feature invocations by app version to diagnose UX failures; do not collect free-text query contents unless needed." |
| "Ensure security" | "Store failed login events, timestamps, and pseudonymized account IDs to detect login attacks." |
| "AI research" | "Evaluate response quality using an approved synthetic dataset; do not automatically feed real user conversations into training data." |

Long descriptions do not equal high quality. What matters is being **precise enough to determine what data may be processed, who uses it, for how long, and under what limits**.

## 4. Formula, Denominator, and Numerator Definitions

In a defined measurement period:

\[
\text{Clear Purpose Rate (\%)} =
\frac{\text{Personal data-use units with verified purpose}}{\text{Total active personal data-use units in scope}} \times 100
\]

**Denominator:** all active personal data-use units in scope, **including** those missing a purpose, having a vague purpose, missing an owner, using SDK data, processors, analytics copies, and flows with unfinished assessments. If scope includes pseudonymized data still linkable to individuals, count it per the appropriate classification. Activities suspected of containing personal data but not yet classified must be tracked as **unclassified** and never silently dropped from reports.

**Numerator:** units in the denominator satisfying the entire defined *verified* criteria, with approval trail, evidence source, and validity timestamp.

**Excluded from denominator:** units proven not to process personal data within scope, activities permanently retired before the assessment period, or assets outside published scope. Exclusions require rationale, an approver, and reviewability; never exclude unpurposed data merely because collection was unapproved.

### Boundary and Anti-Double-Counting Rules

- **One data-use unit has one canonical ID**, even if referenced across multiple catalog tables, repositories, or tickets.
- **One field for two distinct consumers/purposes:** create two units when they represent two distinct usage flows.
- **Purely technical intermediate pipelines:** do not necessarily create extra units at every infrastructure hop; split only when activity, recipient, or purpose accountability differs. Write this rule before setting the baseline.
- **Multiple purposes on one flow:** split into bounded activities where possible. If inseparable, count as passing only when **all active purposes** are clarified, approved, and verified; one valid purpose cannot cover another vague purpose.
- **Vendor data transfers:** examine both the organization's sending purpose and the recipient's processing limits. "Vendor processes under contract" does not itself specify a clear purpose.
- **Retirement:** remove only with evidence the flow actually stopped and is recorded historically, not merely because a product team states "no longer used."

### Calculation Example

The measurement team inventories **120 personal data-use units** within a product's scope:

| Status | Units | Counted in Numerator? |
|---|---:|---|
| Specific purpose, owner, necessity rationale, and operational evidence verified | 84 | Yes |
| Purpose and owner documented, verification incomplete | 18 | No |
| Missing purpose or unclear consumer | 12 | No |
| Overly generic, expired, or conflicting with actual flow | 6 | No |
| **Total** | **120** | **84** |

Therefore:

\[
\frac{84}{120} \times 100 = 70\%
\]

The Tier A **documented purpose rate** might be `(84 + 18) / 120 = 85%` if other rows fail; while the **verified clear-purpose rate** is **70%**. Reporting both side by side highlights the 15 percentage points awaiting verification rather than claiming 85% completion.

**Accurate interpretation:** within the defined scope and point in time, 70% of data-use units meet the "clear, verified" definition. One cannot claim "70% of all customers' personal data is processed lawfully" or "only 30% has risk."

## 5. Designing Data Sources for Measurement

A reliable measurement system should connect the **processing activity register**, **data catalog**, **data flow diagrams**, **purpose registry**, **approval records**, and **operational evidence**. Illustrative schema fields:

| Governance Field | Explanation |
|---|---|
| `use_id` | Stable ID of a data-use unit; independent of purpose. |
| `asset_id` / `field_id` | System, table, API, or event and field/data group. |
| `processing_activity_id` | Actual action: collect, read, report, share, store, delete, infer, etc. |
| `recipient_or_system_id` | Service, team, or third party executing/receiving data. |
| `data_subject_category` | Subject group: customers, employees, children, etc., when distinction is needed. |
| `personal_data_class` | Category and sensitivity tier per classification policy. |
| `purpose_codes` / `purpose_description` | Specific purpose from a standardized purpose registry. |
| `business_owner` | Person/team accountable for updating and confirming purpose. |
| `necessity_rationale_ref` | Document explaining why this data is needed instead of less-data options. |
| `approval_status` / `policy_version` | Purpose approval status and version. |
| `evidence_ref` | Link to protected verification evidence from real flows. |
| `last_verified_at` / `last_changed_at` | Reconciliation and system-change timestamps. |
| `lifecycle_state` / `scope_status` | Active, retired, scope status, justified exceptions. |
| `purpose_quality_status` | `verified`, `documented_only`, `missing`, `ambiguous`, `stale`, or `conflict`. |

References to legal grounds/conditions, transparent notices, retention, recipient contracts, data rights, and DPIAs can be added. Still, **populating metadata fields does not prove accuracy**; reconciliation against actual operations is mandatory.

### Example of One Data-Use Unit

```yaml
use_id: U-0042
asset_id: mobile_telemetry_event
field_id: app_error_code
processing_activity_id: collect_and_aggregate
recipient_or_system_id: operations_monitoring_service
data_subject_category: app_users
personal_data_class: potentially_linkable_event
purpose_codes:
  - diagnose_app_failures
purpose_description: >
  Aggregate error codes by app version to detect
  incidents affecting user experience.
business_owner: mobile_operations_team
necessity_rationale_ref: MIN-DATA-042
approval_status: approved
policy_version: PURPOSE-2026-03
evidence_ref: EVIDENCE-042
last_verified_at: "2026-11-20"
last_changed_at: "2026-11-10"
lifecycle_state: active
purpose_quality_status: verified
```

Field names and reference codes are **illustrative formats an organization may define**, not legal standards or official syntax for any catalog tool. Never use real personal data in examples, training reports, or test exports.

## 6. Gathering Complete Data Before Computing Rates

Reports are skewed if the catalog contains only fields declared by product teams. To check denominator completeness, inspect multiple sources:

1. **Source systems:** database schemas, web/mobile forms, API requests/responses, event brokers, file uploads.
2. **Processing flows:** ETL/ELT, data warehouses, reports, support systems, search tools, caches, queues, backups.
3. **Third parties:** analytics SDKs, ads, crash reporting tools, AI platforms, cloud, payment partners, and support vendors.
4. **Operational reality:** connector configs, change logs, audit findings, data exports, minimized technical logs.
5. **Business sources:** product owners, data owners, procurement, customer support, privacy/legal, and catalog governance teams.

There is no need to pull full personal records into the measurement store. You can inspect **metadata**, structures, network traffic on test accounts, or aggregate statistics with properly granted permissions.

### Two Companion Metrics for Reliability

Achieving 100% purposed fields in a catalog is easy if the catalog misses many fields. Therefore also report:

**Inventory coverage:**

\[
\text{Coverage} =
\frac{\text{Expected units inventoried and reconciled}}{\text{Total units discovered within inspection scope}} \times 100\%
\]

**Verification freshness:**

\[
\text{Freshness} =
\frac{\text{Verified units with still-valid evidence}}{\text{Units ever verified}} \times 100\%
\]

Use these two formulas only with clear criteria for "discovered," "expected," "still valid," and the inspection period. Never assume undiscovered flows equal 0 if source discovery capability is untested. Activities with unknown data classification must be tracked separately.

**Example:** a report showing 98% verified purposes while reconciling only 65% of SDKs and data pipelines is less trustworthy than a 90% report with near-complete reconciliation coverage, at the same risk level.

## 7. Purpose Quality Verification Workflow

```mermaid
flowchart TD
    A[Discover data-use flows] --> B[Create unit ID and classify]
    B --> C{Has purpose, owner, and mapping?}
    C -- No --> D[Missing / needs completion]
    C -- Yes --> E{Specific description and necessity rationale?}
    E -- No --> F[Ambiguous / request clarification]
    E -- Yes --> G{Approved and still valid?}
    G -- No --> H[Pending / stale]
    G -- Yes --> I{Matches actual processing flow?}
    I -- No --> J[Conflict / needs investigation]
    I -- Yes --> K[Verified / count in numerator]
    D --> L[Assign owner and actions]
    F --> L
    H --> L
    J --> L
    K --> M[Monitor changes and re-verify]
```

Sample verification steps per unit:

1. Identify **personal data** in context, including indirect identifiers or linkable data.
2. Compare purpose against actual activity, actual recipients, and current notices/policies.
3. Read the necessity rationale to see if less data could still achieve the goal.
4. Verify the owner, approval decision, timeframe, scope, and version.
5. Inspect minimized schema/SDK/API/queue/log evidence rather than relying solely on self-attestation.
6. If data serves multiple purposes, verify each activity is explicitly documented without hiding a new purpose.
7. Record status and action items; never default gaps to passing.

A `verified` outcome must carry a **version/timestamp** or expiration trigger. Changes to purpose, recipients, fields, collection method, or retention may require immediate re-review even before the scheduled cycle.

## 8. Calculating the KPI from Governance Data and Illustrative SQL

Once the catalog standardizes units and statuses, periodic calculation can run against an approved inventory table. Crucially, **calculation logic must match policy**; syntactically valid SQL does not guarantee complete source data.

Suppose `privacy_data_uses` holds one row per data-use unit with columns: `use_id`, `in_scope`, `lifecycle_state`, `purpose_quality_status`, `business_owner`, `approval_status`, `last_verified_at`, and `evidence_ref`. Here, `purpose_quality_status = 'verified'` is set only by the preceding purpose-and-evidence verification workflow.

```sql
WITH active_scope AS (
  SELECT
      use_id,
      purpose_quality_status,
      business_owner,
      approval_status,
      evidence_ref,
      last_verified_at
  FROM privacy_data_uses
  WHERE in_scope = TRUE
    AND lifecycle_state = 'active'
),
quality_flags AS (
  SELECT
      use_id,
      CASE
        WHEN purpose_quality_status = 'verified'
         AND business_owner IS NOT NULL
         AND approval_status = 'approved'
         AND evidence_ref IS NOT NULL
         AND last_verified_at IS NOT NULL
        THEN 1 ELSE 0
      END AS is_verified
  FROM active_scope
)
SELECT
    COUNT(*) AS total_active_uses,
    COALESCE(SUM(is_verified), 0) AS verified_uses,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COALESCE(SUM(is_verified), 0) / COUNT(*), 2
      )
    END AS verified_purpose_rate_pct
FROM quality_flags;
```

**Query assumptions:**

- `use_id` is enforced unique by creation workflows or DB constraints; otherwise deduplicate at the source before calculating. Never fix duplicates by dropping "hard" rows.
- `verified` status comes from the verification step, **not merely because a description field is non-empty**.
- Evidence validity expiration rules must be enforced during status assignment or added to the query per policy; checking `last_verified_at IS NOT NULL` alone does not catch stale evidence.
- Zero denominators return `NULL` or a **cannot compute** status—never display 100%.
- Do not use this SQL to determine legal basis; compliance assessments must be conducted separately.

### Query to Surface Non-Passing Causes

```sql
SELECT
    COALESCE(purpose_quality_status, 'unclassified') AS quality_status,
    COUNT(*) AS use_count
FROM privacy_data_uses
WHERE in_scope = TRUE
  AND lifecycle_state = 'active'
GROUP BY COALESCE(purpose_quality_status, 'unclassified')
ORDER BY use_count DESC;
```

A tool returning only "70%" does not show how to fix it. Breaking down by status, sensitive data categories, systems, owners, and causes directs remediation to the right priorities.

### Pre-Publication Reconciliation Checks

1. **Key check:** every data-use flow has a stable ID without duplicates in the same period.
2. **Classification check:** `unknown` or `unclassified` rows are not filtered out of the denominator for missing owner or purpose.
3. **Scope check:** live activities, including third parties, are covered per published rules.
4. **Version check:** KPI figures carry cutoff time, approval date, and catalog version.
5. **Change check:** transitions from `active` to `retired` have stop-use evidence and an audit trail.
6. **Discovery check:** reconcile schemas and live flows against the catalog to catch data missing from the denominator.

## 9. Designing Dashboards That Drive Decisions

A useful dashboard answers: **what is the rate, how reliable is it, where are the gaps, are we improving or regressing, and who is accountable?**

### Sample Dashboard Table

| Period (Illustrative) | In-Scope Units | Verified | Primary KPI Rate | Documented, Unverified | Missing / Vague / Conflicting |
|---|---:|---:|---:|---:|---:|
| August | 100 | 62 | 62% | 19 | 19 |
| September | 108 | 73 | 67.6% | 18 | 17 |
| October | 115 | 79 | 68.7% | 20 | 16 |
| November | 120 | 84 | 70% | 18 | 18 |

These figures are completely synthetic for illustration. Denominator growth from 100 to 120 may mean the system discovered previously uninventoried flows, **not necessarily that the organization started processing 20 new data types**. Record reasons for scope changes and comparability impacts.

### Recommended Analytical Breakdowns

- **By system/owner:** API, mobile, data warehouse, support, HR, vendors; clearly name owning teams.
- **By sensitivity:** children's data, health, location, financial, inferred data, and standard categories.
- **By processing activity:** collection, internal use, sharing, analytics, AI training, exports, retention.
- **By recipient:** internal, partners, SDKs, subprocessors, other transfer flows.
- **By condition:** missing purpose, generic purpose, missing owner, missing necessity rationale, pending approval, stale evidence, drift from reality.
- **Over time:** KPI trend, newly discovered flows, gap closure time, recurring findings.

Allow viewers to drill down from summary rates to **unit IDs, owners, failure reasons, and remediation deadlines**, without automatically exposing raw personal data to everyone. Executive reports typically need only metadata and aggregates.

### Do Not Let Overall Rates Hide High-Risk Groups

Suppose a product hits **95%** because 950/1,000 units are verified—yet the 50 failing units involve precise location, children's data, or external vendor sharing. A high overall rate does not make those gaps less critical.

Supplement with:

| Sub-Metric | Meaning |
|---|---|
| **Verified rate for high-risk groups** | Verified purpose rate specifically for sensitive/high-impact data flows. |
| **Unpurposed high-risk flow count** | Investigation priority signal not diluted into the global average. |
| **Source/SDK inventory coverage** | Trustworthiness of the denominator and catalog. |
| **Post-change purpose invalidation rate** | Ability to catch drift between documentation and live systems. |
| **Time to remediate failing statuses** | Efficiency moving from detection to root-cause resolution. |
| **Rate of flows reduced or stopped** | Shows whether improvements cut actual processing surface or merely add metadata. |

Risk weights may help **prioritize work**, but never secretly alter the primary KPI's numerator/denominator. If publishing a weighted score, disclose the methodology and use a distinct name to avoid confusion.

## 10. When Is the KPI Trustworthy?

A KPI has value only when its **definition, source data, verification procedure, and limitations** are published.

### Quality Criteria

| Property | What to Check |
|---|---|
| **Completeness** | Are all systems, SDKs, data stores, third parties, and unclear activities in scope? |
| **Accuracy** | Do approved purposes match data actually traversing APIs, events, telemetry, and jobs? |
| **Consistency** | Do all teams use the same unit keys, status names, classifications, and thresholds? |
| **Timeliness** | Does a product change trigger status re-review before the next calculation? |
| **Traceability** | Can a verified result link back to evidence, owner, decision, version, and check timestamp? |
| **Reproducibility** | Can cutoff figures be recomputed with the same sources, logic, and output? |
| **Confidentiality** | Do dashboards/evidence avoid exposing personal data or sensitive system internals? |

### Pitfalls That Produce Vanity Numbers

1. **Narrow denominator:** measuring only fields already in catalog tables while ignoring APIs, SDKs, logs, or new flows.
2. **Generic entries:** filling every row with "improve service," making actual use unknowable.
3. **Rubber-stamp approval:** data owners bulk-approving without inspecting actual behavior.
4. **Ignoring secondary purposes:** a field initially collected for delivery gets reused by analytics without a new usage row.
5. **Missing staleness:** data moves to a new vendor while the old mapping keeps its `verified` label.
6. **Excluding hard items:** moving unpurposed rows to "out of scope" or "unmeasured backlog" without basis.
7. **Looking good by halting discovery:** stopping discovery makes the rate look high even as the product changes.
8. **Single-number reporting:** ignoring sensitive data, affected subjects, and systemic gaps.

A sound measurement program incentivizes **eliminating unnecessary flows and clarifying accountability**, not filling in labels to hit a KPI.

## 11. Selecting Targets and Improvement Thresholds

No fixed clear-purpose percentage is universally recognized by all laws, standards, or organizations as a safe threshold. Governance targets must reflect risk, inventory capability, system scope, actual obligations, and verifiable timelines.

### Target-Setting Method

1. **Measure baseline:** lock scope, methodology, denominator, and initial verified rate; document source data gaps.
2. **Segment by risk:** units involving sensitive data, children, behavioral tracking, third-party transfers, or high impact must come first.
3. **Set period improvement targets:** specify target rates/volumes while **never increasing risk** just to hit numbers.
4. **Set guardrails:** prevent new activities from starting personal data processing without appropriate purpose evaluation and approval.
5. **Integrate into change management:** new fields, purposes, or recipients must update the catalog and pass verification at or before release.
6. **Recalibrate periodically:** as inventory expands, update baselines to understand trends; state reasons and avoid unadjusted comparisons across mismatched periods.

**Purely illustrative internal target example:** raise verified rate from 70% to 85% over two quarters, while requiring **all identified high-risk flows to be prioritized before new releases**, and raise inventory coverage from 80% to 95%. These levels are **not legal standards** or one-size-fits-all recommendations.

In practice, addressing 6 sensitive data units shared outside purpose can matter far more than adding descriptions to 30 low-risk fields. Quantitative targets must never override safety priorities.

## 12. Actions When Unpurposed Data Is Found

Do not merely ask teams to "fill in descriptions." Distinguish each cause and action:

| Failing Cause | Action Needed | Example Closure Evidence |
|---|---|---|
| Nobody knows who owns the flow. | Assign temporary owner to investigate; trace pipelines, code, and contracts. | Confirmed owner and complete flow map. |
| Data exists without real business need. | Consider halting collection, deleting per applicable rules/conditions, and controlling copies. | Schema/config change, stop-sending verification, legacy data plan. |
| Purpose description is overly broad. | Decompose tasks, data categories, recipients, and usage conditions. | Specific purpose code, approval, matching flow evidence. |
| Field reused for a new purpose. | Split flows, evaluate necessity, legal grounds/conditions, and transparency. | Change record, decision, updated related controls. |
| Purpose documented but recipient unknown. | Inspect SDKs, vendors, contracts, and data transfers. | Recipient catalog, live flow config, approved scope. |
| Missing operational evidence. | Run controlled minimal checks, update evidence. | Independent check result and active version. |
| Old purpose no longer fits product. | Re-evaluate, modify, or stop processing; update retention/deletion and notices. | Decision log, rollout result, and verification. |
| Data persists in caches, logs, or secondary copies. | Define separate storage purpose, accountability, retention; curb excess copying. | Copy inventory, retention, and case-specific deletion tests. |

**Safety note:** discovering an unpurposed flow—especially one carrying risk of harm—may require **triggering immediate assessment and temporary safeguards** (such as halting collection or sharing) per authority. Updating a catalog entry does not fix ongoing out-of-purpose processing.

### PDCA Improvement Cycle

```mermaid
flowchart LR
    A[Plan: scope, criteria, baseline] --> B[Do: inventory and verify]
    B --> C[Check: measure KPI, check sources and risk]
    C --> D[Act: minimize data, fix purposes and controls]
    D --> E[Verify effectiveness, close findings]
    E --> A
```

In practice, the cycle does not end at raising a percentage: unnecessary data must be **removed from processing flows in a controlled manner**, while the system continues measuring and verifying changes.

## 13. Assigning Accountability and Integrating into SDLC

If the KPI belongs only to data governance without tying to product decisions, every measurement cycle may rediscover the same gaps.

| Role | Expected Responsibilities |
|---|---|
| **Product / Business Owner** | Define specific purpose, necessity, use cases, and whether processing continues. |
| **Data Owner / Data Steward** | Maintain catalog, classification, mappings, metadata quality, and change controls. |
| **Engineering / Architecture** | Bind fields, APIs, events, and consumers to purposes; retire excess flows; supply execution evidence. |
| **Privacy / DPO (if any)** | Set criteria, assess impacts and risks, oversee subject rights and process alignment. |
| **Legal / Compliance** | Review legal/contractual requirements and conditions, separating voluntary controls from mandatory duties. |
| **Security / Audit** | Reconcile reality, audit access and recipients, verify evidence, surface drift. |
| **Vendor Owner / Procurement** | Govern vendor receiving/processing purposes, SDK changes, and contract duties. |
| **Executive Leadership** | Set targets, allocate resources, resolve conflicts, and address unresolved critical risks. |

### Making Purpose Mapping a Design Gate

For changes involving personal data, the process can require:

1. Creating or updating a **data-use unit** when adding fields, endpoints, events, SDKs, or recipients.
2. Selecting an approved purpose or proposing a new one with a specific description.
3. Attaching owner, required evidence, data classification, access permissions, and retention rules.
4. Assessing processing conditions, transparency, and PIA/DPIA if the activity introduces relevant requirements.
5. Automating checks for required metadata fields and reviewing changes affecting purpose.
6. Post-deployment, reconciling runtime behavior and feeding results into the next KPI run.

For example, in pull-request checks, a warning can trigger when an API response adds `birthDate` without the design explaining the processing activity and purpose. Lint rules **detect only missing declarations**; accountable reviewers must still assess whether collecting birth dates is truly necessary, whether valid processing conditions exist, and what risks require mitigation.

## 14. Practical Scenario: Education App Expanding Analytics

**Context:** an education app catalogs 80 data-use units involving profiles and learning progress. Initially most fields have documented purposes: student ID to display classes, progress to save lessons, guardian email for operational contact. An update adds an analytics SDK and events carrying device IDs, interaction timestamps, search queries, and student segmentation capability.

### Step 1 — Check Subjects and Scope

Users may include children, so privacy impacts must be evaluated with heightened care: search queries, learning behavior, and inferred segments can reveal a child's abilities, interests, or circumstances. The inventory team must inspect live SDK traffic, not merely declared fields.

### Step 2 — Lock KPI Data

After review, 20 new or previously uncataloged usage flows are found. A total of **100 active units** enter scope under identical keys/criteria.

| Status After Assessment | Units |
|---|---:|
| Purpose verified with evidence | 68 |
| Documented purpose, verification incomplete | 17 |
| Exact purpose, owner, or recipient unknown | 9 |
| Generic purpose or conflicting with live flow | 6 |
| **Total** | **100** |

**KPI = 68/100 = 68%.** Do not report 85% simply because 17 rows have unverified descriptions; nor keep the old denominator of 80 to report a higher percentage.

### Step 3 — Investigate and Compare Options

For `search_query` and `device_id` sent to the SDK, the team must ask:

- Is the specific business goal diagnosing search errors, measuring load speed, or profiling children for ranking?
- Can **aggregated search counts** or error codes replace full query strings?
- Does the SDK/processor collect extra identifiers, device attributes, or reuse data for other purposes?
- Have processing conditions, transparent notice, children's data requirements, access control, and retention been evaluated?
- If a user changes permissions/choices where applicable, does the system stop the corresponding flow?

### Step 4 — Improvement Decision

The team decides to stop sending free-text query contents and unnecessary device IDs, convert performance telemetry to aggregate metrics, and retain only events genuinely needed for reviewed purposes. Remaining purposes are confirmed by data owners, with notices and processor governance updated per process.

Inactive units are **retired with evidence**; remaining active units are **verified after live inspection**. Because the denominator changed, the report presents retired counts, newly added counts, status transitions, and the new KPI—not just a single percentage.

### Step 5 — Post-Release Verification

Test SDK traffic with synthetic data; inspect APIs/events, logs, access permissions, recipient configurations, and deletion tasks. Reconcile with the catalog and update impact assessments if needed. If checks fail, keep the purpose unverified and open remediation tasks.

**Key takeaway:** a good KPI drives **elimination of unnecessary data**, not merely slapping "for product improvement" labels onto unclear rows.

## 15. Reading Trends and Communicating Results

Suppose the rate drops from 80% to 72% after one period. There are at least three possibilities:

- **Better inventorying:** more previously unrecorded flows were discovered, expanding the denominator. The organization now sees previously hidden risk.
- **Weaker governance:** the system shipped new purposes/SDKs without mapping and approval.
- **Stricter verification criteria:** rows previously counted for "having a description" now require live operational proof, lowering the numerator.

These three cases mean very different things. Reports should include a **variance bridge** (*KPI bridge*):

| Driver of Change | What to Disclose |
|---|---|
| Newly discovered units added | Count, discovery source, risk, and accountability. |
| Units moving from missing → verified | Count, evidence, and quality checks. |
| Verified units losing status | Whether due to system change, expired purpose, or discovered error. |
| Units retired | Evidence of stopped flow and policy handling of legacy data. |
| Definition or scope change | Prior-period comparability; whether baseline restatement is needed. |

**Do not sugarcoat trends.** A KPI dip from uncovering missed data can represent progress in transparency; yet unclear flows still demand action, especially if sensitive data goes to external recipients.

In executive reporting, a better explanation than "KPI dropped 8 percentage points" is:

> "The rate of data-use units with verified purposes reached 72% this period. The decrease primarily reflects onboarding 24 SDK flows into the inventory and uncovering unapproved purposes. Mobile and Privacy teams have a plan to verify each flow, prioritizing sensitive data; activities lacking valid purposes must be evaluated for suspension."

This example illustrates report structure only, not real data from any organization.

## 16. KPI Implementation Checklist

- [ ] Defined clear name, objective, and **unit of measure** (field, data-use unit, or other).
- [ ] Defined scope, cutoff period, systems, recipients, and applicable data subjects.
- [ ] Denominator includes flows missing a purpose or under verification; exclusions have rationale and evidence.
- [ ] Every unit has a stable ID independent of the purpose field, with deduplication rules.
- [ ] Separate criteria for **documented** and **verified**, avoiding counting generic descriptions as passing.
- [ ] Numerator requires specific purpose, owner, necessity rationale, approval, and still-valid live reconciliation.
- [ ] Policies cover multi-purpose fields and third-party recipient flows.
- [ ] Checks cover inventory coverage, evidence freshness, and off-catalog sources.
- [ ] KPI is not treated as a conclusion on legal basis, necessity, security, or legal compliance.
- [ ] Data is broken down by sensitivity, system, owner, activity, recipient, and failure reason.
- [ ] Dedicated triage workflow exists for sensitive/high-impact flows and temporary suspension when needed.
- [ ] Dashboard includes trends, variance bridge, evidence gaps, and linked actions.
- [ ] Plans exist to reduce collection, fix purposes, halt sharing, or handle unnecessary legacy data.
- [ ] Purpose mapping checks are embedded in SDLC, change reviews, and runtime re-verification.
- [ ] Assignees, deadlines, closure evidence, and recurrence monitoring are in place.
- [ ] Reporting uses metadata/appropriate aggregates, avoiding new raw personal data stores solely for measurement.

### Self-Check Questions

1. Why does merely counting fields with a purpose string in a catalog easily produce a misleading KPI?
2. How should an email field used for order confirmations, support, and marketing appear under this lesson's primary measurement unit?
3. Given 120 units—84 verified, 18 documented but unverified, and 18 missing or vague—what is the primary KPI?
4. If an organization adds 30 SDK flows to the denominator, why can the rate drop even as inventory work improves?
5. What is the difference between a "clear purpose" and "all processing conditions are lawful"?
6. If sensitive flows with unclear purposes make up only 3% of the total, can they be deferred simply because the overall KPI is high?
7. Why track retired units with evidence rather than simply deleting rows from the catalog?
8. Is a dashboard showing 100% verified trustworthy if it lacks data from SDKs and third-party exports?

**Percentage of data with a clear purpose** turns purpose limitation into accountable measurement and improvement. The metric is valuable when the denominator reflects live processing flows, the numerator demands a specific verified purpose, exceptions are stated explicitly, and gaps lead to action. The ultimate goal is not an attractive number, but that **every use of personal data has a clear reason, necessary scope, accountable owner, and verifiable safeguards**.
