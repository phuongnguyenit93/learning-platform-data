# Lineage, Data Quality, and Access Permissions on Alibaba Cloud

## 1. Context and Lesson Objectives

An e-commerce enterprise runs **Spring Boot on ECS/ACK**; orders reside in **ApsaraDB RDS for MySQL**, application events are stored in **OSS/SLS**, analytical data is ingested into **MaxCompute**, and revenue aggregations are served via **Hologres** and **Quick BI** dashboards. When the “Today’s Revenue” report drops abnormally, the person in charge needs to answer three questions:

1. **Lineage — where does the data come from?** Which tables does the report read from, through which transformations, and which systems will be impacted if a source column is modified?
2. **Quality — are the numbers trustworthy?** Are there missing partitions, duplicate `order_id`s, invalid currencies, negative total amounts, late-arriving data, or schema changes?
3. **Access permissions — who can view or export the data?** Finance specialists are allowed to read total revenue, but should they be able to view customer phone numbers or addresses and download the entire transaction table?

These three pillars combine into **data governance**: knowing the origin, validating trustworthiness, and granting access only to the right principals within the necessary scope. A fast data warehouse without lineage and quality checks can return wrong answers; a clean data warehouse with wrong permissions can cause data leaks.

The lesson **“Lineage, Data Quality, and Access Permissions”** belongs to the **Data & Analytics Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It uses services such as **DataWorks, Data Map, Data Quality, Data Security Guard, MaxCompute, Hologres, Data Lake Formation (DLF), OSS, RDS, and Quick BI** to illustrate an analytical system that operates securely, scales effectively, and keeps costs under control.

### 1.1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish **metadata, catalog, table lineage, column lineage, task dependency, and business lineage**.
2. Use **DataWorks Data Map** to trace sources, targets, and impact analysis, and recognize lineage edges that cannot be inferred automatically.
3. Design a **data contract**, owner, freshness SLO, and quality rule set for orders, events, and aggregations.
4. Configure and explain the **DataWorks Data Quality** workflow: templates, rules, monitors, scheduling, strong/weak policies, blocking, and alerting.
5. Distinguish **RAM permissions, DataWorks workspace roles, MaxCompute object permissions, LabelSecurity, Row Access Policy, Hologres/OSS permissions, and report viewing permissions**.
6. Plan sensitive data protection with **Data Security Guard**: classification/grading, detection, masking, risk detection, and auditing.
7. Design least-privilege read permissions and a request–approve–expire–revoke workflow for analysts or a dashboard.
8. Handle quality incidents using lineage to isolate downstream impact, halt publication of bad data, and run reconciled backfills.
9. Practice in a sandbox with synthetic data, testing alerts, access permissions, rollback, and cleanup.
10. Build a selection table for DataWorks editions, resources, compute charges, and governance costs suited to the context.

### 1.2. Scope and Boundaries

- **DataWorks** supports development, orchestration, metadata management, data quality, and permissions depending on the edition; **it does not replace the execution/storage resources** of MaxCompute, Hologres, EMR, or OSS.
- SQL examples use **common MaxCompute SQL / standard SQL at an illustrative level**. For Hologres (PostgreSQL-compatible), RDS MySQL, or Spark SQL, syntax, data types, and permission models may differ.
- Permission to view **metadata** is not equivalent to **SELECT permission on the data table**, and SELECT permission does not necessarily include **download/export**.
- **Data that has already been viewed/copied out** cannot be revoked by issuing a `REVOKE` on a database permission.
- All dashboards and queries in this lesson use synthetic data; never use production orders, phone numbers, or AccessKeys for practice.
- Features may change by **region, edition, engine version, and entitlement** in 2026; verify the Console and documentation at implementation time.

## 2. Four Foundational Concepts: Data Asset, Metadata, Lineage, Quality

| Concept | Definition | Example from the e-commerce app |
|---|---|---|
| **Data asset** | A table, file, dataset, API, model, or report with business value | `fact_orders_daily` |
| **Technical metadata** | Schema, column types, location, partition, owner, lifecycle, storage size | `order_id STRING`, `dt STRING` |
| **Business metadata** | Description, metric definitions, units, owner/steward, sensitivity | `net_revenue` is revenue after refunds |
| **Operational metadata** | Schedule, task status, updated time, row counts, cost, SLA | ETL completed at 02:15 |
| **Data lineage** | Source → transformation → output and impact relationships | `RDS.orders → ods_orders → dwd_orders → dws_sales` |
| **Data quality** | Fitness for intended use: complete, valid, unique, consistent, timely | `order_id` non-duplicate, revenue >= 0 per definition |
| **Data ownership** | Accountability for decisions and handling quality/specifications | Finance owner of the revenue metric |
| **Data access policy** | Permissions allowing a principal to perform actions on an asset | `finance-analyst` SELECT on aggregate view |
| **Sensitivity classification** | Grouping tables/columns by sensitivity level | `phone`/`email` = sensitive data |
| **Data contract** | Producer–consumer agreement on schema, semantics, SLO, and change process | `order_status` enum, freshness < 2 hours |

**Having a named data asset does not mean it is governed.** It requires an owner, description, lineage, quality criteria, data classification, and a permission request workflow.

### 2.1. Technical Lineage vs. Business Lineage

**Technical lineage** describes tables/columns derived from SQL tasks or synchronization jobs. **Business lineage** links dashboard figures to concepts such as net revenue, discounts, and completed order counts. A column named **amount** might represent pre-discount amount, post-discount amount, or paid amount. SQL lineage can show the data movement path, but it does not automatically define the accounting meaning of a column.

Therefore, a **business glossary/data dictionary** must supplement metric definitions and stewardship. A report with complete technical lineage can still be wrong because two departments use different definitions of a “successful order.”

### 2.2. Task Dependency Is Not Data Lineage

Configuring the scheduler so Task A runs before Task B **does not prove** that Task B actually reads Task A’s data. Conversely, Task B might read Table C via a script or external connection outside DataWorks that the scheduler cannot see. **Task dependency** is for orchestration; **data lineage** describes actual data flowing through tables, columns, and fields. The two graphs complement each other, but they cannot replace each other.

## 3. Reference Architecture from Transactional System to Dashboard

~~~mermaid
flowchart LR
    subgraph SRC["Sources"]
        RDS["RDS MySQL\norders, payments, customers"]
        OSS["OSS / SLS\napplication events"]
    end
    RDS --> INT["DataWorks Data Integration\nbatch/CDC"]
    OSS --> INT
    INT --> ODS["MaxCompute ODS\nraw copies"]
    ODS --> DWD["MaxCompute DWD\ncleaned facts/dimensions"]
    DWD --> DWS["MaxCompute DWS\naggregates"]
    DWS --> HOL["Hologres serving"]
    HOL --> BI["Quick BI reports"]
    DWS --> API["DataService/API\ncontrolled consumers"]

    MAP["DataWorks Data Map\ncatalog/lineage/impact"] -. "metadata + lineage" .-> ODS
    MAP -. "metadata + lineage" .-> DWS
    DQ["DataWorks Data Quality\nrules + monitors"] -. "gates" .-> DWD
    DQ -. "gates" .-> DWS
    SEC["Data Security Guard\nclassification/masking/audit"] -. "inspect" .-> DWD
    ACL["RAM + workspace RBAC +\nMaxCompute/Hologres permissions"] -. "enforce" .-> DWS
    ACL -. "enforce" .-> HOL
~~~

### 3.1. Responsibilities by Layer

| Layer | Data / Function | Who Controls It? |
|---|---|---|
| **RDS/OSS** | Business source, raw objects, and events | App owner, DBA, storage owner |
| **DataWorks Data Integration** | Batch/CDC synchronization, schema mapping, ingestion schedule | Data engineer, platform |
| **MaxCompute ODS** | Near-source copy, partitioned by day | Data engineering, source steward |
| **MaxCompute DWD** | Cleaned data, standardized keys/currency/status | Domain data owner |
| **MaxCompute DWS/ADS** | Aggregates and data marts with metric contracts | Data product owner |
| **Hologres** | Fast query/SQL serving for BI or applications | Analytics platform/team |
| **Quick BI** | Datasets/dashboards/role-level consumption | BI owner and access approver |
| **Data Map** | Search, descriptions, lineage, impact | Metadata steward |
| **Data Quality** | Rule checks, alerts, downstream blocking | Producer + data steward |
| **Data Security Guard** | Sensitive data discovery, masking, risk audit | Security/data governance |
| **MaxCompute/OSS/Hologres ACL** | Actual read/write/export permissions | Resource owner/security admin |

### 3.2. Separating the Data Plane from the Control Plane

- **Data plane:** where data is processed and stored (MaxCompute, Hologres, OSS, RDS, EMR).
- **Control plane:** DataWorks schedules jobs/records metadata, Data Map builds the lineage graph, Data Quality orchestrates checks, and Security Guard assists with data controls.
- **Enforcement plane:** **RAM/MaxCompute ACL/LabelSecurity/Row Policy/Hologres GRANT/OSS policy** and masking/row-filtering mechanisms enforced at the source or appropriate serving layer.

DataWorks may display a **Request Permissions** button; approval must actually grant permissions on the corresponding **engine/data asset**. Assigning the Developer role in DataWorks does not mean the account has SELECT access to any production table.

### 3.3. Do Not Assume Every Pipeline Shows Lineage

At design time, build a **coverage matrix**. For example, Data Map can infer lineage from DataWorks scheduling, Data Integration, and certain SQL jobs, whereas **ad-hoc SQL run outside the scheduler, complex UDF code, custom Java applications writing data directly, or tools outside Alibaba Cloud** may not be detected automatically. When a required lineage relationship is missing, supplement it via metadata/contracts or product-supported lineage integration; never draw fake edges that mislead impact analysis.

## 4. DataWorks in the Analytics Ecosystem: Which Tool Does What?

| Service | Nature | Role in This Lesson |
|---|---|---|
| **DataWorks Data Map** | Enterprise data catalog, metadata, table/column lineage, impact | Discovering sources and downstream dependencies |
| **DataWorks Data Quality (DQC)** | Rule engine to validate and block/alert on bad data | Trusting output data |
| **DataWorks Data Security Guard** | Data discovery, classification, masking, audit, risk | Detecting and governing sensitive data |
| **DataWorks Data Asset Governance** | Asset governance, resource/quality/security issues, and health scores | Health reporting, action items, optimization |
| **DataWorks Approval/Security Center** | Request and approval workflows for certain permissions | Request–approve for data access |
| **MaxCompute** | Distributed data warehouse/compute engine | SQL analytics, ODS/DWD/DWS tables, and object ACLs |
| **Hologres** | Real-time analytics/serving on its own engine | BI serving and PostgreSQL-style permissions |
| **DLF + OSS** | Lake metadata/catalog and object storage | Governing tables on a data lake |
| **EMR / Spark / Flink** | Compute/stream processing | ETL/streaming sources and conditional metadata |
| **Quick BI** | BI and visual analytics | End consumers, additional data permissions |
| **RAM / ActionTrail / SLS** | Cloud identity/audit/logging | IAM, event logs, incident evidence |

### 4.1. What Does the DataWorks Edition Determine?

According to the 2026 feature matrix, DataWorks offers **Basic, Standard, Professional, and Enterprise**:

- **Data Map metadata search and catalog** are available across editions, while **table/column lineage** requires **Standard or higher**.
- **Data albums** belong to **Professional or higher**.
- **Data Quality** includes basic rule templates/monitors; **dynamic thresholds, custom quality rule templates, and quality reports** are **Enterprise** features.
- **Data Security Guard** has a minimum requirement of **Standard**; specific masking/risk techniques and entitlements depend on edition and data source.
- Full **Data Asset Governance** requires **Enterprise**, subject to regional availability and specific feature limits.
- Certain **custom webhooks** for quality are only available in **Enterprise**.
- Regardless of edition purchased, resource groups, scheduled instances, quality rule runs, and MaxCompute/OSS storage/compute may be **billed separately**.

Do not plan to “use Basic and still get Data Map lineage, dynamic quality thresholds, and enterprise audit identically.” Before creating a project, check **Edition Features, region availability, quotas, and Billing** in your account.

## 5. Data Map: Data Must Be Discoverable Before It Can Be Governed

Data Map is the **data catalog** in DataWorks. Its core capabilities include **metadata acquisition**, asset search, table inspection, tagging/categories, **table/column lineage**, impact analysis, and scoped metadata access permissions.

### 5.1. Metadata Acquisition

