# Compute at Source: Reducing Data Movement and Limiting Processing Scope

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **compute at source** (*data-local processing*) in **processing minimization**, distinguishing it from merely storing data at the source or encrypting data in transit.
2. Identify **source data**, **trusted processing boundaries**, **purposes**, **recipients**, and **minimal outputs** to decide which computations should run close to where data is protected.
3. Design **record filtering, column selection, transformation, aggregation, condition checking, and granularity reduction** at the source before data crosses APIs, events, ETL, or external systems.
4. Evaluate benefits and limitations of **query pushdown, edge/on-device processing, federated queries/analytics, secure aggregation**, and in-place processing techniques.
5. Combine compute-at-source with **data classification, labeling, purpose limitation, least privilege, masking, retention, deletion, and copy controls**.
6. Recognize residual risks remaining after source-side processing: **re-identification from outputs, small groups, repeated queries, SQL logs, intermediate files, caches, model outputs**, and caller permissions.
7. Write contracts, SQL, pseudocode, Spring Boot examples, security tests, and checklists proving **raw data is not moved outside the boundary unnecessarily**.

> **Principle:** If a recipient only needs a **result**, examine whether that result can be computed **inside the boundary holding the source data** and only a **minimal representation** exported. **Compute at source does not mean absolute safety**: purpose, permissions, output granularity, and copy lifecycles must still be controlled.

This lesson belongs to the **Processing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides classification and data minimization policy design from inventory and sensitivity labels to purposes, sharing boundaries, masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

## 1. What Is Compute at Source?

**Compute at source** is a processing pattern in which data is **filtered, checked, transformed, or aggregated where it is stored or inside an authorized near-source boundary**, before sending only the required result to other systems.

Example: the reporting department needs **order counts by product group and week**.

**Approach moving excessive unneeded data:**

1. ETL reads the entire `orders` table.
2. Transfers order ID, address, email, notes, and transaction info to the analytics warehouse.
3. The warehouse then groups by week and product group.
4. The final dashboard displays only counts.

**Approach reducing processing and sharing:**

1. The analytics workload is authorized to run an approved aggregation inside the source data boundary.
2. The query reads only attributes needed to compute **product group, week, and count**.
3. The recipient receives only the **aggregated table reviewed for identifiability and purpose**.
4. Emails, addresses, and notes never leave the source store because this report does not need them.

The difference is not merely CPU location; what matters is **which data is actually read, transformed, sent, logged, stored, and accessed**.

### 1.1. What Is the "Source"?

The source can be:

- The operational database where data is recorded.
- A data lake holding a protected raw repository.
- A dedicated service managing a specific class of information.
- A user device, sensor, or edge gateway.
- A repository of an organization/unit not permitted to export raw records.
- An isolated environment executing controlled queries or computations.

**The source is not necessarily the first server that collected the data.** The deciding boundary is typically **where appropriate permissions, data, and protections already reside**. Moving data from a production database to a "nearby" cluster opened to dozens of people or keeping unbounded copies does not genuinely reduce risk.

### 1.2. Defining the Processing Boundary

A **trust boundary** defines the perimeter within which access controls, services, workload identities, key management, logging, retention, and usage policies are governed.

Ask:

- Which system holds the raw data?
- Who has access inside the boundary?
- Under which identity does the compute component run?
- Are intermediate tables, temporary files, or caches written?
- Which system receives the result, and for what purpose?
- Are there other egress paths (backups, logs, exceptions, traces, events, query history)?

Do not describe processing as "computed at source" if raw data is actually copied into an ungoverned compute zone.

## 2. Where Does Compute-at-Source Sit Within Data Minimization?

Three distinct decision groups must coordinate:

| Stage | Question | Example |
|---|---|---|
| **Collection minimization** | Must this raw field be collected at all? | Do not collect continuous GPS history when only finding nearby stores |
| **Processing minimization** | Must all raw fields be transferred and processed elsewhere? | Compute zone where addresses live; send only zone codes when suitable |
| **Storage minimization** | How long are outputs, sources, and temps kept? | Do not store raw requests or unneeded staging tables |

In addition:

- **Classification/labeling** defines categories, sensitivity, and required handling rules.
- **Access minimization** restricts principals, fields, records, and operations.
- **Purpose limitation** binds results to authorized tasks.
- **Masking/redaction** adjusts representations delivered.
- **Deletion/retention** handles end-of-lifecycle for both raw and derived data.

### 2.1. A Source-Side Computation Is Not Automatically Minimization

If a report needs only a count, yet a source-side service reads full customer profiles, writes a temporary CSV file, and deletes the file after aggregating, raw data was still **processed and exposed to extra surface** unnecessarily.

Prefer:

- **Column projection** instead of selecting all columns.
- **Row filtering** instead of scanning full customer histories when only a specific scope applies.
- **Aggregation/derivation** aligned with purpose.
- **Output allowlists** so only approved attributes leave.
- **No raw debug output** in logs or exceptions.

### 2.2. Comparing "Move Data" vs. "Move Computation"

| Criterion | Transfer raw data to recipient | Compute at source, send result |
|---|---|---|
| Data over network | Can include many fields/records | Can include only approved results |
| Raw copies | Usually grows with warehouses/staging | Avoided in receiving systems |
| Access control | Must govern raw data in many places | Centralizes raw inside authorized boundary |
| Retention | Multiple stores need cleanup | Raw stays in one source; outputs follow separate rules |
| Performance | Flexible for ad-hoc analysis yet heavy transfer | Cuts transfer; can add load on source |
| Capabilities | Recipients analyze freely | Requires designing approved computations/contracts |
| Privacy risk | Broad data surface | Can still leak via results or queries |
| Auditability | Hard to track how every copy used raw | Can audit computations and results at egress |

No single option fits every case. The goal is **reducing data moved and processed outside necessary scope**, while meeting quality, latency, and reliability needs.

## 3. Purpose-Driven Decision Model: Input → Operation → Output

Before implementing, specify:

~~~text
Purpose:       Business outcome required
Raw inputs:    Fields genuinely needed for computation
Operation:     Filter / join / derive / compare / aggregate
Execution:     Source boundary and authorized workload
Output:        Minimal representation the recipient needs
Recipients:    Authorized principals/systems
Retention:     How long inputs, intermediates, and outputs stay
Evidence:      How non-propagation of raw data is verified
~~~

### 3.1. Example: Order Report

| Attribute | Decision |
|---|---|
| Purpose | `OPERATIONS_REPORTING` |
| Outcome | Completed order counts by product group and week |
| Raw inputs | `product_group`, `completed_at`, status if needed |
| Exclude from read/egress | `customer_email`, `shipping_address`, `support_note` |
| Operation | Filter valid orders, group by product and week, `COUNT` |
| Execution | View/job inside approved source data boundary |
| Output | `product_group`, `report_week`, `order_count` |
| Recipient | Approved reporting workload |
| Retention | Dedicated policy for aggregated dataset |
| Risk review | Small groups, combinability with other data |

If the outcome truly uses only **totals**, do not emit **individual `order_id` rows** "just to double-check" by default.

### 3.2. Example: Age Eligibility Verification

A system may need to know whether a user **meets an age threshold** for a feature. Where verification conditions permit, a dedicated component can return:

~~~json
{
  "eligibility_reference": "DEMO_VERIFICATION_01",
  "eligible": true
}
~~~

instead of sending birth dates or ID document images to every service.

However, the verification service itself must still evaluate **collected data, result reliability, fraud potential, applicable obligations, and retention**. Do not claim every system can replace source documents with a single boolean.

### 3.3. Purpose Cannot Be Established by Client Self-Assertion

A client sending `purpose=ANALYTICS` does not make querying personal data valid. Purpose must bind to an **approved workflow and policy**, authenticated actor, and authorized computation.

## 4. Dimensions Minimized When Processing at Source

Do not measure only bytes crossing the wire.

