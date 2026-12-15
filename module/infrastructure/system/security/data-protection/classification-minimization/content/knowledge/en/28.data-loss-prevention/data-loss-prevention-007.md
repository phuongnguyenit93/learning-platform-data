# Preventing Bulk Exports — Controlling Large-Scale Data Downloads and Extraction with DLP

## 1. What is preventing bulk exports and why does it matter?

**Preventing bulk exports (bulk export prevention)** is a set of policies and measures designed to **detect, limit, approve, or block data extraction whose scope or volume exceeds approved needs and permissions**, particularly when data is exported to files, returned via APIs, copied via BI tools, or sent to external recipients.

Someone may hold permission to **read one record** to resolve a task without holding permission to **download all customer profiles**. A batch job allowed to generate monthly reports may still violate policy if it exports addresses, contact details, support notes, or another tenant's data. Therefore, bulk export DLP inspects more than "large files"—it checks:

- **Who** is requesting: user, role, service account, device, assignment.
- **Which data**: records, fields, label tier, subject groups, copies, and derived info.
- **How much**: row count, unique subjects, bytes, sensitive fields, historical span, cumulative request count.
- **Why**: approved business purpose, validity window, and usage scope.
- **Where**: SaaS account, tenant, folder, bucket, provider, destination address, format, and further sharing rights.
- **How**: API, CSV/XLSX/PDF, data warehouse, repeated queries, streaming, BI dashboards, cloud sync, or automated partners.
- **Until when**: how long exported files, caches, staging, download links, mailboxes, vendor copies, and backups persist.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson connects **classification, data inventory, purpose limitation, least privilege, masking/redaction, retention, and deletion** to a practical safeguard: **preventing small-scale legitimate access from expanding into a single or cumulative over-extraction**.

### Example

A support agent is assigned 12 tickets to handle today. An internal API lets the agent view those assigned tickets. If the UI accidentally exposes an `Export all customers` button exporting 200,000 records including emails, phone numbers, and chat contents, that action is not legitimized by `"support.read"` permissions.

Conversely, Finance may legitimately need to export 500,000 transactions for reconciliation, yet that file **may need only transaction references, amounts, currency, timestamps, and statuses**—not full customer profiles.

**The goal is not blocking every large file.** The goal is bounding **scale and data granularity to approved needs**, while supporting genuinely required high-volume workflows.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish valid bulk exports, over-exports, bulk data exfiltration, and faulty reports/queries.
2. Build an **actor × action × tenant × row × field × purpose × recipient × volume** authorization matrix.
3. Identify export paths across UI/APIs, GraphQL, BI, SQL, data lakes, partners, and service accounts.
4. Design export quotas/budgets by record count, unique subjects, sensitivity, and time windows with clear measurement boundaries.
5. Explain why `LIMIT 1000`, pagination, or rate limiting alone **cannot** prevent harvesting data across multiple calls.
6. Prefer aggregation, projection, redaction, or in-place processing over generating raw export files.
7. Design approval workflows with scope, expiry, auditing, and download authorization.
8. Handle asynchronous/streaming exports safely, reauthorizing when permissions change.
9. Measure extraction risk, reduce false positives, and distinguish pre-send blocking from post-event detection.
10. Write YAML policies, pseudocode, test matrices, and lab scenarios tied to retention, copies, and data incidents.

## 2. Bulk exports and easily confused phenomena

| Phenomenon | Example | Assessment |
|---|---|---|
| **Valid bulk export** | Reconciling 300,000 transactions via approved workflow | May be allowed with minimal fields, approved recipient, and expiry |
| **Over-export** | Delivery report includes customer contact table | Wrong in **fields/purpose**, even if file is small |
| **Unauthorized bulk export** | Staff downloads entire customer list despite scoped access | Wrong in **scope/permissions** |
| **Bulk exfiltration** | Large dataset sent to unapproved destination | Potential or confirmed data disclosure depending on evidence |
| **Repeated small exports** | Many small requests accumulate into a full dataset | Requires **cumulative budgets**, not single-request checks |
| **Legitimate high-volume processing** | Warehouse job computes aggregates without exporting subject rows | Safer when avoiding raw out-of-purpose copies |
| **Data backup/replication** | DR snapshot or production replica | Different purpose; separate permissions, RPO/RTO, and lifecycle |
| **Streaming API** | Event stream feeding an authorized system | Can constitute continuous large-scale transfer; inspect data contract |
| **Query fan-out** | Joining one order to many line items inflates row counts | May be a query bug rather than distinct valid entities |
| **Partially masked export** | CSV keeps durable IDs and last 4 phone digits | Can still be personal data and exceed scope |

### 2.1. Large volume does not automatically mean violation

A monthly sales aggregate file with thousands of rows and no identifiers may carry lower risk than a 20-row file holding credentials, highly sensitive records, or cross-tenant data. **Volume is one risk axis**, not the sole signal.

### 2.2. Small volume can still be unauthorized

Never establish a global "under 1,000 rows passes" rule for all data. A single record holding live secrets, private keys, sensitive identifiers, or unauthorized documents must still be blocked regardless of row count.

### 2.3. Export differs from read and single-file download

**Reading a single record** for a task may be granted more broadly than **exporting a dataset**. Exports create new copies that can be forwarded or stored on uncontrolled disks and tools. Permission models should therefore separate `read_single`, `read_list`, `export_scoped`, `export_bulk_approved`, `export_sensitive_fields`, and `share_with_external_recipient`.

## 3. Threat model of excessive data extraction

### 3.1. From legitimate access to scale abuse

Risk patterns when an actor holds baseline access:

- **Scope expansion:** from assigned tickets to all tenant tickets, then system-wide.
- **Granularity expansion:** from order status to addresses, contacts, payment refs, or raw chats.
- **Time-range expansion:** from this month's data to complete history.
- **Quantity expansion:** from one task report to mass repeated exports.
- **Recipient shift:** from approved finance workspace to personal cloud or unapproved vendor.
- **Method shift:** from UI viewing to downloaded files, database exports, APIs, or notebooks.
- **Purpose shift:** repurposing support data for unapproved marketing or profiling.

### 3.2. Risks once an export artifact is created

Exported files can appear in local downloads, staging, object stores, browser caches, CDNs, emails, cloud drives, BI, job logs, antivirus scans, APM, backups, and vendors. The more copies exist, the harder it becomes to:

- Identify **who received it**.
- Enforce deletion/restriction for exact subjects.
- Respect separate retention and legal holds.
- Revoke access when an actor leaves a project.
- Restrict access after data is reclassified upward.
- Prove derived outputs retain no PII.

**Bulk export prevention must curb copy creation at the source, not only detect when files are already sent.**

### 3.3. Distinguish threats from incident conclusions

An alert saying `"5,000 rows requested"` does not prove data left the system. Conversely, a notice that a file uploaded to an external cloud is stronger evidence of egress. Statuses such as `attempted`, `denied`, `approved`, `generated`, `downloaded`, `uploaded`, `possible_exposure`, and `confirmed_disclosure` must stay separate.

## 4. Inventorying paths capable of bulk export

Many systems lock down only the "Export CSV" button while leaving equivalent extraction paths wide open.

| Path | Example | Essential Controls |
|---|---|---|
| **UI download** | CRM Export button | Permissions, filters, row limits, field scope |
| **REST list API** | Paginating through an entire dataset | Cumulative budgets, row scope, rate/query limits |
| **GraphQL** | List queries with nested fields | Field/resolver auth, depth/complexity, cost/budgets |
| **gRPC/batch APIs** | Large list requests or streams | Authorized message schemas, stream quotas |
| **CSV/XLSX/PDF** | App-generated files | True redaction, metadata, hidden content, downloads |
| **BI/dashboards** | Drill-through and underlying row downloads | Approved aggregates only, restrict underlying exports |
| **SQL/notebooks** | Analysts querying warehouse | Least privilege, query/output limits, controlled workspaces |
| **Data lake/object storage** | Downloading partitions, snapshots | Bucket IAM, tenant/path scope, export approvals |
| **CDC/event streams** | Consumers reading event history | Workload identity, topic/field/purpose scope |
| **Scheduled reports** | Automated daily emails | Cadence/recipient/retention/volume controls |
| **External partner APIs** | Carriers fetching shipments | Data contracts, assignments, quotas, reconciliation |
| **Cloud sync** | Folder/bucket synchronization | Destination controls, DLP egress, copy registers |
| **Support tooling** | Downloading attachment/ticket batches | Case/assignment scope, bulk permissions |
| **AI/RAG tools** | Tools returning hundreds of profiles to context | Minimal outputs, tool authz, and provider scope |
| **Debug/logging** | Enabling full request/response logs | Logging minimization; never create raw exports |
| **Backup/restore** | Restoring snapshots for ad-hoc lookups | DR-purpose permissions, restore gates, never a reporting channel |

### 4.1. Inventory by capability, not endpoint names

When inventorying, determine:

- Which features **can read multiple records**?
- Which fields load into memory, potentially containing raw data even if unreturned?
- Who can invoke them: users, admins, services, integrations?
- Can outputs be downloaded locally or sent externally?
- Are cursors, scheduled exports, direct-to-storage URLs, or streaming supported?
- Which enforcement points actually block **before bytes cross the boundary**?
- Which points only detect or audit post-delivery?

A source table holding 100,000 rows does not cap exports at 100,000; JOIN fan-out, snapshot versions, or histories can multiply rows and spawn copies.

## 5. Authorization rules by scope, purpose, and recipient

### 5.1. Decision matrix

