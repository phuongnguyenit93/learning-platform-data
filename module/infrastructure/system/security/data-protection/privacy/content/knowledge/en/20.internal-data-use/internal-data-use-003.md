# Separating Operational and Analytical Data

A learning platform has a `students` table storing accounts, emails, enrollment details, and learning results. Initially, the academic department used this table to grant course access, grade work, and issue certificates. Later, the analytics team was granted read access to the entire database to build a “learning effectiveness” dashboard; another dashboard joined grade data with CRM lists to recommend new course sales. Reports ran fast, but chart creators viewed personal data beyond their need, historical data was retained longer than the original activity, and deletion requests in the learning system never reached the analytics store.

The problem is not merely an SQL query missing a `WHERE` clause. **Data needed to operate for an individual is not inherently data permitted for analysis across every purpose.** When the same store and the same permissions serve both teams, the boundary between service delivery, quality evaluation, statistics, and marketing is easily erased.

This lesson belongs to the **Internal Data Use** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The focus of **separating operational and analytical data** (*operational/analytical data separation*) is designing technical and organizational boundaries so data is collected, transmitted, accessed, transformed, aggregated, retained, and deleted according to **defined purpose, processing conditions, necessity, and data subject rights**. The topic connects directly to Privacy by Design, purpose limitation, collection minimization, transparency notices, consent and choice where applicable, sharing, vendor management, data lifecycle, and privacy impact assessment.

> **Principle:** Separating operational and analytical data must separate **the ability to use data for a different purpose**, not merely separate storage locations. A warehouse hosted in another cloud account that receives entire profiles and lets every analyst join data at will **is not** an effective privacy protection approach.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish operational data, analytical data, aggregated reports, and derived data; explain why separating **by purpose** matters more than OLTP/OLAP labels.
2. Evaluate a `source → event/ETL → warehouse → dashboard/AI` flow by asking: who, which data, why, which recipients, for how long, and what rights users have.
3. Choose among physical separation, logical separation, column/row separation, and separation by dataset, consumer, tenant, and purpose.
4. Design data contracts with field allowlists, purpose IDs, source lineage, authorization, and retention.
5. Apply aggregation, pseudonymization, or anonymization substantively, without treating `hash(email)` as automatically anonymous.
6. Build a multi-zone warehouse architecture: controlled raw landing, validated core, purpose-specific marts, aggregates, and bounded exports.
7. Design access permissions, row-/column-level policies, purpose-bound service accounts, and export controls.
8. Reconcile rectification, erasure, restriction, objection, and consent changes/withdrawals across source data, caches, events, warehouses, feature stores, and vendors.
9. Write negative tests to detect out-of-purpose use, cross-tenant leakage, re-identification, replay, or data returning from backups.
10. Assess impacts on data subjects and prove boundaries actually work, rather than relying solely on architecture diagrams.

## 2. Definitions: “Operational” and “Analytical” Are Not Legal Labels

**Operational data** serves specific system operations: authentication, enrollment, storing submissions, grading, recording transactions, sending service notifications, support, or issuing certificates. This data typically resides in OLTP systems, APIs, and services requiring record-level accuracy.

**Analytical data** serves measurement, reporting, statistics, experimentation, trend discovery, modeling, or prediction. It may reside in a warehouse, lakehouse, OLAP database, notebook, BI tool, feature store, or a materialized table inside the same database.

**Derived data** includes outputs generated from other data: course completion rates, “dropout risk,” engagement scores, customer segments, embeddings, or forecasts.

| Dimension | Operational | Analytical |
| --- | --- | --- |
| Question | “Has learner A submitted Lesson 4?” | “What is the weekly completion rate for Lesson 4?” |
| Data needed | Exact person's record, exact course, status | Selected fields, multiple periods, sometimes aggregated metrics only |
| Freshness | Usually near real-time | Depends on need: hourly, daily, batch |
| Identifier keys | May require user ID | Can reduce identifiability or aggregate |
| Typical permissions | By task, account, and tenant | By dataset, purpose, role, column, and granularity |
| Retention limit | Per business operation, obligations, and rights | Per analytical purpose, may differ from source |
| Specific risks | Wrong person, wrong permissions, wrong outcome | Joining multiple sources, re-identification, purpose reuse |

**Do not infer** that data entering OLAP stops being personal data, or that “internal use” allows arbitrary processing. Data carrying pseudonymous IDs or predictions tied to a learner can still link back to an individual.

## 3. Three Boundaries Must Be Separated Simultaneously

A sound design considers **three distinct layers**.

1. **Technical boundary:** sources, storage, databases, schemas, data pipelines, networks, and service accounts.
2. **Authorization boundary:** who may read which fields, in which tenant, for what purpose, and whether they may export/join/feed into models.
3. **Purpose and legal boundary:** whether a specific analytical activity may be performed on that dataset, subject group, and timeframe under applicable rules.

```mermaid
flowchart TD
    OP["Operational System: record-level accuracy"] --> G{"Purpose + Minimization Gate"}
    G -->|"Serves approved reporting"| T["Minimized / reduced-identifiability dataset"]
    G -->|"Conditions not met"| X["Do not transfer to analytics"]
    T --> D["Analytical Storage with owner and retention"]
    D --> A{"Role + Tenant + Purpose Policy"}
    A --> BI["Aggregated dashboard"]
    A --> R["Person-level analysis if genuinely needed and permitted"]
    A --> M["Model/AI if separately assessed"]
    OP --> DS["Rights Orchestrator"]
    DS --> D
    DS --> BI
    DS --> M
```

Separating databases while keeping one admin account that accesses both source and analytics is **physical separation without permission separation**. Separating permissions while still copying out-of-purpose data into the analytics store is **permission separation without purpose separation**. Saying “we only use aggregated figures” while the dashboard supports drill-down to personal emails is **surface display separation without usage-capability separation**.

## 4. Why Separate? Concrete Impacts on Individuals

| Risk | Scenario | Impact on learners |
| --- | --- | --- |
| Out-of-purpose use | Exam scores used for certification are joined with ads | Profiled and marketed to outside expectations |
| Over-collection | Warehouse copies entire ticket contents/personal profiles | Loss of control over unnecessary data |
| Over-exposure | Analysts can download lists with emails and scores | Increased risk of disclosure and misuse |
| Cross-linking | Data from two schools joined via a global ID | Exposes learning context across organizations |
| Over-retention | Raw events and BI exports kept indefinitely | Data continues to be used after purpose ends |
| Inaccuracy | Profile corrected at source, but derived score unchanged | Inaccurate evaluation of capability or behavior |
| Hard to fulfill rights | Deleted in Learning DB, yet remains in warehouse | Rights request is fulfilled incompletely |
| Re-identification | Group stats dashboard has only 1–2 people | Individual learner's score can be inferred |
| Decision impact | Model uses learning history to screen scholarships | Risk of unfairness, lack of explanation and redress |
| Lack of transparency | Notice only mentions “operating courses” | Subjects unaware of personalized analysis |

**Privacy harm does not require a cyberattack.** An analyst with technically valid access who uses data outside approved activities can still cause significant impact.

## 5. Legal Principles and Reference Standards

### 5.1. Vietnam Framework to Check Against

**Personal Data Protection Law No. 91/2025/QH15** was enacted on 26/06/2025 and takes effect on **01/01/2026**. When an organization collects, uses, or aggregates personal data for analytics, the principles that must be reviewed include:

- **Article 9:** if an activity relies on consent, consent must satisfy requirements on voluntariness, content, clarity, and **by each specific purpose**; silence cannot be treated as consent.
- **Article 11:** on collecting, analyzing, and aggregating data; Clause 1 requires prior consent for collection, **unless otherwise provided by law**, and Clause 3 concerns analysis/aggregation activities from sources permitted for processing.
- **Article 19:** cases of processing without consent under statutory conditions; must be assessed accurately, without assuming “product improvement” automatically qualifies as an exception.
- Provisions on data subject rights, retention, sharing, and impact assessment alongside **Decree 356/2025/NĐ-CP** may be relevant depending on the organization, data categories, and activities.

The law does not say “putting data into a separate database permits using it for any analysis.” One must examine **whether the source data is validly processed, for which purpose, by whom, with what transparency, and under what specific conditions**.

### 5.2. European Union GDPR

When **GDPR** actually applies:

