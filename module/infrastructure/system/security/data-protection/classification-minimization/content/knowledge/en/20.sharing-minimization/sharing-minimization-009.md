# Aggregate sharing: minimizing data when publishing aggregated results

## Learning objectives

After this lesson, learners can:

1. Explain **aggregate sharing** within **sharing minimization**, identifying when to emit **counts, sums, ratios, averages, or distributions** instead of raw records.
2. Distinguish **aggregation**, **pseudonymization**, **anonymization**, **masking**, and **data publication rights**, avoiding the assumption that aggregated data is inherently unidentifiable.
3. Design a **purpose–recipient–metric–dimension–time window** matrix to share only task-required results and constrain query operations.
4. Recognize risks of **small cells, singling out, differencing, membership inference, linkability, attribute disclosure, and repeated queries**.
5. Select and combine controls such as **dimension restriction, coarsening, suppression, top/bottom coding, query controls, overlap checks, precision limits**, or **differential privacy** when properly engineered.
6. Build pipelines for **source-side computation → output review → sharing approval → contract/API → retention and copy management**.
7. Apply classification, field labels, least privilege, masking, logging, data minimization, retention, deletion, backups, and test-data protection across aggregate sharing flows.
8. Write SQL examples, API contracts, metadata policies, tests, and acceptance criteria for multi-recipient reporting systems.

> **Principle:** "Share aggregates only" means **do not transmit granular personal data when recipients only need statistical outcomes**. However, **a sum, ratio, or yes/no count can still disclose information about an individual** when groups are too small or auxiliary data exists. Aggregates must **be assessed independently prior to sharing**, never labeled PUBLIC by default.

This lesson belongs to the **Sharing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers classification and minimization policies from inventory, sensitivity labels, purpose, and sharing scope through masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle. This topic focuses on **data actually leaving the source holder's control scope**, whether via APIs, reports, dashboards, exports, data products, events, or third parties.

## 1. What is aggregate sharing?

An **Aggregate** is a calculation derived from multiple values or records, such as:

- **COUNT:** completed orders per week.
- **SUM:** total volume by product category.
- **AVG:** average value per period.
- **RATIO:** on-time delivery rate.
- **HISTOGRAM:** order distribution across buckets.
- **PERCENTILE:** latency percentiles for performance monitoring.
- **TOP-K:** most frequently observed groups under an approved purpose.

**Aggregate sharing** means providing **outputs with appropriate granularity, scope, recipients, and duration**, rather than sending raw record lists for recipients to compute themselves.

### 1.1. Simple example

The operations team needs to answer:

> How many physical orders were delivered by region last week?

**Do not send by default:**

~~~text
order_id, customer_id, email, phone, full_address,
delivery_timestamp, payment_reference, support_note
~~~

**What may suffice:**

~~~text
report_week, approved_delivery_region, delivered_order_count
~~~

A query or data-owning service computes counts within an authorized boundary, then emits the evaluated aggregate table. Recipients need no emails, addresses, or support notes just to chart order counts.

### 1.2. Why does "aggregate" not equal "anonymous"?

Suppose a report shows:

| Region | Week | Order count |
|---|---|---:|
| A | W1 | 220 |
| B | W1 | 3 |
| C | W1 | 1 |

If someone knows only one person uses the service in Region C, the value **1** can reveal a transaction by that person. Even without names, the report carries **linkage and inference** risk.

Thus, **aggregated status** describes a processing method, not a legal conclusion or proof of anonymization.

### 1.3. Aggregates are not suitable for every case

If a carrier needs **the address of an exact assigned order**, an aggregate count fails the task. In that case, share **needed fields, exact records, exact timing, and exact recipient**, with narrow permissions and appropriate retention. Minimization means **sharing just enough**, not banning all granular data.

## 2. Distinguishing aggregation, masking, and de-identification

| Concept | Operation | What still requires review |
|---|---|---|
| **Aggregation** | Computes metrics across multiple records | Small groups, overlapping queries, auxiliary data |
| **Masking** | Hides all or part of a value | Value may still identify, or cleartext persists at source |
| **Redaction** | Strips content that should not appear | Was all targeted information truly removed? |
| **Pseudonymization** | Replaces identifiers with codes/substitutes | Mapping tables and linkability still exist |
| **Generalization/coarsening** | Lowers precision of region/time/attributes | Small groups or rare values can still identify |
| **Anonymization** | Processes to reduce identifiability per applicable criteria | Requires evidence assessing context, subjects, and method |
| **Differential privacy (DP)** | Mechanism offering statistical guarantees under exact definitions/parameters | Utility, privacy budget, composition, exact implementation |
| **Secure aggregation** | Prevents aggregators from seeing individual contributions per protocol | Shared outputs still require disclosure controls |

### 2.1. Grouping by hashed ID can still be sensitive

A dataset grouped by `hash(customer_id)` effectively creates one-person groups. Dropping names or hashing IDs **does not make per-person order counts safe public aggregates**.

### 2.2. Do not equate aggregate data with permission to use data

A report free of direct identifiers must still bind to **reviewed purposes and recipients**. If processing or sharing rights are absent, running aggregates at source does not grant publication rights.

### 2.3. Field names cannot certify safety

A field named `zone_count` might summarize many people, yet could also count a single unique address. Inspect **lineage, dimensions, filters, timeframe, denominators, contributor counts, and auxiliary info**.

## 3. Start from purpose and the outcome to share

An aggregation design should answer:

1. **Purpose:** what decision must the recipient make?
2. **Metric:** which metric suffices for that decision?
3. **Population:** which records/subjects may contribute?
4. **Dimensions:** which attributes may be grouped by?
5. **Time window:** hourly, daily, weekly, or monthly?
6. **Precision:** integers, ranges, rounded rates, or exact values?
7. **Recipients:** who may view, download, call APIs, or reshare?
8. **Query controls:** which filters are allowed, and how many queries?
9. **Output classification:** what can the result reveal?
10. **Retention:** under what conditions may recipients and copies keep it?

### 3.1. Purpose–metric matrix

| Purpose | Outcome | Potentially sufficient aggregate | Omit from output |
|---|---|---|---|
| `OPERATIONS_REPORT` | Plan warehouse staffing by product group | Counts by group/week | Email, address, notes |
| `DELIVERY_PERFORMANCE` | Track on-time delivery rate | On-time and total orders by approved region/period | Raw addresses, phones |
| `PRODUCT_TRENDS` | Estimate product demand | Counts or distributions by product group | Per-person customer history |
| `SUPPORT_CAPACITY` | Schedule support staffing | Ticket counts by type and period | Ticket contents or customer profiles |
| `PAYMENT_OPERATIONS` | Reconcile total processing volume | Aggregates by status/period if sufficient | Full personal transaction details |
| `SYSTEM_RELIABILITY` | Monitor latency | Percentiles/histograms by service | Raw request bodies or tokens |

These metrics are **options to consider**; some reports need finer detail to solve specific problems. Any expansion must document its rationale.

### 3.2. Choosing appropriate granularity

If leadership only needs monthly trends, exporting per-minute data enables behavioral inference and unnecessary linkability. If district level suffices, omit exact GPS coordinates.

