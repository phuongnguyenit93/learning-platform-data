# Minimization at Design Time

**Design-time data minimization** means determining upfront **which data genuinely needs to be collected, processed, shared, and retained**, at what granularity, for what purpose, and for how long, then translating those decisions into product requirements, API contracts, data designs, and acceptance criteria. Instead of waiting until a system accumulates excessive data and cleaning up afterward, the engineering team proactively bounds data right from the design stage.

This lesson belongs to the **Minimization Concepts** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Within data protection, minimization decisions must go hand-in-hand with inventory, sensitivity classification and labeling, purpose and sharing limits, masking, retention, deletion, and protective design for logs, backups, and test environments.

## 1. Why Start Before Writing Code?

A field introduced in a form quickly spreads to many places: APIs, databases, caches, queue events, logs, analytics warehouses, backups, and test data. Once integrated across multiple components, removing that field can require migrations, partner contract updates, dashboard fixes, and historical copy cleanup.

Minimizing at design time helps:

- **Prevent excess data from entering the system:** functional specs explicitly state which fields are needed and why.
- **Reduce exposure:** fewer copies and fewer sensitive attributes make it harder for an incident to compromise massive amounts of data.
- **Lower cost of change:** avoids long-term dependencies on fields never proven necessary.
- **Establish audit evidence:** owners can explain the purpose, processing locations, retention, and deletion path for each data type.
- **Improve operability:** cleaner API contracts, less sensitive data in logs, and easier use of synthetic test data.

Minimization does not mean stripping out data needed to run transactions, secure the system, or meet valid obligations. Sound decisions achieve the defined purpose with **the least data that still preserves quality, security, and applicable obligations**.

## 2. Five Decisions Required in Every Design

For each field or dataset, the development team must answer five questions before implementation:

| Decision | Question to Answer | Example |
| --- | --- | --- |
| **Purpose** | Which specific feature or obligation needs the data? | Estimate shipping fee by zone. |
| **Necessity** | Without this field, which step cannot execute? | Zone code is needed, not the recipient's street number yet. |
| **Granularity** | Can a derived value, bucket, flag, or aggregate be used? | Use `shipping_zone` instead of exact GPS coordinates. |
| **Processing scope** | Which components, internal users, and third parties truly must receive it? | Quoting service receives zone and parcel info; carrier receives address at delivery. |
| **Lifecycle** | When should use stop, or data be deleted, reduced, or kept for valid obligations? | Temporary quote expires; order data has separate post-delivery rules. |

If a clear purpose or necessity evidence cannot be stated for a field, **do not include that field in the default collection contract**. Future needs must go through a fresh evaluation; "save for analytics/AI" is not a concrete enough purpose.

### Minimization Is a Property of the Entire Flow

A piece of data may be needed at one point yet unnecessary at another. For example:

1. **Before ordering:** estimating shipping fees may only need destination zone and parcel details.
2. **At order confirmation:** delivery may need a detailed address and recipient details suited to the shipping method.
3. **During tracking:** the UI may only need order status and order ID.
4. **In analytics:** regional delivery count reports can use daily aggregates without names or phone numbers.
5. **When purpose ends:** fields no longer needed must enter policy-driven deletion or reduction workflows.

Thus, "needing data" must always be tied to **a processing step and a point in time**; never infer that every component may store or view that data.

## 3. Step-by-Step Design Process

### Step 1 — Lock Purpose and Business Outcomes

Convert vague requirements into verifiable goals.

| Vague Requirement | Purpose Specific Enough to Assess |
| --- | --- |
| "Improve shopping experience" | "Display estimated shipping fee before the buyer confirms the order." |
| "Collect events for analytics" | "Count daily quote views by day and region." |
| "Store info in case support needs it" | "Look up shipment status when a customer provides an order ID within the support window." |
| "Keep logs for security" | "Detect abnormal quote API call bursts within a defined monitoring window." |

Each purpose needs a **business owner**, **outputs**, **acceptance criteria**, and **usage limits**. If operational, anti-fraud, or separate retention obligations exist, document them as distinct purposes to evaluate their data and lifespans accurately.

### Step 2 — List Candidate Data, Then Challenge Every Field

Product teams often list every potentially useful field. Design teams must ask the inverse question: *If we drop this field, what actually breaks?* Distinguish between **mandatory data**, **optional data voluntarily supplied by users**, and **data lacking collection justification**.

Matrix template for design reviews:

