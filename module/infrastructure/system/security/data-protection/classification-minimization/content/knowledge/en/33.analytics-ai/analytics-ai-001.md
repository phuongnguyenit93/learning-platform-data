# Analytics purpose — Defining and limiting the purpose of analytics data use

## 1. What is an analytics purpose?

An **analytics purpose** is a **specific, defined, and governed purpose** for which an organization uses data to produce statistics, reports, metrics, forecasts, or insights to support a decision or process. An analytics purpose must not be understood merely as a generic label `analytics`: “counting late deliveries to improve operations” is fundamentally different from “building an individual preference profile for ad targeting,” even though both use order data.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson connects directly to knowledge on **data inventory, classification, data labeling, purpose limitation, data minimization, masking, retention, deletion, and copy protection**. The goal is to prevent data that has entered an analytics repository from becoming “data reused for everything” without boundaries.

A good analytics purpose answers:

1. **What is the business question?** For example: “What is the weekly on-time delivery rate?”
2. **Who is accountable and who uses the results?** The logistics operations team and authorized dashboard readers.
3. **Which decision depends on the result?** Courier dispatch or SLA improvement.
4. **What is the minimum data required?** Delivery status, timestamps, service type, coarse region.
5. **To what granularity?** Aggregated by week/region; no individual profiles needed.
6. **What are the subject, tenant, time, and storage-location scopes?**
7. **What are the processing basis and applicable conditions?** Must be reviewed against the actual legal/policy context, not inferred merely from the “analytics” label.
8. **Are the recipients permitted to receive this type of data?** Internal BI or an external vendor.
9. **How long are the data and outputs retained?** Is there a revocation/deletion decision mechanism?
10. **How will purpose changes be approved and tested?**

### 1.1. Distinguishing an analytics question from a qualifying purpose

A request to “put all customer events into the lake for future exploration” does not describe a specific purpose. It does not specify the insight to be generated, fields, time period, recipients, or retention. Similarly, “growth,” “AI,” or “data science” are too broad to serve as access rights to every data source.

By contrast, `on_time_delivery_measurement` is a testable purpose code: it extracts only the fields needed to measure promised and actual delivery times, uses aggregated outputs, and has an owner and a time bound.

### 1.2. Learning outcomes

After this lesson, learners can:

- Distinguish **purpose**, **processing basis/authorization**, **analytics technique**, **data contract**, **metric**, and **output recipient**.
- Write measurable analytics purposes with scope and change conditions.
- Build a matrix of **purpose × dataset × field × grain × time × recipient × retention**.
- Detect **secondary use/purpose creep** when data moves into a warehouse, BI, SDK, AI, or model training.
- Design purpose declarations across data inventory, lineage, access policy, and event contracts.
- Choose projection, aggregation, suppression, sampling, or pseudonymization appropriate to risk.
- Govern data reuse, consent/preference where applicable, policy changes, and downstream copies.
- Design tests, audits, and reviews for purpose enforcement in multi-tenant environments.

## 2. Why does analytics need a dedicated purpose?

Analytics systems tend to retain and combine data from multiple sources. Centralized storage introduces three major risks:

**First, data use scope expands.** A delivery address collected to fulfill an order does not mean detailed addresses can be used to infer income, behavior, or send advertisements. Moving data into a data lake does not “reset” the original purpose.

**Second, granularity exceeds need.** A dashboard may only need weekly order totals, yet the pipeline stores email, name, address, ticket contents, and payment reference in a raw fact table and grants broad access to analysts.

**Third, data is over-replicated.** Events pass through SDKs, message queues, ETL staging, bronze/silver/gold layers, BI extracts, notebooks, AI feature stores, and file exports; each copy has different retention and recipients.

### 2.1. Example: three requests using the same order data

| Request | Purpose | Minimum unit of analysis | Unneeded data |
|---|---|---|---|
| Track on-time deliveries | Service operations | Coarse region × week × delivery type | Email, phone number, exact street address |
| Reconcile monthly revenue | Financial reporting | Month × currency × status | Chat contents, product browsing history |
| Analyze individual preferences | Personalization/marketing | May require subject-level data | Cannot inherit authorization from the two purposes above |

The same data source does not imply the same conditions of use. The third purpose may require additional assessment of necessity, processing basis, transparency, right to object, and impact on data subjects. This lesson does **not** assume a single legal basis or consent mechanism applies universally everywhere.

### 2.2. Analytics outputs can also be sensitive

An aggregated chart can still leak information if a group is very small, for example “only one customer in a rare postal code bought a special item.” **Outputs must also be classified**, not just sources. Removing names is insufficient if information can still be linked or re-identified.

### 2.3. Optimize decisions, do not maximize data

Do not measure the quality of an analytics program by the terabytes collected. An output with 12 summary rows can solve an operational problem better than a dump of 2 million profiles. Prioritize **the question to answer, the data truly needed, and metric correctness**.

## 3. How do purpose, lawful basis, consent, and policy differ?

In system design, these concepts are related but do not replace one another.

| Concept | Question it answers | Example |
|---|---|---|
| **Purpose** | What is the data used for? | Measuring delivery SLA |
| **Basis/authorization** | What condition/basis permits the processing? | Determined via applicable legal/privacy review |
| **Collection notice/transparency** | What is the subject informed of, and when? | Notice of service-measurement purpose |
| **Consent/preference** | Is there a choice/consent to respect where applicable? | `optional_analytics` disabled |
| **Data contract** | Which assets, fields, grain, and outputs are transferred? | `delivery_status`, `promised_at`, `delivered_at` |
| **Access policy** | Who may process/download outputs within which scope? | BI analyst scoped to tenant |
| **Retention policy** | When do raw/aggregate/feature assets expire? | Reference to policy registry |
| **Data classification** | What level of protection does the data require? | Confidential/Restricted |

### 3.1. Do not use a single “consented” flag in place of all conditions

A consent signal, if used, only has meaning within the **scope and purpose** attached to it, at the time of collection, and under actual requirements. It does not automatically grant permission to retain all copies indefinitely, send data to a new vendor, or use raw data for model training.

Similarly, one must not state as a universal rule that “analytics always requires consent” or “internal analytics never requires consent.” One must evaluate **law, policy, data type, subject expectations, transparency, rights, and risk** in context.

### 3.2. Consent/preferences in operations

If a use case depends on user-choice signals, the pipeline must verify the current signal and applicable scope. A user changing preferences can affect **future** collection, already-collected data, and downstream uses according to approved rules; do not assume every type of telemetry shares the same semantics.

### 3.3. Compatible purposes or wholly new ones?

A secondary analytics request must be evaluated against authoritative criteria/policy frameworks: relationship to the original purpose, subject expectations, data type, potential consequences, safeguards, and processing basis. Do not treat **same team**, **same vendor**, or **already in the warehouse** as automatic proof that a new purpose is permitted.

## 4. Writing a clear, testable purpose statement

A purpose statement should be specific enough to be used to allow or deny a query and a data share.

### 4.1. Statement template

> “Analyze [metric/decision] for [process/unit] using [necessary asset/category] at [grain] granularity over [time scope], delivering only [output/recipients], retained [per policy], excluding [other uses].”

Example:

> “Measure weekly on-time delivery rate by service region to improve logistics resource allocation; use delivery timestamps and statuses for orders within authorized tenants; output aggregated rates and group counts to the operations team; do not use email, chat contents, payment references, or personalized advertising; retention per operational statistics policy.”

### 4.2. Purpose anti-patterns

| Overbroad purpose | Why it falls short | How to clarify |
|---|---|---|
| “Analytics” | No question, field, or recipient | “Measure weekly checkout completion rate” |
| “AI improvement” | Unclear whether training, inference, or evaluation | “Evaluate ticket classifier accuracy using synthetic/approved dataset” |
| “Product growth” | Unclear which tracking | “Measure onboarding completion rate across permitted sessions” |
| “Customer intelligence” | Risk of profiling beyond expectations | Define each use case with legal/privacy review |
| “Future research” | No time or scope bound | Create a specific request when research arises |
| “Fraud/marketing/general” | Conflates purposes with different conditions | Separate purpose IDs, contracts, decisions |

### 4.3. A purpose must have an owner

A data analyst or product team may propose a purpose; the data owner is accountable for the data, privacy/legal/security review the necessary conditions, and the platform owner enforces the policy. A user-entered free-text field **is not an approval**.

## 5. Purpose registry — a catalog of purposes with a lifecycle

A **purpose registry** is a structured source recording the exact currently approved purposes, required assets/fields, recipients, expiry/review triggers, and prohibited reuses.

### 5.1. Illustrative YAML

~~~yaml
analytics_purpose:
  purpose_id: delivery_sla_weekly
  version: 2
  status: approved
  name: Measure weekly on-time delivery rate
  business_question: What is the weekly on-time completion rate by region?
  decision_supported: allocate_logistics_capacity
  purpose_owner: logistics-operations
  data_owner: commerce-data-governance
  legal_privacy_assessment_ref: review/delivery-sla-v2
  review_status: approved_for_described_scope

  source_assets:
    - asset_ref: commerce.shipments
      fields:
        - tenant_id
        - shipment_id
        - promised_delivery_at
        - actual_delivery_at
        - shipment_status
        - service_region_code
      query_filter_ref: policies/authorized-tenant-scope
  categories:
    - service_timestamps
    - shipment_status

  processing:
    aggregation_grain: tenant_week_service_region
    prohibit_row_level_publication: true
    small_group_disclosure_review: required
    use_raw_identifier_only_for_deduplication: true

  recipients:
    internal:
      - approved_logistics_bi_workspace
    external: none

  prohibited_secondary_uses:
    - individualized_ad_targeting
    - unapproved_model_training
    - raw_contact_enrichment

  lifecycle:
    raw_staging_retention_ref: policies/logistics-raw-stage
    aggregated_output_retention_ref: policies/logistics-weekly-metrics
    export_policy_ref: policies/analytics-aggregate-export

  enforcement:
    authorization_policy_ref: policies/delivery-sla-analytics
    data_contract_ref: contracts/delivery-sla-v2
    owner_approval_ref: approvals/delivery-sla-v2
    strict_field_allowlist: true
    recipient_allowlist: true

  review_on:
    - new_data_field
    - new_recipient_or_vendor
    - aggregation_grain_changed
    - change_to_source_classification
    - consent_or_preference_requirement_changed
    - proposed_training_or_profiling
    - retention_or_region_changed