However, reducing granularity too far can break accurate analysis. Aim for **the coarsest granularity that still satisfies a justified outcome**, then evaluate actual disclosure risk.

### 3.3. One dataset, multiple recipients

Do not assume an "approved reporting dataset" fits every recipient. Internal BI, delivery partners, and public reports differ in:

- Purposes.
- Auxiliary information.
- Download and resharing permissions.
- Ability to issue repeated queries.
- Obligations and retention.

**Three distinct aggregate versions** may be needed instead of one shared file opened to all.

## 4. Aggregate sharing design flow

~~~mermaid
flowchart TD
    A["Metric sharing request"] --> B["Purpose/recipient review"]
    B --> C["Source inventory, categories, lineage"]
    C --> D["Select population, fields, dimensions, time"]
    D --> E["Compute inside approved boundary"]
    E --> F["Disclosure risk assessment"]
    F --> G{"Result meets criteria?"}
    G -- "No" --> H["Coarsen / suppress / limit queries / review"]
    H --> F
    G -- "Yes" --> I["Approved output contract + classification"]
    I --> J["Authorize recipient and allowed operation"]
    J --> K["API / report / export"]
    K --> L["Audit, retention, copy/partner controls"]
    L --> M["Monitor + re-review on changes"]
~~~

This flow separates **computing an aggregate** from **permitting aggregate sharing**. A query completing technically does not mean its output is releasable.

### 4.1. Two boundaries to control

**Source processing boundary:** which users/workloads read raw data, for what purpose, and whether copies are created.

**Result publication boundary:** who receives which metrics, at what precision, for how long, and whether further querying is allowed.

Protect both: an aggregate recipient may lack raw-data rights, while the aggregate-computing service may read only a narrow set of source fields.

### 4.2. Prefer computing at the source

Where appropriate, use:

- `SELECT` only columns required for the calculation.
- `WHERE` bounding scope by tenant/period.
- `GROUP BY` and aggregation inside the source database or service.
- Output allowlists.
- Pre-export disclosure reviews.
- Avoid creating raw CSV/Parquet files in BI merely to count rows.

**Source-side computation curbs cleartext spread**, yet outputs and temporary job logs still require assessment.

## 5. Aggregate types and corresponding risks

| Type | Example | Risks to evaluate |
|---|---|---|
| **COUNT** | Orders in a region | Presence/absence of one person; single-person groups |
| **SUM** | Total transaction value of a group | Exposes individual amount in small groups |
| **AVG** | Average order value | Combined with `COUNT` yields sum; rare groups |
| **MIN/MAX** | Lowest/highest value | Often equals one specific individual's value |
| **RATIO/RATE** | On-time delivery rate | Small denominators, rounding, inferring complement group |
| **PERCENTILE** | p95 latency by task type | Small groups or sensitive metadata |
| **HISTOGRAM** | Distribution by age/region | Rare buckets, sparse bin combinations |
| **TOP-K** | Top search groups | Rare categories can reveal behavior |
| **CROSS-TAB** | Region × week × product type | Tiny cells even when grand total is large |
| **MODEL SCORE** | Mean prediction score | Membership/inference under overlapping queries |

No type is inherently safe. Analysis must examine **what the recipient can infer**.

### 5.1. COUNT and membership inference

When only one person is in a group, `COUNT=1` can confirm an activity. Even for larger counts, comparing **with vs. without one person** creates information.

### 5.2. Combining AVG and COUNT

Given `COUNT = n` and `AVG = a`, recipients can compute `SUM = n × a` within published rounding precision. Knowing `n - 1` values from another source reveals the remaining value.

### 5.3. Ratios with small denominators

Reporting "100% on-time" in a region with one order actually reveals **that single case**. Review **denominators and input data**, not merely percentage formatting.

### 5.4. MIN/MAX and extreme values

`MIN/MAX` typically reflects one specific observation. When metrics cover sensitive domains, extremes can expose an individual's value even across many records. Check purpose, contributors, and publication method.

## 6. Distinguish record counts from subject counts

A group of **200 orders** does not imply **200 customers**. One person may have placed 198 orders and two others one each.

### 6.1. Why does this affect risk assessment?

If a disclosure policy assesses whether an individual is isolated, using `COUNT(orders)` alone misleads. Inspect **distinct contributing subjects**, maximum per-subject contribution, and source data types.

### 6.2. Example

| Group | Record count | Distinct customers | Assessment |
|---|---:|---:|---|
| A | 120 | 115 | Many contributing subjects |
| B | 120 | 2 | Few subjects, skewed contribution |
| C | 10 | 10 | May still be contextually sensitive |

Group B **must not be treated as low-risk merely due to a high record count**. Group C, even if meeting a hypothetical subject threshold, may still face linkage risk via auxiliary data.

### 6.3. Contribution bounding

When using statistical protection methods, **bound each individual's contribution** before computing metrics. One person should not exert unbounded influence on results if protection guarantees depend on bounded contributions.

Bounding must stay aligned with business semantics: counting orders differs from counting customers with orders; never silently alter metric definitions while presenting them as unchanged.

## 7. Small cells and rare groups

A **Small cell** is an aggregate cell containing too few observations or contributing subjects under evaluation criteria, elevating inference risk.

### 7.1. Multi-dimensional example

Totals by **region** may appear ample:

| Region | Total orders |
|---|---:|
| North | 300 |
| South | 250 |

Yet adding **sensitive product category × day** leaves a cell with just one order:

| Region | Day | Product group | Order count |
|---|---|---|---:|
| North | D1 | Common | 80 |
| North | D1 | Rare-X | 1 |

Combining multiple dimensions raises risk even when every individual dimension looks benign.

### 7.2. Concept of safe granularity

Consider:

- Broader regions.
- Longer time windows.
- Fewer grouping dimensions.
- Higher-level product taxonomy groupings.
- Restricting filters that thin populations excessively.
- Checking distinct subject counts.
- Reviewing public info or auxiliary data held by recipients.

Acceptable granularity depends on more than a count; it depends on **attribute sensitivity, linkability, disclosure harm, and recipient**.

### 7.3. No universal threshold

An organization may define a **minimum cell size** for a specific data product, yet should never claim one universal `k` threshold guarantees anonymity across all datasets.

Relying solely on k-anonymity or cell-size thresholds while ignoring overlapping queries, attribute homogeneity, recipients, and auxiliary data leaves disclosure risks intact.

## 8. Differencing attacks: subtracting across result tables

A major aggregate-sharing risk is **combining multiple individually harmless outputs to reveal a specific individual**.

### 8.1. Example

Suppose a dashboard publishes:

~~~text
Total orders in region X this week:          16
Total orders in region X excluding store S:  15
~~~

Store S's orders equal 1. If Store S maps to an identifiable customer/order, the recipient learns sensitive information.

Another example:

~~~text
Count before a new customer's transaction = 40
Count after the known transaction          = 41
~~~

A **+1** delta confirms that person's activity if the recipient knows the timing and scope.

### 8.2. Why suppressing one cell is insufficient

If a detailed table suppresses one cell while publishing **row totals, column totals, or overlapping tables**, suppressed values can be solved by subtraction.

Example:

~~~text
All categories count = 100
Visible categories   = 60 + 35
Suppressed category  = 100 - 95 = 5
~~~

A "suppressed" cell whose value **5** remains solvable from totals is **complementary disclosure**.

### 8.3. Risk-reduction measures

- Check concurrently released tables and totals.
- Restrict filters that create narrow overlapping/symmetric subsets.
- **Complementary suppression:** suppress additional cells or totals needed to prevent back-calculation.
- Fix approved aggregations instead of allowing arbitrary ad-hoc queries.
- Track **query history**, context, and previously released reports.
- Use properly implemented budget-managed DP where suitable.
- Reduce precision or merge groups when utility allows.

**Never claim suppressing a few cells stops differencing** without verifying related tables and queries.

## 9. Membership, attribute inference, and data linkability

### 9.1. Membership inference

Recipients try to determine **whether an individual belongs to the computed set**. This can happen through counts, ratios, scores, or yes/no answers.

### 9.2. Attribute inference

Knowing someone belongs to a group, recipients infer an unpublished attribute—for instance, when a tiny group shares identical sensitive attributes.

### 9.3. Linkability

Two aggregate datasets can link across **regions, times, groups, or pseudo-keys** to narrow down people. Different partners possess different auxiliary data, so the same table carries different risks per recipient.

### 9.4. Auxiliary information

Sources of auxiliary info include:

- Public news about an event.
- Membership lists, locations, or activities of a small group.
- Previous period reports.
- Data legitimately owned by the partner.
- Data purchased from third parties.
- Other queries the recipient is allowed to run.

Disclosure assessments must reflect **threat models and recipient context**, never assuming recipients know nothing.

## 10. Suite of aggregate safeguards

No single safeguard fits every metric and recipient.

| Safeguard | Effect | Limitation |
|---|---|---|
| **Coarsening** | Lowers region/time/attribute granularity | May lower utility; rare groups can remain |
| **Cell suppression** | Withholds cells failing rules | Can be solved from other totals |
| **Complementary suppression** | Prevents back-calculating suppressed cells | Requires inspecting total structures and linked tables |
| **Top/bottom coding** | Groups extreme values into ranges | Does not always block contextual identification |
| **Rounding** | Reduces display precision | Does not guarantee privacy alone, especially under repeated queries |
| **Query allowlist** | Restricts permitted groupings/filters/metrics | Requires version and change management |
| **Recipient scoping** | Limits viewing to tasked parties | Recipients may still infer from outputs |
| **Rate/quota limits** | Restricts multi-query harvesting | Does not prove output safety alone |
| **Contribution bounding** | Caps single-subject influence | Requires accurate contribution units and metrics |
| **Differential privacy** | Statistical guarantees per exact mechanism/parameters | Utility trade-offs, budget exhaustion, implementation complexity |
| **Human review** | Checks context/rare groups | Hard to scale, potential inconsistency |
| **Restricted release** | Shares inside narrow-access environments | Does not remove inference risk by itself |

### 10.1. Match safeguards to consequences

An operations report of order counts across large regions needs simpler measures than granular statistics on highly sensitive personal behavior across small areas.

Consider:

- Sensitivity of data/groups.
- Harm if membership or attributes are inferred.
- Granularity and contributor counts.
- Release history and repeated-query potential.
- Recipient, traceability, reuse, and onward sharing.
- Minimum required business accuracy.

### 10.2. Never alter metrics silently without explaining semantics

If dashboards suppress small groups or round counts, explain the methodology clearly so users do not treat figures as exact totals. Never quietly falsify reports for a false sense of security.

## 11. Proper suppression and complementary disclosure risks

### 11.1. Primary suppression

Do not display cells failing evaluated thresholds. For example, a cell with too few contributing subjects displays `SUPPRESSED`.

### 11.2. Complementary suppression

Where row/column totals or linked tables exist, verify whether **back-calculating** suppressed cells remains feasible. Suppress extra cells, omit totals, or adjust groupings as needed.

### 11.3. Example

| Group | Published value |
|---|---:|
| A | 48 |
| B | 37 |
| C | SUPPRESSED |
| TOTAL | 90 |

Recipients solve C = 90 − 48 − 37 = **5**.

If exposing 5 is risky, suppressing only C fails; **totals or additional cells** must be handled per design.

### 11.4. Cross-report testing

Assess:

- Daily vs. weekly totals.
- Group vs. regional totals.
- Per-tenant vs. organization-wide reports.
- Versions before and after adding filters.
- Exports across different APIs.
- Dashboards and CSV files shared with the same recipient.

A disclosure policy applied per isolated request misses multi-output combination risks.

## 12. Differential privacy: conditional application

**Differential privacy (DP)** is a statistical protection framework bounding how much an output distribution shifts when one individual's data changes under a chosen adjacency definition.

### 12.1. Required components

An implementation must clarify:

- **Unit of protection:** record, user, or another unit?
- **Neighboring datasets:** differing by one record or one person's entire contribution?
- **Query sensitivity:** maximum impact one individual can have on outputs.
- **Mechanism:** noise or perturbation mechanism meeting chosen guarantees.
- **Privacy parameters:** e.g., epsilon, delta appropriate to the mechanism.
- **Contribution bounding:** capping count/magnitude of contributions.
- **Composition/privacy budget:** how multiple releases consume privacy budget?
- **Utility:** does remaining accuracy still support business decisions?
- **Audit/versioning:** who queried, with which parameters, how many times?

### 12.2. Adding arbitrary noise is not DP

A pipeline producing:

~~~text
released_count = true_count + random_integer(-2, 2)
~~~

cannot claim differential privacy merely by adding random numbers. It requires **proper mechanisms, assumptions, parameters, and formal guarantee analysis**.

### 12.3. DP does not grant publication rights on its own

Even when DP is properly implemented, organizations must still check **purpose, processing conditions, recipients, retention, output reliability, and applicable obligations**.

### 12.4. Noise and accuracy

Adding noise can make metrics negative, break additive totals, or fluctuate across releases. Define consistent interpretation and post-processing rules while assessing impact on purpose.

Never adopt DP merely as a buzzword; measures must fit the threat model and engineering capacity.

## 13. Source-side aggregation instead of exporting raw datasets

~~~mermaid
flowchart LR
    A[("Protected order records")] --> B["Filter by approved population"]
    B --> C["Project required fields"]
    C --> D["GROUP BY / aggregation"]
    D --> E["Small-group and disclosure review"]
    E --> F["Approved aggregate dataset"]
    F --> G["Scoped report API"]
    G --> H["Approved recipient"]
    A --> I["Source retention / deletion"]
    F --> J["Output retention / deletion"]
    C --> K["Safe job metadata and audit"]
~~~

### 13.1. Reducing egress

Rather than ETL copying all fields to BI for aggregation, evaluate:

- Queries inside the source database.
- Source service generating reports per approved operations.
- Scoped views/materialized aggregates.
- Batch jobs inside protected processing boundaries.
- Federated aggregation when units cannot share raw data.

The goal is ensuring **raw data does not cross boundaries merely because recipients need metrics**.

### 13.2. Why does the source still need least privilege?

Reporting workers need privileges scoped to source tables and required calculations; never grant `SELECT *` on every table merely because a job runs near the database.

