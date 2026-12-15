# Re-evaluating when processing purpose changes

## Learning objectives

After this lesson, learners can:

1. Identify **changes in data processing purpose** and distinguish them from technical changes that do not alter purpose.
2. Explain why a purpose change must trigger re-evaluation of **data necessity, classification, labeling, access permissions, masking, sharing, retention, and deletion**.
3. Build a re-evaluation workflow based on previous purpose, new purpose, data types, sources, recipients, intrusiveness, and data-reduction options.
4. Design mechanisms to block or restrict new processing flows while decisions remain unapproved; maintain lineage, policy versioning, and approval history.
5. Apply the methodology to e-commerce, analytics, fraud prevention, AI, logs, and test data scenarios.

> **Overarching principle:** Data that was necessary and appropriately classified for one purpose is not automatically permitted for another purpose. When purpose changes, re-evaluate **whether the data is needed, how much, where, for whom, for how long, and under what protections**.

## 1. Processing purpose is part of data protection design

A system typically collects data to fulfill a specific activity. For example, a physical order needs a shipping location for delivery, yet a shopping-behavior analytics program does not automatically need every customer's full street address.

Processing purpose answers:

- **Why** is a data field collected or used?
- **What output** must the system produce?
- **Who** processes it and **who** receives the result?
- **Which data** is necessary to produce that output?
- **Until when** does the data remain necessary for that purpose?
- **Which processing conditions** must be satisfied and who is accountable for approval?

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, these questions connect data classification and minimization. Classification supplies risk-based protection levels; labeling propagates data attributes; necessity assessment defines the required dataset; retention and deletion bound lifespan. **A purpose change can require revisiting every related decision**, even if the underlying source data has not changed by a single byte.

### 1.1. Example: one address, three uses

| Use case | Purpose | Full address needed? | Initial assessment |
|---|---|---|---|
| Create delivery order | Deliver to chosen location | May be needed, scoped to exact order | Evaluate delivery channel and recipients; protect plaintext |
| Count orders by province/city | Order distribution reporting | Usually no; only geographic/aggregated result needed | Use derived data at appropriate granularity |
| Target ads by neighborhood | Marketing personalization | No proof full address is needed | New purpose; re-evaluate processing conditions and lower-data options |

All three uses refer to "order data," yet **outputs, recipients, and required data levels** differ. A blanket "can read orders table" permission cannot treat all uses as equivalent.

## 2. What counts as a purpose change?

**A purpose change** occurs when data is used to generate an outcome or serve an interest, decision, recipient group, or processing activity **different from the defined and approved purpose**.

Changes can be direct or indirect:

- Reusing emails collected for order notifications in promotional campaigns.
- Using transaction history for individual customer behavioral prediction models.
- Transferring operational data to a new third-party analytics provider.
- Feeding application logs collected for troubleshooting into a user-scoring system.
- Using real production data to train, evaluate, or test AI models.
- Combining data across systems to build new profiles or infer attributes never collected directly.
- Retaining data longer to serve a newly proposed business purpose after a transaction ends.

Key distinction: changing **technology** does not necessarily change purpose, yet it can still change risks, storage locations, recipients, or copied data.

### 2.1. Distinguishing change types

| Change | Is it a new purpose? | What needs review |
|---|---|---|
| Optimizing a SQL query to produce the same report with same fields, permissions, and recipients | Normally no | Confirm no new copies, logs, or permissions are introduced |
| Migrating a data warehouse to another storage provider | Not necessarily | Location, processor, access, protections, retention, and transfer conditions |
| Switching order status alerts from email to a customer-chosen channel | May remain the same purpose | Required contact fields, channel verification, recipients, and data journey |
| Using delivery info to select customers for ads | Yes, typically a different purpose | Allowance conditions, minimization, permissions, sharing, and retention |
| Creating aggregated reports from existing orders | May be a separate analytics purpose or an already-described one | Field subset, re-identification risk, permissions, retention |
| Using error logs to investigate security incidents | May fall under a defined security purpose or be a significant expansion | Published policy, access, traceability, and duration |
| Adding a new field to the same feature | Not necessarily a purpose change | Necessity, classification, labels, APIs, logs, retention |
| Keeping fields unchanged while adding a new receiving system | Not necessarily a purpose change | Recipient role, trust boundaries, sharing, and enforcement measures |