~~~

This is an **illustrative DSL**, not a configuration that automatically takes effect in every system. `review_status: approved` must be linked to a trusted approval source; a client or notebook must not self-populate it and gain data read access.

### 5.2. Versioning and effective time

An approved v1 purpose does not automatically cover new fields or recipients in v2. Query jobs, SDK events, data contracts, and model pipelines must know the `purpose_id` and version in effect at processing time. A job running under v1 may need re-evaluation if policy/retention/labels change.

### 5.3. Purpose lifecycle states

~~~text
DRAFT
  -> UNDER_REVIEW
  -> APPROVED
  -> ACTIVE
  -> SUSPENDED
  -> RETIRED

Changes:
  APPROVED v1 -> CHANGE_REVIEW -> APPROVED v2
  or REJECTED / REQUIRES_NEW_PURPOSE
~~~

`RETIRED` must lead to stopping collection/reprocessing under that purpose, checking copies, and executing disposition per policy. It does not automatically mean all raw/aggregate data has been deleted.

## 6. Data necessity matrix by analytics purpose

Before writing ETL, specify **which metric formula or control each field contributes to**. A column permitted for operational reading is not by default needed for analytics.

Suppose an order table has:

~~~text
orders(
  order_id, tenant_id, customer_id, customer_name,
  email, phone, delivery_address,
  order_total, currency, status, completed_at,
  payment_reference, negotiated_discount,
  support_note, raw_debug_payload
)
~~~

Purpose: `monthly_revenue_reconciliation`, producing total completed order revenue by month and currency.

| Field | Used for purpose? | How handled |
|---|---|---|
| `tenant_id` | Yes — scopes data per authorization | Used in trusted filter |
| `completed_at` | Yes — reporting month | Converted to month grain |
| `order_total` | Yes — total amount | Aggregated |
| `currency` | Yes — currency type | Kept in output |
| `status` | Yes — filters completed orders | Filtered |
| `order_id` | Possibly needed — dedupe/count | Controlled use in compute, not output raw |
| `customer_id` | No for this report | Not selected |
| `customer_name`, `email`, `phone` | No | Not selected |
| `delivery_address` | No | Not selected |
| `payment_reference` | No | Not selected |
| `negotiated_discount` | No under current definition | Review if metric changes |
| `support_note`, `raw_debug_payload` | No | Not selected |

### 6.1. Source rows scanned vs. data disclosed

A query may read many rows to compute totals; **source rows processed** does not equal **output rows** or **number of subjects disclosed**. Source processing permissions and retention of intermediates must still be managed.

### 6.2. Do not use `SELECT *` to save design effort

A pipeline using a wildcard can automatically ingest a newly added `identity_document` column when the source schema changes. Use explicit projections and schema drift checks; unknown columns must not enter bronze, warehouse, feature store, or BI “by default.”

### 6.3. Necessity must consider time scope

A last-month SLA analysis may not need all history since system launch. Collection/lookback windows and retention of raw vs. aggregate data must each have their own justification. Do not retain 10 years of raw data merely because a dashboard displays 10 years of aggregates.

## 7. Data-flow mapping: what copies does analytics create?

~~~mermaid
flowchart TD
  A["Transactional application<br/>within source purpose"] --> B["Event producer / ETL<br/>allowlist and purpose tag"]
  B --> C{"Current purpose and<br/>conditions valid?"}
  C -->|"No"| X["Do not transfer data<br/>minimal audit metadata"]
  C -->|"Yes"| D["Restricted ingestion / staging<br/>short TTL and access controls"]
  D --> E["Purpose-scoped transform<br/>filter, project, aggregate"]
  E --> F["Approved analytic dataset<br/>label, lineage, retention"]
  F --> G["BI / dashboard<br/>authorized viewers"]
  F --> H["Approved export / recipient<br/>policy gate"]
  F --> I["AI / feature pipeline<br/>new scope review when required"]
  G --> J["Output classification<br/>small-group disclosure review"]
  H --> J
  I --> J
  D -.-> K["Copy inventory + deletion lineage"]
  F -.-> K
  J -.-> K
~~~

### 7.1. Control placement points

- **Collection:** do not emit unneeded or unauthorized events/fields.
- **Ingestion:** validate source, purpose, and contract; avoid “raw dump by default.”
- **Transformation:** apply tenant/field/row scoping and business filters before creating large copies.
- **Storage:** labels, keys, ACLs, TTL, retention, and lineage for raw/derived assets.
- **Query:** viewers must have purpose/asset/tenant/grain authorization.
- **Export/recipient:** download and sharing rights separated from view rights.
- **AI reuse:** training, embedding, profiling, and inference require separate assessment.
- **Deletion/restriction:** applied across source and linked copies within scope of responsibility.

### 7.2. Bronze/silver/gold are not exemption boundaries

In a medallion architecture, a bronze layer holding raw events can be more sensitive than gold aggregates. Just because “bronze is temporary” does not mean it needs no purpose, encryption, retention, deletion, or vendor access review. Nor do silver/gold automatically become anonymous if they contain linkable IDs.

### 7.3. Analytics event payloads can be personal data

A `checkout_completed` event may carry `session_id`, a stable user ID, IP, device info, timestamp, and basket details. These fields can link to an individual even without name/email. Design collection based on **purpose** and data classification, not on the assumption that “telemetry is not PII.”

## 8. Classifying analytics purposes into distinct use cases

| Illustrative Purpose ID | Business goal | Minimum data | Review points |
|---|---|---|---|
| `delivery_sla_weekly` | Improve delivery operations | Delivery timestamps, status, coarse region | Small groups, vendor/tenant |
| `checkout_funnel_aggregate` | Improve user experience | Funnel step, appropriate session/group counts | Session linkability and preference |
| `capacity_forecasting` | Forecast infrastructure demand | Total load, traffic categories | IP/URL/tokens in raw telemetry |
| `billing_reconciliation` | Financial reconciliation | Order refs and amounts, then aggregated | Business retention and access |
| `fraud_pattern_review` | Fraud risk analysis | Fields approved for detection | False positives, sensitive profiling, review |
| `customer_support_quality` | Support quality | Issue group labels/aggregates | Raw chats containing multi-person data |
| `feature_adoption_metrics` | Measure feature usage | Minimal event frequency | Unnecessary user-level tracking |
| `personalized_recommendations` | Personalized suggestions | Subject-approved features | Profiling, choice/conditions |
| `marketing_attribution` | Measure campaign effectiveness | Valid campaign events | Third-party SDK/cross-context |
| `model_evaluation` | Evaluate AI | Approved synthetic/de-identified/test data | Label provenance, leakage, and retention |
| `model_training` | Train/update AI | Data/feature sets meeting specific conditions | New purpose, provider, model artifacts |

A purpose name does not replace review. For example, `fraud_pattern_review` may be legitimate within one workflow, yet does not permit using sensitive financial details to rank customers for advertising.

## 9. Purpose-aware collection: restricting right at the SDK and event producer

### 9.1. Do not send “full context” by default

An analytics SDK may automatically capture user ID, device ID, URL, query string, IP, screen name, or payloads. Do not assume an SDK only sends the fields a developer sees in `track()`. Evaluate **auto-collection**, privacy configuration, ingestion destination, consent/preference mode, and vendor processing.

### 9.2. Illustrative event contract

~~~yaml
analytics_event_contract:
  event_type: checkout_step_completed
  version: 1
  purpose_id: checkout_funnel_aggregate
  owner: product-analytics
  required_fields:
    - step_code
    - event_time_bucket
    - approved_tenant_scope_ref
  optional_fields:
    - coarse_client_platform
    - experiment_cohort_ref
  prohibited_fields:
    - full_name
    - email
    - phone
    - access_token
    - raw_url_query
    - payment_card_data
    - full_basket_contents
    - free_text_comments
  identity:
    persistent_individual_id: not_required_for_aggregate_use_case
    anonymous_or_ephemeral_ref: only_if_needed_and_reviewed
  schema:
    reject_unknown_fields: true
    no_arbitrary_properties_map: true
  lifecycle:
    ingestion_ttl_ref: policies/checkout-events
    aggregate_retention_ref: policies/checkout-funnel
  recipient:
    approved_analytics_workspace_only: true
~~~

### 9.3. Metadata and timestamps can re-identify

An event without a user ID can still be linked via precise timestamps, location, device fingerprint, and rare behavioral sequences. Reduce resolution and dimensionality when sufficient for the metric; do not claim “anonymous” merely by omitting email.

### 9.4. Do not trust client-sent preference signals without verification

The client may report choice state through the appropriate flow, but the server must **interpret verified signals per policy**, scope, and timing. Do not treat client-declared `purpose=fraud` or `consent=true` as a key unlocking warehouse jobs.