| Source | Common Method | Conditions / Limits |
|---|---|---|
| **MaxCompute** | Built-in metadata collection | Requires project/region/permissions and an associated DataWorks workspace |
| **DLF catalog** | Built-in collection | Proper DLF metadata/lake configuration |
| **Hologres, EMR Hive, RDS MySQL, PostgreSQL** | Source-specific custom metadata collection | Connector, credentials, resource group, and network |
| **StarRocks, AnalyticDB, Lindorm, Tablestore** | Collection via supported integration | Metadata coverage varies by engine |
| **OSS raw files** | Via DLF/external tables or self-managed metadata | Files in a bucket do not automatically become tables with column lineage |
| **Custom Python/Java ETL** | Check whether parser/lineage integration is supported | Not all code has lineage inferred automatically |

Data Map **can display metadata for a table without having complete lineage**; these are two separate capabilities. Successfully collecting a schema does not mean all upstream inputs to the table are known.

### 5.2. What Metadata Should a Data Product Have?

| Metadata Field | Example |
|---|---|
| Asset name | `dws_sales_daily` |
| Business description | Daily net revenue total, currency VND |
| Owner / steward | Finance Data Product Owner / Data Engineering |
| Source of truth | RDS `orders`/`payments` |
| Producer | Task `aggregate_sales_daily` |
| Consumer | Hologres `sales_dashboard`, finance API |
| Freshness SLO | Completed no later than 07:00 Asia/Ho_Chi_Minh |
| Data quality policy | completeness, uniqueness, reconciliation |
| Sensitivity | Internal aggregate; raw customer columns Restricted |
| Retention | 36 months for aggregates; raw data per policy |
| Access method | Published view with SELECT, approval request |
| Lineage status | Verified / Partial / Missing edge |
| Incident contact | Clear data on-call and owner |

A useful governance rule is **never publish a critical dataset without an owner, SLA, description, and valid access permissions**. However, that is an **enterprise policy**, not a default block enforced automatically by DataWorks on every incomplete dataset.
## 6. Data Lineage from Table to Column and Dashboard

### 6.1. Revenue Lineage Graph

~~~mermaid
flowchart LR
    RDS["RDS.orders\norder_id, amount, status, updated_at"] --> SYNC["Data Integration\nsync_orders"]
    SYNC --> ODS["MaxCompute.ods_orders\n1 record per source event"]
    ODS --> CLEAN["SQL clean_orders\nnormalize status/currency"]
    CLEAN --> DWD["MaxCompute.dwd_orders\nfact records"]
    DWD --> AGG["SQL aggregate_sales"]
    AGG --> DWS["MaxCompute.dws_sales_daily\npaid_amount, order_count"]
    DWS --> HOL["Hologres.sales_daily"]
    HOL --> QBI["Quick BI revenue dashboard"]
    RDS2["RDS.refunds\nrefund_amount"] --> SYNC2["Data Integration sync_refunds"]
    SYNC2 --> REF["MaxCompute.dwd_refunds"]
    REF --> AGG
~~~

**Table lineage** identifies source and target tables, such as **dwd_orders → dws_sales_daily**. **Column lineage** describes how **dws_sales_daily.net_revenue_vnd** derives from **dwd_orders.amount_vnd** and **dwd_refunds.refund_amount_vnd** via subtraction/aggregation. **Impact analysis** answers: if the type or semantics of **amount_vnd** changes, which downstream tables/APIs could be affected?

### 6.2. Column Lineage Example

| Output Field | Source | Transformation | Change Risk |
|---|---|---|---|
| `dt` | `orders.paid_at` | Convert to date in business timezone | Date shift between UTC → Asia/Ho_Chi_Minh |
| `order_count` | `orders.order_id`, `status` | `COUNT DISTINCT` of paid orders | Duplicate events causing overcount |
| `gross_amount_vnd` | `orders.amount`, `currency` | `SUM` after normalizing currency unit | Decimal overflow or FX rate |
| `refund_amount_vnd` | `refunds.amount` | `SUM` of valid refunds in the same period | Refunds arriving later than the original order date |
| `net_revenue_vnd` | `gross`, `refund` | `gross_amount - refund_amount` | Finance definition may differ |
| `customer_phone` | `customers.phone` | Copy or mask per policy | PII, should not flow into aggregate reports |

**Never infer from a field name that the data has low sensitivity.** A field that has been renamed, hashed, or joined can still contain personally identifiable information. Lineage helps trace sensitive sources; classification/masking and engine permissions actually protect the consumption path.

### 6.3. Reading the Graph Correctly

When Data Map displays lineage edges, verify:

1. **Edge type:** is it source-to-target table, field derivation, or task dependency?
2. **Freshness:** offline lineage may refresh **T+1**, so newly deployed changes might not yet be reflected.
3. **Coverage:** lineage may show only part of the path, especially with custom scripts, UDFs, external APIs, or ad-hoc SQL.
4. **Owner:** who confirms the transformation logic and updates the contract when a column changes?
5. **Impact:** which downstream tables, views, APIs, and dashboards are recorded; do dashboards outside DataWorks appear automatically?

According to Data Map documentation in 2026, lineage is typically derived from **scheduling jobs and data synchronization**, excluding lineage from **manual/ad-hoc SQL**. One documentation page notes that offline lineage updates **T+1**; the detailed MaxCompute page describes collecting lineage from actual operations while still excluding manual operations. Always verify **the lineage source, update timing, and specific environment**, and do not promise real-time lineage for every source.

### 6.4. Tasks with Dependencies That Do Not Contribute Data

For example, a task **check_source_ready** runs before **aggregate_sales** to ensure the environment is ready. This dependency does not mean **check_source_ready** is a data source for `dws_sales_daily`. Conversely, a Java job running outside DataWorks might write an OSS object read by a later task, yet Data Map does not see it due to missing metadata integration. Record **untracked edges** in the data contract so lineage does not create a false sense of full coverage.

## 7. Viewing and Verifying Lineage in DataWorks Data Map

### 7.1. Preparation

1. Enable **DataWorks Standard or higher** for lineage features.
2. Link the workspace to **MaxCompute/Hologres/EMR/DLF** compute resources as needed with metadata permissions.
3. Configure **metadata acquisition** for sources not collected by default.
4. Ensure ETL or sync jobs have run properly and metadata/lineage has refreshed.
5. Assign a data owner, description, and least-privilege permissions for metadata viewers.

### 7.2. Console Walkthrough

1. Open **DataWorks → Data Map** in the right region/workspace.
2. Search for the asset by name, schema, project, or description keyword, such as **dws_sales_daily**.
3. Open **Table Details → Lineage Information**.
4. Select **Table Lineage** to trace from inputs to downstream tables.
5. Select **Column/Field Lineage** to inspect the upstream source of **net_revenue_vnd**.
6. Use **Impact Analysis**, filter by depth/object type, and download results if authorized.
7. Verify every critical edge against SQL/job configuration; mark **Missing/Unverified** edges.
8. Before altering a column, notify owners/downstream consumers, review the schema contract, and rehearse the change.
9. After deployment, verify metadata refresh and rerun relevant data quality tests.
10. Keep a change record: modified column, impacted systems, approver, and test evidence.

**A lineage view is not proof of SELECT permission.** Data Map can show table/column names even when a user cannot read the contents; without query/preview permission, use the **Request Permissions** workflow instead of asking a DBA for ad-hoc file exports.

### 7.3. Limits by Source and Parser

| Scenario | Risk of Missing Lineage | How to Verify |
|---|---|---|
| DataWorks SQL tasks + MaxCompute | Can parse table/column lineage when supported by the parser | Run the task and check Data Map after refresh |
| Data Integration sync MySQL→MaxCompute | Mapping is the primary lineage source | Check columns and mapping rules |
| EMR Hive | Without **EMR-HOOK**, lineage may not appear | Verify hook and metadata collector |
| DLF tables | Depends on DLF metadata and associated compute engine | Check DLF and Serverless Spark/Flink/StarRocks integration |
| Python/PyODPS code | Tracing may require declaring scheduling parameters | Cross-check actual SQL/metadata and PyODPS docs |
| Ad-hoc SQL in a separate Console | Not captured automatically by Data Map | Supplement with documentation/lineage integration |
| Data-transforming UDFs | Field-level logic is not always inferred | Document the UDF contract and test |
| External SaaS/dashboards | Downstream consumption does not appear completely by itself | Maintain a consumer registry and BI ownership |

**Data Map metadata collection** supports many sources including MySQL, SQL Server, Hologres, Lindorm, AnalyticDB, and Tablestore, but **metadata support** does not guarantee **end-to-end column lineage** for every connector.

### 7.4. Impact Analysis Before a Breaking Change

Suppose table **dwd_orders** needs to change column **amount_vnd DECIMAL** to **amount_cents BIGINT**. Safe steps:

1. Find downstream dependencies in Data Map via **table/field lineage**.
2. List SQL queries, Hologres materialized views, Quick BI measures, and managed APIs.
3. Classify consumers using **`SELECT *`**, aliases, or strict schema contracts.
4. Apply an **expand–migrate–contract** strategy: add the new column, dual-produce, verify totals, migrate downstream consumers, and drop the old column only after the deprecation window.
5. Update the business glossary and quality checks: currency, unit, precision, allowable values.
6. Run finance reconciliation and compare reports before/after on the same business date.
7. Deploy only after approval, with a rollback plan for ETL and the serving layer.

A graph missing external consumers does not justify concluding “nobody is impacted”; you need a **consumer registry and owner review**.

## 8. Designing Metadata Governance and Ownership

### 8.1. Data Stewardship and RACI

| Task | Data Owner | Data Steward | Data Engineer | Security Admin | Analyst |
|---|---|---|---|---|---|
| Define revenue metric | **Accountable** | Consult | Implement | Review if sensitive | Consult |
| Asset description and glossary | Approve | **Responsible** | Technical metadata | Review | Read |
| Define quality thresholds | Approve | **Responsible** | Implement | Consult | Feedback |
| Handle failed quality gate | Decide accept/reject | Triage | Fix/backfill | Consult | Informed |
| Classify PII | Accountable | Propose | Tag/source list | **Approve policy** | Informed |
| Grant SELECT/export | Approve business need | Check purpose | Implement grant | **Review risk** | Request |
| Revoke on role change | Approve | Validate owner | Revoke engine access | Audit | No action |
| Update lineage post-migration | Notify consumers | Verify graph | **Implement** | Verify classification | Re-test |

These roles are a **recommended RACI**, not built-in role names auto-created by Alibaba Cloud. Map them to **DataWorks Workspace Administrator/Developer/O&M/Data Governance Administrator/Security Administrator** roles, RAM policies, and engine permissions.

### 8.2. Minimal Data Product Contract

A data contract can be stored in a repository and referenced in Data Map:

~~~yaml
# Internal contract example, NOT a DataWorks YAML API schema.
asset: finance.dws_sales_daily
owner: finance-data-owner
steward: data-governance
source_of_truth: rds.orders_and_refunds
grain: one_row_per_business_date_and_currency
primary_keys: [business_date, currency]
freshness:
  due_time_local: "07:00"
  timezone: "Asia/Ho_Chi_Minh"
quality:
  critical:
    - "order_count >= 0"
    - "unique(business_date,currency)"
    - "daily aggregates reconcile with approved source"
  warning:
    - "day_over_day_change <= approved_threshold"
sensitivity: internal_aggregate
consumers:
  - quickbi.finance_revenue
  - api.finance_metrics
version: "1.0"
change_policy: "notify_downstream_and_test_before_breaking_change"
~~~

In this example, **freshness** and **variance thresholds** must be approved by the business owner; nobody should arbitrarily pick ±10% as a universal rule. **Zero orders today** may be normal on a public holiday for one business, yet represent a severe outage for a 24/7 payment system.

### 8.3. Metadata Quality Must Also Be Measured

Governance metrics:

- **Owner coverage:** what percentage of critical tables have an owner?
- **Description coverage:** what percentage of fields have business meaning documented?
- **Lineage coverage:** how many assets have verified upstream/downstream links?
- **Classification coverage:** how many sensitive tables/columns are classified?
- **Rule coverage:** how many critical tables have quality monitoring?
- **Access review coverage:** percentage of sensitive permissions reviewed on schedule.

Do not confuse **counting tables with rules** with **good quality**: a table with 50 overly loose rules can still publish dirty data.

## 9. Data Quality: Six Dimensions and Verifying Trustworthy Data

**DataWorks Data Quality** lets you define rules checking tables/fields, bind them to scheduling tasks, send alerts, or block downstream tasks when data fails based on rule strength.

