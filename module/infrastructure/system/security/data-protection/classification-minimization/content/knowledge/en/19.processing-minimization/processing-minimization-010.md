# Minimizing Data Passed to Analytics — Data Minimization for Analytics and Reporting

## 1. The Problem: Analytics Needs Answers, Not Raw Data by Default

**Minimizing data passed to analytics** means deliberately restricting the **data types, record counts, granularity, observation window, recipients, and retention period** of data collected, transmitted, or processed to build metrics, dashboards, reports, or analytical models.

Within the **Processing Minimization** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this connects **data classification** to an engineering principle: *process only the data needed to answer the specified question*. Just because a warehouse can hold the entire production database does not mean it **should** receive all of it.

For example, the operations team asks:

> Over the past month, what was the late-delivery rate by regional group?

Answering this may require only counts of due orders, counts of late orders, the month, and regional groups. It does not by default need recipient names, emails, phone numbers, exact street addresses, chat transcripts, payment tokens, or individual purchase histories.

Distinguish clearly between:

- **Approved analysis:** a defined purpose, metric set, and user scope.
- **Queryable data:** whatever the source system stores, often far broader than analytical need.
- **Data genuinely needed for processing:** the smallest set of fields and records sufficient to produce accurate, reliable results compliant with applicable obligations.
- **Data cleared for publication:** potentially even less detailed than data used transiently to compute results.

**The goal is not to make analytics useless.** The goal is cutting unneeded raw data and risk while preserving metric accuracy, explainability, and usefulness.

### Learning Objectives

After this lesson, learners will be able to:

1. Translate analytical goals into a **metric specification** and minimal field list.
2. Design event instrumentation that avoids collecting identifiers and raw payloads by default.
3. Choose appropriately among source-side analysis, aggregation, projection, sampling, data marts, and retaining detailed data.
4. Evaluate risks of **joins/linkability**, small groups, temporal/location data, and inference through dashboards.
5. Distinguish pseudonymization, hashing, tokenization, masking, and aggregates; never equate them with full anonymization.
6. Build controls across ETL/ELT, warehouses, BI, analytics SDKs, vendors, and AI pipelines.
7. Specify labels, purposes, permissions, retention, deletion, and traceability for analytics datasets.
8. Test that unneeded fields never emerge, recipients stay bounded, and expired data is not retained.

## 2. Why "Collect Everything, Filter Later" Is Not Minimization

A common pipeline:

~~~text
Production DB / application
  -> raw event SDK
  -> queue / landing bucket
  -> warehouse staging
  -> normalized tables
  -> BI dashboard
  -> CSV export / vendor
~~~

If raw events carry `email`, `phone`, `full_address`, or `request_body`, dropping those columns **only in the final dashboard** does not remove risk from queues, buckets, staging, and spawned copies.

| Design choice | Consequence |
|---|---|
| Collect full requests then filter in warehouse | Excess data already passed collectors, networks, queues, and logs |
| Copy full customer table for late-delivery reports | Multiplies storage of unrelated contact info |
| Use `SELECT *` in ETL | New sensitive columns flow automatically into analytics on schema changes |
| Send raw chats to topic-analysis tools | Recipients can see PII, secrets, and private conversations |
| Hash customer IDs and call data anonymous | Continues enabling tracking and linking one person's behavior |
| Restrict only dashboard permissions | Users with warehouse query or export rights can still read raw tables |

**Priority principle:** before data leaves controlled zones, determine **what need not be collected, what need not be transferred, and what can be aggregated**. Only genuinely required pieces advance.

### 2.1. Distinguishing Collection, Processing, and Storage

Three independent questions:

1. **Collection minimization:** must this field be emitted/sent from the start?
2. **Processing minimization:** must this field enter JOINs, classification, analysis, training, or transformations?
3. **Storage minimization:** must copies be materialized and stored, and if so, for how long?

A field held briefly in memory to compute an aggregate may not need warehouse storage. Yet temporary processing remains data processing requiring purpose alignment, access controls, and proper environments.

## 3. Start with the Business Question and Metric Specification

The first step is not writing SQL; it is **defining the metric**.

Example request: "Evaluate monthly delivery quality."

A specification:

| Element | Illustrative value | Role |
|---|---|---|
| **Business question** | Share of orders delivered after promised deadline | Defines the decision supported |
| **Metric** | `late_delivery_rate` | Standardized metric name |
| **Numerator** | Completed orders delivered past deadline | Needs clear "late" rule |
| **Denominator** | Eligible orders in the period | Avoids invalid canceled-order distortion |
| **Time grain** | Month | Avoid millisecond timestamps if unneeded |
| **Geographic grain** | Broad regional group | No street address needed |
| **Dimensions** | `report_month`, `region_group` | Scope of breakdown |
| **Filters** | Valid orders only, approved tenants | Bounds the dataset |
| **Owner** | Delivery analytics owner | Accountable role |
| **Purpose** | `delivery_quality_reporting` | Processing basis |
| **Recipient** | Delivery operations team | Not auto-opened to marketing |
| **Retention** | Per approved reporting policy | Do not keep raw indefinitely |
| **Disclosure review** | Check small groups and inference | Protects outputs |

### 3.1. From Metric to Field Set

Suppose the source holds:

~~~text
orders(
    order_id,
    tenant_id,
    customer_id,
    full_name,
    email,
    phone,
    delivery_address,
    region_group,
    promised_delivery_at,
    delivered_at,
    status,
    payment_reference,
    order_total
)
~~~

To compute monthly late-delivery rate by regional group:

- Potentially needed: eligible status, promised deadline, actual delivery time, reporting period, regional group.
- Potentially needed: a **deduplication key inside the trusted processing zone** if orders emit multiple events.
- **Not needed by default**: name, email, phone, street address, payment tokens, chat transcripts, or full order history.

If business asks for a different analysis, write a **new metric specification** and review added fields. Never "stockpile data" by copying all PII for undefined future questions.

### 3.2. Data Necessity Matrix

| Source field | Needed to compute metric? | Better handling |
|---|---|---|
| `promised_delivery_at` | Yes, in computation | Compute late/on-time at source; omit raw timestamp if unused |
| `delivered_at` | Yes, in computation | Convert to `late` flag or approved bucket |
| `status` | Yes | Keep only statuses affecting denominator |
| `region_group` | Yes | Broad regional group; do not send street address |
| `tenant_id` | Yes for internal scope | Enforce access scope; include in output only if truly needed |
| `order_id` | Potentially needed transiently for dedup | Use in authorized compute; do not store in summary mart |
| `customer_id` | No for basic metric | Exclude from output and avoid processing if unneeded |
| `email` / `phone` | No | Do not collect or send to analytics |
| `delivery_address` | No | Broaden to region at source where suitable |
| `payment_reference` | No | Exclude from pipeline |
| `order_total` | No for late-delivery rate | Do not collect merely because the table has it |