## 10. Purpose-aware access control: purpose must be enforced, not just declared

A query containing `WHERE purpose='approved'` is insufficient if `purpose` is a caller-supplied parameter. The system must bind **actor/workload + action + data asset + tenant/row/field + purpose ID/version + recipient + retention** to an authorization decision obtained from a trusted source.

### 10.1. Condition matrix for an analytics job

| Dimension | Question | Decision source |
|---|---|---|
| Actor/workload | Which job, and who is accountable? | Service identity, approved job owner |
| Action | Read, transform, train, export, or share? | Action permission by purpose |
| Asset | Which table, stream, feature, or file? | Data catalog and authorization |
| Classification | What are the source and output labels? | Label registry + validation |
| Row scope | Which tenant/cohort/period? | Trusted dataset policy |
| Field scope | Which columns are truly needed? | Versioned data contract |
| Purpose | Is the purpose approved and still active? | Purpose registry + evidence |
| Recipient | Which BI workspace/model/vendor? | Recipient approval |
| Time scope | Which period queried, and is retention valid? | Approved window and policy |
| Consent/preference | Are required conditions still valid if applicable? | Trusted signal service |
| Volume/export | Does it exceed budget or alter grain? | Cumulative quota/output policy |
| Legal/hold | Are there restrictions or exceptions? | Current policy registry |

### 10.2. Authorization contract is a versioned binding

~~~text
allowed = authorize(
  actor=trusted_service_identity,
  action="analytics.aggregate",
  asset="commerce.shipments",
  tenant_scope=resolved_authorized_tenants,
  row_scope=approved_reporting_period,
  fields=purpose_contract.allowed_fields,
  purpose=purpose_registry.active_version("delivery_sla_weekly"),
  recipient=approved_bi_workspace
)

if not allowed:
    deny_before_query_and_record_minimal_security_event()
~~~

This is pseudocode. A notebook must not self-label `approved_purpose` and execute under a warehouse superuser. When a purpose is suspended, a role revoked, or a contract changed, scheduled jobs must be re-evaluated.

### 10.3. RBAC, ABAC, and purpose-based policies

- **RBAC:** which datasets/views an analyst group or service may access.
- **ABAC:** data classification, purpose, recipient, tenant, time, and environment.
- **ReBAC/row relationships:** which organizational units/assignments the actor may view records for.
- **Purpose-based controls:** a dataset may allow only a specific processing group, prohibiting raw export or model training.
- **Separation of duties:** the person declaring a purpose does not self-approve opening data access in sensitive use cases.

These layers complement one another. `FinanceAnalyst` does not automatically have permission to read every table containing customer personal data.

### 10.4. Purpose claims must resist self-assertion

Internal tokens/claims may carry a purpose code or approved case ref, but the issuer must be trusted, signed/verified, and checked for effective period/actor/asset. **Do not trust request headers such as `X-Analytics-Purpose: anything`** added by a client or script to bypass policy.

## 11. Practical SQL: aggregate at source instead of pushing raw data

An analytics purpose can be implemented as a **view/query with the exact grain and field set**, instead of copying the entire table to a lake before filtering.

### 11.1. Assumed data source

~~~sql
-- Illustrative schema, not a directly runnable migration.
CREATE TABLE shipments (
    shipment_id         BIGINT,
    tenant_id           BIGINT,
    order_id            BIGINT,
    service_region_code TEXT,
    promised_at         TIMESTAMPTZ,
    delivered_at        TIMESTAMPTZ,
    status              TEXT,
    customer_email      TEXT,
    delivery_address    TEXT
);
~~~

Purpose `delivery_sla_weekly` only needs to measure on-time delivery by week/region. Email and exact address are not needed.

### 11.2. Illustrative PostgreSQL SQL

~~~sql
WITH eligible_shipments AS (
    SELECT
        shipment_id,
        date_trunc('week', delivered_at) AS delivery_week,
        service_region_code,
        (delivered_at <= promised_at) AS on_time
    FROM shipments
    WHERE tenant_id = :trusted_tenant_id
      AND status = 'DELIVERED'
      AND delivered_at >= :approved_period_start
      AND delivered_at < :approved_period_end
      AND promised_at IS NOT NULL
      AND delivered_at IS NOT NULL
)
SELECT
    delivery_week,
    service_region_code,
    COUNT(DISTINCT shipment_id) AS shipment_count,
    COUNT(DISTINCT shipment_id)
        FILTER (WHERE on_time) AS on_time_count
FROM eligible_shipments
GROUP BY delivery_week, service_region_code
ORDER BY delivery_week, service_region_code;
~~~

These conditions are illustrative only. The business must define how SLA is measured across timezone conversions, redeliveries, returns, partial deliveries, destination timezones, promised dates, and completion states. Business-incorrect metrics can still drive bad decisions even when data is maximally minimized.

### 11.3. What to verify

- `:trusted_tenant_id` comes from authorization, not arbitrary input.
- Source permissions may be enforced by views/RLS, scoped service identity, or a policy engine.
- `COUNT(DISTINCT shipment_id)` relies on the proper grain; do not use `DISTINCT` blindly to patch JOIN bugs.
- If small-group outputs allow individual inference, suppression/generalization/review is required.
- No email/address appears in SELECT or intermediate exports.
- The query uses only the needed time window; do not create an unbounded raw historical dataset.
- BI users must not have permissions to bypass the aggregate view to the base table.

### 11.4. Separate compute metadata from disclosure

Source rows scanned or bytes processed can be logged for cost control without logging raw rows. Output disclosure audits should record **output schema, count, classification, recipient, and purpose**. Do not equate “processed=2 million rows” with “2 million records exported.”

## 12. Analytics warehouse, data marts, and semantic layer

### 12.1. Datasets serving a specific purpose

Instead of a single `all_customer_data` table for all analysts, consider:

~~~text
Operational sources
  -> restricted ingestion with purpose review
  -> purpose-scoped model / validated data contract
  -> delivery_sla_weekly_aggregates
  -> finance_monthly_aggregates
  -> approved BI semantic layer
~~~

Each data mart requires an owner, labels, access, lineage, retention, and an output contract. A warehouse may store raw sources for a specific use case, but that must not serve as automatic permission for every secondary use.

### 12.2. Row-level, column-level, and purpose scoping

- Row-level security (RLS) or trusted filters restricting tenants/cohorts.
- Column-level controls or approved views retaining only fields matching the purpose.
- Metric/grain definitions in the semantic layer reducing raw drill-through.
- Separate permissions for `view_aggregate`, `download_underlying_data`, `share_external`, and `train_model`.
- Query result caches, BI extracts, and scheduled reports assessed as linkable copies.

Do not treat a UI filter as sufficient control if a backend service role still reads the full table and returns raw data on another endpoint.

### 12.3. Preventing schema drift and permission drift

When upstream adds `customer_income_band`, pipelines must not silently propagate the new field merely due to `SELECT *`. When an analyst team is granted an additional role, review the new assets/outputs that role can combine, especially in multi-tenant systems. **Purpose registry and contract versions must be used in CI/CD and runtime, not merely as documentation.**

### 12.4. Data lineage must state processing purpose

Ideal lineage flow:

~~~text
commerce.shipments.status
  -> delivery_etl_v2 (purpose: delivery_sla_weekly)
  -> weekly_region_delivery_metrics
  -> logistics_bi_view
  -> logistics_approved_report
~~~

Lineage must be sufficient to trace which fields enter which outputs and downstream copies when a purpose is retired or a deletion request arrives. Personal contents need not be stored in lineage; field/asset/opaque refs and policy metadata are enough when sufficient.

## 13. BI dashboards and permissions on data behind charts

A dashboard displaying only regional totals may still have an **“Export underlying records”** button returning full source rows. That is a significant change in disclosure level, not the same operation as reading a report.

### 13.1. Access levels

| Level | Purpose | Permissions and controls |
|---|---|---|
| View aggregate | View approved KPIs/metrics | View only, small-group review |
| Drill by approved dimension | Compare week/region/service type | Restrict dimensions, avoid re-identification |
| View row-level details | Investigate a valid cohort | Row/field scope, purpose/case |
| Download underlying data | Create a copy of records | Export permission, budget, recipient |
| Share dashboard externally | Allow external recipients to view | Recipient/data contract review |
| Export to CSV/XLSX | Create easily distributed files | Minimal fields, format scanning, retention |
| Connect BI to external app | Ongoing data synchronization | Vendor contract, secondary use check |

### 13.2. Dashboard privacy is not just hiding columns

An analyst can group by many detailed dimensions and filter down to a single individual even when names are removed. Review cardinality, practical differencing attacks, complementary suppression, and small groups. Do not declare a threshold like `COUNT >= 5` a universal anonymity guarantee.

### 13.3. Saved extracts and scheduled reports

A BI extract can persist outside the warehouse as a cache or local download. Purpose and retention must follow the **artifact and recipient**, not stop at the SQL view. Scheduled reports require review of owner, audience, expiration, and field changes, plus a sunset mechanism when the purpose ends.

## 14. When to use sampling, aggregation, pseudonymization, and anonymization?

These techniques serve different levels of data reduction. Choose based on purpose, re-identification risk, and statistical accuracy requirements.