| Dimension | How to reduce | Example |
|---|---|---|
| **Field count** | Select needed columns | Do not load `customer_email` to count orders |
| **Record count** | Filter by scope/time | Include only orders in the reporting window |
| **Granularity** | Derive/aggregate | Use delivery zone instead of street address |
| **Processing duration** | Compute just-in-time; release state | Do not keep temp tables all year |
| **Recipient count** | Send only to required recipients | BI receives aggregates, not raw |
| **Copy count** | Avoid staging/raw exports | Do not dump tables into object storage |
| **Access rights** | Field/row scope, service identity | Reporting role cannot `SELECT` raw contacts |
| **Retention window** | TTL/purge by purpose | Delete temporary results per policy |
| **Linkability** | Omit stable IDs when unneeded | Do not attach `order_id` to aggregates |
| **Inference potential** | Review small groups and repeated queries | Withhold single-person group counts |

These dimensions can conflict. Raising aggregation reduces detail, yet filtering on a rare group still reveals individual behavior. Inspect **content, context, and combinability**, not merely data structure.

## 5. Reference Flow: Compute Inside the Source Boundary

~~~mermaid
flowchart LR
    A["App/BI requests result"] --> B["Auth API + Purpose Policy"]
    B --> C["Check operation, scope, labels, recipient"]
    C --> D["Workload processes inside source boundary"]
    D --> E[("Source data: raw classified fields")]
    E --> F["Filter + projection + derivation"]
    F --> G["Disclosure/aggregation review"]
    G --> H["Approved minimal output"]
    H --> I["Recipient / reporting view"]
    D --> J["Safe audit metadata"]
    E --> K[("Source-policy backup")]
    H --> L["Output retention / deletion"]
~~~

**Crucial point:** raw data must never flow straight from E to I simply because the recipient has network access. Steps F and G must execute under approved identities and permissions.

### 5.1. Computation Data Contract

A computation can be specified as:

- **Input assets and field allowlist**.
- **Allowed operations**: `COUNT`, `SUM`, `VALIDATE`, `DERIVE_ZONE`, etc.
- **Record scope**: tenant, time, authorized transactions.
- **Output schema and classification**.
- **Maximum precision / allowed groupings** if required.
- **Recipients and export policy**.
- **Logging/retention rules**.
- **Version and approval references**.

**Approving a SQL job** does not permit that job to run arbitrary new queries when schemas evolve.

### 5.2. Where Do Control Points Sit?

They can reside at:

- Database views, stored procedures, or materialized aggregates.
- Query services within the same boundary.
- Data access layers enforcing projections and authorization.
- Edge gateways or on-device applications.
- Federated query gateways.
- Isolated compute sandboxes scoped per task.
- Policy enforcement at API/export boundaries.

You do not necessarily need a separate specialized platform just to practice compute-at-source.

## 6. Query Pushdown: Filter and Aggregate Directly in the Database

**Predicate pushdown** pushes filter conditions down to the read layer; **projection pushdown** requests only needed columns; **aggregation pushdown** moves grouping/aggregation to where data is stored.

### 6.1. Anti-Pattern: Load All Rows Then Filter

~~~sql
-- Risky example: result includes unneeded fields.
SELECT *
FROM orders;
~~~

If the app loads all rows into memory before filtering by period, extensive data traverses the network, ORM, logs, and heap unnecessarily.

### 6.2. Filter, Select Columns, and Aggregate at Source

~~~sql
-- Illustrative PostgreSQL-like syntax. Permissions and policies must be configured separately.
SELECT
    product_group,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count
FROM orders
WHERE order_status = 'COMPLETED'
  AND completed_at >= :start_time
  AND completed_at < :end_time
GROUP BY
    product_group,
    DATE_TRUNC('week', completed_at);
~~~

This query returns only **group, week, and count** instead of all fields. Still, the database engine accesses attributes needed for the computation; service account privileges and source access paths must still be controlled.

### 6.3. Selecting Exact Columns Also Applies to Single Records

When an API needs order status:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE order_id = :order_id
  AND customer_id = :authenticated_customer_id;
~~~

Compare with:

~~~sql
SELECT *
FROM orders
WHERE order_id = :order_id;
~~~

The first both trims fields and scopes the record to the authenticated subject. However, **`authenticated_customer_id` must come from a trusted security context**, never taken raw from client parameters as authority.

### 6.4. Query Pushdown Does Not Automatically Control Disclosure

A partner might request:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_email = :specific_email;
~~~

Even though it returns a single number, **0/1** discloses whether a person transacted. Therefore, **approve query forms, groupings, filters, request volume, and recipients**, not merely where SQL executes.

### 6.5. Technical Metrics vs. Privacy Metrics

- Low **bytes scanned** can help performance, yet does not prove sensitive fields were unread.
- Low **bytes transferred** cuts raw transit, yet a tiny result can remain highly sensitive.
- Short **query duration** does not prove a query matches its purpose.
- **Selecting only aggregates** does not automatically imply anonymity.

Evaluating **output** permissions and risks is an independent step.

## 7. Designing Source-Side Aggregation Without Leaking Small Groups

### 7.1. Single-Person Group Scenario

A report of "orders by zone code/week" may yield:

| Zone | Week | Order count |
|---|---|---:|
| ZONE_A | W1 | 318 |
| ZONE_B | W1 | 2 |
| ZONE_C | W1 | 1 |

**ZONE_C/W1** can correspond to a single individual or transaction identifiable via external context. Raw addresses never left the boundary, yet the output still risks disclosure.

### 7.2. Controls to Consider

- Use broader zones or longer periods when outcomes still work.
- Set a **minimum cohort size** criterion evaluated for the purpose.
- Suppress overly small groups or merge appropriate groups.
- Restrict arbitrary drill-downs/filters.
- Disallow overlapping queries that make differencing easy.
- Control query volume/frequency and query permissions.
- Consider statistical privacy methods such as **differential privacy** where fitting.

**A single k threshold does not guarantee non-re-identification.** When k is small, data is rare, or repeated/differencing queries are possible, information can still be deduced. Evaluate thresholds and methods against the real problem.

### 7.3. Basic Suppression Query Example

~~~sql
-- SQL pseudocode: threshold is an approved policy parameter.
SELECT
    delivery_zone,
    reporting_week,
    CASE
      WHEN COUNT(*) >= :approved_min_group_size
      THEN COUNT(*)
      ELSE NULL
    END AS disclosed_order_count
FROM approved_order_reporting_source
WHERE reporting_week >= :from_week
  AND reporting_week < :to_week
GROUP BY delivery_zone, reporting_week;
~~~

`NULL` or `suppressed` labels must be handled consistently; returning the **full list of suppressed groups** can itself leak information. Moreover, fixed filters/groupings and complementary queries still need control.

### 7.4. Not Just COUNT

`SUM`, `AVG`, `MIN`, `MAX`, or ratios can expose values of a small group. For example, a single-order group with total revenue reveals that order's exact value. Review **every aggregation function and output field**, not just counts.

## 8. Computing Inside the Data-Owning Service: Result-Only APIs

A microservice owning data can expose **task-specific APIs** rather than full-entity download APIs.

### 8.1. Raw API Anti-Pattern

~~~text
GET /customers/{id}/full-profile
-> returns name, address, phone, date of birth,
   order history, and support notes
~~~

If a caller only needs to know **whether the customer has an active delivery**, this API provides grossly excessive data.

### 8.2. Result-Oriented API

~~~text
GET /customers/{id}/delivery-eligibility
-> returns status for approved purpose,
   per workload permissions and customer scope
~~~

Hypothetical response:

~~~json
{
  "customer_reference": "DEMO_CUSTOMER",
  "has_active_delivery": true
}
~~~

**A boolean can still be sensitive** if the caller lacks authority to know someone's delivery state. The endpoint still needs authorization, purpose checks, rate limits, and protections against out-of-scope enumeration.

### 8.3. Never Build a "Query Anything" Endpoint

A service accepting arbitrary SQL or expressions from callers to run "at source" becomes a **data extraction gateway**. Prefer an **approved operation catalog**, parameter validation, rate limits, and forbid callers from widening projections beyond purpose.

### 8.4. Compute Using Only Needed Fields Internally

To check delivery eligibility, a service may need only status and assignment data; avoid loading **`customer_email`, `shipping_address`, or `payment_reference`** if they do not enter the decision.

Minimization happens **inside the service too**, not just in the response.

