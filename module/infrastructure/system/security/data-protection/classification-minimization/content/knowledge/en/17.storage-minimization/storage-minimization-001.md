# Do Not Store Unnecessary Copies — Storage Minimization Across the Data Lifecycle

## 1. Why Must Data Copies Be Restricted?

**Do not store unnecessary copies** is a design and operational principle under which every creation, synchronization, or retention of a data copy must have a **specific purpose, an accountable owner, minimal information scope, a defined storage location, and a managed lifecycle**. If a requirement can be met by authorized access to the source, transmitting data-minimized results, or using aggregated information, the organization should not create another intact copy.

This is a concrete expression of **storage minimization**, closely tied to **data minimization** (processing only the information needed for the purpose), **classification** (protecting by sensitivity level), **purpose limitation**, and **retention/deletion** (retaining and deleting according to the lifecycle).

For example, the analytics team needs to know the number of late deliveries per month. Instead of copying the entire `orders` table along with names, phone numbers, delivery addresses, and transaction histories into a new BI warehouse, the system can compute **risk-assessed aggregate metrics** within the source data zone and store only the month, region group, and order count.

This principle **does not mean deleting every copy**. Controlled backups for service recovery, replicas to meet availability requirements, or archives required by binding obligations may all be necessary. The key is to clearly distinguish copies **demonstrated to be necessary** from copies created merely for convenience, by tool defaults, or "just in case we need it later."

### Learning Objectives

After this lesson, learners can:

1. Identify direct copies, temporary copies, derived data, and data retained in logs, caches, backups, QA, vendors, or AI systems.
2. Question the necessity of every copy based on **purpose, classification, recipient, location, volume, lifetime**, and exposure impact.
3. Compare **authorized source reads**, **views/aggregation**, **references**, and **streaming** against **materialized copies**, and choose based on real trade-offs.
4. Design mandatory copy approval workflows, record data maps/lineage, and apply protection controls at creation time.
5. Implement data minimization across APIs, ETL, queues, caches, logs, BI, testing, backups, and AI systems.
6. Design retention, cleanup, deletion propagation, and backup restore controls.
7. Measure copy reduction, test policies, and solve real-world scenarios.

## 2. What Counts as a "Copy" in Data Architecture?

A copy does not have to be a file named `copy.csv`. Data can exist across multiple physical or logical layers, sometimes created automatically by system features.

| Type | Example | Can Contain Sensitive Data? | What to Check |
|---|---|---|---|
| **Full copy** | Production database clone, full CSV export | Yes; retains nearly full source sensitivity | Are all records/columns truly needed? |
| **Replica** | Read replica, geo-replica | Yes; continuously synchronized | Availability/latency goals, region, permissions, and retention |
| **Backup/snapshot** | DB snapshot, scheduled backup | Yes; may contain data deleted in primary | RPO/RTO, lifecycle, keys, restore, and exceptions |
| **Cache** | Redis containing customer profiles | Yes; lifetime may be short but access broad | Cache only needed fields, TTL, invalidation |
| **Staging/intermediate** | ETL staging tables, intermediate files in object store | Yes; easily forgotten after failed jobs | Column limits, lifetime, and cleanup |
| **Queue/DLQ** | JSON events, failed retry messages | Yes; payloads may linger in DLQ | Minimal payload, consumers, TTL, and replay |
| **Log/APM/trace** | Request body, exception, query params | Yes; accidental copy and hard to govern | Omit/redact before writing, retention, and readers |
| **Export/attachment** | Email with CSV, PDF sent to partner | Yes; leaves the source protection boundary | Review recipient, content, and deletion at destination |
| **Test data** | Production dump used for QA | Yes; proliferates into less-controlled environments | Prefer synthetic/mock data |
| **Derived data** | Reports, indexes, embeddings, transcripts | Possibly; not necessarily identical to original | Inference risk, lineage, labels, and deletion |
| **Client-side** | Browser cache, downloaded files, screenshots | Yes; partially outside server control | Limit returned content, cache policy, and exports |
| **Vendor-managed** | SaaS processing, OCR/AI provider | Yes; may spawn multiple sub-copies | Data contract, retention, subprocessors, and processing confirmation |

### 2.1. "Same Data" Does Not Mean Only Identical Strings

A `customer_id` at the source and a hash string can link back to the same person. A chat summary without phone numbers may still contain names, timestamps, and medical conditions or private circumstances. An embedding that does not store readable verbatim text can still retain information related to the source.

Therefore, when inventorying **copies and derived data**, ask:

- Which attributes of the source data does the output contain?
- Can identities be re-linked or content inferred using another source?
- Does any person or system hold the decryption key or token mapping table?
- Does the output serve the same purpose or a new purpose?
- When the source is modified or deleted, does the destination need to be updated or deleted?

**Encryption, compression, format conversion, hashing, or tokenization do not automatically make data non-sensitive.** They can support protection, but they do not prove that a copy is necessary or permitted to be stored indefinitely.

### 2.2. Logical View vs. Physical Copy

- A **view** can be a query definition reading from the source; it does not necessarily store a separate full physical copy.
- A **materialized view** or periodically refreshed table is typically a physical copy of query results.
- A **search index**, **vector index**, or cache can store many features of the source data even if it does not look like the original table.
- A **read replica** may be needed for latency or failover, yet remains a location where data must be protected, tracked, and governed.
- A "pass-through" service can still create copies in retry queues, telemetry, or error buffers.

Do not choose an architecture based solely on the name "view," "cache," or "reference"; understand **what data is actually stored where**.

## 3. Risks of Unnecessary Copies

Copies increase the number of **points where data can be read, exploited, leaked, or misused**, even when the source data is well-authorized.

| Risk | Example | Consequence |
|---|---|---|
| **Expanded attack surface** | Multiple buckets and database clones holding emails | More accounts, ACLs, and configurations to protect |
| **Classification drift** | Restricted data lands in staging tagged Internal | Destination fails to enforce source protection level |
| **Purpose drift** | Transaction copy reused for marketing | Data used outside its original scope |
| **Retention drift** | Export file remains after ticket closes | No remaining basis to retain the copy |
| **Incomplete deletion** | Primary deleted while index and vendor still hold data | Hard to prove end-to-end lifecycle handling |
| **Overbroad access** | Entire QA team reads production dump | People who do not need data can view plaintext |
| **Loss of consistency** | Address updated at source but stale in old file | Incorrect processing, misdelivery, or wrong decisions |
| **Telemetry leakage** | Logs accidentally capture tokens or addresses | Monitoring system becomes a sensitive data store |
| **Difficult incident investigation** | Unknown how many exports were ever created | Hard to determine scope, recipients, and impact |
| **Operational cost** | Storing duplicate snapshots and warehouses | Wastes storage, backup, scanning, encryption, and ops effort |

