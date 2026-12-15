# Data Lineage

## 1. What Problem Does Data Lineage Solve?

A learning platform generates a report of "learners completing courses per month." An analyst sees the `completed_learners` column in the dashboard but does not know which table it comes from, whether test accounts are excluded, how multiple completions by a learner are handled, and whether the source data contains emails or detailed study histories. When needing to change formulas, fix discrepancies, or process a personal data deletion request, the team must hunt through source code, SQL queries, ETL jobs, queues, and exports.

**Data lineage** is information describing the **origin, transformation path, dependencies, and outputs generated from data** over time. Lineage answers not only "where is data located?" but also "which source created this value, through what transformations, by which job/version, and which assets depend on it?".

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, lineage is the critical bridge among **data maps, inventory, sensitivity labeling, and data minimization**. Accurate tracing helps:

- Identify datasets and copies receiving personal data or secrets from sources.
- Propagate and re-assess classification labels after joins, filters, masking, or aggregations.
- Prove whether a report truly needs only minimal data or still receives excess fields.
- Assess impact when changing schemas, sharing policies, retention, or access permissions.
- Identify where to check data deletion or processing restriction, including analytics, logs, exports, and test environments.
- Investigate metric discrepancies, untrusted data sources, and out-of-purpose usages.

**Learning outcomes:** after this lesson, learners can model lineage at system, table, column, and when needed record levels; design evidence-backed metadata; combine lineage with classification, minimization, and retention; build tracing examples for analytics pipelines; and recognize limits of automated lineage discovery.

## 2. Distinguishing Lineage from Inventory, Data Flow, and Provenance

Related concepts serving different questions:

| Concept | Core Question | Example |
| --- | --- | --- |
| **Data inventory / catalog** | Which data assets exist, who owns them, what are their labels and locations? | Table `enrollments`, topic `learning-events`, dashboard `monthly_completion` |
| **Data map / data flow** | Which processing points, storage locations, or recipients does data move through? | App → API → database → aggregation job → BI |
| **Data lineage** | Where did this dataset/column/result *originate* and *how was it created*, and who depends on it? | `completed_learners` comes from `enrollments.learner_id` and `completed_at`, after filtering and deduplicating |
| **Data provenance** | What are the specific origin and historical evidence of an object/result? | Which batch imported the data, when it ran, with which code version |
| **Impact analysis** | If a source, transformation, or policy changes, which outputs are affected? | Changing the meaning of `completed_at` impacts three summary tables and two dashboards |

In practice, provenance is often viewed as origin and historical info tightly tied to lineage. There is no need to force the two concepts into completely separate systems. **Lineage is useful when dependencies and transformations are verifiable**, not just a list of system names.

### 2.1. Lineage as a Directed Graph

Lineage can be represented as a graph:

- **Nodes:** datasets, tables, columns, files, messages, processing jobs, versions, or data products.
- **Edges:** `reads_from`, `writes_to`, `derived_from`, or `depends_on` relationships.
- **Transformations:** filtering, joining, normalizing, masking, mapping, aggregating, decrypting, pseudonymizing...
- **Metadata:** owner, purpose, classification, version, timestamp, confidence, and evidence source.

Example:

```mermaid
flowchart LR
    A[("enrollments<br/>learner_id, course_id, completed_at")]
    B["Normalize and filter job<br/>exclude test records"]
    C[("eligible_completions")]
    D["Monthly grouping job<br/>COUNT DISTINCT"]
    E[("monthly_completion_metrics")]
    F["Completion dashboard"]
    A -->|"reads source columns"| B
    B -->|"writes results"| C
    C --> D
    D --> E
    E --> F
```

This diagram allows answering in both directions:

- **Upstream lineage:** tracing backward from the dashboard to calculations and source data.
- **Downstream lineage:** tracing forward from the `completed_at` column to tables, reports, and services impacted if the column changes.

Not every edge is a network transfer flow. A SQL transformation inside the same database also creates a lineage relationship. Conversely, a service calling an API without using returned data for any asset may be a data flow needing control without creating significant derived lineage.

## 3. Granularity Levels of Lineage

No single granularity fits every problem. Choose the lowest level sufficient to support controls and questions to answer.

### 3.1. System or Pipeline Level

Represents systems emitting and receiving data:

```text
Learning API → Operational DB → Data pipeline → Warehouse → Dashboard
```

This level suits identifying responsible teams, trust boundaries, and major dependencies, yet cannot show whether emails were copied into the warehouse or how a dashboard column was calculated.

### 3.2. Dataset, Table, or File Level

Represents source tables, intermediate tables, target tables, and jobs:

```text
learning.enrollments
    └── job filter_valid_enrollments
          └── analytics.eligible_completions
                └── job aggregate_monthly
                      └── analytics.monthly_course_completion
```

