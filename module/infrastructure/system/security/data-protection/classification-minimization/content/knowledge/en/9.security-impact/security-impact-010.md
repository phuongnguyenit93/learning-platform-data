# Aggregate impact: cumulative consequences when data is gathered and combined

## 1. What is aggregate impact and why must it be assessed?

In the **Security Impact** chapter, the critical question is not merely “what happens if one field leaks?” but also **“if multiple fields, multiple records, or multiple sources are exposed together, how does the severity of consequences change?”**

**Aggregate impact** in this lesson refers to the **combined or cumulative impact** arising from a dataset, a data-combining operation, or a scenario affecting multiple assets or subjects. Impact at the aggregate level can exceed individual component ratings because gathering data increases scale, granularity, linkability, or exploitability value. In other cases, proper statistical aggregation reduces identifying information in outputs.

For example, three separate tables holding **customer IDs**, **delivery addresses**, and **purchase history** may be protected and used in separate workflows. When analytics joins all three into one centralized table, anyone with access to the result learns **who a person is, where they live, and what they bought**. Exposure risk for the derived dataset cannot be understood merely by inspecting individual columns' sensitivity.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, evaluating aggregate impact supports **data inventory, classification, purpose definition, and collection and sharing limits**, guiding masking, access control, protection of logs/copies/test data, retention, and deletion across the entire lifecycle.

> **Terminology note:** “Aggregate impact” can describe **the impact of data when gathered/combined** or **the overall impact tier across multiple security consequences**. This lesson focuses on dataset and data-flow impacts while explaining how to combine impact dimensions during risk evaluation. Do not assume a single universal formula exists to compute aggregate impact for every organization.

### Expected outcomes

Learners will be able to:

1. Distinguish element-level impact from dataset-level and system-level impact.
2. Recognize factors that raise impact: scale, identifier linkage, granularity, concentration, privileges to exploit, and sharing.
3. Distinguish **compiling source data** from **producing aggregated statistics**; never assume aggregation is always safe or always dangerous.
4. Assess effects on confidentiality, integrity, and availability without conflating impact with likelihood.
5. Propose controls reducing data and blast radius across data maps, APIs, analytics stores, logs, backups, tests, and deletion points.
6. Document decisions, technical checks, and reassessment workflows when derived data changes.

## 2. From single-element impact to aggregate-level impact

### 2.1. Three levels of analysis

| Analysis level | Observation unit | Core question | Example |
| --- | --- | --- | --- |
| **Element/record** | Single attribute or profile. | If this component leaks or is altered, what happens? | One phone number viewed without authorization. |
| **Dataset** | Multiple records or joined fields. | Does seeing the whole set reveal new info or expand harm scale? | Names, phones, addresses, and orders of many customers. |
| **System/ecosystem** | Multiple stores, pipelines, partners, and copies. | If a central hub or service privilege is abused, how far does impact spread? | Analytics account reads multiple datasets across business domains. |

Evaluating single fields is necessary yet **insufficient**. Combining fields can create new insights, expand affected individuals, or make data far more useful for unauthorized activity.

### 2.2. Total impact is not mechanical addition

Never assume:

~~~text
impact(A ∪ B) = impact(A) + impact(B)
~~~

This notation illustrates **a common false assumption**, not a recommended evaluation formula.

- Two tables sharing overlapping records: summing row counts can **double-count** affected individuals.
- Two tables with complementary facts: joining them creates an **amplification effect** by identifying or inferring new facts.
- Two identical copies in different environments: no new content, yet exposure points and accessibility increase.
- One table transformed into statistical summaries: identifying fields in outputs may drop, though small groups and repeated queries still need review.

**Conclusion:** impact must be explained from **scenarios, contents, real scale, and exploitability**, never inferred by adding tables' sensitivity scores.

## 3. Four mechanisms that increase aggregate impact

### 3.1. Scale

A file containing one person's contact profile has a different impact scope from one containing hundreds of thousands of people. Subject count, out-of-scope recipients, data validity windows, and copyability alter consequences.

Yet **scale is not the sole factor**: a single high-privilege secret or one ultra-sensitive profile can still carry severe impact despite being a single record.

### 3.2. Linkability