- **Article 5(1)(a)–(f)**: lawfulness, fairness, transparency; purpose limitation; minimization; accuracy; storage limitation; integrity and confidentiality.
- **Article 6**: appropriate processing basis and conditions for new activities; compatibility of further processing must be assessed where relevant, rather than inferred from being the same organization.
- **Article 9**: specific conditions when processing special categories of data under GDPR.
- **Article 25**: data protection by design and by default; cites measures such as pseudonymization and limiting amount, processing extent, storage, and accessibility.
- **Articles 28/30**: obligations regarding processors and records of processing activities as applicable.
- **Article 35**: DPIA prior to processing when the type of activity is likely to result in high risk.
- **Article 89(1)**: safeguards for research, statistical processing, and purposes within its scope. **Not a blanket exception to use any data “for research.”**

**GDPR and Vietnamese law have different mechanisms, terminology, and scopes of application.** The technical patterns in this lesson implement controls; they do not establish a lawful basis or replace legal documentation.

### 5.3. Reference Frameworks

The NIST Privacy Framework supports managing privacy risk by processing activity. Measures such as separating permissions, restricting queries, or reducing data can support implementing principles; **framework adoption should not be treated as legal compliance certification**.

## 6. Step 1: Inventory Operational Flows Before Opening Analytics

Before creating a data lake, build a **data inventory and data-flow map** describing:

| Field | Meaning | Example |
| --- | --- | --- |
| `sourceSystemId` | Operational source system | `learning_service` |
| `sourceOfTruth` | Authoritative place allowed to edit source data | `grades_db` |
| `dataClass` | Data category | Scores, progress, account, tickets |
| `sourcePurposeId` | Current purpose | `course_delivery` |
| `analysisPurposeId` | Proposed analytical purpose | `learning_quality_metrics` |
| `subjectGroups` | Relevant groups of people | Learners, children where applicable |
| `identifiers` | Linking keys | `studentId`, `tenantId` |
| `authorizedRecipients` | Approved consumers/roles | BI service, academic team |
| `dataPath` | Transmission path and copies | DB → outbox → ETL → warehouse |
| `retentionRuleRef` | Lifecycle rule | By purpose and conditions |
| `rightsMechanism` | Locate, rectify, restrict, erase | Subject mapping + reconciliation |
| `policyOwner` | Approver/maintainer | Data owner + privacy review |
| `lastVerifiedAt` | Last architecture reconciliation | Sourced timestamp |

The map should include **caches, indexes, logs, dead-letter queues, data exports, notebooks, model features, and backups**, not only the SQL tables drawn in the main architecture diagram.

### 6.1. Must Record *Purpose Delta* Too

For instance, grade data is collected for operations and issuing certificates. If the Data Team proposes analyzing which courses have high failure rates, quality analysis must be assessed at the necessary level. If Marketing proposes using individual grades to target ads for courses “for struggling learners,” that is a **different purpose and impact**, not automatically allowed just because both use the `score` field.

## 7. Step 2: Classify Analytical Purposes

Do not lump everything under an `analytics` code.

| Illustrative Purpose ID | Business question | Minimal data to consider | Output format |
| --- | --- | --- | --- |
| `course_quality_aggregate` | Which lessons have many incomplete learners? | Course ID, lesson ID, status, period | Statistics with protection thresholds |
| `service_reliability_metrics` | What is the submission error rate? | Error code, timestamp, session type | Aggregated metrics |
| `student_progress_support` | Who needs learning support? | Class-scoped ID, appropriate progress | Authorized support list |
| `fraud_security_monitoring` | Are there anomalous behaviors? | Necessary logs and signals | Alerts per security workflow |
| `product_experiment_metrics` | Did a UI change improve effectiveness? | Target event, experiment group, timestamp | Reduced-identifiability metrics |
| `personalized_recommendation` | Which courses should be suggested to a person? | Assessed feature set | Person-linked recommendations |
| `marketing_segmentation` | Which cohort should be targeted with ads? | Separate marketing conditions/scope if valid | Segments, with profiling risks |
| `research_statistical_study` | What trends serve research? | Research dataset and safeguards | Statistics or study under conditions |

Naming a purpose **does not create a processing basis**. Before granting data, determine legal conditions, compatibility where applicable, necessity, notices, and rights. If marketing conditions are lacking, **do not grant the source merely because the analyst names the dataset “quality_metrics.”**

## 8. Step 3: Choose the Lowest Data Level That Meets the Need

Consider a priority order from least to most person-linked:

1. **Unlinked aggregated metrics** with appropriate group thresholds and query protections.
2. **Reduced-identifiability datasets** that remain linkable only within strict limits for a specific purpose.
3. **Pseudonymous row-level data** needed for longitudinal analysis, still governed as personal data when linkable.
4. **Row-level data with personal/sensitive IDs**, only when necessity is proven and conditions are met.
5. **Full operational replica**, typically a high-risk option requiring special justification of necessity; never the default.

### 8.1. Example: Replacing Raw Data with Metrics

Business request: “What was the completion rate of Course C in November?”

**High-risk approach:** export all `student_id, full_name, email, score, submission_text, completion_timestamp` to the analyst, and let them count manually.

**Minimized approach:** compute the count of eligible learners and completions inside an authorized class/calculator; publish only group results meeting appropriate protection thresholds. If individual inference risk remains due to very small cohorts or overlapping queries, apply additional controls.

**Critical distinction:** a dataset with “only course ID and count” can still leak information if a class has only one learner or the viewer knows exactly who belongs to the cohort. Removing emails cannot be taken as definitive proof of anonymization.

## 9. Architectural Separation Levels

| Pattern | Protection capability | Risks/limitations |
| --- | --- | --- |
| Same DB, role-based views | Easy to start, logical controls | Owners/DB admins may still read broadly; easy to join |
| Separate operational and analytics schemas | Separates read/write, versioning, retention | Shared infrastructure; cross-schema permissions need control |
| Separate account/schema warehouse | Easier to apply least privilege, data contracts | If copying full raw with broad rights, privacy does not improve |
| Purpose-specific datamarts | Provides exact fields per use case | Multiple datamarts create more copies/retention tracking |
| Aggregate-only service | Limits person-linked data for reports | Cannot solve all row-level tasks; must guard against inference |
| Separate compute + secure enclave/sandbox | Isolates sensitive workloads | Higher cost; still needs lawful purpose and evidence |
| Federated query / analysis in place | Avoids data duplication where appropriate | Runtime queries can still over-read; requires strong policies |
| Other privacy-preserving computation | Can reduce exposed data depending on method | Does not automatically prove anonymity; utility/risk limits |

No single pattern fits every organization. The right question is **what level of separation suffices to prevent specific risks given our resources, features, laws, and operational capabilities**.

### 9.1. Storage Separation Differs from Purpose Separation

A company can have two independent warehouses, yet an analyst holds read tokens for both and can join the data on a laptop. True protection requires controlling:

- Permissions by purpose, dataset, column, row, and tenant;
- Export and notebook access;
- Ability to join with identity mappings;
- Service accounts and credentials;
- Temporary storage, shared files, and reports;
- Downstream purposes when results flow into products/CRM;
- Audits and testing of bypass paths.

## 10. Recommended Architecture: Operational → Governed Analytics

```mermaid
flowchart LR
    U["Learner"] --> OP["Operational APIs: Auth/Enrollment/Grades"]
    OP --> OLTP[("Operational DB")]
    OP --> OUT["Scoped Transactional Outbox"]
    OUT --> BUS["Restricted Event Bus topic"]
    OLTP --> EX["Approved Extractor / CDC Filter"]
    BUS --> G{"Purpose + Schema + Identity Gate"}
    EX --> G
    G -->|"Fails"| STOP["Stop / valid quarantine"]
    G -->|"Passes"| Z1[("Restricted Landing Zone")]
    Z1 --> Z2["Quality + Minimization"]
    Z2 --> Z3[("Purpose-specific Datamarts")]
    Z3 --> AGG["Aggregate reporting"]
    Z3 --> ROW["Authorized person-level analytics"]
    Z3 -. "Separate assessment" .-> AI["Feature/AI"]
    OP --> RIGHTS["Rights Orchestrator"]
    RIGHTS --> Z1
    RIGHTS --> Z3
    RIGHTS --> AI
```

**Explanation:** the operational system serves as the authoritative source; data extraction selects only required fields and the right tenant; the landing zone has retention limits and an owner; datamarts are separated by purpose; outputs are controlled. The Rights orchestrator must know everywhere data was sent so it can update them when valid requests arrive.

### 10.1. Do Not Start with `SELECT *`

A `CDC → raw_lake → every consumer` architecture is often chosen “for future use.” Without defined purposes and boundaries, it builds an expansive data-joining store. Prefer **per-field-group and per-purpose data contracts**, rather than relying on table names or ungated auto-discovery.

## 11. Data Lakes/Lakehouses Need Zones with Distinct Permissions