This level supports schema impact analysis, copy discovery, and dataset-level retention. However, if a source table holds both `email` and `course_id`, dataset edges do not prove whether `email` is actually used in the output.

### 3.3. Column-Level Lineage

Describes the inputs of each target column. Example:

| Target Column | Related Source Columns | Transformation | Directness |
| --- | --- | --- | --- |
| `course_id` | `enrollments.course_id` | Kept verbatim after condition filter | Direct |
| `month` | `enrollments.completed_at` | Converted timestamp to month in report timezone | Derived |
| `completed_learners` | `enrollments.learner_id`, `completed_at`, `status` | Filter completed; count distinct learners per course/month | Derived/aggregated |
| `completion_rate` | `completed_learners`, `started_learners` | Divide numerator by denominator per clear rule | Derived |

**Caution:** a source column can influence an output without appearing directly in the target value. For instance, `is_test_account` is used only in a `WHERE` condition. Some lineage systems distinguish **value dependencies** from **filter or join condition dependencies**; if tooling omits condition columns, impact analysis can be incomplete. Therefore, when results must be explainable, record columns affecting filtering, joining, and deduplication as well.

### 3.4. Record or Entity Level

Sometimes you need to know **which target record was created from which source record**, such as payment reconciliation, bug tracing, or handling one customer's data.

A relationship can be represented as:

```text
source: enrollment_id=E-102
transformation: completion-validation-v3
target: certificate_id=CERT-81
```

Record-level lineage can consume storage and increase privacy risk because the map itself becomes an identifying dataset. Collect it only with a clear purpose; use technical IDs, access control, retention limits, and linkability controls. For aggregations turning millions of records into one metric, store source dataset, data range, job version, and reconciliation evidence instead of creating infinite per-record edges.

### 3.5. Run-Level Lineage

To reproduce a historical result, know **which job, which version, and when** it ran:

- `job_id`, `run_id`, logic version, or commit reference.
- Input datasets and partitions/snapshots actually read.
- Output datasets/partitions and write timestamp.
- Run status (success, failure, rerun), record counts, and parameters affecting calculations.
- Timezone, filter thresholds, schema version, and configuration source.

Designs must distinguish a **static design relationship** ("job normally reads table A") from a **runtime event** ("run 527 actually read November partition and wrote November report partition"). Both are useful yet carry different evidentiary weight.

## 4. Designing Metadata for a Lineage Relationship

A minimal relationship needs enough information to trace back and verify. The template below is illustrative only:

```yaml
lineage_record:
  edge_id: LINEAGE-017
  source:
    asset_id: operational-enrollments
    fields: [learner_id, course_id, status, completed_at]
  target:
    asset_id: monthly-course-completion
    fields: [course_id, month, completed_learners]
  transform:
    job_id: aggregate-completion
    version: v3
    steps:
      - "filter status = COMPLETED"
      - "derive month from completed_at using report timezone"
      - "count distinct learner_id per course and month"
  owner: learning-analytics
  purpose: report_course_completion
  evidence:
    type: reviewed_sql_and_job_run
    reference: internal-pipeline-run-id
  verification:
    state: verified
    review_trigger: schema_or_policy_change
```

For organizational use, add schema ID and version, environment, classification, recording timestamp, retention, run events, and evidence links per existing tools. **Do not place email values, secret keys, tokens, or sensitive payloads into lineage metadata**. Even table names and flow relationships can reveal data structures, so lineage catalogs need authorization controls.

### 4.1. Recommended Metadata Groups

| Group | Proposed Attributes | Why Needed |
| --- | --- | --- |
| Identification | `asset_id`, `edge_id`, `job_id`, namespace, environment | Avoid confusing production and test sources |
| Scope | Dataset, column, partition, or entity | Answer at the right granularity |
| Relationship | Source → target, dependency type, transformation | Explain how results are produced |
| Time/version | Schema version, code version, run ID, timestamp | Inspect historical data |
| Accountability | Source owner, transform owner, target owner | Approvals and incident handling |
| Policy | Labels, data categories, purpose, recipients, retention | Enforce controls at derived points |
| Quality | Record count checks, reconciliation, verification status | Distinguish intended diagrams from reality |
| Evidence | SQL, pipeline manifest, run metadata, API contracts | Allow independent verification |

### 4.2. Do Not Mix Observation and Speculation

A summary table may be documented in design docs as depending on `enrollments`; later a job adds a `legacy_completion.csv` source without updating the catalog. Design-based lineage then misses reality.

Attach statuses:

- `proposed`: newly designed.
- `observed`: technical relationship found from actual runs or configs.
- `verified`: source, transformation, and destination reconciled with owner/suitable evidence.
- `needs_review`: source, version, or transformation is missing/inconsistent.
- `retired`: no longer generates new outputs; residual derived data must still be checked.