A dataset using pseudonyms may appear less directly identifying in its original store. Yet if recipients access mapping tables or auxiliary data, they can link pseudonyms to identities.

Example:

| Source | Hypothetical fields | Info level in isolation |
| --- | --- | --- |
| A – Orders | customer_ref, order_time, category | Purchase habits under a reference ID. |
| B – Delivery | customer_ref, delivery_address | Address tied to a reference ID. |
| C – Customer Profile | customer_ref, name, phone | Identity and contact details. |
| **A + B + C** | name, phone, address, order_time, category | An identified profile combining home address and transaction history. |

**Output labels must be reassessed**, even when each source already carried labels and controls. Pseudonymization, hashing, or replacing names with reference IDs does not automatically render data anonymous.

### 3.3. Increased granularity or inference

Combining time, location, behavior, and other attributes can let someone infer details absent from any individual column. Inference risk must be evaluated using **real context and linkability**, without claiming everyone will definitely be re-identified.

Statistics by province and month may carry low granularity; filtering down to a tiny group can let someone with external info infer an individual's contribution.

### 3.4. Concentration of privileges and exposure surface

A centralized data warehouse eases querying yet can create a **broad access point**. When one service account can read every dataset, compromising that account hits more assets than compromising a service restricted to one required slice.

Beyond permissions, inspect **copies, export endpoints, backups, test environments, logs, and third parties**. Consolidating data into a warehouse does not necessarily raise risk if isolation and controls fit, yet architectural shifts in exposure scope must be assessed.

## 4. Distinguish two meanings of “aggregation”

In practice, *aggregation* describes two different operations:

1. **Aggregation as compilation:** collecting multiple records or sources into one place, often retaining granular details.
2. **Aggregation as statistical summarization:** turning detailed data into counts, sums, rates, or averages for a group.

These two operations have different security impacts.

| Aspect | Compiling detailed data | Statistical aggregation |
| --- | --- | --- |
| **Output** | Usually preserves individuals, transactions, or source recoverability. | Usually returns group/unit/period numbers. |
| **Exposure impact** | Can rise due to many records, attributes, and linkability. | Can lower identifying info, yet not automatically safe against inference. |
| **Prominent risks** | Multi-source joins, broad access, central stores, bulk exports. | Small groups, repeated queries, filter differencing, rare attributes. |
| **Key controls** | Limit ingested data, row/column permissions, domain isolation, protect copies. | Cap granularity, check small groups, rate-limit queries, restrict output sharing. |
| **Label review** | Reassess sensitivity post-combination. | Assess actual outputs and contextual linkability. |

Saying “the data is aggregated” is **insufficient** to conclude sensitivity dropped. Know whether the system is **compiling granular records** or **publishing statistical summaries**, whether intermediate tables remain, and who accesses each layer.

## 5. Aggregate impact across CIA

Aggregate impact extends beyond leaks. When assets depend on one another, **confidentiality, integrity, and availability (CIA)** impacts can spread widely.

| Property | Aggregate-level scenario | What to evaluate |
| --- | --- | --- |
| **Confidentiality** | Joined table of names, phones, addresses, and purchase history read out of scope. | Unique subject count, sensitivity, inference power, onward channels. |
| **Integrity** | Pipeline joins on wrong customer key, attributing one person's orders to another. | Scale of corrupted profiles, bad-decision harm, detection/repair capability. |
| **Availability** | Analytics warehouse or central access account disrupted. | Dependent workflow count, tolerable downtime, alternative sources. |

Do not **sum the three CIA ratings** with undefined math. An organization can build its own rollup rule—such as taking the highest substantiated tier, a weighted matrix, or priority overrides—which must be **defined, calibrated, and approved**. Reports should preserve per-property ratings so root causes stay visible.

### Impact does not equal risk

- **Impact:** consequence severity in a defined scenario.
- **Likelihood:** probability of that scenario occurring.
- **Risk:** overall assessment per organizational methodology, weighing likelihood, impact, and context.
- **Controls:** mechanisms reducing probability, exploitability, exposed data scope, or consequences.

For example, a well-defended system **does not make customer info inherently less sensitive**. Record both potential impact and control effectiveness; never use residual risk scores to downgrade data labels automatically.