| Dimension | Question | Example Evidence |
|---|---|---|
| **Actor** | Who is requesting, and is identity active? | Authenticated principal/workload ID |
| **Action** | Permitted to read, bulk export, or send externally? | `export_bulk_approved` |
| **Tenant/row scope** | Which record cohort is permitted? | Assignment, owner, tenant, approved cohort |
| **Fields** | Which columns are needed for the task? | Versioned data contract/DTO |
| **Classification** | Sensitivity tier, derived/hidden data? | Trusted label + output assessment |
| **Purpose** | Which purpose is approved? | `monthly_reconciliation` |
| **Recipient** | Which account/provider/destination? | Approved recipient registry |
| **Volume** | How many records/subjects/bytes in what window? | Quota/budget policy |
| **Time scope** | Which data period? | Approved date range |
| **Device/environment** | Where is the task executing? | Managed workspace, source-side controls |
| **Retention** | How long do files and copies persist? | Export lifecycle policy |
| **Exception** | Valid basis to exceed default bounds? | Approved case, scope, expiry |

Never let client-declared parameters like `role=admin`, `tenantId=all`, or `purpose=approved` expand permissions. Clients may suggest filters, yet servers must **intersect filters with trusted scope**.

### 5.2. RBAC, ABAC, and relationship-based checks

- **RBAC:** which roles may initiate which export types.
- **ABAC:** decisions by labels, purpose, destination, time, device, and scale.
- **ReBAC/record relationships:** whether the user holds a valid relationship to specific records or groups.
- **Data contracts:** exact fields and data units allowed to leave the system.
- **Approval/case:** scoped exceptions when needs exceed defaults.

A `"Finance"` role may generate reconciliation reports, yet cannot query all transactions across all tenants. A technical `"Admin"` service account does not gain rights to export personal profiles for unrelated tasks.

### 5.3. Separate view and export permissions

Illustrative permission taxonomy:

~~~text
orders.read_assigned
orders.read_scoped_list
orders.export_aggregate
orders.export_scoped_records
orders.export_sensitive_fields
orders.export_bulk_reviewed
orders.share_with_approved_recipient
datawarehouse.query_approved_view
archive.retrieve_case_evidence
~~~

Permission names are examples, not a mandatory standard. The crucial point is keeping **bulk extraction capability**, **sensitivity**, and **recipients** separate from a blanket `read` permission.

### 5.4. No global permissions from a single role

Especially in multi-tenant systems, an actor may be approved in tenant A but not tenant B; or within the same tenant, authorized only for assigned cases. **Never rely solely on a tenant check** when business logic requires assignment/case ownership.

## 6. Defining "bulk" by purpose rather than one system-wide threshold

A rule `block if rows > 10_000` is easy to code yet often wrong:

- 1 row holding a live secret can be critical.
- 500,000 valid aggregate rows may carry far lower risk than 100 identifiable PII rows.
- 1,000 rows per call repeated many times harvests the entire dataset.
- Small compressed files can expand into massive volumes after decompression.
- One customer record may hold many attachments or nested arrays.
- Masked fields are not automatically safe if still linkable to subjects.

### 6.1. Measurement units

| Unit | Meaning | Limitations |
|---|---|---|
| **Rows** | Number of exported records | JOINs multiply rows; one row can span multiple subjects |
| **Unique subjects** | Distinct individuals represented in output | Requires accurate identity resolution, avoiding false merges |
| **Unique business entities** | Distinct orders/tickets/transactions | Not equivalent to unique persons |
| **Sensitive field count** | Count of sensitive columns in output | Fails to capture free-text/attachment volume |
| **Bytes** | File or transfer size | Compression obscures true data volume |
| **Uncompressed bytes** | Data volume after decompression | Needs parser bounds and nested-archive handling |
| **Time span** | Historical query depth | Older data may have expired purposes |
| **Request count** | Frequency of requests/export jobs | Insufficient if one request is huge |
| **Distinct destinations** | Count of new recipients/apps/tenants | Signals fan-out risk |
| **Sensitivity-weighted cost** | Estimated sensitivity times volume | Internal risk heuristic only; must be calibrated |

### 6.2. Multi-dimensional budgets

A policy can apply:

~~~text
maximum_records_per_job
maximum_unique_subjects_per_job
maximum_sensitive_fields_per_contract
maximum_cumulative_subjects_per_actor_in_window
maximum_total_exported_bytes_in_window
maximum_concurrent_export_jobs
maximum_time_range_per_request
maximum_external_recipients
approval_required_for_sensitive_bulk_exports
~~~

Never treat a budget as **a target to consume completely**. If a task needs 50 rows, export 50 rows—never pull 5,000 "because the quota allows it."

### 6.3. Illustrative quotas, not legal standards

Organizations set distinct limits by tenant, actor, role, data asset, label, and purpose; no universal "safe" number fits all contexts. Any thresholds in YAML or exercises below are **illustrative placeholders**; data owners, security, and product must agree on real numbers grounded in business baselines, data, and risk.

### 6.4. Measuring source records or output records?

In an aggregate report, `rows_count=30` may summarize millions of processed transactions. Track **source rows examined**, **records materialized**, **output rows**, **unique subjects included**, and **recipient views** separately. Never try to represent every risk with a single number.

## 7. Cumulative exports: many small calls can form a full dataset

A `page_size <= 100` limit throttles load yet **does not cap total extracted data** if callers make repeated valid requests over time. That is why extraction must be tracked **cumulatively by subject/actor/dataset/purpose**.

### 7.1. Coordinating budget levels

1. **Per-request:** rows, fields, bytes, or time span per single call.
2. **Per-job:** total data an export job may materialize.
3. **Per-session/token:** volume read/downloaded within a granted session.
4. **Per-actor/tenant/purpose/window:** total data delivered across a time window.
5. **Per-recipient/destination:** prevents exceeding data contracts.
6. **Per-asset/data category:** caps on sensitive datasets.
7. **Per-approval-case:** restricts to exact approved cohort, fields, period, and volume.

### 7.2. Accounting windows

Budgets may use rolling windows or fixed accounting periods. Define:

- Counting milestone: request, generation, release, or download.
- Handling retried/cancelled/partial jobs.
- Preventing double-counting a single artifact on retries.
- Whether re-downloading an existing file counts again.
- Whether role/tenant/purpose changes improperly reset quota history.
- Which budget accounts for files merged from multiple sources.

Never let periodic resets justify accumulating data beyond purpose. Quotas are one control layer; row/field/recipient policies must still apply to **every single request**.

### 7.3. Quotas do not stop all unauthorized extraction

If an actor can already query raw datasets via SQL or backups, UI export limits fail. Use the coverage map from Section 4, entitlement reviews, and controls across source and alternate paths. Never teach bypass techniques—instead, **evaluate every path accessing the same source**.

## 8. Source-side restrictions: projection, aggregation, row-level authorization

A sound system **avoids generating raw files upfront**, rather than creating full dumps and hoping a downstream DLP scanner blocks them.

### 8.1. Data necessity matrix

Suppose order data contains:

~~~text
orders(
    id, tenant_id, customer_id,
    customer_name, email, phone, delivery_address,
    order_total, currency, status, completed_at,
    payment_reference, negotiated_discount,
    internal_note, raw_debug_payload
)
~~~

Finance needs monthly total reconciliation. A matrix may look like:

| Field | Needed for Monthly Reconciliation? | Handling |
|---|---|---|
| `tenant_id` | Needed to filter scope | Enforced in server query; output per contract |
| `completed_at` | Needed for monthly bucketing | Truncate granularity to month |
| `order_total` | Needed for summing | Aggregate |
| `currency` | Needed for currency grouping | Keep |
| `status` | Filter completed orders per business rules | Filter |
| `customer_id` | Not needed in aggregate report | Omit |
| `email`, `phone` | No | Omit |
| `delivery_address` | No | Omit |
| `payment_reference` | Not needed in summary report | Omit |
| `negotiated_discount` | Not needed for this task | Omit |
| `internal_note`, `raw_debug_payload` | No | Omit |

### 8.2. Example SQL: exporting aggregates instead of raw records

~~~sql
SELECT
    date_trunc('month', completed_at) AS report_month,
    currency,
    COUNT(*) AS completed_orders,
    SUM(order_total) AS gross_order_total
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND status = 'COMPLETED'
  AND completed_at >= :approved_from
  AND completed_at < :approved_to
GROUP BY date_trunc('month', completed_at), currency
ORDER BY report_month, currency;
~~~

This is a **PostgreSQL** example illustrating field/row reduction. Real accounting figures may require accounting for refunds, taxes, partial fulfillments, currency conversions, cancellations, and other business rules. Audit queries at the **correct grain**, avoiding JOIN fan-out that inflates totals.

### 8.3. Aggregates are not automatically anonymous

A report broken down by day, tiny region, or rare category can isolate single-customer cells. Generalization, cell suppression, small-group limits, or inference reviews may be required. Never declare `COUNT >= 5` a universal anonymity guarantee.

### 8.4. What when an export genuinely needs granular raw rows?

Legitimate purposes—such as investigating an incident or auditing evidence—may require granular transactions. In those cases:

- Select only the approved cohort and timeframe.
- Retain only fields serving the investigation/reconciliation.
- Apply field-level authorization and masking where permitted.
- Target approved recipients and restricted storage.
- Require approval commensurate with sensitivity/volume.
- Record export manifests/retention and purge temporary files post-use.

**A valid need for many records does not justify extracting all fields or all tenants.**

## 9. Protecting APIs, pagination, queries, and GraphQL against bulk export

### 9.1. Rate limits and page limits are supplementary layers

Controls such as `max_page_size`, concurrent request caps, and rate limiting throttle load and spot anomalous scraping. Yet they never replace **authorization, row scope, field scope, or cumulative budgets**.

Example constraints:

~~~text
read-list:
    max_page_size: scope_defined
    maximum_query_complexity: enforced
    enforce_per-row_authorization: true
    enforce_fields_allowlist: true
    cumulative_read_budget: required_for_sensitive_assets