An `observed` edge does not necessarily capture full usage purpose or retention. Those fields usually require confirmation from business, security, or data owners.

## 5. Recording Lineage Across Transformation Types

### 5.1. Verbatim Copy and Sync

For example, a `customers` table is synced to a warehouse via Change Data Capture (CDC). If columns pass through verbatim, lineage is fairly direct:

```text
operational.customers.email
    → cdc.customer_events.email
    → warehouse.customer_snapshot.email
```

Sensitivity labels and protection obligations do not vanish merely by changing stores. Record intermediate event stores, offsets, retries, dead-letter queues, snapshots, and their retention too.

### 5.2. Filtering, Mapping, and Normalization

For a data transformation:

```sql
SELECT
    enrollment_id,
    course_id,
    completed_at
FROM enrollments
WHERE status = 'COMPLETED'
  AND is_test_account = FALSE;
```

Columns in `SELECT` are direct inputs to the output. Yet `status` and `is_test_account` also participate in deciding **which records appear**, making them influential dependencies. If the meaning of `is_test_account` changes, the number of records in the result set can change even though that column is not emitted.

For normalizations like date-format conversion, record timezone and date calculation rules. Two pipelines both using `DATE(completed_at)` can produce different months under different timezones.

### 5.3. Joining Multiple Sources

Example:

```sql
SELECT
    e.course_id,
    c.category,
    COUNT(DISTINCT e.learner_id) AS completed_learners
FROM enrollments e
JOIN courses c ON c.course_id = e.course_id
WHERE e.status = 'COMPLETED'
GROUP BY e.course_id, c.category;
```

Output depends on both `enrollments` and `courses`. Besides target column values, join type and join conditions affect record counts. Combining sources can also **increase identifiability or inference of sensitive info**, so never conclude derived data is less sensitive solely because individual source tables carry low labels.

### 5.4. Aggregation

A report containing only `course_id`, `month`, `count` might not need learner emails. Yet verifying privacy requires asking:

1. Do any identifying columns actually enter the destination?
2. Can groups be filtered down to one or two individuals to infer behavior?
3. Can other metrics or queries subtract counts to expose personal data?
4. Do auxiliary datasets allow linking back to the results?
5. Where does the source dataset still exist and how long is it retained?

Lineage helps explain sources and aggregations; **re-identification risk assessment remains a separate step**. Aggregation does not automatically equal anonymization.

### 5.5. Masking, Tokenization, and Pseudonymization

For example, a table for customer support has `phone_masked` derived from `customer_phone`. Lineage must record the masking operation and its source. Access rights to masked values may differ from original phone numbers; however, the source table still holds contact info.

With tokenization or pseudonymization, lineage must know whether a mapping store or re-linking capability exists, yet **do not put decryption keys, mapping keys, or secrets into the catalog**. Processed data status must be assessed by actual recovery/identification capability.

### 5.6. Encryption and Decryption

Encryption protects confidentiality at rest or in transit, yet decrypted values retain their original meaning and sensitivity. Do not auto-downgrade classification labels just because a field is stored as ciphertext. Lineage can record transformation type and related key policies, not raw keys.

## 6. Lineage Across Batch, Events, APIs, and Real-Time Processing

### 6.1. Batch ETL/ELT

For scheduled jobs, lineage can be gathered from orchestrator metadata, SQL queries, read/write tables, and run results. Distinguish:

- **Job definition:** which datasets can it read?
- **Run instance:** which partitions did it actually read and which outputs did it create?
- **Backfill/replay:** did re-running historical data update dependent tables?
- **Partial failure:** outputs may have been written before the job failed; tag exact runs/partitions.

For instance, a November report job runs on Dec 1 and reruns on Dec 3 due to a timezone rule fix. The two runs may yield different numbers; for audits, know which report copy came from which run.

### 6.2. Event Streams and Message Brokers

In an event-driven system:

```mermaid
flowchart LR
    API["Learning Service"] -->|"course_completed event"| T[("Topic events")]
    T --> CERT["Certificate Consumer"]
    T --> AGG["Aggregation Consumer"]
    AGG --> M[("Monthly Metrics")]
    CERT --> C[("Certificates")]
    T -.->|"retry / error"| DLQ[("Dead-letter Queue")]
```

One event can produce two data products for two purposes. Lineage must record relationships among topics, consumers, transformations, and destinations. Data inventory must account for retries, DLQs, retention, and logs where payloads may persist.

Do not assume an analytics consumer needs the full event if it only uses `course_id` and counts. Events/data products can be separated by purpose, supplying only required fields. Schema changes must have a compatibility path for real consumers.

### 6.3. Synchronous APIs