| Quality Dimension | Meaning | Example Check |
|---|---|---|
| **Completeness** | Required data is not missing | `order_id` not NULL, partition has expected orders |
| **Uniqueness** | Keys are not duplicated | `COUNT(*) = COUNT(DISTINCT order_id)` |
| **Validity** | Values belong to valid domain/format | `status` in allowed enum, `currency = VND` |
| **Accuracy** | Numbers match business truth | Total = sum(line items) after discount per rule |
| **Consistency** | Sources/tables agree with each other | `dws` gross = `dwd` aggregate, refunds reconcile |
| **Timeliness/Freshness** | Data arrives on time | Yesterday’s `dt` completes before 07:00 |
| **Integrity** | References/keys are not orphaned | `order_items.order_id` must have an order |
| **Distribution/Anomaly** | Statistics do not deviate abnormally | Order count drops 70% triggers alert |

**Some extended dimensions** such as integrity, consistency, and freshness are standard data engineering terms; official names of rule templates/metrics inside DataWorks may differ. Do not assume every check is a built-in template: complex rules may require **custom SQL** or business validation programs.

### 9.1. Data Quality vs. Infrastructure Monitoring

- **CloudMonitor/MaxCompute runtime:** did the job run / did CPU error out?
- **DataWorks Operation Center:** did the task succeed or fail, and was the SLA/baseline delayed?
- **Data Quality:** is the data just written by the task **correct in content**?
- **Business reconciliation:** do the results match accounting/settlement definitions?

A **Succeeded** job can still produce an empty partition because the source query returned 0 rows. A **Passed** Data Quality check also does not prove business correctness without the right rules.

### 9.2. Choosing Thresholds by Business Impact

| Rule | Initial Suggested Threshold | Strength |
|---|---|---|
| `order_id` null count | **= 0** | Strong |
| duplicate business order keys | **= 0** | Strong |
| `amount_vnd < 0` on paid-only table | **= 0**, if defined so by finance | Strong |
| `order_item` reference without parent | **= 0** | Strong |
| Row count yesterday | **> 0** when transactions are guaranteed that day | Strong or Weak per calendar |
| DoD revenue change | Alert when exceeding seasonal/weekday threshold | Weak |
| Data delayed past 07:00 local | Alert/block per reporting commitment | Strong if publishing before mandatory cutoff |
| Null `discount_code` | May be valid | **Do not create a 0-null rule** |

Example thresholds should be treated as **suggested policies to calibrate**, not DataWorks defaults. Avoid using **strong blocking** for rules with high false-positive rates, as that can stall the entire downstream pipeline for extended periods.

## 10. SQL for Data Quality Checks: MaxCompute Illustrations

Assume table **dwd_orders** has columns **`dt STRING, order_id STRING, customer_id STRING, order_status STRING, amount_vnd DECIMAL(18,2), currency STRING`**. **`dt`** may be a partition column or regular column depending on actual schema.

### 10.1. Completeness, Duplication, and Validity

~~~sql
-- Read-only SELECT example matching MaxCompute SQL principles.
-- Replace table, partition dt, and enum with your approved production schema.
SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN order_id IS NULL OR order_id = '' THEN 1 ELSE 0 END) AS missing_order_ids,
  COUNT(order_id) - COUNT(DISTINCT order_id) AS duplicate_order_count,
  SUM(CASE WHEN amount_vnd < 0 THEN 1 ELSE 0 END) AS negative_amount_count,
  SUM(CASE WHEN currency <> 'VND' OR currency IS NULL THEN 1 ELSE 0 END) AS bad_currency_count,
  SUM(CASE WHEN order_status NOT IN ('PAID','REFUNDED','CANCELLED') OR order_status IS NULL
      THEN 1 ELSE 0 END) AS bad_status_count
FROM dwd_orders
WHERE dt = '20261128';
~~~

**Interpretation:** If each row is **one order**, `COUNT(order_id) − COUNT(DISTINCT order_id)` reflects duplicated non-NULL keys, while NULL `order_id`s are counted separately in `missing_order_ids`. If the data is at **event grain** with multiple valid status updates per order, this check will falsely report duplicates; define the grain before setting the rule. Negative `amount` values can sometimes represent valid business returns/refunds; a rule is only right for a table/metric with a clear contract.

### 10.2. Partition Freshness

~~~sql
-- Check daily partition row counts; does not represent absolute SLA alone.
SELECT dt, COUNT(*) AS row_count
FROM dwd_orders
WHERE dt IN ('20261127', '20261128')
GROUP BY dt
ORDER BY dt;
~~~

**`COUNT(*) > 0` does not prove 07:00 freshness.** Combine **scheduling completion timestamp**, watermark/last source `updated_at`, and the time **the latest data was actually ingested**. For CDC, freshness is better measured by **max source event timestamp vs. current time** or replication lag, rather than merely seeing rows in a partition.

### 10.3. Reconciliation Between Detailed and Aggregated Data

~~~sql
-- Example comparing PAID order counts between DWD and DWS.
-- Assumes dws_sales_daily exists and business formulas are aligned.
WITH detailed AS (
  SELECT dt, COUNT(DISTINCT order_id) AS paid_orders
  FROM dwd_orders
  WHERE dt = '20261128' AND order_status = 'PAID'
  GROUP BY dt
),
aggregated AS (
  SELECT dt, SUM(paid_order_count) AS paid_orders
  FROM dws_sales_daily
  WHERE dt = '20261128'
  GROUP BY dt
)
SELECT
  d.dt,
  d.paid_orders AS dwd_paid_orders,
  a.paid_orders AS dws_paid_orders,
  d.paid_orders - a.paid_orders AS mismatch
FROM detailed d
LEFT JOIN aggregated a ON d.dt = a.dt;
~~~

If **`NULL`** is returned for `dws_paid_orders`, it may indicate a **missing partition**—do not treat `NULL = 0` and ignore it. If DWS groups by **business timezone** date while DWD uses UTC, totals can diverge around midnight; align time, grain, and status definitions.

### 10.4. Detecting Orphaned Foreign-Key Rows

~~~sql
-- Scope to a lab partition instead of scanning full history.
SELECT COUNT(*) AS orphan_items
FROM dwd_order_items i
LEFT JOIN dwd_orders o
  ON i.order_id = o.order_id AND i.dt = o.dt
WHERE i.dt = '20261128'
  AND o.order_id IS NULL;
~~~

This reflects a **domain assumption**: `order_items` and `orders` share the same `dt` by business key. Real systems may have **late-arriving dimensions/parents**, so partition-join requirements must account for the business contract and watermarks. On very large tables, cross-shuffle joins can incur significant compute cost; use sampling, partition pruning, or engine-optimized rule checks.

### 10.5. SQL Results Do Not Automatically Become a DataWorks Quality Rule

The SQL statements above illustrate logic. To get **alerts or downstream blocking**, configure the corresponding **Data Quality rule/monitor and trigger** in the Console or supported API. Running SQL manually and seeing 0 error rows **creates no automatic guardrail**; you must bind rules to schedules/data-producing tasks, retain run records, and configure alerts.
## 11. DataWorks Data Quality: Templates, Rules, Monitors, and Blocking

### 11.1. Four Building Blocks in Data Quality

Per DataWorks 2026 documentation, the workflow centers on four concepts:

1. **Template:** reusable validation logic, such as row count, distinct count, null count, range, and custom SQL.
2. **Monitoring Rule:** a specific instance of a template bound to a table/column and threshold.
3. **Monitor:** a plan checking a data scope such as a partition, associating rules with a data-producing scheduling node.
4. **Rule strength/action:** **Strong/Weak**, failing/blocking downstream execution or alerting only per policy.

~~~mermaid
flowchart TD
    NODE["Data Studio job\nbuild DWD partition dt"] --> SUCCESS{"Task write successful?"}
    SUCCESS -->|No| FAIL["Scheduling failure alert"]
    SUCCESS -->|Yes| MON["Data Quality monitor\nscope: dt partition"]
    MON --> R1["Strong: duplicate order_id = 0"]
    MON --> R2["Strong: null order_id = 0"]
    MON --> R3["Weak: row count anomaly"]
    R1 --> VERDICT{"Quality verdict"}
    R2 --> VERDICT
    R3 --> VERDICT
    VERDICT -->|Strong fails| BLOCK["Block dependent publication\nalert owner"]
    VERDICT -->|Pass or weak warning| PASS["Continue DWS / serving"]
~~~

DataWorks can **intercept/stop dirty data propagation** via configured scheduler/rule mechanisms. **A failed quality gate does not automatically roll back writes already committed to DWD**: staging data may already exist. Build a **quarantine** path or publish from verified partitions after checks pass.

### 11.2. Console Configuration Workflow

1. Open **DataWorks → Data Quality → Rule List** (or the corresponding interface for your version).
2. Select a datasource/table with acquired metadata, such as **MaxCompute.dwd_orders**.
3. Choose a built-in template (**null count, distinct count, row count**) or custom SQL.
4. Set threshold/logic, **Strong or Weak**, owner, and business semantics description.
5. Create a **Monitor**, select data scope such as partition **`dt = business_date_parameter`**, using the exact scheduling parameter syntax supported by the product.
6. Click **Preview** to verify the resolved partition targets the right date.
7. Associate the monitor with the **data-producing scheduling node**.
8. Configure alert subscriptions, channels/recipients, and escalation.
9. Test in sandbox; inspect **Running Records**, generated SQL, and failing records.
10. Deploy through the dev→prod workflow, preserving versions and edit permissions.

**An incorrect scheduling parameter expression can check the wrong partition and produce a false pass.** Test on a day with data, a day missing data, and a day with a business exception.

### 11.3. Quality Monitoring Node in Data Studio

Per documentation updated 06/2026, **Quality Monitoring Node** has specific limits:

- One node monitors **one table**, though it can contain multiple rules.
- For partitioned tables, a **partition filter expression** must be specified; non-partitioned tables can be monitored as a whole.
- The datasource/table must be **bound to the workspace**.
- The feature requires a **serverless resource group** as documented.
- Rules created inside a Data Studio node have their own lifecycle; they appear in the Data Quality module, though scheduling management may remain tied to the node.
- Redeploying after modifying rules in the node can **overwrite** the previous rule set.

Clarify **rule ownership**: manage rules either from Rule List/Monitor or from the Data Studio Quality Monitoring Node. Avoid having two teams edit rules in both places without knowing sync behavior.

### 11.4. Limits and Configuration Pitfalls

| Condition | Risk |
|---|---|
| Metadata not yet acquired | Unable to select the table |
| Resource group cannot reach datasource | Quality SQL fails to execute |
| Virtual/dry-run scheduling node | Does not automatically trigger quality checks |
| Wrong partition expression | Checks the wrong business date |
| Overly sensitive Strong rule | Blocks all downstream jobs due to false positives |
| Unverified alert recipients | Bad data occurs without anyone knowing |
| Rules not deployed from dev to prod | Guardrails are inactive in production |
| Many rules scanning billion-row tables | Engine compute bill spikes |
| Missing owner | Nobody decides how to backfill |

Supported sources include MaxCompute, EMR, Hologres, AnalyticDB, and selected RDBMS/Lindorm/StarRocks depending on module. **Metadata or datasource support does not imply all monitoring node types and rules are fully supported**: verify compatibility on the exact feature page.

## 12. Strong/Weak Rules Aligned with Quality Contracts

### 12.1. Strength Must Reflect Real Consequences

| Rule | Dataset | Suggested Strength | Action |
|---|---|---|---|
| Duplicate business order key = 0 | `dwd_orders` (one row/order) | Strong | Block publish |
| `order_id` NULL count = 0 | `dwd_orders` | Strong | Quarantine |
| DWD and DWS totals match | `dws_sales_daily` | Strong | Pause serving |
| Row count drops 20% vs yesterday | `ods_orders` | Weak | Alert and investigate seasonality |
| Missing all rows on system holiday | `dws_sales_daily` | Weak / not applicable | Check holiday calendar |
| Source row count below target watermark | `ods_orders` | Strong if mandated by contract | Alert/block |
| Data not ready before 07:00 | `finance.daily_revenue` | Strong when SLA applies | Hold dashboard / keep prior snapshot |
| Discount code NULL on non-discounted order | `dwd_orders` | Do not enforce null=0 | NULL is valid |

Thresholds are **illustrative**, not Alibaba Cloud defaults. **Strong blocking** requires high precision; if false positives are high, fix the rule or metric rather than blindly setting everything to pass-all.

### 12.2. What Happens When a Strong Rule Fails?

~~~mermaid
flowchart LR
    SOURCE["Source"] --> RAW["ODS raw"]
    RAW --> TRANS["ETL staging partition"]
    TRANS --> DQ["Data Quality validation"]
    DQ -->|Pass| PUB["Publish validated data"]
    DQ -->|Fail| HOLD["Hold partition / quarantine\nowner investigates"]
    PUB --> BI["Hologres / Quick BI"]