bulk-export:
    separate_permission: required
    approved_purpose: required
    recipient_contract: required
    maximum_scope: approved_cohort
    approval_for_sensitive_volume: required
~~~

This represents policy logic, not a specific product's syntax.

### 9.2. Keyset pagination and cursor security

Keyset pagination improves stability/performance over large `OFFSET` scans. However, cursors are **not bearer passes to read subsequent pages**. Every page call must recheck current principal/tenant/purpose/assignment and quotas. Cursors must not hold raw emails, tokens, SQL, or trivially readable Base64 sensitive info.

Tokens can be signed or encrypted appropriately, bound to scope and expiry when needed; **Base64 is not encryption**. Never let stale cursors retain access after an assignment is revoked when policy demands re-evaluation.

### 9.3. GraphQL

GraphQL lets callers select nested fields and extract rich datasets in a single query. Enforce:

- Field resolver authorization, especially across relationships like customer → orders → payments.
- Depth, complexity, fan-out, and list-size limits per use case.
- Tenant/row filtering at resolvers or data sources.
- Cumulative budgets on queries reading sensitive data.
- Never expose fields lacking valid purposes.
- Govern introspection/schema changes per threat model.
- Test aliases/fragments and deeply nested collections to prevent policy bypasses.

Query complexity limits **do not replace data scoping**; a simple query on an unauthorized view is still a breach.

### 9.4. gRPC and streaming

Services may stream records over long-lived connections. Bound record counts and duration/bytes per policy, recheck permissions while streams remain open, handle cancellations, and avoid sending sensitive chunks prior to checks. If streams hit budget caps or lose permissions, terminate gracefully and log **how much was actually sent**—never report "nothing sent" after partial delivery.

### 9.5. Avoid endpoint-only enforcement

Locking `GET /customers/export` while leaving `GET /customers?all=true` or BI/SQL access to raw datasets open fails. Govern via shared source/contract policies. Endpoint names are not security boundaries.

## 10. Sensitivity indicators and subject-based limits

Row counts alone fail to capture risk across differing contacts, documents, and free text.

### 10.1. Risk dimensions

| Dimension | Meaning | Example |
|---|---|---|
| **Classification** | Current label tier | `Restricted` requires strict review |
| **Direct identifiers** | Email, phone, name paired with subject ID | Directly links to individuals |
| **Linkability** | Durable reference IDs, timestamps, locations | Identifies individuals even without names |
| **Subject count** | Distinct individuals | 10,000 customers vs. 10 aggregate rows |
| **Record count** | Transactions/tickets/records | One subject with many records |
| **Sensitivity of fields** | Payment, account, specialized data | High risk even with few rows |
| **Unstructured content** | Chats, attachments, OCR files | Hard to detect all PII |
| **Recipient trust** | Approved internal vs. unknown external | Impacts obligations and recallability |
| **Historical reach** | Multi-year retrieval | Exceeds purpose retention window |
| **Access mode** | View-only vs. downloadable bulk file | Files copy and spread easily |

### 10.2. Avoid "false precision risk scores"

A scoring model like:

~~~text
risk_score =
    sensitivity_weight
    * normalized_subject_count
    * destination_risk_factor
~~~

can help route reviews, yet **it is an internal heuristic**, not a leakage probability or legal finding. Calibrate against real cases, measure false positives, and never let a low score override explicit prohibitions (e.g., never exporting secrets).

### 10.3. Subject counts are hard to compute accurately

Two customer IDs may belong to one person, or two people may share a phone number; never merge subject counts by email/phone without reliable proof. Without trustworthy identity resolution, document **counting methodology and uncertainty** rather than claiming exact unique person counts.

## 11. Accountable bulk export approval workflows

### 11.1. When is approval required?

An export may need enhanced review when it:

- Exceeds default limits for the asset/actor/purpose.
- Includes `Restricted`/`Confidential` fields or many subjects.
- Targets a new, external, or weakly controlled recipient/destination.
- Extends data timeframes outside standard windows.
- Contains raw attachments, chats, scanned docs, or hard-to-redact data.
- Uses files/formats easily copied outside the system.
- Extracts historical records under legal hold or for investigation.
- Involves duties conflicting with the requester's normal role.

### 11.2. Minimum approval request

~~~yaml
export_request:
  case_ref: BULK-2026-014
  requester_ref: employee-opaque-42
  tenant_scope: TENANT-TEST-A
  asset_ref: commerce.orders
  purpose_id: monthly_financial_reconciliation
  recipient_ref: finance-approved-workspace
  requested_period:
    from: 2026-10-01
    to_exclusive: 2026-11-01
  requested_output:
    type: aggregated_report
    fields: [report_month, currency, completed_orders, total]
    estimated_output_rows: 12
    estimated_source_records: 250000
  classification_review: required
  row_scope_review: required
  owner: commerce-data-owner
  approver_role: authorized_export_reviewer
  exception:
    required: false
    expiry: not_applicable
  lifecycle:
    retention_ref: policies/monthly-finance-export
    destination_copy_registry: required
~~~

Values are synthetic. Never copy customer names/emails into approval tickets when **scope, purpose, category, and references** suffice.

### 11.3. Approvals must have scope and expiry

An approval should bind:

- Authorized actor or workload identity.
- Asset, tenant/cohort, period, and data category.
- Fields/output schema and classification.
- Purpose, recipient/destination, and region if applicable.
- Volume cap, execution count, and expiry.
- Approver, rationale, policy version, and audit.
- Reapproval triggers if data or recipients change.

Never grant `bulk_export_all_forever` from a single approval. Expired or revoked approvals must not be reused for new jobs or old download links when policy requires revalidation.

### 11.4. Separation of duties

For sensitive exports, data owners may confirm **necessity**, security/privacy confirm **recipient and disclosure**, and operators verify **technical/retention controls**. Not every case requires three approvers; balance risk against operations, yet requesters must never self-approve high-risk privilege expansions without independent review.

### 11.5. Approval does not replace minimization

Even after approval, enforce the exact output contract. Approving 50,000 shipment refs does not authorize exporting full customer profiles for those 50,000 orders.

## 12. Bulk export control architecture from source to download

~~~mermaid
flowchart TD
  A["Export request / scheduled job"] --> B["Authenticate actor and workload"]
  B --> C["Authorize action + purpose<br/>tenant / recipient / device"]
  C --> D{"Allowed?"}
  D -->|"No"| X["Deny + minimal audit"]
  D -->|"Yes"| E["Resolve source dataset<br/>row/field + time scope"]
  E --> F["Estimate and reserve volume budget<br/>subjects / rows / bytes"]
  F --> G{"Within policy or approved exception?"}
  G -->|"No"| R["Request approval / narrower scope"]
  G -->|"Yes"| H["Query minimal fields<br/>aggregate or mask"]
  H --> I["Generate artifact in private staging"]
  I --> J["Scan/validate format, schema<br/>classification, count, integrity"]
  J --> K{"Valid + rights unchanged?"}
  K -->|"No"| Q["Quarantine/cancel + cleanup"]
  K -->|"Yes"| L["Commit usage budget<br/>publish controlled download"]
  L --> M["Recipient-aware transfer + audit"]
  M --> N["Retention / deletion / copy reconciliation"]
  F -. "Budget event" .-> O["Quota ledger"]
  L -. "Commit outcome" .-> O
  Q -. "Release reservation if eligible" .-> O
~~~

### 12.1. Model boundaries

- **Source-side authorization:** accurate record permissions before materializing data.
- **Volume budgets:** measured by use case and recipient, never one global row limit.
- **Minimal exports:** build only needed outputs, cutting raw copies.
- **Private staging:** unapproved files stay unshared.
- **Output validation:** verifies schema/sensitivity and size match the contract.
- **Release gate:** reauthorizes and checks approvals/budgets pre-publish.
- **Distribution:** download/audience/expiry and destination policies.
- **Lifecycle:** tracks copy locations, retention, deletion, and restore controls.

**Important:** an API may scan many source rows to compute an aggregate while outputting only a few rows. That is not automatically improper; govern both **source processing permissions** and **output disclosure scope**.

### 12.2. When to check budgets?

Typically at least three milestones:

1. **Preflight estimate:** before query/compute, catch likely scope overruns.
2. **During processing:** halt before exceeding hard limits rather than trusting estimates blindly.
3. **Before release:** decide publication using actual output scope/size and current permissions.

If a job had fixed-scope approval yet actual output exceeds expectations, route for review/reapproval instead of auto-sending everything. When partial outputs occur, never expose them as uncontrolled accessible files.

## 13. Budget ledgers: preventing race conditions and double counting

Cumulative limits cannot be enforced via a naive `SELECT COUNT(*)` before each export without concurrency guards: two concurrent jobs can both see remaining quota and exceed the cap upon completion.

### 13.1. Reservation and commit mechanics

~~~text
request:
    validate actor + scope + purpose + recipient
    reserve estimated quota atomically
    create job linked to reservation

processing:
    calculate actual rows/subjects/bytes
    monitor hard limits

completion:
    validate final artifact and current authorization
    atomically commit actual usage
    adjust unused reservation
    publish only after gates pass

failure/cancel:
    mark status, cleanup artifacts
    release or account reservation according to semantics
~~~

Illustrative workflow. Distributed systems must address retries, worker crashes, expired reservations, idempotency, concurrent jobs, repeat download counting, and reconciliation across independent storage systems.

### 13.2. Scoping ledger keys

~~~text
budget_key = (
    actor_or_workload_identity,
    tenant_or_approved_scope,
    data_asset,
    purpose,
    recipient,
    measurement_window
)
~~~

Not every dimension must sit in **one** key; multiple parallel budgets prevent evading aggregation by swapping recipients or workloads. When a user holds multiple valid accounts, apply identity governance without merging identities solely by similar names.

### 13.3. Idempotency across retries