## 9. Spring Boot: DTOs/Projections Instead of Exporting Entities

Java/Spring Boot examples illustrating endpoints returning aggregates instead of detailed records. This is reference architecture, **not a standalone runnable project or verified production code**.

### 9.1. Defining Result DTOs

~~~java
record OrderCountByProduct(
    String productGroup,
    long orderCount
) {}

record OrderReportResponse(
    String reportPeriod,
    java.util.List<OrderCountByProduct> items
) {}
~~~

DTOs omit `customerEmail`, `shippingAddress`, `paymentReference`, and `supportNote`.

### 9.2. Repository Projection

~~~java
// Spring Data JPA-style projection example illustrating the concept.
interface ProductCountView {
    String getProductGroup();
    Long getOrderCount();
}

interface OrderReportingRepository {
    // In real implementations, use @Query or repository adapters
    // with verified reporting period params and workload permissions.
    java.util.List<ProductCountView> countByProductForPeriod(
        java.time.Instant from,
        java.time.Instant to
    );
}
~~~

Key idea: **the database returns a result projection**, rather than making the app serialize full `OrderEntity` objects to count them manually.

### 9.3. Service Restricting Purpose and Operation

~~~java
// Java/Spring-style pseudocode: dependent components omitted.
public OrderReportResponse getProductCounts(
        AuthenticatedWorkload actor,
        java.time.Instant from,
        java.time.Instant to) {

    if (!actor.isApprovedReportingWorkload()) {
        throw new AccessDeniedException("Not authorized");
    }

    if (!purposePolicy.permits(
            actor, "OPERATIONS_REPORTING",
            "READ_PRODUCT_COUNTS", from, to)) {
        throw new AccessDeniedException("Not authorized");
    }

    validateAllowedPeriod(from, to);

    var counts = reportingRepository.countByProductForPeriod(from, to);

    var safeResults = disclosurePolicy.applyApprovedRules(counts);

    return new OrderReportResponse(
        reportingPeriodLabel(from, to),
        safeResults
    );
}
~~~

**Important points:**

- The reporting workload must carry a trusted identity/scope.
- Time windows, filters, and query volumes must be policy-bounded.
- Real repositories/queries must enforce **tenant/record scope** in multi-tenant systems.
- Disclosure policies evaluate small groups and outputs, not merely string masking.
- Errors/logs must never print source data.
- Even if a database view enforces row/column rules, the service must still check purpose and recipient.

### 9.4. Using Source-Side SQL Aggregation

~~~sql
SELECT product_group, COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'COMPLETED'
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY product_group;
~~~

**`authorized_tenant_id`** must come from the security context, never a caller-asserted value. The query may also need anti-disclosure rules when only one order exists in a group.

### 9.5. Do Not Log Sensitive SQL Parameters

Enabling SQL debug logging can print **bind parameters** containing emails, tokens, or personal IDs. Even when responses are just counts, SQL logs can retain raw inputs. Audit ORM, JDBC, APM, query history, and exception configurations.

## 10. Authorization When Executing at Source

Reducing transmitted data **does not permit** a service to bypass field or record read permissions at the source.

### 10.1. Rules by Subject, Computation, and Result

~~~text
function authorizeSourceComputation(actor, operation, asset, context):
    policy = operationRegistry.get(operation)
    label = catalog.getReviewedLabel(asset, context.schemaVersion)
    purpose = purposeRegistry.get(policy.purposeId)

    if actor is not authenticated:
        return DENY

    if policy is missing or policy.state != APPROVED:
        return DENY_OR_REQUIRE_REVIEW

    if label is missing or label.reviewState != APPROVED:
        return DENY_OR_REQUIRE_REVIEW

    if purpose is missing or purpose.state != APPROVED:
        return DENY

    if not policy.permitsActor(actor, context):
        return DENY

    if not policy.permitsSourceScope(asset, context.recordScope):
        return DENY

    if not policy.permitsOutputRecipient(context.recipient):
        return DENY

    return ALLOW_WITH_BOUND_INPUT_AND_OUTPUT_CONTRACT
~~~

This pseudocode does not replace database authorization, table/field grants, tenant isolation, concurrency handling, or handling unknown values; those must be resolved in real systems.

### 10.2. Permission to Compute Aggregates Does Not Mean Permission to Read Raw

A reporting role may be allowed to execute an aggregated view or stored procedure while denied:

~~~sql
SELECT customer_email, shipping_address FROM orders;
~~~

Configure database permissions/roles and test bypass paths rather than relying on convention that "BI won't query raw tables."

### 10.3. Row-Level and Field-Level Restrictions

A report for tenant A must not include tenant B's data without an approved sharing purpose/condition. Cross-tenant aggregations need dedicated policies. Least privilege covers **source records entering computations**, not only output fields.

### 10.4. Assign Dedicated Workload Identities

Compute workers should have:

- Distinct workload identities.
- Read rights restricted to needed assets/fields and needed operations.
- No `EXPORT_RAW` or unapproved copy privileges.
- Scoped, time-limited secrets/tokens.
- Minimal metadata audits without sensitive raw results.
- Revocation rules when purposes, jobs, or partners end.

Never run source-side SQL under a shared database superuser simply because it runs at the source.

## 11. Data Classification and Label Propagation

### 11.1. Classifying Input and Output Are Two Decisions

Suppose input `shipping_address` carries category `PERSONAL_LOCATION` with corresponding protections. Output `delivery_zone` is derived data; its protection depends on:

- Is it still linked to `customer_id`/`order_id`?
- Is the zone broad or hyper-specific?
- Does the recipient hold lookup tables or external history?
- Can it be `JOIN`ed with timestamps/transactions to infer individuals?
- Which purposes and recipients are approved?

Never auto-set `output=PUBLIC` simply because raw addresses became zone codes.

### 11.2. Illustrative Policy Metadata

~~~yaml
computation_id: ORDER_COUNT_BY_ZONE_WEEK_V1
execution_boundary: ORDER_DATA_PROTECTED_ZONE
purpose_id: OPERATIONS_REPORTING
owner: order_data_owner
review_state: NEEDS_REVIEW
input_assets:
  - asset_id: commerce.orders
    allowed_fields:
      - completed_at
      - order_status
      - delivery_zone
    allowed_record_scope: APPROVED_TENANT_AND_PERIOD
    denied_fields:
      - customer_email
      - shipping_address
      - support_note
operation:
  type: GROUP_AND_COUNT
  grouping:
    - delivery_zone
    - reporting_week
output:
  schema:
    - delivery_zone
    - reporting_week
    - order_count
  classification: REQUIRES_REVIEW
  disclosure_policy_id: REPORT_AGGREGATE_REVIEW_V1
  raw_data_egress_allowed: false
recipients:
  - approved_operations_reporting_service
intermediate_data:
  persistent_raw_staging_allowed: false
  log_raw_input_allowed: false
  retention_policy_id: RET_EPHEMERAL_JOB_V1
output_retention_policy_id: RET_APPROVED_REPORT_V1
review_triggers:
  - NEW_GROUPING_DIMENSION
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - SOURCE_SCHEMA_CHANGE
  - PRIVACY_RISK_CHANGE
~~~

This is **example metadata**, not an approved policy. `NEEDS_REVIEW` requires verifying purpose, actual data, disclosure rules, and source access before operational rollout.

### 11.3. Provenance/Lineage to Trace Data Paths

A computation should record:

~~~text
commerce.orders.shipping_address
    -> derived delivery_zone in protected boundary
    -> aggregate order_count_by_zone_week
    -> reporting API
    -> BI dashboard / approved export
~~~

Lineage supports:

- Proving raw data does not enter BI.
- Reviewing transformed outputs.
- Identifying places to reassess when purposes or classifications change.
- Tracing existing copies during retention/deletion.
- Investigating incidents or anomalous outputs.

**A lineage diagram alone does not guarantee no off-diagram data flows exist**; inspect runtime behavior and real sinks.

## 12. Compute Near Source in ETL and Data Pipelines

An ETL job can minimize data by pushing filters/aggregations to the source layer and exporting only a small result set.

### 12.1. Undesirable Pipeline