| Zone | Purpose | Data allowed | Controls |
| --- | --- | --- | --- |
| `restricted_landing` | Validate permitted incoming data | Only scoped payloads needed | Narrow ACLs, TTL, no free analyst reading |
| `validated_core` | Standardize data from proper source and quality | Scoped IDs, field allowlist | Lineage, quality, versioning, and retention |
| `purpose_marts` | Datasets for each approved purpose | Only appropriate fields/periods/tenants | ABAC/RLS/column masking, separate accounts |
| `aggregate_publication` | Metrics with minimal individual linkability | Group metrics with guardrails | Small-group suppression, query review |
| `restricted_personal_analytics` | Permitted person-level analysis | Pseudonymous or identifiable when needed | Temporary access, purpose, export limits |
| `sandbox_experiments` | Model experimentation/evaluation | Synthetic/fake data preferred | No production export by default, TTL |
| `published_reports` | Reports for authorized recipients | Verified outputs only | Recipient groups, expiry, and versioning |

Do not assume a “raw zone” can ingest everything and be evaluated later. **The act of copying into raw is itself a processing activity**, requiring appropriate conditions, data limits, and retention upfront.

## 12. Filter Data at the Point of Extraction: *Select Before Replicate*

Problem: build a dashboard of course completions.

**Anti-pattern:**

```sql
-- Do not use as the default approach for analytical data.
CREATE TABLE analytics_raw_students AS
SELECT * FROM operational.students;
```

This exports every existing column and automatically carries along new columns after every migration if similar CDC is enabled. Instead, design an approved query/ETL:

```sql
-- Illustrative example, based on an authorized source and valid purpose.
SELECT
    e.tenant_id,
    e.course_id,
    DATE_TRUNC('week', e.completed_at) AS completion_week,
    COUNT(*) AS completed_enrollments
FROM operational.enrollments AS e
WHERE e.status = 'completed'
  AND e.tenant_id = :authorized_tenant_id
  AND e.completed_at >= :approved_start
  AND e.completed_at < :approved_end
GROUP BY
    e.tenant_id,
    e.course_id,
    DATE_TRUNC('week', e.completed_at);
```

**Note:** the example counts enrollments, **not unique individuals** if a person can re-enroll. If the metric must count unique people, design appropriate deduplication logic inside the authorized zone and export only the result. Tenant and time-window parameters must come from an approved backend/plan; queries do not establish their own processing basis.

### 12.1. “Field Reduction” Is Not Enough If Exported for the Wrong Purpose

A dataset containing only `student_id, completion_status` can still be used for grade-based ad targeting. **Consumers, downstream purposes, and joining permissions** must be controlled, not just column counts.

## 13. Pseudonymization: Useful, Not Anonymous

`student_id` can be replaced with a scope-specific code to reduce exposure in datamarts. Yet data can still link back to a person via mapping tables, linking keys, auxiliary data, or behavioral patterns.

| Technique | How it reduces risk | What not to infer |
| --- | --- | --- |
| Opaque random ID | Contains no direct email | Unlinkable while mapping exists |
| HMAC with secret key and context | Hard to guess ID from email if governed well | Completely anonymous; linkable within same scope |
| Salted hash | Reduces direct guessing in some contexts | Hashed email stops being personal data |
| Age/score bucketing | Reduces granularity | Zero re-identification risk |
| Group-threshold aggregation | Reduces inferring a person from one result | Safe against every query sequence |
| Properly designed differential privacy | Can bound statistical disclosure per model | Eliminates need to analyze purpose, epsilon, privacy budget |
| Synthetic data | Avoids direct use of real profiles when built/evaluated properly | Any synthetic set guaranteed not to memorize real data |

### 13.1. Separate Identity Crosswalks from Datamarts

```mermaid
flowchart LR
    ID[("Identity Service: student_id")] --> M["Scoped Token Service"]
    M --> X[("Crosswalk: narrow access + audit")]
    M --> P["Analytics subject token per purpose/tenant"]
    P --> D[("Datamart: token + metrics")]
    D --> BI["Approved charts"]
    X --> R["Rights lookup / correction / erasure"]
    R --> D
```

The goal is that **analytics teams lack default read access to the crosswalk**. Yet authorized DSAR handlers still need a mechanism to locate relevant records for rectification/erasure where applicable. “Deleting the mapping so nobody can find records again” can break rights fulfillment without truly anonymizing the data.

### 13.2. Scope Tokens by Purpose

If one stable token is used across learning reports, marketing, HR, and anti-fraud, the organization inadvertently creates a **global correlator**. Where feasible, generate tokens per **tenant and purpose**, and control rekeying/re-identification. If two sources must be joined, require explicit review rather than using one global ID to join unconditionally.

## 14. Aggregation and Small-Group Disclosure Risks

A report showing “average score in a one-person cohort” virtually reveals that person's score. Even a group of a few people can have scores inferred if the viewer knows the others.

Techniques to consider:

- Publish only groups large enough relative to risk and context;
- Merge courses, periods, or regions to avoid tiny cells;
- Block drill-down to individual data rows without appropriate permission/conditions;
- Restrict repeated queries, intersecting filters, or **differencing attacks**;
- For sensitive/high-volume statistics, consider differential privacy with utility and budget evaluation;
- Check dimensions and linkability before releasing tables to recipients;
- Avoid “suppressed” values that can be deduced by subtracting from totals.

### 14.1. Example of Inference Across Two Reports

Report A: “Class X has 20 learners, average score 8.0.” Report B: “Class X excluding learner Y has 19 learners, average score 8.1.” Someone can deduce Y's approximate score from the difference of the two totals, even though neither dashboard displays emails or individual scores.

**Minimum group size is not an absolute proof of safety.** Evaluate query sets, what the viewer already knows, and the potential impact of inference.

## 15. Access Controls: Role, Attribute, Purpose, and Tenant

RBAC (*role-based access control*) answers “who is an analyst”; it is insufficient to decide “which data may this analyst view **for which purpose and which tenant**.”

A policy can evaluate:

- `principalRole`: job function and task;
- `approvedPurposeId`: evaluated purpose;
- `datasetClass`: sensitivity level and data type;
- `tenantScope`: organization/class partition;
- `allowedColumns`, `allowedRows`: field/record limits;
- `approvalRef`: approval or work ticket;
- `accessExpiry`: session-bound temporary access;
- `outputPolicy`: whether export, publishing, or joining is allowed;
- `legalConditionRef` and rights/consent status where relevant.

**Purpose must come from a trusted backend and authorization mechanism.** Never accept a caller passing `purposeId="research"` in an HTTP header and grant broad read access.

### 15.1. Permission Boundaries in a Multi-Tenant Learning Platform

An instructor for Class A permitted to view Class A's grades for academic assessment **is not permitted** to open Class B's dashboard. An analyst for School X may view completion rates for School X per agreement; **they must not use the same account to join grades across all schools**.

Do not equate a globally unique learner ID with global access permission.

## 16. PostgreSQL Example: RLS Protects Tenants, Does Not Create a Lawful Purpose

Assume a datamart has columns: `tenant_id, analytics_subject_id, course_id, completion_percent`. Engineers can use PostgreSQL Row-Level Security as one layer:

```sql
-- Illustrative example: requires a standard DB role without BYPASSRLS.
ALTER TABLE analytics.course_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.course_progress FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_analytics_read
ON analytics.course_progress
FOR SELECT
TO analytics_reader
USING (
    tenant_id = current_setting('app.authorized_tenant_id', true)
);

GRANT SELECT (
    tenant_id,
    course_id,
    completion_percent
) ON analytics.course_progress TO analytics_reader;
```

**Critical limitations:**

- `app.authorized_tenant_id` is only safe when set from a **trusted authentication context** and the application role cannot arbitrarily alter the tenant. A custom GUC can be set within a session; production must control assignment, roles, connection pooling, and bypass paths.
- Owners, superusers, or roles with `BYPASSRLS` may have different capabilities; actual configuration and operational controls are required.
- RLS on one table does not protect file exports, search indexes, caches, BI extracts, or vendors.
- A tenant-based policy does not check purpose. For single-purpose data, dataset/role/service authorization and access-point policies are still required.
- Someone may be permitted to see aggregates but not person-level analysis; those two output levels must be separated further.

The example illustrates **one protective layer**, not a complete production recipe.

## 17. Data Contracts Between Operational and Analytical Teams

Instead of “the BI team needs DB read access,” sign a **data contract with an owner and version**.