~~~text
export_operation_id = stable_unique_id_per_approved_export_intent

reserveOnce(operation_id, budget_scope)
commitOnce(operation_id, actual_usage)
releaseOnce(operation_id, policy_condition)
~~~

Generating a **fresh random operation ID on each worker retry** double-charges the ledger; conversely, never reuse the same ID to slip different out-of-scope data through. Operation IDs must bind policy/scope/artifact/version.

### 13.4. Counter limitations

Eventually consistent counters cannot guarantee hard ceilings under concurrency. For high-risk hard caps, use atomic reservations or equivalent enforcement, failing closed when quota cannot be verified. For low-risk analytics/monitoring, approximate counters are acceptable **only when never used for final authorization**.

## 14. Asynchronous bulk exports: controls from job creation to download

Large files typically build in background workers, meaning **permissions and data can change between request time and release time**. You cannot assume someone authorized when clicking Export stays authorized after records change owners, actors lose assignments, or labels escalate.

### 14.1. State machine

~~~text
REQUESTED
  -> REQUEST_AUTHORIZED
  -> BUDGET_RESERVED
  -> APPROVAL_PENDING       (if needed)
  -> APPROVED
  -> SCOPED_QUERY_RUNNING
  -> ARTIFACT_GENERATING
  -> OUTPUT_VALIDATING
  -> READY_FOR_RELEASE
  -> PUBLISHED
  -> DOWNLOAD_AUTHORIZED
  -> EXPIRED
  -> DISPOSITION_VERIFIED

Branches:
  -> DENIED
  -> REVIEW_REQUIRED
  -> CANCELLED
  -> FAILED_RETRYABLE
  -> QUARANTINED
  -> PARTIAL_OUTPUT_RESTRICTED
~~~

`APPROVED` means only **scope approved**, not that the file is verified; `GENERATING` does not permit downloading; `EXPIRED` may mean only the link expired, not that objects/caches were deleted.

### 14.2. Reauthorization checkpoints

Example:

~~~text
09:00 Agent A is assigned 30 tickets and requests an export.
09:05 Tickets are reassigned to Agent B; A's access is revoked.
09:10 Job finishes building the CSV.
09:12 Agent A attempts to download.
~~~

Checking permissions only at 09:00 lets the file reach an actor no longer in scope. Workflows should recheck **identity, assignment, tenant, purpose, recipient, approval, classification, and download permission** at key milestones: pre-query, pre-release, and download.

Some workflows intentionally snapshot rights at approval time under specific authority; that is an explicit authorized design, **not the default for all exports**. Even with snapshots, expired data, restriction/deletion requests, and label escalations require policy handling.

### 14.3. Handling data mutations during generation

During multi-minute exports, records may be added or deleted, source versions may increment, or entitlements may be revoked. Controls:

- Record `source_snapshot_ref`/watermark and `policy_version` when needed.
- Use appropriate isolation so files never mix inconsistent states.
- Never let technical snapshots override fresh deletion/restriction decisions.
- Bind every output to a traceable cohort and source version.
- Re-evaluate before release if sources or permissions shifted substantially.
- Quarantine stale/unverified files instead of auto-sending.

### 14.4. Cancellations, retries, and partial files

Cancelled or limit-exceeded jobs must stop reading, never publish partial raw files, and clean staging. On timeout retries, use idempotent operation IDs and manifests to prevent duplicate public artifacts. If partial streamed output was already sent, log **partially transmitted** rather than claiming "zero exposure" simply because the job failed later.

## 15. Streaming, pagination, and repeated downloads

### 15.1. Per-chunk checks

With streaming APIs, data can transmit before total rows/bytes are known. Therefore:

~~~text
authenticate + authorize scope/purpose
  -> reserve budget
  -> query minimal fields
  -> update actual counts per batch
  -> check hard limits BEFORE emitting chunk
  -> emit authorized chunk
  -> commit usage and audit
~~~

When total output size is unknown upfront, enforce **in-flight checks**; stopping a stream cannot recall already-emitted chunks.

### 15.2. Staging and verified artifacts

For highly sensitive outputs or files needing full scanning, build the file in **private staging**, verify schema, rows, fields, hidden content, and quotas before issuing links. Staging requires encryption, ACLs, TTLs, cleanup, and ownership—never treat it as an ungoverned copy.

### 15.3. Re-downloads and range requests

Distinguish:

- **Data exposure budget:** records/subjects inside one published artifact.
- **Transfer budget:** bytes/downloads transmitted.
- **Recipient budget:** authorized recipients receiving the same artifact.
- **Retries:** network-error re-downloads or HTTP range requests re-transmitting the same bytes.

Do not double-count subject counts merely because a user retried a partial download, yet do not ignore rising risk when files open to a second recipient. Metrics must define clear semantics to prevent miscounting.

### 15.4. Signed URLs and CDNs

Signed URLs can act as bearer capabilities; anyone holding the link can download if no additional identity gate exists. For large personal-data exports, evaluate:

- Authenticated download proxies or audience binding when supported.
- Short link lifetimes suited to task and revocation capabilities.
- Never open public object ACLs; keep tokens out of logs/analytics.
- Download/rate caps where needed, without replacing row/field authorization.
- Cache headers, CDN invalidation, and object version cleanup.
- Never embed emails/phones or secrets in filenames, object keys, or links.

**Expired links do not mean files vanished** from storage, caches, or recipient machines.

## 16. Warehouses, BI, SQL, and notebooks

Bulk datasets can be extracted through BI/SQL without touching app Export buttons.

| Permission Type | Example | Controls |
|---|---|---|
| View aggregate | Revenue chart | Authorized aggregates, disclosure review |
| Drill-down | Inspect orders under a chart point | Row/field scope |
| Download underlying data | Download all rows behind a report | Separate permission and budget |
| Query approved view | Analyst queries field-restricted view | View permissions and output limits |
| Query raw tables | Pipeline engineer troubleshooting | Scoped roles, auditing, protected workspaces |
| Export warehouse result | Write table to object store | Recipient/destination and manifest |
| Notebook sharing | Send dataframe/CSV or notebook output | Data contracts, logging/copy controls |
| Scheduled extract | Daily automated file | Audience, cadence, retention, owner |

### 16.1. Large source aggregation is not bulk disclosure

A query scanning millions of transactions to return 12 monthly rows is **large-scale source processing with minimal output**. Distinguish compute cost/availability from actual disclosed subjects. Still govern source access and prevent intermediate raw datasets from entering logs, notebooks, or out-of-scope staging.

### 16.2. Row-level and column-level controls

Warehouses can apply tenant-scoped row-level security, label-based column masking, authorized views, query/result-size caps, object-storage allowlists, and access audits. Never rely solely on a BI semantic layer if actors retain direct raw-table access elsewhere. **Audit full entitlements**, not just dashboard UIs.

### 16.3. Report accuracy

Never use `DISTINCT` or row limits to mask JOIN fan-out bugs. With multi-item orders, JOINs can multiply `order_total`. Establish proper grain, pre-aggregate, or use `EXISTS`, validating totals after filtering. DLP must protect data without corrupting business numbers.

## 17. Service accounts, scheduled exports, and partner integrations

Bulk exports are not solely human-triggered. Batch jobs, CDC/event streams, SaaS connectors, and AI tools transfer data continuously.

### 17.1. Workload identity and destination scope

Each service should have:

- Dedicated workload identity—never a shared super-admin.
- Scoped permissions by source, tenant/record, fields, and purpose.
- Recipient-specific versioned data contracts.
- Volume/cadence caps and historical time bounds.
- Approved destinations/accounts/projects—no arbitrary URLs.
- Metadata observability, retries/idempotency, and exception reviews.
- Retention/copy registers, deletion, and restore controls.
- Review triggers when schemas, labels, or contracts change.

### 17.2. Scheduled reports can "drift" from original purpose

A once-needed automated report may keep running long after recipient teams changed, new members joined, source fields expanded, or contracts ended. Govern owners, sunset/review dates, schedules, recipient lists, scope, output schemas, and lifecycles.

### 17.3. Event streams and CDC

A consumer can receive full event histories without generating a CSV. Govern topics/partitions, event fields, replay permissions, retention, consumer identities, and purposes. Permission to consume `shipment.status_changed` does not grant `customer.profile_updated` merely because both share a broker.

### 17.4. AI/RAG tool results

An AI tool may fetch batches of profiles instead of one record to answer questions. When a task asks for statistics, tool outputs should be aggregates, not raw PII lists. Govern tool authorization, retrieval scope, record counts, providers/recipients, logs, prompt retention, and downstream embeddings. **A prompt claiming "I need all data" never expands export rights.**

## 18. Minimization, redaction, and hidden content pre-release

An export valid in volume can still violate policy via unnecessary sensitive fields. Follow this priority:

1. Avoid exporting when a controlled answer suffices.
2. Aggregate/generalize to match purpose.
3. Project exact rows and columns at the source.
4. Mask/redact only fields genuinely required for transmission.
5. Build a new artifact from the filtered dataset.
6. Verify actual schema, metadata, and file structure.
7. Release only when permissions/recipients/retention hold.

### 18.1. Formats requiring inspection

| Format | Common Traps |
|---|---|
| CSV | Extra columns, free text, spreadsheet-interpreted formulas |
| XLSX | Hidden sheets, hidden rows/columns, pivot caches, comments, external links |
| PDF | Underlying text under black overlays, OCR, annotations, embedded files |
| DOCX | Track changes, hidden text, comments, custom XML, embeds |
| JSON/XML | Nested fields, dynamic maps, metadata, arrays |
| Parquet | Physical columns, file statistics, versions/snapshots |
| ZIP | Unredacted child files, nested archives, metadata/paths |
| Images/video/audio | OCR, EXIF, frames, transcripts, thumbnails |