| Proposed Field | Source | Purpose and Consumer | Decision | Rationale |
| --- | --- | --- | --- | --- |
| `shipping_zone` | Buyer selection | Quoting service | Keep | Zone level suffices to calculate estimated rate per pricing table. |
| `package_weight_band` | Cart/system | Quoting service | Keep if needed | Use weight band only if rate card is tiered by bands. |
| `full_address` | Buyer | Quoting service | Exclude from this step | Exact street address unneeded for zone quotes; ask at shipping step. |
| `customer_phone` | Buyer | Quoting service | Exclude | Not part of quoting algorithm. |
| `gps_latitude/longitude` | Device | Quoting service | Avoid collecting | Precise location unneeded when zone suffices. |
| `session_id` | Application | Experience tracking | Review separately | Add only with approved purpose; prefer non-identifying stats where requirements allow. |

The matrix must be updated when pricing rules change. For example, if exact quoting requires route-based location, addresses or coordinates may need processing at the appropriate step; at that point, restrict precision, access locations, and retention rather than keeping raw data by default.

### Step 3 — Compare Lower-Data Design Alternatives

Consider at least one alternative before deciding to store detailed data:

| Design Pattern | When Appropriate | Caveats |
| --- | --- | --- |
| **Store derived outcome only** | Only need to know "eligible" or "ineligible." | Must define how outcomes are evidenced and required assurance level. |
| **Rounding/bucketing values** | Reporting by day, region, age bracket, weight band. | Overly small buckets can still reveal personal details. |
| **Aggregate before storing** | Only counts, rates, or trends are needed. | Control re-identification across multiple buckets/timeframes. |
| **Local or transient processing** | No need to send or store raw data on servers. | Must protect device, temporary memory, and error payloads. |
| **Tokens/reference codes** | Recipient only needs a transaction ID to look up via a controlled service. | Tokens can still link to individuals; govern permissions and lifecycle. |
| **Just-in-time prompting** | Detailed address needed only at checkout, or extra details when filing a support ticket. | Avoid asking early just to boost "already available" coverage. |
| **Dummy/synthetic data** | Development, demos, functional testing. | Partially masked real data can still be re-identified. |

Choosing the most "advanced" technique is not required. If removing a field keeps functionality accurate, that is usually the strongest minimization.

### Step 4 — Map the Data Path Before Building Integrations

Design docs must pinpoint all **ingestion**, **transformation**, **storage**, **export**, and **deletion** points, including commonly forgotten branches: logs, traces, dead-letter queues, caches, search indexes, reports, backups, partner copies, and test environments.

```mermaid
flowchart LR
    U["Buyer"] --> A["Fee estimate API: zone + parcel info"]
    A --> C["Quoting service"]
    C --> R["Estimated fee"]
    R --> U
    A --> L["Minimal log: request ID, outcome, latency"]
    U --> P["Order confirmation: address when genuinely needed"]
    P --> O["Order service"]
    O --> S["Shipping partner: fields needed for delivery"]
    O --> D["Order store with retention"]
    O --> E["Status event by order ID"]
    E --> G["Aggregated reports"]
```

For each arrow, ask: "Does the recipient need *the whole record* or only a few attributes?" If only order ID and status are needed, events should not carry addresses and phone numbers. If troubleshooting is needed, logs should not copy entire request bodies for convenience.

### Step 5 — Lock Decisions into Technical Contracts

A minimal design only works when data contracts and implementations reflect it. Apply these principles:

- **API requests:** explicitly declare allowed properties; do not "accept everything" clients send. Servers validate and enforce strategies rejecting out-of-contract fields.
- **API responses:** return only data needed for the screen/task; do not return whole records and rely on the frontend to hide fields.
- **Events/queues:** create per-recipient, purpose-tailored payloads; avoid broadcasting raw internal entities to all subscribers.
- **Databases:** add columns only with rationale and an owner; avoid catch-all tables storing "spare" attributes.
- **Analytics/AI:** design specific features/metrics; prefer aggregated or reduced representations, and perform separate assessments before feeding PII into prompts, training data, or vector stores.
- **Telemetry:** never log credentials, request bodies, or sensitive data by default; use error codes, request IDs, and suitable metrics.

For controls, combine schema validation, access restrictions, payload checks, and sensitive-data log scanners. However, **masking, encryption, or authorization does not substitute for a valid collection rationale**.

### Step 6 — Design Lifecycle Rules Before Data Is Created

Every data category needs rules for:

1. **Start event:** when does the data first appear?
2. **Purpose and duration:** when does it end, who approves it, and on what basis?
3. **Expiration action:** delete, reduce, aggregate, or keep a minimal subset due to defined obligations/exceptions?
4. **Deletion scope:** how are primary tables, caches, indexes, analytics copies, partners, exports, logs, and backups handled?
5. **Verifiability:** execution trails, failure alerts, and post-backup-restore procedures.

Specific timeframes must reflect business processes, operational needs, legal obligations, and approved policies. Never impose a single TTL across all data.

### Step 7 — Turn Design into Acceptance Criteria

Criteria to check in feature reviews and pull requests: forms ask only for needed fields; APIs reject out-of-contract fields where chosen by policy; events and responses carry no excess data; logs leak no PII/secrets; deletion jobs are designed with assigned owners; test data does not depend on full production clones.

## 4. Implementation Example: Pre-Checkout Shipping Fee Quote

### 4.1. State Assumptions Clearly

Assume the system only calculates **estimated fees by zone** and **weight band**. This purpose does not require street numbers or GPS. Exact fees and shipping conditions can be recalculated at order confirmation if business rules differ.

**Design prone to excess data:**

```json
{
  "customer_id": "u_1024",
  "full_name": "Nguyen Van A",
  "phone_number": "0900000000",
  "full_address": "12 Example Street, District X",
  "gps": { "latitude": 10.7, "longitude": 106.6 },
  "email": "buyer@example.org",
  "cart": [
    { "sku": "A100", "quantity": 2, "weight_grams": 500 }
  ]
}
```

This quoting service only uses zone and weight, yet the request already carries personal details at unnecessary granularity. Beyond the server, this payload can surface in traces, debug logs, or error histories.

**Design matching the stated purpose:**

```http
POST /shipping/estimates
Content-Type: application/json

{
  "shipping_zone": "ZONE_03",
  "weight_band": "UP_TO_1KG"
}
```

```json
{
  "estimated_fee": 25000,
  "currency": "VND",
  "estimate_expires_at": "2026-12-01T03:00:00Z"
}
```

The example above illustrates structure only; zones and weight bands must reflect actual pricing logic. Temporary quotes do not need to store customer IDs if the business flow does not require linking them to accounts.

### 4.2. Lock the Schema Against Accidental Excess Data