**Do not judge by ticket title or department name.** A request titled "operational optimization" can still introduce a new purpose if the real outcome is individual evaluation or marketing. Conversely, UI layout tweaks may not require a new purpose approval if processing obligations remain unchanged.

### 2.2. New purpose and compatible purpose

When secondary use arises, determine whether **the new purpose already sits within the defined scope**, whether it is compatible with the original purpose under policy and applicable requirements, and whether processing conditions are met.

Factors to record in the assessment include:

1. **Link between the two purposes:** does the new output reasonably relate to the original activity?
2. **Collection context:** when was the data provided, for what activity, and what could data subjects reasonably expect?
3. **Data type and sensitivity:** contact info, transactions, credentials, inferred data, or combined datasets?
4. **Impact:** could the new purpose introduce risks to privacy, security, fairness, reputation, or decisions affecting individuals?
5. **Safeguards:** can data be aggregated, masked, pseudonymized, access-restricted, segregated, or retained for less time?
6. **Applicable rules:** do organizational policies, processing conditions, contracts, and regional or sector obligations allow it?

Never assume "having consent" makes every use valid, or "same internal department" makes every purpose compatible. Likewise, do not conclude every reuse requires the exact same type of approval: **appropriate conditions depend on context and applicable rules**. This lesson covers technical/governance processes, not legal conclusions for a specific jurisdiction.

## 3. Why re-evaluate both classification and minimization?

There are two distinct questions:

- **Classification:** what protection level does the data object require in its new state, based on content, risk, recipients, and linkability?
- **Minimization:** what data types, record counts, granularity, duration, and plaintext access does the new purpose truly need?

A purpose change can leave the **classification level unchanged** while demanding **aggressive data reduction**. For example, delivery addresses remain high-protection data when referenced for reporting, yet the report needs only order counts by region and must never receive full addresses.

Conversely, combining multiple sources for a new purpose can yield inferred data or raise re-identification risk; in that case **classification requires review**, even if individual sources previously held lower ratings.

| Dimension | Mandatory question on purpose change | Resulting actions |
|---|---|---|
| **Necessity** | Is each field still needed for the new output? | Drop fields, aggregate, collect later, reduce precision |
| **Classification** | Did risk from usage, joining, or sharing change? | Re-assess protection levels for sources and derived sets |
| **Labeling** | Do purpose, sensitivity, category, and owner labels reflect the new use? | Create/update versioned metadata post-approval |
| **Access** | Who needs to view, which actions, and which record scope? | Purpose-, role-, and scope-based permissions; revoke excess rights |
| **Masking** | Does the recipient need plaintext? | Partial masking, indicator flags, or aggregates |
| **Sharing** | Is there a new recipient or processor? | Define contracts, field lists, and transfer channels |
| **Retention** | What storage needs and end times does the new purpose create? | Split durations by purpose and check related obligations |
| **Deletion** | Which data lacks a basis, and which copies need handling? | Delete/reduce data and verify execution |
| **Observability** | Do logs, traces, or events emit new data? | Adjust redaction, read access, and TTLs |
| **Testing/backup** | Does the new purpose replicate data elsewhere? | Bound copies, test data, and recovery handling |

**A purpose change does not automatically raise or lower sensitivity.** Classification decisions must reflect real risk; necessity decisions must reflect desired outcomes. Never substitute one for the other.

## 4. Re-evaluation workflow before permitting a new purpose

A workable workflow requires explicit steps and decision gates to avoid "verbal approvals" followed by discovering data already leaked across systems.

~~~mermaid
flowchart TD
    A["Request to use data for a new purpose"] --> B["Describe output, recipients, data, and changes"]
    B --> C["Check purpose registry and lineage"]
    C --> D{"Covered by current purpose/conditions?"}
    D -- "Unclear or No" --> E["Assess suitability and processing conditions"]
    D -- "Yes" --> F["Review technical and permission impact"]
    E --> G{"Sufficient basis to process?"}
    G -- "No" --> X["Do not deploy proposed use; revise approach"]
    G -- "Yes" --> F
    F --> H["Assess necessity, sensitivity, re-identification, recipients"]
    H --> I["Design minimal projection, access, masking, retention, deletion"]
    I --> J{"Owner and relevant roles approve?"}
    J -- "No" --> X
    J -- "Yes" --> K["Update versioned purpose/policy/labels"]
    K --> L["Deploy controls and run tests"]
    L --> M["Monitor, audit, and review periodically"]
    M --> N{"Did purpose, data, or recipients change again?"}
    N -- "Yes" --> B
    N -- "No" --> M