## 6. Repeatable aggregate impact assessment workflow

### Step 1 — Identify assets and versions

Pinpoint the asset under review: source table, joined table, derived dataset, report, export file, or shared-access group. Record timestamp, owner, and boundaries: are copies, history, intermediate files, and partner data included?

### Step 2 — Document purpose and processing flow

Map source to processing, storage, and recipients. Clarify **why data must be combined**, which data crosses each step, who views outputs, and how long it stays.

### Step 3 — Describe impact scenarios

Example: “An analytics account is compromised, letting an attacker read the joined table of customer contacts and recent-year transactions.” Keep this distinct from an authorized analyst viewing provincial summary totals.

### Step 4 — Evaluate amplification drivers

Examine **unique** record counts, identifiability, newly sensitive combinations, inference power, source count, recipient privilege scope, persistence duration, and replication potential.

### Step 5 — Determine CIA and stakeholder impacts

Assess harm to individuals, the organization, partners, decision integrity, and dependent workflows. Do not speculate on specific statutory fines before contextual legal verification.

### Step 6 — Propose classification and handling rules

Check internal classification policy. If combined outputs carry higher sensitivity than individual sources, update labels, permissions, purposes, sharing limits, and retention schedules—not just catalog tag colors.

### Step 7 — Minimize data and apply controls

Prefer **not gathering unneeded data**, restrict joins, aggregate early, shorten retention, tighten access, and protect copies. Select controls matching actual risk and conditions.

### Step 8 — Verify and set reassessment triggers

Audit API contracts, schemas, queries, temp tables, output datasets, permissions, and logs. Reassess when adding join sources, adding fields, shifting purposes, scaling volume, changing recipients, or opening new exports.

~~~mermaid
flowchart TD
    A["Inventory sources and derived data"] --> B["Data map: where compiled, joined, stored, shared"]
    B --> C["Describe impact scenario and boundaries"]
    C --> D["Assess scale, linkage, inference, privileges"]
    D --> E["CIA impact and affected stakeholders"]
    E --> F["Classify outputs per policy"]
    F --> G["Minimize and design controls"]
    G --> H["Verify live behavior, store evidence"]
    H --> I{"Sources, purpose, recipients, or scale changed?"}
    I -- "Yes" --> B
    I -- "No" --> J["Periodic review"]
    J --> I
~~~

## 7. Illustrative impact scoring approach

Organizations may adopt **Low / Moderate / High / Critical** or another scale. The table below is an **exercise model for explainable decisions**, not a mandatory standard or legal threshold.

| Level | Qualitative assessment outcome | Hypothetical example |
| --- | --- | --- |
| **Low** | Limited leak or corruption fallout; minimal exploitable info under the scenario. | Validly published statistics, non-identifying, with no special secrecy needs. |
| **Moderate** | Tangible consequences with bounded scope, remediable via routine procedures. | Ordinary internal docs combined with unpublished operational details. |
| **High** | Likely significant impact on many individuals, business operations, or confidentiality duties. | Contact details joined with addresses and transaction history for many customers. |
| **Critical** | Potentially severe, widespread, or hard-to-reverse consequences. | Large-scale ultra-sensitive dataset or privileged secret granting access to many critical assets. |

### Do not deduce aggregate ratings by adding scores

Suppose Table A is “Moderate” and Table B is “Moderate.” You cannot conclude A + B equals “Moderate + Moderate = High.” Evaluate **new information** created by joining, access scope, and affected parties.

Conversely, if A holds high-privilege secrets, even a tiny dataset consisting solely of A can carry critical impact. An uncalibrated scoring formula can obscure this.

If using a **weighted matrix**, publish point assignments, limitations, and override rules for rare or severe consequences. Scores should accompany **plain-language rationale and evidence**, never stand alone as numbers.

### Do not double-count when summing scale

If A has 8,000 rows and B has 6,000 rows, and 4,000 customers appear in both, distinct customers **do not total 14,000**. Distinguish row count, unique identifier count, exposed record count, and potentially affected subjects. Duplicates can still increase detail or copy count, yet raw addition misstates headcounts.

## 8. Practical example: joining data for delivery analytics

Suppose a commerce business has three sources:

| Asset | Key contents | Initial use case |
| --- | --- | --- |
| **Customer Profile** | customer_ref, name, email, phone. | Account management and customer contact. |
| **Delivery** | customer_ref, address, province, delivery timestamp, status. | Order fulfillment and delivery support. |
| **Orders** | customer_ref, item category, order date, order value. | Transaction management and reconciliation. |

Analytics wants to answer **“What is the on-time delivery rate by province and month?”** A simple yet risky design clones all three tables verbatim, joins on customer_ref, and lets the whole analytics team query the result.

### 8.1. Impact scenario of the joined table

If an analytics warehouse account is breached, the derived table simultaneously leaks **identity, location, timing, purchased item category, and delivery status**. Combination reveals far more than reading delivery statuses alone.

Assessments must go beyond “3 Confidential tables.” Determine:

- How many **unique** customers appear in the joined set?
- Which fields link to concrete people or addresses?
- Does the warehouse persist granular intermediate tables or only summaries?
- Who can read, export, copy, or build dashboards from the joined data?
- Which copies appear in temp tables, logs, jobs, staging, or backups?
- When do intermediate tables lose their purpose and get cleaned up?

### 8.2. Business-question-driven minimization design

To compute on-time rate by province and month, many architectures only need **province, timestamp, on-time flag/condition, and counts**. If those already exist in the delivery stream, joining customer profiles or purchase history is unnecessary.

~~~sql
-- Assumes delivery_events already carries province and on-time flag.
-- Illustrative SQL; verify exact metric definitions in live systems.
SELECT
    delivery_province,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN on_time_flag = 1 THEN 1 ELSE 0 END)
      AS on_time_deliveries
FROM delivery_events
WHERE delivery_month BETWEEN :from_month AND :to_month
GROUP BY delivery_province, delivery_month;
~~~

Output might look like:

~~~json
{
  "province": "Province A",
  "month": "2026-11",
  "total_deliveries": 420,
  "on_time_deliveries": 386
}
~~~

**Critical condition:** the query is accurate only when each row represents the exact unit to count. If one order emits multiple delivery events, normalize/deduplicate per business rules to prevent miscounting. Data minimization never excuses corrupting metric integrity.

### 8.3. Aggregated outputs still require assessment

If a province/month has only one order, or repeated filtering can isolate a person, recipients may infer personal details. Assess report granularity, filter controls, linkable public sources, and download privileges.

Safeguards to consider: merging small cells, limiting slice combinations, suppressing overly rare groups, assessing differencing attacks, and restricting exports. Minimum thresholds, statistical techniques, or query checks must match specific data and policy; **no single universal small-group threshold guarantees anonymity**.

### 8.4. Before/after comparison

| Aspect | Copy and join everything | Early aggregation with needed fields |
| --- | --- | --- |
| **Customer data in analytics warehouse** | May hold names, contacts, addresses, transactions, history. | May need zero identifying fields for this metric. |
| **Linkability** | Higher due to many granular attributes co-occurring. | Typically lower, though small groups and filters still need review. |
| **Permission scope** | Readers of joined tables view multiple data domains. | Report viewers see only needed metrics. |
| **Sensitive copy count** | Intermediate tables, joins, exports, and logs multiply copies. | Limits intermediate tables and controls retention. |
| **Utility** | Broad ad-hoc potential yet easily outgrows purpose. | Answers the business question cleanly and simplifies scope verification. |

Reducing data shrinks the **volume of info exposable** at the destination; it does not claim zero risk or automatic compliance with every legal condition.

## 9. Aggregate impact from access privileges and dependency chains

Another scenario occurs when services share **one technical identity or overly broad privileges**. Even without joining tables physically, one account can read across many sources.

~~~mermaid
flowchart LR
    C["Over-privileged analytics identity"] --> A[("Customer Profile")]
    C --> B[("Delivery")]
    C --> D[("Orders")]
    A --> J["Join / reporting workspace"]
    B --> J
    D --> J
    J --> E["Derived table"]
    E --> F["Dashboard / export"]
    E -. "Copy" .-> G[("Backup / snapshot")]
    J -. "Temp data" .-> H[("Temporary store")]
~~~