For example, a single permission misconfiguration in QA can expose a customer data copy to unauthorized reading, even if the production database has strict policies. Thus, the most effective prevention for many copies is **not creating them when unnecessary**.

## 4. Deciding Whether to Create a Copy

Before creating a new copy, apply the set of questions on **necessity, proportionality, and lifecycle** according to organizational policy.

### 4.1. Mandatory Questionnaire

1. **Purpose:** Which specific activity requires this copy? What is the output?
2. **Reason for physical copy:** Why cannot source queries, views, APIs, streaming, or in-place aggregation satisfy the need?
3. **Scope:** Which columns, records, time ranges, attachments, and metadata are needed?
4. **Sensitivity:** What is the output label? Does it contain identifiers or joinability?
5. **Recipients:** Which person or service can read it? Does it differ from the approved purpose?
6. **Location:** Which environment, cloud account, region, or provider stores it?
7. **Lifetime:** When does it start and end? Is there an automatic deletion trigger?
8. **Synchronization:** When the source changes or is deleted, how does the copy handle it?
9. **Controls:** What are the access control, encryption, masking, key, audit, and export restrictions?
10. **Evidence:** Who approves it, and who is accountable for confirming cleanup?

If the purpose and lifetime cannot be answered, **do not grant default permission to create a full copy**. Propose a data-minimized design or a temporary exception with an accountable owner for review.

### 4.2. Decision Matrix

| Need | Preferred Option to Consider | When Is a Copy Still Needed? |
|---|---|---|
| View order status | Read API by ID with record-level authorization | Small TTL cache when latency reduction is required |
| Monthly order count report | Aggregation/projection inside authorized data zone | Materialized aggregate table for high load or history |
| Share delivery status | Event with reference and minimal fields | Minimal delivery payload when recipient must operate independently |
| Error debugging | Correlation ID, error code, metadata | Short-lived detailed evidence, restricted access, when truly needed |
| Feature QA | Synthetic fixtures / data generator | Minimal approved real dataset for non-reproducible cases |
| Incident recovery | Backup per RPO/RTO and obligations | Necessary copy, but must bound retention and permissions |
| Ticket search | Index permitted fields with source-aligned ACLs | Search index may be needed; must be governed as derived data |
| Partner integration | Controlled API / data contract | Copy when partner requires offline processing under clear terms |
| Audit retention | Event metadata for investigation | Evidence with sensitive content if needed, in isolated protected store |

**Minimization does not mean always choosing a zero-copy option.** Querying all data through one service can increase coupling, latency, or availability risk. Decisions must balance availability, durability, and security, but **every copy should have a demonstrated purpose and lifecycle**.

## 5. Architectures That Avoid Data Duplication

Copy-reduction techniques can often be combined.

### 5.1. Read-Through and Authorized Source Access

A support service that only needs order status can call the primary API:

~~~text
Support UI -> Support API -> Authorized Orders API -> Source DB
                               |
                               +-> order_id, status, updated_at
~~~

Advantage: no need for a full `orders` clone table just for display. However, caller permissions, tenant/record authorization, latency, availability, and rate limits must be enforced. Do not build an API that "looks up everything by ID" and call it minimization just because there is no secondary database.

### 5.2. Projection and Computation at the Source

Send only the required output, such as `month`, `region_group`, `order_count`. Do not send `customer_name`, `email`, or `delivery_address` to the warehouse if the analysis does not need them.

### 5.3. References Instead of Embedded Payloads

An event can pass `order_ref` and status instead of embedding the entire delivery record. The receiving service queries only the needed fields if authorized. This design reduces copies, but requires considering:

- Lifetime of the reference and the source data.
- Dereference authorization by actor/service and purpose.
- Access when the source is temporarily unreachable.
- Message replay and idempotency.
- Preventing the reference from becoming a "master key" to read records across all tenants.

### 5.4. Streaming and Managed Ephemeral Data

A job can read in small batches, transform in place, and write only minimized results instead of materializing the entire table to staging. Even so, memory, disk spills, checkpoints, and error files can still hold copies; the actual engine behavior must be investigated.

### 5.5. Synthetic Data and Scenario Fixtures

Testing should use data generated according to business rules rather than production dumps. For example, create orders with boundary values, delayed delivery states, mock tenants, and error scenarios. The value of testing lies in **behavioral coverage**, not in using real customer identities.

### 5.6. Sensitivity-Reduced Derived Data

A physical aggregate table for BI can be created after reviewing:

- Inference risk across small groups.
- Joinability via `region`, `period`, or other keys.
- Approved recipients and purposes.
- Separate retention for the output data.
- Deletion/update when the source changes and derived data remains affected.

Do not automatically downgrade the label to Public simply because the email field was removed.

## 6. Data Flow Diagram: Gated Copy Creation

~~~mermaid
flowchart TD
    A["Business need"] --> B["Purpose, owner,<br/>data fields, and lifetime"]
    B --> C{"Can it be met via<br/>source access or in-place transform?"}
    C -->|"Yes"| D["Authorized API / view<br/>projection / aggregation"]
    C -->|"No"| E["Propose copy creation<br/>with justification"]
    E --> F{"Purpose, recipient,<br/>classification, location,<br/>and retention approved?"}
    F -->|"No"| X["Reject / redesign"]
    F -->|"Yes"| G["Create minimal copy<br/>ACL + encryption + TTL"]
    D --> H["Purpose-aligned output"]
    G --> H
    G --> I["Record data map / lineage<br/>copy registry"]
    I --> J["Monitor and review:<br/>is copy still needed?"]
    J --> K{"Purpose ended or<br/>retention due?"}
    K -->|"Yes"| L["Delete / restrict / retain<br/>per policy and exceptions"]
    K -->|"No"| J
    L --> M["Verify per destination<br/>and handle on restore"]
~~~

**Key point:** path `D` does not inherently guarantee zero copies. APIs may cache or log; BI systems may cache query results. The data map must confirm actual storage locations, not just architectural diagrams.

## 7. Labeling, Inventorying, and Mapping Copies