| Technique | Useful when | Limitations |
|---|---|---|
| **Projection** | Only a few columns are needed | Can still be personal data |
| **Row filtering** | Only a period/tenant/cohort is needed | Cohort may be an individual |
| **Aggregation** | Only sums/counts/rates are needed | Small groups and multiple queries can infer individuals |
| **Bucketing/generalization** | Exact location/time is unnecessary | Can reduce precision |
| **Sampling** | Statistical estimates suffice | Bias, rare groups, still contains personal data |
| **Suppression** | Small/identifiable groups | Totals arithmetic can deduce hidden values |
| **Pseudonymization** | Temporary record linkage needed while reducing direct identifiers | Mappings/persistent IDs remain linkable |
| **Tokenization** | Replace values with governed tokens | Token vault has access/retention requirements |
| **Differential privacy** | Statistics require model-based inference risk bounds | Requires privacy budget, utility, composition design |
| **Anonymization review** | Need conclusion on reduced identifiability | Depends on attack model, auxiliary data, and context |

### 14.1. Hashing does not automatically make PII anonymous

An email after SHA-256 can be guessed via dictionaries of common values, and a stable hash still links sessions. HMAC with a secret can reduce direct guessing in some designs, but while the key exists the system retains linkability; using hash/HMAC requires purpose and key lifecycle management, never claiming full anonymity by itself.

### 14.2. Differential privacy is not arbitrary noise addition

A DP mechanism requires defining adjacency, privacy loss parameters (e.g., epsilon/delta depending on framework), composition across queries, and utility validation; one cannot add a few random numbers and claim a privacy guarantee. If the organization lacks the capability to validate the method, aggregation/generalization and review are options to evaluate per use case.

### 14.3. Accuracy and fairness remain important

Minimization does not mean distorting metrics. Sampling that under-represents minority groups can skew conclusions; excessive suppression can eliminate the ability to evaluate service quality. Balance utility, bias, and risk, with decisions documented per purpose.

## 15. Purpose creep: detecting and preventing purpose drift

**Purpose creep** occurs when data is used progressively more broadly than the defined purpose without proper review/authorization.

### 15.1. Common forms

1. **Field creep:** adding address/phone to events just because the SDK supports it.
2. **Granularity creep:** shifting from regional/weekly KPIs to per-person/per-minute behavior.
3. **Temporal creep:** expanding from 30 days of data to full history.
4. **Recipient creep:** moving from internal BI to an ad network/vendor.
5. **Feature creep:** using support data to build marketing profiles.
6. **Model creep:** an analytics dataset used as an AI training set without review.
7. **Retention creep:** raw staging not deleted when the job completes.
8. **Tenant creep:** using a broad role to analyze multi-tenant data.
9. **Join creep:** combining datasets in ways that increase identity inference.
10. **Decision creep:** statistical reports turning into automated decisions affecting individuals.

### 15.2. Change-impact checklist

| Change | Questions to re-ask |
|---|---|
| Add field | Is the field necessary for the metric and within purpose? |
| Change metric | Does it alter data usage or introduce profiling? |
| Add recipient | Are sharing conditions, vendor, region, and retention still valid? |
| Use raw warehouse | Is there separate entitlement and right fields/rows/grain? |
| Increase retention | Do the new basis, risk, and backups remain appropriate? |
| Shift to AI training | Is this a new purpose; how are training copies/model artifacts governed? |
| Add user-level dashboard | Does this shift from aggregate to profiling? |
| Change SDK | Did auto-collection, subprocessors, or event destinations change? |
| Link datasets | What are the identity linkage and group inference risks? |
| Consent/preference change | Which active scopes or copies are affected? |

### 15.3. Do not “retroactively legitimize” misuse

A query that has already sent data to an external recipient before requesting approval is not equivalent to a pre-transfer check. Conduct impact assessment, containment, copy inventory, remediation, and process fixes; do not merely edit the purpose registry to cover history.

## 16. AI is a distinct purpose from default analytics

“Use for AI” is not a blanket right to take all data. Distinguish:

| AI activity | Usable data | Purpose issues |
|---|---|---|
| Prompt inference | Minimal context serving the request | Caller, provider, retention, tool outputs |
| RAG indexing | Documents/chunks for retrieval | Document source, permissions, copies |
| Embeddings | Linkable derived text/features | Lineage, vector metadata, purpose |
| Model evaluation | Labeled test examples, synthetic where suitable | Data rights, annotation, evaluation outputs |
| Model training/fine-tuning | Training examples | Dedicated purpose, provenance, model lifecycle |
| Feature engineering | Per-user/tenant feature vectors | Profiling, inference, reuse |
| Fraud prediction | Indicators for approved use case | False positives, fairness, sensitive features |
| Recommendation systems | Permitted preferences/behavioral features | Personalization scope, recipient, user choices |
| AI analytics summary | Aggregate reports | Prompt leakage, provider processing, citation/grounding |

### 16.1. Analytics inputs are not automatically permitted as training data

A warehouse holding historical customer events to compute checkout rates does not automatically permit copying those events into a fine-tuning set. Training can create **new copies with different lifecycles**; models may memorize training content, and deleting source records does not automatically remove influence from model weights.

### 16.2. Prompts and tool responses are still data transfers

An AI tool authorized to summarize order completion rates does not need 20,000 contact profiles. Prefer scoped aggregates/query results rather than inserting raw customer JSON into context. Prompt bodies, provider logs, RAG caches, evaluations, and traces are also recipients/copies requiring governance.

### 16.3. RAG does not automatically enforce source permissions

A document index or vector store must store/check ACLs, tenant/purpose tags, and permission changes. A user authorized to query a chatbot must not automatically pull documents outside their assignment. If a document is deleted/restricted, raw chunks, embeddings, metadata, caches, exports, and restore snapshots must be assessed under deletion policy, not just deleting a single vector record.

### 16.4. Decision impact on individuals

An operational aggregate table differs from a model classifying or ranking individual customers. When outputs affect individuals, conduct appropriate review of risk, accuracy, fairness, explanation/appeal where applicable, and output purpose; do not infer that having an analytics dataset permits using it as an automated decision system.

## 17. Third-party analytics, SDKs, and data recipients

### 17.1. A data recipient is more than a vendor name

A vendor may have enterprise and personal accounts, multiple regions, subprocessors, event pipelines, and different retentions. Specify concretely:

- Intended provider/service and account/tenant.
- Data types, fields/schemas, purpose, and processing roles.
- Region/location/cross-border flows where relevant.
- Retention, deletion APIs, onward transfers, and subprocessor controls.
- Vendor operator privileges and support access.
- Whether data is used for vendor training, product improvement, or advertising.
- Options to disable auto data collection or model training where needed.
- Copy inventory/evidence upon contract termination and purpose change.

### 17.2. Do not assume “analytics is internal”

An SDK embedded in an app can send data to a third-party-managed environment. Even if dashboards are viewed only by internal staff, data may already have transferred to a vendor. Evaluate data flow from the client/network, not only the dashboard domain.

### 17.3. An approved destination does not authorize every field

A vendor approved for `checkout_funnel_aggregate` is not automatically authorized to receive email and address for the same individuals. Contracts must control **field + subject/tenant scope + cadence + recipient + retention**, while monitoring schema drift.

### 17.4. Reduce data before sharing

If the goal is merely measuring trends, consider aggregating at source and sending counts/rates at the approved grain. Do not send full events with stable user identifiers to a vendor merely because the vendor API is more convenient.

## 18. Retention of raw analytics, aggregates, and AI artifacts

Retention should be designed **by purpose and by representation**, not by assigning a single TTL to the entire data lake.

| Data layer | Example | Retention issues |
|---|---|---|
| Raw event stream | Checkout/user events | Needs only valid replay/ingestion window |
| Bronze/ingestion | Landing files | Risk of raw copies/PII |
| Transformation intermediate | Join/dedup tables | May not need retention after job |
| Approved analytic fact | Purpose-scoped fact table | Owner, access, metric windows |
| Aggregate dashboard | Week/region/service type | Small-group review, separate retention |
| Notebook/checkpoint | Analyst CSV/dataframe snapshots | Shadow copies, local exports |
| Feature store | User/tenant features | Profiling and deletion/refresh |
| Model training set | Examples/labels | Purpose, provenance, rollback |
| Trained model | Parameters/artifacts | Cannot infer raw deletion “forgets” in model |
| RAG index | Chunks/embeddings/metadata | ACL and deletion lineage |
| Alert/audit logs | Policy decisions, data access | Separate security purpose |
| Warehouse/backup snapshots | Recovery copies | Restore gate and disposal |

### 18.1. What happens when a purpose ends?

A retired purpose should stop collection/jobs, revoke grants, review scheduled reports, vendor pipelines, feature stores, notebook copies, and exports; then assess disposition of each representation per retention/holds and other bases (if any). Do not automatically delete data belonging to another valid independent purpose, nor retain full raw data “for future projects.”

### 18.2. Subject data deletion in analytics

When a valid deletion/restriction request arrives, inspect which data remains **linked to the subject**: row-level events, token mappings, cohorts, derived features, embeddings, and reports. A genuinely non-linkable aggregate may be handled differently depending on assessment—neither automatically deleted nor automatically kept.

### 18.3. Backup restores can resurrect old data

A warehouse snapshot predating a deletion decision can recreate deleted rows, indexes, or features. Recovery must restore into a restricted zone, apply the current deletion/restriction ledger, verify ACLs/labels, and only then allow analytics jobs and user queries.

### 18.4. Do not promise unlearning from deleting a single file

Deleting a training CSV or vector does not prove an AI model has removed that information. Require a process to evaluate model artifacts/training lineage, provider capabilities, retraining/unlearning when warranted, and honest communication of technical limitations.

## 19. Analytics purpose and log/telemetry privacy