~~~

### Step 1 — Register the change request

The proposing team must describe the **new purpose at a verifiable level**: business question, output, source data, result consumers, start time, expected end, and why a smaller dataset cannot meet the goal.

Good example: "Aggregate delivery failure rates by district and week to adjust courier capacity, without building individual profiles." Insufficient example: "Use delivery data for advanced analytics."

### Step 2 — Identify data sources and current usage

Read from the organization's managed data inventory/catalog: asset ID, data owner, approved purpose IDs, sensitivity, data category, collection origin, retention period, replication flows, and recipients. Cross-check **actual data**, including derived fields, logs, events, and copies.

Do not treat a single **CONFIDENTIAL** tag as sufficient to understand all usage conditions; know **why this data exists and the restrictions attached to it**.

### Step 3 — Determine scope and processing conditions

Compare the new purpose with the original purpose and applicable policies. If sufficient basis is not yet established, **do not activate the new usage path** during review. Testing may use aggregated or synthetic artificial data if permitted and suited to test goals.

Document clearly which scenarios are approved, which conditions remain unmet, who holds decision authority, and alternative approaches.

### Step 4 — Evaluate necessity per field and per operation

For each data field:

1. If the field is removed, which output becomes impossible?
2. Can aggregated counts, broad regions, tokens, result flags, or masked values suffice?
3. Are individual-level records required, or only group-level outcomes?
4. Is the entire history needed, or only a bounded time window?
5. Must raw data remain stored after generating the result?
6. Can sensitive fields be isolated to a narrower-privilege processing zone?

Mark **REQUIRED**, **CONDITIONAL**, **NOT_NECESSARY**, or **NEEDS_REVIEW** **per purpose**. Never apply a blanket `necessary=true` flag to an entire dataset.

### Step 5 — Assess impact on classification and derived data

Check:

- Does the new purpose create more sensitive data via **source joins**, inference, or re-identification?
- Does transformed data genuinely lower risk, or can it still link back to individuals?
- Can recipients decrypt or reverse tokens?
- What classification levels should sources and derived outputs carry?
- Are extra protections needed for logs, backups, exports, and testing?

Do not automatically change **CONFIDENTIAL** to **PUBLIC** merely because data was hashed, encrypted, or aggregated. Downgrading requires assessing linkability with other sources and policy-compliant approval.

### Step 6 — Design and approve controls

Update **data contracts**, **field allowlists**, **access policies**, **masking**, **retention**, **sharing**, **audits**, and deletion workflows. Data owners coordinate with security, product, data governance, and compliance roles as appropriate.

Decisions should record *who approved, when, which policy version, what evidence, and limiting conditions*. Only after complete approval should the new purpose access data along the designed path.

### Step 7 — Deploy, test, and monitor

Test **allowed**, **denied**, **out-of-purpose**, **out-of-record-scope**, **unlabeled data**, **bulk export**, and **post-expiration usage** cases. Observe logs and data flows to detect data leaving approved field lists.

Initial approval is not a permanent state. Purpose, sensitivity, recipients, sources, or workflows may change again and must trigger a fresh review cycle.

## 5. Detailed example: from delivery to operational analytics and marketing

Suppose an e-commerce platform has an orders table with order ID, shipping address, email, purchase timestamp, product category, and delivery status. The original purpose is **order processing and delivery**.

Three proposals reach the data team:

- **A — Operations:** aggregate delivery failure rates by district and week to dispatch courier teams.
- **B — Marketing:** select individual customers based on residential area and order history to send promotions.
- **C — Engineering:** copy the orders table as-is into a test environment to test shipping fee calculation algorithms.

### 5.1. Splitting purposes and required fields