### 13.3. Controlling temporary data

Even without formal raw exports, compute engines can create:

- Spill files.
- Temporary tables.
- Query result caches.
- Retry payloads.
- Notebook outputs.
- Debug logs.
- Object storage staging.

These copies belong in the data inventory with suitable **permissions, retention, and cleanup**.

## 14. SQL: sharing only approved aggregate columns

Assume an orders table:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    product_group VARCHAR(80) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    delivery_region VARCHAR(80),
    customer_email VARCHAR(254),
    shipping_address TEXT,
    payment_reference VARCHAR(128),
    completed_at TIMESTAMP
);
~~~

### 14.1. Anti-pattern: exporting full records

~~~sql
-- Do not use for reports needing only counts.
SELECT *
FROM orders
WHERE completed_at >= :from_time
  AND completed_at < :to_time;
~~~

This query returns contacts, addresses, and references unnecessary for counting.

### 14.2. More minimal query

~~~sql
-- PostgreSQL-like SQL illustrating structure.
SELECT
    delivery_region,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS delivered_order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY
    delivery_region,
    DATE_TRUNC('week', completed_at);
~~~

`authorized_tenant_id` must come from server security context—never trust client-asserted tenant IDs. Results must pass disclosure policy before release.

### 14.3. Querying distinct contributing subjects

If the data model supports counting distinct individuals, compute additional info **internally for disclosure review**:

~~~sql
SELECT
    delivery_region,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_id) AS contributor_count
FROM approved_order_reporting_source
WHERE tenant_id = :authorized_tenant_id
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY delivery_region, DATE_TRUNC('week', completed_at);
~~~

`contributor_count` may stay strictly inside the boundary to evaluate outputs. Do not emit it by default to every recipient. Order-to-customer relational data must be handled within properly authorized boundaries.

### 14.4. Do not treat HAVING as sufficient

Example:

~~~sql
-- Sample condition only; does not stop overlapping tables.
HAVING COUNT(DISTINCT customer_id) >= :approved_min_contributors
~~~

While filtering removes some small groups, it **does not solve differencing, homogeneity, linkage, or multi-query attacks**. Safe pipelines address those at the data-product design level.

### 14.5. Never allow arbitrary SQL from callers

Reporting endpoints must never let clients send:

~~~text
SELECT COUNT(*) FROM sensitive_table
WHERE personal_identifier = <arbitrary value>
~~~

Use operation catalogs, allowed dimensions, validated filters, purposes, and recipient scopes.

## 15. Output contracts and aggregate metadata

A data contract should specify more than column names.

| Attribute | Example |
|---|---|
| `report_id` | `DELIVERY_COUNTS_BY_REGION_WEEK` |
| `purpose_id` | `OPERATIONS_REPORTING` |
| `source_assets` | `orders`, approved delivery facts |
| `metric` | `delivered_order_count` |
| `population` | `DELIVERED` orders in permitted tenant |
| `unit` | Orders, not customers |
| `dimensions` | `delivery_region`, `report_week` |
| `time semantics` | Completion milestone defined by owner |
| `allowed filters` | In-scope period and regions |
| `disclosure rules` | Small-group, combination, and permission reviews |
| `output classification` | Per result assessment |
| `recipient scope` | Approved reporting workload |
| `export modes` | Dashboard/API; CSV only if separately approved |
| `retention` | Policy for outputs and copies |
| `version` | Report definition and data policy version |

### 15.1. Illustrative YAML

~~~yaml
report_id: DELIVERY_COUNTS_BY_REGION_WEEK_V1
menu_topic: CHIA_SE_AGGREGATE
owner: operations_data_owner
review_state: NEEDS_REVIEW
purpose_id: OPERATIONS_REPORTING
source:
  asset_id: commerce.orders
  data_category_in_source:
    - BUSINESS_OPERATIONAL
    - PERSONAL_LOCATION
  raw_export_allowed: false
population:
  record_scope: APPROVED_TENANT
  accepted_order_state: DELIVERED
  time_reference: APPROVED_COMPLETION_TIME
metric:
  name: delivered_order_count
  unit: ORDER
  operation: COUNT
dimensions:
  - delivery_region
  - report_week
filter_policy:
  arbitrary_sql_allowed: false
  authorized_filters_only: true
output:
  columns:
    - delivery_region
    - report_week
    - delivered_order_count
  classification: REQUIRES_OUTPUT_REVIEW
  disclosure_policy_ref: AGGREGATE_DISCLOSURE_POLICY_V1
  approved_precision: POLICY_DEFINED
sharing:
  recipients:
    - approved_operations_reporting_workload
  onward_sharing: DENY_UNLESS_SEPARATELY_APPROVED
  bulk_export: REQUIRES_SEPARATE_REVIEW
lifecycle:
  output_retention_policy_ref: RET_OPERATIONS_AGGREGATE_V1
  raw_staging_allowed: false
  log_raw_inputs: false
review_triggers:
  - ADD_DIMENSION
  - CHANGE_FILTER
  - ADD_RECIPIENT
  - CHANGE_PURPOSE
  - CHANGE_SOURCE_SCHEMA
  - CHANGE_RETENTION
~~~

This is an educational hypothetical schema, **not an active policy**. `NEEDS_REVIEW` means sharing is not yet open under that record; connect to enforcement rules and approvals.

### 15.2. Inputs and outputs need separate labels

Aggregation creates a new dataset. Output labels and permissions must be assessed by result and context, never automatically **copying raw labels** or **downgrading to PUBLIC**.

### 15.3. Document metric semantics

Define whether `delivered_order_count` counts orders or parcels, how redeliveries count, and whether canceled orders enter denominators. A protected aggregate with **broken business definitions** still drives wrong decisions.

## 16. Task-scoped aggregate sharing APIs

### 16.1. Illustrative REST contract

~~~text
GET /reports/delivery-counts?period=approved-week
Authorization: workload token with appropriate scope

Response 200:
{
  "report_id": "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
  "period": "DEMO_WEEK",
  "groups": [
    {
      "region": "DEMO_REGION_A",
      "delivered_order_count": 120
    }
  ],
  "disclosure_status": "APPROVED"
}
~~~

Do not use this response to claim every region can be published. Groups failing disclosure policy may be handled differently per contract.

### 16.2. Never self-authorize via purpose parameters

Clients cannot send `"public-reporting"` to query across all tenants. The server must verify:

- Workload identity and role.
- Approved purpose.
- In-scope tenants/regions.
- Permitted operations and filters.
- Outputs releasable under policy.
- Query and export quotas.
- Recipient permissions and duration.

### 16.3. File downloads are a separate permission

Someone allowed to view a dashboard is not automatically allowed to download CSVs or generate public share links. `DOWNLOAD_AGGREGATE`, `EXPORT_BATCH`, and `PUBLIC_RELEASE` can be distinct operations with separate risk reviews.

### 16.4. Client-side suppression is insufficient

If an API returns raw counts and the UI hides numbers below threshold, users can read the network response. Suppression or transformations must apply **before data crosses approved boundaries**.

## 17. Spring Boot: aggregate DTOs and policy gates

This Java/Spring Boot example illustrates processing structure, **not a complete runnable application**.