```yaml
contractId: learning-quality-aggregate-v3
producer: learning_service
consumer: approved_learning_quality_pipeline
sourcePurpose: course_delivery
targetPurpose: course_quality_aggregate
dataClasses:
  - scoped_course_reference
  - lesson_completion_event
allowedFields:
  - tenant_ref
  - course_ref
  - lesson_ref
  - completion_date_bucket
explicitlyExcludedFields:
  - learner_email
  - full_name
  - support_ticket_text
  - full_submission_content
identityModel: no_direct_identifier_in_export
tenantBoundary: mandatory
legalReviewRef: REVIEW-REQUIRED
noticeReviewRef: NOTICE-REQUIRED
retentionRuleRef: ANALYTICS-RETENTION-APPROVED
qualityChecks:
  - schema_allowlist
  - tenant_scope
  - event_de_duplication
  - small_group_output_review
rightsPropagation: required_when_data_remain_linkable
consumers:
  - learning_quality_dashboard
forbiddenConsumers:
  - marketing_crm
  - independent_advertising
reviewStatus: pending
changeTriggers:
  - new_field
  - new_purpose
  - new_recipient
  - new_tenant_scope
  - retention_change
  - identity_resolution_change
```

This is an educational sample. `reviewStatus` is supplied by the governance server/process, not a client-set flag to legitimize an activity. Permissions and actual data must be tested at the producer, event, warehouse, and output layers.

## 18. CDC, Event Buses, and ETL: Do Not Broadcast Excess Data

**Change Data Capture (CDC)** or event streaming is useful for feeding analytics, but pipelines that “mirror every operational table change” easily copy unneeded fields.

### 18.1. Minimized Event Schema

**Anti-pattern:**

```json
{
  "eventType": "LessonCompleted",
  "studentId": "STUDENT-123",
  "studentEmail": "example@sample.test",
  "fullName": "Nguoi Hoc Demo",
  "supportCaseText": "private content",
  "courseId": "C-12",
  "score": 85,
  "eventAt": "2026-11-20T10:00:00Z"
}
```

**More purpose-aligned example:**

```json
{
  "schemaVersion": 3,
  "eventType": "LessonCompleted",
  "tenantRef": "SCHOOL-A",
  "courseRef": "C-12",
  "lessonRef": "L-03",
  "eventDateBucket": "2026-11-20",
  "purposeRef": "course_quality_aggregate",
  "eventId": "EVENT-EXAMPLE-001"
}
```

The second version supports analyzing event-count trends, though it **cannot count unique learners**, and inference risks may remain in small classes. If unique-person counts are genuinely needed, compute the count inside an authorized zone or use a scoped pseudonymous key after assessment. Do not automatically add `studentId` to every event “for convenience.”

### 18.2. Control Sinks from the Extraction Point

```text
Operational source:
  - business logic, permissions, and record-level accuracy

Approved extractor:
  - schema allowlist, purpose, tenant, legal/notice review
  - reduce columns and identifiability where possible

Event/ETL:
  - per-consumer ACLs, TTL/DLQ, dedupe, versioning, replay policy

Purpose-specific datamart:
  - access controls, lineage, retention, rights propagation

Reports:
  - aggregate guardrails / restricted personal-level output
```

**An encrypted topic does not replace purpose review.** A producer might emit clean events, yet a marketing consumer replaying the entire history creates an out-of-scope new purpose.

## 19. Handling Historical Data When Adding a New Analytical Purpose

A tough scenario: an enterprise has ten years of operational data and wants to train a course-completion forecasting model. The fact that data remains in the DB does not mean every record may be reused.

Assess:

1. **Collection source and original notice:** in what context was the data collected?
2. **New purpose:** is it compatible with the old purpose under applicable law, or are new conditions required?
3. **Data categories:** does it contain sensitive scores, children's data, tickets, health info, or third parties?
4. **Necessity:** can aggregated metrics, synthetic data, fewer years, or fewer columns suffice?
5. **Rights status:** are there related restriction, objection, erasure, or consent-withdrawal requests?
6. **Processors/geography:** are there new vendors, clouds, or data transfers?
7. **Retention:** are the source data and features still permitted to be kept?
8. **Human impact:** is the model assistive or making decisions affecting rights and opportunities?
9. **Transparency:** do published explanations reflect the activity?
10. **Evidence:** are decisions, owners, impact assessments, and tests recorded?

Never answer any of the above with “the data already exists.”

### 19.1. Reminder on Statistical Analysis and Research

Under GDPR, specific rules govern further processing for statistics/research alongside safeguards when relevant conditions are met; **it is not a waiver of all obligations**. For Vietnam, examine Article 11 and corresponding provisions rather than copying EU exceptions or bases into every domestic operation.

## 20. Consent, Objection, and Processing Conditions When Separating Purposes

A screen saying “Allow course quality measurement” does not necessarily authorize all three activities:

1. Counting aggregated completions to improve content.
2. Predicting individual learning capability.
3. Using learning results for advertising segmentation.

The three activities differ in **purpose, data categories, identifiability, individual consequences, and potentially legal basis/conditions**. Any activity relying on consent must meet specific consent requirements under applicable law; activities using another basis/exception still require appropriate evaluation and transparency.

### 20.1. Status at Point of Extraction and Point of Use

```mermaid
sequenceDiagram
    participant U as Learner
    participant P as Preference/Policy Service
    participant O as Operational Service
    participant E as ETL / Event Consumer
    participant W as Analytical Datamart
    U->>P: Change choice for purpose A
    P-->>O: Policy version + effective state
    P-->>E: State change
    E->>P: Check current permission before processing
    alt Conditions met for purpose A
        E->>W: Write scoped fields and rows
    else Conditions no longer met
        E-->>W: Stop pipeline/purpose A and handle old data per rules
    end
    W-->>P: Scoped status reconciliation result
```

**Receiving a `ConsentChanged` event alone is insufficient** if the pipeline fails to check current active conditions at runtime, especially with slow queues, retries, and backfills. If another activity is permitted under a different basis, withdrawing consent for purpose A **is not a command to delete all data** in purpose B; distinguish which part is affected.

### 20.2. Do Not Delegate Legal Decisions to the Client

A request with `purposeId="internal_analytics"` sent by the frontend is not automatically valid. Producers/ETL must retrieve **the approved purpose per activity, actual consumer permissions, and subject state** from trusted sources. Analytics Services must not alter the payload's purpose field to bypass limits.

## 21. Data Subject Rights in a Multi-Store Architecture

When operational and analytical data are separated, data subject rights cannot stop at the source system.

| Right/request | Operational system | Analytical system | Specific challenges |
| --- | --- | --- | --- |
| Access/copy | Locate profiles, submissions, scores | Locate linkable datamarts, features, outputs | Pseudonyms or derived tables lacking emails |
| Rectification | Edit authoritative source | Update copies, personal metrics, recompute if needed | Reports and features using stale versions |
| Restriction of processing | Mark restricted scope | Block consumers/queries, restrict exports and backfills | Warehouse lacks knowledge of old events |
| Objection | Classify purpose and conditions | Stop or evaluate activity per applicable right | Confusing quality metrics with marketing |
| Consent withdrawal | Record effective state of choice by purpose | Stop dependent consent-based activities | Workers holding stale consent snapshots |
| Erasure/end of life | Identify erasable parts and retention exceptions | Handle row-level, features, raw, exports, and processors | Replicas, snapshots, backups, models |
| Explanation request | Provide relevant processing info | Accurately list data categories, purposes, and recipients | Missing or inaccurate data lineage |

**Not every request leads to deleting all copies.** Analyze applicable conditions, retention obligations, rights of others, and activities with distinct purposes. Yet never use “the warehouse is internal” to exclude it from review scope.

### 21.1. ID-Based Data Lookup Path

```text
Verified subject identity
  ├─ operational_student_id
  │   ├─ enrollment / grade / submission
  │   └─ source change version
  ├─ analytics crosswalk (restricted)
  │   ├─ tenant + purpose scoped token
  │   └─ warehouse rows / derived features
  ├─ report exports / BI cache
  ├─ third-party processor (if any)
  └─ backup / restore rights replay controls
```

Only staff assigned to rights handling should access authoritative mapping tools. **Do not grant crosswalk access to every analyst** for convenient joins.

## 22. Source of Truth, Versioning, and Data Accuracy

Source data can change after the warehouse has extracted it:

- A learner updates their display name.
- An instructor adjusts a grade due to a scoring error.
- A submission is invalidated following an audit conclusion.
- A course changes status.
- A restriction-of-processing request takes effect.
- Duplicate IDs are merged after a user previously created two accounts.

If analytics lacks **versioning and lineage**, reports can rely on incorrect values without users having any way to tell.

### 22.1. Appropriate Sync Strategies

