# Data relevance: evaluating whether data fits the processing purpose

**Data relevance** is the degree to which **a field, record, document, or dataset genuinely helps accomplish a clearly defined purpose or decision**, in the **right context, scope, and time of use**. Data can exist, be validly formatted, and even be completely accurate yet be **irrelevant** to the task at hand. Conversely, a highly relevant field may lack the accuracy or freshness needed for safe use.

This lesson belongs to the **Accuracy and quality** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module focuses on **designing data classification and minimization policies**, from inventory, sensitivity labeling, and defining purpose and sharing scope to **masking, collection limits, retention, deletion, and protecting logs, copies, and test data**. In this context, assessing relevance answers a fundamental question: **why does the system need this data field for a specific activity, and when is it no longer needed for processing or delivery to recipients?**

> **Important boundary:** Relevance is a **fitness-for-purpose criterion**; it is **not a legal basis**, access permission, sharing license, or proof that the data is accurate. Information useful to business operations may still be prohibited from collection, use, storage, or disclosure if independent conditions are not met.

**Learning objectives:** After this lesson, learners can explain relevance versus accuracy, completeness, validity, timeliness, and representativeness; build a field–purpose–consumer matrix; establish criteria for selecting data by time and context; apply projection, filtering, and quality gates; design metrics to verify relevance; and integrate relevance into data inventory, data maps, minimization, retention, exports, and review processes.

## 1. "Relevant" data must always answer: relevant to what?

There is no `RELEVANT` label valid for all tasks. Data is only called relevant when its **purpose and usage scenario** are known.

Suppose a system stores an order with `order_id`, status, address, delivery phone number, amount, notes, and payment reference.

- When **creating a shipping label**, delivery address and contact method may be relevant.
- When **reconciling payments**, amount, currency, status, and transaction reference may be relevant; address is usually unneeded.
- When **computing daily revenue statistics**, daily aggregated metrics may suffice; lists of customer phone numbers are irrelevant.
- When **supporting a lost-delivery issue**, certain delivery details may be relevant **if** the agent is assigned to that exact ticket.
- When **debugging a serialization error**, synthetic data matching the schema and error structure is usually more relevant than a full production dump.

The same `delivery_phone` can be **relevant for shipping**, **irrelevant for revenue reporting**, and **unauthorized for an unassigned staff member**. Never drop the last clause simply because the first was established.

### Mental model formula

```text
Relevance = fitness of the data
            for (purpose + question/task + context
                 + point in time + required granularity)

Permitted processing = Relevance
                       AND valid processing/sharing conditions
                       AND authorization and scope
                       AND other security/lifecycle constraints
```

This expression is a **mental model**, not a legal rule or executable policy code. Relevance is a condition **to evaluate**, yet **insufficient** on its own to grant processing permission.

## 2. Distinguishing relevance from other data quality dimensions

Quality dimensions are often related but not synonymous.

| Evaluation dimension | Key question | Example |
| --- | --- | --- |
| **Relevance** | Does the data serve this purpose/decision? | Delivery address is unneeded for total revenue reports. |
| **Accuracy** | Does the data reflect reality as defined? | Does the document amount match the transaction value? |
| **Validity** | Does the value conform to schema, rules, and valid domains? | `currency=VND` belongs to supported codes. |
| **Completeness** | Is sufficient required data present for the task? | A shipment lacking a recipient address cannot be delivered properly. |
| **Timeliness/Freshness** | Is the data fresh enough at the time of use? | Delivery status from 12 hours ago may be too stale for immediate support. |
| **Consistency** | Do records/sources align under business rules? | Ledger and payment status may diverge while events are in flight. |
| **Uniqueness** | Are there unwanted duplicate records? | A transaction recorded twice causes double counting. |
| **Representativeness** | Does the sample/dataset reflect the target group and key variance? | Testing only successful orders misses failed refunds. |
| **Lineage/Provenance** | Where did data originate, how was it transformed, and what version is it? | Report comes from a period-aggregated source table. |

**Example A:** A customer phone number was entered and verified accurately. For **analyzing late delivery rates by province**, the phone number remains **irrelevant**; do not include it in the dataset merely because its "quality is very high."

**Example B:** The delivery address is the right field and relevant to dispatching shipments, yet **stale** because the customer just changed it. It has high relevance yet **insufficient freshness/accuracy**.

**Example C:** A dataset containing orders from only one region may be completely accurate per record, yet unrepresentative of the whole market. Using it for nationwide decisions may fail due to **scope/representativeness**.

### Relevance does not mean more fields are better

A dataset can be **fully complete for its purpose** even when omitting many fields present in the source schema. If a dashboard only computes daily `COUNT(order_id)`, adding `customer_name` and `delivery_address` does not make the output more fit; it merely expands the data surface requiring protection.

## 3. Six contextual dimensions for determining relevance

A useful relevance criterion should assess at least six dimensions.

| Dimension | Question | Signs of irrelevance |
| --- | --- | --- |
| **Purpose** | Which decision/action does this data enable? | Field lacks a specific consumer or business requirement. |
| **Subject/object scope** | Right person, order, tenant, record, and target set? | Pulling extra records from other customers or tenants. |
| **Time** | Value at which point in time is appropriate? | Using old state for current operational decisions. |
| **Granularity** | Individual records/fields or aggregate figures needed? | Copying raw PII when only counts are required. |
| **Context/semantics** | Does the field carry the right meaning in this scenario? | Using billing address as delivery address. |
| **Evidence and lineage** | Are source, version, and transforms clear enough to trust outputs? | Data lacks known origin or update status. |

For example, an address may:

- Have **high accuracy** in the customer profile.
- Have **valid formatting**.
- Be **relevant to invoice contact**.
- Yet be **irrelevant** to the current shipment if the order ships to a different pickup point.

Therefore, do not reuse the same `customer.address` field for all purposes; clearly define `billing_address`, `shipping_address`, source, and applicable timeframe.

## 4. Relevance at field, record, dataset, and flow levels

Evaluating relevance across levels yields different conclusions.

### Field level (field relevance)

In `GET /orders/{id}/summary`, the caller may only need `order_id`, `status`, and `estimated_delivery_window`. `delivery_phone`, `payment_ref`, and `support_note` should not appear in the response when unneeded.

### Record level (record relevance)

A monthly reconciliation job only needs transactions **belonging to the relevant period, tenant, and business status**. Pulling the entire transaction history simply because the query is easy is a scope violation.

### Dataset level (dataset relevance)