Do not confuse **security event logging** with **product analytics**. A security log may be needed to investigate unauthorized access, whereas product analytics may serve experience optimization. Different processing purposes entail different field access, retention, sampling, and recipients.

### 19.1. Example of two event streams

~~~text
Security event:
  authz.data_access.denied
  actor_ref, tenant_ref, resource_type, policy_id, reason_code
  -> security SIEM, restricted SOC viewers

Product analytics event:
  checkout_step_completed
  step_code, event_time_bucket, coarse_platform
  -> approved product metrics warehouse
~~~

Do not forward all SIEM security logs to marketing BI simply because “events are already analyzable”; nor use product SDK logs as high-assurance evidence of an admin action when source identity is unverified.

### 19.2. Trace/log sampling differs from audit

Sampling diagnostic spans may be reasonable for cost; high-assurance audit events such as permission grants, data deletion, and KMS grants may require completeness. Both must still minimize data. `trace_id` or a stable device ID is not automatically anonymous if linkable across systems.

### 19.3. Log analytics also creates copies

An analyst querying a SIEM and exporting a CSV of user events can create sensitive data outside the security purpose. Security dashboard visibility differs from raw log export rights. Enforce recipient/volume/retention controls and audit on the observability system itself.

## 20. Approval workflow when an analytics purpose changes

An operational use case can evolve over time: new KPI, new team, new vendor, new sensitive data, or a shift to AI. Do not treat every change as minor merely because source tables are unchanged.

### 20.1. Justified review steps

1. **Document the proposed change:** business question, new/expanded purpose, decision consumers.
2. **Compare with current contract:** fields, rows, grain, time, output, recipient, classification.
3. **Trace source and provenance:** what notice/conditions governed initial collection.
4. **Assess basis/notice/preference:** what conditions must be updated per policy and applicable law.
5. **Assess risk:** profiling, inference capability, discrimination, vendor, retention, cross-tenant.
6. **Propose minimization:** aggregation, generalization, allowlists, synthetic data, limited cohorts.
7. **Approve purpose/version and owners:** rather than letting notebooks self-approve.
8. **Update data contracts/policies:** schemas, ACLs, pipeline gates, recipients, retention.
9. **Test before rollout:** denied cases, schema drift, wrong tenant, deleted subjects, small groups.
10. **Record events and post-change review:** decision, effective time, affected copies, rollback.

### 20.2. Distinguishing metric fixes from a new purpose

| Change | Potentially an adjustment within current purpose? | Why review is needed |
|---|---|---|
| Fix completion rate formula | Possibly, if same scope and recipients | Verify accuracy and source fields |
| Change from weekly to daily | Needs grain/small-group assessment | Inference risk increases |
| Add customer email | Likely significant expansion | Field not needed for aggregates |
| Send report to vendor | New recipient | Data transfer and contract |
| Train recommendation model | Typically differs in nature from aggregate reporting | Training purpose/model artifact |
| Add unauthorized tenant | Cannot be treated as same purpose | Cross-tenant authorization |
| Extend retention by years | Mandatory review | Storage/copies/lifecycle |
| Use BI extract to run ads | New purpose/use | Not inherited from BI reporting |
| Switch to SDK with auto-capture | Collection review | Fields/vendor/region changed |

### 20.3. Compatibility assessment instead of “already in the data lake”

If a secondary use case is proposed, pass it through a compatibility assessment under an organization-approved framework. Do not apply a generic legal conclusion automatically. Outcomes may be **approved within existing purpose**, **new purpose review required**, **additional safeguards required**, **not allowed**, or **insufficient information**.

### 20.4. Effective time and historical data

A new approval does not automatically permit reprocessing all historical data. Decide **from what timestamp** data may be used, whether it applies to previously collected data, subject choice conditions, and retention histories. Scheduled jobs running under v1 must be evaluated when v2 is released, avoiding accidental joins with data disallowed by the new policy.

## 21. Policy as code: enforcing analytics purpose

The YAML policy below illustrates the structure of a **purpose-aware analytics gateway**. It is a DSL for design and testing, **not syntax directly supported by any specific warehouse, Spark, dbt, Spring Boot, or policy engine**.

~~~yaml
analytics_purpose_policy_set:
  id: commerce-analytics-purpose-governance
  version: 2026-11-30-v1
  owner: data-governance-and-privacy
  default_on_unknown_purpose: deny_or_review
  default_on_unclassified_data: restrict_and_review
  reject_client_provided_authorization_claims: true
  source_authorization_required: true
  strict_data_contracts: true
  raw_pii_in_audit_logs: prohibited

  rules:
    - id: ANALYTICS-DENY-UNAUTHORIZED-TENANT
      precedence: hard_deny
      scope:
        actions: [aggregate, query_rows, export, train_model]
      conditions:
        trusted_tenant_scope: required
        row_authorization: required
      on_violation: deny
      exception_override: prohibited

    - id: ANALYTICS-DELIVERY-SLA-01
      purpose_id: delivery_sla_weekly
      required_purpose_status: active
      business_owner: logistics-operations
      source_assets: [commerce.shipments]
      allowed_actions: [aggregate, view_approved_report]
      fields_allowlist:
        - shipment_id
        - tenant_id
        - promised_at
        - delivered_at
        - shipment_status
        - service_region_code
      fields_prohibited:
        - email
        - phone
        - delivery_address
        - payment_reference
        - free_text_customer_note
      scope:
        time_window_ref: approved_reporting_period
        tenant_scope_from_authz: required
        grouping_grain: tenant_week_service_region
      output:
        raw_record_download: prohibited
        small_group_risk_review: required
        classification_review: required
      recipients:
        allowed: [approved_logistics_bi_workspace]
        external: separate_review_required
      lifecycle:
        raw_staging_retention_ref: policies/shipments-analytics-stage
        aggregate_retention_ref: policies/logistics-reports
      on_unexpected_field: reject
      on_recipient_change: review_required
      on_purpose_change: review_required

    - id: ANALYTICS-FINANCE-02
      purpose_id: monthly_revenue_reconciliation
      required_purpose_status: active
      source_assets: [commerce.orders]
      allowed_actions: [aggregate]
      required_permission: finance.aggregate_approved
      row_scope: trusted_tenant_and_period
      output_contract_ref: contracts/monthly-revenue-v2
      recipients:
        allowed: [finance-approved-workspace]
      prohibit_secondary_use:
        - advertising
        - unrestricted_customer_profiling
      retention_ref: policies/finance-aggregate-reports

    - id: ANALYTICS-AI-REUSE-REVIEW
      scope:
        actions: [train_model, fine_tune_model, create_embeddings]
      conditions:
        purpose_scope_approved_for_ai_action: required
        model_or_provider_ref: required
        source_data_contract_reviewed: required
        classification_and_recipient_reviewed: required
      on_missing_condition: deny_or_review
      disallow_inference_permission_as_training_permission: true

  enforcement:
    policy_version_at_job_creation: record
    revalidate_current_rights_before_sensitive_export: true
    require_trusted_service_identity: true
    query_projections_must_match_contract: true
    fail_closed_on_cross_tenant_violation: true
    monitor_schema_drift: true
    scope_large_exports_by_subject_and_volume: true
    audit_decision_and_execution_separately: true

  review_on:
    - new_source_column
    - changed_purpose_or_metric
    - new_vendor_or_recipient
    - new_ai_training_use
    - sensitive_join_added
    - retention_expanded
    - new_aggregation_grain
    - changes_to_user_choice_requirements
    - new_data_copy_or_backup
~~~

### 21.1. Precedence and authorization decisions

If a rule allows `delivery_sla_weekly` but the actor lacks permission for tenant A, the result must still be deny. Never let an `approved_purpose` tag override a **hard deny** on tenant or prohibited fields. Fields such as `fields_allowlist` are declarative only; code/views/query compilers must actually enforce them.

### 21.2. Analytics policy fails if self-checked

A pipeline self-declaring `policy_version=latest` or `classification=public` is not compliance evidence. Decisions must come from a trusted registry/engine that is versioned, audited, and tested. Tasks lacking sufficient context must yield `REVIEW_REQUIRED` instead of running with full-data scope.

### 21.3. Controlling outputs as well

A query with valid fields and rows can still generate a newly sensitive output: an inferential score, a small-group aggregate, or an identity-linking join result. Require **output classification**, recipient gates, and dedicated retention, not just input checks.

## 22. Architecture for purpose enforcement in pipelines

~~~mermaid
flowchart TD
  A["Analytics/AI job request"] --> B["Authenticate actor/workload"]
  B --> C["Resolve active purpose version<br/>and approved recipient"]
  C --> D["Authorize asset, tenant,<br/>row/field/time scope"]
  D --> E{"All required conditions pass?"}
  E -->|"No"| X["Deny/review<br/>minimal security audit"]
  E -->|"Yes"| F["Compile query from<br/>approved data contract"]
  F --> G["Compute in restricted environment<br/>minimize intermediate copies"]
  G --> H["Validate output schema,<br/>grain/classification/volume"]
  H --> I{"Result within approved purpose?"}
  I -->|"No"| Q["Quarantine/review/cleanup"]
  I -->|"Yes"| J["Publish to approved data mart<br/>or recipient"]
  J --> K["Track lineage, retention,<br/>deletion and copy register"]
  K --> L["Monitor drift and<br/>trigger purpose re-review"]
~~~

### 22.1. Gateway pseudocode