| Field | Original delivery | A: district/week report | B: personalized marketing | C: algorithm testing |
|---|---|---|---|---|
| `order_id` | Needed for order matching | Likely unnecessary in aggregated output | Unclear; requires separate proof and review | Can use synthetic IDs |
| `full_shipping_address` | May be needed to deliver to recipient | Plaintext unneeded after deriving suitable zone | Proposed plaintext use is a major change; verify necessity and conditions | Prefer synthetic/simulated structurally valid addresses |
| `customer_email` | Conditionally for order contact | Unneeded | Sending promotions requires evaluating purpose and permitted channels | Real emails unneeded |
| `purchase_timestamp` | May be needed for order tracking | Only week needed for weekly reports | Granularity depends on approved analysis | Can use synthetic timestamps |
| `product_category` | Item-type handling | Broad category for analytics may suffice | Requires evaluation under new purpose | Use sample product catalog |
| `delivery_status` | Delivery state handling | Normalized status needed | Insufficient proof of need for all campaigns | Use synthetic status set |

**A:** Perform aggregation inside an authorized system, emitting only district/week results with sufficient group size to limit re-identification. If reporting already falls within an approved analytics purpose, still check changes in granularity, recipients, and retention; otherwise, run a new-purpose review.

**B:** Collecting an address to deliver goods does not establish sufficient basis to use plaintext for ad personalization. Clarify purpose, processing conditions, allowed channels, applicable opt-out/restriction rights, impact on subjects, retention, and lower-data options. The conclusion may be **not deploying the proposed design**, or redesigning with an appropriate dataset, conditions, and controls.

**C:** Algorithm testing can be satisfied with synthetic artificial data preserving formatting, distances, and required edge cases. Never implicitly copy real customer data into environments with broader permissions, new logs, or uncontrolled retention.

### 5.2. Re-evaluating classification when data is transformed

From shipping addresses, the system derives **delivery_zone** and reports **delivery_failures_per_zone_week**.

- **Plaintext address:** retains classification matching identification and usage risks.
- **Per-`order_id` `delivery_zone`:** may still link directly to customers, so do not automatically treat it as public data.
- **Total failures by zone/week:** identification risk may decrease, yet evaluate **group size**, data rarity, combinability with public data, and sharing policies.
- **Area profile + individual purchase history:** can create new inference or individual-impact risks requiring sensitivity re-evaluation.

Classification must examine **data at every transformation point**, rather than copying source labels blindly to every derivative or auto-downgrading by table name.

### 5.3. Creating traceable decisions

Review record for Proposal A:

| Field | Illustrative conclusion |
|---|---|
| `change_id` | `PURPOSE-REVIEW-EXAMPLE-017` |
| `previous_purpose` | `ORDER_FULFILLMENT` |
| `proposed_purpose` | `DELIVERY_OPERATIONS_REPORTING` |
| `expected_output` | Delivery failure rate by district and week |
| `source_assets` | `orders.delivery_status`; `orders.shipping_address`; `orders.completed_at` |
| `necessity` | Needs only derived zone, week, and status; exclude email and plaintext address |
| `transformation` | Derive zone inside authorized boundary, then aggregate |
| `recipient` | Authorized operations team |
| `output_classification` | Pending or evaluated per aggregated data risk; do not default to `PUBLIC` |
| `retention` | Follows dedicated report policy; must be approved |
| `decision_state` | `APPROVED` only after completing assessment and controls |

This is a hypothetical record. `APPROVED` status is recorded only once the actual decision is confirmed by an authorized owner.

## 6. Designing metadata to manage multiple purposes

One field may be authorized for multiple purposes, each under different conditions. Separate:

1. **Data attributes:** data type, source, classification, owner, lineage.
2. **Purpose-based processing relationships:** purpose ID, fields used, permitted operations, recipients, durations, basis, and approval decision.
3. **Enforcement controls:** access policy, masking, exports, retention, deletion, monitoring.

Simulated metadata example:

~~~yaml
asset: sales.orders.shipping_address
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
source_purpose: ORDER_FULFILLMENT
owner: order_data_owner
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    decision: APPROVED
    necessary: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    permitted_operations: [READ_FOR_DELIVERY]
    recipients: [fulfillment_service, approved_delivery_partner]
    retention_policy_id: RET_DELIVERY_ADDRESS_V1
  - purpose_id: DELIVERY_OPERATIONS_REPORTING
    decision: APPROVED
    necessary: DERIVED_AGGREGATE_ONLY
    permitted_operations: [DERIVE_ZONE_AND_AGGREGATE]
    recipients: [controlled_aggregation_pipeline]
    output_policy_id: POLICY_ZONE_WEEK_REPORT_V1
  - purpose_id: PERSONALIZED_MARKETING
    decision: NOT_APPROVED
    necessary: NEEDS_REVIEW
    permitted_operations: []
policy_version: "3"
~~~

This format is a **design illustration**, not a mandatory schema to copy verbatim. What matters is **binding permissions to purpose and operation**, rather than a global `allowed=true` flag.

**Never embed real data such as addresses, emails, tokens, or sensitive content inside label names.** Metadata should describe attributes, policies, and asset references; metadata itself also needs edit permissions and auditing.

### 6.1. One label is not enough for every decision

Suppose a field carries **CONFIDENTIAL**. That label signals appropriate protection requirements, yet cannot answer:

- May it be used for ad campaigns?
- May it be sent to an analytics partner?
- Must it be kept after delivery?
- Must staff viewing only totals see plaintext?

These decisions require **purpose**, **necessity**, **recipient**, **operation**, **retention**, and **policy state**. If metadata is missing or a decision expired, the system must handle it safely per policy rather than defaulting the new purpose to allowed.

## 7. Enforcing a purpose gate before data access

In large data systems, document reviews alone may fall short. Design an enforcement point using metadata to allow or deny actions.

Illustrative pseudocode:

~~~text
function authorizeDataUse(actor, asset, purpose, operation, context):
    decision = purpose_registry.lookup(asset.id, purpose)

    if decision is missing:
        return DENY_AND_REQUEST_REVIEW

    if decision.state != APPROVED:
        return DENY_AND_REQUEST_REVIEW

    if decision.policy_version is expired:
        return DENY_AND_REQUEST_REVIEW

    if operation not in decision.permitted_operations:
        return DENY

    if not actor.has_permission(asset, purpose, operation, context):
        return DENY

    if not context.satisfies(decision.conditions):
        return DENY

    return ALLOW_WITH_FIELD_PROJECTION_AND_AUDIT
~~~

Real enforcement points must combine policies across **identity, role, purpose, record scope, environment, sharing channel, and time**. Never accept client-claimed `purpose` values as sufficient proof to grant access. Authority and purpose must be verified via workflows, appropriately trusted tokens/claims, and approval systems.

### 7.1. Giving recipients only the needed amount of data

Even when a new purpose is approved, each recipient receives only the approved **projection**.

~~~text
function buildDeliveryReport(sourceRows, approvedPolicy):
    require approvedPolicy.purpose == DELIVERY_OPERATIONS_REPORTING
    require approvedPolicy.state == APPROVED

    zoneWeeklyCounts = aggregateByZoneAndWeek(
        selectOnly(sourceRows, [shipping_address, completed_at, delivery_status]),
        deriveZoneInsideControlledBoundary = true
    )

    output = suppressOrAdjustSmallGroups(zoneWeeklyCounts)
    enforceOutputClassificationAndRecipients(output, approvedPolicy)
    return output
~~~

This pseudocode illustrates architectural requirements; `suppressOrAdjustSmallGroups` is only a risk-reduction hint, not guaranteed absolute anonymity. Small groups, rare zones, public data, and joinability across sources still require evaluation.

### 7.2. Deployment boundaries

Do not assume adding checks only to the main API suffices. Data may be read via SQL, exports, BI queries, background jobs, debug logs, object storage, and copies. Identify where policies are enforced and inspect bypass paths.

Where per-query purpose propagation is not yet feasible, use separate tables/views, per-job permissions, de-identified data stores, dedicated service accounts, or per-recipient data contracts. Exact implementation depends on infrastructure, yet must ensure new purposes **never grant access beyond approved decisions**.

## 8. Re-evaluating retention and deletion when purpose changes

A common error is extending old data retention merely because a new purpose appears. Answer:

1. Until when is source data still needed for the original purpose?
2. Does the new purpose qualify to process and retain specific data, with its own duration?
3. Can **aggregated/de-identified results** be produced and intermediate data deleted?
4. Which other retention obligations exist and must stay isolated from the new purpose?
5. Upon deletion, how are copies in caches, queues, exports, data warehouses, logs, tests, and backups handled?
6. If the new purpose is rejected or ends, how is data already produced handled?

### 8.1. Distinguishing lifecycle states

| State | Desired behavior |
|---|---|
| **ACTIVE_FOR_PURPOSE_A** | Used strictly within Purpose A bounds |
| **REVIEW_PENDING_FOR_PURPOSE_B** | Path for B not yet opened; evaluate only with permitted access methods |
| **APPROVED_FOR_PURPOSE_B** | Permitted actions and minimal data within approved bounds |
| **PURPOSE_B_ENDED** | Halt B flows, evaluate deleting/reducing generated data, and enforce separate retention |
| **RESTRICTED_RETENTION** | Keep restricted if specific basis remains; do not use for routine out-of-scope ops |
| **DELETE_OR_DEIDENTIFY** | Handle when no valid basis remains, with evidence and copy management |

Do not treat **approved purpose B** as a reason to keep **all fields of purpose A** indefinitely. If purpose B only needs a weekly report, keep the evaluated report rather than retaining plaintext addresses forever to regenerate it.

### 8.2. Retroactive workflow when a purpose change is discovered post-hoc

Sometimes pipelines ship data to a new system before evaluation. Upon discovery:

- Determine data scope, copies, recipients, timeframe, and access extent.
- Pause the new usage path in line with operational feasibility and policy; stop further replication.
- Re-evaluate suitability, risk, classification, and data necessity; notify incident/compliance roles if required by workflow.
- Delete or restrict over-transferred data per authorized decision; check backups, logs, exports, and derived data.
- Update permissions, tests, monitoring, and retain remediation records.

Never simply overwrite old-purpose metadata with the new purpose to legitimize existing copies. Systems must preserve **decision history and policy effective timestamps**.

## 9. Purpose changes across logs, backups, tests, and AI

### 9.1. Logs and telemetry

Initially logs are written to diagnose API errors: route, status code, trace ID, timestamp. Later, analytics wants to use logs to infer individual access habits to score users.

This is a change in **output and impact**, likely creating a new purpose. Ask whether personal identifiers, granular logs, and long histories are truly needed versus aggregated counts, and whether purpose/processing conditions cover it.

Avoid extending log retention or adding request bodies before evaluation. Redaction, access permissions, and log retention must fit actual purpose.

### 9.2. Backups

Backups exist for data recovery and business continuity. Using a full backup for a new data-mining campaign does not become valid simply because the data already exists. **Recovery purpose** and **analytics purpose** differ in recipient scope and needed data.

When restoring an older backup, ensure new limits, expired data, or deletion decisions are enforced per policy rather than reopening revoked uses.

### 9.3. Test environments

Pulling real data into dev environments to test features can create extra recipients, permissions, logs, and retention windows. For verifying calculation correctness, **synthetic artificial data** with edge cases may suffice. If real data is needed, evaluate purpose, necessity, and matching controls.

### 9.4. AI and advanced analytics

Using customer support content to resolve tickets is one purpose; using that content to **train or fine-tune models** can be another. Clarify:

- Actual needed outputs and input data types.
- Are customer identifiers, plaintext content, or full histories needed?
- Do external providers, training systems, or staging infra receive data?
- Could data be reconstructed or disclosed through outputs?
- What are retention limits for source data, checkpoints, embeddings, prompt logs, and evaluation sets?
- Are usage conditions, access rights, and deletion policies in place for the new purpose?

**Embeddings, vectors, or name-stripped data are not automatically anonymous.** Linkability, re-inference, and query leakage still require evaluation. Never downgrade classification merely because data was transformed into numeric representations.

## 10. Change governance: who approves and what gets logged?

Re-evaluation requires clear accountability. Role divisions below are illustrative; organizations may merge or split roles by scale.