JSON Schema example for the quote request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["shipping_zone", "weight_band"],
  "properties": {
    "shipping_zone": {
      "type": "string",
      "pattern": "^ZONE_[0-9]{2}$"
    },
    "weight_band": {
      "type": "string",
      "enum": ["UP_TO_1KG", "UP_TO_5KG", "OVER_5KG"]
    }
  }
}
```

When the server enforces the schema with `additionalProperties: false`, requests containing `phone_number`, `full_address`, or other out-of-contract fields are rejected. Writing schemas in documentation without runtime validation is insufficient. The example is illustrative; `pattern` and `enum` constraints must match the approved pricing model.

Where the API requires abuse protection, apply rate limiting using tokens or necessary technical signals. Separate the protection purpose from the quoting purpose, bound storage locations and lifespans of these signals, and never feed identities or IPs of every request into the permanent quote store.

### 4.3. Introduce Detailed Data at the Right Step

Address and contact info may be needed when the buyer chooses home delivery. At **order creation**, request individual fields according to the delivery method and carrier requirements; for instance, pickup lockers may require different data than home delivery.

Instead of sharing the whole buyer entity:

```json
{
  "shipment_ref": "ship_71b2",
  "recipient_name": "Nguyen Van A",
  "delivery_address": "12 Example Street, District X"
}
```

This is an **illustrative payload**, not a universal field set for all carriers. If a phone number is needed for successful delivery, add it for that purpose and evaluate sharing scope. If the partner only needs a pickup-point code and tracking ID, data can be reduced further. Before sending, ensure access policies, transport security, and appropriate data processing agreements are in place.

### 4.4. Design Events and Logs for Recipient Needs

Quote-volume statistics need daily counts by zone. If per-individual analysis is unnecessary, events need only counting attributes:

```json
{
  "event": "shipping_estimate_requested",
  "day": "2026-11-30",
  "shipping_zone": "ZONE_03",
  "count": 1
}
```

Analytics can aggregate and discard detailed events per policy. If a regional bucket has few users or can be combined with other data to identify individuals, perform further assessment before publishing reports. Operational API logs can record `request_id`, `status_code`, `latency_ms`, and error codes without capturing full requests.

### 4.5. Minimal Retention Design Table

| Data Type | Purpose Only | Handling When Need Ends |
| --- | --- | --- |
| Quote request | Instant fee calculation | Do not persist raw payload if unneeded; temporary result auto-expires. |
| Rate-limiting signals | Protect API from abuse | Keep only within needed monitoring window, with TTL and access control. |
| Technical logs | Error diagnostics / monitoring | Do not record sensitive values; retain per operational policy. |
| Order creation address | Delivery and related tasks | Re-evaluate after obligations complete; delete/reduce per policy. |
| Statistical events | Daily/regional counts | Aggregate then process detailed records per defined timeline. |
| Backups | System recovery | Rotation cycles, access permissions, and post-restore deleted-data handling. |

Specific retention durations cannot be taken from this example, as they depend on applicable obligations, policies, and system operations. What is mandatory at design time is **explicitly defining who decides the milestones and enforcement mechanisms**, rather than leaving them blank until production.

## 5. Architectural Choices That Commonly Create Excess Data

| Easy-to-Implement Choice | Risk | Minimal Design Alternative |
| --- | --- | --- |
| Sharing a single `User` DTO across all APIs/events. | Exposes fields unused by recipients. | Use-case-specific DTOs, response projections, and minimal event schemas. |
| Logging full requests/responses during debugging. | Logs retain PII, tokens, or secrets. | Log needed metadata, redact by default; controlled debugging when approved. |
| Collecting birth date then computing age later. | Retains birth date when only age threshold is needed. | Verify and use a boolean result flag when meeting required assurance. |
| Every report reads raw transaction data. | Broad copies and hard-to-manage permissions. | Build aggregates/metrics tailored to reporting questions. |
| Cloning production DB to staging. | Expands sensitive data exposure. | Dummy data, synthetic data, or processed samples with separate controls. |
| Keeping every event "for possible AI." | Data accumulates without clear purpose. | Define problem and minimal feature set first; re-evaluate on new purposes. |
| Taking backups without defining lifecycles. | Data persists long after primary deletion. | Define backup cycles, restrict access, handle deleted data on restore. |

### Classification and Labeling as Design Inputs

Labels such as *public*, *internal*, *confidential*, or *sensitive personal data*—depending on the organization's classification scheme—help identify exposure impact and needed controls. However:

- **Low-sensitivity** data can still be **excessive** for a purpose.
- **Highly sensitive** data may still be **necessary** for a specific business flow, requiring tighter protection and limits.
- **Masked or hashed** data is not automatically anonymous; linkability/re-identification must be assessed in context.

Therefore, data matrices should record **both sensitivity labels and collection rationale**, never treating labels as the sole condition for accepting a field.

## 6. Handling Exceptions at Design Time

**Need data for fraud detection or incident investigation.** Define anomalous events, minimal detection signals, authorized groups, and retention periods. Generate transient signals and store deeper details only when defined investigation conditions occur. Retaining data for security or obligations requires distinct justification, controls, and time limits.

**Product plans future features.** Do not collect upfront just because it might be used later. When concrete requirements arrive, update purposes, collection UIs, notices/legal bases, and assess the new data.

**One field serves multiple purposes.** Map each purpose, recipient, and retention rule. When one purpose ends, check whether valid grounds remain for another. Avoid using "we already have the data" to automatically expand usage rights.

**Must retain data due to applicable obligations.** Specify exact data types required, basis, duration, and usage restrictions. Do not extrapolate an obligation to keep one record into keeping every copy or unrelated field.

**Deleting a record may affect aggregated data.** Design metric-update strategies, define anonymization/aggregation thresholds, and map relationships between source data and outputs. Only call data "anonymous" after re-identification risks have been properly reviewed.

**Backups do not support per-field deletion.** Set retention, access restrictions, and post-restore replay procedures for updates/deletions; never allow expired data to re-enter normal processing flows after a restore.

## 7. Artifacts to Produce at Design Time

Not every small change needs lengthy documents, yet decisions must be traceable. A concise package for a feature handling personal data can include:

| Design Output | Minimum Content | Audience |
| --- | --- | --- |
| **Purpose table** | Goal, outputs, owner, completion conditions. | Product, business, security. |
| **Data inventory / data dictionary** | Each field, source, classification, purpose, consumers. | Backend, data, architecture. |
| **Necessity matrix** | Keep/drop/transform/optional; rationale for lower-data alternatives. | API/schema reviewers. |
| **Data flow diagram** | Recipients, stores, third parties, logs, backups, test environments. | Security, privacy, operations. |
| **Data contracts** | Request/response/event schemas and validation. | Backend, frontend, partners. |
| **Lifecycle table** | End-of-need triggers, retention, deletion actions, owner, exceptions. | Data owner, SRE, compliance. |
| **Verification criteria** | Allowed fields, log redaction, deadlines, and deletion paths. | QA, release approvers. |

A concise decision record:

```yaml
feature: shipping-estimate
purpose: "Display estimated shipping fee by zone and weight band"
owner: "shipping-product-team"
data:
  - field: shipping_zone
    classification: "internal"
    necessity: "To apply zone-based pricing table"
    decision: "collect"
  - field: weight_band
    classification: "internal"
    necessity: "To apply weight tier"
    decision: "derive"
  - field: full_address
    classification: "personal"
    necessity: "Not needed at quoting step"
    decision: "exclude"