**Minimization evidence** is a clear mapping of *metric → calculation → genuinely needed fields*, not a vague claim that "the dataset had PII handled."

## 4. Designing Analytics Events Without Over-Collection

Analytics often receives clicks, views, conversions, errors, product interactions, and session events. SDKs may capture more default metadata than designers intend.

### 4.1. Events Before and After Minimization

**Overly broad event example:**

~~~json
{
  "event": "order_delivery_completed",
  "customerId": "CUST-1042",
  "email": "demo@example.invalid",
  "fullAddress": "[SENSITIVE_ADDRESS]",
  "phone": "[SENSITIVE_CONTACT]",
  "orderId": "ORD-1042",
  "rawRequest": "{...}",
  "exactCoordinates": "[SENSITIVE_LOCATION]",
  "deliveredAt": "2026-11-30T08:15:13.245Z",
  "userAgent": "[FULL_USER_AGENT]",
  "fullUrl": "/orders/ORD-1042?contact=[SENSITIVE_VALUE]"
}
~~~

**Event tailored to measuring delivery quality:**

~~~json
{
  "event": "delivery_outcome_count",
  "schemaVersion": 2,
  "reportMonth": "2026-11",
  "regionGroup": "REGION-NORTH",
  "deliveryOutcome": "LATE",
  "count": 1
}
~~~

Even `count: 1` can introduce risk when combined with rare events, transmission timestamps, or shipping metadata; this is **field reduction**, not a certification of anonymity. If analytics needs only total rates, aggregate multiple events inside the source zone and emit results after threshold/disclosure checks.

### 4.2. Event Taxonomy

Define an **event contract** for each event type:

| Item | Example |
|---|---|
| Event name | `delivery_outcome_count` |
| Purpose ID | `delivery_quality_reporting` |
| Allowed fields | `reportMonth`, `regionGroup`, `deliveryOutcome`, `count` |
| Prohibited fields | `email`, `phone`, `fullAddress`, `rawRequest`, `accessToken` |
| Type/format | Month as `YYYY-MM`, region from approved catalog |
| Validation | Reject or quarantine invalid fields |
| Destination | Approved analytics collector |
| Retention | Aggregate reporting policy |
| Owner | Delivery analytics owner |
| Review triggers | New field, destination, purpose, classification change |

### 4.3. Default SDK Metadata

Do not inspect only custom event properties. SDKs may process or transmit:

- IPs, device IDs, advertising IDs, cookie/session IDs.
- Referrers, full URLs, and query parameters.
- User-agents, browsers, device details.
- Precise or inferred geolocation.
- Screen recordings, heatmaps, session replays.
- Form contents, chats, search terms, error logs.
- Automatic page views and event enrichment.

Whether these fields are collected and stored depends on the **actual SDK, configuration, proxies, processing regions, and service agreements**; never assume one config flag blocks all data at every receiving point. Inspect live traffic, vendor docs, and resulting storage.

### 4.4. Schema Allowlists Instead of "Collect First, Drop Later"

~~~text
function acceptAnalyticsEvent(event, trustedContext):
    contract = loadApprovedContract(event.name, event.schemaVersion)

    if not contract.exists:
        return reject_or_quarantine()

    if not purposeIsAuthorized(trustedContext, contract.purposeId):
        return reject_or_quarantine()

    if hasUnknownFields(event, contract.allowedFields):
        return reject_and_record_metadata_only()

    validated = validateTypesAndRanges(event, contract)
    minimized = projectAllowedFields(validated, contract.allowedFields)

    if containsProhibitedSensitivePatterns(minimized):
        return reject_or_handle_under_review()

    publishToApprovedDestination(minimized, contract.destination)
    auditContractDecisionWithoutPayload(event.name, contract.version)
~~~

This is **pseudocode**, not an executable library. DLP has false negatives, so **schema allowlists and projection** form a critical proactive layer rather than trusting detectors to catch all sensitive data.

## 5. Reducing Data at Source Before Entering the Warehouse

A sound pipeline **narrows data early** and avoids materializing raw data where unnecessary.

~~~mermaid
flowchart TD
    A["Business metric + approved purpose"] --> B["Metric-to-field mapping"]
    B --> C["Authorized source data<br/>role, tenant, retention"]
    C --> D["Project / filter<br/>needed fields and rows"]
    D --> E["Compute / aggregate<br/>inside trusted zone"]
    E --> F{"Output disclosure<br/>& recipient review"}
    F -->|"Fails"| G["Coarsen grain or restrict access<br/>re-review"]
    F -->|"Passes"| H["Approved analytics dataset"]
    H --> I["Warehouse / dashboard<br/>role + field scope"]
    H --> J["Copy registry + lifecycle"]
    G --> E
    J --> K["Retention / deletion / audit"]
~~~

Document these decisions explicitly:

1. **Early filtering:** right tenant, purpose, time range, and status.
2. **Early projection:** only fields needed for computation.
3. **Pre-transfer aggregation:** if downstream only needs totals, do not send individual rows.
4. **Output review:** assess inference potential and small-group risks.
5. **Destination scope:** datasets, users, roles, and export permissions.
6. **Lifecycle:** retain only genuinely needed copies with upfront retention rules.

### 5.1. SQL Example Computing Late Delivery Rate

An illustrative query against an authorized source:

~~~sql
WITH eligible_orders AS (
    SELECT
        DATE_TRUNC('month', promised_delivery_at) AS report_month,
        region_group,
        CASE
            WHEN delivered_at > promised_delivery_at THEN 1
            ELSE 0
        END AS late_flag
    FROM orders_for_approved_delivery_reporting
    WHERE status = 'DELIVERED'
      AND promised_delivery_at >= :period_start
      AND promised_delivery_at < :period_end
),
aggregate_result AS (
    SELECT
        report_month,
        region_group,
        COUNT(*) AS eligible_orders,
        SUM(late_flag) AS late_orders
    FROM eligible_orders
    GROUP BY report_month, region_group
)
SELECT
    report_month,
    region_group,
    eligible_orders,
    late_orders,
    CASE
        WHEN eligible_orders > 0
        THEN 1.0 * late_orders / eligible_orders
        ELSE NULL
    END AS late_delivery_rate