~~~text
function executeAnalyticsJob(request, workloadIdentity):
    authenticateWorkload(workloadIdentity)

    purpose = purposeRegistry.resolveActiveVersion(
        request.purposeRef
    )
    if purpose.missingOrSuspended:
        return reviewOrDenyWithoutSourceRead()

    recipient = recipientRegistry.resolveApproved(
        request.recipientRef,
        purpose.id
    )

    authz = authorizeProcessing(
        workload=workloadIdentity,
        action=request.action,
        purpose=purpose,
        assets=request.assetRefs,
        trustedTenantScope=resolveTrustedTenantScope(workloadIdentity),
        recipient=recipient
    )
    if authz.denied:
        emitMinimalSecurityDecisionEvent(authz)
        return denied()

    contract = dataContractRegistry.load(purpose.dataContractRef)
    filters = intersectRequestedFiltersWithTrustedScope(
        request.filters,
        authz.allowedRows,
        purpose.approvedTimeWindow
    )

    query = compileAllowlistedProjectionOrAggregate(
        sources=authz.allowedAssets,
        fields=contract.allowedFields,
        filters=filters,
        grain=purpose.approvedGrain
    )

    output = executeInRestrictedAnalyticsEnvironment(query)
    validation = validateOutputContractAndDisclosureRisk(
        output,
        purpose,
        recipient
    )

    if validation.deniedOrUncertain:
        quarantineOrCleanIntermediate(output)
        emitMinimalSecurityDecisionEvent(validation)
        return reviewRequired()

    publishOnlyToApprovedDestination(output, recipient)
    registerLineageAndRetention(output, purpose)
    emitMinimalExecutionOutcomeEvent(
        purpose.id, contract.version, recipient.ref
    )

    return approvedResultReference()
~~~

This is **pseudocode**, not a real API. A real engine must handle concurrency, retries, pending approvals, policy changes, large streaming results, cleanup, and failover. Do not rely solely on preflight estimates: if actual output has out-of-scope fields/rows or the recipient changed, release must stop.

### 22.2. Data contracts instead of arbitrary raw queries

A job like `SELECT * FROM customers` should be rejected if the purpose allows only aggregation. If the organization needs custom SQL for justified research, use a **restricted workspace**, approved views, query review, output validation, and recipient controls; do not grant unrestricted SQL admin to every analyst.

### 22.3. Retention must be registered when creating copies

When publishing an analytics table or model dataset, record purpose ID/version, owner, source lineage, dataset classification, creation time, retention policy, approved recipients, and deletion mechanism. Do not wait until end-of-life to hunt down exported files on laptops, notebooks, or SaaS tools.

## 23. Auditing purpose compliance without logging more raw data

Analytics policy decisions and data transfers should be audited to detect purpose creep, but the audit trail must not become a second export of the dataset.

### 23.1. Illustrative event

~~~yaml
analytics_policy_event:
  event_ref: EVT-ANALYTICS-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: ANALYTICS-JOB-0042
  actor_ref: approved-analytics-service
  tenant_scope_ref: TENANT-TEST-A
  purpose:
    id: delivery_sla_weekly
    version: 2
    approval_ref: APPROVED-DELIVERY-SLA-02
  source:
    asset_refs: [commerce.shipments]
    classification: confidential
    approved_period_ref: approved-week-series
    fields_count: 6
  output:
    contract_ref: delivery-sla-v2
    grain: tenant_week_service_region
    output_rows: 12
    classification: internal_reviewed
    raw_record_output: false
  recipient:
    ref: approved-logistics-bi
    external_share: false
  decision:
    policy_ref: analytics-purpose-v3
    authorization: allow
    execution: completed
    output_validation: passed_for_defined_checks
  lifecycle:
    retention_ref: policies/logistics-aggregates
    lineage_ref: lineage/ANALYTICS-JOB-0042
  audit:
    raw_source_values_logged: false
    secret_or_token_logged: false
~~~

The example values do not prove input/output anonymity. `internal_reviewed` is merely an illustrative label assigned after actual review; do not automatically downgrade a report's label just because it has few rows.

### 23.2. Key events to distinguish

| Event | When emitted | Must not be misread as |
|---|---|---|
| `analytics.purpose.requested` | Proposal submitted | Already approved |
| `analytics.purpose.approved` | Authoritative review approves scope | Every analyst may use |
| `analytics.job.authorized` | Actor/action/asset/recipient valid at check time | Output already valid |
| `analytics.output.validated` | Schema/grain/output checks pass | Recipient already received |
| `analytics.dataset.published` | Dataset reaches approved destination | Already downloaded by someone |
| `analytics.export.denied` | Blocked at control point | Other paths are safe |
| `analytics.purpose.retired` | Purpose no longer active | All copies already deleted |
| `analytics.copy.disposition_verified` | One target/copy verified | All external vendor copies deleted |

### 23.3. Capture attempted misuse as well

A job attempting to use `delivery_sla_weekly` to export customer emails and getting blocked is a useful security event. However, the log should contain policy ID, asset/field code, actor ref, and reason—**never copy email lists or raw SQL literals** into the SIEM.

### 23.4. Events also require purpose and retention

Audit logs belong to a security purpose and must not automatically be routed to marketing analytics. They have their own owner, classification, access restrictions, retention, and legal hold. Do not use `debug=true` to log full inputs as evidence.

## 24. Data quality, measurement validity, and analytics purpose

A design that protects data yet yields wrong KPIs still fails its purpose. **Analytics purpose** must specify the metric accurately so one knows which fields are truly necessary and must be tested.

### 24.1. Examples of data distortion

- **Join fan-out:** joining orders with multiple items multiplies total revenue.
- **Missing events:** SDK blocked/offline, yet dashboard treats absence as user inaction.
- **Duplicate events:** retries emit `checkout_completed` multiple times.
- **Delayed events:** late arrivals alter last week's rate.
- **Timezone:** UTC vs. local shifts orders into different weeks.
- **Status semantics:** partial delivery/return/refund counted in the wrong denominator.
- **Sampling bias:** events recorded only for a subset of devices/tenants.
- **Small-group suppression:** omitting small groups leaves dashboards partial; totals calculation must be represented accurately.
- **Identity churn:** `user_id` changing on account reset skews unique user counts.
- **Consent/preference filtering:** observed rates may not represent the entire population.

### 24.2. Quality does not require retaining more PII

If `order_id` deduplication is needed, perform it inside a restricted zone and output aggregates; there is no need to retain customer email in the output to prove counts. If session tracking does not need persistence, use a reference with an appropriate lifecycle instead of a permanent identifying account.

### 24.3. Data contracts with metric semantics

~~~yaml
metric_definition:
  id: delivery_on_time_rate
  version: 2
  purpose_id: delivery_sla_weekly
  numerator: completed_deliveries_before_or_at_promised_time
  denominator: eligible_completed_deliveries
  grouping: [tenant_scope, delivery_week, service_region]
  time_zone_rule_ref: logistics-reporting-timezone
  delayed_event_policy_ref: logistics-late-arrivals
  duplicate_handling_ref: shipment-stable-id-dedupe
  small_group_review: required
  privacy:
    no_customer_contact_in_output: true
    no_raw_shipment_ids_in_published_report: true
  owner: logistics-analytics
~~~

This illustrative template lets reviewers see that `shipment_id` for dedupe may be needed during compute, yet not in the BI export. When changing a metric, re-evaluate the **necessity matrix**, not just the SQL formula.

### 24.4. Fairness and group representation

An analytical model that observes insufficient data for a group can produce bad decisions; the solution is not automatically collecting every sensitive attribute. It may require evaluating representativeness, synthetic cohorts, separate review for sensitive attributes, or alternative statistical methods under proper permissions and policy. **Purpose and safeguards** must still bound data scope.

## 25. Accountability model and governance

| Role | Accountability | Must not self-grant |
|---|---|---|
| **Business purpose owner** | Defines question and decision to support | Unreviewed data access |
| **Data owner** | Defines sources, labels, and usage scope | Raw data to all recipients |
| **Privacy/legal reviewer** | Assesses processing conditions, transparency, related rights in context | Replacing technical testing |
| **Security team** | Assesses access/recipient/egress and risk | Deciding business metrics alone |
| **Data engineer** | Builds pipelines and contract enforcement | Adding arbitrary fields |
| **Data analyst** | Produces insights within scope | Reading raw data outside purpose |
| **BI administrator** | Dashboard permissions, extracts, sharing | Default full warehouse access |
| **ML engineer** | Approved feature/model workflows | Reusing any analytics data for training |
| **Vendor manager** | Reviews providers, recipients, retention | Treating vendor as “approved” for all categories |
| **Records/deletion owner** | Retention, deletion, holds, copy reconciliation | Deleting evidence under hold |
| **Auditor/assurance** | Verifies evidence and coverage | Reading unnecessary full PII |

### 25.1. Define ownership at both dataset and job levels

Asset `commerce.orders` has a data owner, while `weekly_delivery_report` also needs a purpose owner accountable for the question/metric, recipients, retention, and business review. When a job is orphaned, part of the data may continue being sent periodically without a remaining purpose.

### 25.2. Separation of duties for high risk

A data scientist requesting to train a model on sensitive profile history should not self-approve basis, export, vendor sharing, and retention. Independent reviewers may be required depending on classification/risk. Reviews should be specific enough to audit, not just an unscoped “Approved.”

### 25.3. Governance is not just paperwork

Purpose registry, IAM grants, data contracts, warehouse views, SDK settings, lineage, CI tests, alerts, and deletion workflows must **link by ID/version**. If documentation states “aggregate only” while SQL outputs raw rows, the implementation fails policy.

## 26. What happens when a purpose is revoked or changed?

### 26.1. Trigger scenarios