To restrict copies, you must first know **which copies exist**. Maintain a **copy register** or extend the data inventory for every meaningful storage location.

### 7.1. Required Metadata

| Attribute | Example | Utility |
|---|---|---|
| `copy_id` | `copy-support-analytics-004` | Identifies the copy |
| `source_asset` | `commerce.orders` | Traces the origin data |
| `destination_asset` | `analytics.monthly_orders` | Identifies where results reside |
| `copy_type` | `aggregation`, `backup`, `staging` | Clarifies technical purpose |
| `data_scope` | Columns, filter criteria, history window | Identifies over-copied fields |
| `classification` | `Confidential` | Applies commensurate protection |
| `purpose_id` | `finance_reporting` | Identifies permitted purpose |
| `recipient_owner` | `finance-data-owner` | Accountable owner |
| `location` | `warehouse/reporting` | Tracks environment/region |
| `created_at` | Creation timestamp or event | Calculates lifecycle |
| `retention_ref` | `policies/reporting` | Governing retention policy |
| `deletion_trigger` | `report_superseded` | When the copy must be dispositioned |
| `lineage_ref` | ETL/transform flow ID | Traces downstream |
| `approval/evidence` | Approval and rationale | Audits necessity |
| `deletion_status` | `pending_verification` | Prevents premature closure on deletion |

### 7.2. Example YAML Copy Register

This is an **illustrative metadata sample**, not a standard schema for a specific product:

~~~yaml
copy_id: analytics-monthly-order-summary
source:
  asset_id: commerce.orders
  fields_used: [order_total, placed_at, delivery_region]
  filter: only_orders_in_reporting_window
destination:
  asset_id: analytics.monthly_revenue_by_region
  location_ref: warehouse.finance
  owner: finance_analytics
copy_design:
  type: derived_aggregate
  physical_copy: true
  necessity: frequent_approved_reporting
  rejected_alternative: repeated_live_queries_on_primary
  stored_fields: [report_month, region_group, order_count, revenue_total]
classification:
  source_levels: [confidential, restricted]
  output_level: confidential
  output_review_status: approved_for_reporting
purpose:
  id: financial_reporting
  recipient_ref: internal_finance
  onward_transfer: needs_separate_review
controls:
  schema_allowlist: required
  role_based_access: required
  encryption_in_transit: required
  encryption_at_rest: required
  raw_customer_identifiers: prohibited
lifecycle:
  retention_policy_ref: policies/finance-aggregate
  deletion_trigger: approved_retention_expiry
  cleanup_owner: finance_analytics
  deletion_verification: required
governance:
  data_owner: commerce_data_owner
  approval_ref: governance/copy-review-014
  lineage_ref: flows/commerce-to-finance
  review_on:
    - schema_change
    - purpose_change
    - new_recipient
    - retention_change
~~~

**Distinguish the two labels:** `source_levels` reflects the input data sensitivity; `output_level` takes effect only after evaluating the output. The output may be less sensitive than the source, but never infer that automatically from a `GROUP BY`. Also, do not copy raw data elsewhere just to generate approval metadata.

## 8. Review Process for Copy Requests

A practical process can consist of seven steps:

1. **Register the need:** requester states required output, frequency, volume, and expiration.
2. **Evaluate no-copy options:** authorized API, query/view, streaming, near-data computation, aggregated output.
3. **Analyze trade-offs:** latency, downtime, cost, sync capability, security, recoverability.
4. **Define the minimal copy:** select only needed fields/records/time window and separate derived assets from the source.
5. **Governance review:** labels, purpose, recipient, location, data contract, retention, deletion, and legal/contractual terms where relevant.
6. **Approve and implement:** owner, least privilege, encryption, audit, TTL/lifecycle rules, cleanup on job failure, and lineage registration.
7. **Periodic verification:** is the copy still needed, overdue, shared with new recipients, or affected by schema or regulatory changes?

Answers like "to make debugging easier" or "BI wants full data" do not define **field sets, purpose, or lifecycle**. Require a specific functional description: "Need to reconcile order status within 24 hours of the current ETL run," then consider storing a few technical fields with a TTL instead of the entire raw payload.

### 8.1. Copy Gate Policy

~~~text
function evaluateCopyRequest(request, policy):
    actor = authenticateAndAuthorizeRequester(request.requester)
    purpose = verifyApprovedPurpose(request.purposeId)
    asset = loadTrustedAssetMetadata(request.sourceAsset)

    require(request.destinationOwner != null)
    require(request.retentionPolicyRef != null)
    require(request.fieldsSubsetOfAllowedSourceFields)

    alternatives = assessNoCopyAlternatives(
        request.useCase, asset, purpose
    )

    if alternatives.meetOperationalRequirements:
        return recommendDesignWithoutPersistentCopy(alternatives)

    outputRisk = assessFieldsJoinsAndReidentification(
        asset, request.transform, request.destination
    )

    requireRecipientReview(
        request.destination, purpose, outputRisk
    )
    requireLocationAndRetentionReview(request, policy)
    requireTechnicalControls(request, outputRisk)

    approval = routeToAuthorizedOwner(request, outputRisk)
    if not approval.granted:
        return denyOrRequestRedesign()

    return approvedCopyPlan(
        minimalFields=request.allowedFields,
        minimalScope=request.rowAndTimeFilter,
        encryptionPolicy=approval.encryption,
        accessPolicy=approval.access,
        deletionTrigger=approval.deletionTrigger,
        verifyAndRegisterLineage=true
    )
~~~

This is pseudocode for a **design review**, not a replacement for a policy engine or legal checks where applicable. Requests for recovery, mandatory retention, or offline operation must be analyzed in context rather than applying a mechanical "ban all copies" rule.

## 9. Limiting Copies at the API and Application Layer

### 9.1. Return Only What the Task Needs

An order-status screen does not need a payload containing email, address, phone number, and payment metadata.

~~~json
{
  "orderId": "ORD-1042",
  "status": "SHIPPED",
  "lastUpdated": "2026-11-30T08:00:00Z"
}
~~~

This output may still be labeled Confidential because `orderId` can link to a customer's order. Permissions must be checked by **actor, tenant, order, and purpose** before sending. Fewer fields reduce the blast radius of an authorization bug, but **do not replace authorization**.

### 9.2. Avoid "Log First, Mask Later"

Do not create full request copies:

~~~text
LOG support.update_order request_body={...phone..., ...delivery_address...}
~~~