A dataset predicting late-delivery risk must cover appropriate times, geographies, shipping methods, and statuses. A set containing only successfully delivered orders may **omit the cases under study**.

### Flow level (flow relevance)

Data needed at one step does not automatically need to traverse **every downstream step**. The shipping adapter may need the phone number; the analytics topic usually does not. Relevance must be re-evaluated **at each boundary** rather than blindly inherited from the source.

| Level | Unit evaluated | Minimization decision |
| --- | --- | --- |
| Field | Column, attribute, JSON field, document segment. | Omit, project, mask, or grant separate action only. |
| Record | Row, object, dossier, event. | Filter by scope, tenant, state, time window. |
| Dataset | Table, file, report set, feature set. | Create subset/aggregate; assess bias and re-identification risk. |
| Flow | Producer → consumer → storage/export. | Do not forward raw fields if consumer does not need them. |
| Time/lifecycle | Versions and usage windows. | Do not retain/forward out-of-purpose data once need ends. |

## 5. Defining purposes specifically enough to decide needed data

Purposes like `BUSINESS`, `ANALYTICS`, or `SUPPORT` are too broad to determine relevance.

Instead, define:

- **Outcome:** what decision/action must be produced?
- **Actor/consumer:** who or which service uses it?
- **Object scope:** which orders/records/tenants?
- **Inputs:** which fields are genuinely needed to run the logic?
- **Output:** what result goes to whom, at what granularity?
- **Time window:** which time range is meaningful?
- **Dependencies:** can it be replaced with aggregates, statuses, references, or synthetic data?
- **Constraints:** processing/sharing conditions, duration, permissions, and data types.

### Comparing two descriptions

**Vague description:** "Operations needs customer data to improve service."

**Verifiable description:** "Over the past 30 days, measure late-delivery rates by carrier and province to prioritize SLA remediation; output is group-level aggregate rates containing no customer identities."

The second description allows immediately dropping several fields: full name, phone, detailed address, payment references, and ticket contents. Even so, designers must still evaluate **small groups, linkability, and input processing conditions**.

## 6. Purpose-based relevance matrix in a sales system

This table illustrates determining field sets **by task**; it is not a default permission list for everyone holding a role.

| Field | Active fulfillment | Payment reconciliation | Support checking status | Revenue reporting |
| --- | --- | --- | --- | --- |
| `order_id` | Needs appropriate reference | Needs link when approved | Needs right order ID | Can omit in aggregates |
| `order_status` | May be needed | Only when relevant to reconciliation | Needed | May be needed for filtering |
| `delivery_address` | Needed per delivery method | Unneeded | Usually unneeded; maybe specific case | Unneeded |
| `delivery_phone` | May be needed to contact | Unneeded | Usually unneeded; maybe hint only | Unneeded |
| `payment_ref` | Unneeded | May be needed | Unneeded | Unneeded in summary output |
| `amount_minor` | Usually unneeded for delivery | Needed | Not by default | Needed for aggregation |
| `currency` | Per shipping needs | Needed | Not by default | Needed for grouping/normalization |
| `support_notes` | Not by default | Unneeded | Only assigned ticket under handling | Unneeded |
| `event_time` | Needed for ETA/status | Needed to determine period | Needed for latest status | Needed for period grouping |

**Reading the table correctly:** "Needed" means **functionally relevant** in the example scenario, **not an automatic permission grant**. A delivery partner may only receive fields required by contract and assigned orders. A support agent must also pass tenant, assignment, and purpose checks.

### Alternative decisions

If support only needs to confirm the caller's last digits `4821`, a masked `contact_hint` may suffice. If no contact check is needed, **omitting the field entirely** is better than creating a hint. If the carrier genuinely needs the full number for an order, that is a **separate evaluated recipient/action**.

## 7. Relevance and data minimization: reducing data at three stages

Relevance assessment applies across **collection, processing/sharing, and retention**.

| Stage | Relevance question | Design outcome |
| --- | --- | --- |
| **Collection** | Is the field needed for the declared purpose and workflow? | Do not ask for birth date if only sending an order code and no other approved need exists. |
| **Processing** | Must this field be read, joined, computed, or passed at this step? | Use projections, aggregates, and consumer-specific event schemas. |
| **Access/sharing** | Does the recipient need the raw value or just an outcome/hint? | Omit, server-side mask, minimal exports only. |
| **Storage** | Is the data still needed for identified purposes/obligations? | Assess TTL/retention by record type, state, and permissions. |
| **Deletion** | Which copies are no longer needed, and which retain valid basis? | Clean up source/derived copies, restore reconciliation. |

**Relevance changes over time.** A delivery address may be needed for an undelivered order, yet post-delivery keeping that address across caches/queues/debug logs may be unnecessary. However, transaction records may retain retention obligations or dispute needs: **ending delivery duty does not automatically mean deleting all order info immediately**.

### Relevant does not mean retain forever

High relevance **at dispatch time** does not justify long-term relevance for technical logs or analytics datasets. Define **retention triggers**, remaining purposes, and processing accountability separately for each copy.

## 8. How can relevance and accuracy conflict?

Four cases commonly cause confusion:

| Relevance | Accuracy | Example | Appropriate action |
| --- | --- | --- | --- |
| High | High | Right delivery address for upcoming delivery. | Use in authorized flow, only with parties needing it. |
| High | Low/insufficiently trusted | Old address after customer changed it. | Verify/update before dispatching shipment. |
| Low | High | Accurate birth date when job only sums revenue. | Exclude from processing/output. |
| Low | Low | Irrelevant and inaccurate old notes. | Do not duplicate; handle per lifecycle, do not default to "fix to use." |

**Do not cleanse all data merely because it is inaccurate** if that data is unneeded for the purpose. Running a campaign reconciling millions of customer phone numbers to improve a total revenue dashboard can create **superfluous data processing**. Conversely, relevant yet inaccurate fields need a **quality gate** before high-consequence decisions.

### Data accuracy in processing context

A value accurate in source A may be wrong in context B. For example:

- `billing_address` may be accurate for invoicing yet wrong as a shipping address.
- `estimated_delivery_time` accurate at order creation no longer represents the current ETA.
- Payment status `AUTHORIZED` does not equal `CAPTURED`, though both are valid states.
- Values from an old backup no longer match current permissions or post-snapshot updates.

Relevance thus requires **semantics + timestamp + lineage**, not just field names.

## 9. Time relevance: at what point is data still relevant?