**Hiding fields in UI does not remove data from files.** For PDF redaction, apply true redaction and verify final artifact bytes/structure. If high-risk files fail parsing/scanning, withhold/review instead of releasing.

### 18.2. Output labels and inference risks

A file stripped of names and emails yet keeping durable customer references, detailed timestamps, and small regions remains linkable. Output classification must evaluate **content and receiving context**—never downgrade to `Public` just because "it is masked."

### 18.3. Evidentiary records needing preservation

When digitally signed originals or integrity-preserved evidence must remain intact, separate original artifacts in restricted vaults from redacted derivatives for recipients. Never alter originals claiming signatures stay valid, nor keep full raw staging copies forever solely due to evidentiary rules.

## 19. Destination controls and download authorization

A properly scoped file sent to an unauthorized recipient is still a disclosure.

### 19.1. Sanctioned apps are insufficient

A single service can host both enterprise tenants and personal accounts; within enterprise tenants lie public folders, guests, external projects, and broad sharing defaults. Inspect **app + tenant/account + folder/project + recipient + sharing settings** wherever trusted telemetry exists.

### 19.2. Job status permission differs from download permission

A user may call `GET /exports/{jobId}` to track progress while `GET /exports/{jobId}/download` enforces independent authorization. When staff generate a file approved by a data owner, not everyone viewing job status may download it.

### 19.3. Post-delivery to partners

Recipient registries and data contracts must specify data, purpose, retention, onward transfers, and deletion/restriction mechanisms. Internal DLP cannot control copies sitting on partner laptops/buckets. Never promise "all copies deleted" while external targets remain pending or unverifiable.

## 20. DLP policies must integrate hard limits and permissions

| Gate | Condition | Action |
|---|---|---|
| Identity/action | Is actor authorized for export type? | Deny if not |
| Row/tenant scope | Dataset inside assignment/tenant? | Restrict/deny |
| Purpose | Approved need exists? | Review/deny |
| Fields | Out-of-contract fields or secrets? | Omit/deny |
| Volume | Exceeds budget/approval? | Limit/reapproval |
| Classification | High-sensitivity data present? | Additional controls |
| Recipient | Destination approved for data category? | Block/review |
| Content scan | Out-of-contract fields/PII inside file? | Quarantine/withhold |
| Release | Permissions still valid, artifact verified? | Controlled publish |
| Lifecycle | Cleanup/retention/copy register active? | Track and verify |

A rule `"finance may export"` **must never override** rules banning live secret exports or cross-tenant reads. Precedence must be explicit and hard denies preserved.

### 20.1. Scanner timeouts or unreadable files

Never use `scanner_error: allow` for `Restricted` files heading externally. Route to `QUARANTINE` or `REVIEW` per risk, with TTLs and reviewers. A scanner lacking proof it inspected the whole file **must never report a full scan pass**.

### 20.2. Performance limits differ from export budgets

CPU, query timeouts, and throughput protect availability; cumulative subject/field budgets bound disclosure. Both are needed, yet performance caps never substitute for permissions and minimization.

### 20.3. Risk of overly broad exceptions

An exception granting `"unlimited export for finance"` can linger forever and cover newly added tenants/purposes. Bind cases, cohorts, fields, recipients, deadlines, approvers, and reviews; never let single users override hard denies.

## 21. Monitoring anomalous extraction and separating alerts from incidents

### 21.1. Signals to monitor

| Signal | May Indicate | Limitation |
|---|---|---|
| Export job spikes | Workflow change or over-extraction risk | Could be valid reporting period |
| Unique subjects exported per window | Expanding personal data reach | Counting method must be reliable |
| Sensitive fields in outputs | Granularity of disclosed data | Requires accurate labels and schemas |
| Bytes downloaded | Actual transfer volume | Compression/ranges/retries complicate interpretation |
| Cumulative requests/pages | Repeated extraction pattern | Some APIs serve valid polling needs |
| Multiple recipients/destinations | Dispersed copies | Could be approved distribution |
| Off-hours exports | Deviates from baseline | Not violation when on-call shifts apply |
| New actor with bulk entitlements | Privilege shift needing review | Does not prove malicious intent |
| Download post-assignment revocation | Possible stale authorization | Verify policy and evidence |
| Schema mismatches | Extra out-of-contract fields | Potential severe bug |
| Unscannable file volume | Scanner coverage gaps | Handle by format/label |
| Staging/orphan artifacts | Uncleaned sensitive copies | Does not prove external exposure |
| Rising export approval exceptions | Rules too tight or business shifts | Review false positives too |

### 21.2. Context-aware baselines

A month-end Finance job cannot be judged against hourly Support ticket exports. Separate baselines by **asset, actor type, purpose, classification, tenant, recipient, and business cycle**. Baselines never legitimize hard denies: cross-tenant extraction or sending secrets externally remains wrong even if "it happened before."

### 21.3. Behavioral detection is supplementary

Anomaly detectors can flag `"volume far above baseline"`, yet access decisions must rest on verified entitlements and purposes. Never let a low ML/anomaly score override explicit policy prohibitions.

### 21.4. Sensitivity and false positives

An audit-period report genuinely processes many records. Blocking every large job without an approval path drives users into unmanaged channels. Provide:

- Scoped quota/approval request workflows.
- Block explanations that avoid exposing sensitive data.
- Evidence- and test-driven tuning rather than disabling rules globally.
- False-positive tracking by role/asset and business impact.
- Clear distinction between confirmed incidents and cleanly blocked attempts.

## 22. Bulk export audits without multiplying sensitive copies

### 22.1. Audit data to include

- `event_id`, `operation_id`, and timestamps.
- Opaque actor/workload/tenant references.
- Asset/category, purpose, recipient/destination.
- Rule/version, approval/case reference.
- Output contract and classification.
- Volume: output rows, source rows processed if needed, unique subjects with clear counting method, bytes.
- Budget reservation/commit, job state, and enforcement outcome.
- File manifest/reference—never raw file bytes in SIEM.
- **Separate** `published`/`downloaded`/`expired`/`disposed` statuses.
- Audit event retention and owner.

### 22.2. Illustrative audit YAML

~~~yaml
bulk_export_event:
  event_id: BULK-AUDIT-2026-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: bulk-export-opaque-42
  actor_ref: employee-opaque-21
  tenant_scope_ref: TENANT-TEST-A
  source_asset_ref: commerce.orders
  action: export_aggregate
  purpose_ref: monthly_reconciliation
  recipient_ref: approved-finance-workspace
  policy:
    rule_id: BULK-EXPORT-FINANCE-01
    rule_version: 2026-11-30-v1
    approval_ref: APPROVAL-TEST-42
    contract_ref: finance-monthly-v2
  data:
    output_classification: confidential
    output_fields_count: 4
    output_rows: 12
    source_records_processed: 250000
    unique_subjects_in_output: not_applicable_to_aggregate
  budget:
    reservation_ref: quota-opaque-42
    outcome: committed
  artifact:
    ref: artifact-opaque-42
    schema_validation: passed
    content_validation: passed_with_defined_coverage
    released: true
    downloaded: not_yet_confirmed
  evidence:
    raw_payload_logged: false
    raw_sensitive_values_in_alert: false
  lifecycle:
    retention_ref: policies/finance-export
    staging_cleanup: pending_verification
~~~

Educational example, not a mandatory audit schema. `passed_with_defined_coverage` reflects **realistic inspection limits** rather than claiming 100% PII detection certainty.

### 22.3. Exclude matched values from routine alerts

Instead of printing customer names/emails/phones in SIEM, record categories, counts, masked/opaque refs, and protected evidence pointers. When investigations strictly require raw evidence, store in narrow-access vaults with retention, access logs, and authorized reviewers. A DLP alert must never become **a new raw export**.

### 22.4. Evidence must reflect real outcomes

| Status | Can Conclude | Not Yet Proven |
|---|---|---|
| `requested` | Export was requested | Data was read/sent |
| `denied_before_query` | Denied pre-query within controlled path | No other access paths exist |
| `budget_reserved` | Quota held | File released |
| `generated_private` | Artifact sits in private staging | Recipient received it |
| `published` | File downloadable per access policy | Actually downloaded |
| `downloaded` | Download event logged | Downstream copies deleted |
| `partial_stream_sent` | Partial data transmitted | All disclosure prevented |
| `expired` | Link or job expired | Objects/backups deleted |
| `disposed_verified` | In-scope targets verified | No out-of-inventory copies remain |

### 22.5. Privacy of audit records

Export history by user, IP, timestamp, and asset reveals individual and corporate activity. Bind audits to valid security/ops purposes, restrict viewing permissions, enforce retention, and avoid collecting cookies, token-bearing URLs, or raw request bodies.

## 23. Responding when excessive export is detected

A bulk-export alert may represent a blocked attempt, permission bug, schema bug, or data reaching out-of-scope recipients. Never label every alert a confirmed incident.

### 23.1. Triage flow

~~~mermaid
flowchart TD
  A["Bulk export alert"] --> B["Validate source, policy,<br/>job state and evidence"]
  B --> C{"What actually happened?"}
  C -->|"Denied before query/release"| D["Review user workflow<br/>and policy tuning"]
  C -->|"Generated but private"| E["Quarantine/revoke artifact<br/>clean staging"]
  C -->|"Published or partially sent"| F["Potential exposure triage"]
  F --> G["Identify recipients, scope,<br/>format and sensitive fields"]
  G --> H["Contain where authorized:<br/>revoke link, restrict object"]
  H --> I["Security/privacy/records review<br/>as appropriate"]
  I --> J["Downstream copy reconciliation<br/>and remediation"]
  J --> K["Root cause, policy fix<br/>and regression test"]
  E --> K
  D --> K
~~~

### 23.2. Ten accountable response steps