An endpoint returning data directly to users may not create a derived table, yet still needs **data flow** and data-leakage controls. If API outputs are stored in caches, downstream systems, files, or browsers, those new nodes become assets with lineage/flows to examine.

At the API level, record:

- Where response fields are pulled from and whether transformations like masking/projection occur?
- Which fields participate only in authorization conditions or record filtering?
- Are there response caches, access logs, tracing, or exports?
- For which purposes are clients or recipients permitted to use the data?

Lineage is usually easier to automate in SQL than in Java, JavaScript, or arbitrary functions. For complex business code, metadata declarations, runtime instrumentation, or evidence-backed manual reviews may be needed.

### 6.4. ML Jobs and Test Data

Training datasets, evaluation sets, and feature tables are also derived products. Record sources, dataset versions, feature extraction/computation operations, and recipients; models can memorize or leak info about training data under certain conditions.

For test data, prefer artificial synthetic data. When forced to extract from production, lineage helps locate which fields were reduced or safeguard-processed, where the extract resides, and when it must be removed. **Pseudonymized data is not inherently considered anonymous**.

## 7. Relationship Between Lineage and Data Classification

### 7.1. Label Propagation

Labels at the source are useful only if classification and controls continue being evaluated on derived data. An organizational policy can define:

1. **Verbatim copy:** the copy carries corresponding labels/data categories and obligations.
2. **Joining data:** check new risks; destination labels may need a higher tier than initial components.
3. **Masking/pseudonymization:** do not auto-downgrade labels; check linkability or reversibility.
4. **Aggregation:** examine small-group inference, differencing queries, and auxiliary data before re-assessing.
5. **Downgrading classification:** requires evidence, policy, and authorized approver; do not let consuming jobs arbitrarily downgrade labels.

An organization might use tiers `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` and additional tags `personal_data`, `credential`, `payment`, `regulated`. This is only an illustrative taxonomy: actual classification depends on policy and applicable obligations.

### 7.2. Propagation Examples

| Source → Transformation → Target | Illustrative Source Label | Assessment at Target |
| --- | --- | --- |
| `customers.email` → copy → `warehouse.customers.email` | `CONFIDENTIAL` | Continue protecting at same tier and purpose |
| `customers.phone` → masking → `support.phone_masked` | `CONFIDENTIAL` | Assess masking depth and linkability; do not default to `PUBLIC` |
| `transactions` + `profiles` → join → `customer_risk_profile` | Has personal data, possibly sensitive fields | Assess inference risk, access permissions, and new protection tier |
| `enrollments` → aggregate → `course_counts` | Has learner identifiers | Assess small-group risk before downgrading |
| `verification_document` → extract verification outcome → `eligibility_status` | `RESTRICTED` | Check whether minimal outcome suffices and is re-identifiable; assess separate retention |

In every case, lineage describes **relationships and evidence**; it is not itself the final label-decision engine. Labels are governed by policy and actual data assessment.

### 7.3. Lineage and Access Control

Lineage can inform data governance which destinations carry personal data or secrets, enabling permission reviews by role, attribute, and purpose. For example, if a dashboard is built from identity verification data, the owner must prove transformations stripped unnecessary info and inference risk is acceptable before granting broad access.

A person having permission to view a source table does not imply they are permitted to download every target table, and vice versa. **Access permissions must be evaluated per asset and operation**, combining label, purpose, identity, and context.

## 8. How Does Lineage Support Minimization?

Data minimization requires collecting, using, sharing, and retaining only enough data for the purpose. Lineage turns that requirement into testable questions:

- Is the `phone_number` column actually used to compute the dashboard, or merely copied in a `SELECT *` step?
- Which consumers still receive `identity_document`, even though only one verification consumer needs it?
- Are intermediate tables holding raw data long after jobs need only aggregated results?
- Can data be pared down at source so downstream receives only `count`, `eligibility_status`, or reference codes?
- Which copies are created by new pipelines, and do they have separate retention policies?

### 8.1. "Needed for Computation" and "Needed to Transfer to Recipient" Are Different

To count **unique completers**, a job may need `learner_id` inside a sufficiently privileged processing zone to deduplicate. Yet the dashboard only needs `course_id`, `month`, and `completed_learners`. Lineage must show the transformation point so reviewers see where identifiers stop.

```mermaid
flowchart LR
    RAW[("Progress data with learner_id")]
    PROC["Deduplicate in trusted zone"]
    AGG[("Metrics by course/month")]
    BI["Dashboard"]
    RAW -->|"learner_id, course_id, status"| PROC
    PROC -->|"course_id, month, count"| AGG
    AGG -->|"assessed metrics"| BI
```

A lineage "edge" may state the output depends on `learner_id`, yet **does not mean that column is present in the output**. During privacy reviews, distinguish **computational dependency** from **raw data actually transferred/stored at destination**.