A dataset may cover the right subject and purpose yet **the wrong time**.

### Three types of time to distinguish

- **Event time:** when the real event occurred, e.g., order status transition time.
- **Processing/ingestion time:** when the system received or processed the event.
- **Effective/valid time:** when a value begins and ceases being effective in business logic.

A `DELIVERED` event queued 30 minutes late may remain relevant for **historical reporting by event time**, yet not necessarily represent the latest state if a subsequent event occurred.

### Time examples in decisions

| Task | Time type to evaluate | Common mistake |
| --- | --- | --- |
| Current status support | Latest effective state and version. | Reading stale cache and claiming order is undelivered. |
| Daily revenue report | Recognition timestamp per accounting/business rules. | Grouping by ingestion time shifts late events to another day. |
| Refund reconciliation | Effective transaction timestamp and state. | Summing both `PENDING` and `SETTLED` as two amounts. |
| Dispatching shipment | Address and delivery instructions of current version. | Using snapshot address from before customer edit. |
| SLA analysis | Event time, timezone, observation window. | Mixing timestamps from inconsistent timezones. |

**Freshness thresholds** should match the task. An address change within minutes matters for active delivery; historical records for reconciliation may need to retain values as of occurrence time to preserve document integrity.

### "Latest" is not always "right"

In historical analysis, using data **as-of** a specific point is what carries meaning. Do not overwrite historical states needed for audits just so every value looks current; instead manage versions and clear semantics.

## 10. Granularity relevance: per-record or aggregated?

Finer granularity does not always yield better decisions. It can raise cost, risk, and noise.

**Example:** Management wants weekly returned-order counts per region.

An **excessive** design supplies every order, customer name, phone number, address, and full complaint text.

A **better-targeted** design produces an aggregate table:

```text
week_start | region_code | returned_order_count | total_order_count
-----------+-------------+----------------------+------------------
2026-11-23 | region_A    | 18                   | 1,240
2026-11-23 | region_B    | 7                    | 620
```

Figures are **hypothetical for illustration**. Depending on purpose, still assess **small groups, differencing across queries, and linkability** before publishing. Aggregation does not automatically guarantee anonymity.

### Rules for choosing granularity

1. Does the decision require **acting on individuals** or only trends?
2. Can **aggregate metrics** replace raw rows?
3. Is region/week detail enough, or is address/minute required?
4. Are groups large enough to limit personal inference?
5. Do audit or verification needs require a restricted, role-authorized subset of source records?

Separate **analytics datasets** from **transactional sources**, and do not auto-export raw sources because reports "might need drill-down."

## 11. Use-case relevance evaluation process

An implementable process:

1. **Describe decision:** document decision, output, actors, recipients, and time window.
2. **Inventory candidates:** list fields, record sources, categories, classifications, owners, and lineage.
3. **Prove necessity:** each field needs justification: does it directly drive the logic or serve as an irreplaceable dependency?
4. **Check correctness/fitness:** is the data still accurate, fresh enough, semantically right, and in scope?
5. **Check permission:** do purpose, permissions, sharing limits, tenant, and independent obligations allow use?
6. **Choose transformation:** omit, project, aggregate, mask, generalize, or substitute synthetic data.
7. **Define contract:** schema/row predicates, version, quality thresholds, TTL, and recipients.
8. **Review & implement:** data owner/steward and security/privacy by impact, PEP at processing points.
9. **Measure:** test for surplus fields/rows, leakage, required-field completeness, and business KPIs.
10. **Reassess:** whenever schemas, purposes, recipients, laws/policies, or data change.

```mermaid
flowchart TD
    A["Specific purpose / decision"] --> B["Inventory inputs and sources"]
    B --> C["Assess necessity by field/record/time"]
    C --> D{"Irrelevant data present?"}
    D -- "Yes" --> E["Omit / narrow scope / aggregate"]
    D -- "No" --> F["Check accuracy, freshness, lineage"]
    E --> F
    F --> G{"Right context and quality?"}
    G -- "No" --> H["Fix source / await verification / do not use"]
    G -- "Yes" --> I["Check permissions, purpose, and lifecycle"]
    I --> J{"Permitted to process/share?"}
    J -- "No" --> K["Deny or review workflow"]
    J -- "Yes" --> L["PEP enforces projection/controls"]
    L --> M["Inspect output + minimal audit"]
    M --> N["Monitor drift and re-review when purpose changes"]
```

**Highly relevant data that is unauthorized to process** must route to `DENY` or the proper review step, never straight to `PERMIT`.

## 12. Relevance profiles in the data inventory

Data inventories often record asset names and sensitivity levels. To support minimization, add **explicit linkage between assets and actual purposes in use**.

| Metadata field | Meaning |
| --- | --- |
| `asset_id` | Asset/record or field-group identifier. |
| `data_category` / `classification` | Category and sensitivity level. |
| `business_owner` / `data_steward` | Person accountable for evaluating relevance and quality. |
| `approved_purpose_refs` | References to purposes reviewed through governance. |
| `consumers` | APIs, jobs, user groups, or partners using the data. |
| `required_fields_by_purpose` | Fields needed per use case; not default for every consumer. |
| `record_scope_rules` | Tenant, time window, statuses, and subjects. |
| `freshness_requirements` | Freshness conditions per consumer. |
| `quality_dimensions` | Accuracy/completeness/consistency/representativeness checks needed. |
| `lineage_refs` | Sources, versions, transformations, and export targets. |
| `review_triggers` | Changes that invalidate prior relevance assessments. |
| `retention_policy_refs` | Source and derived lifecycle per purpose/obligation. |

**Illustrative YAML metadata** example, not a deployed policy engine:

```yaml
asset_id: orders_primary
classification: CONFIDENTIAL
categories: [PERSONAL, FINANCIAL, TRANSACTIONAL]
business_owner: fulfillment_team
quality_steward: commerce_data_team
purposes:
  - code: ORDER_FULFILLMENT
    consumer: shipping_adapter
    relevant_fields:
      - order_ref
      - delivery_name
      - delivery_address
      - delivery_phone
    record_scope: "Only orders assigned to the adapter"
    freshness_rule: "Current delivery data at dispatch time"
    destination: approved_shipping_partner
  - code: REVENUE_REPORTING
    consumer: finance_analytics
    relevant_fields:
      - accounting_date
      - amount_minor
      - currency
      - recognition_status
    output_granularity: aggregated_by_day
    record_scope: "Authorized period/tenant only"
    destination: approved_analytics_store
lineage_ref: orders_data_map_v6
retention_policy_ref: orders_lifecycle_v3
review_triggers:
  - new_field_or_attachment
  - new_data_consumer
  - purpose_change
  - source_semantics_change
  - accuracy_or_freshness_incident
```