### 17.1. DTOs free of raw fields

~~~java
record RegionCountRow(
    String region,
    long deliveredOrderCount
) {}

record DeliveryReportResponse(
    String reportId,
    String period,
    java.util.List<RegionCountRow> groups
) {}
~~~

Exclude `customerEmail`, `shippingAddress`, `paymentReference`, and `supportNote` from response DTOs because they fall outside the target outcome.

### 17.2. Repository projection

~~~java
// Spring Data-style projection illustrating the concept.
interface RegionCountProjection {
    String getRegion();
    Long getDeliveredOrderCount();
}

interface DeliveryAggregateRepository {
    java.util.List<RegionCountProjection> countDeliveredByRegion(
        String authorizedTenantId,
        java.time.Instant from,
        java.time.Instant to
    );
}
~~~

Actual queries must read only needed inputs, bound tenant/period and DB permissions; never run `SELECT *` and loop over entities in app code when aggregation can be pushed down.

### 17.3. Controller/service with authorization and disclosure review

~~~java
// Java pseudocode; components/exceptions omitted.
public DeliveryReportResponse report(
        AuthenticatedActor actor,
        ReportPeriod period) {

    if (!reportPolicy.canExecute(
            actor, "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
            "OPERATIONS_REPORTING", period)) {
        throw new AccessDeniedException("Not authorized");
    }

    var scope = reportPolicy.resolveTrustedScope(actor, period);
    var computed = aggregateRepository.countDeliveredByRegion(
        scope.tenantId(), scope.from(), scope.to());

    var releasable = disclosureReview.reviewAndTransform(
        actor, computed, scope.reportPolicyVersion());

    return new DeliveryReportResponse(
        "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
        scope.periodLabel(),
        releasable
    );
}
~~~

Ensure `disclosureReview` does not merely filter small groups, but also evaluates **query history, overlapping filters, and recipient-specific risks** when context demands.

### 17.4. Never return errors with raw data

On query failures, responses and logs should use error codes/trace references and safe metadata only. Never print SQL binds holding emails, addresses, or sensitive parameters.

### 17.5. Streaming and pagination

If an API emits many groups, cap result counts, scope, and request rates; pagination must not let callers harvest full granular datasets or bypass suppressed cells.

## 18. Controlling recipient permissions and onward sharing

An aggregate table may be shared:

- Internally with operations leadership.
- With individual partners for assigned orders.
- With analytics service providers.
- Publicly.
- With an AI tool generating summaries.

These flows must not share a single `ALLOW_ALL` decision.

### 18.1. Sharing matrix

| Recipient | Purpose | Reasonable scope | Measures |
|---|---|---|---|
| Operations BI | Track operations | Approved periods and regions | Role and report contract |
| Delivery Partner A | Evaluate A's tasks | A's transactions only | Partner scope + disclosure review |
| Finance Team | Internal reconciliation | Approved totals or metrics | No raw PII needed by default |
| External Analyst | Conditional research | Separately reviewed dataset | Contracts, calculation limits, access expiry |
| Public Dashboard | Public information | Broadly assessed metrics | Audience/group/combined-table reviews |
| AI Reporting Tool | Summarize reports | Minimal aggregated outputs | Tool access, retention, and recipient review |

### 18.2. Onward sharing

Even when the primary party may read aggregates, sending them onward to other partners or training models may be a **new purpose/recipient**. Establish onward sharing terms, contractual controls, and matching approval processes.

### 18.3. Do not treat "internal partners" as sufficient

An affiliate or group company can still be a distinct recipient with different permissions and purposes. Never use `INTERNAL` to grant automatic access to every service/unit.

## 19. Reviewing classification and sensitivity of aggregates

### 19.1. Assessment questions

1. How many individuals/subjects contribute?
2. Can an individual be identified via dimensions, timing, or rare groups?
3. What auxiliary data does the recipient hold?
4. Which sensitive info category do results belong to?
5. Can sensitive behavior, health, finances, location, or preferences be inferred?
6. Can other queries back-calculate values?
7. Do individuals contribute heavily or lightly?
8. Affected by combining multiple releases?
9. Is this level of detail truly needed for the purpose?
10. Does the recipient have download, retention, or onward-sharing rights?

### 19.2. Sensitivity can change post-transform, never automatically

Regional totals across large areas may warrant different protection from raw addresses. Yet if an aggregate covers one person or an ultra-rare dimension, strong restrictions may still apply.

### 19.3. Business risks exist even without PII

Aggregates can also reveal **revenue, customer scale, operational efficiency, or trade secrets**. Data classification is not just hunting for emails/phones; evaluate business value and organizational impact.

## 20. Privacy impact and threat modeling for aggregate sharing

### 20.1. Potentially affected parties

- Individuals whose behavior is reflected in results.
- Small or sensitive groups.
- Partners owning component data.
- Customers or staff whose behavior is inferred.
- The organization when business data leaks.

### 20.2. Recipient capabilities

Threat models must not assume recipients view one table and stop. They can:

- Run multiple permitted queries.
- Choose rare filters or narrow time windows.
- Compare across periods.
- Join with public data or their own proprietary data.
- Call multiple endpoints or download multiple formats.
- Share with AI tools/sub-partners.
- Use percentages/totals to back-calculate counts.

### 20.3. Pre- and post-control risks

Review:

- **Raw exposure:** does granular data cross boundaries?
- **Output disclosure:** what can groups/totals reveal?
- **Unauthorized reuse:** are there new purposes?
- **Retention:** where and how long are outputs stored?
- **Copies:** caches, exports, emails, BI, backups, SDKs?
- **Residual risk:** what risk remains after suppression/coarsening/DP?

This is a contextual assessment, not an automated formula proving compliance with all laws.

## 21. Sharing contracts, versioning, and change management

An aggregate dataset requires **accountable owners and change processes**.

### 21.1. Changes requiring review

- Adding new dimensions (e.g., from region to neighborhood).
- Shrinking time windows from week to day/hour.
- Allowing filters by sensitive product categories.
- Adding `MIN`/`MAX` metrics or per-person counts.
- Adding recipients or opening public exports.
- Extending output retention.
- Joining with new datasets.
- Changing suppression/disclosure rules.
- Changing calculation formulas or denominator definitions.
- Adding dynamic query APIs.
- Sending data to AI/analytics providers.

### 21.2. Versioning matters

A `v2` report adding fine dimensions must not silently inherit `v1`'s `APPROVED` state. Review the delta and links to modified policies/sources.

### 21.3. Contracts do not replace runtime enforcement

A line:

~~~yaml
onward_sharing: false
~~~

is merely metadata. Enforcing it requires IAM/API permissions, contracts where appropriate, export rights, audits, tests, and revocation/closure mechanisms.

## 22. Retention, deletion, backups, and copies of aggregates

### 22.1. Lower granularity does not mean keep forever

Aggregates still require **purpose, retention triggers, durations, and end-of-life actions**. Weekly reports can outlive their need even without raw fields.

### 22.2. Separate three data layers

| Asset | Role | Dedicated policy |
|---|---|---|
| **Raw source** | Core business records | Source purpose and retention |
| **Intermediate** | Temp tables, spills, query caches | Short-lived per job and policy |
| **Released aggregate** | Datasets/API responses/exports | Recipient/output purpose and retention |