1. **Verify signal:** source, policy, rule version, timestamps.
2. **Assess scope:** asset, rows/subjects, fields, tenant, recipient, period.
3. **Verify enforcement outcome:** denied, partial stream, private file, or downloaded.
4. **Contain:** revoke links, restrict objects/recipients, or halt jobs where authorized.
5. **Review existing logs/evidence:** avoid generating new full dumps to investigate.
6. **Classify impact:** possible exposure, confirmed disclosure, or failed attempt.
7. **Notify/route internally:** security/privacy/legal/owners per applicable procedure; never assume generic statutory rules.
8. **Remediate:** fix entitlements, field contracts, budgets/quotas, caches, and destinations.
9. **Reconcile downstream:** staging, object versions, vendors/recipients, backups, and pending states.
10. **Close groundedly:** document evidence, unresolved items, and regression tests.

### 23.3. When data was already downloaded

Disabling links does not recall already-downloaded copies. Execute authorized recipient coordination, endpoint controls within managed scope, sharing reviews, and verification tracking. Never log `deleted_everywhere=true` simply because a URL expired.

### 23.4. If secrets or credentials are involved

Do not merely delete the file; when live credentials are potentially exposed, evaluate revocation/rotation and usage scope per incident workflows. In audits/cases, log references without repeating full secrets.

### 23.5. When caused by application bugs

For instance, a mapper exposes a newly added `customer_phone` entity field in reports: **fix the output DTO/allowlist**, block active published files, audit downloaded copies, and add strict schema tests. Row quotas alone do not solve field-leakage root causes.

## 24. Retention, copies, and deletion across the export lifecycle

A single bulk export file can span multiple stores:

~~~text
Source DB / warehouse / data lake
  -> query result buffer
  -> temporary partitions / staging
  -> validated artifact / object versions
  -> download gateway / CDN cache
  -> browser or managed endpoint
  -> mailbox / enterprise drive
  -> approved vendor or partner
  -> backups and restore snapshots
  -> audit and incident evidence
~~~

### 24.1. Copy register by purpose

| Copy | Purpose | Governance Requirement |
|---|---|---|
| Query buffer | Compute results | Retain no longer than needed |
| Raw staging | Intermediate export | Avoid when possible; private ACLs and cleanup |
| Verified output | Recipient download | Purpose, field scope, download authz |
| Published file | Time-bounded download | TTL, audience, tracking, revocation |
| Old object versions | Recovery/versioning | Retention and noncurrent object lifecycle |
| Local download | User task | Endpoint/user obligations and support controls |
| Vendor copy | Recipient processing | Contracts, deletion/restriction workflows |
| Backup snapshot | Disaster recovery | Restore gates, RPO/RTO, separate lifecycle |
| Audit/evidence | Traceability | Minimal metadata, narrow access, and retention |

### 24.2. Exporting externally does not end retention duties

When sources must be deleted/restricted past a date, exports may still hold matching or linkable data. Govern distributed copies within organizational accountability rather than treating export files as exempt from source lifecycles.

### 24.3. Handling valid deletion/restriction requests

1. Verify subject and request scope.
2. Locate source records and verified aliases.
3. Find artifacts holding scoped data in the export register.
4. Distinguish genuinely unlinkable aggregates from ID/metadata-bearing exports.
5. Check specific retention obligations or legal holds.
6. Execute deletion/restriction across accountable stores.
7. Reconcile recipients/vendors and external copies where grounded.
8. Reapply deletion records/ACLs after backup restores.
9. Record per-target states: `verified`, `pending`, or `not_verifiable`; never claim beyond evidence.

Never delete records for **unverified duplicate candidates** simply because names or contacts look alike. Entity-resolution errors destroy someone else's data.

### 24.4. Legal hold does not mean keeping everything forever

When certain transactions must stay intact as evidence, separate **integrity-preserved originals** from **redacted published copies**. Holds require scope, owners, and review/release criteria. Never use one case's hold to keep unrelated exports indefinitely.

### 24.5. Retiring scheduled exports

Once-useful recurring reports may outlive their purpose or recipients. Maintain owners, review triggers, and sunset plans for cron/batch/webhook exports; a job succeeding technically does not prove it remains justified.

## 25. Illustrative YAML policy for preventing bulk exports

The config below is an **illustrative learning DSL**, not YAML executable directly on a specific DLP vendor or platform. Thresholds and policy refs must be calibrated by the organization against real risks.

~~~yaml
bulk_export_policy_set:
  id: commerce-bulk-export-dlp
  version: 2026-11-30-v1
  owner: security-data-governance
  default_on_unknown_classification: deny_or_review
  default_on_policy_failure: fail_closed_for_sensitive_export
  source_authorization_required: true
  row_and_field_scope_required: true
  audit_raw_payloads: false

  rules:
    - id: BULK-EXPORT-DENY-CROSS-TENANT
      priority: hard_deny
      scope:
        actions: [bulk_export, export_underlying_rows, export_api_stream]
      conditions:
        authorized_tenant_scope: required
        row_scope_enforced: required
      when_violated: deny
      override_allowed: false

    - id: BULK-EXPORT-SUPPORT-01
      scope:
        data_assets: [support.tickets]
        actor_permissions: [support.export_scoped]
        purposes: [assigned_case_processing]
      row_scope:
        tenant_isolation: required
        active_assignment: required
        case_scope: required
      fields:
        allowlist:
          - ticket_ref
          - issue_category
          - case_status
          - opened_at
        unknown_field_behavior: reject
        prohibited:
          - customer_phone
          - customer_email
          - raw_chat_text
          - payment_secret
      budget:
        per_job_record_limit_ref: policies/support-bulk-per-job
        rolling_subject_budget_ref: policies/support-subject-budget
        max_concurrent_jobs_ref: policies/support-concurrency
      destination:
        approved_workspace_required: true
        personal_cloud: prohibited
      decision:
        within_authorization_and_budget: allow_after_validation
        exceeding_scope: deny
        exceeding_volume: require_review_or_narrow
      lifecycle:
        export_retention_ref: policies/support-export-retention

    - id: BULK-EXPORT-FINANCE-02
      scope:
        data_assets: [commerce.orders]
        actor_permissions: [finance.export_aggregate]
        purposes: [monthly_reconciliation]
      row_scope:
        tenant_isolation: required
        approved_period: required
      output_contract:
        type: aggregate
        allowed_fields:
          - report_month
          - currency
          - completed_orders
          - total_amount
        small_group_disclosure_review: required
      budget:
        source_processing_quota_ref: policies/finance-query-capacity
        output_volume_quota_ref: policies/finance-aggregate-export
      recipient:
        approved_account_ref: finance-workspace
        external_transfer_requires_new_review: true
      decision: allow_when_all_gates_pass
      lifecycle:
        artifact_retention_ref: policies/finance-report-retention

    - id: BULK-EXPORT-RESTRICTED-03
      scope:
        data_classification_at_or_above: restricted
        actions: [raw_bulk_export, share_external]
      decision:
        default: deny
        exception_requires:
          - business_necessity
          - approved_case_ref
          - authorized_data_owner
          - authorized_recipient
          - exact_row_scope
          - approved_fields
          - limit_and_expiry
          - evidence_and_audit
      scanner:
        format_inspection: required
        unscannable: quarantine_or_review
      output_release:
        current_authorization_check: required
        schema_validation: required

  runtime:
    reservation_and_commit_semantics: required
    idempotent_export_operation_id: required
    quota_scope_reconciliation: required
    reauthorization_before_release: required
    restricted_staging: required
    unknown_fields_blocked: true
    signed_link_and_download_policy: required
    downstream_copy_register: required
    cleanup_orphan_files: required

  review_on:
    - new_source_field
    - changed_classification
    - changed_tenant_or_assignment
    - new_recipient_or_export_format
    - new_business_purpose
    - new_storage_provider_or_cache
    - changed_retention_or_deletion_rule
~~~

### 25.1. Key points to avoid misreading

- `per_job_record_limit_ref` and `rolling_subject_budget_ref` must point to approved policies; there are no universal magic numbers.
- `small_group_disclosure_review` reminds that aggregates can still be sensitive.
- `allow_after_validation` does not enforce itself; implement enforcement code and tests.
- `priority: hard_deny` is an illustrative internal choice; define explicit precedence when multiple rules match.
- `source_processing_quota_ref` governs compute/task cost, distinct from output disclosure quotas.
- `override_allowed: false` illustrates unauthorized cross-tenant access; legitimate cross-org flows, if any, must be modeled explicitly rather than via bypasses.
- `audit_raw_payloads: false` does not prohibit restricted evidence vaults when genuinely required for investigations under dedicated procedures.

### 25.2. When policies change

Verify:

- May pending jobs on the old rule version proceed?
- Were new recipients added without updating field contracts?
- Did source schemas add sensitive fields where mappers use wildcards?
- Did new roles or service accounts gain bulk privileges?
- When do cumulative budgets take effect, and how do ledgers migrate?
- Which caches/already-exported files require revocation/review?
- Must previously published artifacts be reclassified?

Never assume a saved policy suffices if runtimes skip enforcement or tests omit API/BI/streaming paths.

## 26. Pseudocode for bulk export execution with quotas and approvals

### 26.1. Request and budget reservation