### 8.2. Detecting Over-Copying

An ETL pattern prone to redundancy:

```sql
CREATE TABLE analytics.enrollments_copy AS
SELECT * FROM operational.enrollments;
```

If the downstream purpose needs only completion reports by course, the copy table might carry unnecessary emails, addresses, or detailed progress data. Instead of moving the entire table to analytics, create projections or aggregated results in the source zone.

Simplified example:

```sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS report_month,
    COUNT(DISTINCT learner_id) AS completed_learners
FROM operational.enrollments
WHERE status = 'COMPLETED'
GROUP BY course_id, DATE_TRUNC('month', completed_at);
```

`DATE_TRUNC` and syntax may vary by DBMS; the system must also specify report timezone, completion status, and denominator calculation if completion rate is desired. The query only illustrates data reduction. **Aggregated results still require evaluating small-group inference risk**.

### 8.3. Do Not Use Lineage to Justify Keeping All Data

Automatically collecting overly granular per-record lineage can spawn a new personal dataset. Minimize **lineage metadata itself**:

- Store only technical identifiers if sufficient for tracing; avoid storing payloads and credentials.
- Limit granularity by need: dataset/column level for impact analysis; record level for grounded business needs.
- Enforce catalog permissions, access logs, and appropriate retention periods.
- Consider linking risks when multiple source/target IDs can reveal individual behavior.

## 9. Lineage, Retention, and Data Deletion

A valid data deletion request does not impact only the origin database. Lineage helps find **derived tables, indices, exports, and dependent data products**, yet must combine with data inventory, flow maps, backup metadata, and third-party systems.

### 9.1. Bidirectional Impact Analysis

Suppose `users.email` must be processed under a valid request. From lineage you may find:

```text
users.email
 ├─ notification_queue.recipient_email
 ├─ support_search.email_index
 ├─ analytics.user_snapshot.email
 └─ marketing_export.email   (if present)
```

This list is **only an example**, not evidence every system holds those copies. Places like logs, downloaded files, email providers, or backups may not be detected by SQL lineage tools; use inventory, data flows, and operational info to complete the picture.

### 9.2. Handling Derived Data by Type

| Target Type | Questions on Deletion/Retention Expiry | Action to Evaluate |
| --- | --- | --- |
| Verbatim copies containing ID/PII | Does data needing handling remain? | Delete/update per valid request and applicable process |
| Indices/caches | Do old keys or values remain? | Invalidate, delete keys, refresh index |
| Summary tables | Do results remain identifiable or inferable from small groups? | Re-evaluate; may need recomputing or adjusting if policy requires |
| Reports/exported CSVs | Who owns the copy, duration, and storage location? | Revoke, delete/minimize data, and store suitable handling evidence |
| Events/queues/DLQs | Payloads and lifespan? | Expire, clear backlogs, check permissions |
| Backups | Does data remain in recovery copies? | Manage backup lifecycle and post-restore handling mechanisms |
| Test data | Does it carry production data? | Delete or replace with suitable synthetic data |

**Not every summary table needs a row deleted when the source is deleted**; decisions depend on identifiability, purpose, basis, and specific obligations. Neither assume aggregates are inherently anonymous, nor assume every metric contains personal data. Lineage provides the basis for accurate assessment.

### 9.3. Deletion Tracing Workflow

```mermaid
flowchart TD
    REQ["Deletion request / retention expiry"] --> CHECK["Verify scope and basis"]
    CHECK --> SOURCE["Identify source and data identifiers"]
    SOURCE --> GRAPH["Query downstream lineage"]
    GRAPH --> INV["Supplement inventory, flows, backups, recipients"]
    INV --> REVIEW{"Must handle at each place?"}
    REVIEW -->|"Yes"| APPLY["Delete, restrict, or recompute per policy"]
    REVIEW -->|"Valid exception exists"| EXC["Restrict usage, record basis and duration"]
    APPLY --> VERIFY["Verify and store handling status"]
    EXC --> VERIFY
```

For backups, never claim complete deletion while recoverable copies still exist. Procedures are needed to manage backup duration, restrict access, and handle expired data upon restore. Data lineage must also be updated when flows are retired or a new dataset is created from historical copies.

### 9.4. Lineage When Policies Change

If a source dataset is labeled `RESTRICTED` or tagged `personal_data` after assessment, downstream queries help list outputs potentially affected. Still, do not auto-assign the highest label to every summary table without examining transformations; commensurate assessment policies and evidence are needed.

When source retention shortens, check whether downstream copies still hold raw data past expiration. Updating a policy in the source database **does not automatically change** retention in warehouses, logs, queues, or providers.

## 10. Exploiting Lineage for Impact Analysis

A schema-change workflow can use lineage in these steps:

1. Identify the changing source column, change type, and planned timing.
2. Query **downstream** to find dependent jobs, tables, APIs, reports, or data products.
3. Check dependency type: direct read, filter-only, join, aggregation, or control.
4. Notify relevant owners; update mappings and versions when needed.
5. Run output checks on suitable test data; reconcile counts and quality.
6. Update metadata, labels, purposes, retention, and evidence post-release.

Example: changing `completed_at` from UTC timestamp to local date. Monthly grouped tables may change results at day/month boundaries. A dashboard lacking the `completed_at` column is still impacted through derived transformations. Column-level lineage and timezone metadata help catch issues before altering schemas.

### 10.1. Impact of Changing Source Data

If input data is found inaccurate, lineage helps identify output partitions to recompute. However, never assume every old job version can be rerun: you need code version, schema, parameters, and source snapshot. If these no longer exist, clearly document limits on reproducibility.

### 10.2. Impact of Changing Purpose

If the product team wants to use learning-progress data to build a new marketing feature, lineage helps list relevant sources and recipients. Yet **a source–target relationship is not permission to reuse data**. New purposes must be evaluated for processing basis, necessary scope, access rights, transparency, and retention under applicable rules.

## 11. Building Lineage in Practice

### 11.1. Start from Priority Questions

Do not attempt to map the entire system in detail at once. Pick one high-value flow:

- Key metrics frequently disputed over source or formula.
- An asset holding sensitive personal data with many consumers.
- A pipeline exporting or sharing data to another zone.
- A flow needing deletion/retention execution across multiple systems.
- A table with frequent schema changes and hard-to-spot dependencies.

Define **inputs–outputs–transformations–owners–evidence** for that flow first, then expand across relevant downstream/upstream paths.

### 11.2. Collecting Lineage via Multiple Methods

| Method | What Is Obtained | Limitations to Know |
| --- | --- | --- |
| SQL analysis, view definitions | Table/column relationships, filters, joins, aggregates | Dynamic SQL, complex UDFs, or non-SQL code is hard to parse |
| Job/orchestrator metadata | When jobs run, datasets read/written, run status | Does not inherently explain purpose or detailed transformations |
| Schema registry/event contracts | Event schemas, intended producers and consumers | Runtime consumers, DLQs, actual copies may differ |
| Application instrumentation | API flows, events, and generated outputs | Depends on extent of metadata instrumentation in code |
| Data-minimized audit/query logs | Observed queries/read paths | Insufficient to explain full logic; logs also need privacy |
| Owner interviews/reconciliation | Purpose, policies, business logic, and exceptions | May diverge if unverified against live running systems |
| Code and config review | Processing rules, masking, retention, error paths | Needs updating when code changes |

An automated tool can find technical arrows yet **cannot inherently know processing purposes and retention grounds**. Coordinate with product owners, data owners, engineering, security, and privacy teams.

### 11.3. Storing Lineage Where It Is Queryable

For a lineage graph, common operations:

- `upstream(asset_id)`: find all sources that can affect an asset.
- `downstream(asset_id)`: find all dependent assets.
- `impact(column_id)`: find destinations having direct or conditional dependencies.
- `paths(source, target)`: explain transformation paths between two assets.
- `consumers_with_tag("personal_data")`: find consumers needing permission and purpose reviews.
- `outputs_by_run(run_id)`: identify which copies were produced by a specific run.

In implementation, graph queries need **cycle protection, depth limits, and authorization**. A pipeline may have update loops or rerun relationships; assuming every lineage is a simple DAG can omit real relationships. Identifiers, environments, and versions must be clear enough not to mix same-named datasets.

### 11.4. Data Contracts and Controlled Change

Lineage stays well-maintained when tied to the development lifecycle:

1. Producers declare schema and purpose of output data.
2. Consumers declare fields actually used and outputs generated.
3. CI or review workflows check schema changes impacting consumers.
4. Runs emit actual metadata about inputs/outputs.
5. Data owners review labels, permissions, and retention when new edges or recipients appear.
6. Retired flows are marked, followed by checking residual data.

Do not mark "verified" merely because named tables exist. Evidence of **dependencies and transformations** is required.

## 12. Practice Scenario: Tracing Course Completion Metrics

### 12.1. Problem Statement

A learning platform stores:

- `learners`: `learner_id`, `email`, `display_name`.
- `enrollments`: `enrollment_id`, `learner_id`, `course_id`, `status`, `completed_at`, `is_test_account`.
- `courses`: `course_id`, `course_title`, `category`.
- `monthly_course_metrics`: `course_id`, `month`, `completed_learners`, `started_learners`.

The product dashboard displays completion rate by course and month. The certificate service uses learner identity and completion status; the analytics service needs only group metrics. An ETL job once copied the entire `learners` table to the warehouse, yet currently no one can prove that table is still needed.