Never use permission to keep raw data for one purpose as license to keep outputs for another.

### 22.3. Commonly overlooked copies

- Downloaded CSVs/Excel files.
- BI dashboard extracts.
- Email attachments.
- Object storage files.
- CDNs/caches.
- Notebook outputs.
- API gateway caches.
- Logs, traces, or query histories.
- Backups and snapshots.
- Partners and vendors.
- Prompts, embeddings, or AI outputs if applicable.

**Do not delete only the warehouse aggregate table** and claim all released copies are gone.

### 22.4. If raw sources are deleted

Assess whether aggregates remain linkable to individuals, whether their separate purpose stays valid, and which permissions/copies require handling. Avoid simplistic rules assuming **all aggregates must vanish** or **all aggregates stay forever**.

### 22.5. Backups/restores

Old snapshots can regenerate previously revoked or restricted results. Restores must **reconcile against current retention, deletion, classification, and permission decisions** before opening access.

## 23. Logs and audits for aggregate sharing

### 23.1. What metadata should be logged?

Example:

~~~json
{
  "audit_event": "AGGREGATE_REPORT_RELEASED",
  "report_id": "DELIVERY_COUNTS_BY_REGION_WEEK_V1",
  "recipient_reference": "DEMO_RECIPIENT",
  "purpose_id": "OPERATIONS_REPORTING",
  "policy_version": "1.0",
  "decision": "ALLOW",
  "release_reference": "DEMO_RELEASE_ID",
  "occurred_at": "2026-01-01T00:00:00Z"
}
~~~

This metadata is illustrative and omits raw addresses/emails. Still, recipient references and report IDs can carry sensitive meaning; audits also need authorization, retention, and tamper controls.

### 23.2. Never log raw SQL parameters or sample rows

A job reading emails/addresses to calculate stats must not let query loggers, exceptions, or APM dump full bind parameters or sample rows unnecessarily.

### 23.3. Audit DENYs too

If a recipient attempts to query an unpermitted metric, audits should log **who, which report/operation, decision, and a safe reason code**, without printing raw payloads or secret parameters.

### 23.4. Do not use logs as a report archive

If a pipeline logs full aggregate outputs on every API call, logs turn into copies with broader readers and different retention. Log only metrics/fields genuinely needed for diagnostics.

## 24. Aggregates and test data

### 24.1. Synthetic data first

Test disclosure rules using synthetic data covering:

- Single-subject groups.
- Multi-record groups with only one contributing subject.
- Row/column totals enabling back-calculation of suppressed cells.
- Multiple overlapping tables across time.
- Extreme values, sensitive groups, and sparse data.
- Queries from two distinct tenants/recipients.
- Repeated-query scenarios.

Real production personal data is unnecessary to construct almost all of these cases.

### 24.2. If real data is needed for effectiveness evaluation

Define purpose, approvals, sample size, reviewer access, processing location, retention, and cleanup. Never paste raw samples into bug tickets, training docs, or public examples.

### 24.3. Test fixtures can leak privacy assumptions

Never disguise real business or small-group data as safe synthetic aggregates. In this lesson, all numeric/dataset examples are hypothetical.

## 25. Testing aggregate sharing

### 25.1. No raw fields emitted

~~~text
GIVEN purpose OPERATIONS_REPORTING only requires counts by region/week
WHEN reporting job executes
THEN output contains only approved region, period, count
AND email, phone, full address and support_note are not transferred
~~~

### 25.2. Tenant isolation

~~~text
GIVEN reporting_workload belongs to tenant_A
WHEN it requests aggregates for tenant_B
THEN request is denied
AND neither raw data nor tenant_B statistics are returned
~~~

### 25.3. No arbitrary SQL queries

~~~text
GIVEN client can call approved aggregate report
WHEN it submits arbitrary filter or custom SQL referencing customer_email
THEN request is denied unless explicitly allowed and reviewed
~~~

### 25.4. Small groups

~~~text
GIVEN a group violates the report's approved disclosure criteria
WHEN the report is released
THEN group is suppressed, coarsened or otherwise handled per policy
AND raw group values are not present in response payload
~~~

### 25.5. Complementary suppression

~~~text
GIVEN a sensitive cell is suppressed
AND released totals or other cells could reconstruct it exactly
WHEN disclosure validation runs
THEN the release is rejected or adjusted according to policy
~~~

### 25.6. Repeated-query/differencing test

~~~text
GIVEN a recipient has already received a related release
WHEN it requests a slightly narrower overlapping group
THEN combined outputs are evaluated against the query-release policy
AND no trivial sensitive differencing bypass is allowed
~~~

A single simple rule test does not prove immunity against all inference; pair with threat modeling and combinational checks.

### 25.7. Distinct record vs. subject counts

~~~text
GIVEN one test customer contributes many orders
WHEN contributor-based disclosure checks run
THEN count of distinct subjects is not mistaken for count of orders
AND metric semantics remain correct
~~~

### 25.8. Viewing vs. exporting permissions

~~~text
GIVEN actor has VIEW_AGGREGATE_DASHBOARD permission only
WHEN actor requests bulk CSV export
THEN export is denied unless separately approved
~~~

### 25.9. Source projection

~~~text
GIVEN reporting job needs status, region and completion time only
WHEN query runs
THEN it does not materialize raw contact/address columns in output
AND the reporting workload cannot freely SELECT restricted source fields
~~~

### 25.10. Logs and error paths

~~~text
GIVEN synthetic raw records include fake sensitive markers
WHEN report generation succeeds, fails or retries
THEN markers do not appear in approved logs, traces or error responses
~~~

### 25.11. Retention and cleanup

~~~text
GIVEN an approved report's retention period or purpose has ended
WHEN lifecycle processing runs
THEN output and known copies are processed under policy
AND cleanup failures remain visible for retry and verification
~~~

### 25.12. Schema/dimension changes

~~~text
GIVEN report v1 is approved with region and week
WHEN report v2 adds street-level area or hourly grouping
THEN a new disclosure/purpose review is required
AND old approval is not silently reused
~~~

### 25.13. Accuracy and utility

~~~text
GIVEN synthetic data with known expected order counts
WHEN aggregation and disclosure rules execute
THEN metric calculation matches documented business semantics
AND any suppression/coarsening is represented accurately in metadata
~~~

### 25.14. AI or new partner recipients

~~~text
GIVEN an approved aggregate is scoped to internal operations
WHEN an AI vendor or external partner is added as recipient
THEN purpose, recipient, retention and disclosure review are required
AND sharing remains restricted until approved
~~~

**Note:** These are test specifications, **not proof a real system passed**. Report PASS only with run results and evidence across dataflows, IAM, DB, APIs, logs, and related copies.

## 26. Sharing minimization monitoring metrics