~~~text
Source DB
  -> SELECT *
  -> raw CSV/Parquet staging
  -> data lake
  -> notebook transform
  -> grouped report
~~~

Risks:

- Raw fields spread across multiple storage layers.
- Service accounts/staging jobs hold overly broad grants.
- Warehouse backups and logs hold unneeded data.
- Purposes drift without review.
- Source deletions do not automatically purge raw staging.
- Notebooks spawn new outputs/artifacts.

### 12.2. More Minimal Pipeline

~~~text
Source DB
  -> approved filter + projection + aggregation
  -> disclosure check
  -> approved aggregate dataset
  -> report
~~~

The reporting dataset still requires **owner, classification, retention, and access controls**, yet need not hold raw addresses or emails.

### 12.3. Controlling Intermediate State

A query engine may:

- Spill data to disk under memory pressure.
- Materialize temporary tables.
- Cache partial results.
- Record query profiles with sample rows.
- Write checkpoints or retry payloads.
- Emit debug traces on failure.

Inspect **temporary storage, encryption, permissions, retention, cleanup, and logging limits**. Never assume "no copies created" just because `COPY` is absent from source code.

### 12.4. CDC and Streaming

If Change Data Capture (CDC) already sends full rows to the warehouse, computing aggregates inside the warehouse **does not undo the raw copies already transmitted**.

Solutions must revisit **source connectors, event contracts, and field projections** at emission time, not merely tweak the final pipeline job.

## 13. Federated Analytics: Compute at Many Sources, Aggregate at One Point

In multi-unit architectures, each party can keep data inside its own boundary and send **needed statistical results** to an aggregator.

~~~mermaid
flowchart TB
    Q["Approved statistical request"] --> A["Source A: filter + aggregate"]
    Q --> B["Source B: filter + aggregate"]
    Q --> C["Source C: filter + aggregate"]
    A --> X["Output review A"]
    B --> Y["Output review B"]
    C --> Z["Output review C"]
    X --> M["Coordinator: combine approved results"]
    Y --> M
    Z --> M
    M --> R["Final result + disclosure review"]
~~~

### 13.1. Example: Transactions per Region

Three units want total eligible transactions. If the total can be assembled from local counts, there is no need to transfer **individual customer rows** from all three units into a central store.

However:

- Definitions of "eligible transaction" must match.
- Duplicates, late events, and cross-unit records must be handled.
- Local outputs can be sensitive if counts are small.
- The coordinator might infer per-party statistics.
- Request permissions and query combinations need control.
- Sharing results remains processing and may carry separate requirements.

### 13.2. Federated Queries vs. Federated Learning

- **Federated query/analytics:** queries multiple sources and combines computations/results.
- **Federated learning:** trains models across multiple sources, sharing model updates instead of raw datasets in typical designs.
- **Secure aggregation:** cryptographic technique limiting coordinator visibility into individual contributions in certain protocols.

Never equate these techniques with a guarantee of **zero personal data leakage**. Model updates, gradients, query outputs, or metadata can still disclose information; evaluate techniques and threat models.

### 13.3. When Is Federated Processing Unsuitable?

- Computations require complex detailed joins that cannot be safely decomposed.
- Results require precision unattainable via local aggregation.
- Sources lack compute capacity to run jobs.
- Repeated queries risk inferring information from individual parties.
- Major data quality or semantic mismatches require reconciliation.
- Communication/sync overhead outweighs benefits for the valid purpose.

In such cases, consider a **dedicated approved processing zone** with minimal data and permissions instead of copying everything by default.

## 14. On-Device and Edge Processing

When data originates on devices, processing on the device or edge gateway allows sending only **needed results**.

### 14.1. Example: Sensor Event Detection

Instead of streaming continuous raw readings, a device can compute:

~~~json
{
  "device_reference": "DEMO_DEVICE",
  "event_type": "THRESHOLD_EXCEEDED",
  "event_time": "2026-01-01T10:00:00Z"
}
~~~

If the system only needs threshold alerts, storing the full raw time series on the server is unnecessary.

Still, `device_reference` and timestamps can link to individuals or behaviors; assess purpose, accuracy, retention, and recipients.

### 14.2. Example: Finding the Nearest Pickup Point

An application can:

1. Let the user pick an area or grant location permission for the action.
2. Compute distances against a list of pickup points directly on the device when data and features permit.
3. Send only the **selected pickup point ID** to the backend for the transaction.
4. Avoid building continuous GPS histories just to pick one pickup location.

When using map SDKs or external APIs, verify **what data is actually transmitted**; running a local calculation does not guarantee third-party libraries make no network calls.

### 14.3. Limitations of On-Device Processing

- Devices may be rooted/jailbroken or compromised by malware.
- Data may persist in local caches, device backups, and crash reports.
- Not all computations are fast or reliable enough on-device.
- Client-submitted results can be forged.
- Devices may run outdated policy or model versions.
- Revocation/sync and integrity controls are required for high-impact decisions.

**Local processing** reduces server-bound data when designed properly, yet does not replace **server-side validation and authorization**, especially for anti-fraud or high-value operations.

## 15. Compute at Source for Verification and Transactions

### 15.1. When Only a Verification Result Is Needed

A recipient may need only:

- Whether a transaction is verified.
- Whether a payment reference is valid for the task.
- Whether eligibility requirements for a feature are met.
- Whether a business threshold is satisfied.
- Whether an order is assigned to a delivery partner.

Where possible, the **data-owning service** performs the check and returns the result with a scoped reference rather than sending full source profiles.

### 15.2. Watch Information Leakage Through Decisions

An API returning `eligible=false` can still leak facts if callers probe random IDs to discover others' statuses. Therefore:

- Permit checks only for in-scope objects.
- Authenticate requesters and business context.
- Rate-limit / block bulk probing where needed.
- Omit unnecessary detailed failure reasons.
- Monitor abuse using minimal audit metadata.
- Govern retention of results and requests.

### 15.3. Never Use Source Processing to Bypass Legal Conditions

A check that "exports no raw data" still uses source data to produce outputs. If the processing purpose is unestablished or unauthorized, moving code execution location **does not make the computation valid**.

## 16. Privacy-Enhancing Cryptography: Benefits and Limits

Some tasks require hiding plaintext inputs even from the executing party. Additional techniques can help, provided limits are understood.

| Technique | Core idea | Limits to evaluate |
|---|---|---|
| **Encryption in transit/at rest** | Protects data during transfer/storage | When decrypted to compute, data may still be exposed in the compute environment |
| **Trusted Execution Environment (TEE)** | Isolates execution per platform properties | Requires attestation, configuration, threat modeling, and side-channel assessment |
| **Secure Multi-Party Computation (MPC)** | Parties jointly compute while limiting input exposure per protocol | Depends on threat model, overhead, and exact protocol |
| **Homomorphic Encryption (HE)** | Supports certain operations on encrypted data | Supported ops, overhead, key management, and outputs still need review |
| **Secure Aggregation** | Limits visibility of individual contributions during aggregation | Final aggregates and metadata can still disclose info |
| **Differential Privacy (DP)** | Bounds individual influence on outputs per designed mechanism | Requires parameters, privacy budget, neighbor definitions, and utility trade-offs |
| **Tokenization** | Replaces values with references | Mappings/keys and linkability still require protection |

**No single technique automatically satisfies all privacy or compliance demands.** Selection depends on computation type, data, assumed adversaries, performance, and verifiable deployment conditions.

### 16.1. DP Is Not Arbitrary Noise

Adding noise to a query does not qualify as differential privacy without a properly designed and evaluated mechanism matching formal definitions. Evaluate epsilon/delta where applicable, query composition, budget over time, and result utility.

### 16.2. TEEs Do Not Legalize Out-of-Purpose Queries

A query extracting buyers of sensitive products can run inside an enclave, yet returning that list to an unauthorized party still causes harm. **Authorization and output minimization** remain mandatory.

## 17. Preventing Inference Across Repeated Queries

### 17.1. Statistical Differencing Example

Suppose a caller may view:

~~~text
COUNT(all orders in a small group) = 12
COUNT(same group excluding a known customer) = 11
~~~

Together, the two answers infer that customer's presence. Each query returned a single number, yet the **combined result set** leaks information.