Here, aggregate impact depends on both **blast radius** (damage scope if one identity or component is abused) and **sensitivity of the data covered by those privileges**.

Key controls include:

1. **Task- and dataset-scoped permissions:** separate read rights on raw identifying sources from rights to view summaries.
2. **Dedicated service identities:** avoid reusing one warehouse-wide account across every pipeline.
3. **Column, row, and export controls:** restrict queryable tables/columns, API fields, and download rights.
4. **Transformation and lineage tracking:** know which sources, purposes, and permissions produced an output.
5. **Copy and retention governance:** control temp tables, snapshots, backups, staging datasets, and export files.
6. **Anomaly monitoring:** configure alerts for notable query patterns or export volumes per risk and need.

**Protect beyond the final datastore:** privileges on ETL tools, notebooks, dev environments, and logging can create bypasses back to source data.

## 10. Tying aggregate impact to classification and data maps

### 10.1. Multi-level classification

Organizations can label at multiple levels:

- **Field:** phone number, address, order ID, secret.
- **Table or dataset:** group of columns and records in context.
- **Derived output:** join outputs, aggregates, models, or dashboards.
- **Exports and copies:** downloaded files, partner feeds, backups, or tests.

A practical governance rule is **inheriting the source's protective label as a cautious default**, then re-evaluating based on output structure and linkability. Never downgrade solely because a name column was dropped or swapped for an ID; equally, avoid mechanically keeping a high tier once outputs are verified and approved for a different release scope.

### 10.2. Key metadata

| Inventory/data map attribute | Purpose |
| --- | --- |
| **asset_id / derived_asset_id** | Distinguish source from derived assets. |
| **source_assets / transformations** | Record lineage, joins, filters, enrichment, or aggregation. |
| **business_purpose / owner** | Identify business need and accountable role. |
| **fields / granularity / row_scope** | Document input and output data scope. |
| **classification / rationale** | Record label and justification after aggregate review. |
| **impact_scenario / impact_rating** | Record scenario, assumptions, and impact rating. |
| **recipients / access_policy** | Authorized people, groups, services, and third parties. |
| **retention / copies / deletion_points** | Track intermediate data, logs, exports, backups, tests, and purge timing. |
| **evidence / reviewed_at / triggers** | Verification checks and reassessment triggers. |

### 10.3. Illustrative assessment record

~~~yaml
# Governance metadata example; does not enforce permissions or prove compliance.
assessment_id: aggregate-impact-orders-01
derived_asset_id: analytics.delivery_performance
business_owner: delivery_analytics
source_assets:
  - order.delivery_events
  - order.customer_profiles
purpose: delivery_performance_by_province_and_month
transformation:
  initially_proposed: join_raw_sources
  selected: aggregate_from_required_delivery_fields
data_scope:
  fields:
    - delivery_province
    - delivery_month
    - on_time_flag
  rows: reporting_period_only
  output_granularity: province_month
impact_scenario:
  event: unauthorized_export_of_output
  evaluated_questions:
    - presence_of_personal_identifiers
    - small_group_inference
    - joinability_with_external_data
    - extent_of_exposed_records
impact:
  scale: illustrative_low_moderate_high_critical
  rating: requires_review_of_actual_output
classification:
  source_label: confidential
  output_label: pending_owner_review
controls:
  - least_privilege_dataset_access
  - no_unneeded_identifiers_in_analytics
  - small_group_and_query_review
  - controlled_exports
  - logs_without_raw_personal_data
retention:
  source_schedule_ref: approved_order_schedule
  derived_schedule_ref: approved_analytics_schedule
review_triggers:
  - new_join_source
  - more_granular_reporting
  - new_external_recipient
  - larger_export_scope
evidence:
  - input_output_schema_review
  - data_lineage_review
  - access_and_export_tests
  - retention_job_results
~~~

**Reading the example properly:** this is a proposed assessment record, not a policy engine. Statuses like “pending” or “requires_review” intentionally mark unapproved items; never auto-label output “Public” merely because a GROUP BY ran.

## 11. Lifecycle controls to reduce cumulative impact

### 11.1. Before collection

Define the concrete use case and strip unneeded fields. If a product only needs provincial reporting, do not collect exact addresses or identifiers for reporting by default. New collection requests should be reviewed by data owners with relevant specialists when needed.