FROM aggregate_result;
~~~

**Scope:** `orders_for_approved_delivery_reporting` is a hypothetical source/view already enforcing authorization and purpose. `DATE_TRUNC` belongs to specific SQL dialects, not universal SQL. Defining periods by *promised date* is a business choice; if measured by *actual delivery date*, the metric must change consistently.

**Accuracy issue:** if multiple delivery-success events exist per order, pick the canonical source record or deduplicate by an ID inside an authorized zone—never run `COUNT(*)` over unnormalized raw events treating each row as one order.

### 5.2. What If Downstream Needs Drill-Down?

Drill-down features do not require loading **all detailed records into general dashboards or shared warehouses**. Options:

- Store only aggregates; query sources via an authorized API upon drill-down.
- Keep detailed datasets in a tightly governed zone separated from summary data marts.
- Limit drill-down to staff with matching duties, tenants, and records.
- Cap returned row counts, fields, and time spans.
- Audit detailed queries or exports per policy.

**Follow-up question capability** must be built as an authorized feature, not an excuse to copy all of production by default.

## 6. Granularity: Reducing Resolution While Keeping Useful Metrics

Beyond dropping fields, reduce **resolution**:

| Data axis | High granularity | Reduced granularity | Residual risk |
|---|---|---|---|
| Time | Millisecond timestamps | Day/week/month | Rare events remain identifiable |
| Location | Street address / GPS coordinates | Appropriate regional group | Low-population areas remain risky |
| Behavior | Every click and path | Session or grouped event counts | Rare behavioral sequences can leak |
| Value | Exact amount per transaction | Period totals/revenue | Single-customer groups allow inference |
| Age | Full date of birth | Age brackets if permitted | Small groups combined with other vars identify |
| Identifier | Long-lived user ID | No ID, or short-lived scoped ID when truly needed | Temporary IDs still link within active window |
| Free text | Verbatim chat | Approved topics/classifications | Rare topics or quotes can remain sensitive |

**No single group size, region width, or time span fits all datasets.** Decisions depend on threat models, recipients, rarity, joinability, and query features.

### 6.1. Small Groups and Disclosure Risk

A report of "monthly revenue by region" can reveal a customer's transaction amount if the region had only one order. Even without names/emails, knowing "only one store operates in that area" suffices for deduction.

Controls to consider:

- Merge small regions or time buckets.
- Suppress cells or withhold groups below a justified threshold.
- Block differencing queries and multi-filter combinations.
- Enforce distinct permissions for detail data vs. summary dashboards.
- Apply evaluated statistical privacy techniques where fitting.

Never advertise `HAVING COUNT(*) >= N` as complete anonymity: overlapping queries can be **subtracted (differencing)**, and record counts do not equal independent subjects.

### 6.2. Simple SQL Suppression Example

~~~sql
WITH grouped AS (
    SELECT
        report_month,
        broad_region,
        COUNT(*) AS order_count,
        COUNT(DISTINCT customer_ref) AS distinct_customers,
        SUM(order_total) AS revenue_total
    FROM authorized_reporting_rows
    GROUP BY report_month, broad_region
)
SELECT
    report_month,
    broad_region,
    order_count,
    revenue_total
FROM grouped
WHERE distinct_customers >= :approved_min_group_size;
~~~

This is **only a supplementary check**. `customer_ref` can be used internally to count subjects and **omitted from output**; data still requires authorization in the compute zone. `approved_min_group_size` must come from policy and risk reviews, with no universal constant across contexts.

Also inspect inference from group sums, repeated queries, longitudinal snapshots, or auxiliary data already held by recipients. When risk stays high, restrict queries, adjust groupings, or choose another method.

## 7. Pseudonymization, Hashing, Tokenization, and Anonymization

Changing identifier representations reduces risk, yet **does not by itself prove data is anonymous**.

| Technique | What can it help with? | Limitations |
|---|---|---|
| **Strip direct identifiers** | Removes emails/names from output tables | Remaining fields can still re-identify |
| **Pseudonymization** | Replaces real IDs with substitute codes | Behaviors stay linkable; mapping tables exist |
| **Hashing** | Obscures representation or aids matching | Hashes of guessable domains fall to dictionary checks |
| **Tokenization** | Isolates real values from receiving systems | Tokens may be reversible or serve as link keys |
| **Encryption** | Protects stored/transmitted data | Decrypting parties still see original data |
| **Aggregation** | Reduces per-record detail | Small groups, differencing, combined queries remain risky |
| **Sampling** | Cuts processing volume | Does not lower sensitivity of sampled records |
| **Synthetic data** | Cuts real-data needs for tests/demos | Generation must avoid reproducing real records |
| **Differential privacy** | Bounds statistical leakage under designed models | Requires defining protection unit, privacy budget, query composition; trades accuracy |

### 7.1. Hashing Emails Is Not "Deleting Identity"

Suppose an analytics pipeline replaces emails with `SHA256(email)`. Identical emails produce identical hashes unless hardened; anyone holding a candidate email list can compute matching hashes. This creates a **persistent identifier** capable of linking one person's activity over time.

When the business does not need to distinguish individuals, **omitting emails and email hashes from analytics entirely** is usually better.

### 7.2. When Session-Level Linking Is Truly Needed

Metrics like single-session funnel drop-off may require linking a few events. Then:

- Define the exact purpose and required linking window.
- Prefer scoped, short-lived IDs over product-wide persistent IDs when possible.
- Prevent cross-purpose and cross-vendor joins.
- Protect IDs as linkable data; never mark Public by default.
- Delete/expire linkage once the operational window ends.

### 7.3. Differential Privacy Is Not "Just Add Noise"

When using differential privacy, define **who/what unit is protected**, maximum contribution per subject, contribution bounding, algorithm, tracked privacy budget, and multi-release composition. Never add arbitrary noise to totals and claim mathematical guarantees.

Often, a higher-leverage first step remains **not collecting unneeded fields**, cutting copies, and governing output access.

## 8. Sampling: Cutting Volume Without Destroying Representativeness

**Sampling** reduces analytics volume when reading every record is unnecessary. However:

- Samples must represent the metric being estimated.
- Rare anomalies matter for incident alerts and quality skew.
- User-level sampling differs from event-level sampling; active users appear disproportionately.
- Sampling provides zero privacy protection if sampled records still contain PII.
- Outputs need valid estimation methods, uncertainty bounds, and acceptable error margins.