~~~

Publishing flows may require separate ETL steps and permissions; **DataWorks does not provide a single atomic transaction** spanning MaxCompute, Hologres, and dashboards. Unvalidated staging data may already exist, so never grant consumers SELECT access on staging.

When a failure occurs:

1. Verify the exact rule scope, partition, and business date.
2. Inspect failing rows with PII masked, plus source logs and watermarks.
3. Use lineage to isolate producer, upstream, and downstream impact.
4. Classify root cause: data defect, ETL code bug, lag, resource shortage, or rule error.
5. Fix at the source or ETL, then backfill/reprocess per runbook.
6. Rerun quality checks under the same data contract/version.
7. Promote after owner approval; notify dashboards/consumers.
8. Record the incident and prevention measures.

### 12.3. Freshness Must Be Measured at Multiple Checkpoints

A **D-1 report ready before 07:00 Asia/Ho_Chi_Minh** might require:

- 06:30: source CDC/landing has sufficient data up to the agreed cutoff.
- 06:40: DWD transformation completes.
- 06:50: quality gates pass.
- 06:55: DWS/Hologres serving refresh completes.
- 07:00: Quick BI queries and APIs serve the verified version.

**Partition existence** does not guarantee complete data. Measure **last source event time, ingestion lag, and data watermark**; when late events arrive past midnight, assign them per the business-date rule rather than arbitrarily altering metric semantics.

### 12.4. Anomaly Detection

Comparing solely against yesterday can trigger false alarms on holidays or flash sales. Compare against the same weekday, season, campaign, and channel. DataWorks **dynamic thresholds** belong to Enterprise capabilities in the 2026 feature matrix; on lower editions, use fixed thresholds or custom SQL as designed. Anomalies are not always dirty data and typically start as Weak rules.

## 13. Quality from Ingestion to Publication

| Layer | Rules to Apply | Owner |
|---|---|---|
| **ODS/ingest** | Schema drift, CDC lag, null keys, source-vs-ODS count | Ingestion team |
| **DWD/cleaned facts** | Unique grain, enums, currencies, referential integrity | Domain owner |
| **DWS/aggregates** | Cross-table reconciliation, totals, freshness | Finance analytics |
| **Hologres/BI serving** | Query readiness, dashboard metric parity, stale reads | BI owner |
| **Security** | No out-of-contract PII, correct masking/ACL/export | Security |

### 13.1. Grain Determines Uniqueness

In an event-oriented ODS table, there may be 3 rows for the same `order_id` (`CREATED`, `PAID`, `REFUNDED`). Enforcing `uniqueness(order_id)` on ODS is wrong. After deduplicating by **source transaction version/CDC ordering**, DWD can achieve **one row/order** and enforce uniqueness.

~~~mermaid
flowchart LR
    ODS["ODS status events\nmultiple rows/order"] --> REDUCE["Reduce by order/version"]
    REDUCE --> DWD["DWD one row/order"]
    DWD --> CHECK{"Unique order_id?\nValid amount/status?"}
    CHECK -->|Fail| HOLD["Hold/reconcile"]
    CHECK -->|Pass| DWS["DWS aggregates"]
    DWS --> REC{"Match finance contract?"}
    REC -->|Fail| HOLD
    REC -->|Pass| PUB["Approved serving"]
~~~

**`MAX(updated_at)`** is insufficient if two events share the same timestamp or client clocks skew; prefer event versions/sequences and guaranteed ordering when available.

### 13.2. A Clean Dataset Can Still Be Wrong

A calculation **`net_revenue = gross − refunds`** can have 0 NULLs and 0 duplicates yet still be wrong if **whether refunds count against the original order date or refund date** is unaligned. Data Quality enforces the formula; the **data steward/finance owner** must decide the right business semantics and metric version. Definition changes require updating lineage, contracts, tests, and user notifications.

## 14. Multi-Layer Access Control: From IAM to Dashboard

### 14.1. Enforcement Framework

~~~mermaid
flowchart TD
    U["RAM user / CloudSSO identity"] --> RAM["RAM cloud API permissions"]
    RAM --> DW["DataWorks Workspace RBAC"]
    DW --> META["Data Map metadata visibility"]
    DW --> APP["Security Center Approval"]
    APP --> ENG["MaxCompute/Hologres/OSS\nData ACL and policies"]
    ENG --> SERV["Views / DataService / Quick BI"]
    SERV --> EXP["Download / export / API access"]
    DSG["Data Security Guard"] -. "classification, mask, risk" .-> ENG
    DSG -. "audit and controls" .-> EXP
~~~

| Layer | Permissions to Decide | Common Mistake |
|---|---|---|
| RAM/CloudSSO | Console/API, `AssumeRole` | Granting full access just to view one dashboard |
| DataWorks tenant/workspace | Developer, Analyst, O&M, Deployer, Security Admin | Thinking Developer = SELECT on all data |
| Data Map | Metadata/project/table visibility, preview | Enabling sensitive preview for all workspace members |
| MaxCompute | Project `CreateInstance`, table `SELECT`, labels, rows | Granting `SELECT` while forgetting execution permission |
| Hologres | SQL database/schema/table/view `GRANT` | Assuming MaxCompute ACLs carry over automatically to Hologres |
| OSS/DLF | Bucket/prefix/access policy, DLF lake grants | Making a bucket public just to read CSVs |
| Quick BI | Workspace/dataset/report, row/column access | Sharing a dashboard company-wide |
| DataService API | API execution, tokens, throttling | Ignoring APIs as a data egress path |
| Export | MaxCompute Tunnel/BI download/object copy | Revoking SELECT while downloaded files still remain |

### 14.2. DataWorks Roles and Engine Permissions

DataWorks provides workspace roles such as **Project Owner, Workspace Administrator, Data Analyst, Developer, O&M Engineer, Deployer, Visitor, Security Administrator, and Data Governance Administrator**. Roles enable appropriate platform features, while **data permissions live on the engine/data source** with separate mappings.

- **Data Analyst** can use Data Analysis, but requires MaxCompute **`Select`** on tables plus query execution permission.
- **Developer** can edit dev workflows, without automatically having permission to deploy to production unless granted via an O&M/deploy path.
- **Workspace Administrator** carries broad powers and should be restricted to platform owners.
- **Security Administrator** operates Data Security Guard features within scope and does not need unrelated SQL operations on production data.

### 14.3. Metadata Visibility Does Not Protect Content

Data Map supports managing **module/project/table visibility**, selectable for tenant members, workspace members, or private. Per documentation, metadata may default broadly within a tenant. However, **hiding a table from search does not change engine `SELECT` permissions**. Enabling **Data Preview** for workspace members can expose data; evaluate PII and separate entitlements before enabling preview.

## 15. MaxCompute Permissions: ACL, LabelSecurity, and Download

### 15.1. Role-Based Access for Aggregate Tables

In a MaxCompute lab project, the admin creates a **`finance_reader`** role. Example commands:

~~~sql
-- Run only by MaxCompute project owner/admin in SANDBOX.
USE analytics_lab;

GRANT Describe, Select
  ON TABLE dws_sales_daily
  TO ROLE finance_reader;

-- Revoke permissions no longer needed:
REVOKE Describe, Select
  ON TABLE dws_sales_daily
  FROM ROLE finance_reader;
~~~

Do not assume assigning a role in DataWorks automatically executes `GRANT` in MaxCompute. To run queries, the principal must belong to the project and have **`CreateInstance`** on the execution project; object `Select`/`Describe` must match the exact project/schema. Never grant Admin to fix a SELECT error when individual permissions can be diagnosed.

### 15.2. LabelSecurity for Sensitive Data

MaxCompute supports **Label-based access control**, **disabled** by default, with sensitivity/access levels **0–9**:

- Column **`customer_phone`** can be assigned a high sensitivity level (for example, level 4).
- User/role **`finance_reader`** with access level 1 cannot read level-4 columns even with `SELECT`, unless explicitly authorized per policy.
- LabelSecurity works alongside **ACLs/roles**, rather than replacing `SELECT` permissions.

~~~sql
-- Project-wide command example, for sandbox illustration only.
-- Execution requires owner approval because it affects the entire project.
SET LabelSecurity=true;
~~~

After enabling, configure labels on tables/columns and users/roles using **`SET LABEL`** per documentation, then **run negative tests** querying sensitive columns. Do not enable it in production before reviewing **No-ReadUp, Trusted-User** rules and impacts on views and tools.

### 15.3. Download Is a Separate Permission When Control Is Enabled

~~~sql
-- Only by an authorized admin and when Download control is enabled.
USE analytics_lab;
GRANT Download ON TABLE dws_sales_daily TO ROLE finance_exporter;

-- Revoke when export privilege expires.
REVOKE Download ON TABLE dws_sales_daily FROM ROLE finance_exporter;
~~~

**Download control** applies to corresponding MaxCompute Tunnel paths; it does not automatically disable exports via applications, APIs, BI tools, or screenshots. For sensitive reports, govern all data egress paths and enforce watermarking/auditing per policy.

### 15.4. Cross-Project Sharing via Packages

MaxCompute supports **packages** to share objects across projects without copying raw data. Verify project/role permissions, package ACLs or LabelSecurity, consumer privileges, and lifecycle/region constraints. Avoid duplicating customer PII across multiple projects just to bypass access approval workflows.
## 16. Row-Level Access Control: Show Only Permitted Rows

### 16.1. When Are Row Filters Needed?

Table **`dwd_sales_by_store`** holds transactions from all branches. Staff in the Southern region may only view rows where **`sales_region='SOUTH'`**. Granting `SELECT` on the whole table exposes other regions. Possible solutions include:

1. **Row Access Policy** on the MaxCompute table filtering by role/user.
2. **Filtered SQL view** granting `SELECT` only on that view.
3. **Dataset row-level security** in Quick BI or a serving API restricting by user context.
4. **De-identified/aggregated tables** if consumers do not require row-level detail.

Choose based on scale and context. Engine-level policies enforce close to the data; BI filters improve dashboard experience but **do not replace engine ACLs** if users also have SQL access.

### 16.2. MaxCompute Row Access Policy

MaxCompute 2026 documentation provides the syntax **`CREATE ROW ACCESS POLICY ... ON ... TO ROLE ... FILTER USING ...`**. Illustrative example **for a non-transactional sandbox table**:

~~~sql
-- Administrative operation; execute only in controlled SANDBOX.
USE analytics_lab;

CREATE ROW ACCESS POLICY region_south_policy
  ON sales_by_region
  TO ROLE (south_analyst)
  FILTER USING (sales_region = 'SOUTH');
~~~

After creating the policy:

- Ensure role **`south_analyst`** already has `SELECT` on the table and the user belongs to that role.
- Query as **`south_analyst`**, verifying only `SOUTH` rows appear.
- Test that principals without a matching policy **cannot accidentally see data**.
- Test interactions with other policies on the table: multiple **PERMISSIVE/RESTRICTIVE** rules combine with OR/AND logic per documentation; a new rule can affect prior roles.
- Check cost impact: the engine may **scan more data than the rows returned** when applying filters.
- Read limitations carefully: Row Access Policy **does not apply to transactional tables, views, or materialized views** per documentation; certain external engines like Hologres **cannot directly access data protected by a MaxCompute row policy**.

**Warning:** when adding the first Row Access Policy, documentation notes that access behavior for other users changes as well; design proper default policies/allowlists and never apply directly to a shared production table. Only admins/table owners may modify policies.

### 16.3. View-Level Filters and Leakage Paths

Example SQL view showing only Southern region aggregates:

~~~sql
-- Conceptual SQL; adapt to the target engine.
CREATE VIEW finance_south_aggregate AS
SELECT business_date, sales_region, SUM(net_amount_vnd) AS net_amount_vnd
FROM sales_by_region
WHERE sales_region = 'SOUTH'
GROUP BY business_date, sales_region;
~~~

If the user still has **`SELECT` on the underlying base table**, a filtered view offers no protection. Revoke raw `SELECT`, grant only the view, and verify how the engine handles **security definer/invoker** semantics. For sensitive workloads, building **PII-free materialized aggregates** in a dedicated project/serving namespace is often easier to govern than complex row policies.

## 17. Data Security Guard: Discovery, Classification, Masking, and Audit

**Data Security Guard** in DataWorks supports **sensitive data discovery, data classification/grading, dynamic/static masking per supported features, risk detection, watermarking/tracing, and auditing**. It is a **complementary layer** to IAM and engine permissions, not a replacement for full access control.