| Role | Responsibility during purpose change |
|---|---|
| **Business/Product owner** | Describes output, need, lower-data alternatives, benefits, and timeline |
| **Data owner** | Decides whether to allow asset use within approved scope and conditions |
| **Data steward** | Manages inventory, metadata, lineage, taxonomy, label quality, and evidence |
| **Security/Privacy/Compliance** | Reviews risks, usage conditions, protections, and applicable organizational obligations |
| **Engineering/Data platform** | Designs projections, permissions, masking, retention, deletion, auditing, and testing |
| **Operations/Incident response** | Monitors real flows, detects drift, and coordinates remediation when issues arise |

A review record should contain at minimum:

| Attribute | Content |
|---|---|
| `change_id`, `reviewer`, `decision_at` | Identifier and approval history |
| `old_purpose`, `proposed_purpose` | Existing and newly proposed purpose |
| `data_assets`, `data_categories` | Involved assets and data categories |
| `existing_classification`, `proposed_classification` | Current and re-evaluated classification |
| `necessity_by_field` | Which fields are required, conditional, or excluded |
| `recipients`, `location`, `operations` | Recipients, processing location, and planned actions |
| `conditions_and_evidence` | Processing conditions and assessment evidence |
| `controls` | Access, masking, projection, retention, deletion, logging |
| `decision_state`, `policy_version` | `APPROVED` / `REJECTED` / `NEEDS_REVIEW` and version |
| `effective_at`, `review_due`, `rollback` | Effective time, review deadline, and rollback plan |

Never overwrite history: when purpose changes again or is revoked, you must know **which version applied at which time**. Data lineage must connect source data to derived sets and recipients to assess impact and execute deletion.

## 11. Testing purpose changes

### 11.1. Testing at access gates

~~~text
GIVEN asset = sales.orders.shipping_address
AND   requested_purpose = PERSONALIZED_MARKETING
AND   purpose_decision = NOT_APPROVED
WHEN  marketing_service requests individual addresses
THEN  request is denied
AND   event is audited

GIVEN asset = sales.orders.shipping_address
AND   requested_purpose = DELIVERY_OPERATIONS_REPORTING
AND   approved_operation = DERIVE_ZONE_AND_AGGREGATE
WHEN  reporting_job executes
THEN  only approved fields enter the controlled aggregation boundary
AND   output excludes raw addresses, emails and authentication secrets

GIVEN report policy is expired or purpose decision is under review
WHEN  a downstream service requests data
THEN  the configured safe default applies
AND   the owner is notified for review
~~~

These tests should pair with verification at real endpoints: SQL, APIs, event buses, warehouses, BI, exports, object storage, and systems with direct read access. If a recipient can query source tables bypassing the purpose gate, API-only controls will fail.

### 11.2. Testing retention and rollback changes

~~~text
GIVEN purpose B was approved with a limited dataset
WHEN  purpose B is retired
THEN  new processing and exports for B stop
AND   B-specific access permissions are revoked
AND   derived copies follow the approved deletion/retention policy

GIVEN source data are restored from an older backup
WHEN  the system resumes operation
THEN  current purpose policies are enforced
AND   previously expired or deleted records are reconciled per recovery policy
~~~

Never use "updated the label" as the sole acceptance criterion. Prove that **actual system behavior** changed.

### 11.3. Tracking metrics

- **Review coverage:** percentage of new-purpose proposals with decisions and owners prior to rollout.
- **Necessity coverage:** percentage of fields exported for a new purpose with explicit justification and conditions.
- **Policy drift:** real flows diverging from approved field/recipient/operation lists.
- **Stale decisions:** decisions unreviewed after purpose, schema, or recipient changes.
- **Propagation quality:** percentage of derived sets retaining proper lineage and protection metadata.
- **Access violations:** out-of-purpose requests blocked and investigated.
- **Retention compliance:** policy-compliant deletion/restriction across source and derived data.

High label counts do not prove successful evaluation if raw data still flows to every system or out-of-purpose queries remain permitted.

## 12. Common mistakes