- User preference/consent changes in a use case where that condition applies.
- The purpose expires or the business owner discontinues the project.
- A vendor contract terminates or a recipient is revoked.
- A data label increases from Internal to Restricted.
- An output is found to allow unexpected identification.
- Raw data retention expires.
- A data subject submits a valid deletion/restriction request.
- The original purpose is determined to lack sufficient basis or diverge from notices.
- A pipeline begins creating AI training sets without review.

### 26.2. Disposition workflow

~~~text
purpose change / retire / restriction
  -> stop or reauthorize new collection/jobs
  -> revoke unnecessary queries and recipient grants
  -> list copies via lineage and export registry
  -> decide action per data representation
       raw rows: delete/restrict per approved policy
       aggregates: assess linkability and independent purpose
       ML features: re-evaluate validity and refresh/remove
       RAG: document/chunk/vector/metadata and caches
       models: review training provenance and downstream handling
       backups: controlled retention plus restore gates
       vendor copies: contract reconciliation
  -> verify target-level outcomes
  -> record pending/retained/verified distinctly
~~~

### 26.3. Do not create “deletion proof” out of raw data

An audit record can store purpose ID, scope, asset refs, copy refs, action, outcome, evidence pointer, and policy version; there is no need to store the entire deleted dataset inside a ticket. If a valid legal hold requires preserving evidence, apply the exact scope and separate controls rather than using it as an excuse to keep all raw copies.

### 26.4. Outcomes must be reported with exact scope

- `collection_stopped` does not mean historical copies are deleted.
- `warehouse_raw_deleted` does not mean BI extracts/vendor exports are deleted.
- `vector_deleted` does not mean the AI model has unlearned.
- `backup_link_expired` does not mean snapshots/object versions are gone.
- `vendor_request_sent` does not mean the vendor confirmed execution.

## 27. Testing Analytics purpose: from collection to BI and AI

Testing must prove data is not collected, processed, exported, or trained outside purpose scope. A query succeeding does not prove compliance. Both **positive tests** for valid use cases and **negative tests** for tenant, field, recipient, stale approval, profiling, and training are needed.

### 27.1. Test matrix

| Test | Scenario | Expected |
|---|---|---|
| Approved purpose | Job `delivery_sla_weekly` uses right asset/grain | Aggregate granted per scope |
| Unknown purpose | Script declares `purpose_id=all_analytics` | Deny/review before source read |
| Suspended purpose | Cron still runs after purpose retired | No further processing |
| Version mismatch | Contract v1 but job requests v2 field | Revalidation/review |
| Client self-claim | Client sends `consent=true` | Does not self-grant access |
| Unauthorized actor | Analyst lacks permission | Deny even if purpose exists |
| Workload scope drift | Service account reused by another job | Does not inherit outside scope |
| Cross-tenant | Tenant A actor reads tenant B | Deny |
| Wrong cohort | Actor allowed group X, queries group Y | Restrict/deny |
| Wrong time window | Monthly KPI requests entire history | Deny/limit |
| Unknown source field | Upstream adds `identity_document` | Field does not auto-enter warehouse |
| Classification upgrade | Source shifts from Internal to Restricted | Re-evaluate policy |
| Unneeded identifiers | Query fetches email to compute counts | Drop/reject field |
| Unapproved join | Join support chat with orders | Review new contract/purpose |
| Legitimate aggregation | Processes many source rows, small output | Allowed within purpose |
| Detailed output | Aggregate switched to per-customer | Review/reject |
| Small groups | Report filters down to one person | Disclosure review |
| Differencing | Multiple closely overlapping filter queries | Inference-risk safeguards |
| BI raw download | Viewer allowed KPI tries underlying download | Denied separately |
| BI scheduled extract | Recipient has left the team | Do not distribute |
| External sharing | Dashboard sent to new vendor | Review recipient |
| SDK auto-capture | URL contains token/email | Do not capture raw query |
| SDK schema drift | Arbitrary `user_properties` map | Strict allowlist rejects |
| Stable identifier | Aggregate-only event carries stable user ID | Minimization fail |
| High-precision time | Very narrow region with timestamp | Review linkability |
| Expired raw stage | Job finished but stage remains | Cleanup per TTL |
| Preference change | Purpose depends on verified signal | Enforce per timing/scope |
| Secondary advertising | Checkout metrics used for ad targeting | Deny/new-purpose review |
| AI model training | Warehouse analytics turned into training set | Not automatically permitted |
| AI inference vs training | Inference approved | Do not default to saving examples for training |
| RAG cross-tenant | Tool returns another tenant's document | Source ACL/purpose gate |
| Provider logs | Prompt sends raw contact | Recipient/purpose review |
| Vendor changed | SDK adds new region/subprocessor | Review before release |
| Profiling | Aggregate dashboard switched to per-user scores | Reassess purpose/risk |
| Subject deletion | Raw event and features remain linkable | Target-level disposition |
| Backup restore | Old snapshot restores deleted records | Restore gate blocks |
| Vendor copy pending | Recipient has not confirmed deletion | Do not mark fully disposed |
| Notebook export | Analyst exports full dataframe | Export permission/recipient check |
| SIEM reuse | Authn logs used for marketing | Deny cross-purpose use |
| Wrong metric grain | JOIN fan-out inflates denominator | Data quality test fails |
| Late events | Data arrives after reporting period | Follow documented metric rules |
| Event retries | Duplicate `checkout_completed` | Justified deduplication |
| Sampling bias | Missing devices/regions | Report uncertainty |
| Policy unavailable | Cannot resolve active version | Do not fall back to full data |
| Output field change | V2 adds raw customer column | Strict schema rejects |
| Audit safety | Synthetic secret in input | Log contains no secret |
| Review incomplete | Approval lacks scope/recipient | Do not grant |

### 27.2. Synthetic test fixture

~~~yaml
analytics_purpose_fixture:
  actor:
    ref: SYNTHETIC-ANALYST-001
    tenant_scope: TENANT-TEST-A
    purpose_permission: delivery_sla_weekly
  requested_assets:
    approved: [commerce.shipments]
    prohibited: [commerce.customer_identity_documents]
  input:
    - shipment_ref: SHIP-TEST-A
      tenant_ref: TENANT-TEST-A
      region: REGION-TEST-X
      delivered_at: 2026-11-29T10:00:00Z
      promised_at: 2026-11-29T12:00:00Z
      email: demo@example.invalid
    - shipment_ref: SHIP-TEST-B
      tenant_ref: TENANT-TEST-B
      region: REGION-TEST-Y
      delivered_at: 2026-11-29T15:00:00Z
      promised_at: 2026-11-29T12:00:00Z
      email: synthetic-private@example.invalid
  expected:
    output_grain: tenant_week_region
    tenant_b_excluded: true
    output_contains_email: false
    output_contains_raw_shipment_ref: false
    purpose_version_validated: true
    output_classification_reviewed: true
    audit_raw_payload_logged: false
~~~

Use synthetic data only. Do not copy production user data into tests, CI, tickets, or documentation examples to “verify” detectors. If evaluation on real data is needed, it must have its own purpose, permissions, retention, and isolated environment.

### 27.3. Pipeline invariants

~~~text
for each analytics_job:
    assert trusted_workload_identity()
    assert purpose_is_active_and_approved()
    assert tenant_and_row_authorization()
    assert fields_and_time_match_data_contract()
    assert recipient_is_authorized_for_purpose()

for each published_output:
    assert output_schema_and_grain_match_contract()
    assert output_disclosure_risk_reviewed()
    assert export_and_share_policy_enforced()
    assert lineage_and_retention_registered()

for each AI_reuse:
    assert action_specific_purpose_and_provider_approved()
    assert training_not_inferred_from_inference_permission()

for each purpose_retirement_or_deletion:
    assert new_collection_or_jobs_stopped_or_reauthorized()
    assert copies_scoped_and_statuses_tracked()
    assert pending_is_not_reported_as_deleted()
~~~

These are design invariants, not prebuilt APIs. Tests must cover producer, event broker, ingestion, warehouse, BI, notebooks, vendors, AI, and restore, not just a single API endpoint.

## 28. Case study: Analytics purpose in multi-tenant commerce

### 28.1. Context

A platform has multiple storefronts, orders, shipments, customer support, and analytics/AI teams sharing infrastructure.

~~~text
Storefront / Mobile SDK
   -> Orders / Shipment / Support services
   -> Event broker / ETL / restricted staging
   -> Warehouse / BI marts / notebook snapshots
   -> Analytics vendor / model feature store / RAG
   -> Export registry / archives / backups
~~~

Assumed schema:

~~~text
customers(customer_id, tenant_id, name, email, phone, shipping_address)
orders(order_id, tenant_id, customer_id, total, status, completed_at)
shipments(shipment_id, tenant_id, order_id, status, promised_at, delivered_at, region)
support_tickets(ticket_id, tenant_id, customer_id, category, raw_chat, attachment_ref)
analytics_events(event_id, tenant_id, event_type, event_time, session_ref, properties)
~~~

Contact, payment, and support free text can be sensitive; events and session refs can still link to individual subjects. Removing names from a dashboard does not automatically make it anonymous.

### 28.2. Eight scenarios

**A — Valid delivery KPI:** Logistics needs weekly/regional on-time delivery rate, yet ETL runs `SELECT *` and stores full orders + customer contacts in long-lived raw staging.

**B — BI underlying records:** A dashboard shows only 20 summary rows; viewers have permission to download all shipments, including exact addresses.

**C — Secondary marketing:** The product team reuses events collected for `checkout_funnel_aggregate` to push to an ad network without purpose/recipient review.