### 17.1. Three Phases of the Workflow

~~~mermaid
flowchart LR
    INVENTORY["1. Preparation\ninventory, classify, grading"] --> DETECT["2. Protection\ndetect, mask, risk rules"]
    DETECT --> AUDIT["3. Audit/response\nlogs, traces, incident"]
    AUDIT --> UPDATE["Review classification\nupdate rules and owners"]
    UPDATE --> INVENTORY
~~~

1. **Preparation:** define data categories, sensitivity levels, and detection rules by schema/source.
2. **Active protection:** scan metadata/data with authorized permissions; discover sensitive columns, configure masking and policies, and alert on anomalous behavior.
3. **Post-event audit:** review data operations, query/export histories, risk events, and handle incidents.

### 17.2. E-Commerce Classification Examples

| Column | Suggested Internal Classification | Handling |
|---|---|---|
| Randomized `order_id` | Internal | Business-need access only; assess re-identification risk |
| `order_total_vnd` | Confidential financial | Aggregate when sharing broadly |
| `customer_phone` | Restricted PII | Mask; grant unmasked via short-lived approval |
| `email` / `street_address` | Restricted PII | Mask/tokenize or exclude from DWS |
| `payment_card_token` | Restricted/regulated | Do not decrypt or store PAN unless required |
| `product_category` | Public/Internal per contract | Readable by BI for intended purpose |
| Hashed `customer_id` | Pseudonymous, potentially still sensitive | Do not treat as public by default since hashes can be joined |

**Sensitivity levels are enterprise policy**, not a 1:1 automatic mapping to MaxCompute LabelSecurity levels 0–9. Maintain a mapping table between business classifications and engine labels.

### 17.3. Dynamic Masking vs. Static Masking

| Method | Meaning | Example |
|---|---|---|
| **Dynamic masking** | Masks values in **query/preview results** by user or supported module | `090******8` |
| **Static masking** | Transforms data and persists it into a new dataset | Replace phone with token before sharing |
| **Hashing** | One-way fingerprint when properly designed | HMAC customer ID with secret key |
| **Redaction** | Removes or obscures all or part of characters | `customer_phone = NULL` for analysts |
| **Format-preserving encryption** | Encryption preserving format per supported policy | Patterned sensitive values |
| **Rounding/interval** | Reduces numeric precision | Age 32 → bracket 30–39 |
| **Watermark** | Trace marker in exported files/data when supported | Tracing leak origin |

**Dynamic masking does not necessarily cover every path**: if a user has direct MaxCompute SQL access, Hologres queries, OSS object copies, or third-party connectors where DataWorks UI masking does not apply, they may still see raw values. Verify **at which layer masking executes**, which versions/editions support it, and whether any bypass exists.

Data Security Guard documentation notes that **certain engines (MaxCompute, EMR, Hologres) support only data detection and dynamic masking** within stated boundaries; do not assume static masking or risk controls behave uniformly across every source.

### 17.4. Steps to Enable a Phone-Masking Rule

1. Confirm DataWorks edition/role and **Data Security Guard** entitlement in the target region.
2. In **Data Security → Sensitive Data Management**, create category **Customer PII** or use an existing template.
3. Define detection rules for phone/email columns by data source and purpose.
4. Run discovery/scans on an **approved lab workspace/data source**, checking false positives and false negatives.
5. Assign classification/grading; obtain data owner approval.
6. Configure masking rules by supported principal, module, and data source.
7. Test with separate **allowed principal** and **denied/masked principal** accounts.
8. Test DataWorks preview, SQL engine queries, and dashboard/export paths within the protection scope.
9. Record security events, policy version, and time-bound exception procedures.
10. Schedule reviews whenever schemas or lineage change.

Never use **real PII data** to debug regexes in public notebooks or chats. Use representative synthetic samples, then validate with the data security team in a controlled environment.

### 17.5. Benefits and Limits of Watermarking and Auditing

Auditing can capture events such as **IP, user, timestamp, query/data operations, and lineage context** depending on the product. Watermarks help trace leaked data, but they **do not prevent copying** and can be stripped if a user reformats or re-aggregates data. Combine **least privilege, download controls, DLP/risk detection, usage agreements, and incident response**.

## 18. Access Request Workflow: Request → Review → Grant → Revoke

### 18.1. Prerequisites for Approval

Requesters must specify:

- **Who:** RAM principal/role, department, owner.
- **What:** table/view/column, environment, project, region, action (`SELECT`, `DOWNLOAD`, `API`).
- **Why:** business purpose and ticket/contract reference.
- **How much:** query pattern, time range, data volume, and consumption destination.
- **How long:** expiry date, maximum grant duration.
- **Security:** sensitivity level, PII masking, residency, and audit requirements.
- **Approval:** data owner, security reviewer if required, and implementer for grant/revoke.

Reject vague requests such as “grant FullAccess on the whole project for month-end reporting.”

### 18.2. Standard Flow

~~~mermaid
sequenceDiagram
    participant ANALYST as Analyst
    participant MAP as Data Map / Security Center
    participant OWNER as Data owner
    participant SEC as Security
    participant ENG as MaxCompute/Hologres admin
    participant AUD as Audit
    ANALYST->>MAP: Request SELECT aggregate for 30 days
    MAP->>OWNER: Ownership + business justification
    OWNER->>SEC: Escalate if sensitive
    SEC-->>OWNER: Approve with masking/expiry
    OWNER->>ENG: Authorized grant scope
    ENG->>ENG: Apply engine-level permissions
    ENG-->>ANALYST: Least-privilege access
    ENG->>AUD: Record request/grant/expiry
    Note over ENG,AUD: Scheduled access review and revoke
~~~

### 18.3. DataWorks Approval Center

Per 10/2026 documentation, **Security Center → Approval Center** provides **My Requests**, **To Be Processed**, and **Approved by Me** tabs. Approvers review the requester, project/table, and approval history, and can **Approve or Reject** with comments. Multi-table requests can be automatically split by **table owner**.

After approval, **verify the actual engine grant**: a `SELECT` scope must never turn into `UPDATE/DROP`, and `Download` must not be granted unless requested. Do not assume workflows enforce automatic expiration across all grant types; if an API/feature lacks auto-expiry, operate separate **automation or scheduled review/revocation**.

### 18.4. Offboarding and Revocation

1. When a user changes roles, inventory **RAM role memberships, DataWorks workspaces, MaxCompute roles/ACLs, Hologres roles, Quick BI datasets, API tokens, OSS policies, and downloads**.
2. Revoke access no longer covered by a valid contract, and test that access is denied.
3. Audit service accounts missing owners; rotate or revoke them per procedure.
4. Keep an audit record showing revocation timestamp and approver.
5. For previously exported data, handle per **retention/data disposal** policies at the destination; revoking SQL permissions does not delete files already downloaded.

## 19. Hologres, OSS/DLF, and Quick BI: Granting Permissions in the Right Place

### 19.1. Hologres Has Its Own Permission Model

Hologres is PostgreSQL-compatible across many SQL/role operations. When dashboards read from Hologres:

- Create a **serving schema/view** free of unnecessary PII.
- Grant **`USAGE` on schema + `SELECT` on view** to the BI service role.
- Never grant raw table access or run BI as a superuser.
- Use **Hologres data masking/column policies** when supported by the feature and version.
- Row-level filtering in MaxCompute does not automatically translate into the same policy in Hologres.
- Test access using the actual BI runtime identity, not an admin account.

PostgreSQL-style permission example, solely for environments where the schema and role already exist:

~~~sql
-- Hologres/PostgreSQL-compatible, SANDBOX ONLY.
GRANT USAGE ON SCHEMA reporting TO bi_reader;
GRANT SELECT ON reporting.finance_sales_public TO bi_reader;

-- When the role no longer needs access:
REVOKE SELECT ON reporting.finance_sales_public FROM bi_reader;
~~~

This is illustrative; execution requires a valid **object owner/grantor** and checks on inheritance/default privileges, group roles, and Hologres version. Never guess production raw table names or usernames.

### 19.2. DLF and OSS: Governing Lake Data

When analytics tables reside on **OSS** with metadata in **Data Lake Formation**:

- **Table/schema metadata** in DLF does not automatically grant permission to read **OSS object bytes**.
- Both **RAM OSS policies** and **DLF catalog/lake permissions** may apply depending on engine/design; inspect effective policies for Spark/EMR/Flink/Hologres connectors.
- Never store raw PII in public buckets or share non-expiring signed URLs.
- Object lifecycle/TTL must align with compliance, backup/replication, and data deletion contracts.
- Data Map only shows lineage for jobs/integrations supported by its parser; manual file copies between OSS prefixes may lack lineage.
- Auditing covers **`GetObject`/`PutObject`/`ListBucket`** and supported query/catalog APIs; avoid logging sensitive payload contents.

**Data lake security posture depends simultaneously on storage bytes and engine access.** Putting a filtered view in the catalog provides no protection if a principal can read the raw object path directly via the OSS API.

### 19.3. Quick BI Is a Consumption Path, Not the Source of Truth

For every dashboard, verify:

1. Who can open the **workspace/dashboard**?
2. Which **credential/service role** does the dataset use to query Hologres/MaxCompute?
3. Is **row/column-level access** enforced inside Quick BI or the dataset?
4. Can users **download raw data, export XLSX/CSV/PDF, or share public links**?
5. If caching/dataset refresh lags, do viewers see the **data-as-of timestamp**?
6. Does the dashboard’s net revenue definition match the Finance data contract?

**Never use Quick BI permissions in place of engine ACLs** when users also have SQL/OSS/API paths. Additionally, public links and embedded dashboards require separate reviews of authentication, token expiration, rate limits, and PII leakage.

### 19.4. DataService API

When exposing a metric through DataWorks DataService or an API:

- Publish only fields compliant with the contract (aggregates, no raw phone numbers).
- Use dedicated API identities/access keys, authentication, scopes, and quotas.
- Set query timeouts, max limits, and rate limiting.
- Monitor request logs, service owner, and response freshness.
- Do not assume registering an API’s metadata automatically governs access to the underlying data.
## 20. Incident Runbook: Abnormally Low Revenue on the Dashboard

**Scenario:** At 07:15, Finance notices that D-1 revenue on the dashboard dropped 42% compared to the same weekday last week. The DataWorks job shows **Succeeded**, and the source RDS database appears healthy.

### 20.1. Do Not Patch the Dashboard Before Locating Where Data Went Wrong

~~~mermaid
flowchart TD
    ALERT["07:15 BI revenue anomaly"] --> TRIAGE["Identify dataset / metric version\nbusiness date and freshness"]
    TRIAGE --> LIN["Data Map upstream lineage\nHologres ← DWS ← DWD ← ODS ← RDS"]
    LIN --> CHECK{"First layer with mismatch?"}
    CHECK -->|ODS| ING["Investigate CDC lag, partition\nsource schema and SQL sync"]
    CHECK -->|DWD| ETL["Investigate dedupe,\njoin and currency mapping"]
    CHECK -->|DWS| AGG["Investigate group by,\nrefund definitions"]
    CHECK -->|Hologres/BI| CACHE["Investigate serving refresh,\nfilter and dashboard cache"]
    ING --> REPAIR["Fix source task / backfill staging"]
    ETL --> REPAIR
    AGG --> REPAIR
    CACHE --> REPAIR
    REPAIR --> DQ["Rerun strong rules +\nsource reconciliation"]
    DQ --> DEC{"Approved to republish?"}
    DEC -->|No| HOLD["Keep last validated snapshot\nwarn consumers"]
    DEC -->|Yes| PUB["Controlled publish +\nrefresh Hologres/BI"]
    PUB --> POST["Incident report and\nupdate contract/rules"]
~~~

### 20.2. Step-by-Step Investigation

1. **Confirm the numbers:** identify dashboard name, business date, currency, filters, semantic metric version, and data timestamp.
2. **Trace lineage:** inspect `dws_sales_daily`, `dwd_orders`, refund sources, ODS sync tasks, and impacted downstream reports.
3. **Review Data Quality:** check whether rules executed, Strong/Weak statuses, and whether the monitor targeted the right partition.
4. **Compare source counts:** compare RDS orders vs. ODS counts by key/day; if CDC lags, inspect watermarks and network sources.
5. **Compare DWD counts:** check unique orders, invalid status/currency, dedup logic, missing joins, and late-arriving events.
6. **Compare DWS totals:** verify gross, refunds, tax, discount, timezone, and business definitions.
7. **Inspect Hologres:** check whether serving tables/views refreshed and whether roles/filters hide specific regions.
8. **Inspect Quick BI:** check caching, dataset sync, applied row filters, and viewer permissions.
9. **Decide action:** until correctness is confirmed, **hold** the new version and display “last verified as of ...”.
10. **Backfill/reconcile:** fix the root cause, rerun data and quality gates, publish per change approval, and smoke-test the dashboard.
11. **Write postmortem:** document impact, root cause, delay, time to recovery, any data exported during the bad window, and preventive actions.