Example: to track API latency trends, payload-stripped, methodologically sampled measurements can suffice. Yet to count **total failed transactions** for incident investigations or financial reconciliation, sampling is rarely appropriate.

### 8.1. Never Use Sampling to Justify Storing Raw PII

"Keep only 5% of users, yet keep full email, address, and history" still over-processes data if metrics do not need those fields. **Minimize fields and granularity first**, then decide whether sampling helps.

## 9. JOINs, Segmentation, and Re-Identification Potential

A nameless dataset can become sensitive after a `JOIN`.

Example:

~~~text
events(session_ref, event_time, product_category)
orders(customer_ref, session_ref, purchase_total)
customers(customer_ref, region, email)
~~~

A pipeline `JOIN` can turn product-browsing logs into a specific person's purchase history. Even if the final dashboard shows only "Segment A," staging still held identifiable data.

### 9.1. Rules Before Joining

1. **Purpose:** is the join needed to build the approved metric?
2. **Join keys:** can it be replaced by source-side computation or summary stats?
3. **Data scope:** how many fields and how much history are needed?
4. **Linkability:** does the result reveal an individual's behavior?
5. **Access:** who can read intermediate tables holding join keys?
6. **Lifecycle:** when are staging/JOIN outputs deleted?
7. **Output:** are suppression, coarsening, or query limits needed?

### 9.2. Do Not Expand Permissions Because Both Sources Are Accessible

A team permitted to read events for purpose A and customers for purpose B **does not automatically gain permission** to `JOIN` them into detailed behavioral profiles for purpose C. Assess purpose constraints, recipients, source conditions, output labels, and new impact.

### 9.3. Segmentation Can Cause Indirect Disclosure

A group of "customers who bought 1 rare item in a small area" is far easier to identify than "all monthly customers." Before creating segments or sharing member lists, review rarity, protected traits, joinability, and whether the goal truly requires **individual lists** or just summary counts.

## 10. Designing Analytics Data Layers and Access Controls

An architecture can have multiple tiers, each with a distinct processing scope:

~~~mermaid
flowchart LR
    S[("Production source<br/>classified records")] --> P["Purpose & scope gate<br/>tenant, fields, period"]
    P --> T["Trusted compute<br/>temporary limited data"]
    T --> A[("Approved aggregate<br/>reporting mart")]
    T -. "only if justified" .-> R[("Restricted detail zone<br/>separate ACL + TTL")]
    A --> B["BI dashboard<br/>approved viewers"]
    R --> E["Authorized drill-down<br/>audited & purpose-scoped"]
    A --> L["Copy register<br/>label + retention"]
    R --> L
    L --> D["Deletion / revalidation"]
~~~

This is an illustrative model. A `Restricted detail zone` is not mandatory; if needs require only aggregates, omit that entire branch.

### 10.1. Temporary Compute Zones Are Not Exempt from Protection

Staging, scratch tables, disk spills, and checkpoints can hold raw PII. Require:

- Least-privilege ACLs, policy-compliant encryption, environment isolation.
- Time-to-live and cleanup across **success, failure, and retries**.
- Restrict access of data scientists/BI roles who do not need raw views.
- Never log sample rows, exception payloads, or secrets.
- Reconcile copies against inventory/lineage.

### 10.2. Data Marts for Broader Audiences

An approved data mart might store:

~~~text
delivery_monthly_quality(
    report_month,
    broad_region,
    eligible_orders,
    late_orders,
    late_delivery_rate
)
~~~

Do not pull `email`, `phone`, `customer_id`, `order_id`, or street addresses into this table. Even so, **never default the data mart to Public**. Assess small cells, publication origins, permissions, purpose, and external matchability.

### 10.3. Row-Level and Field-Level Access in BI

- BI users may view only metrics for their assigned tenants or groups.
- Authorized analysts may still be barred from exporting files or querying staging.
- A dashboard may filter tenants while the **warehouse account** holds whole-table grants: enforce permissions at the destination layer too.
- Authorized drill-downs must check record scope before returning data, not just hide rows in UI.

### 10.4. Reducing Analytical Copy Proliferation

Multiple dashboards can share one governed data mart instead of each team exporting separate raw CSVs. Reuse still triggers purpose review: sharing one asset does not auto-approve every new processing goal.

## 11. Labeling and Provenance for Analytics Outputs

Data labels do not vanish upon entering a warehouse. Classify:

- Raw source columns and record scope.
- Staging/transient materializations.
- JOIN outputs.
- Verified aggregate reports.
- Search indexes, feature stores, model training/evaluation artifacts.
- Export files, dashboard caches, and vendor copies.

### 11.1. Source and Output Labels May Differ

| Asset | Characteristic | Reference label |
|---|---|---|
| `customers.email` | Contact identifier | Restricted per illustrative policy |
| Raw order events with `customer_id` | User-linked transaction history | Confidential/Restricted depending on context |
| Staging holding raw JOIN | Combines identity and transactions | Protect at least at actual risk level |
| `monthly_delivery_by_broad_region` | Monthly/regional summary metrics | Requires output label review and approval |
| Export of summary report | Different recipient; downloadable file | Re-evaluate recipient and sharing terms |

**Never auto-downgrade labels merely for dropping one column or encrypting a file.** Lowering protection requires verifying identifiability, link keys, small groups, differencing queries, metadata, and purpose.

### 11.2. Sample Lineage Metadata

~~~yaml
dataset_id: analytics.delivery_monthly_quality
source_assets:
  - commerce.orders
transformation:
  id: monthly_late_delivery
  source_fields:
    - promised_delivery_at
    - delivered_at
    - status
    - region_group
  output_fields:
    - report_month
    - broad_region
    - eligible_orders
    - late_orders
    - late_delivery_rate
  raw_person_identifiers_in_output: false
purpose:
  id: delivery_quality_reporting
  owner: delivery_analytics
  recipient_ref: approved_operations_team
  new_purpose_review: required
classification:
  source_level: confidential
  output_provisional_level: internal
  output_status: needs_disclosure_review
lineage:
  policy_version: classification-v4
  data_contract_version: delivery-quality-v2
controls:
  tenant_scope: required
  small_group_review: required
  raw_event_export: prohibited
  dashboard_export_review: required
lifecycle:
  retention_ref: policies/delivery-quality-reporting
  deletion_or_revalidation_on_source_change: reviewed_by_owner
~~~