### 12.2. Step 1 — Draw Upstream and Downstream

```mermaid
flowchart LR
    L[("learners")]
    E[("enrollments")]
    C[("courses")]
    P["Job selecting completion data"]
    A[("monthly_course_metrics")]
    D["Dashboard"]
    CERT["Certificate Service"]
    W[("warehouse.learners_copy<br/>needs review")]
    E --> P
    C --> P
    P --> A
    A --> D
    E --> CERT
    L --> CERT
    L -.->|"copy path to verify"| W
```

Dashed lines represent **flows needing investigation**, not concluding that the entire `learners` table must go to the warehouse.

### 12.3. Step 2 — Identify Column-Level Lineage

| Output | Input and Relationship | Check |
| --- | --- | --- |
| `monthly_course_metrics.course_id` | `enrollments.course_id` | Are course IDs preserved accurately? |
| `monthly_course_metrics.month` | `enrollments.completed_at` and timezone rules | Month in UTC or product timezone? |
| `monthly_course_metrics.completed_learners` | `learner_id`, `status`, `is_test_account`, `completed_at` | Distinct count, test filter, and status accurate? |
| `monthly_course_metrics.started_learners` | Valid enrollment set for same course/month scope | Is "started" definition consistent with numerator? |
| `completion_rate` on dashboard | `completed_learners` / `started_learners` | Zero-denominator handling, data cutoff timing |
| `certificate.learner_id` | `enrollments.learner_id` joined with `learners` | Authorized to verify identity and issue certificates? |

Notable point: the dashboard may indirectly depend on `learner_id` to count distinct learners, yet **does not need to contain email**. The certificate service has different needs and must be controlled under separate policy.

### 12.4. Step 3 — Propose Minimal Data per Consumer

| Consumer | Data Matching Purpose | Data to Avoid Sending by Default |
| --- | --- | --- |
| Dashboard | `course_id`, `month`, `completed_learners`, `started_learners` | Email, phone number, assignment content |
| Certificate service | `learner_id`, `course_id`, needed completion evidence | Full study history or personal address if unneeded |
| Mailer service | Recipient address and message content to send | Full progress table, documents |
| ETL logs | `job_id`, `run_id`, record count, safe error codes | Individual learner payloads, access secrets |
| Test environment | Synthetic dummy data for test cases | Unassessed, uncontrolled production copies |

### 12.5. Step 4 — Investigate the Warehouse Copy

To determine whether `warehouse.learners_copy` can be eliminated:

1. Identify all jobs, dashboards, notebooks, and users with read access to the table.
2. Inspect usage history against current policies and data contracts.
3. Classify fields, determine purpose, owner, retention, and generated downstream.
4. If valid consumers exist, design a lower-data replacement and verify outputs.
5. When stopping the copy flow, handle primary copy, exports, snapshots, and backups per corresponding procedures.
6. Update lineage and store evidence that consumers switched to the new source.

Avoid abrupt deletion before impact analysis; also do not keep a PII-containing copy indefinitely just "in case."

### 12.6. Step 5 — Simulate Change Requests

**Scenario A:** change course completion rule from `status='COMPLETED'` to additional conditions. Use downstream lineage to identify which dashboards, certificates, and reports are affected, then reconcile outputs by version.

**Scenario B:** a learner requests handling of personal data under applicable grounds. Use lineage alongside inventory to find tables receiving identifiers, copy tables, and indices, verify whether data exists in queues/logs/backups/providers; distinguish personal records from risk-assessed aggregated results.

**Scenario C:** analytics needs to add email to send a new campaign. This is a **new purpose and recipient**; not an automatic consequence of having upstream lineage. Assess basis, necessary data, access permissions, and sharing scope before creating a new flow.

## 13. Verifying Lineage Quality

A lineage graph with many nodes yet missing transformations, owners, or versions can create false confidence. Useful metrics:

| Metric | What It Assesses |
| --- | --- |
| % of critical datasets with owner and upstream/downstream | Map coverage |
| % of sensitive columns with lineage to usage points | Traceability and copy detection |
| % of edges with transforms, evidence, and verification status | Relationship quality |
| % of critical runs tagged with input/output versions | Reproducibility and reconciliation |
| Count of consumers using raw data beyond purpose | Minimization opportunities |
| Time to find affected destinations on column change | Impact analysis efficiency |
| Count of expired copies / copies lacking retention | Lifecycle gaps |
| % of schema changes with updated lineage | Map maintainability |

**Technical checks to perform:** sample a dashboard and reconcile actual SQL/jobs against upstream paths; pick a sensitive field and trace to destination locations; alter a schema in a test environment to see if the system detects dependent consumers; check lineage of successful and failed runs; reconcile record counts at each step.