### 20.3. Common Failure Modes

| Symptom | Distinguishing Clue | Remediation |
|---|---|---|
| Missing upstream lineage | Manual SQL/UDF/connector outside DataWorks | Supplement contract/manual lineage integration |
| Stale lineage | T+1 offline refresh or job metadata not yet updated | Verify latest task, wait/trigger metadata sync |
| Quality check passes yet data is wrong | Rule ran on wrong partition or threshold too loose | Fix scope, add negative tests, add business reconciliation |
| Strong rule fails yet dashboard updates | Publication does not depend on the quality gate | Fix DAG / serving publish workflow |
| DQ task never triggers | Virtual node, dry-run, or monitor not bound to producer | Check node type and association |
| Data Quality SQL times out | Overloaded resource group / network / engine compute | Optimize query, scale capacity, prune partitions |
| Data Map shows table yet `SELECT` fails | Metadata visibility differs from engine ACL | Request/verify data permissions |
| `SELECT` fails despite table `GRANT` | Missing `CreateInstance`, LabelSecurity, or role membership | Inspect effective privileges |
| Analyst sees wrong region data | Misconfigured row filter or BI dataset setting | Test with actual principal, fix policy |
| PII exposed in preview | Overly broad Data Map preview or masking bypassed on path | Restrict preview, review policy and incident |
| Exported dashboard file leaked | Broad export rights / public share link / broad role | Revoke path, audit, handle leaked file |
| MaxCompute bill spikes after adding rules | Multiple full-table scans, redundant rules | Partition filters, consolidate checks and cadence |
| DWS delayed despite healthy DWD | Hologres refresh / scheduler / stale cache | Check serving freshness and BI dataset |
| ODS missing a day | CDC lag, source credentials, vSwitch/network | Fix ingest, backfill, compare transaction watermark |

### 20.4. Data Error vs. Permission Filtering

An analyst seeing lower `SOUTH` revenue than a colleague may not indicate broken source data: **MaxCompute Row Policy, Hologres views, or Quick BI row filters** may be filtering out other regions by permission. Reports should explicitly display **user scope** (tenant, region, role), **as-of timestamp**, timezone, and metric definition to avoid mistaking permission filtering for a data anomaly.

## 21. Observability and Compliance Evidence

### 21.1. What Does a Governance Dashboard Need?

| Dimension | Metric | Owner |
|---|---|---|
| **Lineage coverage** | % critical assets with verified upstream/downstream | Metadata steward |
| **Owner coverage** | % tables with assigned owner and business description | Governance |
| **Quality coverage** | % critical outputs with active rules/monitors | Data QA |
| **Rule pass rate** | Strong fail count, false-positive count, reruns | Data owner |
| **Freshness** | P95 data delay, watermark vs SLO, late arrivals | Ingestion/BI |
| **Reconciliation** | DWD vs DWS totals, RDS vs ODS rows | Domain owner |
| **Security classification** | % sensitive fields identified/classified | Security |
| **Access approvals** | Open requests, expired grants, high-risk exceptions | Security/data owner |
| **Data egress** | Exports, Download grants, OSS `GET` spikes | Security |
| **Cost** | Quality rule instances, scan bytes, resource group CU | Platform/Finance |

Metrics may need to be aggregated from **DataWorks Quality Dashboard, Running Records, Data Map, Security Center/Approval Center, ActionTrail/SLS, MaxCompute billing**, and internal dashboards. Do not assume a single prebuilt “Governance Score” chart exists across all editions.

### 21.2. Setting SLOs for a Data Product

Example policy for **`finance.daily_revenue`**:

- **Freshness:** D-1 partition verified before 07:00 Vietnam time on at least 99% of days in a quarter (internal SLO).
- **Completeness:** 100% of required business order IDs present in the closed window; late-arrival backlog tracked.
- **Uniqueness:** 0 duplicate keys in DWD one-row-per-order.
- **Consistency:** source–target revenue variance within the Finance-approved tolerance.
- **Accessibility:** authorized `finance_reader` role can `SELECT` the validated view; unauthorized roles are denied.
- **Privacy:** no raw PII in DWS/Quick BI datasets; restricted columns cannot bypass masking via SQL/export.
- **Lineage:** all critical tables/columns have verified sources and owners.

**These are illustrative targets**, not an Alibaba Cloud SLA for your business report. Percentages like 99%, 100%, and tolerances must be confirmed by the data owner based on actual data characteristics.

### 21.3. Auditing and Privacy

Retain evidence: **who/what/when/why, approval records, effective `GRANT`/`REVOKE`, query/export events, masking policy versions, and access reviews**. Remember that audit logs themselves contain **sensitive metadata** (IPs, usernames, table names) and incur retention costs. Store only necessary details per security policy, and never dump raw customer records inside alert payloads.

During a data leak incident, determine:

1. Which user/role, object, and access path performed the read/export.
2. Whether it occurred via Data Map preview, MaxCompute Tunnel, Quick BI download, DataService, or OSS object copy.
3. Whether masking was enforced on that specific path.
4. Whether any file left controlled boundaries; execute data-loss response and legal retention procedures.
5. Whether downstream consumers along lineage hold copies of sensitive data.
6. Which permissions must be revoked and which workflows/configurations need fixing.

## 22. Cost Model: Governance Is Not Free

DataWorks is the **development/orchestration and governance layer**, while SQL executes on **MaxCompute/Hologres/EMR/AnalyticDB** and storage resides on those engines/OSS. Account for costs across both layers.

### 22.1. Billable Line Items

| Line Item | How Charged / Source | How to Control |
|---|---|---|
| **DataWorks software edition** | Basic/Standard/Professional/Enterprise per policy | Pick only needed features; do not buy Enterprise for the name alone |
| **Serverless resource groups** | CU-hours or subscription capacity | Cap task concurrency, configure sensible autoscale |
| **Scheduled instances** | Number of task instances per billing policy | Consolidate jobs, avoid redundant schedules |
| **Data Quality rule-check instances** | Number of triggered/completed rule runs above free quota | Consolidate scans, match cadence to data criticality |
| **MaxCompute SQL** | Bytes scanned / compute units / quotas depending on plan | Partition pruning, avoid full scans |
| **Hologres** | Compute/storage and serving workload | Materialized aggregates, efficient indexes |
| **OSS/DLF/EMR** | Storage, requests, jobs, and network | Lifecycle/retention, right storage tier |
| **Data Security Guard** | Edition/features and underlying resources | Scope classification/risk scans appropriately |
| **Alerts** | SMS/call/webhook per edition/quota | Avoid alert storms; use email where suitable |
| **Data transfer/egress** | Cross-region/public network or exports | Private VPC, minimize unnecessary copies |
| **Quick BI/API** | Product subscription / requests / exports per plan | Restrict sharing/exports and refreshes |
| **O&M/audit** | Engineering hours, log storage, compliance | RACI, automation, and retention limits |

DataWorks billing documentation from 10/2026 states that Data Quality is billed by **successful rule-check instances** exceeding free quotas, and quality-rule SQL running on MaxCompute incurs **separate engine charges**. Never assume Data Quality fees include underlying compute scans.

### 22.2. Reference Cost Formula

\[
C_{\mathrm{monthly}} =
C_{\mathrm{edition}} + C_{\mathrm{resource\ groups}} +
C_{\mathrm{schedule}} + C_{\mathrm{quality}} +
C_{\mathrm{compute}} + C_{\mathrm{storage}} +
C_{\mathrm{security/monitoring}} + C_{\mathrm{network}}
\]

This formula is a governance model, not a billing API. Apply real unit prices per region, edition, account, billing period, and discounts.

### 22.3. Estimating Quality Rule Execution Volume

Suppose an enterprise has **40 critical tables**, each with **5 rules**, checked **once per day** over 30 days:

\[
40 \times 5 \times 1 \times 30 = 6{,}000\ \text{rule-check executions/month}
\]

Changing the cadence to **24 times/day** yields **144,000 executions**. This is an **execution-count exercise**, not an exact invoice figure (actual billing depends on how DataWorks defines billable instances, free quotas, and run status), before adding SQL compute. On billion-row tables, 5 rules performing full scans can make the engine compute bill far larger than the DataWorks Quality fee.

### 22.4. Optimizing Cost Without Weakening Protection

- **Critical financial tables:** check completeness/uniqueness/reconciliation before publishing; never drop strong rules to cut fees.
- **Noncritical log tables:** use sampling or lower-frequency checks if permitted by contract.
- **Partition pruning:** always filter by date/region instead of scanning full history.
- **Rule composition:** combine multiple metrics into a single SQL pass where the rule engine/ownership allows, keeping per-check traceability.
- **Change-driven checks:** run certain checks only when schema/version changes.
- **Alert dedup:** group alerts by incident to prevent SMS/phone storms.
- **Metadata acquisition:** schedule crawls according to required freshness; avoid crawling unused sources.
- **Retention:** avoid repeatedly cloning raw PII into BI datasets; use shared approved views/aggregates.
- **Cost attribution:** tag workspaces/projects, owners, and downstream data products.

**Never cut costs by removing access controls, deleting required compliance audits, or letting analysts use admin accounts.** A single data breach can cost vastly more than saved compute.

### 22.5. Choosing a DataWorks Edition by Requirement

| Need | Edition to Evaluate | Condition |
|---|---|---|
| ETL and simple quality checks without lineage graph | Basic may suffice | Verify regional feature table |
| Data Map table/column lineage and impact | **Standard or higher** | 2026 feature matrix |
| Data albums and selected advanced permissions/classification | **Professional or higher** | Module/feature dependent |
| Dynamic quality thresholds, custom quality reports, Data Asset Governance | **Enterprise** | Software + separate resource/engine fees |
| Data Security Guard | **Standard or higher** to start | Specific features vary by edition and source |
| Connecting DLF/EMR/Hologres | By integration/region and metadata acquisition | Do not rely on edition name alone |

Before usage, select account/region, review current **DataWorks Features by Edition** and **Billing Overview**, and then purchase/enable modules inside an approved environment.
## 23. End-to-End Lab: Lineage, Quality, and Permissions on Synthetic Order Data

**Objective:** Build two MaxCompute lab datasets, create a workflow reading source data, measure and block dirty data before publication, inspect table/column lineage, and prove that an analyst can read aggregates while being denied raw PII. The lab does not require self-purchasing services; if permissions/quotas are lacking, complete it as a **paper design with SQL and expected results**.

### 23.1. Prerequisites, Permissions, and Budget

| Component | Requirement |
|---|---|
| Account | Approved Alibaba Cloud sandbox with owner, budget, and permissions |
| DataWorks | Dev/test workspace; **Standard or higher** if lineage inspection is required |
| Compute | Lab MaxCompute project, resource group, and network if needed |
| Dataset | **Synthetic order IDs and fake phone numbers only**; zero real PII |
| Quality | Data Quality Rule List/Monitor or Quality Monitoring Node provisioned |
| Security | **Non-admin** test analyst account, managed lab role |
| Privacy | If Data Security Guard is unavailable, complete the masking step on paper |
| Resource limit | Small tables only, bounded test schedules, avoid scanning production tables |
| Cleanup | Delete only assets created by the lab and only with owner approval |

**Never alter organization-wide project policies for a lab.** Actions such as enabling LabelSecurity, creating a Row Access Policy, editing metadata visibility, running `GRANT`/`REVOKE`, or exposing OSS endpoints affect security and must be executed **strictly inside the assigned project** with owner confirmation. Never use the root account.

### Part A — Define the Data Contract and Flow Diagram

Assume project **`analytics_lab`** contains table **`dw_lab_orders_010`** (staging), table **`dw_lab_paid_010`** (derived), and report **`lab_daily_paid`**. Data contract:

- Source grain: **one row / order** by assumption.
- Primary business key: **`order_id`**, must not be NULL/duplicate.
- Domain: `status` accepts only **`PAID`, `REFUNDED`, `CANCELLED`**.
- Amount: **`>= 0`** in assumed staging.
- Currency: **`VND`**.
- Customer phone: **restricted PII**, must never enter published aggregates.
- Quality acceptance: **0 missing keys, 0 duplicate non-null keys, 0 negative amounts, 0 invalid statuses**.
- Freshness: lab jobs run manually only when permitted; no production 07:00 SLA.