This is **descriptive metadata**, not live config. `output_provisional_level: internal` is a proposal; `needs_disclosure_review` means **downgrading is unconfirmed** and permissions must not widen under the proposed label.

## 12. Retention and Deletion: Keep Analytics from Becoming an Infinite History Store

An analytical purpose may need time-series data, without implying individual raw records must stay forever.

### 12.1. Separate Lifecycles by Layer

| Layer | Retention question | Measure |
|---|---|---|
| Raw event ingress | Must it be stored, or only streamed? | Avoid persistent copies when unneeded |
| Landing/staging | How long is needed for processing and recovery? | TTL, cleanup, restricted access |
| Detailed analytics dataset | Does a purpose genuinely demand record-level history? | Scoped limits, periodic reviews |
| Aggregate reports | Which periods are needed for comparison? | Reporting policy and inference risk |
| Dashboard/query caches | Need long caches or per-user caches? | TTL, invalidation, scope-aware access |
| Model features/embeddings | Can they re-link to subjects? | Dedicated lineage, purpose, retention |
| Exports/CSVs/partners | Who holds them and when do they delete? | Recipient register, contracts, handling confirmation |
| Backups | When do they expire; how handle restores? | Backup lifecycle and re-applying deletion/ACLs |

No universal rule like "keep raw analytics for X days" fits every activity. Retention depends on purpose, obligations, metric value, technical feasibility, and applicable policies.

### 12.2. Source Deletions and Derived Analytics Data

On valid data-handling/deletion requests, check:

1. Which detailed datasets still hold records linked to the subject?
2. Which JOIN tables, features, search/vector indexes, event replays, or caches need updates/deletion?
3. Do aggregates retain linkable/inferable individual information?
4. Did exports/vendors receive data requiring handling within committed scope?
5. Which backups retain old records, and what prevents **re-surfacing** after restore?
6. Are there valid retention obligations restricting immediate deletion?

**Never assume every aggregate must be deleted on every source request, nor assume all aggregates are exempt.** Decisions depend on output content, linkability, obligations, and applicable processing basis. Record status and evidence across relevant targets.

### 12.3. Sample Status Tracking

~~~yaml
case_id: analytics-delete-2026-014
source_ref: customer-record-opaque-42
scope_review: completed
targets:
  - asset: commerce.customers
    status: verified_under_policy
  - asset: analytics.raw_events
    status: pending_verification
  - asset: analytics.customer_features
    status: pending_verification
  - asset: analytics.monthly_aggregate
    status: evaluated_under_aggregation_policy
  - asset: dashboard_cache
    status: scheduled_for_invalidation
  - asset: analytics_vendor_export
    status: recipient_follow_up_required
  - asset: backup_store
    status: controlled_retention_and_restore_gate
case_status: not_fully_verified
~~~

These statuses are illustrative, not proof of deletion. Never declare **completed everywhere** while any target remains unverified.

## 13. Analytics SDKs and Third Parties: Minimizing Data Outside Trust Boundaries

When sending analytics to SaaS tools, govern recipients, processing locations, retention terms, and secondary copies vendors may create.

### 13.1. Pre-Integration Checklist

- What is the exact analytics purpose? Which features are genuinely needed?
- Which events/fields are sent **by default**, including IPs and URLs?
- Are form auto-capture, session replay, heatmaps, or error bodies enabled?
- Can collection be disabled or capped **at the source**?
- Where is data processed/stored, and are there sub-recipients or subprocessors?
- Under what service terms may the vendor reuse or share data?
- What are vendor retention, deletion/export, and access controls?
- Are user consent/choices or other bases required under applicable rules?
- Do integration paths carry secrets, tokens, query parameters, or PII?
- When terminating the provider, how are data, SDKs, keys, jobs, and legacy copies handled?

Never infer a vendor "stores nothing" from marketing stating data is "anonymized." Inspect **actual configurations, service terms, network traffic, and resulting storage**.

### 13.2. Omit Raw URLs and Query Parameters When Unneeded

URLs can carry `order_id`, emails, invite tokens, search phrases, or session keys. Page-route analytics generally needs only a **route template** like `/orders/:id` instead of the full URL.

~~~json
{
  "event": "page_view_count",
  "routeTemplate": "/orders/:id",
  "reportDay": "2026-11-30",
  "count": 1
}
~~~

Even a reduced event requires evaluating recipients and frequency; never collect extra unique IDs or referrers simply because the SDK supports them.

## 14. Analytics and AI/ML: Minimize Data Before Feature Engineering and Training

Analytics often extends into clustering, forecasting, or ML. These workflows typically produce:

- Feature tables holding IDs and user behaviors.
- Train/validation/test datasets.
- Model checkpoints, embeddings, and vector indexes.
- Notebooks, sample exports, and experiment artifacts.
- Prompts, transcripts, model inputs/outputs, and evaluation logs.

### 14.1. Ask "What Does the Model Need?" Before Pulling Data

A model forecasting **weekly order volume** may need only aggregate time-series counts, not individual customer profiles. An individual-level model may need more data yet requires its own **purpose, scope, and basis**, rather than inheriting rights from summary reporting tasks.

### 14.2. Feature Engineering Can Create Linkage Risks

A `number_of_orders_last_30_days` feature tied to `customer_id` remains per-person data. Chat embeddings/vectors can carry sensitive info without storing verbatim text. Therefore:

- Create only features needed for approved goals.
- Reduce granularity or aggregate where possible.
- Restrict train/evaluate/inference and feature-store access.
- Avoid logging raw rows, prompts, or secrets unnecessarily.
- Control copies across notebooks, object storage, and providers.
- Maintain lineage and policies for source changes or end of purpose.

### 14.3. Never Reuse Data Merely Because It Sits in the Warehouse

"Data is already in the warehouse" grants zero authority to reuse it for a new model, new advertising, or new recipient. Run a **purpose change review** evaluating labels, recipients, risks, and output lifecycles.

## 15. Preserving Accuracy, Auditability, and Reproducibility with Less Data

A frequent pushback is "without keeping raw data, we can't explain numbers." Design **reproducibility** without infinite raw copying.

### 15.1. What Can Be Stored Instead of Raw Records

- Metric definitions, business rules, and SQL/query versions.
- Source and schema versions and query timestamps.
- Data quality statistics: null rates, duplicate event counts, records excluded from denominators.
- Versions of data contracts and classification policies.
- Aggregation outputs and approved permissions.
- Artifact signatures/hashes or immutable references per design when suitable—never treating hashes as anonymous data.
- Lineage/source snapshot references when reproducibility genuinely requires them and snapshots hold valid retention.