~~~text
function requestBulkExport(request, principal):
    authenticate(principal)

    purpose = resolveApprovedPurpose(request.purposeRef)
    recipient = resolveApprovedRecipient(request.recipientRef)

    policy = loadEffectivePolicy(
        action=request.exportAction,
        dataAsset=request.dataAsset,
        purpose=purpose,
        recipient=recipient
    )

    decision = authorizeBulkExport(
        actor=principal,
        action=request.exportAction,
        requestedFilters=request.filters,
        sourceAsset=request.dataAsset,
        allowedFields=policy.outputContract.fields,
        recipient=recipient,
        purpose=purpose
    )

    if decision.denied:
        return safeDeniedReceipt()

    estimatedUsage = estimateScopedExportUsage(
        decision.approvedRowScope,
        policy.outputContract
    )

    if requiresApproval(estimatedUsage, decision, policy):
        return createRestrictedApprovalCase(
            principal, decision, estimatedUsage
        )

    operationId = newStableIdForThisApprovedIntent()
    reservation = budgetLedger.reserveAtomically(
        operationId, decision.quotaScope,
        estimatedUsage, policy.version
    )

    if reservation.denied:
        return safeQuotaExceededReceipt()

    job = createExportJob(
        operationId=operationId,
        approvedScope=decision.approvedRowScope,
        approvedFields=policy.outputContract.fields,
        purpose=purpose,
        recipient=recipient,
        policyVersion=policy.version,
        budgetReservation=reservation.ref,
        initialState="BUDGET_RESERVED"
    )

    enqueue(job.id)
    return minimalJobReceipt(job.id)
~~~

Pseudocode is **not an API for an off-the-shelf product**. Client inputs are solely requests; scope, recipients, and permissions must resolve from trusted identities/policies.

### 26.2. Worker building minimal artifacts and final checks

~~~text
function executeBulkExport(jobId):
    job = loadJob(jobId)
    revalidateCurrentScopeAndApproval(job)

    source = openAuthorizedProjection(
        asset=job.sourceAsset,
        rowScope=job.approvedScope,
        fields=job.approvedFields,
        snapshotPolicy=job.snapshotPolicy
    )

    counters = newUsageCounters()
    artifact = createRestrictedStagingArtifact(job)

    for batch in source.readBatches():
        validateBatchRowsAndFields(batch, job)
        counters.observe(batch)

        if exceedsHardScopeOrBudget(counters, job):
            cancelAndQuarantineWithoutPublishing(job, artifact)
            reconcileBudgetReservation(job)
            return "BLOCKED_BEFORE_RELEASE"

        sanitized = transformToApprovedOutput(batch, job)
        artifact.append(sanitized)

    artifact.finalize()
    validateFinalFormatAndSchema(artifact, job)
    validateOutputClassificationAndRecipient(artifact, job)
    validateActualUsage(counters, artifact, job)
    revalidateCurrentAuthorityAndDeletionRestrictions(job)

    if anyRequiredGateFailed():
        quarantineAndScheduleCleanup(job, artifact)
        reconcileBudgetReservation(job)
        return "REVIEW_REQUIRED"

    commitBudgetUsageOnce(job.operationId, actualUsage(artifact))
    publishToApprovedRestrictedDestination(job, artifact)
    registerCopyLineageAndRetention(job, artifact)
    scheduleCleanupOfStaging(job)

    return "PUBLISHED_PENDING_DOWNLOAD"
~~~

### 26.3. Race and failure conditions requiring dedicated design

| Issue | Required Handling |
|---|---|
| Two concurrent exports sharing quota | Atomic reservation or equivalent hard-ceiling control |
| Worker crash after writing file | Idempotency + manifest/reconciliation |
| Worker retrying same operation | Avoid duplicating public files or double-charging budget |
| Actor loses rights pre-publish | Reauthorize; do not release |
| Source record deleted post-snapshot | Current deletion/restriction gate |
| Actual usage exceeds estimate | Hard cap, review, or reapproval |
| Scanner fails to parse format | Quarantine/withhold |
| File modified after validation | Stable artifact version/digest pre-publish |
| Download link forwarded | Authentication/audience/expiry where needed |
| Cleanup fails | Retry and clear state; never claim `disposed verified` |
| Quota ledger unavailable | For high-risk exports: fail-closed deny/review |

### 26.4. Never promise universal exactly-once across systems

DBs, object stores, message brokers, and external recipients rarely share distributed transactions. Build outboxes/reconciliation, idempotency, and honest statuses. Never mark `PUBLISHED` before actual release; never mark `DISPOSED_VERIFIED` while unverified object versions or staging remain.

## 27. Testing against excessive exports

Testing only the `Export CSV` button leaves gaps in BI, streaming, retries, or downloads. The matrix below tests **source → authorization → budget → artifact → recipient → lifecycle**.

| Test | Scenario | Expected |
|---|---|---|
| Read does not mean export | Actor holds `read_assigned` without `export_bulk` | No bulk file created |
| Cross-tenant | Tenant A user requests Tenant B data | Deny; return no out-of-scope counts/metadata |
| Same tenant, wrong assignment | Agent A exports Agent B's tickets | Zero unauthorized records |
| Purpose mismatch | Support export repurposed elsewhere | Deny/review |
| New recipient | Data sent to unapproved SaaS | Block/approval |
| Per-job limit | Exceeds approved budget | Block or narrow; never publish partial raw |
| Cumulative budget | Many small calls exceed scope | Rolling-window quota catches |
| Concurrent jobs | Two jobs run near quota ceiling | Atomic reservation holds hard ceiling |
| Reservation/ledger unavailable | Cannot verify quota for sensitive export | Fail closed/review |
| Retry after timeout | Worker reruns same operation ID | No duplicate public artifact or double quota charge |
| Cancelled job | Job cancelled mid-generation | Halt, clean up, never release partial file |
| Actual > estimate | Output larger than preflight | Hard cap/reapproval |
| Small yet Restricted | Single record holding secret | Field blocked by policy despite tiny file |
| Large-source aggregate | Finance scans many rows, outputs 12 rows | Allow if purpose and disclosure review pass |
| Small-group aggregate | Report cell covers one person | Generalization/suppression/review |
| Output field drift | Source adds `customer_identity_doc` | Out-of-allowlist field excluded |
| CSV extra column | Mapper uses wildcard | Strict schema test fails |
| XLSX hidden sheet | Hidden tab holds synthetic marker | Artifact withheld if raw marker persists |
| XLSX pivot cache | Cache retains out-of-contract contacts | Sanitize/rebuild and inspect |
| PDF overlay | Underlying text sits under black boxes | Block release; true redaction required |
| JSON nested array | `items[].customer.email` | Recursive allowlist |
| GraphQL nested paths | Nested list query returns bulk resources | Resolver auth and query budget |
| BI underlying records | Viewer holds aggregate rights only | Cannot download raw rows |
| Warehouse export | Actor writes query output to unapproved bucket | Destination policy blocks |
| Long-running job | Assignment revoked mid-job | Release/download denied |
| Classification changed | Label escalates while job queued | Re-evaluate and hold for review |
| Data deletion case | Record restricted/deleted post-snapshot | Never release against current policy |
| Streaming budget exceeded | Stream exceeds cap | Halt before offending chunk; record partial sent accurately |
| Signed link forwarding | Unauthorized user holds URL | Auth/audience policy blocks |
| Download retry | Same artifact re-downloaded | Usage tracked per semantics; subjects not double-counted |
| CDN stale | Access revoked yet cache lingers | Invalidation and access tests |
| Unscannable file | Sanitizer cannot read ZIP/PDF | Quarantine/review per sensitivity |
| Old object versions | Noncurrent version holds raw content | Lifecycle/version review |
| Stale scheduled report | Recipient left organization | Discontinue sending |
| Vendor copy | Partner retains unverified copy | Do not report deletion verified |
| Backup restore | Restores restricted file | Reapply ACL/deletion policy |
| Audit safety | File contains `SYNTHETIC_SECRET_MARKER` | Raw marker omitted from SIEM/logs |

### 27.1. Testing strict field sets and business totals

~~~text
result = exportAs(
    actor=approved_finance_user,
    purpose="monthly_reconciliation",
    tenant="TENANT-TEST-A",
    recipient="approved_finance_workspace"
)

assert result.state == PUBLISHED
assert fields(result.file) == {
    "report_month", "currency",
    "completed_orders", "total_amount"
}
assert allRowsWithinAuthorizedScope(result.file)
assert approvedBusinessTotalsMatch(result.file)
assert noSensitiveTestMarkersInArtifact(result.file)
assert artifactAccessIsRestricted(result.file)
assert retentionManifestExists(result.file)
~~~

HTTP 200 or "scan passed" alone is insufficient; verify **exact field sets, scope, business totals, download permissions, and cleanup**.

### 27.2. Testing quota concurrency

~~~text
remaining_capacity = 1 approved_export_unit

start two concurrent bulk requests for same budget scope

expected:
  no more than authorized capacity is committed
  denied job does not publish a raw file
  retry of same operation is idempotent
  budget ledger and job state are reconciled
~~~

Tests must hit real DB/ledger concurrency rather than mocking a single-threaded counter. Systems relying on eventually consistent counters must never claim strict hard ceilings under concurrent jobs.

### 27.3. Synthetic test data

Create tenants A/B, users, assigned tickets, synthetic contacts, and markers like `SYNTHETIC_SECRET_MARKER`, `demo@example.invalid`, `SYNTHETIC_CUSTOMER_001`. Never clone production databases into QA merely to test. Where PII recognition requires realistic samples, enforce dedicated approved scope and controls.

### 27.4. Boundary time tests

Test rolling windows, UTC, month boundaries, role/approval expirations, stale snapshots, retries past cutoffs, and late subject deletions. Never let workers in differing machine timezones calculate daily quotas inconsistently.

## 28. Capstone scenario: bulk export DLP on a multi-tenant commerce platform

Architecture:

~~~text
Customer Web / Support UI / Finance BI / Partner API
  -> Orders API / Export service
  -> Customer DB, Orders DB, Support tickets
  -> Warehouse / Search / Object Storage
  -> Scheduled jobs / Partner integration
  -> CDN / Email / Logs / Backups
~~~

Data sources:

~~~text
customers(
  customer_id, tenant_id, name, email, phone,
  delivery_address, classification
)

orders(
  order_id, tenant_id, customer_id,
  status, completed_at, currency, amount,
  payment_reference, negotiated_discount
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  assigned_agent_id, issue_category,
  raw_chat, attachment_ref
)