### 11.2. During storage and combination

Keep data domains appropriately separated; cap query, column, and row permissions. Perform only needed joins; govern mapping tables, pseudonyms, and temp tables. Verify join key integrity: a bad join not only corrupts results but can leak another person's details into output rows.

### 11.3. Upon export or display

Return only purpose-fit DTOs or reports, bounding granularity, row count, filters, and export rights. Masking limits UI exposure, yet **does not remove the field from the database**. Verify APIs, queries, export files, and logs alike.

### 11.4. When transferring to partners

Check recipients, usage terms, field/row scope, onward sharing, and retention limits. Statistical recipients do not inherently need granular records. For personal data or specially regulated datasets, approval workflows and processing bases must be vetted under applicable rules.

### 11.5. Logs, tracing, queues, and temp tables

Observability must suffice for troubleshooting without spawning new sensitive datasets. Full request body logs, DLQs piling up payloads, notebooks caching query outputs, or uncleaned temp tables elevate aggregate impact. Log only needed metadata; govern permissions, retention, and deletion.

### 11.6. Backups and test data

Backups can retain full derived sets even after primary stores are purged. Staging/test environments should prefer synthetic data; if de-identified data is used, assess re-identifiability and access rights. Never copy secrets or raw production data without valid need and approval.

### 11.7. When purpose ends

Set retention from processing needs, applicable obligations, and approved policies. Enforce across source data, derived datasets, caches, temp tables, exports, logs, and backups via fitting mechanisms. Where backups cannot delete single records immediately, enforce post-restore reconciliation and appropriate retention cycles.

## 12. Testing aggregate impact and enforcement gaps

| Requirement | Practical test | Pass indicator |
| --- | --- | --- |
| No out-of-purpose compilation. | Inspect analytics pipeline input schemas and queries. | No unneeded columns or join sources remain for approved reports. |
| Authorized derived access only. | Query using service/staff accounts from unrelated duties. | Cannot view out-of-scope fields, tables, or records. |
| Bulk export limits enforced. | Attempt export with a standard role; check fields and rows. | Blocked or returns only scoped slice. |
| Rows not confused with unique people. | Reconcile row counts vs. unique IDs using synthetic data. | Impact scale reports avoid arbitrary double-counting. |
| Aggregated outputs reviewed. | Test small cells, overlapping filters, and differencing queries on fake data. | Protections/reviews exist where individuals could be inferred. |
| Logs store no granular details. | Submit synthetic data with marker strings; inspect logs/traces/DLQs. | Sensitive values absent outside permitted scope. |
| Test copies and backups match policy. | Inspect seed sources, read permissions, retention, and restore plans. | No unowned or unscheduled copies exist. |
| New join sources trigger review. | Simulate pipeline/schema change. | Requires impact review and output reclassification before widening access. |

### What to measure?

Track **derived datasets missing owners**, **joined sets lacking sensitivity review**, **accounts with cross-domain read access**, **exports containing unneeded fields**, **copies without retention**, and **share of pipeline changes re-assessed**.

Metrics are diagnostic tools, **not absolute proof that data cannot be re-identified or systems are risk-free**.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding table impact scores together. | Double-counts or misses linkage amplification. | Assess aggregate-level scenarios and consequence rationale. |
| Thinking each field is “non-sensitive” so the joined set is safe. | Overlooks inference and re-identification. | Evaluate data combinations, permissions, and auxiliary sources. |
| Assuming GROUP BY always creates anonymous data. | Leaks info via small groups or repeated filtering. | Assess outputs, granularity, and queries in context. |
| Treating low risk score as low data classification. | Lowers protection despite high potential impact. | Record impact, likelihood, controls, and classification separately. |
| Looking only at row counts. | Ignores unique individuals, ultra-sensitive fields, or secrets. | Record scale and data traits; eliminate double-counting. |
| Assessing only the final analytics warehouse. | Temp tables, logs, retries, exports, tests, and backups still hold raw data. | Build complete data maps and check every node. |
| Sharing raw tables “for flexible analysis later.” | Expands out-of-purpose usage. | Define business questions, grant needed slices, govern expansions. |
| Assuming display masking suffices. | APIs and databases still return granular data. | Enforce projections, row-scoping, and permissions at trusted layers. |
| Auto-inheriting one source's label as final label. | Misses increased sensitivity or verified coarsening. | Assess and approve derived dataset labels explicitly. |
| Failing to update when sources/partners change. | Impact records and permissions go stale. | Wire reviews into change management and periodic cadences. |