### 17.2. Controls That May Be Needed

- Restrict allowable operations and filters.
- Disallow arbitrary queries over overly small groups.
- Enforce suppression and avoid revealing group membership.
- Control drill-downs, query history, and repeated query patterns.
- Evaluate privacy budgets if using appropriate DP mechanisms.
- Account for auxiliary data recipients may already possess.
- Separate aggregate viewing rights from raw record rights.

Pay special attention to **yes/no, min/max, top-k, histograms, and model scores**, since tiny outputs can carry rich meaning.

### 17.3. Separating Security Risk from Privacy Risk

Data can travel over TLS, sit encrypted, and be viewed only by signed-in recipients, while **output disclosure still exceeds purpose**. Compute-at-source reduces raw movement; it does not replace evaluating what recipients can learn from outputs.

## 18. Logs, Traces, and Observability When Processing Near Data

Even when API responses return only aggregates, logs and traces can capture raw inputs.

### 18.1. Common Leakage Paths

- Query logs recording **SQL parameters** like emails, IDs, or addresses.
- Exceptions printing field values on parse failures.
- APM agents auto-capturing request/response bodies.
- Debug jobs logging sample rows.
- SQL engines saving temporary query results in admin UIs.
- Notebooks saving output cells and history.
- Tracing baggage carrying user identifiers.
- Retries/DLQs storing raw messages.
- High-cardinality metric labels holding user values.

### 18.2. Safer Log Schema

~~~json
{
  "operation": "ORDER_COUNT_BY_PRODUCT",
  "purpose_id": "OPERATIONS_REPORTING",
  "policy_version": "1.0",
  "actor_type": "APPROVED_REPORTING_WORKLOAD",
  "decision": "ALLOW",
  "result_group_count": 8,
  "duration_ms": 87,
  "trace_reference": "DEMO_TRACE"
}
~~~

This example contains metadata only, yet metadata can still link to individuals or datasets, requiring **dedicated permissions and retention**. Never dump raw SQL parameters or addresses into audit tickets unnecessarily.

### 18.3. Errors Must Also Follow Policy

Never return exceptions like:

~~~text
"Failed to compute report for customer_email=real@example...,
 shipping_address=..."
~~~

Use error codes, trace IDs, and minimal diagnostics. Test **success, validation failure, timeout, retry, and error paths**, since error paths frequently log plaintext more readily than happy paths.

## 19. Intermediate Data, Caches, Queues, and Staging

### 19.1. Compute-at-Source Does Not Guarantee Zero Copies

A job can create:

- SQL temp tables.
- Disk spill files.
- ORM or query engine caches.
- Batch checkpoints.
- Temporary Parquet/CSV files.
- Retry payloads.
- Search indexes or materialized views.
- Backup snapshots.
- Notebook or analytics app outputs.

Inventory and classify copies capable of holding raw or identifiable derived data.

### 19.2. Protecting Each Lifecycle

| Asset | Control approach |
|---|---|
| Temporary tables | Dedicated role, post-job cleanup, limit raw fields |
| Spill/caches | Encryption, access scope, TTL, and cleanup verification |
| Retry/DLQ | Avoid raw payloads; cap retries and retention |
| Materialized aggregates | Label outputs; separate purpose/retention |
| Notebooks/artifacts | Avoid persisting unneeded sensitive outputs; verified cleanup |
| Logs/query history | Redaction, access controls, and retention |
| Backups | Protect per actual contents, retention limits, and restore policies |

### 19.3. Idempotency and Copies

If a job retries after a timeout, do not spawn a new raw export each time. Use job IDs, retry logic, cleanup, and duplicate-output controls. Stored copies no longer needed must follow policy handling.

## 20. Retention and Deletion in Source-Side Computation

### 20.1. Distinguish Lifecycles

Manage at least three groups:

1. **Raw sources:** serve specified purposes in the owning system.
2. **Intermediate state:** exists solely to execute the job and rarely needs to persist afterward.
3. **Output/derived datasets:** serve recipients and purposes with separate retention.

Never default to keeping outputs as long as raw data, nor justify keeping purpose B outputs simply because raw data remains retained for purpose A.

### 20.2. Example

- **Raw `shipping_address`:** serves order delivery and defined legitimate retention obligations.
- **`delivery_zone` inside boundary:** needed only to group by zone.
- **`weekly_region_count`:** report output has its own policy and identifiability assessment.
- **Temporary query cache:** requires cleanup aligned with job lifecycle.

### 20.3. When Sources Face Deletion or Restriction Requests

Determine:

- Which outputs still contain individually linkable data.
- Which outputs are sufficiently reduced and have an independent retention basis.
- Whether uncleaned raw intermediate copies remain.
- Whether recipients or downstream data products need updates/deletions.
- Whether backups/restores or event replays could reintroduce data.

**Never assert that all aggregates must always be deleted with sources, nor that all aggregates can always be kept.** Decisions depend on purpose, identifiability, lineage, and applicable conditions.

### 20.4. Restores and Replays

If an old source backup is restored or historical CDC events replayed, **reconcile active deletion/restriction decisions** before resuming computations. Never let a reporting job regenerate restricted datasets from stale snapshots.

## 21. Partners and Cross-Organization Processing

### 21.1. Replacing Raw Sharing with Result APIs

Suppose a partner only needs to know whether an order has been successfully delivered.

Instead of sending all of:

~~~text
order, customer profile, address, payment, support history
~~~

provide a minimal result solely for the assigned order:

~~~json
{
  "order_reference": "DEMO_ORDER",
  "delivery_completed": true
}
~~~

Even so, order codes and statuses remain controllable info; partners must be authenticated and hold **record scope**.

### 21.2. Checks Before Permitting Recipients

Verify:

- Recipient identity and scope.
- Approved purpose.
- Input fields needed for the computation.
- Which functions run at the source vs. at the recipient.
- Whether outputs disclose unneeded info.
- Whether the recipient stores/caches/re-shares outputs.
- How retention, revocation, and deletion rights are defined.
- Whether subcontractors or downstream AI systems exist.
- Which technical/contractual evidence is required.

Never assume avoiding raw transfers eliminates all obligations over shared results.

### 21.3. Privacy-Preserving Computation Is a Spectrum

Options include:

- Result/boolean APIs.
- Aggregated views with adequate cohort sizing.
- Partners submitting approved query templates against source data.
- Federated aggregation with a coordinator.
- Secure aggregation/MPC/HE when threat models and costs justify them.
- Moving a minimal subset into an approved enclave/clean room.

No single level fits every task; minimize permissions and data **to the actual purpose**.

## 22. When Should You Not—or Cannot—Compute Fully at Source?

Some scenarios demand multi-source data or complex computation requiring bounded centralized processing.

| Obstacle | Example | Evaluation approach |
|---|---|---|
| **Multi-source JOINs** | Cross-system fraud detection | Evaluate decomposed math, references/tokens, or approved secure boundary |
| **Weak/constrained sources** | IoT lacking CPU/RAM | Use controlled edge gateways |
| **Latency** | Complex queries slowing live transactions | Approved replicas/views/aggregates; do not open raw arbitrarily |
| **Data quality** | Multi-step normalization needed | Normalize at source or authorized shared processing zone |
| **Detail-required analysis** | Incident investigation on specific records | JIT, scoped access, and exception retention |
| **Audit/reconciliation demands** | Evidence must stay verbatim | Dedicated storage/processing boundary |
| **Model training** | Rich data needed for quality | Consider synthetic, feature reduction, federated, or dedicated review |
| **Cost** | Frequent recomputation overloads source | Lifecycle-managed materialized aggregates |

### 22.1. Choosing Risk-Aligned Fallbacks

When full source-side processing is infeasible, the workflow should:

1. Justify why the purpose requires moving data.
2. Cap fields, rows, time windows, and granularity.
3. Choose a receiving zone with commensurate permission/retention controls.
4. Protect transfers and storage.
5. Restrict debug/logs/raw exports.
6. Plan cleanup of staging and copies.
7. Reassess if architecture changes.

**Never use "compute-at-source" as a slogan masking full data transfers to an "internal" cluster.**