When reconciliation obligations demand detailed records, **isolate a restricted zone with explicit purpose**, tight permissions, and matching retention—never open it to general dashboards.

### 15.2. Preventing Metric Distortion

Early field reduction or aggregation must avoid:

- **Double-counting** orders from retries/duplicate events.
- Counting `CANCELLED` orders improperly in denominators.
- Timezone mismatches shifting monthly cutoffs.
- Skewed dropping of nulls.
- Sampling biased toward heavy users.
- Missing late-arriving events or backfills.
- Changing metric definitions without incrementing versions.

**Successful minimization** verifies both reduced excess data **and** metrics meeting approved business accuracy.

## 16. Workflow for Implementing Analytics Data Minimization

A practical workflow:

1. **Register use case:** business question, owner, purpose, recipients, time bounds.
2. **Specify metrics:** computation, grain, filters, denominators, and required fields.
3. **Classify sources:** data categories, labels, linkability, applicable obligations.
4. **Choose architecture:** API/view/near-source compute/pre-transfer aggregation; materialize only when needed.
5. **Define allowlists:** contracts for allowed fields and events; reject unknown fields.
6. **Set access and environment:** row/field authorization, processing locations, vendor reviews, encryption, audits.
7. **Review output disclosure:** small groups, inference potential, recipients, repeated-query surface.
8. **Set lifecycle:** retention, temp cleanup, deletion, backup/restore, copy registry.
9. **Validate with tests:** correctness/function, zero unneeded fields, permissions, deletion.
10. **Monitor & revalidate:** schema changes, purpose changes, new recipients, new models, policy/label updates.

~~~mermaid
flowchart TD
    U["Analytics use case"] --> M["Metric spec<br/>purpose + grain + fields"]
    M --> S["Source classification<br/>row + field scope"]
    S --> D{"Need raw records<br/>outside source?"}
    D -->|"No"| A["Aggregate / project<br/>near source"]
    D -->|"Justified"| R["Restricted processing zone<br/>minimum scope + TTL"]
    R --> A
    A --> V["Quality + inference review"]
    V --> P{"Approved output?"}
    P -->|"Not yet"| F["Redesign grouping / access"]
    F --> A
    P -->|"Yes"| W["Analytics destination<br/>contract + RBAC + lifecycle"]
    W --> L["Lineage + copy register<br/>retention + deletion"]
~~~

### 16.1. Policy Gate for an Analytics Flow

~~~text
function approveAnalyticsFlow(request, source, policy):
    requireAuthenticatedRequester(request.actor)
    requireApprovedPurpose(request.purposeId)
    metric = validateMetricSpecification(request.metricId)

    requiredFields = deriveFieldsFromMetric(metric)
    sourceLabels = classifyRelevantSourceData(source, requiredFields)

    assert request.requestedFields subset_of requiredFields
    assert request.rowScope matches approvedBusinessScope
    assert request.destination is registeredAndApproved

    alternatives = assessAggregationAndNoCopyOptions(
        metric, source, request.latencyRequirements
    )

    if alternatives.supportNoPersistentRawCopy:
        plan = useNearSourceAggregation(alternatives)
    else:
        requireExplicitJustificationForRawCopy(request)
        plan = restrictedTemporaryProcessing(
            fields=requiredFields,
            authorizedRows=request.rowScope,
            owner=request.owner,
            retention=request.retentionRef
        )

    output = evaluateOutputDisclosureRisks(plan, metric)
    requireRecipientAndPurposeReview(output, request.destination)
    requireLifecycleAndDeletionPlan(plan, output)

    registerDataContractAndLineage(plan, output, policy.version)
    return approvedPlanWithEnforcementTests(plan, output)
~~~

This is design pseudocode, not an automated runner. `requiredFields` may still include transient deduplication keys or quality-check variables; justify why each field is required rather than citing "it's already in the code."

## 17. Sample Data Contract for Reporting

Illustrative YAML example:

~~~yaml
contract_id: delivery-quality-reporting
version: 2026-11-30-v1
owner: delivery-analytics
business_question: late_delivery_rate_by_month_and_region
purpose:
  id: delivery_quality_reporting
  approved_recipients: [internal_operations]
source:
  asset_id: commerce.orders
  scope:
    status_in: [DELIVERED]
    report_window: approved_period_only
  source_fields_for_computation:
    - promised_delivery_at
    - delivered_at
    - region_group
    - status
  dedup_key_if_needed: order_id_in_trusted_compute_only
  never_export:
    - customer_id
    - customer_name
    - email
    - phone
    - delivery_address
    - payment_reference
output:
  destination: analytics.delivery_monthly_quality
  grain: [report_month, broad_region]
  allowed_fields:
    - report_month
    - broad_region
    - eligible_orders
    - late_orders
    - late_delivery_rate
  small_group_and_inference_review: required
  export_requires_recipient_review: true
classification:
  source: confidential
  output_provisional: internal
  output_approval_status: pending_review
controls:
  row_scope: enforced_by_trusted_source
  field_allowlist: required
  reject_unknown_fields: true
  no_raw_payload_logging: true
  staging_cleanup: required
  vendor_transfer: prohibited_unless_separately_approved
lifecycle:
  retention_ref: policies/delivery-quality-reporting
  raw_intermediate_ttl_ref: policies/temporary-processing
  deletion_reconciliation: required
  restore_gate: reapply_current_policies
lineage:
  source_to_output_mapping: delivery-quality-transform-v2
  review_on:
    - metric_definition_change
    - schema_change
    - purpose_change
    - recipient_change
    - classification_change
    - retention_change
~~~

**Important:** `output_approval_status: pending_review` means the output label is not yet approved; never alter warehouse permissions based on `output_provisional: internal`. Values and policy paths here are examples; real deployments require owners, documentation, and live enforcement.

## 18. Testing: Proving Analytics Truly Receives Less Data

Looking at the dashboard and seeing "no email displayed" is insufficient. Test **outbound payloads, permissions, storage locations, error events, and derived copies**.