runtime:
  log_request_body: false
  reject_unknown_fields: true
retention:
  raw_estimate_request: "not_persisted"
  operational_logs: "per approved policy"
review_trigger: "When pricing logic changes or new data recipients are added"
```

This is a design documentation example, not an executable config. Classification labels, policies, and owners must be replaced with real values. This matrix should be reviewed alongside schema changes so documentation and implementation do not drift.

## 8. Stress-Testing Designs with Counterexamples

Before starting implementation, ask probing questions that expose excess data:

1. **What happens if a client sends a phone number to the quoting API?** The server must handle it per contract; in this example, rejecting undeclared attributes.
2. **If debug mode is enabled on HTTP 500 errors, do addresses or tokens appear in logs?** Observability configs must restrict logged info beforehand.
3. **If a new field is added to an order event, do all subscribers automatically receive it?** Per-recipient event schemas must prevent unintended sprawl.
4. **Can production be cloned to test to reproduce a bug?** Test design must prefer dummy data and controlled procedures for genuinely needed exceptions.
5. **What if a user deleted their address, then an old backup is restored?** Restore procedures must re-apply deletion states properly before letting the system serve traffic.
6. **What if analytics wants exact customer locations when reporting only by region?** Verify whether aggregated numbers already meet the goal; raw data access requires separate justification.

### Acceptance Checklist

- [ ] Every dataset's purpose is concretely described with an assigned owner.
- [ ] Every field is evaluated for **necessity**, **granularity**, and **collection timing**.
- [ ] Outcome flags, reference IDs, buckets, aggregates, or transient processing have been considered as replacements for raw data.
- [ ] APIs/events/responses carry only needed fields, with contract enforcement.
- [ ] Sharing flows and copies (logs, traces, caches, queues, backups, exports, tests) are documented.
- [ ] Classification labels and access rights match processing locations.
- [ ] Retention, deletion/reduction rules, and exceptions are defined before writing data.
- [ ] Criteria are verifiable at review and deployment, including future purpose changes.

## 9. Practical Design Exercise

**Context:** An app wants to display daily usage counts of the "Track Order" feature to see whether it is being adopted. The team proposes sending events containing `user_id`, `full_name`, `phone`, `order_id`, `timestamp_ms`, `device_id`, and `current_location` to the analytics warehouse.

**Requirements:** (a) Write a concrete purpose; (b) identify fields that can be dropped; (c) propose a minimal payload; (d) pinpoint systems that might inadvertently store excess data; (e) specify retention decisions needed for review.

**Reference solution:**

- Purpose: "Count daily feature opens" if only visit counts matter, without needing to identify specific users.
- `full_name`, `phone`, `user_id`, `order_id`, `device_id`, and `current_location` can be dropped. Millisecond precision is unnecessary if only aggregating by day.
- The event payload could be `{"event": "order_tracking_opened", "day": "2026-11-30", "count": 1}`, summed by day. If the true goal is **unique users**, that is a different problem requiring separate evaluation of identifying/uniqueness data.
- Audit analytics SDKs, queues, telemetry, log collectors, caches, data warehouses, dashboards, and CSV exports.
- Design retention limits for detailed events, aggregation conditions, raw-record deletion rules, and retention periods for aggregated results per approved analytics needs.

**Self-check point:** If a system has few users, a single date or combination with other data can still reveal an individual's behavior. Using "aggregation" only lowers risk when small-group sizes and linkability are evaluated.

Design-time minimization is a decision **verifiable via flow diagrams, schemas, retention rules, and acceptance criteria**. When every field has a clear reason to exist, time of appearance, and endpoint, applications are easier to operate and protect data more effectively from the ground up.
