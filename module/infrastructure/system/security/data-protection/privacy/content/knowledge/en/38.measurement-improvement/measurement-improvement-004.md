# Percentage of Unused Data Fields

## 1. Why Measure Unused Data Fields?

Applications and data platforms steadily accumulate fields: initially added for a feature, then propagated into APIs, databases, analytics events, logs, data warehouses, search tools, and exports. As products evolve, some fields stop serving any specified purpose yet continue to be collected, copied, or retained. **Percentage of unused data fields** is a metric that helps organizations detect this accumulation so they can prioritize **minimizing collection and retention of personal data**.

For example, a booking form once collected **occupation** to generate periodic reports. The reporting feature was retired and no process needs occupation anymore, yet the app still prompts users for it, the API still transmits it, and the database still stores it. Even though the field no longer appears in the UI, the organization is still processing information that may no longer be necessary.

In the **Measurement and Improvement** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, this metric supports **Privacy by Design** across the personal data lifecycle: clear purpose specification, minimal collection, transparency, data subject rights protection, sharing limitation, retention and deletion, and privacy impact assessment where needed.

After completing this lesson, learners can:

1. Clearly define **"data field," "used," "unused," "unverified," and "required retention exception."**
2. Compute the rate with reproducible numerators, denominators, and observation windows without equating missing evidence with non-use.
3. Gather signals from data catalogs, code, queries, APIs, event schemas, data lineage, contracts, and owners without creating new PII leakage channels.
4. Analyze cases where data is rarely accessed yet still has a valid purpose, retention obligation, or investigative value.
5. Build plans to stop collection, narrow access, halt replication, set retention limits, execute controlled deletion, and verify outcomes.
6. Report results via dashboards showing **coverage, sensitivity levels, and measurement limits**, rather than using a single percentage to claim full compliance.

## 2. Concepts to Align Before Measuring

### 2.1. What Unit Is a "Data Field"?

A field can be:

- A table column or document/collection attribute.
- An API request/response property.
- A property in analytics events, message queues, or telemetry.
- A field in a CSV file, export, or partner system.
- A derived field computed from multiple values, such as **risk_score** or behavioral segments.
- Metadata such as installation ID, IP, request ID, location, or granular timestamps when linked to an individual.

**Counting units must be consistent:** a common choice is a **field instance**—one field within a specific data contract or dataset, bearing a **stable `field_id`**. For example, **email** in the customer table and **email** in a marketing event count as **two instances** because purpose, storage location, permissions, and lifecycle can differ. Counting unique field names across an entire company can hide unnecessary copies.

If a catalog contains multiple physical copies of the same logical field, define explicitly whether you are measuring **logical fields** or **physical field instances**. Never mix both in the same KPI series.

### 2.2. "Used" Is Not Simply "Queried"

A field serves a valid purpose when it is:

- Required data for an operating business workflow.
- Read to deliver a feature to the data subject.
- Used in integrity checks, fraud prevention, or security within an approved scope.
- Retained to satisfy a grounded retention obligation, even if unread during the observation window.
- Needed for incident recovery, accounting reconciliation, or fulfilling data requests under appropriate conditions.

Conversely, a field queried thousands of times solely because of **debug logging, unconditional syncing, or `SELECT *` table scans** does not prove collection is necessary or valid. **Access frequency** is technical evidence, not a conclusion on **purpose and necessity**.

### 2.3. Four Useful Classification Statuses

| Status | Meaning | Review Conditions |
| --- | --- | --- |
| **USED_JUSTIFIED** | Has an active purpose, owner confirmation, and valid use/need evidence | Linked to feature, data contract, policy, workflow, or appropriate proof |
| **CONFIRMED_UNUSED** | No specified active purpose/need remains; main usage paths checked and owner confirmed | Review record and evidence scope present; ready to evaluate removal plan |
| **UNKNOWN** | Insufficient evidence to determine whether still used or required to keep | Missing lineage, owner, timeframe, third-party data, or test coverage |
| **REQUIRED_RETENTION_ONLY** | Not needed for live features but must be kept under a verified basis/condition | Restrict access and reuse; apply retention limit and exception end date |

Some systems may also use **UNDER_REVIEW** or **DEPRECATED_PENDING_REMOVAL**. Define clearly whether they belong in the **KPI numerator**, when they transition to **confirmed unused**, and who holds approval authority.

**Important note:** **REQUIRED_RETENTION_ONLY** is not equivalent to "actively used," nor should it be deleted merely to improve the KPI. Report this status separately with its basis and retention-end rules.

## 3. Formula and Measurement Boundaries

### 3.1. Primary Formula

Given **set S** of in-scope personal data field instances at an approved cutoff timestamp:

\[
\text{Confirmed Unused Field Rate (\%)} =
\frac{N_{\text{CONFIRMED\_UNUSED}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

Where:

- **N_IN_SCOPE:** total field instances in published scope, including those lacking sufficient evidence.
- **N_CONFIRMED_UNUSED:** count of fields concluded **CONFIRMED_UNUSED** via the verification workflow.
- Measurement period, inclusion criteria, catalog snapshot, and classification version must be recorded.

**Do not silently exclude uninspected fields from the denominator.** Measuring only easily observable fields biases the rate. An assessed-only rate may be reported alongside, provided it carries a distinct label and states the unverified percentage.

### 3.2. Mandatory Companion Metrics for Accurate Interpretation

\[
\text{Coverage (\%)} =
\frac{N_{\text{USED\_JUSTIFIED}}+N_{\text{CONFIRMED\_UNUSED}}+N_{\text{REQUIRED\_RETENTION\_ONLY}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

\[
\text{Unknown (\%)} =
\frac{N_{\text{UNKNOWN}}}{N_{\text{IN\_SCOPE}}}\times 100
\]

For clarity, report separately:

- **Confirmed unused rate:** share with sufficient evidence to deem no longer used.
- **Assessment coverage:** share fully classified, including fields kept on independent grounds.
- **Unknown rate:** share not yet determinable, needing more evidence.
- **Retention-only rate:** share required to be kept but barred from secondary reuse.
- **Remediation completion:** among fields approved for removal, how many have stopped collection, stopped distribution, and handled residual data per plan.

To report "unused rate among assessed fields," compute **N_CONFIRMED_UNUSED / (N_IN_SCOPE − N_UNKNOWN)**, labeled accurately and never substituted for the full-scope rate in trend reports.

### 3.3. Calculation Example with 100 Mock Field Instances

Suppose at cutoff, a product has **100 in-scope personal data field instances**:

| Classification | Field Count |
| --- | ---: |
| USED_JUSTIFIED | 60 |
| CONFIRMED_UNUSED | 18 |
| REQUIRED_RETENTION_ONLY | 10 |
| UNKNOWN | 12 |
| **Total** | **100** |

Results:

- **Confirmed unused rate = 18/100 = 18%**.
- **Coverage = (60 + 18 + 10)/100 = 88%**.
- **Unknown rate = 12/100 = 12%**.
- **Retention-only rate = 10/100 = 10%**.
- Among the **88 classified fields**, the unused rate is **18/88 ≈ 20.45%**; this should not replace the 18% figure for all 100 fields.

If all **12 unverified fields** are later confirmed unused, the full-scope rate becomes **30%**; if all have valid purposes, it stays **18%**, assuming unchanged scope. This expresses **measurement uncertainty**, not a forecast. Knowing 18% does not let you conclude the remaining 82% are necessary.

## 4. Defining Scope So the Metric Is Meaningful

### 4.1. Personal Data Boundary

First specify whether to include:

- Direct identifiers such as name, email, phone number, ID.
- Indirect identifiers: IP, device ID, query history, location, and quasi-identifiers.
- Sensitive fields: health, financial, children's data, data capable of significant impact.
- Inferred fields: segments, risk scores, behavioral profiles, linkable embeddings.
- Fields in telemetry, crash logs, and event buses that product teams often overlook.

Never classify solely by searching column names like **name**, **email**, **phone**. Pseudonymized or stably hashed fields can still constitute personal data if linkable/re-identifiable in context.

### 4.2. Infrastructure and Version Boundaries

State the product, tenant, unit, systems, environment, copies, cutoff timestamp, and observation window. Example:

> "November 2026 metrics cover production dataset and event schema field instances for Product X recorded in the catalog as of 2026-11-30, aligned to the personal data inventory. Usage signals were checked across listed flows over the trailing 90 days, alongside reviews of infrequent workflows, purposes, and independent retention obligations. Excludes partner systems lacking sufficient observability; corresponding fields are placed in UNKNOWN or noted as uninventoried scope."

**90 days is only illustrative**, not a universal standard for every product. Annual workflows, tax reporting, or emergency processes make a 90-day window insufficient. Observing "zero queries in 90 days" is only a **review signal**, not proof a field is unnecessary.

### 4.3. Choosing Counting Units and Snapshots

If **home_address** repeats across a form, API, primary table, data warehouse, and vendor:

- **Logical-field metric:** counts one logical attribute of a processing activity.
- **Field-instance metric:** counts each storage/processing location per data contract or dataset, helping spot duplicates.

These answer different questions. Maintain an **inventory snapshot** with IDs, timestamps, source mappings, and rules for renamed, split/merged, or migrated fields. Never count a field-count drop caused solely by schema refactoring as a privacy improvement if data volume and purposes remain identical.

## 5. Gathering Signals: How Do We Know a Field Is Still Used?

Do not conclude from a single statistical query. Combine **technical, business, and policy evidence**.

| Evidence Source | Questions Answered | Limitations |
| --- | --- | --- |
| **Data catalog / schema registry** | Which fields exist, in which datasets/events, who owns them? | Existence does not equal ongoing necessity. |
| **Code search / static analysis** | Does code read/write, serialize, compute, or validate the field? | May miss dynamic code, feature flags, or out-of-repo jobs. |
| **Query audit / lineage** | Where is the field read, joined, grouped, or exported? | `SELECT *` and legacy jobs create false usage signals. |
| **API contract / SDK event catalog** | Which payloads collect, return, log, and forward the field? | Contracts can drift from live SDK/production behavior. |
| **Pipeline DAG / ETL mapping** | Which steps and destination systems receive the field? | Forwarding does not prove necessity at final destination. |
| **Business / feature owner** | What is the purpose, feature, rare need, and business output? | Self-reports need verification and can be outdated. |
| **Retention & keeping duties** | Must the field be kept despite infrequent reads? | Must verify basis and time limit; avoid vague claims. |
| **DSR / incident / security workflow** | Is data needed for valid requests or grounded investigations? | Does not justify keeping every field indefinitely. |
| **Vendor assessment & exports** | Is the field leaving the organization, and for what purpose? | Sent data may persist after the source stops using it. |

### 5.1. Observing "Reads" Is Insufficient

A column may be scanned by **`SELECT *`** thousands of times to pass full objects downstream, even though downstream never reads that field. Query counters may mark it "used" when it is merely **copied**. Trace down to **actual consumers**, purposes, and value-producing operations.

Conversely, a field supporting emergency recovery may have **zero reads** in a short window while retaining a valid purpose. Thus `CONFIRMED_UNUSED` requires policy review, not a purely technical **`read_count = 0`** rule.

### 5.2. Nulls or Default Values Are Not Proof of Non-Use

A high-NULL field may be blank because most users do not fall into that branch or a feature is unlaunched—or it may signal an obsolete form. A field holding all **false** values could still be a critical security flag. Distinguish:

- **Completeness / null rate:** whether values are populated.
- **Usage / purpose:** whether valid flows and purposes need the field.
- **Redundancy:** whether it can be recomputed from less sensitive sources or duplicates another field.
- **Necessity:** whether the purpose truly requires storing raw values instead of aggregates.

Never automatically drop a column just because a sample appears empty.

## 6. Controlled Measurement Workflow

~~~mermaid
flowchart TD
    A[Lock scope and field instance unit] --> B[Inventory personal data fields]
    B --> C[Map owner, purpose, policy, and data flows]
    C --> D[Collect usage and retention signals]
    D --> E[Classify USED / UNUSED / UNKNOWN / RETENTION ONLY]
    E --> F[Owner and privacy review verification]
    F --> G[Calculate rate alongside coverage and unknown]
    G --> H[Prioritize actions by risk]
    H --> I[Stop collection, update contracts, handle copies & delete]
    I --> J[Verify results and update inventory]
    J --> K[Re-measure by snapshot and explain deltas]
~~~

### Step 1 — Inventory and Lock Scope

Gather field instances from catalogs, schema registries, APIs, event schemas, data warehouses, search indices, logging systems, and relevant recipients. Record **`field_id`, dataset, system, environment, data owner, processing activity, purpose, personal data category, and schema version**.

Uninspectable systems must not be quietly omitted from summary reports. Record **inventory coverage** and data source limits, or narrow the KPI statement to the truly inspectable scope.

### Step 2 — Choose Appropriate Observation Windows per Group

Features may run by the minute, week, quarter, or year. Match observation windows to business lifecycles, seasonal events, and rare workflows. For incident-only data, verify via **playbooks, tests, retention duties, and owners**—do not wait for a real incident to "prove usage."

### Step 3 — Build an Evidence Map

Each field needs at least:

- Schema source and data path, with technical evidence ID.
- Purpose/usage flow or reason retired.
- Lead verifier and conclusion timestamp.
- Classification status and confidence level.
- Data risk, copies, recipients, retention, and review deadline.

Fields without an owner or lineage remain `UNKNOWN` with an investigation task opened—never place them directly in the deletion queue.

### Step 4 — Verify Necessity, Not Just Access Volume

Discuss with owners which **business output** truly requires the field. Evaluate whether you can:

- Stop collecting it or make it appropriately optional.
- Replace it with status codes, buckets, or aggregated data.
- Substitute a less sensitive field.
- Compute ephemerally rather than storing raw data long-term.
- Shorten retention or reduce storage locations and recipients.

A field may be "in use" yet no longer **necessary for a valid purpose**. Open a minimization finding; never leave `USED_JUSTIFIED` merely because code still references it.

### Step 5 — Compute Metrics and Segment

Compute totals and slice by **product, owner, purpose, sensitivity, collection source, store, recipient, and time since review**. One unnecessary sensitive field in logs can carry higher risk than many non-sensitive fields in aggregates.

### Step 6 — Propose, Implement, and Verify Improvements

Confirm dependencies, delete or stop collection along an approved roadmap; verify APIs, mobile SDKs, queues, search, warehouses, logs, vendors, and backups per policy. Mark "processing reduced" only once **actual behavior** changes and evidence covers the scope.

## 7. Designing the Inventory Table and Classification Statuses

An inventory table can store:

| Field | Purpose |
| --- | --- |
| **field_id** | Stable identifier of the field instance |
| **processing_activity_id** | Links purpose in ROPA or processing record |
| **dataset_ref / contract_ref** | Identifies where the field is declared or transmitted |
| **personal_data_class** | Personal data category and sensitivity tier |
| **business_owner / system_owner** | Owner of purpose and implementation |
| **declared_purpose** | Specified purpose |
| **classification** | `USED_JUSTIFIED`, `CONFIRMED_UNUSED`, `UNKNOWN`, or `REQUIRED_RETENTION_ONLY` |
| **usage_evidence_ref** | Reference to code, queries, consumers, tests, or owner review |
| **retention_policy_ref** | Retention policy and exceptions |
| **assessment_at / reviewer** | Timestamp and verifier |
| **remediation_ticket** | Plan to stop collection/delete or strengthen evidence |

**Never copy personal data values** into this table to compute rates. Field-name metadata itself can reveal sensitive data categories (e.g., diagnosis or family-status fields); therefore catalogs and audit reports also require appropriate access controls, classification, and retention.

### 7.1. Mock Metadata-Only Status Table Example

| `field_id` | Source | Status | Evidence / Rationale |
| --- | --- | --- | --- |
| `booking.contact_channel` | Booking API | `USED_JUSTIFIED` | `SPEC-01`, `TEST-01`: needed to send confirmations |
| `booking.legacy_job_title` | Legacy form | `CONFIRMED_UNUSED` | `REVIEW-02`: occupation reporting feature retired |
| `security.audit_event_id` | Audit store | `REQUIRED_RETENTION_ONLY` | `POLICY-03`: retained for audit within approved scope |
| `mobile.legacy_device_tag` | Mobile SDK | `UNKNOWN` | Consumer and vendor unverified |
| `analytics.screen_name` | Analytics event | `USED_JUSTIFIED` | `PURPOSE-04`: purpose verified with proper permissions |

Table labels are **examples only**. Never assume any real-world field can be deleted simply because its name starts with **`legacy_`**.

## 8. SQL Example to Compute Metrics from Classification Table

The following PostgreSQL code **calculates only over an existing metadata inventory table**. Assume table **`privacy_field_inventory_snapshot`** has columns:

- **`snapshot_id`**, **`field_id`**, **`in_scope`**.
- **`classification`**, taking one of the four defined values.

The result gives the rate within the **locked snapshot** and does not by itself discover which fields are truly still used.

~~~sql
WITH scoped AS (
    SELECT field_id, classification
    FROM privacy_field_inventory_snapshot
    WHERE snapshot_id = '2026-11-example'
      AND in_scope = TRUE
),
counts AS (
    SELECT
        COUNT(*) AS total_fields,
        COUNT(*) FILTER (
            WHERE classification = 'CONFIRMED_UNUSED'
        ) AS unused_fields,
        COUNT(*) FILTER (
            WHERE classification = 'UNKNOWN'
               OR classification IS NULL
        ) AS unknown_fields,
        COUNT(*) FILTER (
            WHERE classification = 'REQUIRED_RETENTION_ONLY'
        ) AS retention_only_fields
    FROM scoped
)
SELECT
    total_fields,
    unused_fields,
    unknown_fields,
    retention_only_fields,
    ROUND(100.0 * unused_fields / NULLIF(total_fields, 0), 2)
        AS confirmed_unused_pct,
    ROUND(100.0 * (total_fields - unknown_fields)
        / NULLIF(total_fields, 0), 2) AS assessment_coverage_pct,
    ROUND(100.0 * unknown_fields / NULLIF(total_fields, 0), 2)
        AS unknown_pct
FROM counts;
~~~

**Checks required outside the SQL:**

1. Each **`field_id` appears only once per snapshot and scope**; otherwise the query double counts. Enforce unique constraints or inventory quality checks.
2. Never silently drop unclassified fields: `NULL` values map to `UNKNOWN` in this example.
3. Invalid statuses or corrupt data must be caught by quality checks, **never defaulted to USED**.
4. **`in_scope`** definitions and inventory sources must stay fixed across comparison periods.
5. **`REQUIRED_RETENTION_ONLY`** counts as assessed, yet is reported separately to track retention limits.

Do not run KPI queries over raw personal records if the metadata catalog suffices. When runtime inspection is needed, use only authorized environments and permissions.

## 9. Python Example: Computing KPI, Coverage, and Uncertainty Bounds

This Python snippet uses a **mock metadata summary** instead of personal records:

~~~python
from collections import Counter

classification_counts = {
    "USED_JUSTIFIED": 60,
    "CONFIRMED_UNUSED": 18,
    "REQUIRED_RETENTION_ONLY": 10,
    "UNKNOWN": 12,
}

expected_classes = {
    "USED_JUSTIFIED",
    "CONFIRMED_UNUSED",
    "REQUIRED_RETENTION_ONLY",
    "UNKNOWN",
}

assert set(classification_counts) == expected_classes
assert all(isinstance(n, int) and n >= 0
           for n in classification_counts.values())

total = sum(classification_counts.values())
unused = classification_counts["CONFIRMED_UNUSED"]
unknown = classification_counts["UNKNOWN"]
retention_only = classification_counts["REQUIRED_RETENTION_ONLY"]
assessed = total - unknown

if total == 0:
    raise ValueError("No field instances in scope")

def percentage(numerator: int, denominator: int) -> float:
    return round(100.0 * numerator / denominator, 2)

print("Confirmed unused:", percentage(unused, total), "%")
print("Coverage:", percentage(assessed, total), "%")
print("Unknown:", percentage(unknown, total), "%")
print("Retention-only:", percentage(retention_only, total), "%")
print("Assessed-only unused:", percentage(unused, assessed), "%")
print("Possible upper bound if all unknown are unused:",
      percentage(unused + unknown, total), "%")

# Confirmed unused: 18.0 %
# Coverage: 88.0 %
# Unknown: 12.0 %
# Retention-only: 10.0 %
# Assessed-only unused: 20.45 %
# Possible upper bound if all unknown are unused: 30.0 %
~~~

**Limitations:** the 30% upper bound is solely the scenario where all `UNKNOWN` fields eventually turn out unused, not a probabilistic estimate. The code cannot judge whether input classifications are right or wrong; KPI quality depends on **reviews, evidence, inventory, and policy conditions**.

### 9.1. Automated Input Consistency Checks

Before publishing rates, automatically verify:

- **`field_id`** has no unexpected duplicates in each snapshot.
- No out-of-enum statuses or `CONFIRMED_UNUSED` entries missing reviews.
- Every field has an **owner, purpose, or unknown-reason code**.
- Retention-only fields carry a policy ref and next review date.
- Fields marked removed carry evidence of **stopped collection, copy handling, and impact assessment**.
- Denominator and scope reconcile against the prior period; new, merged/split fields, and new systems are explained.

## 10. Analyzing by Sensitivity and Real Impact

**18% unused fields** does not directly indicate high or low **privacy risk**. One unnecessarily collected health-status field can be far riskier than dozens of public status-code fields.

| Additional Perspective | Meaning | Limitation |
| --- | --- | --- |
| **Unused fields by sensitivity** | How many sensitive fields are unnecessary? | Depends on accurate data classification. |
| **Unused fields by collection surface** | Are forms, APIs, mobile SDKs, logs, or warehouses generating excess? | Collection source may differ from storage location. |
| **Unused fields by destination** | How many copies sit at vendors/exports? | Distinguish logical fields from field instances. |
| **Unused fields by age** | How long since a field last had a verified purpose? | Never use age alone to decide deletion. |
| **Data volume affected** | Number of records or bytes affected upon inspection | Volume does not fully reflect sensitivity. |
| **Exposure footprint** | How many roles, systems, and recipients have access? | Must inspect actual permissions and copies. |
| **Remediation verified** | To what extent have collection, transfer, and residuals stopped? | Closing a ticket does not prove effectiveness. |

A **risk-prioritized backlog** can incorporate sensitivity, data volume, affected individuals, recipient count, and accessibility—but never invent arbitrary weights and call the score a legal impact assessment. Weights must be published and approved by appropriate owners.

### 10.1. Do Not Let One Number Mask High-Risk Fields

Suppose Team A removes 30 low-risk configuration fields while Team B discovers one **precise child location** field still sent to analytics with no remaining purpose. Optimizing pure counts lets A's score "mask" B's issue. Dashboards must separately report **sensitive `CONFIRMED_UNUSED` fields, active unnecessary collection flows, and open findings**.

## 11. From Detection to Action: Never Delete Blindly

When a field is confirmed no longer needed, the goal is **eliminating unnecessary processing across the entire flow**—not just running **`DROP COLUMN`**.

### 11.1. Safe Decommissioning Workflow

1. **Confirm no remaining purpose:** verify with owners and privacy/data stewards; check legal obligations, rare workflows, and contracts.
2. **Map dependencies:** producers, consumers, APIs, event schemas, scheduled jobs, exports, migrations, reports, backups, search, vendors.
3. **Design the change:** stop collecting at source, drop from payloads, stop sending to SDKs, disable excess usage, or substitute less sensitive data if needed.
4. **Pass change review:** evaluate compatibility, evidence preservation duties, security, and data subject rights.
5. **Roll out in phases:** make optional on forms, update schemas, restrict access, drop from messages, and update downstream consumers before altering storage schemas.
6. **Handle residual data:** apply retention/deletion and valid obligations across DBs, indices, caches, data warehouses, exports, vendors, and backups per capability and duty.
7. **Test and monitor:** unit/contract/integration/E2E tests, authorization, consumer errors, queue replays, and restore paths.
8. **Record closure evidence:** update data catalog, ROPA, data contracts, notices if needed, and new snapshot metrics.

**Never arbitrarily purge production data** upon noticing low reads: removal must pass change management, evidence preservation, dependency checks, and keeping obligations.

### 11.2. Fields Needed Only for Retention, Not Active Use

For **`REQUIRED_RETENTION_ONLY`**, controls should include:

- Stop **new collection** if the collection purpose has ended without valid grounds.
- Move residual data to restricted-access storage if needed; isolate from analytics/marketing.
- Minimize accessor count; block copying or secondary reuse.
- Set expiration dates, obligation-end triggers, deletion mechanisms, and audits.

The unused-field rate must never incentivize deleting legally preserved evidence—or keeping data forever just because "it might be useful someday."

## 12. Illustrative Practical Improvement Example

A fictional application **StudyFlow** handles registration, learning progress, and support. The measurement team finds:

| Field | Review Conclusion | Action |
| --- | --- | --- |
| **`signup.old_job_title`** | Occupation analytics feature retired; no remaining purpose | Remove from form/API and collection list; reconcile legacy data per retention. |
| **`mobile.installation_label`** | Recorded in SDK but consumer unidentified | Keep `UNKNOWN`; require SDK/vendor and live payload inspection. |
| **`support.error_code`** | Needed for error handling with enum values | Keep per approved purpose; verify logs exclude request bodies. |
| **`security.privileged_action_id`** | Rarely queried but serves verified audit | `REQUIRED_RETENTION_ONLY` or `USED_JUSTIFIED` per defined rules; restrict access and retention. |
| **`analytics.free_text_query`** | Still read, yet unnecessarily increases sensitive content collection | Open minimization finding; replace with standardized categories; do not treat "USED" as justified. |

Core point: **a field still being read may still need remediation because its purpose is no longer appropriate**, while a rarely read field may still be legitimately retained. Measurement must distinguish **technical usage** from **justified necessity**.

## 13. Turning the KPI into a Continuous Improvement Program

### 13.1. Improvement Loop

~~~mermaid
flowchart LR
    A[Measure and classify] --> B[Prioritize by risk]
    B --> C[Approve actions]
    C --> D[Stop collection / minimize / delete]
    D --> E[Verify impact]
    E --> F[Update ROPA, catalog, and dashboard]
    F --> A
~~~

Each cycle should diagnose **what generates excess fields**: missing initial purpose, overly broad API contracts, SDK auto-collection, `SELECT *` in warehouses, missing owners, ungoverned backup/retention, or feature sunsetting that ignores residual data.

A strong program changes **how new fields are created**, not just deleting old ones. For instance, every request to add an analytics event field can require **`purpose_id`, owner, category, destinations, and retention**, with pre-release schema checks.

### 13.2. KPIs to Report Together

| Metric | Governance Goal | Example Question |
| --- | --- | --- |
| **Confirmed unused rate** | Surface verified excess | How many field instances should be reviewed for removal? |
| **Assessment coverage** | Ensure measurement quality | Are we looking only at easy-to-observe systems? |
| **Unknown rate** | Shrink governance blind spots | Which activities lack owners or lineage? |
| **Unnecessary collection still active** | Prioritize ongoing risk | Are confirmed-excess fields still being freshly collected? |
| **Verified removal rate** | Track remediation effectiveness | Have approved removals actually stopped being collected? |
| **High-sensitivity exposure** | Keep sensitive data visible outside totals | Are excess sensitive fields still sitting in logs/vendors? |
| **Retention-only review** | Govern restricted-keeping duties | Have any retention exceptions reached review/deletion due dates? |
| **New-field review compliance** | Prevent recurrence of excess | Do new fields have purpose/owner/data contracts before rollout? |

Never treat **"lower rate is always better"** as an isolated target: it can drop from reduced inspection or from adding new "USED" fields without necessity reviews.

### 13.3. Explaining Period-over-Period Trends

For example, a drop from 18% to 12% over a quarter might mean:

- The team removed excess fields and verified reduced collection: **real improvement**.
- The team added many validly purposed fields, enlarging the denominator: **structural change**, not necessarily reduced risk.
- `UNKNOWN` fields were labeled `USED` without evidence: **poor measurement quality**.
- Uninspected systems were dropped from scope: **coverage loss**.

Each period, report **added/removed/reclassified field instances**, scope changes, coverage, and material findings. Whenever counting rules change, **mark a trend break** or restate prior periods under the same definition to avoid false comparisons.

## 14. Sample Dashboard: Reading Numbers Correctly

Illustrative period report for 100 field instances:

| Metric | Value | Interpretation |
| --- | ---: | --- |
| Total in-scope field instances | 100 | Locked snapshot, including unverified fields |
| Confirmed unused | 18 (18%) | Evidenced candidates for removal review |
| Assessment coverage | 88% | 12 fields lack sufficient evidence |
| Retention-only | 10 (10%) | Not treated as immediate deletion targets |
| UNKNOWN | 12 (12%) | Prioritize assigning owner/lineage |
| Unhandled sensitive fields | No mock figure | Cannot infer from 18%; requires separate classification |

**Interpretation notes must clarify:** this measurement does not confirm all used fields are necessary, does not represent out-of-scope systems, and is not a legal compliance conclusion. Where active unnecessary collection is confirmed, owners must address risk even when the overall rate looks low.

## 15. Mistakes to Avoid

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using **`read_count = 0`** to confirm non-use | Rare workflows or retention duties generate no queries in period | Review purpose, owner, infrequent workflows, and retention. |
| Treating every high-`read_count` field as necessary | May reflect `SELECT *`, logs, or unconditional syncing | Verify end consumers and valid purposes. |
| Dropping `UNKNOWN` from denominator silently | Heavily skews the rate | Report alongside coverage/unknown and denominator definition. |
| Mixing logical fields with physical copies | Inconsistent counts across periods | Lock counting unit and versioning/mapping. |
| Measuring only DBs; ignoring SDKs, event buses, vendors | Misses the biggest sources of collection and replication | Use data flows, inventory, and recipient scope. |
| Equating `NULL` rate with unused rate | Rarely populated fields may still be vital; populated fields may be unnecessary | Use separate usage, purpose, and retention signals. |
| Immediately deleting `CONFIRMED_UNUSED` fields | May break contracts or delete preserved data | Follow approval, migration, retest, and retention plans. |
| Renaming fields to shrink KPI | Does not reduce actual processing | Track via stable IDs and lineage maps. |
| Dropping column while keeping data in logs/warehouse/vendors | Excess and risk remain | Verify stopped collection, copies, exports, and deletion workflows. |
| Copying PII to compute KPIs | Creates extra risk | Prefer metadata, synthetic tests, and access controls. |
| Using low rate as compliance certification | Does not cover purpose, rights, consent, security, or legal duties | Treat as one signal in a broader governance program. |

## 16. Verification Test Matrix and Acceptance Criteria

| Test ID | Mock Scenario | Expected Result |
| --- | --- | --- |
| **T-01** | Two field instances with same name in different datasets | Counted separately per physical instance definition. |
| **T-02** | Duplicate `field_id` in snapshot | Data quality alert raised; does not silently inflate denominator. |
| **T-03** | Field with zero queries in 90 days but verified retention duty | Not auto-marked `CONFIRMED_UNUSED`; tagged with rationale, expiry, or proper label. |
| **T-04** | Column scanned heavily by `SELECT *` with no consumer needing it | Not defaulted to `USED_JUSTIFIED`; triggers purpose review. |
| **T-05** | Field missing owner/lineage | `UNKNOWN`, stays in denominator, appears in investigation backlog. |
| **T-06** | Field labeled unused but still auto-collected by SDK | Active collection risk remains flagged; not marked resolved. |
| **T-07** | Field marked for deletion still present in search index or vendor | Finding remains open until proper action and evidence exist. |
| **T-08** | New system added to scope | Dashboard explains denominator and coverage shift. |
| **T-09** | Field once deemed excess now has valid purpose evidence | Retain revision history and evidence source for reclassification. |
| **T-10** | One excess sensitive field among many low-sensitivity fields | Routed to risk-prioritized queue, not hidden by global rate. |
| **T-11** | Backup restore contains legacy schema | Recovery flow does not re-enable collection or sharing of retired fields. |
| **T-12** | Classification table stores `UNKNOWN` as `NULL` | Queries and reports map to `UNKNOWN`; coverage is not inflated. |

### 16.1. Acceptance Criteria Example in Given–When–Then Format

~~~gherkin
Feature: Measure and verify unused data fields

  Scenario: Rates calculated on the same snapshot and counting unit
    Given a catalog snapshot with 100 in-scope personal data field instances
    And 60 USED_JUSTIFIED, 18 CONFIRMED_UNUSED
    And 10 REQUIRED_RETENTION_ONLY, 12 UNKNOWN
    When the system computes KPIs per approved definition
    Then confirmed unused rate equals 18%
    And assessment coverage equals 88%
    And unknown rate equals 12%
    And the report states snapshot, scope, timestamp, and classification method

  Scenario: Field lacking usage evidence
    Given field mobile.legacy_device_tag has no verified owner
    And no queries observed in a short window
    When the classification process runs
    Then the field remains UNKNOWN
    And is not automatically placed on the production deletion list
    And a task is created to inspect lineage, SDK, and purpose

  Scenario: Collection stopped but copies remain
    Given field booking.legacy_job_title is approved for removal
    And the API has stopped collecting that field
    But the warehouse still retains copies past policy
    When checking remediation status
    Then do not mark remediation fully verified
    And log a task to reconcile retention in warehouse and recipients
~~~

Acceptance results must attach **catalog version, observation window, policy version, synthetic test data, and evidence storage path**. Accurate math does not prove accurate input classifications without owner, purpose, and real-data verification.

## 17. Practical Exercises

### Scenario A — Field with 99% NULL Rate

A registration table has `guardian_contact` with 99% `NULL` records. The team proposes deleting it because "nobody uses it."

**Question:** Can you infer non-necessity from the NULL rate?

**Hint:** No. The field may apply only to a subgroup or child-protection cases. Check purpose, guardian data, audience-specific policies, consumers, and minimal collection. Scope the field to the relevant branch rather than deleting blindly.

### Scenario B — High Read Count with No Real Consumer

A column `legacy_marketing_segment` is read in millions of queries because the data warehouse runs `SELECT *`, yet dashboards no longer use it and the owner finds no active purpose.

**Question:** Should it be classified `USED_JUSTIFIED`?

**Hint:** Do not rely on `read_count` alone. Verify end consumers, purpose, export paths, and keeping obligations. It may prove unnecessary, though dependencies and shared data must be checked before removal.

### Scenario C — Metric "Improves" via Denominator Change

Last month had 100 fields, 18 confirmed unused. This month 100 unreviewed new fields were added, and the dashboard shows **9% unused**.

**Question:** Can you announce that data excess was cut in half?

**Hint:** No. The numerator of 18 did not change; the denominator doubled and `UNKNOWN` spiked. Report coverage, scope shifts, unassessed additions, and the original cohort's trajectory. Never equate a lower rate with fewer unused fields or lower risk.

### Scenario D — Rarely Read Field with Retention Duty

An audit table holds privileged action IDs, barely queried all quarter. The team wants to delete it to improve the KPI.

**Question:** What is the right decision?

**Hint:** Check retention policy and conditions, expiry dates, access controls, and investigative purpose. If validly retained, classify `REQUIRED_RETENTION_ONLY` or appropriate tier, restrict secondary use, and do not delete due to low read counts.

### Scenario E — Dropped from Form, Still Received by Vendor

The app removes `date_of_birth` from a survey form, yet an old SDK config still sends the field from local cache to an analytics partner.

**Question:** Can the finding be closed as "resolved"?

**Hint:** Not yet. Inspect SDKs, offline queues, servers, vendors, and copies per policy, then verify collection/transfer has ceased. Removing from UI is only one step.

## 18. Pre-Publication and Improvement Checklist

- [ ] Defined field instance, personal data scope, and specific snapshot.
- [ ] Defined formula, numerator, denominator, observation window, and data cutoff time.
- [ ] Distinguished `USED_JUSTIFIED`, `CONFIRMED_UNUSED`, `UNKNOWN`, and `REQUIRED_RETENTION_ONLY`.
- [ ] Never conclude non-use solely from `read_count = 0`, NULL rate, or field name.
- [ ] Gathered code/query/lineage evidence **and** confirmation of purposes/related obligations.
- [ ] Covered SDKs, event schemas, logs, search, exports, vendors, and relevant copies—or disclosed limits.
- [ ] Included coverage, unknown, retention-only, and sensitivity metrics alongside the primary rate.
- [ ] Controls detect duplicate `field_id`, invalid statuses, missing sources, and counting changes.
- [ ] Used metadata and test accounts where possible; protected catalogs/evidence containing sensitive info.
- [ ] Every confirmed unused field has an owner, remediation plan, and dependency review.
- [ ] Never delete data required to be preserved or affecting data rights, incidents, or related duties.
- [ ] Verified **stopped collection, stopped transfer, and copy handling** before closing remediation.
- [ ] Review triggers exist when adding fields or changing purposes, SDKs, vendors, retention, or sensitive processing.
- [ ] Period comparisons explain denominator, coverage, and material risk changes.
- [ ] Never use a low rate as overall compliance certification; combine with audits, DPIA/PIA, and other privacy metrics.

## 19. Self-Check Questions

1. Why define **field instances** instead of counting only unique field names?
2. Can a field with zero queries in 90 days immediately be marked `CONFIRMED_UNUSED`?
3. In the 100-field example with 18 `CONFIRMED_UNUSED` and 12 `UNKNOWN`, what are the confirmed unused rate and coverage?
4. Why should `UNKNOWN` not be silently excluded from the denominator?
5. Can a field appearing in `SELECT *` be assumed necessary for a business purpose?
6. How should a field serving a retention obligation but rarely read be handled?
7. How can one sensitive field appearing once in logs matter more than many low-sensitivity fields?
8. Why does dropping a field from the UI fail to prove the organization stopped processing that data?
9. What does a rate drop from 18% to 9% after adding 100 new `UNKNOWN` fields indicate?
10. What evidence is required before closing an unused-field removal activity?

**Suggested Answers:**

1. Because the same field name across different datasets/purposes carries different permissions, copies, and retention limits.
2. No; verify purpose, infrequent workflows, other sources, and keeping obligations.
3. Confirmed unused rate = **18%**, coverage = **88%**; unknown = **12%**.
4. It distorts the rate and hides uninspected gaps, especially in hard-to-observe systems.
5. Not automatically; verify actual consumers and reading necessity.
6. Retain within valid scope, restrict access/reuse, set end date and verify deletion; report separately.
7. Risk depends on data type, potential harm, affected individuals, and recipients—not field count alone.
8. APIs, SDKs, queues, caches, logs, warehouses, exports, and vendors may still collect or retain copies.
9. Does not prove improvement; may merely enlarge the denominator and reduce coverage.
10. Purpose approval, dependency map, stop-collection/transfer tests, copy outcomes, retention adherence, and re-verification.

## 20. Takeaways

**Percentage of unused data fields measures opportunities to reduce personal data processing, not privacy as a whole.** It is meaningful only when counting units and scope are stable, "unused" is **verified by purpose and evidence**, and unverified items, retention-bound fields, and observability limits are reported transparently.

Following **Privacy by Design**, use this metric to **halt unnecessary collection at the source, eliminate duplicates, restrict recipients, shorten retention appropriately, and dispose of residual data under control**. Re-measure after every change, verify against live systems within authorized scope, and prioritize sensitive fields and ongoing risks over polishing a percentage.