| Data type | Approach | Notes |
| --- | --- | --- |
| Contact profile | Upsert by stable ID and source version | Avoid using email as the primary key |
| Enrollment status | State-change events, ordering/version | Prevent stale events from overwriting newer state |
| Corrected grades | Source correction event + recompute affected metrics | Need audit mechanism for valid historical values |
| Statistical snapshots | Recompute per period when source changes | Avoid double counting and stale caches |
| Personal features | Recompute/retire features with provenance | Models/consumers may still use old features |
| Published results | Tag reporting period and data version | Do not silently alter issued reports if workflow prohibits it |

### 22.2. Distinguish Accurate History from Stale Data

A system may need to retain both **the grade at certificate issuance** and **the subsequently corrected grade** for accountability. Do not blindly overwrite all history or keep all history indefinitely; define purpose, authoritative source, point-in-time accuracy, and retention.

## 23. Retention Must Not Be “Inherited Indefinitely” from Source

An operational DB may retain records under academic obligations. Analytical datamarts **do not inherently inherit the same retention period** if the distinct purpose does not need that duration.

| Copy | Lifecycle question | Control direction |
| --- | --- | --- |
| Operational row | Still needed to deliver service/records? | Rules per purpose and obligations |
| Event broker | How long is replay needed? | Topic TTL, consumer ACLs, separate DLQs |
| Restricted landing | How long to validate incoming data? | Approved short TTL, delete excess files |
| Validated datamart | How much history is needed? | Rolling window or aggregation |
| Notebook/CSV export | Does it truly need long persistence? | Download/export limits, managed workspace, TTL |
| BI cache/index | Can it be rebuilt from source? | TTL, invalidation, view permissions |
| Feature store | Are old features still valid and accurate? | Versioning, retention limits, rights hooks |
| Model artifact | Still linked to personal data? | Assess training/provenance and obligations |
| Backup/snapshot | Will restore re-expose data? | Rights re-application workflow, backup retention |
| Third-party processor | What happens when processing purpose ends? | Contracts, confirmation, and reconciliation |

### 23.1. Deletion at Source Is Not the End

```mermaid
flowchart TD
    A["Rights decision or retention event"] --> B["Operational Source"]
    A --> C["Rights / Lifecycle Registry"]
    C --> D["Event + Retry Policy"]
    C --> E["Datamart + BI Cache"]
    C --> F["Feature Store / Model Pipeline"]
    C --> G["Processor / Vendor"]
    C --> H["Backup Restore Control"]
    B --> I["Reconciliation Evidence"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"All target destinations verified?"}
    J -->|"Not yet"| K["Track partial/failures and remediate"]
    J -->|"Verified"| L["Honest response within scope"]
```

Do not mark an entire workflow `completed` simply because an OLTP `DELETE` succeeded. Evidence is needed that target destinations were handled per applicable scope and exceptions.

## 24. Replay, Backfill, and Restore: Three Sources of Data “Resurrection”

**Replay** re-processes messages; **backfill** recomputes or reloads historical data; **restore** recovers snapshots. All three can bring back personal data that was previously rectified, restricted, or erased.

Example:

1. Learner A withdraws consent for personalized analytics.
2. Real-time consumers stop processing.
3. One month later, the data team runs a backfill from old event archives.
4. ETL fails to check active state and recreates A's profile.
5. The datamart exports the profile to CRM.

Root cause: **rights handling was tied to a one-time table deletion rather than rules evaluated on every subsequent use**.

### 24.1. Layered Prevention

- Store rights/consent decisions with version and effective timestamps per purpose.
- Enforce *point-of-use authorization* before writing or sending new data.
- Reject jobs using stale policy versions or re-evaluate within exact scope.
- Track which records belong to which subject and purpose to fulfill rights.
- Design post-snapshot rights/policy replay before restoring into production.
- Reconcile destinations where record-level lookup/deletion is infeasible rather than hiding limitations.
- Distinguish data permitted to be kept for another obligation from data barred from continued use for a stopped purpose.

**Tombstones** are a marking technique, but tombstones themselves can contain personal identifiers and require retention/security. Using tombstones also does not automatically address copies held by external processors.

## 25. Analytics Sandboxes, Notebooks, Exports, and Result Sharing

Many risks occur **after** a datamart already has policies: analysts download CSVs to personal machines, copy into shared sheets, send dashboard screenshots, or run notebooks that log payloads.

Controls to consider:

- Provide data through managed workspaces rather than sending raw files;
- Use fake/synthetic data for development, debugging, and demos when appropriate;
- Restrict downloads, copies, and public sharing by data category/purpose;
- Grant temporary access by ticket, role, tenant, owner, and expiration;
- Review queries posing join/re-identification risks or bulk exports;
- Check outbound connections from notebooks → external endpoints, model endpoints, Git repos, and object buckets;
- Do not send personal info into logs, traces, exceptions, or support chats;
- Establish lifecycle deletion workflows for notebooks/outputs containing personal data;
- Separate metadata exploration permissions from permission to view personal contents;
- Monitor with clear purpose and minimal data, without excessive employee surveillance.

### 25.1. Research Datasets Differ from Production Datasets

Exploratory analysis should start with **synthetic data** if sufficient to test logic. If research genuinely needs production records, granting access must be **proportionate**, with purpose/legal assessment, column/person/period limits, output controls, retention limits, and recipient review. Do not turn the word “research” in a notebook's name into an unlimited usage license.

## 26. AI, ML, and Feature Stores: New Purposes May Hide in Outputs

A lesson recommendation model may only need a feature like “completed foundational knowledge” rather than all grades, emails, and support notes. Feeding operational data into a feature store creates **derived data** linkable to an individual.

| Component | Risk | Control questions |
| --- | --- | --- |
| Training dataset | Historical data from different purpose | Source, law, subject groups, retention |
| Feature store | Builds long-lived profiles | Which features truly needed, who reads, expiry |
| Inference output | Inaccurate prediction labels | Explanation, verification, correction, or appeal where applicable |
| Embeddings/vector DB | Can trace back to personal documents | Metadata, permissions, deleting vectors and indexes |
| Model logs | Prompts or IDs leak into observability tools | Redact before logging, retention limits |
| Vendor API | Payload leaves organization | Role, purpose, region, contract |
| Re-training/backfill | Restricted data reused | Review rights validity and pipeline |
| Decision automation | Impact on certificates/scholarships | Risk/rights assessment under applicable law |

**Separating datasets from OLTP does not automatically solve AI risks.** Evaluate outputs and consequences on individuals, not only inputs. Nor can one simply claim to “untrain” a model by deleting one row; evaluate specific technical measures and limitations.

## 27. Processors and External BI/Analytics SaaS

If using external BI or analytics SaaS tools, an “internal” dashboard may still transmit data to a processor or independent recipient.

Document:

1. Each party's role and purpose-determination authority.
2. Data types sent and how excess fields are stripped.
3. Storage/processing locations, remote support access, and subprocessors.
4. Contracts/instructions, security protections, retention, and offboarding.
5. Whether data is used to improve services or train models.
6. Channels for answering DSARs, rectifying/restricting/erasing, and supplying evidence.
7. Whether data transfers to an independent controller for another purpose.
8. Whether cross-border transfer assessments and procedures are required.

Do not assume “TLS, a DPA, and a domestic region” satisfy all conditions. Nor assume **every vendor qualifies as a processor**; assess actual roles.

## 28. Monitoring and Proving Boundaries Are Effective

Metrics help governance teams detect drift:

| Metric | Usefulness | Limitation |
| --- | --- | --- |
| % of datasets with purpose/owner | Shows governance coverage | Inventory may still be incomplete |
| Unapproved data contract fields | Detects schema creep | Must also inspect raw payloads |
| Queries violating tenant/column guards | Detects permission flaws | Do not wait for real-world leakage |
| Exports containing personal IDs | Controls outputs | Metadata must also be protected |
| New consumers on a topic | Detects purpose drift | Same-named consumer can change purpose |
| DSAR reconciliation completion rate | Assesses rights fulfillment capability | Closed ticket does not equal all sinks |
| Volume/age of raw zones and DLQs | Monitors retention | Small volumes can still be sensitive |
| Small-group datasets | Detects disclosure risk | Group size alone is insufficient |
| Runtime payloads matching contracts | Detects excess data copying | Must test actual schemas/fields |
| Backfills respecting rights states | Verifies anti-resurrection controls | Requires drills and evidence |

**There is no need to collect detailed learning histories of every analyst to “measure privacy.”** Prefer purposeful access audits, technical metrics, and narrow log access.

### 28.1. Minimal Evidence

A review record may store:

- Data map and purpose registry versions;
- Schema/contract version, owner, and approvals;
- ACL/RLS/ABAC test results;
- Sample test payloads without real data;
- Row/field counts, retention checks, and status;
- Rights propagation workflows/rules;
- Dashboard versions, metric definitions, publish scopes;
- Risk register, approvers, and review due dates.