## 23. Performance and Accuracy Trade-Offs

### 23.1. Metrics to Evaluate

| Category | Metrics |
|---|---|
| **Minimization** | Raw fields exported, rows transferred, bytes across boundary |
| **Access** | Principals with raw access, wildcard grants, blocked bypasses |
| **Copies** | Raw staging files, cache entries, external raw datasets |
| **Retention** | Lifespan of intermediates and outputs, deletion lag |
| **Quality** | Deviation from business baseline |
| **Latency** | p95/p99 or job duration vs. approved targets |
| **Load** | Source CPU/IO/locks, impact on primary transactions |
| **Disclosure** | Small-group outputs, inference potential, repeated-query risk |
| **Governance** | Coverage of purposes, labels, policies, lineage, and tests |

### 23.2. Illustrating Egress Reduction

Suppose a job previously moved **1 million rows** with many fields, while output contains **20 aggregate groups**. One could report:

~~~text
Before: 1,000,000 raw records transferred
After:  20 reviewed aggregate records transferred
~~~

This is an **illustrative arithmetic example**, not a benchmark result or privacy proof. Confirming genuine improvement requires verifying:

- Actual bytes and schemas transmitted.
- Whether query logs/temp copies persist.
- Whether legacy staging/BI copies remain.
- What the aggregate set might disclose.
- Result quality and load impact on the source DB.

### 23.3. Avoiding Source Overload

Pushdown cuts egress yet increases CPU/IO on operational databases. Consider:

- Scheduling during low-load windows.
- Controlled read replicas.
- Appropriate indexes and reviewed query plans.
- Retention-bounded materialized aggregates.
- Resource quotas and query timeouts.
- Isolating workloads while maintaining minimal permission and data boundaries.

Moving compute to a replica helps only if the replica maintains commensurate **access controls, retention, audits, and recipient limits**.

## 24. Workflow for Designing a Source-Side Computation

~~~mermaid
flowchart TD
    A["Propose output for a purpose"] --> B["Identify source data and owner"]
    B --> C["Field/record necessity & data classification"]
    C --> D{"Can compute inside approved boundary?"}
    D -- "Yes" --> E["Filter + project + derive/aggregate"]
    D -- "No" --> F["Assess fallback: minimal scoped transfer"]
    E --> G["Output disclosure review"]
    F --> G
    G --> H{"Purpose, recipient, access approved?"}
    H -- "No" --> I["DENY/NEEDS_REVIEW"]
    H -- "Yes" --> J["Implement policy + output contract"]
    J --> K["Test no raw egress, no bypass, retention"]
    K --> L{"Results and risk acceptable?"}
    L -- "No" --> C
    L -- "Yes" --> M["Deploy + runtime monitoring + re-review triggers"]
~~~

### Step 1 — State a Specific Outcome

Do not start with "sync the entire customer table to AI." Start with:

> The system needs ticket counts by error category to allocate weekly staffing.

From there, determine whether raw content ever needs to leave the support service.

### Step 2 — List Genuinely Needed Raw Inputs

Verify:

- Which fields must be read to compute the result?
- Can existing metadata or ticket categories be used?
- Is the full note body needed?
- Is `customer_id` needed in output?
- Which records fall within the authorized period/scope?

### Step 3 — Choose the Right Boundary

- Which service owns the data and policy?
- Can queries run in the source DB or do they need a service adapter?
- Are field/row permissions and tenant isolation enforced?
- Can transformations run inside a controlled sandbox?
- Which components write logs, spills, or caches?

### Step 4 — Design Minimal Output and Risk Review

Define output schema, allowed groups, disclosure thresholds/conditions where needed, recipients, retention, and version. Never publish aggregates by default.

### Step 5 — Implement and Verify

Verify **runtime data flow**, not only source code logic. Perfectly written SQL can still have plugins exporting query results or raw debug logging turned on.

### Step 6 — Monitor and Re-Evaluate

Trigger re-reviews when:

- A new purpose or recipient appears.
- New fields/schemas or filters are added.
- Grouping or output granularity changes.
- Source/retention/classification changes.
- Models, analytics jobs, or SDKs change.
- Findings emerge regarding raw leaks or small groups.
- Unexpected linkage arises with external data.

## 25. Policy-as-Code and Computation Metadata

A computation needs clear decisions on **what may be read, where it runs, what it returns, and to whom**.

~~~yaml
operation_id: ORDER_AGGREGATE_FOR_REPORTING_V1
purpose_id: OPERATIONS_REPORTING
owner: operations_data_owner
status: NEEDS_REVIEW
source_boundary: ORDER_SERVICE_DATA_ZONE
authorized_subjects:
  - service: approved_reporting_job
    permitted_action: EXECUTE_APPROVED_AGGREGATION
source_access:
  asset_id: commerce.orders
  fields:
    - product_group
    - order_status
    - completed_at
  record_scope: APPROVED_TENANT_AND_PERIOD
  raw_export_allowed: false
processing:
  type: FILTER_GROUP_COUNT
  input_projection_enforced: true
  temporary_raw_persistence: DENIED
  debug_sample_rows: DENIED
output:
  allowed_fields:
    - product_group
    - report_week
    - order_count
  classification: PENDING_OUTPUT_REVIEW
  disclosure_policy_id: AGGREGATE_DISCLOSURE_V1
  allowed_recipients:
    - operations_reporting_dataset
  output_retention_policy_id: RET_OPERATIONS_REPORT_V1
audit:
  log_raw_input: false
  log_raw_parameters: false
  log_metadata:
    - operation_id
    - actor_reference
    - purpose_id
    - decision
    - policy_version
revalidate_on:
  - SOURCE_SCHEMA_CHANGE
  - PURPOSE_CHANGE
  - RECIPIENT_CHANGE
  - QUERY_FILTER_CHANGE
  - CLASSIFICATION_CHANGE
  - RETENTION_CHANGE
~~~

**Note:** This config expresses requirements; flags like `raw_export_allowed: false` do not block SQL/clients without PEPs, DB grants, contracts, job runners, and tests enforcing them. `NEEDS_REVIEW` must never be treated as cleared for production.

### 25.1. Separation of Governance Duties

Someone permitted to write SQL should not automatically be able to modify:

- Approved input assets.
- Recipient lists.
- Disclosure policies.
- Retention rules.
- Role grants.
- Audit retention.

Changes expanding permissions or outputs may require independent approval proportional to risk.

## 26. Testing Compute at Source

### 26.1. No Raw Fields Transferred for Reporting

~~~text
GIVEN reporting purpose only needs order counts by product and week
WHEN the approved computation executes
THEN output schema contains only product_group, report_week, order_count
AND raw customer_email, shipping_address, support_note do not cross
    the reporting trust boundary
~~~

### 26.2. Accurate Input Projection

~~~text
GIVEN computation contract permits fields product_group, status, completed_at
WHEN query is planned/executed
THEN no unapproved source columns are selected for result materialization
AND effective query permissions prevent arbitrary raw SELECT
~~~

Query optimizers may technically touch indexes/internal metadata; tests should verify **actual sensitive data entering results/temps and effective permissions**, rather than claiming the DB engine never touches another byte.

### 26.3. BOLA and Tenant Isolation

~~~text
GIVEN reporting_workload is scoped to tenant_A
WHEN it requests aggregates for tenant_B
THEN access is denied
AND neither raw rows nor tenant_B aggregates are returned
~~~

### 26.4. No Bypass via Arbitrary APIs

~~~text
GIVEN caller can invoke approved aggregate operation
WHEN caller attempts to pass custom SQL selecting customer_email
THEN the request is rejected
AND only approved operations and parameters are accepted
~~~

### 26.5. Overly Small Groups

~~~text
GIVEN a requested reporting group fails the approved disclosure rule
WHEN aggregation result is prepared
THEN the group is withheld, coarsened or processed according to policy
AND repeated/filtering queries cannot trivially bypass the control
~~~

Anti-inference defenses must be assessed against a threat model; a single simple small-group test does not prove non-re-identifiability.

### 26.6. Unstructured Data

~~~text
GIVEN support_notes may contain sensitive free text
WHEN a categorization job runs
THEN only the minimal approved category output is exported
AND raw note content is not emitted to analytics logs or event payloads
~~~