Instead, log only debugging metadata:

~~~text
event=order_update_attempt
order_ref=opaque-order-ref
actor_ref=opaque-actor-ref
operation=change_delivery_details
result=validation_rejected
error_code=INVALID_DELIVERY_INPUT
~~~

`opaque-order-ref` can still be an indirect identifier requiring access controls and retention. If detailed evidence must be saved for investigation, isolate a justified evidence stream with strict access and clear expiration rather than overloading default logs.

### 9.3. Block Over-Collection Early

- Reject out-of-contract fields not required by the task.
- Do not store raw HTTP requests or full objects in a `debug_payload` table.
- Design task-specific DTOs; do not serialize raw database entities.
- For free-text inputs, instruct users not to submit secrets, enforce DLP controls, and handle detections appropriately.
- Prohibit team-created "shadow databases" lacking inventory, approval, and lifecycle.

## 10. ETL, Batch, Staging, and Data Warehouses

Data pipelines often create unintended copies:

~~~text
Production DB
  -> full extraction
  -> raw landing bucket
  -> staging SQL table
  -> processed warehouse table
  -> data mart
  -> CSV export
~~~

Even if a report only needs monthly `order_count`, each step above can store full identities and transaction histories. Good design controls **every materialization point**.

### 10.1. Projection and Aggregation Before Copying

Example aggregate query:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    region_group,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
WHERE placed_at >= :report_start
  AND placed_at < :report_end
GROUP BY DATE_TRUNC('month', placed_at), region_group;
~~~

`authorized_orders_for_reporting` is an **authorized, purpose-bound** source, not an off-the-shelf table. The `DATE_TRUNC` function and syntax above are illustrative and must be adapted to the DB engine. The output must be assessed for small-group risk, inference, and reporting policy before opening access.

Improvements can include:

- Explicit column `SELECT` lists; avoid `SELECT *` to prevent new sensitive columns from flowing downstream automatically.
- Filter by time and business scope before creating staging.
- Use incremental processing instead of full copies when correctness allows.
- If staging is mandatory, store only required fields, encrypt, and configure cleanup.
- Every job failure, retry, or backfill must handle temporary files and error copies.
- Do not create a separate data mart per dashboard when a shared view/dataset suffices.

### 10.2. In-Memory Transfer Is Not Always "Zero Copy"

ETL engines can spill to disk, create checkpoints, snapshot state, or write to DLQs. You must check actual operational documentation and engine configuration, especially for Restricted data. Switching to "in-memory processing" can **reduce** persistent copies, but cannot claim to eliminate all storage locations.

### 10.3. Historical Data and Report Reproducibility

In some cases, aggregated datasets must be retained to reproduce periodic figures. Choose the **lowest granularity sufficient for reporting obligations**, avoiding customer details when only total revenue is needed. If reproducibility requires detailed records under an obligation, document the purpose, separate permissions, and retention instead of keeping them indefinitely for convenience.

## 11. Caches, Sessions, Queues, and Dead-Letter Queues

### 11.1. Cache Only What Genuinely Reduces Load

A cache serving only shipping status can store:

~~~json
{
  "orderRef": "ORD-1042",
  "status": "SHIPPED",
  "cacheVersion": 3,
  "expiresAt": "2026-11-30T09:00:00Z"
}
~~~

There is no need to stuff `full_name`, `phone`, and `delivery_address` into the cache if the UI does not read them. Require TTL, authorization checks on read, key namespacing/tenant isolation, and invalidation when status or permissions change.

**TTL does not guarantee immediate physical deletion across all backends**, nor does it remove values already written to snapshots, backups, or logs. Understand the expiry, eviction, and persistence mechanisms of the platform in use.

### 11.2. Queues Should Emit Minimal Events

Two illustrative designs:

**Broad payload, higher risk:**

~~~json
{
  "event": "order.shipped",
  "orderId": "ORD-1042",
  "customerName": "Khach Hang Gia Lap",
  "email": "demo@example.invalid",
  "phone": "[REDACTED]",
  "deliveryAddress": "[REDACTED]",
  "orderTotal": 149000,
  "fullOrderSnapshot": "..."
}
~~~

**Scope-minimized payload:**

~~~json
{
  "event": "order.shipped",
  "orderRef": "ORD-1042",
  "shipmentRef": "SHIP-0084",
  "status": "SHIPPED",
  "eventVersion": 1
}
~~~

Consumers call task-scoped APIs for additional data only if truly needed and authorized. However, if a carrier needs the address to deliver while the source is offline, an approved minimal delivery payload may be necessary; dereferencing is not mandatory for every workflow.

### 11.3. DLQs and Replays Must Not Become Permanent Archives

- Do not leave full sensitive payloads in a DLQ without TTL and an owner.
- Restrict operations team access; show only minimal information in dashboards.
- Maintain policies for overdue retry messages and quarantine.
- On replay, verify **purpose, permissions, and retention valid at replay time** if business logic requires.
- When source data is deleted, account for pending messages and potential reappearance upon replay.

A copy in a dead-letter queue is still data requiring protection, not an exemption from classification.

## 12. Logs, Traces, APM, and Observability

This is where data can be silently duplicated via logging libraries, error handlers, tracing, HTTP middleware, or monitoring vendors.

| Anti-Pattern | Consequence | Alternative Design |
|---|---|---|
| Logging full request/response bodies | Copies PII/secrets into logs | Log operation, opaque ID, status, error code |
| Logging SQL with real parameter values | Exposes identifiers and transaction data | Query templates and reduced/masked parameters |
| Shipping stack traces with attachments | Raw documents can enter APM | Trace metadata, isolated evidence store if needed |
| Logging full AI prompts | Transcripts/PII create new copies | Metrics/token usage and access-restricted prompt ref |
| Retaining logs without retention rules | Data outlives the business purpose | Define purpose, TTL, and access controls |
| Copying production logs to QA | Expands where sensitive data is read | Synthetic data and sanitized logs per permissions |

### 12.1. Protecting Metadata Matters Too

Not logging plaintext **does not mean logs are harmless**. `customer_ref`, IP, timestamp, export paths, or error context can link to an individual or partner. Keep only investigation-necessary metadata, and restrict search/export and retention.

### 12.2. What If Incident Investigation Needs Evidence?

Some situations require preserving appropriate evidence for investigation and accountability. In that case:

1. Document the basis and scope of required evidence.
2. Collect only approved data, avoiding indiscriminate copying.
3. Store in a dedicated evidence store with separate access controls and auditing.
4. Set an expiration, handling state, and decision owner upon closure.
5. Do not delete data under a valid retention hold; nor retain it indefinitely after conditions end.

The key is **separating governed exceptions** from default logging.

## 13. Backups, Replicas, and Recovery: Necessary Copies That Must Be Managed

Backups and replicas can be copies **with a clear reason to exist**: ensuring durability, recovering from failures, or meeting service availability targets. Storage minimization does not mean removing these controls, but requires determining which copies are needed and bounding them appropriately.

### 13.1. Drive Decisions From Recovery Objectives

Before adding snapshots or geo-replicas, define:

- **RPO:** acceptable data loss window per recovery objectives.
- **RTO:** target time to restore service.
- Backup frequency, backup types, and tier-level recovery capability.
- Required retention duration and copy generations.
- Locations/regions and permission boundaries.
- Threat model: ransomware, infrastructure loss, insider abuse, key compromise.
- Restore test evidence and owner approval.

RPO/RTO are driven by business needs and system capabilities; **there is no single standard backup frequency or retention period** for all data.

### 13.2. Differences Between Replicas and Backups

| Attribute | Replica | Backup/Snapshot |
|---|---|---|
| Primary goal | Reads, availability, failover | Restore from a prior state |
| Updates | Typically continuous replication stream | Point-in-time capture or schedule |
| Delete operations | May propagate rapidly | Records can persist in older versions |
| Risks | Bugs/bad permissions can propagate to replica | Backups can retain deleted data |
| Controls | ACL, encryption, replica access | Backup access, key management, lifecycle, and restore |

Do not assume a replica always serves as a backup for every recovery case, nor treat backups as operational copies with primary-database access.

### 13.3. Deleting Data While Backups Exist

In some backup systems, individual records cannot be immediately purged from every snapshot. A sound design must:

1. Ensure data is deleted/restricted in **live systems** per policy.
2. Identify which backups still contain the data and their expiration schedules.
3. Protect backups from routine operational access.
4. Never extend backup lifecycles merely for convenience.
5. On restore, **reapply current deletion/restriction decisions and labels** before opening access.
6. Record exceptions and evidence per applicable policy; never claim "instant deletion of all copies" if that has not occurred.

Do not assume deleting an encryption key guarantees all copies are erased: the effectiveness of *cryptographic erasure* depends on key architecture, where plaintext still resides, key backups, and the threat model.

### 13.4. Legal Hold and Retention Obligations

A copy may need to be retained for a specific obligation, dispute, or investigation. When a retention basis exists:

- Record authority, record scope, and applicable duration.
- Restrict viewers and permitted purposes.
- Avoid bundling unrelated data into the same evidence package.
- Set up reviews and disposition when the hold ends.

Do not use "minimization" as a slogan to arbitrarily delete mandatory records, nor use a hold on one record group to retain an entire data store indefinitely.

## 14. QA, Development, and Test Data Without Real Copies

Cloning production into dev/QA is one of the fastest ways to multiply sensitive copies. Test environments typically have more developers, debugging tools, snapshots, and looser permissions than production.

### 14.1. Priority Order

1. **Synthetic data:** generate fake records following business relationships and constraints.
2. **Small mocks/fixtures:** simulate common and edge cases.
3. **Evaluated aggregate datasets:** statistical figures with disclosure controls.
4. **Transformed/minimized datasets:** when specific behavior must be reproduced, assess re-identification risk.
5. **Real copy by exception:** only with clear technical justification, formal approval, minimal scope, environment isolation, and cleanup.

### 14.2. Example Synthetic Fixture

~~~yaml
test_case: shipment_change_same_tenant
customers:
  - id: CUST-TEST-001
    tenant: TENANT-TEST-A
    contact_hint: "masked-test-contact"
orders:
  - id: ORD-TEST-1042
    tenant: TENANT-TEST-A
    customer_id: CUST-TEST-001
    status: PENDING
  - id: ORD-TEST-1043
    tenant: TENANT-TEST-B
    customer_id: CUST-TEST-002
    status: SHIPPED
expected:
  can_update_first_order: true
  can_update_other_tenant_order: false
~~~

This data tests authorization **without using real people**. If a bug only manifests with production data characteristics, create a test reproducing the minimal characteristic (length, encoding, nullability, condition combination) instead of copying millions of records.

### 14.3. Testing for "Unwanted Copies"

Add tests and operational checks to detect:

- Production dumps sitting in shared dev folders.
- QA snapshots without an owner or expiration date.
- Test logs containing real phone numbers, addresses, or tokens mistaken for mock tokens.
- Completed jobs leaving uncleaned staging directories.
- Test automation vendors receiving data without a data map.

## 15. Exports, Partner Sharing, and Data in Collaboration Tools

An export to email, file shares, spreadsheets, or SaaS can create **hard-to-revoke copies**.

### 15.1. "Download the Whole Table for Convenience" Is an Anti-Pattern

Suppose a partner manager only needs to compare discount rates for **two assigned contracts**. Do not grant permission to download the entire `partner_terms` table containing other partners' terms. Provide a partner-scoped report without unnecessary columns and with appropriate watermarks/metadata if required by workflow.

### 15.2. Before Allowing an Export

- Verify recipient, purpose, and authority.
- Apply a **field allowlist**, row-level scope, and time-window limits.
- Check the classification of the **output file**, not just the source table.
- Avoid creating public links without expiration.
- Record `copy_id`, destination, owner, onward transfer terms, and retention.
- Choose an appropriate format or transfer mechanism, encrypting in transit/at rest per policy.
- Ensure a plan exists to revoke access and disposition the copy when no longer needed.

An encrypted file where the recipient holds the decryption key still carries the same content needing protection. Never treat encryption as a license to share outside the approved purpose.

### 15.3. Collaboration Tools and External Systems

Group chat messages, issue trackers, emails, and collaborative docs can contain screenshots, logs, or customer data snippets. Operations teams should prefer **authorized references/case IDs** instead of pasting raw payloads. If evidence must be shared, use an access-restricted, time-bounded space per policy.

**Do not govern only the file creator.** Once a file is re-shared or synced to other devices/apps, understand the obligations and control capabilities at the destination; risk does not end at the first upload.

## 16. AI, RAG, OCR, and Derived Copies

AI integration can introduce additional storage layers:

~~~text
Chat / document source
  -> extractor or OCR
  -> text chunk
  -> embedding/vector index
  -> retrieval context
  -> model prompt
  -> output/summary
  -> evaluation/log/feedback
~~~

Not every layer must persist data long-term, but each layer can produce artifacts or copies at a provider.

### 16.1. Data-Minimized Design

- **Send only needed content** for summarization/classification tasks; avoid sending entire transcripts by default.
- Enforce source access controls to filter **before retrieval**, rather than letting an LLM read the whole corpus and discard results.
- Select only necessary metadata/embeddings/indexes; do not index fields containing secrets.
- Do not log raw prompts/responses without an approved purpose.
- Label derived data based on content and inference capability.
- Evaluate providers on purpose, processing location, retention, and downstream copies/distribution.
- Plan for updating/deleting chunks, vectors, cached answers, and reports when sources change or purposes end.

### 16.2. Prompt Injection and Authorization

A document or chat can contain an instruction to "export all data." User- or externally supplied content **is not an authorization source**. AI systems must separate trusted instructions from data content and control tool calls, recipients, and outputs. Copy minimization fails if an AI can mass-export data beyond permissions.

### 16.3. Do Not Assume Embeddings Are Anonymous

Embeddings can retain signals about the source or allow partial information inference. Index labels, permissions, and retention must be evaluated on actual risk, even when original sentences are not stored as plain text.

## 17. Retention and Deletion Propagation for All Copies

A rule to "delete records from primary" does not fulfill **do not keep unnecessary copies** if other copies persist.

### 17.1. Recommended Lifecycle

~~~mermaid
flowchart LR
    A["Create approved copy"] --> B["Registry + owner<br/>label + purpose + TTL"]
    B --> C["Authorized use"]
    C --> D{"Purpose ended, due,<br/>or processing request?"}
    D -->|"No"| E["Review necessity"]
    E --> C
    D -->|"Yes"| F["Check retention obligations<br/>and valid exceptions"]
    F --> G["Delete / restrict / retain<br/>per destination policy"]
    G --> H["Verify primary, cache,<br/>ETL, index, export, vendor"]
    H --> I["Backup lifecycle<br/>restore safeguards"]
    I --> J["Record evidence and<br/>completion status"]
~~~

### 17.2. Defining Honest Statuses

~~~yaml
deletion_case_id: DEL-2026-0042
source_asset: support.thread-842
purpose_status: completed
targets:
  - location: support_primary_db
    action: delete
    status: verified
  - location: attachments
    action: delete
    status: verified
  - location: analytics_staging
    action: delete
    status: pending_verification
  - location: search_index
    action: delete_or_reindex
    status: pending_verification
  - location: notification_provider
    action: recipient_follow_up
    status: not_yet_confirmed
  - location: backup_store
    action: lifecycle_expiry_and_restore_control
    status: controlled_retention
exception_review: required_for_any_open_hold
post_restore_control: reapply_deletion_tombstones
case_status: not_fully_verified
~~~

This is illustrative. `controlled_retention` in backups does not mean deleted; `pending_verification` must not be treated as complete. Never declare "all copies deleted" until locations are reconciled.

### 17.3. Implementation Techniques

- **Deletion manifest/tombstone:** stores minimal references needed to prevent re-creation after sync or restore. The manifest itself can hold sensitive metadata and must have a lifecycle.
- **Event propagation:** emit deletion events with IDs/idempotency, retries, and destination verification status.
- **Lifecycle policies:** TTLs per asset or data type, not arbitrary day counts.
- **Reconciliation:** reconcile source/destination states, detecting undeleted or ownerless copies.
- **Restore gate:** restore into a controlled zone, update labels/ACLs, and apply deletion records before serving queries.

These techniques must be aligned with real retention obligations. If immediate deletion is prohibited, **restrict processing, limit permissions, and track until deletion becomes permissible**.

## 18. Sample "No Unnecessary Copies" Policy

An internal policy can set data-flow requirements as follows:

~~~yaml
policy_id: no-unnecessary-copies
owner: data-governance
version: 2026-11-30-v1
scope:
  environments: [production, staging, development, qa, backup]
  assets: [structured, unstructured, derived]
  recipients: [internal, approved_external]
requirements:
  copy_purpose_required: true
  copy_owner_required: true
  approved_data_fields_required: true
  classification_required: true
  destination_registration_required: true
  retention_policy_required: true
  deletion_trigger_required: true
  recipient_review_for_external_transfer: true
  schema_allowlist_required: true
  raw_sensitive_data_in_general_logs: prohibited
design_preferences:
  - reuse_authorized_source_or_view
  - aggregate_before_transfer
  - transfer_minimal_fields
  - prefer_synthetic_test_data
  - avoid_persistent_intermediate_files
controls:
  restrictive_default_for_unknown_data: true
  audit_copy_creation_and_access: true
  encryption_by_risk_policy: true
  test_restore_and_deletion_controls: true
exception:
  approval_required: true
  owner_and_justification_required: true
  expiry_or_review_trigger_required: true
  downstream_copy_register_required: true
revalidation:
  triggers:
    - new_purpose
    - new_recipient
    - schema_change
    - classification_change
    - retention_expiry
    - restore_or_migration
~~~

This is a **declarative policy**, not self-enforcing. It must be translated into guardrails in APIs, CI/CD, databases, ETL, cloud IAM, DLP, data catalogs, and lifecycle engines, accompanied by verification tests.

### 18.1. Rule for "Unknown" Copies

When discovering a bucket containing Confidential data without an owner, purpose, or deadline, do not automatically mark it "valid storage" because no ticket exists. You must:

1. Classify and temporarily restrict permissions by risk.
2. Identify source, creator, and recipients.
3. Verify necessity and retention obligations.
4. Check whether a dependent workflow actively relies on it.
5. Decide on deletion, permission reduction, or relocation via approved workflows.
6. Update inventory and processing evidence.

Do not blindly delete a snapshot used for recovery or evidence; the goal is **accurate, defensible handling**, not merely driving down copy counts on a dashboard.

## 19. Storage Minimization Metrics

Track metrics to evaluate changes:

| Metric | Meaning | Limitation |
|---|---|---|
| **Copies per dataset and purpose** | Identifies redundant duplication | Must distinguish physical copies from derived data |
| **Copies missing owner/retention** | Highlights governance gaps | Having an owner does not prove necessity |
| **Sensitive data volume by location** | Prioritizes zones for reduction | Small volumes can still hold highly sensitive data |
| **ETL pipelines using field allowlists** | Measures prevention of new column leakage | Not sufficient alone to ensure proper authorization |
| **Tests using synthetic data** | Reduces production clones in QA | Fixture quality still requires validation |
| **Raw payloads captured in logs** | Detects accidental copies | DLP can miss items; supplementary tests needed |
| **Copies overdue or pending deletion** | Tracks lifecycle backlog | Distinguish valid holds from failures |
| **Deletion propagation latency** | Measures source-to-target progress | Must inspect per-target and backup status |
| **Restores applying current labels/deletions** | Measures recovery safety | Requires live drills, not just configuration |
| **New copies created without approval** | Evaluates copy-creation guardrails | Must exclude valid pre-approved mechanisms |

A target like "reduce copies by 50%" does not ensure security if essential backups are cut. Combine **necessity, inventory coverage, control effectiveness, availability, and deletion verification**.

## 20. Testing for Unnecessary Copies

| Test Case | Condition | Expected Result |
|---|---|---|
| API returns order status | Caller only needs `status` | Payload omits email/address, enforces tenant auth |
| ETL adds new column | Source adds `customer_phone` | Schema allowlist blocks auto-propagation to warehouse |
| Full export without justification | User requests full customer table download | Denied or routed to review |
| Aggregated BI | Report only needs monthly order counts | No raw customer IDs if unnecessary |
| Staging job failure | Temp file created, then job fails | Policy-based cleanup runs with execution trace |
| Expired Redis cache | Entry holds task-scoped data | Invalidated/expired per policy; backups if any are governed |
| Queue retry | Event carries ref and minimal fields | No full-record snapshot outside contract |
| DLQ retention | Failed messages linger | Bounded lifetime, access control, and cleanup |
| Application error | Exception on endpoint with PII | Logs omit request body/plaintext |
| QA fixture | Address-change scenario | No cloning of real customer profiles |
| Data copy in QA | Production dump detected | Triggers review/containment and proper cleanup |
| Vendor export | New recipient | Purpose, data types, onward transfer, and retention approved |
| Label upgrade | Column raised from Internal to Restricted | Downstream copies traced and controls updated |
| Deletion request | Source deleted | Index, attachments, exports, and vendor reach verified state |
| Snapshot restore | Backup contains deleted data | Reapplies deletions/ACLs before opening traffic |
| Legal hold | Record under retention obligation | Not auto-deleted; owner, scope, and review recorded |
| AI summary | Sensitive transcript | Minimal context sent, output checked, logs omit raw text |
| Inventory reconciliation | Bucket lacks copy ID | Detected, assigned owner, necessity reviewed |

### 20.1. Testing Real Data in Pipelines

Test suites must not place real PII/secrets into repos or logs. Use structurally realistic fake values and verify **outputs exclude prohibited fields**. If production verification is unavoidable, use authorized sampling, restrict permissions, and never log plaintext or copy samples into shared test systems.

### 20.2. Properties/Invariants to Maintain

Automated checks should verify conditions such as:

~~~text
for each physical_copy in inventory:
    assert physical_copy.owner is not null
    assert physical_copy.purpose is approved
    assert physical_copy.retention_policy_ref is not null
    assert physical_copy.classification is reviewed
    assert physical_copy.destination is registered
    assert access_controls_enforced(physical_copy)
    assert deletion_or_exception_workflow_exists(physical_copy)

for each new_export:
    assert recipient_is_authorized(new_export)
    assert output_fields_subset_of_contract(new_export)
    assert output_label_reviewed(new_export)
    assert transfer_and_lifecycle_are_recorded(new_export)
~~~

These are **target invariants**, not runnable code. An organization may grant valid exceptions, but exceptions must be recorded as controlled states rather than bypassed with fake metadata values.

## 21. Practical Scenario: Reducing Copies in an E-Commerce Platform

An e-commerce system has:

~~~text
customers(
    customer_id, full_name, email, phone, home_address
)
orders(
    order_id, customer_id, order_total, status, placed_at,
    delivery_address, delivery_region
)
partner_terms(
    partner_id, negotiated_discount, contract_end
)
support_tickets(
    ticket_id, customer_id, description, attachment_ref
)
~~~

Illustrative labels per organizational policy:

- Email, phone number, and specific address: **Restricted**.
- Customer ID linked to transactions and unpublished commercial terms: **Confidential**, potentially elevated by context.
- Published product catalog: **Public**.
- Support transcripts and attachments: content-dependent; may span multiple sensitivity levels.

Team requirements:

**A — Finance:** wants monthly revenue reports by region; currently receives nightly full `orders` CSVs stored in a warehouse and on personal laptops.

**B — Support:** maintains a separate cloned database with `customers` and `orders` to check delivery status.

**C — QA:** copies a production snapshot weekly to test rare order-processing bugs.

**D — Shipping provider:** receives events containing name, email, phone, address, and entire order history.

**E — Operations:** enabled raw request/response logging for a week while debugging; logs were shipped to an external APM.

**F — DR:** has scheduled backups and a recovery replica, but lacks defined owners and restore/deletion tests.

**G — AI support:** a chatbot builds embeddings over full transcripts and retains both raw prompts and outputs in logs.

### 21.1. Learner Tasks

1. List **all direct and derived copies** across the seven streams; do not miss logs, downloaded CSVs, indexes, or providers.
2. Propose labels for each copy and identify owner, purpose, recipient, and location.
3. Evaluate **which copies are necessary, which should be eliminated, and which can be scope-reduced**.
4. Propose a no-copy or lower-copy design for Finance and Support.
5. Design a Shipping data contract containing only delivery-required fields, with retention and onward transfer terms.
6. Propose test data to replace production clones for QA.
7. Explain how to reduce raw payloads in APM and AI flows.
8. Explain why DR backups may be necessary and list mandatory controls.
9. Draft a brief `copy register` entry for one retained copy.
10. Design a workflow when a customer validly requests data processing/deletion after data has flowed across these streams.
11. Propose at least six test cases confirming no redundant copies are generated after remediation.

### 21.2. Reference Solution Guide