**Do not retain full learner profiles in audits just to prove you protected them.**

## 29. YAML Policy Model: One Purpose per Datamart

```yaml
datasetId: course_quality_aggregate
owner: learning_analytics_data_owner
producer: approved_learning_metrics_extractor
purposeId: course_quality_aggregate
legalAssessmentRef: LEGAL-REVIEW-PENDING
dataClasses:
  - course_reference
  - weekly_completion_count
tenantScope: mandatory
identificationLevel: aggregated_with_disclosure_review
directIdentifiersAllowed: false
crosswalkAccess: not_required
allowedConsumers:
  - course_quality_dashboard
deniedConsumers:
  - marketing_campaign_worker
  - independent_advertising_sdk
rawAccess:
  roles:
    - platform_privacy_engineering_when_approved
  defaultDenied: true
outputRules:
  requireSmallGroupRiskCheck: true
  exportScope: approved_internal_aggregate_only
retention:
  ruleRef: ANALYTICS-QUALITY-RETENTION
  expiryAction: delete_or_reaggregate_as_approved
rights:
  upstreamSourceRef: learning_operational_db
  propagationRef: rights_reconciliation_workflow
  restoreReapplyRequired: true
reviewTriggers:
  - new_data_field
  - new_use_case
  - new_consumer
  - new_external_recipient
  - retention_change
  - identity_mapping_change
approvalStatus: pending
```

The `approvalStatus: pending` field reminds us that **a policy is not a self-sufficient legal basis**. A real system must read policies from a trusted governance source and deny when conditions are unmet; do not let consumers alter `purposeId` to gain access.

## 30. TypeScript Example: Purpose- and Column-Aware Analytics Gate

This educational snippet illustrates the **technical evaluation portion** over a backend-approved decision. It does not determine lawful basis or handle all exceptions.

```ts
type AnalystPrincipal = {
  principalId: string;
  roles: readonly string[];
  authorizedTenants: readonly string[];
  approvedPurposeIds: readonly string[];
};

type DatasetPolicy = {
  datasetId: string;
  tenantId: string;
  purposeId: string;
  allowedRoles: readonly string[];
  allowedColumns: readonly string[];
  active: boolean;
  policyVersion: number;
};

type AnalyticsQueryRequest = {
  datasetId: string;
  tenantId: string;
  purposeId: string;
  columns: readonly string[];
};

type PolicyDecision =
  | { allow: true; version: number }
  | { allow: false; reason: string };

function authorizeAnalytics(
  principal: AnalystPrincipal,
  policy: DatasetPolicy,
  request: AnalyticsQueryRequest,
): PolicyDecision {
  if (!policy.active) return { allow: false, reason: "inactive_policy" };
  if (request.datasetId !== policy.datasetId) {
    return { allow: false, reason: "dataset_mismatch" };
  }
  if (
    request.tenantId !== policy.tenantId ||
    !principal.authorizedTenants.includes(request.tenantId)
  ) {
    return { allow: false, reason: "tenant_denied" };
  }
  if (
    request.purposeId !== policy.purposeId ||
    !principal.approvedPurposeIds.includes(request.purposeId)
  ) {
    return { allow: false, reason: "purpose_denied" };
  }
  if (!principal.roles.some((r) => policy.allowedRoles.includes(r))) {
    return { allow: false, reason: "role_denied" };
  }
  if (
    request.columns.length === 0 ||
    request.columns.some((c) => !policy.allowedColumns.includes(c))
  ) {
    return { allow: false, reason: "column_denied" };
  }
  return { allow: true, version: policy.policyVersion };
}
```

### 30.1. Security Boundaries of the Example

- `principal` must come from trusted authentication/authorization; do not use client-supplied roles/tenants/purposes.
- `policy` must come from an approved, versioned, access-controlled registry.
- `request.columns` are only field names; a real query builder must constrain dataset lists, joins, filters, SQL injection, and export paths.
- `aggregate` queries differ from `row-level` queries: **row-level policies, granularity, small-group guards, and personal-data access rights** are also needed.
- An allow decision may still need to check DSAR states, consent/processing conditions, and retention for records/periods.
- This gate does not govern data once exported to files or notebooks.
- Do not turn `authorizeAnalytics` into a generic endpoint executing arbitrary user-entered SQL.
- Code does not prove a purpose is lawful; that is an independent assessment task.

## 31. Sample Unit and Integration Tests

```ts
import { describe, expect, it } from "vitest";

const principal: AnalystPrincipal = {
  principalId: "analyst-demo",
  roles: ["learning_metrics_reader"],
  authorizedTenants: ["school-A"],
  approvedPurposeIds: ["course_quality_aggregate"],
};

const policy: DatasetPolicy = {
  datasetId: "course_quality_mart",
  tenantId: "school-A",
  purposeId: "course_quality_aggregate",
  allowedRoles: ["learning_metrics_reader"],
  allowedColumns: ["course_id", "completion_week", "completed_count"],
  active: true,
  policyVersion: 7,
};

const request: AnalyticsQueryRequest = {
  datasetId: "course_quality_mart",
  tenantId: "school-A",
  purposeId: "course_quality_aggregate",
  columns: ["course_id", "completed_count"],
};

describe("operational/analytics boundary", () => {
  it("allows a scoped aggregate query", () => {
    expect(authorizeAnalytics(principal, policy, request))
      .toEqual({ allow: true, version: 7 });
  });

  it("denies a request for direct identifiers", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      columns: ["course_id", "student_email"],
    })).toEqual({ allow: false, reason: "column_denied" });
  });

  it("denies cross-tenant access", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      tenantId: "school-B",
    })).toEqual({ allow: false, reason: "tenant_denied" });
  });

  it("does not reuse learning metrics permission for marketing", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      purposeId: "marketing_segmentation",
    })).toEqual({ allow: false, reason: "purpose_denied" });
  });

  it("rejects a suspended policy", () => {
    expect(authorizeAnalytics(principal, {
      ...policy,
      active: false,
    }, request)).toEqual({
      allow: false,
      reason: "inactive_policy",
    });
  });
});
```

These are **illustrative logic** tests not executed in a repository. Integration tests must verify the backend prevents fabricating `principal`, the DB does not bypass RLS, consumers cannot read out-of-scope topics, dashboards cannot drill down, exports do not leak new data classes, replays do not resurrect records, and rights states are reconciled.

## 32. Operational–Analytical Separation Test Matrix