| Mistake | Why it is dangerous | Remedy |
|---|---|---|
| "Validly collected for A means usable for B" | B has different purpose and processing conditions | Separately assess suitability and scope for B |
| Assigning sensitivity labels while ignoring purpose | Protection level is not a general usage license | Store and enforce purpose-specific decisions |
| Always keeping classification unchanged on joins | New dataset can enable inference/re-identification | Assess derived dataset and recipients |
| Always lowering sensitivity after masking/hashing | Values may be reversible, joinable, or inferable | Evaluate transformation effectiveness and linkability |
| New purpose is "analytics" so it gets the full table | Output usually needs only a subset or aggregate | Design field projections around reporting questions |
| Paper approval without updating permissions | Pipelines can still transmit excess fields | Deploy and test at every read/sharing point |
| Overwriting old labels without history | Unknown which decision governed past processing | Use versioning and effective timestamps |
| Extending whole-source retention for a new purpose | Retains unneeded data, raising risk and copies | Separate result data, enforce retention per purpose |
| Forgetting logs, backups, tests, and AI pipelines | Data spreads to broad-access places, hard to delete | Inventory and control secondary flows too |
| Quietly changing purpose via small tickets | Bypasses owners and reviews | Use review gates triggered by actual changes |
| Treating `NEEDS_REVIEW` as temporary allow | Decision lacks basis | Use safe defaults; open only once conditions are met |

## 13. Practical exercise

An organization holds **order history** data containing order ID, email, delivery address, purchase date, product category, and support notes. Initially collected to fulfill orders and handle post-sale requests. Analytics proposes three activities:

1. **Reporting** weekly order counts by region to adjust staffing.
2. **Scoring** repeat-purchase likelihood per customer, incorporating support notes.
3. **Testing** a zoning algorithm on a copy of the production database in development.

**Tasks:**

- Distinguish the existing purpose from the three new purposes; state what must be verified.
- For each proposal, identify data truly needed, data removable, classification needing review, recipients, and retention.
- Define mandatory prerequisites before granting access.
- Write three tests detecting out-of-scope usage.

### Reference solution guide

| Proposal | Evaluation direction and lower-data approach |
|---|---|
| **1. Regional/weekly reporting** | Use derived region, week, and aggregated order counts; do not export emails, support notes, or plaintext addresses. Check small-group identification risks, report permissions, and result retention. |
| **2. Individual scoring** | This is a new high-impact, inferential purpose; assess usage conditions, necessity of notes (which may hold highly sensitive data), permissions, impact, and alternatives. Do not enable data-reading pipelines without a decision; notes may need total exclusion or the proposal rejected. |
| **3. Algorithm testing** | Prefer synthetic artificial data with realistic distributions and edge cases. Do not copy the entire production database. If real data is strictly necessary, require conditions, classification, narrow permissions, deadlines, protected environment, and dedicated deletion workflow. |

**Sample tests:** reporting service receives no plaintext emails/addresses; scoring pipeline cannot read notes while purpose is unapproved; test environment holds no real data or provides documented approval and policy-compliant exception controls.

## 14. Pre-deployment checklist for a new purpose

- [ ] Current purpose and proposed purpose are described via concrete outputs.
- [ ] Whether proposed purpose falls within existing scope or requires separate review is determined.
- [ ] Processing conditions and approvers are verified per applicable policy.
- [ ] Sources, fields, recipients, data flows, and derived sets are inventoried.
- [ ] Every field has a necessity decision for the new purpose, with lower-data alternatives reviewed.
- [ ] Classification and re-identification risk are reviewed for source and output data.
- [ ] Purpose, sensitivity, recipient, operation, and retention are stored in versioned metadata.
- [ ] Read permissions, masking, field allowlists, and exports are configured per decision.
- [ ] Plans cover logs, caches, queues, backups, tests, and related AI/analytics paths.
- [ ] Effective deadlines, reviews, retirement workflows, and deletion/reduction exist.
- [ ] Tests blocking out-of-purpose use, plaintext access, excess exports, and post-expiration use pass.
- [ ] Owner, decision record, audit, and out-of-scope usage detection exist.

**Conclusion:** Re-evaluation when purpose changes is the practical bridge between **classification** and **data minimization**. A sound decision does not stop at "is this data sensitive?", but defines **which purpose is permitted**, **which data portion is needed**, **where it may be used**, **who may access it**, **until when**, and **how systems enforce it**. Whenever these conditions shift, policies, labels, permissions, retention, and derived data must be reviewed before expanding processing.