If classification must process sensitive text, the boundary workload still needs authorization, input controls, retention, and error handling.

### 26.7. Logging and Error Paths

~~~text
GIVEN a test record contains controlled fake personal-data markers
WHEN success, timeout and exception paths execute
THEN markers do not appear in approved logs, traces or query history
AND the external error response does not contain raw values
~~~

### 26.8. Temporary Data and Cleanup

~~~text
GIVEN a source-side job materializes temporary intermediate data
WHEN the job succeeds, fails or retries
THEN intermediate storage follows the approved lifecycle
AND no unapproved persistent raw staging file remains
~~~

### 26.9. Output Retention

~~~text
GIVEN an output dataset's approved purpose has ended
WHEN lifecycle processing runs
THEN the output is removed/restricted per policy
AND known copies in BI/export/cache are handled and verified
~~~

### 26.10. When Sources Are Deleted or Restored

~~~text
GIVEN a source record was deleted under approved lifecycle policy
WHEN an old backup or event is replayed
THEN current deletion/restriction decisions are reconciled
AND the reporting job cannot silently regenerate forbidden raw output
~~~

### 26.11. Schema Evolution

~~~text
GIVEN orders adds a new field customer_health_note
WHEN existing source computation is redeployed
THEN the new field is not automatically added to the query/output
AND source/output classification and purpose review are triggered
~~~

### 26.12. Third Parties and Scope

~~~text
GIVEN a partner is assigned to a specific transaction
WHEN partner requests transaction verification
THEN the service returns only a scoped approved status
AND requests for unrelated transactions are denied
~~~

### 26.13. Result Correctness

~~~text
GIVEN a synthetic labeled dataset with known expected aggregates
WHEN compute-at-source and approved baseline calculations run
THEN results agree within the documented business tolerance
AND disclosure rules are separately verified
~~~

Never optimize privacy by producing wrong reports or dropping crucial facts; verify **utility and correctness** alongside minimization.

### 26.14. Benchmarking Egress and Effective Permissions

~~~text
GIVEN a repeatable test workload
WHEN old and proposed processing flows execute
THEN raw egress fields/rows/bytes and destination copies are measured
AND effective DB/IAM permissions are checked
AND the reported reduction includes known sinks and limitations
~~~

**Note:** These are **test specifications**, not evidence from a live system. Report PASS only after running against controlled configurations and data paths.

## 27. End-to-End Problem: Source-Side Order Analytics

### 27.1. Context

A commerce platform has:

- **Order Database:** stores `order_id`, status, product group, timestamps, address, email, and payment reference.
- **Delivery Service:** handles assigned orders.
- **Support Service:** stores tickets and free-text notes.
- **Analytics:** needs order counts by product, zone, and period.
- **Observability:** monitors system performance.
- **Backup/Test:** recovery and testing.
- **External Partner:** receives statuses for assigned transactions.

Currently, a nightly BI job runs `SELECT *` on the entire table and loads data into the warehouse. Meanwhile, middleware logs request bodies.

### 27.2. Problems

- Emails, addresses, and notes enter the warehouse even though reports do not need them.
- Raw staging files can appear in object storage and backups.
- Analysts hold roles able to read many sensitive columns.
- Logs and query history can capture raw parameters.
- Warehouse retention does not align with transactional purposes.
- When new fields are added to `orders`, `SELECT *` automatically pushes them to BI.
- Deleting at the source does not erase data from the warehouse.

### 27.3. Improved Design

~~~mermaid
flowchart LR
    O[("Orders DB: raw protected")] --> C["Approved source-side computation"]
    C --> F["Filter by authorized scope"]
    F --> P["Project necessary columns"]
    P --> G["Aggregate by group/zone/period"]
    G --> R["Disclosure review"]
    R --> D[("Minimal reporting dataset")]
    D --> B["BI dashboard"]
    O --> L["Safe audit/log metadata"]
    O --> S[("Backup: protected restore")]
    T["Synthetic test generator"] --> V["Test pipeline"]
~~~

For **delivery zones**:

1. Check if a source-derived zone field already exists.
2. If it must be derived from raw addresses, derive inside an authorized boundary.
3. Never send raw addresses or identifiers to BI.
4. Assess small zones/groups and re-identifiability.
5. Record lineage and retention for both raw and output.

### 27.4. Operation Matrix

| Operation | Data needed inside boundary | Output for recipient | Controls |
|---|---|---|---|
| Count by product | `product_group`, `status`, `completed_at` | `product_group`, `week`, `count` | Tenant/period, disclosure |
| Count by delivery zone | `delivery_zone` or address for authorized derivation | `zone`, `period`, `count` | No raw address export |
| Has assigned shipment | `order_id`, partner assignment, `status` | Boolean/status for exact order | BOLA/assignment authorization |
| Support category frequency | ticket category, period | `category`, `count` | No raw free text exported |
| Payment verification | reference and status needed inside proper boundary | Minimal result/reference | Scope and anti-enumeration |
| Log diagnostics | Error code, route, duration | Safe metadata | No raw request logging |
| Test pipeline | Synthetic fixtures | Test results | No arbitrary production copies |

### 27.5. Exception Path

If a disputed transaction must be investigated using raw records:

- Define specific business/specialist purpose and justification.
- Grant record/field-specific access for the needed duration.
- Control exports and logs.
- Never turn exceptions into standing BI permissions.
- Review and revoke once the task completes.

Compute-at-source **does not forbid all raw access**; it ensures raw access carries a **dedicated justification and scope**.

### 27.6. Evaluating Results

The implementation team must gather evidence:

- BI datasets no longer contain raw contact/location columns.
- Queries/source views enforce exact projections and scope.
- BI database roles cannot read raw tables.
- Aggregate outputs meet required accuracy.
- Overly small groups follow disclosure policy.
- Logs/traces, staging, caches, and retries create no unneeded raw copies.
- Outputs carry approved labels and retention.
- Legacy copies are inventoried and handled per plan.

Never mark **COMPLIANT** merely for swapping `SELECT *` with `COUNT(*)`; the entire data flow and purpose must be verified.

## 28. Common Mistakes

| Mistake | Why wrong | Remediation |
|---|---|---|
| "Computed at source so always safe" | Outputs can leak or be misused | Review output, actor, purpose, recipient |
| "Returning one boolean is insensitive" | Can disclose personal attributes | Record scope and anti-enumeration |
| "`COUNT` is public data" | Small groups/differencing allow inference | Disclosure/rate/query controls |
| "Encrypting raw in transit is minimization" | Still moves full data and makes copies | Stop transmitting unneeded fields |
| "`SELECT *` then drop columns in app suffices" | Raw was read, sent, and maybe logged | Source-layer projection/filtering |
| "Running in the same VPC is at-source" | Still copies across different permissions/boundaries | Inspect trust boundaries and copies |
| "Aggregation auto-anonymizes" | Can still join/re-identify | Assess context and derived labels |
| "Using a view blocks table reads" | Other grants/owners may bypass | Review effective grants and test |
| "Purpose asserted by client" | Purpose strings can be spoofed | Verify workflow/actor server-side |
| "Grant reporting workload `SELECT` on all tables" | Overly broad raw privileges | Operation/view/field-level scope |
| "Near-data compute needs no retention" | Intermediates/outputs are still stored | Separate lifecycles per asset type |
| "Job succeeded means no temp files created" | Engines write spills/caches/query history | Inventory runtime sinks |
| "No new raw CSVs is enough" | Logs, events, old warehouse still hold copies | Lineage, backups, migration cleanup |
| "On-device carries zero risk" | Caches, compromised devices, forged outputs | Threat models and server validation |
| "Federated learning leaks nothing" | Gradients/updates and metadata can leak | Threat models; secure aggregation if fitting |
| "Using HE/MPC/TEE allows any purpose" | Cryptography does not grant usage authority | Purpose/access/retention reviews |
| "Groups of 5 records are always safe" | Repeated queries or auxiliary data still leak | Contextual statistical risk review |
| "Output classification copies source" | Post-transform risk differs | Review output and lineage |
| "Not logging responses means no raw leaks" | SQL binds/debug, APM, exceptions still log | Test multiple sinks, especially errors |
| "Fewer bytes means lower risk" | One bit can reveal sensitive facts | Meaning-based disclosure review |
| "Pushdown jobs are always faster" | Can overload operational DBs | Benchmarks, quotas, controlled replicas |
| "Source deletion dictates identical derived handling" | Purposes and identifiability differ | Assess each derived dataset |
| "Data clean rooms allow any query" | Queries and outputs remain abusable | Query templates, budgets, policies, audits |
| "Only need a clean diagram" | Code/runtime may still emit raw data | Evidence from contracts, grants, runtime tests |