Do not run these verification checks on real sensitive data without appropriate purpose and authorization. Structural testing can use synthetic data and controlled metadata reviews.

### 13.1. Common Errors

| Mistake | Impact | How to Handle |
| --- | --- | --- |
| Storing only pipeline-level lineage | Cannot tell if sensitive columns reach outputs | Add column lineage on risky flows |
| Recording only columns in `SELECT` | Misses impacts through `WHERE`/`JOIN` | Record condition and filter dependencies |
| Treating design intent as live runtime | Misses backfills, error paths, and new consumers | Reconcile against run metadata and owners |
| Omitting calculation versions | Cannot explain discrepancies across periods | Store job versions, parameters, and snapshots |
| Confusing lineage with permission to use data | Using sources for unassessed new purposes | Control purpose and permissions separately |
| Auto-downgrading labels after masking or aggregation | May lose protection while still re-identifiable | Assess risk and approve per policy |
| Collecting record-level lineage indefinitely | Lineage map becomes a new sensitive data store | Minimize metadata, authorize access, retain appropriately |
| Deleting source and assuming downstream is deleted | Copies, indices, exports, and backups still exist | Combine lineage with inventory, flows, and deletion workflows |
| Ignoring test environments and DLQs | Raw data exists outside primary pipelines | Inventory error paths, test, caches, and backups |
| Not reviewing `retired` edges | Old data persists for unclear reasons | Verify retention and handle residual data |

## 14. Self-Practice Exercise

A customer support service has tables `tickets`, `customers`, `ticket_messages`, and a dashboard `support_resolution_report`. The current report calculates average resolution time by support team. A data pipeline copies email, phone number, and message contents too into the reporting warehouse "to analyze later." The data store has CSV exports and snapshots serving test.

Complete the following:

1. Draw dataset-level lineage from the three source tables to the report, with job/transform nodes.
2. List minimal column lineage to calculate resolution time by team: ticket creation/close times, responsible team, and condition excluding invalid tickets.
3. Distinguish fields needed for filtering/grouping from fields that must actually be emitted in the report.
4. Identify which destinations receive PII beyond purpose, at which points fields can be cut, and what evidence is needed from consumers.
5. Suppose the definition of "ticket close time" changes; trace affected tables/dashboards downstream.
6. Design how to trace when a customer profile must be deleted/restricted, including BI copies, CSVs, logs, test, and backups.
7. Propose metadata `run_id`, `job_version`, `schema_version`, `purpose`, `classification`, and `retention_policy` for one critical edge.

**Reference check:** the average resolution time report can be calculated from timestamps, support group, and necessary status; normally copies of email, phone number, or full chat content are unnecessary in the reporting warehouse. However, if the analysis goal shifts to classifying complaint content, that is a new flow and purpose needing independent assessment. Deletion plans must rely on real lineage relationships, not assuming every aggregate contains identifiers or every copy deletes simultaneously.

### Lineage Completion Checklist

- [ ] Tracing purpose and asset scope have been defined.
- [ ] Each node/edge has clear identifier, owner, and environment.
- [ ] Upstream, downstream, and dependency relationship types exist.
- [ ] Transformations, filter/join condition dependencies, and suitable granularity exist.
- [ ] Schemas, code/run versions, and reconciliation evidence exist.
- [ ] Intended lineage is distinguished from actually observed lineage.
- [ ] Sensitive columns and transformations affecting labels are identified.
- [ ] Consumers have matching purposes, permissions, and received data.
- [ ] Opportunities to cut fields, reduce copies, and limit retention have been identified.
- [ ] Paths for logs, events, retries/DLQs, backups, exports, and test are additionally inventoried.
- [ ] Processes exist for impact analysis, data deletion, and change reviews.
- [ ] Lineage metadata contains no unneeded sensitive payloads and has appropriate access control.

## 15. Key Takeaway

**Data lineage describes the origin, transformations, and dependencies of derived data.** Read lineage maps in both directions: backward to explain an outcome and forward to see which destinations a source or policy change affects. Data lineage has governance value only when sources, transformations, versions, owners, and evidence are accurate enough to inspect.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, lineage helps connect **inventory → data map → classification → purpose definition → collection/sharing limits → masking → retention/deletion → controlling logs, copies, and test data**. It tells you where to assess and how far a change's impact reaches; access policies, privacy obligations, and deletion decisions must still be enforced by accountable systems and people.

**Guiding reference materials:** metadata and data lineage governance practices in data systems; NIST Privacy Framework on privacy risk governance; data minimization, purpose limitation, and storage limitation principles aligned with legal scope; OWASP Logging Cheat Sheet for controlling data in logs. Schema and policy templates in this lesson are illustrative and must be adapted to organizational architecture and applicable requirements.