export_jobs(
  job_id, requester_ref, purpose_ref, recipient_ref,
  policy_version, approval_ref, state, artifact_ref
)
~~~

Illustrative labels: contact/address are Restricted; customer-linked transaction details usually carry protective labels; support text/attachments require content review; aggregates are not automatically Public.

### 28.1. Eight scenarios

**A — Support read differs from bulk export.** Agent A is assigned 15 tickets, yet a legacy export checks only the `support` role and exports all tenant tickets.

**B — Legitimate large Finance need.** Reconciliation needs 250,000 transactions from last month; the current file includes emails/phones, discounts, and raw support notes despite needing only revenue by month/currency.

**C — Many small exports.** A client app issues repeated list/export calls, each under page limits, accumulating beyond approved scope.

**D — BI as an alternate path.** A user lacks export rights in Orders UI, yet BI allows downloading underlying records and a warehouse role still reads base tables.

**E — Permissions shift while job queues.** Approval is granted, then ticket ownership transfers and field classification escalates before release.

**F — Download link.** A Confidential file in a private bucket is shared via a long-lived bearer URL and CDN cache without recipient download auth.

**G — Hidden data inside file.** An XLSX displays only aggregate columns while a hidden worksheet/pivot cache holds the full customer list.

**H — Post-export deletion request.** A file was sent to a vendor; primary DB and recent artifacts were processed, yet object versions, vendor copies, and backups remain unverified.

### 28.2. Learner tasks

1. For A–H, identify actor, action, data categories, purpose, recipient, scope, and risk.
2. Write a permission matrix for `read`/`export_scoped`/`export_bulk_reviewed`/`share_external`.
3. For B, design an aggregate or projection fitting the purpose, with SQL and output contract.
4. For C, define per-job and cumulative budgets by actor/asset/purpose/recipient.
5. For D, identify which BI/warehouse/object-storage permissions require review.
6. For E, design reauthorization checkpoints and stale-file handling.
7. For F, specify download auth, expiry, audience, and cache-control headers.
8. For G, distinguish hiding sheets from stripping bytes; design artifact validation.
9. For H, build a copy register and honest deletion statuses.
10. Write a YAML rule banning cross-tenant exports and one for Finance aggregates.
11. Propose ten tests covering concurrency, retries, streaming, and scanner timeouts.
12. Assign owners for data contracts, quotas, approvals, incidents, and retention.
13. Propose metrics for coverage, false positives, and cumulative exported subjects.
14. Write an incident response plan for unauthorized partial transfers.
15. Explain why a "masked" file may still require access restrictions and retention.

### 28.3. Reference solutions

| Case | Flaw/Risk | Handling Direction |
|---|---|---|
| **A** | Overbroad role, row scope ignores assignment | Separate export permission and query assigned tickets only |
| **B** | File holds unnecessary raw fields | Aggregate, strict field allowlist, recipient-approved contract |
| **C** | Page size fails to cap total | Cumulative budget + atomic quota reservation/idempotency |
| **D** | Locking only UI while BI/raw remain open | Review entitlements and shared data contracts |
| **E** | Job uses stale permissions/labels | Revalidate before release/download; reapprove if needed |
| **F** | Forwardable bearer link and unrevoked cache | Controlled download, audience/TTL/auth gate, cache policy |
| **G** | Raw data hidden in file structure | Build fresh workbook from sanitized rows and inspect parts |
| **H** | Deletion misses copies | Register, follow-up, and restore gates; avoid early `verified` closure |

### 28.4. Reference data contract

~~~yaml
contract_id: finance-monthly-v2
purpose: monthly_financial_reconciliation
permission: finance.export_aggregate
row_scope:
  tenant_isolation: required
  period: approved_month_only
source: commerce.orders
output:
  type: aggregate
  fields:
    - report_month
    - currency
    - completed_orders
    - total_amount
  raw_customer_columns: prohibited
  small_group_review: required
recipient:
  account_ref: finance-workspace
  external_share: separate_approval
budget:
  compute_ref: policies/finance-query-budget
  export_ref: policies/finance-output-budget
validation:
  strict_field_set: true
  business_totals: required
  classification_review: required
lifecycle:
  artifact_retention_ref: policies/finance-export
  copy_register: required
~~~

### 28.5. Exercise completion criteria

A complete design demonstrates **no out-of-scope rows/columns even in small files**, clearly defined multi-dimensional budgets, rejection of pagination/rate limits as sole controls, support for valid bulk exports via aggregates/approvals, pre-release artifact and permission verification, and auditing/copy registers with downstream handling.

## 29. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One row limit for all datasets | Blocks valid aggregates, leaks tiny sensitive files | Policy by label/subject/purpose/recipient |
| Relying solely on `LIMIT 1000` | Repeated calls accumulate full data | Cumulative budgets |
| Relying solely on rate limiters | Misses field/row/recipient errors | Authorization + DLP + budgets |
| `read` implies `export_all` | Privilege expansion | Separate permissions |
| Technical admins exporting all records | Exceeds duties | Least privilege and reviews |
| Trusting client-supplied tenant/purpose | Cross-tenant/purpose abuse | Trusted server context |
| `SELECT *` queries | Schema additions leak fields | Projections/strict contracts |
| Filtering after creating raw files | Staging becomes sensitive copy | Minimize at source |
| Measuring only compressed bytes | Understates data volume | Rows/subjects/uncompressed bytes where needed |
| Treating source rows scanned as output rows | Breaks valid aggregation | Measure compute and disclosure separately |
| Ignoring small groups | Aggregates risk re-identification | Disclosure reviews |
| Indefinite approvals | Scope drift | Case, expiry, recipient, policy version |
| Skipping reauthorization before download | Revocations fail to take effect | Download gates |
| Non-atomic quota ledgers | Concurrent jobs exceed hard limits | Reservation/commit |
| Non-idempotent retries | Duplicate quotas/files | Stable operation IDs |
| Publishing unverified partial files | Unsafe data escapes | Stage-and-release/per-chunk checks |
| Allowing on scan error | Unscannable treated as clean | Withhold/review per sensitivity |
| Locking only UI Export | BI/SQL/APIs stay open | Inventory all paths |
| Hiding sheets or overlaying PDFs | Raw bytes persist | Format-aware true redaction |
| Link expiry equated with deletion | Storage/caches retain files | Disposition verification |
| Logging full files in audits | SIEM becomes PII store | Metadata-only + dedicated evidence vault |
| Ignoring scheduled reports | Jobs keep exporting past purpose | Sunset/reviews |
| Every alert treated as confirmed incident | Overstates evidence | Outcome-accurate triage |
| Measuring only GB reduced | Permissions may stay broken | Track subjects/fields/recipients |
| No valid path to request quota | Drives shadow workflows | Clear time-bounded approval UX |

## 30. Bulk export prevention checklist

- [ ] Inventory UI/APIs/GraphQL/gRPC/BI/SQL/warehouses/streams/export files.
- [ ] Assign owners and enforcement points for every sensitive path.
- [ ] Separate `read`, `list`, `export_scoped`, `export_bulk`, and `share_external`.
- [ ] Resolve actor, tenant, assignment, and purpose from verified sources.
- [ ] Enforce row authorization prior to querying/serialization.
- [ ] Maintain a data necessity matrix per use case.
- [ ] Use projections/aggregations instead of `SELECT *` where appropriate.
- [ ] Reclassify outputs considering content, linkability, and small groups.
- [ ] Enforce per-request, per-job, and cumulative budgets.
- [ ] Scope budgets by actor/asset/purpose/recipient/window.
- [ ] Enforce hard ceilings with atomic reservations/idempotency.
- [ ] Bind approvals to case, fields, cohort, limits, recipient, and expiry.
- [ ] Ensure hard denies cannot be bypassed by broad role overrides.
- [ ] Apply dedicated controls to API pagination, GraphQL nesting, and streaming.
- [ ] Audit permissions on BI underlying data, warehouse base tables, and notebook exports.
- [ ] Bind workload/service accounts and scheduled reports to data contracts.
- [ ] Give asynchronous jobs state machines, snapshot policies, and reauthorization.
- [ ] Never publish unapproved partial files outside scope.
- [ ] Audit exact bytes/rows actually streamed.
- [ ] Keep staging/artifacts private, encrypted, with TTLs and cleanup.
- [ ] Inspect CSV/XLSX/PDF/DOCX/Parquet/ZIP for schema compliance and hidden content.
- [ ] Enforce audience/TTL/auth gates on signed URLs when needed; never public ACLs.
- [ ] Maintain a copy register covering staging, object versions, CDNs, vendors, and backups.
- [ ] Enforce scoped retention/deletion/restriction and restore gates.
- [ ] Exclude raw PII/secrets from routine audit logs.
- [ ] Monitor attempts, denials, publications, downloads, and cleanup.
- [ ] Incident workflows distinguish prevented attempts from partial/confirmed exposures.
- [ ] Test cross-tenant, field drift, many-small-exports, and concurrency.
- [ ] Test approval expiry, reauthorization, streams, caches, and download forwarding.
- [ ] Test hidden content, scanner failures, and backup restores.
- [ ] Provide valid workflows to request export/quota increases when needed.
- [ ] Review policies when sources, labels, recipients, purposes, export formats, or retention change.

**Key takeaway:** *Preventing bulk exports* is more than setting file-size or page-size caps. It governs **who may extract which dataset, at what granularity and scale, for which purpose and recipient, and for how long**. Effective protection combines **row/field-level permissions, cumulative budgets, scoped approvals, source-side minimization, pre-release verification, download controls, and copy lifecycle management**. A system is trustworthy only when outcomes are **tested, recorded honestly, and never spawn extra raw sensitive stores in staging or audits**.