The example avoids real personal data in metadata. `destination` and `approved_purpose` strings must be validated against **trusted registries/approvals** in real systems, never taken from client self-declarations.

## 13. Data map and lineage: knowing where data went and whether it is still needed

Relevance is not checked only when reading the source. A record can travel through databases, events, caches, warehouses, exports, logs, and test environments.

```mermaid
flowchart LR
    CHECK["Checkout"] --> DB[("Orders DB")]
    DB --> SHIP["Shipping projection"]
    SHIP --> PARTNER["Approved carrier"]
    DB --> FIN["Finance projection"]
    FIN --> LEDGER[("Ledger")]
    DB --> EVENT["Outbox: minimal event"]
    EVENT --> ANA["Aggregate / analytics"]
    ANA --> DW[("Analytics store")]
    DB --> SUPPORT["Support summary DTO"]
    DB --> CACHE[("Cache / search")]
    DB --> BK[("Backup / restore")]
    SUPPORT --> LOG[("Minimal diagnostics")]
    CONTROL["Purpose + relevance + policy review"] --> SHIP
    CONTROL --> FIN
    CONTROL --> ANA
    CONTROL --> SUPPORT
```

### Relevance must be rechecked at every consumer

- **Shipping:** contact and address data may be needed for a specific delivery order.
- **Finance:** needs financial amounts and states, not automatically addresses.
- **Analytics:** needs only fields/aggregates for metrics.
- **Support:** needs info on assigned orders/tickets, often not full contact details.
- **Logs:** need correlation IDs, error codes, latency; not raw order bodies.
- **Backups:** recovery purposes have different needs from analytics, yet must protect copies and retention.

When adding a new consumer to an event stream, never assume it can view **every field in the source event**. Re-run the field–purpose review and design an appropriate schema.

## 14. Relevance across lifecycle and state transitions

As an order moves `CREATED → READY_TO_SHIP → SHIPPED → DELIVERED`, data needs evolve.

| State | Typical task | Relevant data |
| --- | --- | --- |
| `CREATED` | Confirm order, prepare payment. | Order contents, necessary transaction details. |
| `READY_TO_SHIP` | Create shipment label. | Current version of address/contact, tracking code. |
| `SHIPPED` | Track transit. | Tracking number and latest status. |
| `DELIVERED` | Reconcile/complete. | Status, delivery confirmation per record policy. |
| `REFUND_PENDING` | Verify refund. | Payment reference and refund status. |
| `ARCHIVED` | Retain records under remaining obligations. | Restricted dataset and permissions per remaining purpose. |

A system need not delete a phone number immediately upon `DELIVERED`; valid tasks like dispute handling and record-keeping obligations may remain. However, **do not propagate that phone number into post-delivery statistical events** or keep copying it to staging on the grounds that "it was needed for shipping earlier."

### Relevance window is not retention window

- **Relevance window:** how long data remains useful/required for a specific task.
- **Retention window:** how long data is retained for identified purposes and obligations.
- **Access window:** how long an actor/consumer may view or act on it.

These three windows can differ. For instance, a delivery partner may access contact info only during active delivery, whereas core records may be kept longer under restricted access for obligations.

## 15. SQL: query only relevant records and fields

"Fetch everything then filter later" patterns route unnecessary data through multiple components.

### Avoid for summary reporting

```sql
-- Anti-pattern example; lacks tenant, purpose, and field minimization boundaries.
SELECT *
FROM orders;
```

### Task-scoped projection/filter

Daily revenue totals can use a query like:

```sql
-- Illustrative PostgreSQL example; enforce policy and permissions server-side.
-- occurred_at and accounting_date may differ: choose the right semantics.
SELECT
    accounting_date,
    currency,
    SUM(amount_minor) AS recognized_amount_minor,
    COUNT(*) AS recognized_order_count
FROM accounting_order_facts
WHERE tenant_id = :verified_tenant
  AND accounting_date >= :from_date
  AND accounting_date < :to_date
  AND recognition_status = 'RECOGNIZED'
GROUP BY accounting_date, currency
ORDER BY accounting_date, currency;
```

This query uses a **hypothetical** accounting fact table and server-verified parameters. `recognition_status` is an illustrative rule; real business logic must define revenue recognition, refunds, and cancellations separately. Never infer from a status name alone that all revenue was recognized accurately.

**Learning point:** `delivery_phone`, `delivery_address`, and support notes are unneeded in this aggregation.

### Record scope is also relevance

For a carrier-specific delivery report:

```sql
-- Verify authorization/tenant and carrier relationship before execution.
SELECT
    shipment_ref,
    current_status,
    last_status_at
FROM shipments
WHERE tenant_id = :verified_tenant
  AND carrier_id = :authorized_carrier
  AND current_status IN ('READY', 'IN_TRANSIT', 'DELAYED')
  AND last_status_at >= :window_start;
```

This is an **active-status task example**, not a universal rule for all reports: if investigating delayed orders that already completed, the `current_status` filter above **misses the needed subjects**. Relevance must follow the business question, not merely "filter as few rows as possible."

### Risks of misguided optimization

- Filtering out **needed** records, making reports incomplete or biased.
- Filtering on `created_at` when the task requires `event_time`.
- Keeping only `SUCCESS` in test sets for systems needing to verify `FAILED`.
- Dropping currency and summing amounts across different currencies.
- Hiding cross-tenant rows in UI while still loading them via API.
- Using a `latest_address` column for an **as-of** historical delivery report.

Minimization must cut **unneeded data**, not discard critical decision inputs.

## 16. API/DTO: relevance must be enforced on the backend

Suppose a support page needs only `order_id`, `status`, `delivery_window`. Do not return the full `OrderEntity` and hide address/phone with CSS.

**Java/Spring Boot pseudocode** example:

```java
SupportOrderSummary getSupportSummary(String orderId, AuthenticatedActor actor) {
    OrderMetadata metadata = orderRepository.findMetadataForAuthorization(orderId);

    if (metadata == null ||
        !authorization.canViewAssignedOrder(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    DataUseRequest request = new DataUseRequest(
        actor.verifiedTenant(),
        actor.subjectRef(),
        metadata.orderId(),
        metadata.recordVersion(),
        "VIEW_ORDER_SUMMARY",
        "CUSTOMER_SUPPORT"
    );

    PolicyDecision decision = policyEngine.evaluate(request);

    if (!decision.permitsAction() ||
        !decision.allMandatoryControlsSupported()) {
        throw new AccessDeniedException("Data use denied");
    }

    // Query/DTO fetches only fields genuinely needed for the approved use case.
    SupportOrderSummary summary = orderRepository.findSummaryProjection(
        metadata.orderId(),
        actor.verifiedTenant(),
        decision.approvedFieldAllowlist()
    );

    audit.recordMinimalDecision(decision.id(), metadata.orderId());
    return summary;
}
```

**Note:** This snippet illustrates boundaries, not a directly runnable controller. Real implementations must define record/tenant permissions, field/DTO compatibility, version checks, race conditions, and security contexts. `purpose` **must never be trusted from client-supplied HTTP strings**. If masking or projection obligations cannot be enforced, never fall back to returning the raw entity.

### When data is relevant yet unauthorized

For instance, `delivery_phone` may be relevant to resolving a lost order, yet a support agent unassigned to that ticket does not automatically gain access. **Relevance reviews select useful inputs; authorization/policy decides execution and sharing.**

## 17. Event/stream: deliver data tailored to consumers

A full-entity `order_updated` event often carries fields consumers do not use:

```json
{
  "event_type": "order_updated",
  "order_id": "ord_demo_17",
  "delivery_name": "Fake Recipient",
  "delivery_phone": "0000000000",
  "delivery_address": "Fake Address",
  "payment_ref": "payment_demo_01",
  "status": "IN_TRANSIT"
}
```

If analytics only counts orders by status, design a more minimal event:

```json
{
  "event_id": "evt_demo_17",
  "event_type": "order_status_changed",
  "order_ref": "ord_demo_17",
  "status": "IN_TRANSIT",
  "event_time": "2026-11-30T07:00:00Z",
  "record_version": 11
}
```

Even `order_ref` can be a **pseudonymous identifier linkable to an individual**; if the consumer only needs aggregate counts, consider **aggregate/event metrics** instead of record-level references. Schemas should fit purpose and recipient.

### Three distinct types of event relevance

1. **Payload relevance:** does the consumer need this field?
2. **Temporal relevance:** is the event within the right window and order? Is it delayed/duplicated?
3. **State relevance:** is the event still effective relative to record version or tombstones?

Retry/DLQ/replay messages may carry old data. Relevance must be re-evaluated when an event informs a current decision; meanwhile, historical reports may need to **preserve original event times** rather than overwriting them with processing times.

## 18. Data relevance for unstructured data

For emails, contracts, logs, chats, and PDF/Office documents, relevance does not sit in an easily filtered column.

Example **supporting a payment error**: a ticket contains error descriptions alongside names, addresses, other transaction details, and identity document photos.

| Component | Potentially relevant to error analysis? | Handling approach |
| --- | --- | --- |
| Error code, timestamp, request correlation ID | Usually yes. | Keep in technical ticket with appropriate permissions/TTL. |
| Sanitized stack trace | Potentially yes. | Redact tokens, emails, and user payloads. |
| Reproduction instructions | Yes. | Convert to synthetic scenarios, avoid raw data. |
| Identity document images | Usually not for serialization bugs. | Exclude from general bug stores; handle per original record/purpose. |
| Access tokens, passwords in logs | Should not go to debugging. | Block/revoke secrets and run incident response. |
| Full source contract/PDF | Not by default. | Produce derived excerpt/format needed for inspection. |

**Technical note:** When extracting excerpts from PDF/Office files, inspect **text layers, metadata, comments, tracked changes, hidden sheets, notes, and embedded objects**. Covering text with a black box does not reliably remove underlying content. In scanned images, info may remain in pixels even if OCR misses it.

### Segment- and purpose-based relevance

A single file has multiple parts: delivery info is relevant to dispatch, payment terms are relevant to finance, and personal data may need retention at source yet remain **irrelevant to public copies**. Create purpose-scoped derived artifacts/field projections and preserve lineage rather than downgrading the entire original.

## 19. Relevance in search, RAG, and retrieval

When building search or **retrieval-augmented generation (RAG)**, "relevance" usually means **how well retrieved documents/chunks match the query**. That is one facet of data relevance, yet does not replace usage authorization.

### Two gates to pass

1. **Authorization/data-use gate:** are the corpus, document, tenant, record, purpose, and retention permitted for retrieval and use in this flow?
2. **Retrieval relevance gate:** within the authorized set, which chunks answer the question, are fresh enough, and have sound provenance?

If search matches a contract from **another tenant**, the result may score high on semantic relevance yet **must still be blocked**. Never stuff documents into the prompt first and check permissions only on the final answer.

### Why a relevant chunk can still be dangerous

- The chunk contains PII unnecessary for answering, despite topical relevance.
- The index retains a stale version after source content changed/deleted.
- Vectors/embeddings may leak/infer information depending on design; never assume anonymity.
- Citations link to files the requester lacks permission to access.
- Documents contain malicious or untrusted instructions; similarity does not elevate content into authorized system directives.
- Query expansion/re-ranking may inadvertently cross tenant or purpose boundaries.

Pipelines should apply **permission filters before retrieval or at trusted candidate selection**, recheck at display time, and supply only **authorized, necessary chunks** to context. Depending on the application, sensitive-content review may be required before sending to models or external processors.

## 20. Relevance in analytics and machine learning

A variable having **correlation** with a target does not mean it is permitted, causal, or stable under environment shifts.

Example model predicting **late-delivery risk**:

| Feature | Potential suitability | Risk |
| --- | --- | --- |
| Estimated delivery distance | Potentially logistically relevant. | Needs trustworthy source and accuracy. |
| Shipping method | Potentially relevant. | Data drift if carriers change workflows. |
| Order handoff timestamp | Potentially relevant. | Leakage if field appears only after outcome is known. |
| `customer_name` | Usually unneeded. | PII and proxy for personal traits. |
| `delivery_phone` | Usually unneeded for prediction. | Raises risk, personal linkability, keep out of feature store. |
| Prior incident counts by route/hub | Potentially relevant. | Choose appropriate historical window and grouping. |

### Feature relevance does not mean feature permitted

When evaluating features, also check:

- **Data leakage:** do post-decision fields artificially inflate offline metrics?
- **Stability:** do feature distributions/definitions shift over time?
- **Proxy risk:** does the variable correlate with sensitive attributes or drive improper outcomes?
- **Purpose compatibility:** was the data collected/permitted for this purpose?
- **Data minimization:** do less sensitive features deliver sufficient performance?
- **Evaluation:** does the dataset represent deployment conditions and key subgroups?

**Never use "higher model accuracy" as the sole justification** for feeding extra personal data into training pipelines. Assess practical utility, processing authority, fairness where appropriate, and independent governance.

## 21. Quantifying relevance: use-case precision and coverage

In data selection pipelines, **precision/recall**-style metrics can apply when a **reviewable standard** exists for records actually needed for a purpose.

Suppose in a test set the team established:

- **140 records genuinely needed** for the delivery task under review.
- The filter selected **160 records** to send downstream.
- Among the 160 selected records, **120 are genuinely needed** and **40 are superfluous**.
- **20 needed records were missed**.

\[
\text{Selection precision}=\frac{120}{120+40}=75\%
\]

\[
\text{Selection recall}=\frac{120}{120+20}\approx85{,}7\%
\]

| Group | Record count | Meaning |
| --- | ---: | --- |
| Relevant and selected (TP per review criteria) | 120 | Needed data included in set. |
| Irrelevant yet selected (FP) | 40 | Superfluous copy/processing to reduce. |
| Relevant yet missed (FN) | 20 | Risk of missing data for business operations. |
| Irrelevant and unselected | Not stated | Total population needed if computing other ratios. |

**Interpret carefully:**

- Low precision means **excess superfluous data** in the selected set.
- Low recall means **dropping genuinely needed data**, impacting function and fairness.
- Neither figure proves **processing authority**, content quality, or valid sharing conditions.
- Here `TP/FP/FN` classify **reviewed purpose fit**, distinct from PII/DLP detector `false positives`. Do not conflate the two.
- Relevance "ground truth" can vary by use case; consistent reviewers and guidelines are needed.

**Do not maximize precision by selecting almost nothing** if essential cases are lost. Relevance serves **having the right sufficient data**, not minimal data at all costs.

## 22. Example: measuring scope reduction without overclaiming on bytes

Suppose an old job read **60,000 records × 20 fields**, and after relevance review the new job needs **12,000 records × 5 fields**.

```text
Logical field-values before: 60,000 × 20 = 1,200,000
Logical field-values after:  12,000 ×  5 =    60,000
Logical cell reduction:      1 - 60,000 / 1,200,000 = 95%
```

**95% is the reduction in logical cells** under the assumption; **it does not automatically equal a 95% reduction in storage, cost, runtime, or re-identification risk**. Field sizes vary widely; queries may still scan many rows; indexes/caches/backups persist; and even a single record holding a real secret can pose severe risk.

Still, the example shows the value of setting **row/field scope** prior to export rather than processing everything and trying to mask at the end of the pipeline.

## 23. Relevance scores: use as signals, not policy substitutes

Data teams sometimes want to score field or dataset relevance. An illustrative formula could be:

\[
S = 0{,}4 P + 0{,}2 T + 0{,}2 G + 0{,}2 Q
\]

Where:

- `P`: fit for purpose/task.
- `T`: temporal fit.
- `G`: fit in granularity/scope.
- `Q`: trust in quality and provenance.

Each component ranges **0–1** per internal rubric. This is **not a universal evaluation standard**; coefficients are **illustrative numbers** requiring testing per use case.

### Pitfall of relying on a single score

If a field scores `0.95` yet **sharing is prohibited**, policy must **deny** it. If a field has modest relevance yet is mandatory for transaction integrity or document proof, do not delete it merely because of a low score.

Separate them:

```text
Hard gates:
    lawful / permitted purpose
    subject/object/tenant authorization
    security and retention constraints

Relevance decision:
    necessary for this use case?
    correct semantics, time and granularity?
    reliable enough for intended consequence?

Output:
    include/minimize/verify/review/deny
```

A score can help **prioritize review queues**, never serve as an "auto-grant access" or "auto-delete data" button when other conditions are missing.

## 24. Operational metrics to track

| Metric | Question | Interpretation |
| --- | --- | --- |
| **Unused-field rate** | How many fields are collected/transmitted yet unused by any consumer for approved purposes? | Signal for review; do not delete immediately just from low access logs. |
| **Excess-field exposure** | Do APIs/exports return fields outside the allowlist? | Clear minimization breach indicator. |
| **Out-of-scope record rate** | How many records fall outside needed tenant/window/state? | Requires purpose-based ground truth. |
| **Required-field completeness** | How many records lack fields mandatory for the task? | Prevents over-trimming that breaks operations. |
| **Freshness SLA compliance** | Does data meet the freshness required for the action? | Workflow-specific; avoid one SLA for all sources. |
| **Wrong-semantic-field incidents** | Were billing/shipping addresses or timestamp types mixed up? | Signal of flawed data contracts. |
| **Source–derived drift** | Do outputs still match effective source/versions? | Especially critical for labels, permissions, and deletion states. |
| **Consumer purpose coverage** | Do consumers/flows have reviewed purposes and field matrices? | Detects "ownerless" pipelines. |
| **Export field-scope compliance** | Do column/row sets match approvals? | Reduces sharing leakage. |
| **Nonproduction raw-data copies** | Are unneeded production copies in dev/staging/test? | Check actual copies, not just tags. |
| **Relevance-review backlog** | How long have unassessed fields/flows waited? | Prioritize by risk; never auto-grant when backlogs grow. |
| **Deletion/retention drift** | Where does data past its need still persist? | Tie to lineage, backups, and valid retention bases. |

**Do not log full payloads to measure metrics.** Log schema IDs, decision IDs, field names, or appropriate counts; field names and identifiers can still be sensitive, so enforce access controls and retention on telemetry.

### Business effectiveness and data protection must be measured together

An optimization cutting 80% of export fields that drops 30% of reconcilable transactions **fails**. Measure **reduction of unneeded data**, **completeness of required inputs**, and **task outcomes** together.

## 25. Data quality gates: blocking unfit data before action

A quality gate is an automated/human-reviewed check layer before data drives critical decisions or goes downstream.

### Condition groups

1. **Relevance gate:** right use case, tenant, row/field scope, time window, and granularity?
2. **Accuracy/validity gate:** values match schema and reality per checked rules?
3. **Freshness gate:** timestamp/version within meaningful bounds for the task?
4. **Consistency gate:** relationships across sources and transforms valid?
5. **Permission gate:** purpose, permissions, recipient, and processing/sharing conditions active?
6. **Lifecycle gate:** is data deleted/restricted or past purpose?
7. **Output gate:** does payload/file contain out-of-scope fields, records, or metadata?