~~~mermaid
flowchart LR
    INPUT["MaxCompute dw_lab_orders_010\n5 rows intentionally dirty"] --> DQ["Data Quality checks"]
    DQ -->|Fail| HOLD["Do not publish"]
    INPUT --> FIX["Repair in approved lab workflow"]
    FIX --> CLEAN["dw_lab_paid_010\nvalidated derived dataset"]
    CLEAN --> MAP["Data Map lineage"]
    CLEAN --> GRANT["Role finance_reader\nSELECT only approved output"]
    GRANT --> TEST["Analyst positive / negative tests"]
~~~

**The diagram above is the lab target**, not an auto-generated Data Map graph: for Data Map to capture lineage, the transformation must run through a **DataWorks scheduling/job and supported parser**.

### Part B — Create the Staging Table Containing Intentionally Dirty Synthetic Data

In **MaxCompute SQL** within the assigned lab project, where the project owner has granted create-table/insert permissions:

~~~sql
-- Execute ONLY in analytics_lab SANDBOX, never in a prod project.
USE analytics_lab;

CREATE TABLE IF NOT EXISTS dw_lab_orders_010 (
  order_id STRING,
  order_status STRING,
  amount_vnd DECIMAL(18,2),
  currency STRING,
  customer_phone STRING
) LIFECYCLE 7;

-- INSERT only once while the table is empty.
INSERT INTO TABLE dw_lab_orders_010
  (order_id, order_status, amount_vnd, currency, customer_phone)
VALUES
  ('LAB-001','PAID',CAST(120000.00 AS DECIMAL(18,2)),'VND','0900000001'),
  ('LAB-002','PAID',CAST(250000.00 AS DECIMAL(18,2)),'VND','0900000002'),
  ('LAB-002','PAID',CAST(250000.00 AS DECIMAL(18,2)),'VND','0900000002'),
  (NULL,'PAID',CAST(-1.00 AS DECIMAL(18,2)),'VND','0900000004'),
  ('LAB-004','INVALID',CAST(99000.00 AS DECIMAL(18,2)),'VND','0900000005');
~~~

This data is **intentionally dirty** to test the rule set. MaxCompute tables generally **do not enforce `PRIMARY KEY` constraints like RDS**, so duplicate rows can still be stored. **`LIFECYCLE 7`** here is MaxCompute table lifecycle, not a 7-day backup guarantee.

If the table already holds data from a prior run, **do not `INSERT` again**, as that inflates row counts. Use a dedicated lab project/table or ask the owner to clean it per procedure; never run `TRUNCATE`/`DROP` on shared assets.

### Part C — Run Independent Validation SQL

~~~sql
USE analytics_lab;

SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS missing_order_id,
  COUNT(order_id) - COUNT(DISTINCT order_id) AS duplicate_non_null_keys,
  SUM(CASE WHEN amount_vnd < 0 THEN 1 ELSE 0 END) AS negative_amount,
  SUM(CASE
        WHEN order_status NOT IN ('PAID','REFUNDED','CANCELLED')
             OR order_status IS NULL THEN 1 ELSE 0 END) AS invalid_status
FROM dw_lab_orders_010;
~~~

Expected output **when inserted exactly once**:

| total_rows | missing_order_id | duplicate_non_null_keys | negative_amount | invalid_status |
|---:|---:|---:|---:|---:|
| **5** | **1** | **1** | **1** | **1** |

These checks demonstrate **one-row-per-order grain** and do not apply verbatim to **event-grain** pipelines where duplicate `order_id`s are valid. The expression **`COUNT(order_id) − COUNT(DISTINCT order_id)`** counts only **non-NULL** `order_id`s when measuring duplicates; NULL keys are checked separately to avoid double-counting.

### Part D — Create Data Quality Strong Rules

1. DataWorks → **Data Quality → Rule List**, select **`dw_lab_orders_010`**.
2. Create a Strong rule for **`missing_order_id = 0`**.
3. Create a Strong rule for **`duplicate_non_null_keys = 0`**.
4. Create a Strong rule for **`negative_amount = 0`**.
5. Create a Strong rule for **`invalid_status = 0`**.
6. Choose Monitor/data scope as **whole non-partitioned table** in the lab.
7. Bind the monitor to a DataWorks node generating the lab data (if authorized), or run a manual rule test using the supported method.
8. Execute the test, open **Running Records**, and verify **4 Strong checks failed** across 5 rows.
9. Verify downstream node blocking **only when Strong blocking is wired in the workflow**; if you only ran a manual rule test without a scheduler binding, do not claim downstream blocking occurred automatically.
10. Save screenshots/check outputs **without displaying phone numbers**.

If only an individual rule template is supported, use a **custom SQL/metric rule** supported by your DataWorks edition. Do not use a project admin user to run production jobs.

### Part E — Remediate Data with a Verified Transformation

In production, defective data must be fixed **at the source or ETL per the data contract**; in this lab, you can build a derived table containing only valid rows, deduplicating identical duplicate records:

~~~sql
-- Read synthetic data and write an isolated lab output; do not overwrite source.
USE analytics_lab;

CREATE TABLE IF NOT EXISTS dw_lab_paid_010 LIFECYCLE 7 AS
SELECT
  order_id,
  MAX(amount_vnd) AS amount_vnd,
  'VND' AS currency
FROM dw_lab_orders_010
WHERE order_id IS NOT NULL
  AND order_status = 'PAID'
  AND amount_vnd >= 0
  AND currency = 'VND'
GROUP BY order_id;

SELECT order_id, amount_vnd
FROM dw_lab_paid_010
ORDER BY order_id;
~~~

Expected result: **`LAB-001 = 120000`**, **`LAB-002 = 250000`**; invalid rows are excluded. **Never treat `MAX(amount_vnd)` as a valid production deduplication rule**: a valid order can have multiple line items, taxes, or discounts; this is strictly a lab shortcut for identical duplicate rows.

**Note:** running the transformation via a **scheduler-supported DataWorks SQL task** allows Data Map to capture lineage; running ad-hoc CTAS directly in the Console **does not guarantee** lineage. For the lab, place the sample SQL inside a supported scheduled node if lineage verification is required.

### Part F — Inspect Lineage and Impact Analysis

1. Verify DataWorks edition is **Standard+** and the MaxCompute project has metadata collected.
2. Run the transformation as an appropriate **DataWorks scheduled task**, not solely as ad-hoc SQL.
3. Wait for metadata/lineage refresh per documentation (offline lineage may be **T+1**).
4. In Data Map, open **`dw_lab_paid_010 → Lineage Information`**.
5. Verify upstream **`dw_lab_orders_010`**, plus column lineage for **`amount_vnd`** if supported by the parser.
6. Record any fields/edges not displayed and cross-check against source SQL.
7. Use **Impact Analysis** to see which derived tables would be affected if `amount_vnd` were dropped or changed in type.
8. Add documentation confirming **`customer_phone`** is excluded from the output.

If no graph appears even after the job finishes, note possible causes: **edition, source support, manual SQL, parser, or metadata refresh**. Never draw a fake graph and report “Data Map PASS.”

### Part G — Grant Least-Privilege Permissions

1. Create (or have the project owner create) role **`lab_finance_reader`** with **`Describe`/`Select`** strictly on **`dw_lab_paid_010`**, with no grant on the raw table.
2. Assign the role to the **lab analyst RAM user** using actual MaxCompute user/role syntax.
3. Under the analyst principal, run **`SELECT` on `dw_lab_paid_010`**: succeeds.
4. Attempt **`SELECT` on `dw_lab_orders_010`**: must be denied unless granted via another role.
5. Attempt **`Download`** of raw data via MaxCompute Tunnel if Download control is enabled: must be denied unless granted.
6. Verify the derived table **contains no `customer_phone`**.
7. If Data Security Guard is provisioned, configure classification/masking on the synthetic phone column and test both masked and unmasked principals within appropriate scope.
8. Save redacted permission audit/screenshots; then revoke the lab role and confirm access is gone.

**Important:** negative deny tests must use a real principal outside **Admin, `Super_Administrator`, or other `SELECT` roles**. When a user holds multiple roles, effective privileges accumulate; testing with an admin account never verifies least privilege.

### Part H — Reporting and Cleanup

Minimum results table:

| Check | Expected | Evidence |
|---|---|---|
| Dirty staging | 5 rows, 4 error types each with count=1 | SQL output |
| Strong rules | Exactly 4 rules fail | Data Quality Running Records |
| Downstream blocking | Fails when scheduler is wired | Task dependency / Quality result |
| Validated output | `LAB-001` and `LAB-002` | `SELECT` query |
| Table lineage | Raw→derived when scheduled job is parsed | Data Map graph or noted limitation |
| Column lineage | Source→target `amount_vnd` | Data Map / SQL mapping |
| Positive access | Analyst `SELECT` on derived succeeds | Query result |
| Negative access | Analyst `SELECT` on raw is denied | Permission error / audit |
| Phone privacy | Absent from derived/dashboard | Table schema / query |
| Cost | Rule runs + compute/query + resources | Billing estimate / usage |
| Cleanup | No test tables/jobs/roles retaining access | Owner checklist |

Cleanup: stop lab scheduled tasks/monitors, delete **only lab-owned assets** after approval, revoke lab roles/permissions, release any temporary dedicated resource group, and inspect OSS objects and logs/exports containing synthetic phone numbers. **Do not delete shared MaxCompute projects/workspaces, do not disable org-wide Data Security Guard, and do not modify LabelSecurity policies outside authorized scope.**

## 24. Four Real-World Application Scenarios

### 24.1. Company A — Changing Currency Precision in Financial Reports

**Context:** Data Engineering wants to change **`amount_vnd`** from `DECIMAL` whole units to `BIGINT` cents because an external system requires the new format.

**Lineage:** Data Map identifies potentially affected Hologres tables/fields, APIs, and Quick BI reports. **Quality:** validate unit conversion, rounding, sum reconciliation, schema/nulls/uniqueness. **Security:** avoid granting raw payment fields broadly to the reporting fix team. **Rollout:** expand–migrate–contract, dual columns, A/B metrics before removing the old column.

**Conclusion:** a single `ALTER` schema change can impact dozens of consumers; lineage + owner approval prevents breaking changes.

### 24.2. Company B — Delayed CDC Causes Missing Orders on Dashboard

**Context:** RDS continues receiving orders, but Data Integration lags 90 minutes due to network/throughput issues. MaxCompute DWD already has a partition and the DataWorks task succeeded.

**Lineage:** trace from Hologres DWS back to ODS sync to isolate ingestion lag. **Quality:** check source watermark/freshness rather than row count alone; Strong rules block publication and preserve yesterday’s verified snapshot. **Security:** Finance roles read published data only, never raw tables to manually fix numbers. **Runbook:** repair source sync, backfill, reconcile source counts/amounts, and rerun DQ.

### 24.3. Company C — Analysts Need Regional Data Only

**Context:** Southern-region analysts only need `SOUTH` regional reports, while the fact table contains all regions plus email/phone.

**Lineage:** verify which raw fields flow into the BI dataset, ensuring phone is excluded from aggregates. **Quality:** reconcile Southern revenue against the source. **Security:** grant `SELECT` on regional views by role, Row Access Policy, or Quick BI row filters, and restrict exports. **Audit:** record approved scope/expiry and run negative tests for other regions.

### 24.4. Company D — Cross-Department OSS Data Lake Sharing

**Context:** Multiple CSVs on OSS are registered in DLF, Spark processes them, Finance consumes dashboards, and Security inspects sensitive files.

**Lineage:** identify which jobs Data Map tracks; manual object copies can create blind spots. **Quality:** check schema drift, column types, file freshness, and duplicates. **Permissions:** coordinate **DLF table permissions, Spark/EMR identities, and OSS object policies**; never rely solely on Data Map metadata visibility. **Cost:** object requests/storage, compute scans, resource groups, and DQ runs.
## 25. Phased Governance Implementation Checklist

### 25.1. Phase 1 — Inventory and Data Ownership

1. Select **5–10 critical data products** across Finance, Customer, and Operations.
2. Identify **source of truth**, owner, steward, SLA, and consumers.
3. Collect metadata with **Data Map**, standardizing naming, descriptions, business glossary, and classification.
4. List **lineage blind spots**: ad-hoc SQL, Java ETL, SaaS dashboards, out-of-band OSS copies.
5. Define data contracts: grain, primary business key, event time, currency, version, schema change policy.
6. Verify **Standard+** edition and metadata collection for tables needing lineage.
7. Establish owner coverage and lineage coverage as governance metrics.