## 14. Practical exercise: two designs for a recruiting system

**Context.** A recruiting platform has these assets:

- **Applications:** candidate ID, applied role, submission time, status.
- **Candidate Contacts:** candidate ID, name, email, phone.
- **Interviews:** candidate ID, interview schedule, technical evaluation.
- **Reports:** monthly application totals by role and status.

Analytics wants to measure time-to-hire and proposes merging all data into one shared table accessible to anyone with dashboard access. Operations also wants to copy that table to staging for testing.

### Requirements

1. Distinguish **impact of a single candidate record** from **impact of the combined table**. Identify at least three factors amplifying consequences if the shared table leaks.
2. Write a confidentiality-loss scenario with asset, field types, unauthorized recipient, scope, and conditions needing evaluation.
3. Propose minimum fields for the **monthly time-to-hire by role** report. Are contact details and interview evaluation notes needed in the summary report?
4. Examine re-identification risk from statistics when a role has very few applicants. Propose two ways to curb inference.
5. Design a processing diagram showing sources, transformations, outputs, logs, backups, and staging; identify owners and label-review points.
6. Propose at least five tests covering permissions, payloads, test data, copies, and retention.
7. If a source expands with an especially sensitive field, describe what triggers aggregate impact reassessment prior to launch.

### Solution hints

The joined table links identifiers to applied roles, schedules, and evaluations, elevating potential privacy, reputational, and fairness harm to candidates upon unauthorized access. Assess **unique candidate count**, recipients, and actual contents; avoid assuming one fixed impact level across all recruiting datasets.

The time-to-hire report may need only **candidate ID or suitable counting unit, timestamps, role, and status** in a trusted processing layer, outputting aggregates. Absent a clear business need, keep contacts and detailed notes out of the reporting store. Small cells need individual-inference review, alongside filter and export limits. Staging should use synthetic or appropriately de-identified and reviewed data; avoid copying tables holding private evaluations verbatim.

Representative tests: unprivileged account queries granular API; inspect dashboard output schemas; test small groups and intersecting filters; search logs/traces for fake marker strings; verify copy permissions and retention; verify adding join sources triggers label and purpose review.

## 15. Aggregate impact assessment checklist

Before approving data compilation, combination, or sharing of derived data, ask:

1. **Which dataset is being assessed?** Are sources, joined tables, reports, and copies clearly separated?
2. **What is the concrete purpose?** Are all proposed fields, records, and sources truly needed?
3. **Does joining reveal new info?** Which identities, addresses, histories, or attributes become inferable?
4. **Is the true scale established?** Row counts differ from unique individuals; are there duplicates or multi-version records?
5. **Is the impact scenario clear?** Who gets unauthorized access, via which point, to what data, and with what consequences?
6. **Were CIA and risk evaluated separately?** Were raw score addition and conflating impact with likelihood avoided?
7. **Did the owner review output labels?** Are upgrades or downgrades properly substantiated?
8. **Can data be minimized at source or before transit?** Can statistics fulfill the need instead of granular records?
9. **Are small groups and inference queries controlled?** Was combinability with external info checked?
10. **Does the data map include secondary points?** Are logs, queues, temp tables, exports, backups, staging/tests, and recipients covered?
11. **Do retention and deletion cover every copy?** Is there execution evidence, valid exceptions, and a restore workflow?
12. **Is there a verification and reassessment plan?** Who owns review when fields, sources, scale, or purposes change?

**Aggregate impact requires evaluating data in relationship and usage context, rather than assessing isolated fields or adding independent scores.** Gathering and joining can raise identifiability, consequence scale, and privilege scope; conversely, carefully designed statistical aggregation can trim exposed data. Assessments must translate into **accurate derived-asset classification, data and recipient limits, controls at every processing point, responsible retention/deletion, and verification evidence** across the entire lifecycle.