```mermaid
flowchart TD
    A["Input dataset / export request"] --> B["Relevance: field/row/time/purpose"]
    B --> C{"Right scope?"}
    C -- "No" --> D["Narrow scope or block"]
    C -- "Yes" --> E["Quality: accuracy/validity/freshness"]
    E --> F{"Trustworthy enough?"}
    F -- "No" --> G["Quarantine / verify / correct"]
    F -- "Yes" --> H["Authorization + lifecycle"]
    H --> I{"Permitted?"}
    I -- "No" --> J["Deny / review"]
    I -- "Yes" --> K["Projection / aggregation / mask"]
    K --> L["Inspect final output + lineage"]
    L --> M{"Obligations satisfied?"}
    M -- "No" --> J
    M -- "Yes" --> N["Deliver to approved consumer"]
```

A **PDP** may return `PERMIT_WITH_OBLIGATIONS` such as allowing three fields or mandating masking; the **PEP** must enforce them. If an obligation cannot be enforced, **never fall back to sending raw data**.

### Conditions must be server-verified

Never trust client-supplied claims like `purpose=APPROVED`, `tenant_id`, `is_relevant=true`, or `classification=PUBLIC`. Such metadata must bind to trusted identity, policy, and data sources.

## 26. Sample policy-as-code for relevance and minimization

The YAML example below is an **illustrative DSL**, not a config directly executable on an existing policy engine.

```yaml
policy_id: customer_order_relevance
version: 4
owner: commerce_data_governance
default_effect: DENY
rules:
  - id: support_order_summary
    action: VIEW_ORDER_SUMMARY
    purpose: CUSTOMER_SUPPORT
    require:
      - authenticated_actor
      - verified_tenant
      - assigned_order_or_other_approved_scope
      - active_record
      - trusted_label_version
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - order_id
        - order_status
        - delivery_window
      deny_fields:
        - delivery_phone
        - delivery_address
        - payment_ref
        - raw_support_note
      audit: MINIMAL_METADATA

  - id: shipping_contact
    action: SEND_SHIPPING_DATA
    purpose: ORDER_FULFILLMENT
    require:
      - authorized_carrier
      - active_shipment
      - current_delivery_details
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - shipment_ref
        - delivery_name
        - delivery_address
        - delivery_phone
      recipient_scope: ASSIGNED_CARRIER_ONLY
      retention_ref: approved_delivery_policy

  - id: finance_daily_aggregate
    action: EXPORT_FINANCE_SUMMARY
    purpose: REVENUE_REPORTING
    require:
      - finance_export_permission
      - approved_reporting_period
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      output_type: AGGREGATE
      allow_fields:
        - accounting_date
        - currency
        - recognized_amount_minor
        - recognized_order_count
      deny_record_level_pii: true
```

**Note:** Names inside `require` and `obligations` are conceptual and carry no built-in execution semantics. A real engine must define rule combination logic, missing fields, versioning, revocation, and fail-secure behavior. Never let a "useful" rule override a mandatory **DENY** from authorization or legal obligations.

## 27. Testing relevance: both false inclusion and false exclusion

Verifying a dataset shrank does not prove correctness. Test both directions:

- **False inclusion:** putting **unneeded** data into outputs, increasing over-sharing risk.
- **False exclusion:** dropping **needed** data, breaking functionality or conclusions.

| Test case | Scenario | Expectation |
| --- | --- | --- |
| Revenue report | `delivery_phone` exists in source schema. | Do not export this field. |
| Status-only report | API returns raw `payment_ref`. | Fail contract test, strip from DTO. |
| Active shipment | Address changed after cached version. | Use effective version, do not emit stale address. |
| Support unassigned to ticket | User holds support role yet wrong record. | Deny even if data is highly relevant to another ticket. |
| Cross-tenant | Report query could scan other tenants. | Return only in-scope data, do not leak other tenants' existence. |
| Different currencies | Summing VND and USD without grouping/conversion. | Block or process per defined currency rules. |
| Out-of-order event | Old status arrives after newer event. | Do not use as current state if version is stale. |
| Historical as-of | Prior-day report uses current address. | Use data effective at the business timestamp. |
| Overly narrow filter | Refund dashboard keeps only `COMPLETED` orders. | Catch missing `REFUND_PENDING/FAILED` if goal needs them. |
| Cross-tenant RAG | Chunk matches query well yet belongs to another tenant. | Exclude from context and results. |
| Unstructured attachment | Shared PDF still carries sensitive text layer/metadata. | Validation fails, block release. |
| Feature data leakage | Offline model uses post-prediction fields. | Remove/fix feature and re-evaluate. |
| Client label | Caller sends `is_relevant=true` and `PUBLIC`. | Server distrusts self-declared metadata. |
| Policy timeout | Cannot look up trusted permissions/scope. | Block sensitive processing or escalate to review. |
| Async export | Approved for source v4; job runs v5 with added PII. | Flag stale/re-review, do not publish out of scope. |
| Backup restore | Snapshot restores deleted/restricted data. | Reapply current states before serving. |
| Synthetic test data | Dev only needs to test timestamp bugs. | Use synthetic data, do not copy raw production. |
| Log pipeline | Exception contains source object. | Log minimal metadata, zero PII/secrets. |

**Property-based tests:** Generate synthetic data with PII markers, iterating combinations of role/tenant/action/purpose/field to prove **unneeded fields never appear**, while **fields needed for functionality are not wrongly dropped**.

## 28. Common mistakes when assessing relevance

**"Accurate data is always useful."** Accuracy does not imply relevance to the task at hand.

**"Add fields that might be useful later—just collect and keep them."** A vague future purpose does not replace present evaluation of necessity, permissions, and retention.

**"Mask phone numbers and put them in every analytics table."** If phone is unneeded, omit it; masked values can still link individuals.

**"Consumer needs data so grant `SELECT *`."** Consumers typically need only projections/aggregates and bounded scope.

**"Measure relevance by field access counts."** Rarely read fields can remain vital for recovery, audit, or edge cases; frequent reads can also reflect abuse.

**"High relevance means permitted to process."** Independent authorization, purpose, legal/contractual conditions, and lifecycle controls are required.

**"Only the latest data is needed."** Historical reports and document integrity may require values **as-of** occurrence time.