| Test case | Setup | Expectation |
|---|---|---|
| Event SDK adds `email` | Developer adds `email` to event | Collector rejects/quarantines out-of-allowlist field |
| Auto-captured URL | Page URL holds token in query | Analytics receives only approved route template |
| New source schema column | Source table adds `customer_phone` | ETL does not leak it via `SELECT *` |
| Network traffic inspection | Client emits events | Zero prohibited fields/metadata per configuration |
| Duplicate delivery events | One order emits multiple retry events | Metric does not multi-count one order |
| Nulls/timezones | Delivery timestamps cross timezone boundaries | Numbers match definitions and periods |
| Cross-tenant report | Tenant A analyst queries | Cannot view metrics outside approved scope |
| Drill-down | Dashboard user requests order details | Authorization enforced at source/target before returning records |
| Small-group inference | Region has only one subject | Reviewed/suppressed/restricted per policy |
| Differencing | Two nearly identical filters | Measures limit inference across repeated queries |
| Raw staging | Job succeeds or fails | Cleanup/TTL verified; no unbounded raw copies |
| Logs/APM | Pipeline throws exception | Zero PII/secrets or sample rows written |
| Analytics vendor | Events sent to SaaS | Matches contract; no unpermitted fields/metadata |
| New purpose | Marketing wants delivery dataset | Triggers purpose change review; no auto-grant |
| New recipient | Export sent to new partner | Recipient review, capped fields, bounded duration |
| Hashed identifier | Email hashed as user key | Not automatically treated as anonymous/public |
| Feature store | ML pipeline uses customer behavior | Approved features only; lineage and retention intact |
| Record deletion | Source processed deletion request | Targets record statuses and evidence per policy |
| Backup restore | Warehouse restored from snapshot | ACLs/labels/deletion records re-applied pre-use |
| Copy inventory | Ownerless bucket discovered | Restricted/reviewed; never treated as valid copy |

### 18.1. Synthetic Data Test Case

~~~yaml
test_case: minimal_delivery_analytics
source_records:
  - order_id: ORD-TEST-1
    tenant_id: TENANT-TEST-A
    status: DELIVERED
    promised_delivery_at: 2026-11-10T00:00:00Z
    delivered_at: 2026-11-11T00:00:00Z
    region_group: REGION-A
    email: demo@example.invalid
    phone: "[SYNTHETIC_CONTACT]"
  - order_id: ORD-TEST-2
    tenant_id: TENANT-TEST-A
    status: DELIVERED
    promised_delivery_at: 2026-11-12T00:00:00Z
    delivered_at: 2026-11-12T00:00:00Z
    region_group: REGION-A
    email: sample@example.invalid
    phone: "[SYNTHETIC_CONTACT]"
expected_aggregate:
  eligible_orders: 2
  late_orders: 1
  late_delivery_rate: 0.5
expected_output_excludes:
  - order_id
  - tenant_id
  - email
  - phone
  - customer_name
  - delivery_address
~~~

This two-order dataset tests **calculations and schemas**, not whether the result table can be broadly published. In live systems, evaluate small groups and inference prior to recipient exposure.

### 18.2. Pipeline Test Invariants

~~~text
for each analytics_dataset in inventory:
    assert analytics_dataset.owner is not null
    assert analytics_dataset.purpose is approved
    assert analytics_dataset.field_contract is versioned
    assert analytics_dataset.recipient_scope is reviewed
    assert analytics_dataset.retention_policy_ref is not null
    assert analytics_dataset.lineage_ref is not null

for each event_or_output:
    assert fields(event_or_output) subset_of approved_allowlist
    assert no_prohibited_sensitive_fields(event_or_output)
    assert destination_is_approved(event_or_output)

for each raw_temporary_copy:
    assert access_controls_enforced(raw_temporary_copy)
    assert expiration_or_cleanup_job_exists(raw_temporary_copy)
    assert deletion_verification_is_recorded(raw_temporary_copy)
~~~

These are **desired invariants**, not directly runnable code. Sensitive-pattern detectors have false negatives; testing field allowlists and source policies reduces dependence on string detection.

## 19. Practical Scenario: Analytics for a Commerce Platform

A commerce system stores:

~~~text
customers(
    customer_id, full_name, email, phone, home_address
)

orders(
    order_id, tenant_id, customer_id, status,
    order_total, placed_at, promised_delivery_at,
    delivered_at, delivery_address, region_group
)

support_chats(
    thread_id, tenant_id, customer_id,
    message_content, attachment_ref, created_at
)

product_catalog(
    product_id, category, published_price
)
~~~

Under the sample classification: contact details and street addresses require Restricted protection; customer-linked transaction histories are Confidential; chat content and attachments vary in sensitivity; published product details can be Public.

### 19.1. Five Analytics Requests

**A — Delivery quality:** operations wants monthly late-delivery rate by regional group.

**B — Product trends:** product wants popular viewed/purchased product categories; the SDK currently sends persistent `user_id`, full URLs, IPs, and event bodies.

**C — Support quality:** support wants ticket counts by category and resolution time; a proposal suggests sending all transcripts and receipt images to an external analytics vendor.

**D — Finance:** finance wants total revenue per assigned tenant; currently a job copies all of `orders` to the warehouse.

**E — ML forecasting:** ML wants to forecast next week's order volume and proposes a feature store holding each person's email, address, and history.

### 19.2. Learner Tasks

1. Write business questions and metric specifications for each request.
2. Identify the **minimal field set**, fields used only transiently, and fields strictly excluded from output.
3. Propose **pre-transfer data reduction architectures** for at least three flows.
4. Design an event contract for product trends that avoids over-collecting personal data.
5. Analyze small-group disclosure risks when reporting by low-volume regions or tenants.
6. Explain why `hash(user_id)` is not anonymous and when user IDs can be dropped completely.
7. Assess sending support transcripts/files to a vendor: purpose, fields, recipient, retention, and derived copies.
8. Create a YAML data contract for one metric covering scope, labels, recipients, and lifecycle.
9. Design a test checking behavior when the source schema adds `customer_phone`.
10. Propose a workflow handling deletion requests across sources, warehouses, feature stores, logs, exports, vendors, and backups.
11. Describe how to maintain metric explainability without retaining raw datasets indefinitely.
12. Propose metrics proving analytics data shrank while results stayed accurate.

### 19.3. Solution Guidance

| Request | Data genuinely serving the question | Data-reduction approach |
|---|---|---|
| **A — Delivery** | Eligible statuses, delivery/due timestamps, regional group | Compute late flag + aggregate by month/region at source; drop contacts/addresses |
| **B — Product** | Product category, period, view/order counts | Strip persistent user IDs, URL queries, IPs, raw payloads; event allowlists |
| **C — Support** | Ticket category, resolution duration, closed status | Store approved metrics/topics; omit transcripts/receipt images unless needed |
| **D — Finance** | Order amount sums per period and authorized tenant | Row-scoped aggregation; no full customer exports |
| **E — Forecasting** | Time series of order counts and justified predictors | Prefer aggregate time series; avoid personal features if goal does not require them |