| Metric | Interpretation |
|---|---|
| **Raw records exported** | Granular records leaving boundaries for the target purpose |
| **Raw sensitive fields exported** | Which sensitive field types traverse which recipients |
| **Aggregate-only release ratio** | Share of sharing flows using aggregated outputs when purpose allows |
| **Output schema compliance** | Do reports match allowed fields/dimensions? |
| **Disclosure review coverage** | Which datasets/metrics were reviewed pre-release |
| **Small-cell findings** | Are cells failing criteria handled? |
| **Differencing-risk findings** | Combined reports/queries prone to back-calculation |
| **Recipient scope violations** | Out-of-scope parties accessing or requesting |
| **Unreviewed new dimensions** | Unapproved granularity increases |
| **Repeated-query anomalies** | Overlapping queries, narrow-filter patterns |
| **Export/CSV exceptions** | Out-of-contract file downloads/shares |
| **Downstream copy inventory** | Where outputs live across BI, caches, files, partners |
| **Retention/deletion lag** | Delay handling expired outputs/copies |
| **Metric correctness** | Metrics match documented business definitions |
| **Performance/egress** | Latency, transferred bytes/rows, source load |
| **Policy version coverage** | Outputs tied to right policy decisions and versions |

### 26.1. Never evaluate solely by byte count

A `COUNT` figure of a few bytes can disclose sensitive info about one person. Conversely, a large broad-group summary table may hold many bytes with far less personal exposure. **Data volume and disclosure risk are separate measures**.

### 26.2. Report observability limits honestly

If exports/backups/partners are not yet fully inventoried, never declare **zero raw copies** based solely on API logs. State verification scope and unverified gaps clearly.

## 27. End-to-end scenario: sharing delivery reports

### 27.1. Context

Order Platform has:

- Orders DB storing `order_id`, `customer_id`, email, address, delivery region, status, timestamps.
- Delivery Service fulfilling assigned orders.
- Operations BI tracking delivery performance.
- Partners wanting separate reports on their own performance.
- Management wanting to publish an overview chart.
- Logs, backups, data lake, and test environment.

Currently, nightly ETL loads `SELECT *` from `orders` into the warehouse, then distributes CSVs with emails and addresses to analysts to build pivot tables.

### 27.2. Problem analysis

- Raw PII crosses source boundaries even though dashboards need only counts/rates.
- Each CSV copy carries hard-to-govern retention and resharing rights.
- Partners could receive other partners' orders.
- File exports, email attachments, and notebooks multiply copies.
- Query v2 adding daily/fine-region grouping risks small cells.
- Public vs. internal reports require different disclosure levels.
- Deleting in Orders DB does not delete copies replicated to the warehouse.

### 27.3. Target model

~~~mermaid
flowchart TD
    A[("Orders raw in protected zone")] --> B["Approved metrics calculator"]
    B --> C["Tenant + partner + period filter"]
    C --> D["Field projection and aggregation"]
    D --> E["Recipient-aware disclosure policy"]
    E --> F["Operations aggregate"]
    E --> G["Partner-scoped aggregate"]
    E --> H["Public release after separate review"]
    F --> I["Internal BI"]
    G --> J["Partner API"]
    H --> K["Public dashboard"]
    F --> L["Retention/lineage/audit"]
    G --> L
    H --> L
~~~

### 27.4. Metric 1: weekly delivered order count

**Needed inputs:** status, completion timestamp, group/region, and tenant/partner scope where relevant.

**Output:** `report_week`, `delivered_order_count`, or counts by region after review.

**Not needed in output:** `customer_email`, full `shipping_address`, `payment_reference`, `support_note`.

### 27.5. Metric 2: on-time delivery rate

Illustrative definition:

\[
\text{On-time rate} = \frac{\text{Number of eligible delivered orders on time}}{\text{Number of eligible delivered orders}} \times 100\%.
\]

Conditions for *eligible*, *delivered*, and *on time* must be set by the data owner, covering cancellations, multiple delivery attempts, rescheduling, timezones, and missing timestamps.

For a hypothetical 200 eligible orders with 170 on time, rate = **85%**. Before publishing, inspect **denominators and contributor breadth**; 100% on a one-order group carries different risk from 85% across a large cohort.

### 27.6. Partner controls

Partner A receives aggregates solely over orders **within verified assignments**; never Partner B's totals, raw contacts, or personal histories.

A partner with very few orders may already **know nearly every transaction of its own**. Evaluate purpose and content in context: outputs suitable under a contractual task may still not be releasable broadly.

### 27.7. Broad publication controls

Public reports should enforce:

- Coarser dimensions where needed.
- Rare-group checks.
- Cross-checks against earlier releases and related totals.
- No arbitrary public filters merely because internal BI offers them.
- Review of business-sensitive data and individual inference risk.
- Approved release/retention schedules.

### 27.8. Cleaning legacy flows

Switching to aggregate-only APIs **does not delete previously distributed raw CSVs**. Inventory warehouse staging, data lakes, notebooks, exports, emails, and partners; determine retention/appropriate handling and execute cleanup with evidence.

## 28. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Aggregates are anonymous" | Small groups or identities exposed | Review inference and linkability |
| Dropping only names/emails | IDs, regions, timestamps still link | Check all quasi-identifiers and recipients |
| Treating record count as person count | One person contributes many records | Count/bound contributions where appropriate |
| One threshold for all datasets | Ignores sensitivity and auxiliary info | Risk-based disclosure policy |
| Suppressing one cell while keeping totals | Easily back-calculated by subtraction | Complementary suppression/release review |
| Allowing arbitrary API queries | Membership/differencing attacks | Operation/dimension/filter allowlists |
| Rate-limiting requests only | One request can still disclose | Check outputs and permissions |
| Rounding counts and claiming DP | Lacks valid statistical guarantees | Properly designed DP mechanisms if used |
| Sharing `COUNT=1` publicly because no IDs | Exposes person in group | Coarsen, suppress, or withhold release |
| Dashboard viewers allowed raw CSV download | Ignores operation scope | Separate `VIEW` and `EXPORT` |
| Checking frontend only | Payloads still include suppressed cells | Apply disclosure pre-API/response |
| Same detailed table for every recipient | Contexts and purposes differ | Recipient-specific contracts |
| Shared internally so ok for vendors | Expands recipients/purposes | Review onward sharing |
| Computing at source suffices | Outputs can still disclose | Independent output assessment |
| Neglecting SQL logs | Bind parameters/raw samples leak | Log minimization and testing |
| Unmanaged CSV copies | Retention/rights out of control | Data maps, cleanup, and evidence |
| Adding dimensions under old approval | New small cells emerge | Re-review schemas and groupings |
| Hashing `customer_id` then `GROUP BY` | Still per-person grouping | Review semantics and re-identification |
| Labeling PUBLIC based on "aggregate" name | Wrong output classification | Context-based label review |
| Treating all partners as one actor | Partners see each other's data | Assignment/tenant/recipient scoping |
| Deleting source deletes all reports | Exports/backups retain copies | Separate lineage and lifecycle |
| Keeping aggregates forever ("just stats") | Lacks purpose-bound retention | Dedicated output policies |
| Quietly altering counts | Misleads business decisions | Disclosure metadata and utility review |
| Ignoring sparse groups in tests | Fails to catch disclosure | Synthetic cases, cross-report tests |

## 29. Practical exercise: designing safe aggregate releases

**Context:** An organization wants to share delivery performance with Operations BI, three partners, and a public dashboard.

Source schema:

~~~text
orders(
    order_id,
    customer_id,
    tenant_id,
    partner_id,
    region,
    product_group,
    delivery_due_at,
    delivered_at,
    order_status,
    customer_email,
    shipping_address,
    support_note
)
~~~

Hypothetical aggregated dataset:

| Partner | Region | Week | Delivered | On time | Distinct customers |
|---|---|---|---:|---:|---:|
| P-A | NORTH | W1 | 120 | 110 | 105 |
| P-A | SOUTH | W1 | 2 | 2 | 2 |
| P-B | NORTH | W1 | 60 | 50 | 54 |
| P-C | RARE-Z | W1 | 1 | 1 | 1 |

The org-wide report also includes **regional totals** and tables for prior/next weeks. Recipients want to filter by **day, partner, region, product group** and download CSVs.

### 29.1. Tasks

1. Write separate purpose statements for **Operations BI, Partner A, and Public Dashboard**.
2. List raw fields needed to compute the two metrics: delivered count and on-time rate.
3. Design separate output schemas for the three recipient types.
4. Analyze cells **P-A/SOUTH** and **P-C/RARE-Z**; do not rely solely on row counts.
5. Explain why sharing regional totals + suppressed cells can enable differencing.
6. Propose safer dimensions/time windows for public release.
7. Evaluate CSV download rights vs. view-only dashboards.
8. Author policy metadata covering purpose, recipients, disclosure, retention, and review triggers.
9. Design 4 security tests (BOLA, filters, small cells, repeated queries) and 2 correctness/copy tests.
10. Outline handling legacy raw data already shared in warehouses/CSVs.
11. Describe when a raw field share might be needed, if ever, and dedicated exception permissions.
12. Explain why "fully anonymized" cannot be claimed merely by removing emails.

### 29.2. Analysis guidance

- **Operations BI** may need trends by product group or region, yet does not need raw addresses/customers by default.
- **Partner A** may receive reports on A's assigned work; never P-B/P-C's data.
- **Public** may receive only broad-region/monthly metrics, subject to disclosure review.
- **P-C/RARE-Z** is a single-customer group risking identification of an individual or transaction.
- **P-A/SOUTH** has two customers, also risky if auxiliary info exists.
- **Distinct customers** is a supporting check metric, not an automatic safety guarantee.
- **Filtering by day + product + region** can carve smaller groups than the W1 table.
- **CSV** needs separate export permissions and retention; never bundled with report-view roles.
- **Totals and prior releases** must be evaluated jointly.

### 29.3. Illustrative SQL

~~~sql
SELECT
    partner_id,
    region,
    DATE_TRUNC('week', delivered_at) AS report_week,
    COUNT(*) AS delivered_orders,
    SUM(CASE
          WHEN delivered_at <= delivery_due_at THEN 1
          ELSE 0
        END) AS on_time_orders,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    partner_id,
    region,
    DATE_TRUNC('week', delivered_at);
~~~

This query creates **an internal table for in-boundary assessment**; it does not mean all of these columns may be emitted. Add partner-scope authorization and per-recipient disclosure review before sharing.

Definitions of `DELIVERED`, delivery timestamps, and denominators must be standardized with the owner. If partners view only their own numbers, enforce scope server-side.

### 29.4. Illustrative tests

~~~text
GIVEN partner_A has only partner_A reporting permission
WHEN partner_A requests partner_B aggregates
THEN access is denied

GIVEN a report group has one distinct contributor
WHEN public release is prepared
THEN the group is handled according to the approved disclosure rule
AND the source value is not exposed via API payload

GIVEN a cell is suppressed
WHEN public release includes row/column totals
THEN disclosure validation checks whether the cell can be reconstructed

GIVEN a recipient has multiple overlapping reports
WHEN a narrow filter request is made
THEN query-release policy evaluates differencing risk

GIVEN synthetic orders with known timestamps
WHEN on-time metric is calculated
THEN numerator and denominator match the documented business definition

GIVEN an old raw export is identified
WHEN migration to aggregate-only sharing is completed
THEN old copies follow approved retention/cleanup actions
AND incomplete cleanup remains visible for follow-up
~~~

Tests are phrased as specifications, not proof of execution.

### 29.5. Acceptance evidence

- Source inventory, classification, and approved purpose.
- Recipient–metric–dimension–retention matrix.
- Query/operation catalog and effective DB permissions.
- Approved output policy/disclosure assessment.
- BOLA, filter, suppression, and differencing test results.
- Verification of count/rate correctness.
- Inspections of API payloads, logs, and CSVs.
- Copy inventory, retention, partners, and cleanup results.
- Access reviews and release audits.
- Remaining limitations and accountable owners.

## 30. "Aggregate sharing" implementation checklist

- [ ] Purpose and outcome clearly described per recipient.
- [ ] Metrics, population, units, dimensions, filters, and time windows defined.
- [ ] Raw fields needed for computation vs. unneeded fields inventoried.
- [ ] Where appropriate, aggregation runs inside authorized source boundaries.
- [ ] Raw rows are not exported by default merely for BI/partners to pivot.
- [ ] Outputs omit excess fields and have approved contracts.
- [ ] Record counts distinguished from distinct contributing subjects.
- [ ] Small groups, rare groups, sensitive attributes, and extreme values checked.
- [ ] Row/column totals, overlapping tables, and differencing risks assessed.
- [ ] No single suppression threshold treated as proof of absolute anonymity.
- [ ] When DP is used, mechanisms/parameters/budgets are properly engineered and verified.
- [ ] Query APIs enforce filter/metric/grouping allowlists, never arbitrary SQL.
- [ ] Tenant, assignment, purpose, recipient, and operations verified server-side.
- [ ] Dashboard `VIEW` does not imply `DOWNLOAD_CSV`/`BULK_EXPORT`.
- [ ] Outputs labeled/classified independently post-review, never `PUBLIC` by default.
- [ ] New recipients or changed dimensions/times/filters trigger re-review.
- [ ] Recipients and onward sharing governed by explicit policies.
- [ ] Logs, query histories, APM, and error paths omit unneeded raw data.
- [ ] Intermediate tables, caches, spills, retries, and staging have lifecycles.
- [ ] Aggregate outputs, CSVs, BI extracts, and partner copies have dedicated retention.
- [ ] Backups/restores obey prior restriction/deletion decisions.
- [ ] Test data uses synthetic inputs when feasible; never arbitrary raw production.
- [ ] Metric correctness checked and suppression/coarsening documented cleanly.
- [ ] Release metadata audited without writing raw PII into tickets/logs.
- [ ] Tests cover access, small cells, complementary suppression, repeated queries, and cleanup.
- [ ] Raw egress, copies, disclosure findings, and policy compliance measured.
- [ ] Clear owner, version, evidence, review cadence, and residual risks documented.

**Key takeaway:** **Aggregate sharing** **reduces granular data leaving source systems** when recipients need statistical figures. Effective design begins with **purpose, recipients, metrics, and minimal granularity**, computes inside authorized boundaries, and **assesses risks of the resulting output** before release. Counts or ratios can still disclose info via small groups, auxiliary data, and overlapping queries; therefore combine **classification, purpose-based access, output/disclosure policies, query restrictions, safe logging, retention, copy deletion, and cross-report testing**.