## 29. Practical Exercise: Reducing Processing and Exports on an Order Platform

**Scenario:** An organization wants two outputs:

- **R1:** completed order counts by product group and week for inventory allocation.
- **R2:** on-time delivery rate by zone for operations review.

The source stores:

~~~text
orders(
  order_id,
  tenant_id,
  customer_id,
  customer_email,
  shipping_address,
  delivery_zone,
  product_group,
  order_status,
  delivery_due_at,
  delivered_at,
  payment_reference,
  support_note,
  created_at
)
~~~

Currently, a nightly ETL job exports `SELECT *`, writes raw Parquet to the data lake, and runs aggregates afterward. Meanwhile, analysts can run arbitrary SQL on the warehouse, JDBC logs have debug parameter logging enabled, and a partner wants regional reports.

### 29.1. Requirements

1. Write minimal purposes and output schemas for R1 and R2.
2. Identify **minimal input fields** for both calculations; list unneeded fields.
3. Sketch source-side pushdown queries scoped by tenant and period.
4. Propose how to eliminate raw data from BI/partners and handle legacy warehouse data.
5. Identify at least three disclosure risks despite returning only aggregates.
6. Design roles/permissions so reporting workloads cannot read arbitrary raw fields.
7. Identify intermediate sinks needing inspection.
8. Create computation metadata with input/output/purpose/recipient/retention.
9. Write at least four security tests and one correctness test.
10. Propose how to track egress bytes/rows, raw copies, latency, and deletion lag.
11. State a valid case requiring an off-source processing zone and how to minimize data there.
12. Assess change handling when a new `delivery_personal_note` field appears.

### 29.2. Solution Direction for R1

**Inputs:** `tenant_id` for scope, `product_group`, `order_status`, `delivered_at` or defined completion timestamp; omit email, address, `payment_reference`, and `support_note`.

**Output:** `product_group`, `reporting_week`, `completed_order_count`.

~~~sql
SELECT
    product_group,
    DATE_TRUNC('week', delivered_at) AS reporting_week,
    COUNT(*) AS completed_order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'COMPLETED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY product_group, DATE_TRUNC('week', delivered_at);
~~~

This example assumes `delivered_at` as the completion timestamp; real systems must confirm with the data owner, especially for non-delivered completed orders or distinct milestones.

### 29.3. Solution Direction for R2

**Inputs:** `tenant_id`, `delivery_zone`, `delivery_due_at`, `delivered_at`, and status needed for the denominator. No plaintext address needed if `delivery_zone` is properly derived at the boundary.

One illustrative definition: among delivered orders included in reporting, an order is on time when `delivered_at <= delivery_due_at`.

~~~sql
SELECT
    delivery_zone,
    COUNT(*) AS delivered_orders,
    SUM(
        CASE
          WHEN delivered_at <= delivery_due_at THEN 1
          ELSE 0
        END
    ) AS on_time_orders
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY delivery_zone;
~~~

**Caution:** This is only a sample definition. Real systems must clarify canceled orders, multi-attempt deliveries, changed deadlines, timezones, missing timestamps, and disputed orders. Denominators and logic must be owner-approved; small groups still need disclosure review prior to output.

### 29.4. Disclosure Assessment

Partners may receive regional reports, provided you check:

- Are any zones down to one or two orders?
- Can zone/week data be `JOIN`ed with public event lists?
- Can partners run arbitrary queries to infer individual revenue/transactions?
- Are partner-specific reports scoped strictly to assigned orders needed?
- Can higher-level metrics or longer periods be provided instead?

**Never grant all partners total counts across all orders** simply because the report omits emails.

### 29.5. Sample Tests

~~~text
GIVEN report R1 is requested for tenant_A
WHEN computation runs
THEN source projection excludes customer_email, shipping_address,
     payment_reference and support_note
AND result contains only approved R1 fields

GIVEN reporting_role has execute privilege on aggregate view
WHEN it queries raw orders.customer_email
THEN access is denied

GIVEN a small group appears in R2
WHEN disclosure policy evaluates output
THEN the group is processed according to approved restriction
AND repeated query filters cannot trivially reveal protected details

GIVEN an error occurs during computation
WHEN logs, traces and query history are inspected
THEN controlled fake personal-data markers do not appear

GIVEN synthetic orders with known due and delivery timestamps
WHEN R2 executes
THEN on_time_orders and delivered_orders match approved business rules
~~~

### 29.6. Expected Outcomes

A solution meets learning goals when:

- No default pipeline copies raw `orders` into BI for these two purposes.
- R1/R2 have explicit input and output contracts.
- Queries/filters/projections genuinely execute inside appropriate boundaries.
- SQL permissions, recipients, and tenant scope are tested.
- Sensitive result groups are evaluated.
- Logs, staging, backups, notebooks, and legacy data are inventoried.
- Outputs carry dedicated classification, retention, and ownership.
- Evidence comes from tests and runtime measurements, not architectural claims alone.

## 30. Implementation Checklist for "Compute at Source"

- [ ] Defined clear purpose, outcome, and recipients before designing pipelines.
- [ ] Inventoried raw data, field labels, sensitivity, owners, and sources.
- [ ] Mapped source boundaries and systems inside/outside each boundary.
- [ ] Identified minimal fields/records required for computation.
- [ ] Considered source-side filtering, projection, derivation, and aggregation before raw export.
- [ ] Avoided `SELECT *` or full entity serialization when specific results suffice.
- [ ] Used query templates / operation catalogs and purpose policies instead of arbitrary SQL.
- [ ] Authenticated actors/workloads and verified tenant, assignment, field, and record scope.
- [ ] Never trusted client-asserted purposes or tenant IDs.
- [ ] Blocked reporting/partner roles from arbitrary raw `SELECT`/exports out of purpose.
- [ ] Enforced output schemas, classification, and disclosure reviews.
- [ ] Evaluated small-group aggregates, repeated queries, and combinability.
- [ ] Used on-device/edge processing appropriately with a clear threat model.
- [ ] Chose federated/secure computation for genuine needs rather than assuming absolute safety.
- [ ] Prevented logs/traces/query history from printing unneeded raw fields or parameters.
- [ ] Governed temp tables, spills, caches, DLQs, notebooks, and staging lifecycles.
- [ ] Emitted exact minimal data per consumer in APIs/events/ETL.
- [ ] Set distinct purposes/retention for outputs and intermediate data.
- [ ] Maintained data lineage showing source → transformation → output → recipient.
- [ ] Evaluated impact of source cleanup/deletions on derived datasets and copies.
- [ ] Prevented backups/restores/replays from silently reviving restricted data.
- [ ] Restricted partners/AI tools to task-needed inputs or results only.
- [ ] Defined approved fallbacks minimizing transferred data if source-side compute is infeasible.
- [ ] Measured raw egress, copies, latency, load, and result quality.
- [ ] Tested allow/deny, query bypass, BOLA, small-group, logging, and cleanup paths.
- [ ] Configured review triggers for new fields, recipients, purposes, or filters.
- [ ] Recorded owners, policy versions, implementation evidence, and residual risks.

**Key takeaway:** **Compute at source** is a **processing minimization** strategy: move computation to the boundary protecting the data, **filter and transform raw inputs**, and transmit only **necessary results** for the exact purpose and recipient. It can cut network transfers, copies, and plaintext exposure, yet **does not automatically prevent outputs from disclosing information**. Combine **classification, purpose, least privilege, field/record scope, disclosure reviews, log minimization, retention, deletion, and runtime verification** for real effectiveness.