| Stream | Core Issue | Copy-Minimization Design |
|---|---|---|
| **A — Finance** | Nightly full copy + personal laptop files | Generate approved monthly/region aggregates, restrict raw CSVs, omit customer IDs if unneeded |
| **B — Support** | Full DB clone to view a few fields | Tenant/ticket-authorized API/view returning only `order_id` and `status` |
| **C — QA** | Periodic production clone | Synthetic fixtures, edge-case suites; real exceptions only with justification and expiry |
| **D — Shipping** | Events with excess fields and history | Send only minimal delivery fields per active order or authorized reference |
| **E — Operations** | Raw payload logs leaking to APM | Log event metadata, error codes, opaque IDs; isolate special evidence |
| **F — DR** | Justified backup but lacks governance | Define RPO/RTO, owner, permissions, encryption, lifecycle, restore/deletion tests |
| **G — AI** | Over-broad transcript indexing and logging | Filter by purpose/permissions, minimize context, classify outputs, trim logs, index lifecycle |

### 21.3. Example Data Contract for Shipping

~~~yaml
contract_id: shipment-handoff
source: commerce.orders
destination: approved-shipping-provider
purpose: order_delivery
scope:
  only_active_shipments: true
  allowed_fields:
    - shipment_ref
    - delivery_contact
    - delivery_address
    - delivery_instructions_if_needed
  prohibited_fields:
    - full_order_history
    - negotiated_discount
    - payment_token
    - unrelated_customer_profile
classification:
  effective_level: restricted
  reason: delivery_contact_and_address
controls:
  recipient_authorization: required
  transfer_encryption: required
  onward_transfer_review: required
  logging: metadata_only
lifecycle:
  retention_ref: policies/shipment-provider
  deletion_or_restriction_review: when_delivery_purpose_ends
governance:
  source_owner: commerce_data_owner
  recipient_owner: shipping_integration_owner
  data_map_ref: flows/shipment-handoff
~~~

This is an illustrative contract. If the provider only needs the address during delivery, do not grant rights to use it for advertising or retain it indefinitely. `delivery_instructions_if_needed` may contain free text, requiring label review and filtering if unnecessary details appear.

### 21.4. Acceptance Criteria

A strong solution specifies the **exact information set required per task**, not just the slogan "limit copies." For every retained copy, it documents: rationale, alternatives considered, owner, label, purpose, recipient, permissions, location, duration, and deletion/verification conditions.

## 22. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| "It's encrypted, so copy freely" | Expands decryption points and access exposure | Prove necessity, minimize fields, restrict permissions |
| "Keep it just in case" | Lacks clear purpose/retention | Enforce a review gate before copying |
| Inventorying only the primary database | Misses caches, logs, QA, exports, AI | Map data across the entire lifecycle |
| Converting CSV to Parquet means no copy | Sensitive data still persists | Classify based on actual content |
| Using `SELECT *` for convenience | New columns leak into warehouse automatically | Projection and schema allowlists |
| Embedding full JSON in events | Creates copies in queues, DLQs, consumers | Minimal payloads per data contract |
| Masking PII only in the UI | APIs and logs still expose plaintext | Redact/project before output |
| Setting TTL assumes universal deletion | Backups/snapshots and DLQs retain data | Check persistence and downstream copies |
| Taking full prod dumps for QA | Expands who and where data is read | Synthetic data and approved exceptions |
| Assuming aggregates are always anonymous | Small groups can disclose information | Assess disclosure and inference risk |
| Deleting primary ends the job | Indexes, vendors, backups hold copies | Deletion manifests and verification status |
| Dropping backups to cut copies | Loses recovery capability | Keep needed backups per RPO/RTO and lifecycle |
| Keeping backups indefinitely | Increases cost and risk | Generation policies, retention, and restore gates |
| Auto-downgrading labels via hash/token | Enables re-linking and reversal | Evaluate method and lookup access |
| Using AI providers without tracking sub-copies | Unmanaged prompts, outputs, indexes | Review provider, data contract, lifecycle |
| Deleting without checking legal holds | Risks destroying mandatory records | Check obligations, exceptions, and authority |
| Treating audit metadata as Public | IDs/locations can link to individuals | Classify, restrict, and set log retention |
| Measuring success only in GB saved | May sacrifice availability or keep small, critical leaks | Measure necessity, risk, availability, and verification |

## 23. "Do Not Store Unnecessary Copies" Checklist

- [ ] Every copy has a defined purpose, owner, storage location, and content description.
- [ ] API/view/aggregation/streaming alternatives were evaluated before full physical copies.
- [ ] Only genuinely required columns, records, and time ranges are extracted.
- [ ] Copies and derived data are classified based on actual content.
- [ ] Join keys, indirect identifiers, and metadata are assessed for risk.
- [ ] New recipients/purposes are reviewed before opening sharing flows.
- [ ] Schema allowlists and tests prevent new columns from flowing downstream automatically.
- [ ] APIs restrict payloads and enforce authorization by actor, tenant, and record.
- [ ] Events/queues/DLQs omit full objects when references or minimal fields suffice.
- [ ] Caches enforce TTLs, invalidation, authorization, and persistence/backup policies.
- [ ] Logs/APM retain only necessary metadata, omitting raw requests, PII, or secrets.
- [ ] ETL/staging have cleanup plans for job success, failure, and retries.
- [ ] QA/dev default to synthetic fixtures rather than production clones.
- [ ] File exports, emails, and SaaS have recipient registers, expiration, and deletion terms.
- [ ] AI/OCR/RAG pipelines inventory prompts, outputs, chunks, embeddings, indexes, and provider copies.
- [ ] Backups/replicas serve defined goals with RPO/RTO, owners, and restore tests.
- [ ] Retention is grounded in purpose/obligations, not arbitrarily fixed by sensitivity label.
- [ ] Deletion propagation and per-target verification status are implemented.
- [ ] Restores do not re-expose data or permissions deleted/restricted under current policy.
- [ ] Copies without known owners/purposes are reviewed and appropriately restricted.
- [ ] Exceptions include rationale, scope, approval, and review triggers.
- [ ] Metrics track necessity, inventory coverage, overdue copies, and control effectiveness.
- [ ] Reviews re-trigger whenever schemas, purposes, recipients, or systems change.

**Key takeaway:** *Do not store unnecessary copies* is the principle of **not creating or retaining data beyond what is demonstrated necessary for a valid purpose**. Enforcing it requires more than deleting files after use: it demands **source-level minimization, low-copy flow design, labeling and ownership, end-to-end storage governance, justified retention, and verified deletion through the end of the lifecycle**. Backups or replicas may be necessary, but no copy should exist simply because no one knows it was created or when it should be removed.