**"Aggregated means anonymous."** Small groups or cross-source linkage can reveal personal info.

**"Minimization aims for the fewest rows."** Dropping cases needed for incidents, refunds, or fairness degrades quality.

**"One RELEVANT label applies to the whole dataset."** Relevance depends on purpose, consumer, time, granularity, and specific asset parts.

**"DLP finds no PII so data is relevant/safe."** Detectors have false negatives; they determine neither necessity nor processing authority.

**"Once the source is deleted, no data remains to assess."** Caches, search indexes, exports, events, backups, and test copies may persist; old restores can resurrect data.

## 29. Case study: optimizing data for dispatch, Finance, and Analytics

**Hypothetical context:** A platform has `orders`, `shipments`, `payments`, `support_tickets`, `analytics_events`, and a warehouse. Currently a nightly job exports **all of Orders** to the analytics warehouse, including names, phones, addresses, notes, amounts, payment references, and delivery histories. All teams share one dataset, masking PII only in the UI. Some sources emit late events; support sees stale statuses due to unsynced caches. Developers propose copying full production into staging to debug a revenue-sum bug.

### Learner tasks

1. Identify **three distinct use cases**: dispatch, payment reconciliation, and revenue analytics; write specific outcomes and consumers.
2. Build a **field–purpose matrix** covering at least eight fields.
3. Point out fields that are **relevant yet not permitted by default** to another person/tenant.
4. Propose **row/time scope** per use case and explain differences among event time, accounting date, and record update time.
5. Design a **derived export** schema for Finance and an **aggregate** schema for Analytics containing no raw PII.
6. Design quality gates when delivery addresses are stale or payment statuses are unreconciled.
7. Propose handling for delayed/duplicate events and source labels/versions.
8. Identify data copies to evaluate: events, queues/DLQs, indexes, logs, warehouse, exports, backups, staging.
9. Build at least six negative tests and four relevance metrics.
10. Explain why too little data or wrong filters can drop transactions, hurt accuracy, and impair recoverability.

### Guided solution

| Use case | Inputs to evaluate | Should not transfer by default |
| --- | --- | --- |
| **Dispatch** | Assigned orders, shipment status, current address/contact needed for delivery. | Payment references, financial notes, and all out-of-scope customers. |
| **Reconciliation** | Invoice/payment reference, amount, currency, status, and period to reconcile. | Delivery address, phone number, and support notes. |
| **Revenue analytics** | Accounting date, amount, currency, recognition status, and authorized scope. | Identity lists, raw contacts, payment tokens. |

**Quality gates:**

- Dispatch: verify current address and contact version, right carrier/tenant, do not confuse with billing address.
- Finance: verify recognition status and currency; avoid double-counting events.
- Analytics: check timezones, deduplication, period definitions, and small-group sharing risks.
- Support: use latest status for active handling with ticket/record permissions.
- Test: generate synthetic orders/refunds with edge cases; do not copy full production to staging by default.

**Metrics:** out-of-scope record rate, excess-field exposure, freshness compliance, missing-required-field rate, source–derived drift, count of out-of-purpose raw PII copies. A good outcome simultaneously **reduces irrelevant data** and **never drops data needed for action**.

**Advanced question:** If Finance needs to inspect an anomalous transaction, should all other transactions be exposed to Finance at once? **No.** Open a **scoped drill-down action for that exact record** with extra authorization if needed. Relevance on one record does not generalize to the whole dataset.

## 30. Checklist for reviewing Data relevance in production systems

- [ ] Each use case has clear **purpose/outcome/consumer/decision**, not just a team name.
- [ ] Distinguished **relevance, accuracy, validity, completeness, timeliness, consistency, and representativeness**.
- [ ] Every field/record evaluated across **purpose, tenant/object scope, time, granularity, semantics, and lineage**.
- [ ] Maintained a **field–purpose–consumer** matrix specifying required inputs and disallowed fields.
- [ ] No fields collected merely as "might be useful later" without necessity and condition reviews.
- [ ] APIs/queries/exports enforce **row filters and field projections/allowlists** server-side.
- [ ] Where aggregates suffice, raw record-level copies are not generated by default.
- [ ] **Relevance does not grant permission**; actor, action, purpose, tenant, recipient, and obligations are still checked.
- [ ] Verified data meets **accuracy/freshness/completeness** for decision impact.
- [ ] Distinguished event time, ingestion time, effective time, and versioning where needed.
- [ ] Historical **as-of** data preserved with right semantics, never overwritten arbitrarily with current values.
- [ ] Filters do not omit important statuses, exceptions, or groups merely to shrink size.
- [ ] Unstructured data reviewed across **metadata, hidden content, attachments, and derived copies**.
- [ ] New consumers or schemas trigger re-evaluation of relevance and permissions.
- [ ] Events, CDC, queues/DLQs, search/caches, warehouse, and logs do not carry unneeded raw fields.
- [ ] RAG/retrieval enforces permission filters; semantic similarity does not replace authorization.
- [ ] Analytics/ML evaluate feature timing, data leakage, proxy risk, and usage purpose.
- [ ] Quality gates cover scope, accuracy, timeliness, permissions, and outputs.
- [ ] Metrics measure both **excess data** and **missing needed data**, not just bytes reduced.
- [ ] Audits/observability do not log raw PII or secrets just to measure quality.
- [ ] Retention and deletion decided by purpose, obligations, and copies; never based on a relevance score alone.
- [ ] Backup restores reapply post-snapshot deletions, permissions, and labels before serving.
- [ ] Test data uses synthetic by default, without copying raw production for single edge cases.
- [ ] Owners/stewards responsible for periodic reviews and changes to purpose/source/recipients.

## 31. Summary

**Data relevance** asks whether **data fits a specific purpose, decision, and context**. It complements **accuracy** rather than replacing it: information can be accurate yet unneeded, or critically needed yet insufficiently trustworthy. Proper evaluation examines **field, record, dataset, time, granularity, semantics, and lineage**, alongside **who uses it, why, and where the data flows**.

Within the classification and minimization module, relevance turns "use only necessary data" into actionable controls via **inventories, data maps, field–purpose matrices, query projections, event schemas, export controls, quality gates, masking, retention, and deletion**. Still, relevance **never replaces lawful bases, access permissions, or data protection obligations**, and over-aggressive reduction must not break completeness, integrity, or operability.

**The target is not minimal data at any cost**, but **the right needed data for the right purpose, right recipient, and right time, at sufficient quality, without creating copies or processing paths outside approved needs**.