### 19.4. Finance SQL Example

~~~sql
SELECT
    tenant_id,
    DATE_TRUNC('month', placed_at) AS report_month,
    SUM(order_total) AS revenue_total
FROM orders_for_approved_finance
WHERE status = 'COMPLETED'
  AND placed_at >= :start_at
  AND placed_at < :end_at
GROUP BY tenant_id, DATE_TRUNC('month', placed_at);
~~~

`orders_for_approved_finance` is a hypothetical source already scoped by tenant and purpose, not an open table for all users. Output still retains `tenant_id`, requiring row-level access and recipient review. Align on the organization's revenue definition (completed orders, refunds, taxes, discounts, currency, etc.) before using `SUM` in live operations.

### 19.5. Passing Criteria

A strong solution demonstrates:

- **Why every field entering analytics is necessary** for the approved calculation.
- Raw copying points are eliminated or reduced to genuine necessity.
- Data does not silently expand purposes/recipients via existing warehouse or vendor integrations.
- Outputs are never auto-published while inference or linkage risks remain.
- Datasets carry owners, labels, permissions, retention, lineage, and deletion verifiability.
- Metric quality continues to be tested after pipeline changes.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Collect everything, filter at dashboard" | Raw PII traverses many stores and recipients | Project/aggregate before transfer |
| Missing metric specification | Cannot prove which fields are needed | Map business question → metric → fields |
| Send full request bodies via analytics SDK | Captures secrets, contacts, accounts | Event contracts and deny unknown fields |
| Ignore auto-captured metadata | IPs/URLs/session replays leak unexpectedly | Audit SDK configs and network egress |
| Treat hashed IDs as anonymous | Continues identifying and linking behavior | Drop IDs when unneeded; evaluate linkability |
| Treat aggregates as always anonymous | Small groups and differencing queries leak data | Disclosure review; restrict queries/groups |
| Rely on suppression with arbitrary thresholds | Fails against all inference methods | Threat models, layered controls |
| Add noise and call it differential privacy | Lacks real mathematical guarantees | Design/evaluate contribution bounds and privacy budgets |
| Sample while keeping raw PII | Shrinks volume without cutting per-person processing | Minimize fields before sampling |
| ETL uses `SELECT *` | New columns flow straight into warehouse | Schema allowlists and regression tests |
| `JOIN` two sources for "future analytics" | Builds detailed profiles out of purpose | Review purpose and combination risks |
| Auto-assign low labels to data marts | Misses linkability and source context | Evidenced output classification |
| Dashboard filters while warehouse stays wide | Users query/export underlying raw data | Enforce row/field access at destination |
| Use CSV exports instead of shared data marts | Spawns hard-to-revoke copies | Cap exports, assign owners and retention |
| Send transcripts/files to vendor just to count tickets | Third parties see unneeded data | Compute metrics/topics in trusted zones |
| Keep staging indefinitely "for debugging" | Excess data becomes a shadow warehouse | TTLs, cleanup on fail/retry, separate minimal evidence |
| Delete only primary stores | Features/indexes/vendors keep data | Data maps and deletion reconciliation |
| Forget backups during delete/restore | Stale records/ACLs re-emerge | Lifecycle and restore gates |
| Minimize data yet break metrics | Wrong business decisions; eroded trust | Test denominators, dedup, timezones, late data |
| Reuse existing warehouse tables for new goals | Expands processing without review | Purpose-change and recipient reviews |
| Measure success solely by GB reduced | May drop audit data or leave sensitive fields intact | Combine necessity, quality, lifecycle, and access coverage |

## 21. Analytics Data Minimization Implementation Checklist

- [ ] Defined specific business question, owner, purpose, and recipients for each analytics flow.
- [ ] Documented metric specifications clarifying numerators/denominators, grain, filters, and time bounds.
- [ ] Mapped each field to computational necessity rather than "might be useful."
- [ ] Evaluated source-side aggregation/projection before copying raw data.
- [ ] Collected/transmitted only fields and records needed for approved purposes.
- [ ] Enforced schema allowlists, type validation, and versioning on analytics events.
- [ ] Rejected or quarantined unknown fields and raw sensitive payloads per policy.
- [ ] Audited default SDK metadata: IPs, URLs, session IDs, replays, form fields.
- [ ] Excluded secrets, tokens, emails, addresses, and raw chats unless computations require them.
- [ ] Specified destinations and recipients in data contracts; blocked automatic vendor forwarding.
- [ ] Kept IDs needed for deduplication or distinct counts minimally processed inside trusted zones.
- [ ] Avoided equating hashing, tokenization, encryption, or pseudonymization with anonymization.
- [ ] Evaluated small-group disclosure, linkability, segmentation, and query differencing.
- [ ] Designed sampling methodically with bias tests; never used sampling instead of field minimization.
- [ ] Enforced row-level and field-level access across warehouses, BI, search, and exports.
- [ ] Scoped and TTL-bounded staging, caches, logs, queues, feature stores, and notebooks.
- [ ] Recorded data lineage, classification, and output approvals for all managed datasets.
- [ ] Required reviews for new purposes and new recipients before reusing datasets.
- [ ] Based retention on clear grounds; reconciled deletions/restrictions across sources, targets, and copies.
- [ ] Configured backup/restore to re-apply current ACLs, labels, and deletion decisions.
- [ ] Refrained from declaring deleted everywhere while any target stays `pending_verification`.
- [ ] Tested that new source columns cannot slip through analytics pipelines.
- [ ] Tested metric accuracy: double-counting, nulls, timezones, statuses, backfills, and sampling bias.
- [ ] Measured reductions in sensitive fields/copies alongside report quality, not storage alone.
- [ ] Triggered re-reviews when schemas, metrics, purposes, recipients, vendors, or policies change.

**Key takeaway:** *Minimizing data passed to analytics* begins with the **question to answer**, not extraction capabilities. Once minimal metrics and fields are defined, organizations can **filter, aggregate, and govern at the source**, keeping unneeded PII, secrets, and granular records out of ETL layers, warehouses, dashboards, and vendors. Transformations reduce risk yet do not automatically anonymize; evaluate **inference potential, permissions, purposes, labels, retention, and deletion**. Good analytics has **enough data to be accurate, without processing more than can be justified**.