| ID | Test scenario | Expected result |
| --- | --- | --- |
| SPLIT-01 | Analyst reads operational `students` table directly | Denied without appropriate task/approval |
| SPLIT-02 | Datamart only needs course count, but extractor uses `SELECT *` | Blocked by contract review |
| SPLIT-03 | Date-of-birth column added to operational schema | Does not auto-propagate to analytics |
| SPLIT-04 | Producer has source rights, but new consumer is unapproved | Blocked by topic/dataset ACL |
| SPLIT-05 | Quality-reporting purpose relabeled as marketing | Backend policy blocks arbitrary purpose switching |
| SPLIT-06 | User limited to tenant A queries tenant B | Blocked at backend and data layer |
| SPLIT-07 | BI cache key missing tenant | Test detects cross-organization leakage |
| SPLIT-08 | RLS enabled, yet application role has BYPASSRLS | Boundary-bypass configuration detected |
| SPLIT-09 | Query session lets client set tenant GUC directly | Untrusted client value not used for decisions |
| SPLIT-10 | Dataset removes emails but keeps global token | Assess linkability; do not declare anonymous |
| SPLIT-11 | Analyst reads crosswalk table | Denied without necessary DSAR/identity permissions |
| SPLIT-12 | Group statistics result has only one learner | Identifiable value not published automatically |
| SPLIT-13 | Two overlapping dashboards allow deducing one score | Review differencing risk; constrain output |
| SPLIT-14 | Dashboard has drill-down button to individual IDs | Row-level access separated from aggregate reading |
| SPLIT-15 | Raw data in landing zone readable by all notebooks | Test fails; narrow permissions |
| SPLIT-16 | Landing file lacks TTL | Retention control flags error |
| SPLIT-17 | Analyst downloads CSV to unmanaged laptop | Export policy/controls detect and handle |
| SPLIT-18 | BI snapshot retained past purpose end | Retention drift detected |
| SPLIT-19 | Event schema adds `submission_text` | Gate blocks non-allowlisted fields |
| SPLIT-20 | DLQ holds sensitive payload from ETL failure | Appropriate redaction/ACLs/TTL and cleanup |
| SPLIT-21 | Marketing consumer subscribes to progress topic | Blocked for lacking purpose/recipient approval |
| SPLIT-22 | Employee alters purpose ID in request | Backend rejects without authorization/approval |
| SPLIT-23 | Data batch sent to unlisted AI vendor | Blocked/reviewed for recipient and lawful scope |
| SPLIT-24 | Crosswalk token shared across multiple schools | Assess cross-linking risk and prevent |
| SPLIT-25 | Learner changes email in operational DB | Datamart does not rely on stale email as key |
| SPLIT-26 | Course grade is corrected | Scoped datasets/features recomputed with evidence |
| SPLIT-27 | Correction event arrives late | Stale version does not overwrite newer data |
| SPLIT-28 | Learner requests linkable data in warehouse | Controlled, scoped identity lookup exists |
| SPLIT-29 | Rectification done at source while BI shows stale error | Not marked complete before reconciliation |
| SPLIT-30 | Consent for purpose A withdrawn | Corresponding consent-dependent activities halt |
| SPLIT-31 | Ad consent withdrawn while certificate obligation remains | Valid data for other purposes not mistakenly deleted |
| SPLIT-32 | Queue job created before choice change | Active status checked at point of use |
| SPLIT-33 | Replay historical data after erasure request | Does not regenerate unauthorized processing |
| SPLIT-34 | Backup restore contains data prior to edit/erasure | Rights reapplied post-snapshot before serving |
| SPLIT-35 | Model features built from restricted data | Reviewed/recomputed/retired per applicable scope |
| SPLIT-36 | Vector index still holds rights-processed data | Index and copy deletion/update verified |
| SPLIT-37 | Raw logging captures tokens, emails, full answers | Minimized at log emission point |
| SPLIT-38 | Bad aggregation counts enrollments instead of unique learners | Caught by metric definition/tests |
| SPLIT-39 | Children's data added to ad dataset | Special protections reviewed; excluded by default |
| SPLIT-40 | BI partner claims “no storage” yet keeps backups | Contracts, data, retention, and evidence checked |
| SPLIT-41 | Analyst granted broad rights because “internal” | Least privilege by task/tenant/purpose |
| SPLIT-42 | New analytics system lacks an owner | Release gate requires owner and data map |
| SPLIT-43 | Warehouse moved to another cloud region | Regions/logs/backups and transfers assessed if relevant |
| SPLIT-44 | Anonymized-name dataset has rare cohorts | Do not declare anonymized automatically |
| SPLIT-45 | Export path sends personal data to support chat | Detected/blocked as out-of-scope |
| SPLIT-46 | Notebook used to train out-of-purpose model | Review use case; do not legitimize via “research” name |
| SPLIT-47 | No DSAR connector into feature store | Log blind spot and remediate before use when needed |
| SPLIT-48 | All unit tests pass, yet new field leaks at runtime | Integration/network/data-flow tests fail |
| SPLIT-49 | Analytics used to decide scholarship eligibility | Review accuracy, fairness, transparency, and impact |
| SPLIT-50 | Two DBs separated, yet admin account and exports shared | Not considered full boundary separation |

**Method:** Each test case must specify synthetic data, purpose and legal review state, actor, tenant, policy version, command/event, expected outcome, evidence, and failure handling. Testing **denial paths** is just as important as testing happy paths.

## 33. Case Study: Separating a Learning System and Analytics Dashboards

### 33.1. Context

Platform A serves multiple schools and operates:

- `identity_db`: accounts, emails, and IDs;
- `enrollment_db`: classes, courses, statuses;
- `grade_db`: grades, correction history;
- `submission_store`: individual and group assignments;
- `support_service`: tickets with free-text contents.

Management wants:

1. A school-level course completion rate dashboard.
2. A list of at-risk learners needing academic support.
3. Personalized new-course recommendations.
4. Advertising segments based on progress and grades.

The initial proposal was to copy every table into a warehouse, grant analysts `SELECT *`, and let each dashboard join freely. That design is **unsuitable as a default**.

### 33.2. Separating Purposes

| Purpose | Needs individual identification? | Technical options to assess |
| --- | --- | --- |
| School completion dashboard | Usually not in output | Count/group by tenant, control small groups |
| Support lagging learners | Possibly, within permitted scope | Class/instructor datamart, narrow permissions |
| Course recommendations | May use selected features | Assess data classes/AI/vendors and choice separately |
| Grade-based advertising | Different purpose, significant impact | **Do not auto-enable** from learning purpose; independent review |
| Grade/certificate corrections | Needs accurate source | Edit rights in operational DB and reconcile datamarts |

### 33.3. Redesigned Architecture

```mermaid
flowchart TD
    S["Identity / Enrollment / Grades"] --> C["Approved Data Contracts"]
    C --> P{"Purpose + Minimization Gate"}
    P --> M1[("Aggregate Quality Mart")]
    P --> M2[("Restricted Learner Support Mart")]
    P -. "Only if separately assessed" .-> M3[("Recommendation Features")]
    P -. "Not allowed automatically" .-> M4["Marketing Segmentation"]
    M1 --> B1["School-level dashboard"]
    M2 --> B2["Approved instructors/advisors"]
    M3 --> B3["Recommendation service if conditions met"]
    S --> R["Rights + Source Version Registry"]
    R --> M1
    R --> M2
    R --> M3
```

Outputs have distinct owners. The unapproved advertising purpose **has no active datamart or consumer**, rather than building it upfront and promising to use it only when allowed.

### 33.4. Pre-Release Testing

- Generate fake data with two schools, a learner in two courses, corrected grades, and a one-person class.
- Ensure School A's report cannot read or indirectly infer School B's data.
- Prove dashboards do not show emails/phone numbers and apply small-group protections.
- Prove BI accounts cannot read `submission_store` or the crosswalk table.
- Prove `SELECT *`/new fields are blocked by contracts.
- Prove grade correction requests update relevant datamarts.
- Prove backfill jobs do not recreate inappropriately rights-processed data.
- Prove SDKs/AI/CRM do not receive out-of-purpose payloads.
- Confirm retention limits for landing, events, warehouse, and exports.
- Reconcile learner notices with actual flows and recipients.

### 33.5. Definition of Done

Only state “data has been separated” when evidence covers **collected data volume, purposes, permissions, tenants, sources, retention, subject rights, and outputs**. Systems may have remaining technical limitations that must be documented explicitly; never substitute a pretty diagram for test results.

## 34. Step-by-Step Implementation Plan for Development Teams

| Phase | Tasks | Exit criteria |
| --- | --- | --- |
| 1. Discovery | Map operational sources, consumers, purposes, and rights | Know which data, from where, used by whom |
| 2. Classification | Separate aggregate, person-level support, AI, and marketing | Condition/impact reviews completed per purpose |
| 3. Design | Purpose-scoped datamarts, schema allowlists, ID scoping | Owners, versions, retention, and test plans exist |
| 4. Engineering | Producer filters, policy gates, tenant/RLS, minimal audit | Negative tests pass across access points |
| 5. Test data | Synthetic data, metric accuracy, small-group guards | No real data used outside conditions |
| 6. Lifecycle | DSAR mapping, rectification/erasure, replay, and restore | Reconciliation and limitation handling exist |
| 7. Review | Data owner, privacy/legal/security where relevant | Mandatory conditions satisfied |
| 8. Go-live | Scoped canary/rollout with rollback | Runtime payloads match contracts |
| 9. Operations | Drift monitoring, periodic access reviews/rights tests | New risks handled by proper owners |

### 34.1. “Moving to a Warehouse” Is Also a Processing Activity

Never use “infrastructure project” as an excuse to skip evaluation. Creating copies, granting access, changing storage regions, or enabling event consumers can alter purposes, exposure, and risks.

## 35. Anti-Patterns and Fixes

| Anti-pattern | Why it is wrong | Fix |
| --- | --- | --- |
| “Internal data can be used for anything” | Purposes and bases do not auto-expand | Purpose-specific legal/notice review |
| “Separate OLAP means privacy is solved” | Permissions/exports and data remain too broad | Separate tech + permissions + purpose |
| “Raw zone takes everything for flexibility” | Copies unneeded data and expands retention | Filter before replication, allowlist |
| “Removing email makes it anonymous” | Tokens/attributes remain linkable | Assess linkability and crosswalks |
| “Global hash of student ID for easy joins” | Creates global correlator | Scope tokens by tenant/purpose where feasible |
| “Analyst RBAC is enough” | Role does not specify purpose/tenant/rows | ABAC/RLS/field/export controls |
| “Dashboard only shows counts so no leaks” | Small groups or subtraction reveal individuals | Aggregation disclosure review |
| “Backups are exempt from DSARs” | Restores can bring data back | Rights replay and restore drills |
| “Consent off in UI means warehouse is clean” | Queues, snapshots, vendors unaddressed | Point-of-use policy + reconciliation |
| “Deleting at source is enough” | Datamarts and features remain | Lineage/deletion graph |
| “Analysts use admin accounts for reports” | Violates least privilege | Scoped service accounts or datamarts |
| “Inferred data is not personal data” | Profiles can affect people | Assess outputs/accuracy/rights |
| “Naming it research makes it allowed” | Purpose carries legal conditions | Review actual activity under law |
| “Encryption makes data non-personal” | Still linkable with keys/means of identification | Classify accurately |
| “Closing notebook deletes exports” | Files, caches, and checkpoints persist | Store in managed workspaces with retention |
| “100% green pipelines mean proper purpose” | Tests often only check data transfer success | Negative tests and runtime monitoring |