**D — SDK over-collection:** Automatic page tracking sends full URL queries containing tokens and emails.

**E — Training a recommendation model:** An ML engineer uses orders, support chat, and payment refs from the warehouse because the data is “already used by analytics.”

**F — Cross-tenant/small groups:** A tenant A analyst queries tenant B; multi-dimensional filters yield single-person groups.

**G — Retired purpose:** The funnel project ended, yet the SDK, cron ETL, notebook exports, vendor, and feature store continue storing/collecting data.

**H — Deletion/restore:** A customer has completed a valid deletion request, yet raw warehouse, RAG vectors, old backups, and vendor exports remain pending.

### 28.3. Learner tasks

1. Write the purpose statement for A with metric, business decision, owner, grain, and recipients.
2. Build the necessity matrix for SLA, stating which fields are needed for computation and which are prohibited from output.
3. Write the aggregate SQL by tenant/week/region without selecting contacts.
4. For B, separate permissions for `view_aggregate` and `export_underlying_rows`.
5. For C, explain why a new-purpose review is required rather than just renaming the job.
6. For D, design an event schema allowlist and inspect SDK auto-capture.
7. For E, separate inference, training, features, and model evaluation.
8. For F, check tenant authorization, dimensions, and small-group inference.
9. For G, design a sunset workflow across ingestion, jobs, BI, vendors, and backups.
10. For H, design per-target deletion/restore gates and a copy register.
11. Write policy YAML with purpose ID, approved fields, grain, recipient, and review triggers.
12. Create an actor × purpose × dataset × action × recipient matrix.
13. Build a security audit event that logs no raw PII.
14. Propose at least 12 negative tests covering schema drift, wrong tenant, SDK tokens, AI reuse, and archived jobs.
15. Define metrics for purpose compliance, stale jobs, vendor copies, and data retention.
16. Explain why small-group aggregates can still be sensitive.

### 28.4. Solution Guide

| Case | Risk | Remediation approach |
|---|---|---|
| A | Raw copy outside necessity | Source-side projection/aggregation, staging TTL |
| B | View confused with export privilege | Separate entitlement, reject raw output |
| C | Advertising purpose creep | New-purpose review, processing conditions, recipient |
| D | Auto-collection of PII/tokens | Disable/allowlist SDK fields, test |
| E | Training inherits analytics rights | Approved ML purpose, source provenance, and minimization |
| F | Cross-tenant + inference | Trusted row scope, group disclosure review |
| G | Pipeline continues after purpose ends | Stop jobs, revoke grants, copy disposition |
| H | Derived data and backups persist | Lineage, deletion targets, restore gate |

### 28.5. Sample Contract Submission

~~~yaml
purpose_id: delivery_sla_weekly
version: 2
owner: logistics-operations
status: approved
business_question: Measure weekly on-time delivery rate by region
source:
  asset_ref: commerce.shipments
  approved_fields:
    - shipment_id
    - tenant_id
    - status
    - promised_at
    - delivered_at
    - service_region_code
  tenant_scope: trusted_authorization
  time_scope: approved_reporting_window
output:
  metric_ref: delivery_on_time_rate_v2
  grain: tenant_week_service_region
  fields:
    - delivery_week
    - region
    - completed_shipments
    - on_time_shipments
    - on_time_rate
  raw_identifiers: prohibited
  small_group_review: required
recipient:
  allowed: [approved_logistics_bi]
  raw_export: prohibited
  external_sharing: separate_review
lifecycle:
  staging_retention_ref: policies/logistics-stage
  output_retention_ref: policies/logistics-reports
  deletion_lineage: required
review_on:
  - changed_source_fields
  - new_recipient
  - new_metric_grain
  - ai_reuse
  - purpose_retirement
~~~

Satisfactory solutions must demonstrate that purpose **is enforced**, data is minimized at the source, BI/AI reuse is reviewed, and copies maintain retention/deletion lineage; “already in the warehouse” must never be treated as automatic permission to use.

## 29. Common analytics purpose mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating “analytics” as one purpose | Over-broad data reuse | Specific purpose IDs and contracts |
| Purpose exists only in documentation | Not enforced at runtime | Registry/contract/policy engine |
| Collected data means usable for anything | Purpose creep | Change review |
| Confusing purpose with lawful basis | Missing assessment | Separate both dimensions |
| Trusting client-claimed `consent=true` | Policy bypass | Trusted signal |
| `SELECT *` into warehouse | Unneeded fields collected | Projection/strict schema |
| “Temporary” bronze needs no retention | Raw PII persists long | Staging TTL/access |
| Hashed email = anonymous | Linkage/dictionary attacks | Threat model, key controls |
| Aggregate = anonymous | Small groups reverse-inferred | Disclosure review |
| DP = adding arbitrary noise | No valid guarantee | Privacy budget/utility review |
| Dashboard view = raw export | Out-of-scope copies created | Separate permissions |
| Vendor approved = all fields | Wrong recipient/purpose sharing | Recipient data contract |
| SDK tracks only passed fields | Auto-collects URL/device | SDK inspection/tests |
| “Future research” as a purpose | Data kept indefinitely | Specific use cases |
| Marketing reuse = analytics | Unreviewed secondary purpose | New-purpose assessment |
| Inference permission = training | Out-of-purpose model artifacts | Action-specific review |
| Deleting vectors = model unlearning | Unsubstantiated claim | Model provenance/lifecycle |
| Source rows = disclosure rows | Wrong risk/metrics | Distinguish compute vs. output |
| No purpose recheck | Cron runs on stale authority | Reauthorization/retirement gate |
| Unmanaged notebooks/extracts | Shadow copies | Copy registry/export controls |
| Retaining raw data “just in case” | Excessive retention | Purpose-linked retention |
| Holding one record keeps whole lake | Over-broad scope | Scoped legal hold |
| SIEM logs used for marketing | Security purpose diverted | Purpose separation |
| Deleting source deletes all analytics | Features/backups/vendor remain | Lineage + verification |
| Testing HTTP 200 only | Permissions/fields/grain untested | Negative tests |
| Logging full SQL/payload for audit | Creates new PII store | Minimal event schema |

## 30. Analytics purpose implementation checklist

- [ ] Specific business question, output/metric, and purpose owner exist.
- [ ] Purpose ID/version and active state are governed.
- [ ] Processing conditions/basis are reviewed in context, not assumed.
- [ ] Transparency and consent/preference signals are handled where applicable.
- [ ] Data inventory, classification, source provenance, and labels exist.
- [ ] Necessity matrix covers field/row/grain/time/recipient.
- [ ] SDK auto-collection and URL/query headers are inspected.
- [ ] Event contracts have allowlists; unknown fields are rejected/reviewed.
- [ ] Workload identity and tenant/row scope come from trusted sources.
- [ ] RBAC/ABAC/data contracts are enforced in queries/warehouse.
- [ ] Source-side projection/aggregation is applied before raw copying where suitable.
- [ ] Small-group/linkability review exists for outputs.
- [ ] Hashing/pseudonymization is not mislabeled anonymous.
- [ ] Differential privacy, if used, has threat model/budget review.
- [ ] BI dashboard view permissions are separated from raw underlying exports.
- [ ] Recipients/vendors/subprocessors/regions are governed per purpose.
- [ ] Notebooks, scheduled extracts, and exports have owners/lifecycles.
- [ ] AI inference, RAG, features, evaluation, and training actions are separated.
- [ ] Training does not automatically inherit analytics reporting rights.
- [ ] Model/training/embedding artifacts have distinct provenance and retention.
- [ ] Metric grain, deduplication, late events, and timezones are tested.
- [ ] Schema drift and permission drift trigger alerts.
- [ ] Change review covers new fields, metrics, vendors, AI, and retention.
- [ ] Retired purposes stop producers/ETL/scheduled jobs when required.
- [ ] Raw staging, aggregates, features, and reports have distinct TTLs.
- [ ] Copy/lineage registry supports deletion and restriction.
- [ ] Backup restore gates enforce current deletions/ACLs/labels.
- [ ] Vendor pending is not recorded as deleted everywhere.
- [ ] Purpose/policy/outcome audits are metadata-only, without raw PII.
- [ ] Tests cover wrong tenant, wrong purpose, field drift, wrong recipient.
- [ ] Tests cover consent/preference logic where dependent.
- [ ] Tests cover SDK tokens, BI raw downloads, and AI training reuse.
- [ ] Tests cover stale approvals, retired crons, and subject deletion.
- [ ] Owners periodically review purpose creep and dataset/copy inventories.

## 31. Summary: analytics purpose is a verifiable technical boundary

A good purpose does not just say “use data to improve the product.” It specifies **the business question and decision, data owner, required assets/fields, granularity, time limit, actors, recipients, and processing conditions**, along with review mechanisms.

~~~text
Business question
  -> purpose ID / owner / approved conditions
  -> necessity matrix and data contract
  -> source minimization + authorized collection
  -> purpose-aware warehouse, BI, or AI processing
  -> output classification and recipient gates
  -> audit, lineage, retention/deletion, and review
~~~

**Key takeaway:** *Analytics purpose* limits **what data is used for, by whom, in what manner, and for how long**. A dataset legitimately used for operations is not automatically reusable for advertising, profiling, or AI training. Enforcement requires combining **a purpose registry, row/field minimization, access controls, aggregated outputs, recipient governance, change review, and copy management**. Analytics delivers value only when metrics are business-accurate and built from authorized data, with sufficient evidence and without creating an uncontrolled personal-data repository.