**Outcome:** owner-approved catalog, upstream/downstream maps with explicit gaps marked, and an impact list of consumers for schema changes.

### 25.2. Phase 2 — Pre-Publish Quality Gates

1. Each critical output has **3–7 genuinely relevant rules**; avoid redundant rules merely to inflate coverage.
2. Distinguish **event-grain vs. order-grain**; choose the right unique key and freshness watermark.
3. Use **Strong rules** for correctness-breaking errors and **Weak rules** for anomalies requiring investigation.
4. Bind Monitors to the proper **scheduling node/partition scope**.
5. Run an **intentionally dirty batch** in sandbox to prove downstream blocking works.
6. Run a valid batch to confirm zero false positives.
7. Configure alert owners, escalation, run records, retention, and versioning.
8. Ensure reruns/backfills follow a rollback-capable procedure.

**Outcome:** quality dashboard, owner-signed thresholds, evidence of dirty-data injection and downstream blocking.

### 25.3. Phase 3 — Least Privilege and PII Protection

1. Classify data by business sensitivity, mapping to **MaxCompute LabelSecurity** or source-specific controls.
2. Separate RAM, DataWorks workspace roles, and **engine permissions**.
3. Direct analysts to **approved aggregate views/datasets** instead of raw tables whenever possible.
4. Use Row Access Policy/LabelSecurity only where supported by engine/table type and compatibility-tested.
5. Use Data Security Guard to discover sensitive data, **mask on the actual query paths**, and audit activity.
6. Establish a **request–approve–grant–expire/revoke** workflow with periodic access reviews.
7. Test both **allow/deny** across `SELECT`, Download, API, OSS, and BI export.
8. Restrict Data Map preview and metadata visibility if they expose PII or sensitive metadata.

**Outcome:** role matrix, effective grants, negative permission tests, and time-bound owner-approved security exceptions.

### 25.4. Recurring Operations

| Suggested Cadence | Activity | Evidence |
|---|---|---|
| Every pipeline run | Quality gates, watermark, task/monitor logs | Strong/Weak status, job ID |
| Daily | Freshness, DWS reconciliation, missing partitions | Data health dashboard |
| Weekly | Lineage/metadata checks for new schemas | Updated catalog/graph |
| Monthly | Review new grants and download/export anomalies | Approval Center, ActionTrail/SLS |
| Quarterly | Access re-certification, DR tabletop, cost optimization | Review sign-offs and report |
| Before breaking change | Impact analysis, consumer approvals, contract tests | Change ticket, rollback target |

This is a **recommended operational cadence**, not a mandatory DataWorks schedule; regulated teams may require more frequent checks.

### 25.5. Production Acceptance Criteria

- Owner, data contract, and sensitivity classification are registered.
- Critical lineage is verified, or blind spots have documented controls.
- Strong quality rules block **publishing bad data**, not merely send alerts.
- Users access data strictly per business role; PII cannot leak via BI/API/export.
- Data freshness/SLO is validated over at least one representative cycle.
- Backfills/retries avoid double counting and reconcile properly.
- Quotas/costs for scheduler, DQ SQL scans, and storage are approved.
- Runbooks, incident owners, auditing, and access review schedules are active.

## 26. Self-Assessment Questions

1. How does data lineage differ from task dependency?
2. What different questions do technical lineage and business lineage answer?
3. Why does renaming a PII field not make it non-sensitive?
4. Does Data Map automatically capture lineage for all ad-hoc SQL?
5. How long can offline lineage take to refresh according to some documentation?
6. When do you need table lineage vs. field/column lineage?
7. How does impact analysis help when changing `amount_vnd` to `amount_cents`?
8. Why can you see metadata in Data Map while MaxCompute `SELECT` is still denied?
9. Does successful metadata collection prove complete end-to-end lineage?
10. ODS events can hold multiple rows for one `order_id`; is `uniqueness(order_id)` valid there?
11. Can `COUNT(*) − COUNT(DISTINCT order_id)` mistakenly count NULLs as duplicates?
12. What does `COUNT(order_id) − COUNT(DISTINCT order_id)` measure?
13. When should a rule be Strong vs. Weak?
14. How do Template, Monitoring Rule, and Monitor differ?
15. Why does a Strong failure not automatically roll back rows already written by ETL?
16. Does partition existence prove a dashboard meets its freshness SLO?
17. What conditions prevent a Quality Monitoring Node from triggering?
18. When a quality check fails due to timezone/partition mismatch, what should be fixed first?
19. Why does the DataWorks Developer role not grant `SELECT` on all tables automatically?
20. How does MaxCompute `CreateInstance` permission relate to `SELECT`?
21. Can MaxCompute LabelSecurity block columns even when a user has table `SELECT`?
22. Why must enabling LabelSecurity be tested in a sandbox first?
23. Can MaxCompute Row Access Policy be applied to transactional tables or views?
24. How do `PERMISSIVE`/`RESTRICTIVE` policies interact across multiple roles?
25. Why is granting `SELECT` on a `SOUTH`-region view insufficient if the user still has `SELECT` on the raw table?
26. Is `Download` permission identical to `SELECT`?
27. Does revoking `SELECT` delete files a user previously downloaded?
28. How does dynamic masking differ from static masking?
29. Why might masking in DataWorks Preview fail to mask queries from external tools?
30. What details are required in an access request for `customer_phone`?
31. What capabilities does Data Security Guard support?
32. Can Data Map metadata visibility replace MaxCompute ACLs?
33. Why inspect Quick BI dataset freshness, cache, and row filters when a report looks wrong?
34. At which layers can DataWorks Data Quality incur charges?
35. Should Strong rules be turned off to save query costs?
36. A pipeline Succeeded yet a business metric is wrong: where do you start?
37. If manual ETL is absent from lineage, does that mean it has no upstream sources?
38. Why do late arrivals require watermarks and reconciliation?
39. When a data owner changes, why must access and export permissions be reviewed?
40. What lab exercise demonstrates quality blocking, lineage, and engine-level deny together?

**Answer hints:** (1–3) Data flows differ from scheduler dependencies, fields retain origin/sensitivity; (4–6) Data Map has manual SQL limits and T+1 offline refresh on some sources; (7–9) trace downstream impact, metadata visibility differs from data `SELECT`; (10–12) grain governs uniqueness, `COUNT(order_id)` excludes NULLs; (13–16) Strong blocks critical dirty data, Weak alerts, monitors bind to producer/partition without auto-rollback; (17–20) resource groups, node types, SQL scope, engine permissions; (21–24) LabelSecurity and Row Policy table-type limits and role policy logic; (25–29) raw `SELECT`/export paths can bypass views/masking, revoking does not delete local copies; (30–35) business justification, approval, scope, audit; DQ compute bills separately; (36–40) trace lineage, quality, serving, permissions, backfill, and lab negative tests.
## 27. Official Alibaba Cloud Documentation

The sources below were cross-checked to author this lesson, focusing on documentation updated in **2026**. Before production rollout, re-verify **region, workspace edition, entitlements, API/SQL version, engine permissions, and pricing**, as features and billing can change.

### 27.1. DataWorks: Catalog, Metadata, and Lineage

- [Data Map Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-map/) — metadata acquisition, catalog, table/column lineage, impact.
- [Data Lineage Analysis](https://www.alibabacloud.com/help/en/dataworks/user-guide/view-lineages) — viewing lineage of tables/APIs, manual SQL/EMR/DLF limits, and update latency.
- [View MaxCompute Tables in Data Map](https://www.alibabacloud.com/help/en/dataworks/user-guide/maxcompute-table-data) — table lineage, field lineage, and impact analysis.
- [Data Map Permission Management](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-permission-management-in-data-map) — metadata access by module/project/table.
- [DataWorks Key Concepts](https://www.alibabacloud.com/help/en/dataworks/user-guide/terms) — metadata, lineage, Data Quality, and Data Security Guard.
- [Cloud Products Integrated with DataWorks](https://www.alibabacloud.com/help/en/dataworks/user-guide/services-that-work-with-dataworks) — MaxCompute, EMR, Hologres, RDBMS, and DLF.

### 27.2. DataWorks: Quality and Data Governance

- [Data Quality Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality/) — templates, rules, monitors, Strong/Weak, and blocking.
- [Data Quality New Version](https://www.alibabacloud.com/help/en/dataworks/user-guide/new-data-quality) — trigger conditions, supported engines, Data Quality instance fees.
- [Quality Monitoring Node](https://www.alibabacloud.com/help/en/dataworks/user-guide/quality-monitoring) — one table per node, partition filters, and serverless resource groups.
- [Configure Monitoring Rules by Table](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-monitoring-rules-by-table) — rules, metadata prerequisites, thresholds, and associations.
- [Data Quality Rule Configuration](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitoring-rules) — built-in/custom templates and batch configuration.
- [Data Asset Governance](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-asset-governance/) — asset quality, governance plans, health scores, edition limits.

### 27.3. DataWorks: Security, Roles, and Approvals

- [Data Security Guard Overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-security-guard/) — classification, masking, risk monitoring, auditing.
- [Get Started with Data Security Guard](https://www.alibabacloud.com/help/en/dataworks/user-guide/getting-started-with-data-security-guard) — sensitive data detection, grading, masking rules.
- [DataWorks Workspace Default Roles](https://www.alibabacloud.com/help/en/dataworks/user-guide/permissions-of-built-in-workspace-level-roles) — Analyst, Developer, O&M, Security Administrator.
- [Manage Workspace Permission](https://www.alibabacloud.com/help/en/dataworks/user-guide/manage-permissions-on-workspace-level-services) — role membership and scope.
- [Approval Center](https://www.alibabacloud.com/help/en/dataworks/approval-center) — My Requests, Pending Approval, and approval history.

### 27.4. MaxCompute: Data-Plane Permissions

- [MaxCompute Permissions](https://www.alibabacloud.com/help/en/maxcompute/user-guide/maxcompute-permissions) — action/object permissions and `CreateInstance` requirements.
- [Authorization Overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permissions) — ACLs, policies, roles, label control, and packages.
- [GRANT Statement](https://www.alibabacloud.com/help/en/maxcompute/grant) — table/column-level permissions.
- [Permission-Related Command Set](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permission-related-command-set) — `GRANT`/`REVOKE` role, `Download`, and `Label`.
- [Label-Based Access Control](https://www.alibabacloud.com/help/en/maxcompute/user-guide/label-based-access-control) — sensitivity/access levels 0–9.
- [SET LABEL](https://www.alibabacloud.com/help/en/maxcompute/all-statements-set-label) — labels on tables, columns, users, and roles.
- [Row-Level Access Control](https://www.alibabacloud.com/help/en/maxcompute/user-guide/row-level-access-control) — Row Access Policy syntax, `PERMISSIVE`/`RESTRICTIVE`, external engine limits.
- [Cross-Project Package Access](https://www.alibabacloud.com/help/en/maxcompute/user-guide/access-control-for-packages) — sharing data objects across projects.
- [MaxCompute CREATE TABLE](https://www.alibabacloud.com/help/en/maxcompute/create-table) — table schema/lifecycle.
- [MaxCompute VALUES](https://www.alibabacloud.com/help/en/maxcompute/values) — generating sample lab data via `INSERT INTO VALUES`.
- [Hologres Data Masking](https://www.alibabacloud.com/help/en/hologres/security-and-compliance/data-masking) — column/user masking at the serving engine.

### 27.5. DataWorks Editions and Pricing

- [Features by DataWorks Edition](https://www.alibabacloud.com/help/en/dataworks/user-guide/differences-among-dataworks-editions) — Basic/Standard/Professional/Enterprise and limits.
- [DataWorks Billing Overview](https://www.alibabacloud.com/help/en/dataworks/billing-overview) — software, resource groups, scheduled instances, Quality, and underlying engines.
- [DataWorks Core Billing Scenarios](https://www.alibabacloud.com/help/en/dataworks/charge-scenario-and-cost-description) — billing tiers for Data Integration, Data Studio, and Data Quality.
- [DataWorks Purchase Guide](https://www.alibabacloud.com/help/en/dataworks/purchase-guide) — choosing edition, resource group, and billing methods.

**Conclusion:** a trustworthy data platform must simultaneously **trace data from source to consumer (lineage)**, **verify outputs meet contract before release (quality)**, and **restrict access to authorized principals within approved purposes and limits (permissions)**. Alibaba Cloud DataWorks supports all three pillars, yet business-metric correctness, enforcement on MaxCompute/Hologres/OSS, handling of blind spots, and operational discipline still depend on clear ownership, testing, and proactive monitoring.