## 36. Operational–Analytical Separation Review Checklist

- [ ] Distinct operational purpose and each actual analytical purpose defined.
- [ ] Applicable law, processing bases/conditions, purpose compatibility, and transparency obligations reviewed.
- [ ] “Internal” or “research” labels not used as default processing authorization.
- [ ] Data inventory/lineage covers sources, events, warehouse, caches, exports, AI, backups, and recipients.
- [ ] Producer, consumer, data owner, and approver assigned per dataset.
- [ ] Data filtered at extraction; schema allowlists enforced without automatic `SELECT *`.
- [ ] Aggregates chosen when sufficient; per-person used only with justified need/conditions.
- [ ] Small-group, drill-down, and overlapping-query checks mitigate individual inference.
- [ ] Pseudonymous tokens authorized and scoped by purpose/tenant where appropriate.
- [ ] Crosswalks kept separate, not granted to analysts by default.
- [ ] Service identities, IAM, RLS/ABAC, and row/column masking tested with real permissions.
- [ ] Clients cannot forge purpose/tenant to bypass policy.
- [ ] Export, notebook, file-share, and API/model endpoint permissions restricted.
- [ ] Landing, validated, datamart, and output zones have retention and owners.
- [ ] Events/DLQs/logs apply data minimization and TTL, avoiding out-of-scope sensitive payloads.
- [ ] New consumers or schema changes pass through purpose/data contract review.
- [ ] Learning data, grades, and tickets not automatically routed into CRM/ads.
- [ ] If using AI, inputs/outputs, features, vendors, and individual impacts are assessed.
- [ ] Mechanism exists to locate linkable analytical data by subject for rights fulfillment.
- [ ] Grade/email corrections at source reconcile with scoped copies/derivatives.
- [ ] Consent withdrawal/objection/restriction honors exact purpose and conditions without deleting unrelated data.
- [ ] Replay, backfill, and restore do not restart restricted processing.
- [ ] Backups, SaaS processors, and transfers/regions reviewed where relevant.
- [ ] Negative tests cover cross-tenant, cross-purpose, row-level, exports, and small groups.
- [ ] Concrete evidence shows out-of-purpose flows are blocked at runtime.
- [ ] Privacy impact assessments conducted when activity nature/scope/risk requires.
- [ ] Drift monitoring, action owners, and periodic reviews exist without excessive logging.
- [ ] Compliance evidence retains minimal data with dedicated access and retention.

## 37. Self-Check Questions and Practice Exercise

### 37.1. Questions

1. What is the difference between operational data, analytical data, and derived data?
2. Why does separating two databases not necessarily prevent out-of-purpose use?
3. Explain the three boundaries to control: technical, authorization, and legal/purpose.
4. Can the “count completions” problem be solved without exporting each learner's email?
5. Why is `SELECT *` in CDC/ETL a risk when schemas evolve?
6. Does a `course_quality_aggregate` purpose permit grade-based ad segmentation?
7. How does a pseudonym ID differ from genuinely anonymous data?
8. Why does reusing the same token across all tenants and purposes increase linkability?
9. What can a report with a two-learner cohort reveal, even without names?
10. What does RLS protect, and what bypass paths still need attention?
11. Why can a client-sent `purposeId` never decide query permissions on its own?
12. A course enrollment class may hold two records for the same learner. Which metric is affected?
13. What happens if a grade is corrected at source without updating the feature store?
14. Is withdrawing marketing consent a command to delete all valid certificates?
15. What must a backfill job do to avoid regenerating out-of-scope erased/restricted data?
16. A data warehouse lacks emails but holds tokens and a crosswalk: can personal data still exist?
17. An analyst exports a CSV to a laptop; which boundaries were crossed?
18. Why must AI generating per-learner scores be evaluated for both outputs and impact?
19. How does Article 11 of Law 91/2025/QH15 relate to collection, analysis, and aggregation?
20. How do GDPR Articles 5/25 support data minimization and default access limits?
21. When should you evaluate the need for a DPIA or corresponding impact assessment?
22. What evidence proves a datamart genuinely serves only its permitted purpose?
23. Why can “not found” in analytics not serve as proof that data is absent across all sinks?
24. How do you verify after a restore that learners' rights remain in effect?

### 37.2. Capstone Exercise

Suppose Platform A has:

- `identity_db` holding emails and account info;
- `learning_db` holding grades, progress, and certificates;
- `submission_bucket` holding assignments that may contain multi-person data;
- `support_service` holding support tickets;
- `event_broker` recording learning events;
- `analytics_warehouse` holding raw events and aggregated tables;
- `feature_store` holding predicted dropout risk;
- `marketing_crm` wanting data to pitch advanced courses;
- `backup_archive` with scheduled snapshots.

The organization serves multiple schools, and one learner can belong to two tenants. There is a request to build a class completion dashboard and support learners needing intervention. In parallel, Marketing proposes grade-based ad targeting, while the Data Team wants to test AI on ticket history.

**Tasks:**

1. Draw **before/after data-flow diagrams** for operations, statistics, individual support, AI, and marketing.
2. Build a **purpose → data classes → source → output granularity → consumer → condition/legal review → retention** table.
3. Identify at least **ten data fields** to drop or reduce in one of the proposed flows.
4. Design landing, validated, purpose-specific datamart, and aggregate reporting zones; name owners.
5. Analyze two options: computing metrics at the operational DB versus copying row-level data to the warehouse.
6. Design scoped pseudonymous tokens and crosswalk permissions for DSARs without letting all analysts re-identify.
7. Write a tenant-scoped SQL metric query **without `SELECT *`**, explaining the exact counting unit.
8. Design conditions blocking queries/consumers with unapproved purposes.
9. Address small-group data, overlapping queries, and per-person score inference risks.
10. Draw a deletion/rectification graph across sources, events, warehouse, features, BI, vendors, and backups.
11. Write at least **12 test cases** covering cross-tenant, purpose drift, exports, new schemas, consent, replay, restore, and subject rights.
12. Propose how to narrow release scope if AI/Marketing flows cannot yet be legitimized or controlled.
13. Select KPIs proving effective separation **without collecting extra detailed behavior of learners/staff**.

**Criteria:** A satisfactory solution must demonstrate **basis/purpose per flow, minimal data, prevention of out-of-scope joins/exports, tenant authorization, retention, and verifiable rights enforcement**. Saying “moved to a separate warehouse” alone is insufficient.

## 38. Key Takeaways and Reference Sources

- **Separating operations and analytics means separating purpose, permission, and lifecycle boundaries**, not just databases.
- **Use the least data fitting the purpose:** aggregate before copying, allowlist fields, restrict direct identifiers.
- **Pseudonymous, embedded, or feature data can still be personal data** while linkable.
- **Analytics does not automatically gain rights to reuse operational data for ads or new models.**
- **Grant permissions by role, tenant, purpose, row/column, export, and recipient**, enforced by server-side policies.
- **Maintain source lineage and protected identity mappings** for rectification, erasure, restriction, and reconciliation when applicable.
- **Events, DLQs, BI caches, notebooks, backups, and processors all have lifecycles**; prevent backfills or restores from bringing data back.
- **Measure effectiveness via failure-path tests and runtime evidence**, not just job statuses or diagram images.

**Official reference documents:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — see Articles 9, 11, 19, and related provisions on rights, processing activities, and impact assessment.
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing decree for the Personal Data Protection Law; verify specific conditions per activity.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — especially Articles 5, 6, 9, 25, 28, 30, 35, and 89.
4. [European Commission — Principles of the GDPR](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/principles-gdpr_en) — explanation of purpose limitation and minimization principles.
5. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — voluntary reference framework for privacy risk governance.

This lesson is for **learning and system design**, not a legal conclusion for a specific dataset or organization. Before putting real data into analytics, confirm **applicable law, purposes, processing conditions, party roles, and impacts on learners**.

Final question before opening read access to any report: **“Does the viewer genuinely need this personal data to answer their question, do they have authority to use it for this purpose, and can we prove they cannot use it beyond the approved scope?”**
