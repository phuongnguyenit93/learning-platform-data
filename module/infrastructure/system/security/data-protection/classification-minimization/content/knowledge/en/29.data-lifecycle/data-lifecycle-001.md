# Create data

## Learning Objectives

After this lesson, learners will be able to:

- Explain **Create data** as the stage where a new record, attribute, event, file, or derived datum originates in the **data lifecycle**, rather than merely an `HTTP POST` or `INSERT` operation.
- Distinguish **creating data**, **collecting data**, **ingesting from external sources**, **copying**, **transforming/deriving**, **updating**, and **restoring**; understand why every action capable of creating a new asset must be controlled.
- Determine before creation: **processing purpose, minimum data, authorized subject, provenance, classification label, retention start time, storage location, recipients, copies, and accountable owner**.
- Design forms/APIs/events/data pipelines following **data minimization, privacy by design, and least privilege**, avoiding storing entire requests, full entities, unnecessary metadata, and unapproved user information.
- Build a **data contract** at creation time: field allowlist, schema/version, validation, provenance, subject/tenant reference, purpose reference, classification label, and lifecycle policy reference.
- Handle **user-supplied, system-generated, telemetry/measurement, inferred/AI, partner-ingested, copied, and synthetic test data** according to different trust levels and usage limits.
- Design **authentication, authorization, idempotency, concurrency, validation, encryption, and audit** boundaries before data is written into the system.
- Link new data with **retention, correction, deletion, backup, logs, queues, cache, export, and third parties**, avoiding letting a copy arise outside lifecycle governance.
- Read **Mermaid, YAML, JSON, Java/Spring Boot, SQL, and transactional outbox** examples; build a test matrix, risk register, case study, and reviewable implementation checklist.

## 1. What is Create data in the data lifecycle?

**Create data** is the point at which a system or human **brings a new unit of data into existence** or causes a new value to become an asset that can be stored, accessed, processed, cross-referenced, or shared.

Examples:

- A customer enters a phone number and address to create an order.
- A service generates a `shipment_ref` and waybill status.
- The system creates a `payment_attempt` from a payment action.
- A device generates a telemetry event or access log.
- A pipeline computes `delivery_delay_score` from shipping history.
- BI creates a daily aggregate table, or creates a raw export.
- A job copies production data to staging.
- An AI model produces an evaluation or risk label from input data.
- An API generates a token/pseudonym or a token-to-identity mapping.

These activities do not have the same business meaning, but all of them can result in **new data that requires classification, access limits, purpose, and lifecycle governance**.

In module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, the goal is not to "create as much data as possible" but to **create the right data that is genuinely needed, in the right place, for the right purpose, with sufficient governance evidence from the very beginning**.

> **Core Principle:** Every field collected or generated creates future possibilities for use, copying, exposure, and retention. The most effective protection is **not creating or collecting unnecessary data right at initialization time**.

### 1.1. A new record does not mean new personal data

An `order` record may contain:

- System-generated `order_ref`;
- Customer-provided `recipient_phone`;
- `shipping_address` from an existing account;
- `status` from a workflow;
- System-created `created_at`;
- `risk_score` inferred by the system afterward.

They may be stored together in one row, yet each field has a **different source, creation time, purpose, identifiability, reliability, and required retention duration**.

A random `order_ref` value can become an **indirect identifier** if it can be joined with a name or address. Do not automatically treat data as "non-sensitive" just because it is an ID rather than a phone number.

### 1.2. Data creation is the starting point, not a license to keep forever

When an object is created, policy must know:

1. Who is permitted to create or command creation?
2. Which purpose does the unit of data serve?
3. What are the source and reliability of each field?
4. How is the data classified?
5. Which roles or services are allowed to read/write after creation?
6. Which copies, events, caches, logs, and backups are generated?
7. Does retention start from **creation time, completion time, or another trigger**?
8. When the purpose ends, under what exceptions must the data be corrected, reduced, archived, deleted, or retained?

`created_at` must not be treated as the retention trigger for **all assets** if actual policy calculates from delivery completion date, case closure date, or another business milestone.

## 2. Distinguishing create, collect, ingest, transform, copy, and update

| Activity | What happens | Data unit to evaluate | Key risk |
|---|---|---|---|
| **Create** | Brings a new object/information into existence | Entity, event, metadata, inference | Creating surplus data or outside purpose |
| **Collect** | Receives information from a subject/source | Form input, sensor, user response | Collecting too much or lacking transparency |
| **Ingest** | Brings existing data into the system | Partner batch, import, CDC, log | Blindly trusting source data and wrong purpose |
| **Transform/derive** | Computes new data from existing data | Score, aggregate, embedding, token | Expanding purpose, creating sensitive attributes |
| **Copy/replicate** | Creates another representation/copy elsewhere | Cache, queue, export, backup | Multiple copies with differing retention/permissions |
| **Update/correct** | Modifies an existing attribute | New version, change history | Keeping unnecessary oldValue or losing provenance |
| **Restore/replay** | Recreates state from backup/event | Database, index, snapshots | Resurrecting deleted/revoked data |
| **Delete** | Processes reduction/removal of data by scope | Source and copies | Missing downstream targets |

**One action can belong to multiple categories simultaneously.** Importing a file from a partner is ingest relative to the source, while creating new records in the target system. An export is a copy, while simultaneously creating a new file asset with its own recipient, label, retention, and owner.

### 2.1. "New data" and "new copy" both require metadata

Copying a customer table to analytics without adding any new values still creates **new access, sharing, and retention risks**. Do not skip governance steps just because engineering says "this is not inserting a business record".

### 2.2. Derived data can be more sensitive than inputs

An individual set of click events may not record a name, but a model inferring interests, behaviors, or personal attributes from multiple sources can produce **information with greater impact** on the subject.

Do not automatically inherit a `PUBLIC` or `INTERNAL` label from an input without evaluating **linkability, inference purpose, accuracy, and impact**.

### 2.3. Aggregates are not automatically anonymous data

A regional/quarterly report may be safer than raw events, but very small groups, detailed filters, or combining multiple tables can allow reverse inference about individuals. Review is needed before downgrading a label or moving into a broad-sharing zone.

## 3. Map of the Create data stage in the data lifecycle

A reference lifecycle:

```mermaid
flowchart LR
    N[Need and purpose] --> D[Design minimal data contract]
    D --> C[Create / Collect / Derive / Ingest]
    C --> V[Validate + Classify + Authorize]
    V --> S[(Store / Versioned state)]
    S --> U[Use / Process]
    U --> H[Share minimal projection]
    U --> A[Archive / Retention review]
    H --> A
    A --> X[Delete / Anonymize when eligible]
    X --> Z[Verify source + copies]
    S --> B[(Cache / Log / Event / Backup)]
    B --> A
```

The diagram illustrates **governance relationships**, not that every record must pass through all states. Some events only exist briefly in a queue; some outputs do not need to be stored; some data may need to be retained under verified obligations/exceptions.

### 3.1. Two decisions required before create

**Necessity decision:** Is it genuinely necessary to collect or generate this field to fulfill the defined purpose?

**Authority decision:** Who or which system has authority to create that value within the asset/tenant/workflow, and what processing basis is appropriate for the context?

If a field is not needed, **removing it from the contract** is better than collecting it and hoping to mask/delete later. If permissions or purpose are unclear, "store temporarily first" should not be used as the default for sensitive data.

### 3.2. Do not create a "shadow lifecycle"

An event stored in a DLQ, a temp file in a notebook, or a ticket attachment may not appear in the source DB list, yet must still have an owner, permissions, and retention limit.

Create data design should build a **data map for all proactively created copies**, not only for tables with `created_at`.

## 4. Data creation sources and trust boundaries

| Source | Examples | Trust level / controls to review |
|---|---|---|
| **End user** | Delivery form, order note | Untrusted input; validate and restrict fields |
| **Privileged staff** | Creating support case, labeling record | Authenticate role/case/tenant and audit |
| **Internal service** | Generating order ref, status, metadata | Workload identity and event integrity |
| **Partner/vendor** | Carrier status, reconciliation sheet | Provenance, contract, data accuracy, sharing purpose |
| **Sensor/telemetry** | Device/IP/timestamp/behavior | Collect strictly for purpose, reduce granularity and duration |
| **ML/AI model** | Predicted risk, classification, embedding | Inference label, confidence, version, impact |
| **Event replay/CDC** | Rebuilding read model or index | Do not create duplicates/resurrect deleted data |
| **Backup/restore** | Restoring data, config, keys | Restore reconciliation, current policy version |
| **Data scientist/BI** | Aggregate, report, notebook dataset | Dataset derivation, raw copy rights, and output sensitivity |
| **CI/test/development** | Synthetic fixtures, seed data | Isolate from prod, do not re-identify from samples |

### 4.1. Do not trust system data just because the backend generated it

Timestamps can be wrong if clocks skew. A job running with a broad service account can create records in the wrong tenant. An AI prediction can be inaccurate or biased. A data integration can send duplicates.

Provenance and validation also apply to **system-generated/derived data**, not only information entered via forms.

### 4.2. Data provenance needs to be sufficient for investigation without creating a new dossier

Useful information can include:

- Source system/asset reference.
- Authenticated actor or workload reference.
- Event/request/correlation reference.
- Creation time and event time when they differ.
- Data contract/schema version.
- Purpose/policy/label reference.
- Source record/version when justified.
- Transform/model version for derived outputs.

**Do not store the entire request, original file, or list of personal data sources in provenance by default.** When detailed tracing is needed, use a scoped evidence store or mapping with separate permissions and retention.

## 5. Purpose-first: defining why data needs to be created

Before adding a field or logging a behavior, write a specific **purpose statement**.

### 5.1. Good purpose statement

Example:

> Collect and process **recipient contact information, delivery address, and necessary shipping instructions** to create and fulfill the placed shipment, share only with the assigned delivery carrier, bounded by status and an authorized retention policy.

This statement provides a basis for review:

- Which fields are actually needed to deliver the order?
- Are date of birth, shopping preferences, or detailed payment information needed?
- When is the carrier allowed to receive it?
- Which purposes are distinct: marketing, support, analytics, fraud?
- After delivery completes, what needs to be kept for complaints/reconciliation and for how long under the applicable schedule?

### 5.2. Overbroad purposes break minimization

| Vague purpose | Problem | More appropriate phrasing |
|---|---|---|
| "Improve service" | Does not bound fields/recipients | "Calculate weekly on-time delivery rate at aggregate level" |
| "Operate the system" | Easily justifies indefinite raw logs | "Investigate request errors by event code and correlation ID within scope" |
| "Analyze data" | Does not state what is analyzed or who uses it | "Aggregate revenue by period and business unit" |
| "Serve partners" | Unclear which partner receives which fields | "Send address/phone to the assigned carrier" |
| "Store for later use" | Undefined purpose | Do not create/store without a valid purpose |

Do not make blanket legal conclusions about **legal basis/consent** for all systems. Specific processing conditions may differ by activity, subject, jurisdiction, and organizational role. If processing basis needs determination, it must go through an authorized person/department; **do not assign "consent=true" by default**.

### 5.3. New purpose requires review before reuse

A `recipient_phone` field created for delivery is not automatically permitted to build a marketing list. A click event collected for debugging is not automatically a source for customer profiling.

Steps to verify:

1. Whether the new purpose is permitted to apply.
2. Whether individual-level fields are needed or can be aggregated/coarsened.
3. Who the new permissions and recipients are.
4. Whether retention/holds and related rights change.
5. Whether metadata, data map, audit, policy, and tests are updated.

## 6. Data minimization right inside data creation design

### 6.1. Field necessity matrix

Example with a **create shipment** form:

| Proposed field | Source | Purpose | Sample decision | Rationale |
|---|---|---|---|---|
| `shipment_ref` | Server-generated | Track shipment | Create | Random ID, does not self-contain PII |
| `recipient_name` | Order placer/authorized address | Handover to right person | Collect when needed | Used only within delivery scope |
| `recipient_phone` | Order placer | Delivery contact | Collect when needed | Do not send to raw analytics |
| `delivery_address` | Order placer | Deliver to right location | Collect when needed | Restrict fields and exports |
| `delivery_note` | Order placer | Necessary instructions | Optional, with warning | Free text easily contains unintended PII |
| `customer_birth_date` | User profile | Not needed for ordinary delivery | **Do not collect** | No necessity for the purpose |
| `marketing_interest` | Data warehouse | Not needed for delivery | **Do not collect** | Different purpose |
| `card_full_number` | Payment source | Not needed to create shipment | **Do not collect/store here** | Avoid expanding payment data zone |
| `carrier_ref` | Workflow/assignment | Delivery execution | Create on server | Do not trust caller self-declared assignment |
| `created_at` | Server clock | Lifecycle, audit | Create | Requires appropriate precision |
| `last_client_ip` | HTTP transport | Not essential for every shipment | Evaluate separately | May be personal data/metadata |
| `processing_purpose_ref` | Policy server | Governance | Attach trusted reference | Do not rely on client raw string |
| `retention_policy_ref` | Policy registry | Lifecycle | Attach reference | Do not hardcode deleting everything after one point |

This is a **sample assessment**, not a claim that every workflow always needs a phone number or must store the recipient's name. If the carrier can receive a delivery code or an intermediary communication channel instead, consider reducing data further.

### 6.2. Four minimization checks

**Adequacy:** Is the data sufficient to fulfill the purpose?

**Relevance:** Is the field directly relevant or specifically justified?

**Necessity:** Can a less data-intensive option still meet the goal?

**Retention bound:** Is there an end-of-use milestone and a copy-handling schedule?

For example, "collect date of birth to verify the right recipient" may not be needed if delivery uses a one-time confirmation code. Do not use legacy habit as proof of necessity.

### 6.3. Avoid data generated outside the field list

Even if the DTO only has 4 fields, the system can still generate more:

- Raw HTTP body in logging middleware.
- Request headers, cookies, Authorization token, IP, User-Agent.
- ORM snapshots and oldValue/newValue.
- Analytics events containing the entire form.
- Query parameters in APM traces.
- Error messages with user input.
- Cache keys containing email or phone number.
- Raw JSON audit records.
- Kafka `OrderCreated` event sending the full entity.
- Backups/snapshots of temporary uploads.

Minimization must be checked **across the entire data flow**, not only the primary schema.

## 7. Data classification at creation time

### 7.1. Labels are operationally valuable metadata

Creating a new record requires determining appropriate data categories and classification, for example an illustrative taxonomy:

| Label | Description under hypothetical policy | Controls to consider |
|---|---|---|
| `PUBLIC` | Permitted to be public per process | Still validate no secrets due to mislabeling |
| `INTERNAL` | Used within the organization | Do not auto-export externally |
| `CONFIDENTIAL` | Needs person/group restrictions | Field/row permissions, encryption, minimal logs |
| `RESTRICTED` | High impact level per taxonomy | Stricter purpose/recipient/key access and auditing |
| `UNCLASSIFIED` | No classification evidence yet | Do not default to PUBLIC |
| `DERIVED_REVIEW_REQUIRED` | Unreviewed inference or join output | Restrict use/sharing until verified |

Do not treat this as a universal standard for every company. A data category and sensitivity level must be determined by **authoritative policy**, not column names alone.

### 7.2. Sources of classification

- **Schema-based:** column `recipient_phone` usually belongs to contact information.
- **Source-based:** data from a mapping vault or payment domain has special requirements.
- **Content/context:** free text can contain sensitive info unpredictable from the field name.
- **Derived-based:** scores, aggregates, or inferred attributes require separate evaluation.
- **Manual label:** specialist/data owner applies reviewed labels; do not allow arbitrary downgrading.

Labels on a **client request** are untrusted data; the application may accept `requested_label` but must resolve **effective_label** from policy, source/owner, and content inspection if needed.

### 7.3. Labeling at field/object/asset level

If a `Shipment` object includes both public status and a contact number, metadata may be needed at multiple levels:

- Asset: `orders.shipping_details`.
- Field: `recipient_phone`, `delivery_address` belong to contact category.
- Record: tenant/recipient assignment and lifecycle scope.
- Export object: labeled according to **fields/records actually exported**.
- Data product: a reviewed aggregate may carry a different label than raw.

Do not automatically assign the same label to all derived copies as the input, nor automatically downgrade labels upon copy/transform.

### 7.4. Label provenance and version

Store a verified `classification_ref` or `policy_version` when needed, so you know **which version the creation-time decision was based on**. When taxonomy or data fields change, evaluate migration and downstream copies.

Do not turn labels into an "immutable source of truth"; authorized subjects may update classification when context or outputs change.

## 8. Designing the data contract before opening an endpoint

### 8.1. What questions does a data contract answer?

- Which asset, subject, and tenant?
- Which required/optional fields?
- What are the field sources and trust levels?
- What are the allowed types, formats, lengths, ranges, and enums?
- Which data is client-provided, and which data is **mandatory server-generated**?
- Actor, purpose, recipient, retention, and classification from which registry?
- When validation fails, is any temporary data/log created?
- How are idempotency, retries, and conflicts handled?
- What events/analytics/caches/backups are emitted?
- Which key/reference do data subject/correction/deletion workflows rely on?
- How are contract versioning and backward compatibility managed?

### 8.2. Controlled sample JSON contract

```json
{
  "contract_ref": "create-shipment-v2",
  "asset_ref": "orders.shipping_details",
  "operation": "CREATE",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "allowed_input_fields": [
    "recipient_name",
    "recipient_phone",
    "delivery_address",
    "delivery_note"
  ],
  "server_owned_fields": [
    "shipment_ref",
    "tenant_ref",
    "carrier_assignment_ref",
    "created_at",
    "classification_ref",
    "retention_policy_ref"
  ],
  "restricted_categories": [
    "contact",
    "delivery_address"
  ],
  "data_copy_policy": {
    "emit_raw_entity_in_event": false,
    "log_raw_request_body": false,
    "analytics_projection_ref": "shipment-operational-metrics-v1"
  },
  "policy_version": 2
}
```

This is an **illustrative specification**, not a self-enforcing API contract. Fields/durations must be confirmed against actual business, system, and applicable obligations.

### 8.3. Reject unknown fields instead of over-collecting

If the API receives:

```json
{
  "recipient_name": "Simulated Recipient",
  "recipient_phone": "0000000000",
  "delivery_address": "Test Address",
  "customer_birth_date": "1990-01-01",
  "marketing_score": 87
}
```

There should be a policy **not to accept or store fields outside the allowlist**. If the backend serializes the entire JSON input into a `metadata` column "for future compatibility", minimization fails.

For API compatibility, a versioned schema strategy and appropriate error messages may be needed; do not silently accept and persist unknown fields.

### 8.4. Optional does not mean always allowed to collect

An optional `delivery_note` field can still collect secondary addresses, another person's phone number, or sensitive notes. Required controls:

- UI guidance not to enter info outside the purpose.
- Length limits.
- Validation/sanitization and risk-based abuse checks.
- Retention/field projection not forwarding the entire note to BI.
- Consider omitting the note field if the workflow does not need it.

### 8.5. Privacy-preserving defaults

- Do not pre-select opt-ins for unnecessary activities.
- Do not prefill data from another purpose if inappropriate.
- Do not send full-form analytics events.
- Do not keep unnecessary drafts past timeout.
- Do not put sensitive data in URLs.
- Do not enable verbose logging in production.
- Do not create duplicate profiles when an existing object fits the purpose.

## 9. Trust boundaries and Create data permissions

### 9.1. Authentication is not enough

An authenticated user can still attempt to create:

- A shipment in another tenant.
- A record assigned to another customer.
- A payment attempt with wrong access rights.
- A record with status `DELIVERED` even though only the backend workflow may change it.
- An object labeled `PUBLIC` to bypass controls.
- Retention `FOREVER` or `legal_hold=true` self-declared by the client.

The server needs **object/tenant/business authorization** on the create action and control over **server-owned fields**.

### 9.2. Distinguishing requester and effective actor

An API may be called by a user, while a worker creates data on their behalf. A background job may create records due to a scheduler. A partner webhook may create events from an external source.

Appropriate metadata may include:

| Attribute | Meaning | Warning |
|---|---|---|
| `authenticated_principal_ref` | Identity authenticated at boundary | Do not take from user-declared header |
| `initiating_actor_ref` | Person/system triggering the flow | Needs verifiable source/provenance |
| `service_identity_ref` | Workload executing data write | Do not use shared superuser for all flows |
| `effective_tenant_ref` | Server-verified tenant | Do not trust body `tenant_id` |
| `approved_purpose_ref` | Actual business purpose | Do not take raw purpose claim |
| `policy_version` | Which policy the decision relied on | Version can change between requests |
| `request_ref` | Correlation containing no PII | No need to store raw token |
| `creation_source_ref` | Which UI/webhook/batch/job | Distinguish trusted and untrusted |

### 9.3. Fail-closed on risky actions

If permission to create a sensitive object cannot be verified, **do not create it**; do not use "write first, authorize later" as a default. For workflows with special availability requirements, data may be placed in a **pending/review zone that cannot be disseminated** per policy; do not treat pending data as permitted for sharing.

### 9.4. Do not turn input into permissions

Strings like `carrier_ref=CarrierA`, `is_admin=true`, `approved=true`, `classification=PUBLIC`, or `retention_days=999999` in a request can be recorded as a request, but must not be treated as governance truth.

## 10. Validation, normalization, and data quality at creation

### 10.1. Distinguish four types of validation

1. **Syntax:** data type, format, length, encoding, enum, nullability.
2. **Semantic:** is the contact number valid for the workflow? Does the address have required fields?
3. **Authorization:** does the user have permission to create a record in this tenant/subject/case?
4. **Policy:** are data category/purpose/retention/recipient appropriate?

A `@NotBlank` annotation does not prove the data belongs to the right person or has a basis for collection.

### 10.2. Normalize sufficiently while preserving meaning

Normalizing whitespace, area codes, or date formats must avoid losing meaning; if the original value must be kept for correction/audit, define the reason and retention rather than storing both `raw_value` and `normalized_value` for every field by default.

### 10.3. Accuracy and provenance

User data can be wrong or change. There should be:

- An `UNVERIFIED` state when not yet verified.
- A way to correct/update by an authorized subject.
- A reference to a trusted source or declaration.
- Minimal change history per need/obligation.
- A process to sync corrections to appropriate recipients/copies.

Do not assume a value written by the server is absolutely accurate.

### 10.4. Free text and file uploads

Free text/files can contain PII, malware, secrets, and out-of-purpose content. Controls:

- Size, file type, MIME/content validation, and appropriate scanning.
- Do not place raw files in a public directory before permission checks.
- Do not log file names/paths containing PII unnecessarily.
- Quarantine with owner, restricted access, and retention.
- Do not use client-supplied filenames as storage paths.
- Do not assume scanning a file eliminates all risks.

### 10.5. Do not log raw validation errors

A message like `Invalid phone: +84xxxx...` sent to logs/APM or responses can disclose the invalid data itself. Use **field identifier, error code, and correlation ref**, providing appropriate UI feedback to the user without having backend telemetry copy the entire input.

## 11. Idempotency and concurrency: do not create copies on retry

### 11.1. A create request can be sent multiple times

Mobile apps can retry after timeouts; vendor webhooks can deliver at-least-once; consumers can reprocess events; users double-click submit.

If each attempt creates a new order without control, this causes:

- Duplicate data.
- Duplicate exports and emails/notifications.
- Incorrect BI figures.
- Multiple contact copies with hard-to-sync retention.
- Difficulty deciding which copy is the source of truth.

### 11.2. Idempotency keys should not be personal data

An idempotency key can be an opaque random token scoped to `tenant + operation + caller` or a verified business reference. Do not use a phone number as an idempotency key because it can leak PII in caches/logs and fails to distinguish legitimate separate operations.

### 11.3. Idempotent result model

- The first request is authenticated and creates the entity.
- The same key/same semantic request within a valid scope returns an equivalent result, **without creating a new copy**.
- The same key with a **different payload** must be handled as a conflict, not silently returning the old record as valid data.
- Expired key TTL must follow policy, not be kept indefinitely.
- Atomic uniqueness/transactions to prevent races when two requests arrive concurrently.
- Do not store the raw request as a fingerprint unnecessarily; use a well-designed scoped digest, avoiding easily guessable data.

### 11.4. Do not confuse an idempotent API with system-wide exactly-once

A database transaction may commit while the event publisher has not yet sent, or the outbox resends. API-level idempotency **does not guarantee** exactly-once event processing across all services; consumer dedup, event IDs, outbox/transactions, and reconciliation are needed.

## 12. Create data architecture diagram across multiple trust boundaries

```mermaid
flowchart TD
    U[User / Partner / Trusted Job] --> G[Auth Gateway]
    G --> A[API boundary + DTO allowlist]
    A --> P[Purpose / tenant / action authorization]
    P --> V[Validation + data quality]
    V --> C[Classification + policy resolution]
    C --> T[Transactional create service]
    T --> D[(Primary DB)]
    T --> O[(Outbox metadata event)]
    O --> Q[Message transport]
    Q --> S[Authorized consumers]
    S --> L[(Approved derived store)]
    T --> M[Minimized create audit]
    D --> B[(Backup / DR)]
    S --> E[Approved external recipient]
    K[Registry: purpose, retention, label, field contract] --> P
    K --> C
    D --> R[Retention / deletion lifecycle]
    L --> R
    M --> R
    B --> R
```

### 12.1. Control points

| Location | What must be enforced | Easily overlooked |
|---|---|---|
| Gateway | Authentication, request limits, transport security | Gateway logging raw body/URL |
| API DTO | Field allowlist/format | ORM entity binding full request |
| Authorization | Tenant, object/subject, purpose, role | Trusting user-supplied tenant/approval |
| Validation | Syntax, semantic, integrity | Logging raw rejected input |
| Classification | Category/label from trusted policy | Client downgrading label to PUBLIC |
| Create service | Business invariants, idempotency | Duplicate records after retry |
| Database | Constraints, encryption, row scoping | Raw temp tables or triggers creating copies |
| Outbox | Minimal event, delivery coordination | Full entity in event |
| Consumer | Recipient purpose, schema, retention | Creating raw copies in search/analytics |
| Audit | Actor, asset, action, decision/outcome | Full payload and key material |
| Backup/DR | Restore/retention reconciliation | Resurrecting deleted records |
| Data lifecycle | Trigger, hold, deletion scope | TTL only at source, ignoring copies |

### 12.2. An object can have multiple "birth" dates

Distinguish:

- `occurred_at`: when the business event actually happened per source.
- `received_at`: when the system received the information.
- `created_at`: when the entity was written in this system.
- `ingested_at`: when the data pipeline received a copy.
- `derived_at`: when a new output was computed.
- `effective_at`: when permissions/policies take effect, if needed.

Do not overwrite all of them with `now()` and use them to decide retention without understanding their semantics.

## 13. Spring Boot: designing a Create API with minimization

The following Java examples are **architectural illustrations**, not complete production applications. They must be integrated with real Spring Security, policy registry, validation, transactions, outbox, database, audit, and error handling.

### 13.1. Input DTO contains only allowed fields

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateShipmentRequest(
    @NotBlank @Size(max = 120) String recipientName,
    @NotBlank @Size(max = 40) String recipientPhone,
    @NotBlank @Size(max = 500) String deliveryAddress,
    @Size(max = 300) String deliveryNote
) {}
```

**Do not allow clients to send** `tenantId`, `shipmentId`, `createdAt`, `classification`, `retentionUntil`, `approvedPurpose`, or `isAdmin` as trusted fields. These values must be attached by the **resolver/policy server** when needed.

### 13.2. Controller authenticates, does not accept full entity

```java
// Spring Boot pseudocode; principal and services are hypothetical abstractions.
@RestController
@RequestMapping("/api/shipments")
final class ShipmentController {
    private final ShipmentCreationService creation;

    ShipmentController(ShipmentCreationService creation) {
        this.creation = creation;
    }

    @PostMapping
    ResponseEntity<CreateShipmentResponse> create(
            @Valid @RequestBody CreateShipmentRequest request,
            Authentication authentication,
            @RequestHeader(value = "Idempotency-Key",
                           required = false) String idempotencyKey) {
        // Do not log request or authentication credentials.
        AuthenticatedActor actor = trustedActorResolver(authentication);
        CreateShipmentResponse result =
            creation.create(actor, request, idempotencyKey);
        return ResponseEntity.status(201).body(result);
    }

    private AuthenticatedActor trustedActorResolver(
            Authentication authentication) {
        // Illustration: extract identity from real Spring Security,
        // not from client body/self-declared headers.
        throw new UnsupportedOperationException("Provide trusted resolver");
    }
}
```

The example intentionally uses a stub so it **does not create the impression of directly deployable code**. It does not yet handle returning appropriate `200/201` on idempotent replay, duplicate keys, error mapping, consent/notice, rate limits, tracing, or transactions. Those parts must be designed per the real system.

### 13.3. Service creates data per trusted policy

```java
// Pseudocode: collaborators must be injected in a real application.
@Transactional
public CreateShipmentResponse create(
        AuthenticatedActor actor,
        CreateShipmentRequest input,
        String idempotencyKey) {

    VerifiedCreationContext ctx =
        policyResolver.requireCreatePermission(
            actor,
            "orders.shipping_details",
            "P-SHIPMENT-FULFILLMENT"
        );

    validationService.requireMinimalShippingFields(input, ctx);

    IdempotencyDecision replay =
        idempotencyService.checkOrReserve(
            ctx.tenantRef(), actor.actorRef(),
            "CREATE_SHIPMENT", idempotencyKey, input
        );

    if (replay.isCompleted()) {
        return replay.previousSafeResponse();
    }

    ShipmentRecord shipment = new ShipmentRecord(
        randomShipmentRef(),
        ctx.tenantRef(),
        input.recipientName(),
        input.recipientPhone(),
        input.deliveryAddress(),
        input.deliveryNote(),
        ctx.effectiveClassificationRef(),
        ctx.retentionPolicyRef(),
        clock.instant()
    );

    repository.insert(shipment);  // enforce DB constraints.
    outbox.insert(CreateShipmentEvent.minimal(
        shipment.shipmentRef(), ctx.tenantRef(),
        ctx.policyVersion(), clock.instant()
    ));
    auditRecorder.recordCreateMetadata(
        actor.actorRef(), shipment.shipmentRef(),
        "orders.shipping_details", ctx.policyVersion(),
        "SUCCESS"
    );

    return new CreateShipmentResponse(shipment.shipmentRef(), "CREATED");
}
```

The code above is **not complete enough to run**, lacking definitions of collaborators and business classes. A real implementation must ensure:

- Records are encrypted/protected per policy before or during persistence.
- `idempotencyService` uses proper transactions/unique constraints and **does not store raw input payloads** beyond necessity.
- `clock.instant()` is used consistently; retention triggers may differ from creation time.
- `auditRecorder` does not create unguaranteed side effects when a transaction rolls back.
- `outbox.insert` is in the same transaction as the entity when choosing transactional outbox.
- Do not emit a `SUCCESS` event if the transaction may roll back; event/audit semantics must be clearly defined.
- Identity/tenant are not taken from `input` or spoofed headers.
- Objects/references are generated with appropriate randomness, without encoding phone/email.
- Do not return the full `ShipmentRecord` containing contact info when the response only needs the shipment code.

### 13.4. Mass assignment warning

Dangerous design:

```java
// Do not use: client can control disallowed fields.
Shipment entity = mapper.convertValue(requestBody, Shipment.class);
repository.save(entity);
```

If the entity has `tenantId`, `approvalState`, `isAdmin`, or `retentionUntil`, raw binding can let users alter server-owned fields. Use **explicit allowlist mapping** and check invariants in service/domain/database.

### 13.5. Error handling must minimize data

- Validation errors send appropriate field identifiers and error codes.
- Do not return stack traces/SQL/secrets.
- Do not log request bodies, phone numbers, or full DTOs for debugging.
- For duplicate/create conflicts, do not disclose the existence of another tenant's record.
- Error states must reflect **whether commit succeeded**, avoiding client retries creating duplicates.

## 14. SQL: schema and persistence at creation time

### 14.1. Illustrative DDL

```sql
-- Illustrative PostgreSQL-like SQL, not a production migration.
CREATE TABLE shipment_record (
    shipment_ref          VARCHAR(64) PRIMARY KEY,
    tenant_ref            VARCHAR(64) NOT NULL,
    recipient_name_ct     BYTEA NOT NULL,
    recipient_phone_ct    BYTEA NOT NULL,
    delivery_address_ct   BYTEA NOT NULL,
    delivery_note_ct      BYTEA,
    classification_ref    VARCHAR(64) NOT NULL,
    retention_policy_ref  VARCHAR(128) NOT NULL,
    data_contract_version INTEGER NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    lifecycle_state       VARCHAR(32) NOT NULL,
    row_version           BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_shipment_tenant_created
  ON shipment_record (tenant_ref, created_at);

-- Depending on policy, ciphertext may require
-- wrapped DEK / key ref / IV / tag / AAD format in a separate table.
```

The schema uses `*_ct` for ciphertext **purely symbolically**. If encrypted fields are chosen, the storage format must record nonce/IV, authentication tag, wrapped DEK, key ID, algorithm/AAD version, and have permission/rotation/backup policies. Do not treat `BYTEA` alone as encryption.

### 14.2. Do not create unbounded metadata columns

An `extra_data JSONB` column may make sense for data with a specific contract, but easily becomes a dumping ground for every field the client sends. If used, it should have **schema/allowlist/version, size limits, data classification, and retention**; simply labeling it "flexible" is not enough.

### 14.3. Database constraints and race conditions

Databases need uniqueness/foreign key/check constraints by business key, tenant scope, and reference validity. Do not validate only on the frontend. For concurrent creates, use appropriate transaction isolation, locking, or unique indexes to prevent duplicates and invalid relationships.

### 14.4. Data lifecycle metadata should not be decided by the client

`created_at`, `lifecycle_state`, `retention_policy_ref`, and `classification_ref` should be attached from **server policy/clock/workflow**. A client sending `retention_policy_ref=NEVER_DELETE` has no authority to alter retention policy.

### 14.5. Do not blindly index every sensitive field

Indexes on plaintext contact fields increase data copies and access paths; indexes or search tokens can leak patterns. Evaluate **whether searching by phone/email is truly needed**, then choose a reviewed, permission-restricted, scoped technique.

## 15. Transactional outbox and creating data via events

### 15.1. Why care about outbox?

When an API writes an order to the DB and then publishes `ShipmentCreated` via a broker, there are two steps:

1. Commit entity.
2. Publish event.

If the DB commit succeeds but publishing fails, consumers do not know about the new order. If published before commit, consumers may process data that does not exist or gets rolled back.

**Transactional outbox** is a design that writes **business state and the message to emit in the same local transaction**, and a publisher reads the outbox to send. It does not by itself guarantee end-to-end exactly-once, nor replace consumer idempotency.

### 15.2. Events should be minimal data contracts

Avoid:

```json
{
  "event_type": "ShipmentCreated",
  "full_customer": {
    "name": "Full customer record",
    "phone": "0000000000",
    "address": "Test address",
    "history": ["all previous orders"]
  },
  "auth_header": "NOT_A_REAL_SECRET"
}
```

Replace with a reference event:

```json
{
  "event_id": "EVT-TEST-0042",
  "event_type": "ShipmentCreated",
  "event_version": 2,
  "shipment_ref": "SHIP-TEST-007",
  "tenant_ref": "TENANT-TEST-A",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "classification_ref": "CONFIDENTIAL",
  "source_service_ref": "shipping-api",
  "source_contract_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z"
}
```

All IDs are **synthetic**. Event metadata can still be linkable to individuals, requiring IAM, encryption, topic retention, replay, and DLQ governance. If a consumer needs contact info, it must call an **authorized service** or use a minimal payload approved per architectural need, rather than automatically receiving full record rights.

### 15.3. Sample outbox table SQL

```sql
CREATE TABLE application_outbox (
    event_id         VARCHAR(128) PRIMARY KEY,
    aggregate_ref    VARCHAR(128) NOT NULL,
    aggregate_type   VARCHAR(64) NOT NULL,
    event_type       VARCHAR(64) NOT NULL,
    schema_version   INTEGER NOT NULL,
    payload_metadata JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL,
    published_at     TIMESTAMPTZ
);
```

`payload_metadata` needs an **allowlist**, containing no raw entity/contact data. Publishers and consumers need delivery acknowledgements, retry/idempotency, versioning, DLQ handling, access control, and lifecycle cleanup.

### 15.4. Do not let every consumer replicate data on its own

A new event may be subscribed to by Analytics, Email, Search, Support, and Vendor Adapter. Each consumer needs:

- Approved purpose and scope.
- Minimal field/row projection.
- Separately governed storage/retention.
- Authorization when accessing the source.
- Correction/deletion propagation mechanisms.
- Audit and ownership.
- Do not treat event metadata as permission to read source data.

If a consumer only needs to count shipments, it does not need raw addresses.

### 15.5. Replay must account for retention/deletion state

An old event in a topic/archive can restore deleted data in a read model. During replay, reconcile **deletion state, consent/permission changes if relevant, policy version, and retention eligibility**; avoid recreating copies no longer permitted to be kept.

## 16. Creating derived data, inferences, and AI outputs

### 16.1. Derived data is also data creation

A system does not only create data when a user fills a form. It can also **generate new values from existing data**:

- Calculating delivery duration from `picked_up_at` and `delivered_at`.
- Creating a `delivery_delay_risk` prediction from shipping history.
- Creating customer segments from purchasing behavior.
- Generating vector embeddings for search.
- Creating call transcripts/summarizations.
- Generating images or text from prompts containing business information.
- Creating statistical profiles or synthetic data.

**Derived copies are not automatically permitted for use simply because the inputs were permitted for collection.** New purpose, data category, linkability, source, accuracy, recipients, and lifecycle must be evaluated.

### 16.2. Inferred data can impact individuals

A `risk_score` from a model can influence support, prioritization, screening, or service decisions. Consider:

- Which inputs does the model use, and are all of them necessary?
- Is the output a sensitive attribute or capable of inferring personal characteristics?
- Is someone accountable for reviewing/explaining when the output is used?
- Is the source inaccurate, outdated, biased, or out of scope?
- Is there a way to correct/challenge/recompute when source info is wrong?
- Does the output have its own retention and access policy?

Do not treat a prediction as "verified fact". Store `model_version`, `derived_at`, `confidence_band` when purposeful, along with verifiability via authorized evidence, rather than storing full raw inputs/prompts indefinitely.

### 16.3. Model prompts and responses are new data flows

If an application sends ticket contents or customer records to an AI provider to generate summaries, there are at least three issues:

1. **Input sharing:** has data left the application boundary, and is the recipient/processor approved?
2. **Output creation:** the new summary may re-contain names, addresses, or unapproved info.
3. **Observability/copies:** are prompts, responses, errors, traces, evaluation datasets, and caches recorded elsewhere?

**Minimize inputs**, avoid putting unnecessary personal fields in prompts; control output schemas, labels, permissions, retention, and copies. Do not treat "LLM summarized" as "anonymized" if the summary can still identify individuals.

### 16.4. Embeddings also require governance

Vector embeddings can retain features of source text, aid search, and carry inference risks depending on the model/application. Do not default to treating embeddings as public data or unrecoverable information.

A new vector store needs:

- Its own asset/owner/purpose.
- Source document refs and deletion propagation.
- Access control by tenant/subject, not only vector similarity.
- Retention/backup/index lifecycle.
- Testing cross-tenant retrieval and results containing sensitive data.

### 16.5. Aggregates may only be downgraded in label after assessment

A `successful_deliveries_by_week` KPI may be suitable for broader sharing than record-level data if identifiability has been reduced. However, **small groups, rarity, and filter dimensions** can allow reverse inference. Store both the assessment and **data contract version** rather than assuming every aggregate is anonymous.

## 17. Creating records from partners, webhooks, and batch imports

### 17.1. Define source boundaries

Data from carriers, payment processors, or vendors can arrive via webhooks/APIs/files. Check:

- Sender identity/authentication and transport channel.
- Message integrity/nonce/timestamp/replay policy per protocol.
- Partner's contract/version.
- Field allowlist and truly required data categories.
- Tenant/recipient assignment.
- Event ID and duplicate/retry behavior.
- Source event time vs receive time.
- Validity, correlation, error handling, and quarantine.
- Retention/owner and downstream copies.

Do not take `partner_id` inside an unauthenticated payload as proof that the event belongs to Carrier A.

### 17.2. Imports do not necessarily need to be stored in full

For example, a carrier sends:

```json
{
  "shipment_ref": "SHIP-TEST-007",
  "carrier_ref": "CARRIER-TEST-A",
  "status": "DELIVERED",
  "event_time": "2026-11-30T08:00:00Z",
  "driver_name": "Fake Name",
  "driver_phone": "0000000000",
  "full_trip_history": ["not_required_here"]
}
```

If the purpose is only to update delivery status, only **shipment ref, status, event time, and provenance** may be needed; do not store the driver's phone number or full trip history in the Order DB just because the webhook provides them.

### 17.3. Reject or quarantine must have a lifecycle

Data with invalid schemas/missing permissions should not be stored as `rejected_payload_raw` indefinitely. It may be necessary to store **error code, sender, event ref, and minimal metadata**; if raw data must be quarantined for investigation, it needs a restricted-access zone, specific purpose, retention limit, and deletion process.

### 17.4. Import history and copies

Batch imports can create staging tables, temp files, error reports, logs, and backups. List each location, owner, TTL, and how cleanup is verified. Do not claim an import copy is deleted simply because the staging table was dropped.

### 17.5. Avoid overwriting corrected data

A late event can overwrite a newer status or resurrect a value the customer corrected. Version/event ordering logic and source priority are needed, not just `UPSERT latest arrival wins`. For data with correction rights, design how corrections propagate downstream.

## 18. Auditing newly created data without creating PII copies

### 18.1. Goals of creation audit

Auditing Create data aims to answer:

- Who or which workload created the data object?
- Which purpose and authorization applied?
- Which asset/data category and scope were involved?
- Which data contract/policy version was used?
- Did creation succeed, get rejected, partially succeed, or fail?
- Which downstream events or copies were generated?
- Does the data have a defined lifecycle and owner?

An audit event **does not need to contain the full values of the new data**.

### 18.2. Sample JSON audit metadata

```json
{
  "event_id": "AUD-TEST-0107",
  "event_type": "DATA_CREATED",
  "occurred_at": "2026-11-30T08:00:00Z",
  "actor_ref": "svc-order-api",
  "initiating_actor_ref": "USER-TEST-01",
  "asset_ref": "orders.shipping_details",
  "object_ref": "SHIP-TEST-007",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "classification_ref": "CONFIDENTIAL",
  "contract_version": 2,
  "policy_version": 5,
  "authorization_decision": "PERMIT",
  "execution_outcome": "SUCCESS",
  "request_ref": "REQ-TEST-028"
}
```

The IDs in the example **are not real data**. `object_ref` and `actor_ref` can still be linkable to individuals, so the audit store needs its own classification/IAM/retention.

### 18.3. Do not write raw payloads into application logs

Bad example:

```java
// Do not use for sensitive data.
log.info("Created shipment from request {}", request);
log.debug("Shipment entity after save {}", shipment);
```

Better direction:

```java
log.info(
    "event=shipment_create_completed requestRef={} " +
    "outcome={} contractVersion={}",
    safeRequestRef, "SUCCESS", 2
);
```

Do not use `safeRequestRef` if the actual value is set to a phone number/email; references must be purpose-designed opaque IDs.

### 18.4. Error traces and analytics SDKs

A validation error can put raw user input inside an exception; an auto-capture analytics SDK can send form values, IPs, URLs, session identifiers, keystrokes, or DOM text. Check:

- HTTP access logs and query strings.
- Application/ORM SQL bind logging.
- APM/tracing attributes and baggage.
- Frontend analytics, session replay, crash reporting.
- Error reports and support tickets.
- Audit event schemas and DLQs.
- Monitoring metrics labels.

The **goal** is metadata for debugging and investigation, not raw contact copies.

### 18.5. Audit outcome must match transaction state

If a `CREATE` rolls back, do not record `SUCCESS` as if the record exists; if a transaction commits but the response fails, do not record two creations when the client retries. Align semantics across **attempt, authorization, commit, and publication**, with correlation and idempotency.

## 19. Data minimization of logs, metrics, and tracing

### 19.1. Classify telemetry as soon as it is created

```text
business record created
   |
   +-- application event metadata
   +-- API request log
   +-- trace span / APM attributes
   +-- metrics labels
   +-- security audit
   +-- error / retry / DLQ
```

Each branch has the potential to become a **data asset**. An application with a retention policy for Orders does not automatically apply that policy to Datadog-like APM, log files, SIEM, or metrics stores.

### 19.2. Metrics are not a place for subject IDs

Avoid:

```text
shipment_created_total{phone="0000000000",customer_id="CUST-007"} 1
```

Use reviewed low-cardinality dimensions:

```text
shipment_created_total{service="shipping",result="success"} 1
```

Caution is still needed when groups are very small or dimensions can create sensitive linkages.

### 19.3. Logging by default

- Do not log raw HTTP bodies.
- Do not log Authorization/cookies/API keys.
- Do not log entire DTOs/entities.
- Do not put phone numbers or addresses into exception strings.
- Do not create debug dump files containing production records.
- Do not use PII in paths/URLs/metric labels.
- Protect log readers and exports.
- Have retention and deletion/holds per policy, including archives and backups.

### 19.4. Data needed for audit does not mean raw history

When a record is created and later modified, audit can keep **object reference, changed field identifiers, actor, timestamp, policy, and source version** instead of storing every before/after value in plaintext. If there is an obligation to store specific historical values, separate an evidence vault and apply appropriate permissions.

## 20. Retention from creation time: designing clear triggers

### 20.1. Choose triggers matching the purpose

Common milestones can include:

- Object creation date.
- Transaction or shipment completion date.
- Support case closure date.
- Contract or relationship expiration date.
- End of a reporting period.
- Correction/verification event.
- A milestone determined by an assessed obligation.

Do not apply a fixed duration to all data; legal and business conditions may vary by organization, processing location, and data type.

### 20.2. Sample lifecycle metadata fields

```yaml
asset_ref: orders.shipping_details
creation_contract_ref: create-shipment-v2
classification_ref: CONFIDENTIAL
purpose_ref: P-SHIPMENT-FULFILLMENT
retention_policy_ref: approved-shipping-retention
retention_trigger: shipment_lifecycle_completed
lifecycle_state: ACTIVE
eligible_disposal_action: assess_by_policy
hold_required: false_if_no_authorized_hold
copies_registry_ref: shipping-data-map-v2
policy_version: 5
```

This is **illustrative metadata**, not a legally binding decision. `hold_required` must not be trusted if sent by a client flag; holds must be verified from an authorized workflow.

### 20.3. Created-at is only one audit milestone

If `created_at` is day 1, but delivery finishes on day 7, the retention trigger may be day 7 per approved purpose. Do not hardcode SQL `DELETE WHERE created_at < now() - interval '30 days'` when the actual schedule does not calculate from create.

### 20.4. Data with multiple purposes

An order may need to retain **reconciliation transaction codes** while the delivery address is no longer needed in raw form. If the entire record is one JSON blob encrypted with a single shared key, selective deletion becomes harder. Separating field/asset lifecycles **when designing the create schema** is usually cheaper than migrating later.

### 20.5. Do not treat retention=forever as default

An `archive raw for later analytics` job needs justification, data minimization, classification, access, retention trigger, and review. "Might be useful in the future" is insufficient to keep all raw data by default.

## 21. Copies generated immediately after Create data

### 21.1. Copy graph

A transaction creating a `Shipment` can lead to:

```mermaid
flowchart TD
    A[CreateShipment transaction] --> B[(Primary DB)]
    A --> C[(Outbox)]
    C --> D[Message Broker]
    D --> E[(Search / Read Model)]
    D --> F[(Analytics / Aggregate)]
    D --> G[Partner Adapter]
    B --> H[(DB Backup / CDC)]
    G --> I[Approved Recipient]
    A --> J[(Audit Metadata)]
    E --> K[Cache]
    B --> L[Retention / Deletion Workflow]
    E --> L
    F --> L
    G --> L
    H --> L
    J --> L
```

This is a graph of **possibilities**, not that every app must create all copies. Right from design, **eliminate unnecessary branches**; data that is not replicated poses less risk during incidents.

### 21.2. Copy inventory

| Copy | Why does it appear? | Permissions needed | Lifecycle needed |
|---|---|---|---|
| Primary DB | Core business operation | Tenant/field/object permissions | Scheduled per business trigger |
| Outbox | Durable event emission | Producer/publisher | Cleanup after publication/retention |
| Queue/DLQ | Delivery/retry/replay | Topic ACLs, scoped consumers | Message TTL, DLQ review |
| Cache | Speed up reads | Scoped cache keys, reauthorization | Invalidate on edit/delete/permission change |
| Search index | Search queries | Filter by tenant/purpose | Correction/deletion propagation |
| BI dataset | Compute metrics | Prefer aggregates | Raw dataset TTL and downsampling |
| Object export | Send to partners/reports | Recipient-specific rights | Link expiry, file deletion |
| Logs/traces | Debug/audit | Metadata-only | Log retention, archive cleanup |
| Backup/DR | Recovery | Key/IAM/recovery controls | Backup lifecycle + restore reconciliation |
| Staging/test | Testing | Synthetic/default isolation | Test lifecycle without raw prod |

### 21.3. Do not let an event grant broad permissions

A `ShipmentCreated` event containing `shipment_ref` is not a license for subscribers to fetch all phone/address data. Consumers need authorization when querying the source and should only receive fields/rows needed per purpose.

### 21.4. Sending to partners is a new decision

Delivering data to Carrier A may be valid, but you must know:

- Carrier identity and assignment.
- Data contract/field projection.
- Delivery channel and protection.
- Time/retention, onward sharing.
- Audit/acknowledgment when applicable.
- Correction/deletion requests and offboarding.

Do not conclude all vendor copies are deleted simply because the record was deleted at the source.

## 22. Encryption, masking, and pseudonymization in Create data

### 22.1. Encryption does not fix over-collection

You can encrypt a phone number, but if the data is unnecessary, **do not collect it**. If the data is needed for shipping, restrict decryption permissions and restrict where plaintext is used.

A design should evaluate:

- **In transit:** TLS and service/recipient identity.
- **At rest:** DB, object storage, backup, encrypted fields per threat model.
- **In use:** plaintext in memory, logs, exports, clients.
- **Key separation:** key scope by environment, tenant, purpose/data category if needed.
- **Key lifecycle:** rotation, recovery, conditional revocation/crypto-erasure.
- **Object/field auth:** encryption does not replace authorization.

### 22.2. Envelope encryption and metadata

If creating encrypted fields with per-object DEKs, required metadata may include:

- Algorithm and format version.
- Key ID/version or KEK reference.
- Wrapped DEK.
- AEAD nonce/IV and tag.
- AAD schema binding tenant/asset/object/field per trusted context.
- Policy version needed to decrypt/migrate.

Do not store plaintext DEKs next to ciphertext or log KMS responses. Never reuse AES-GCM nonces with the same key.

### 22.3. Masking when returning responses

A shipment creation API can return:

```json
{
  "shipment_ref": "SHIP-TEST-007",
  "status": "CREATED"
}
```

It is unnecessary to echo `recipient_phone` and `delivery_address` after creation. A minimal response reduces data on the client, browser history, frontend logs, and tracing.

### 22.4. Pseudonymization at source

For analytics needing to link events by subject without direct identification, scoped tokens/pseudonyms can be created. However:

- Mapping/token vaults must have permissions.
- Stable tokens carry linkage risks across purposes.
- Unkeyed hashes of phone/email are not anonymous by default.
- Tokens/keys have lifecycle retention/deletion.
- Do not solve out-of-purpose data collection by replacing values with tokens if the platform still retains re-identification capability.

### 22.5. Do not copy raw credentials

Creating a user profile does not permit storing plaintext passwords. Passwords need an approved **dedicated password hashing** mechanism, not reversible encryption like an arbitrary field; credentials/tokens/keys must be managed per appropriate standards. Do not log credentials during validation or account creation.

## 23. Privacy by design and UI choices when data is born

### 23.1. Minimal forms

A good form asks:

- Which fields are required for the purpose?
- Which fields are genuinely optional?
- Can the shipment be created using a code/relay contact instead of a secondary address?
- Are free-text notes needed?
- Is the user notified of the relevant purpose/recipients?
- Is there a mechanism to correct inaccurate data?
- Why is that field shared with the carrier or support?
- Are drafts auto-saved, where, and for how long?
- Are heterogeneous purposes separated?

### 23.2. Defaults affect data creation

If an "agree to receive marketing" checkbox is prechecked and the application treats that as valid consent, this must be reviewed against specific conditions; do not assume such a default is lawful. For order creation services, avoid **requiring marketing info** unnecessary to complete the order.

### 23.3. Drafts are also data

A user types an address and leaves the form; autosave may have created a draft. Drafts need access policies, classification, lifecycle, and appropriate deletion, not indefinite retention. Do not push raw form values into analytics/session replay.

### 23.4. Error screens and browser storage

LocalStorage, IndexedDB, service worker cache, autofill, or error boundaries can retain value copies. Do not put all sensitive fields into persistent client storage by default; cache temporarily only as needed with permissions and TTL, avoiding exposure via shared devices.

### 23.5. Do not ask users to re-provide unnecessary data

If the system already has a **valid current address used appropriately for the order**, requiring additional document/photo uploads merely for verification convenience can create risk. Compare less data-intensive verification options while ensuring data is accurate enough to fulfill the purpose.

## 24. Security threat modeling at the creation stage

| ID | Scenario | Weakness | Control to verify |
|---|---|---|---|
| `C-01` | Client creates record in another tenant | Trusting `tenant_id` from body | Tenant from principal, object/tenant auth |
| `C-02` | Client sets `is_admin` or `status=APPROVED` | Mass assignment | DTO allowlist/server-owned fields |
| `C-03` | Client downgrades `RESTRICTED` label to `PUBLIC` | Trusting client classification | Trusted policy/label registry |
| `C-04` | Form collects birth date when only delivery needed | Lack of necessity review | Field minimization and purpose review |
| `C-05` | Analytics SDK captures full form | Out-of-contract auto-capture | Instrumentation allowlist/privacy tests |
| `C-06` | Failed request leaks phone in logs | Exception/raw request logging | Structured metadata-only logs |
| `C-07` | Retry creates multiple shipments | Non-idempotent | Unique/idempotency key and transaction |
| `C-08` | Spoofed vendor webhook | Unauthenticated source | Verified sender/event integrity |
| `C-09` | Event replay resurrects deleted record | Not reconciling lifecycle state | Tombstone/deletion replay policy |
| `C-10` | Outbox emits full entity | Subscribers get surplus raw contact | Reference event/field allowlist |
| `C-11` | Support note contains out-of-scope secret/PII | Uncontrolled free text | UI guidance, length, review |
| `C-12` | Creating scoring profile from raw data outside purpose | Cross-purpose inference | Approval, minimization, derived classification |
| `C-13` | Staging copies production contacts | Uncontrolled test data | Synthetic fixtures and isolation |
| `C-14` | DB encrypted but cache/logs plaintext | Trust boundary after decrypt | Cache TTL, audit, no raw logs |
| `C-15` | Retention calculated from wrong milestone | Unclear lifecycle trigger | Policy registry/verified event time |
| `C-16` | Source deleted but backup resurrects data | Unreconciled restore | Deletion/hold states on restore |
| `C-17` | Partner receives entire historical orders | Overbroad export scope | Recipient-specific field/row projection |
| `C-18` | Guessable ID exposes another's record | Insecure direct object references | Random opaque refs + object authorization |
| `C-19` | AI output leaks source data | Unreviewed prompt/output | Input minimization, output classification |
| `C-20` | Shared key for prod/test | Weak secret boundary | Environment/key isolation |
| `C-21` | Raw import kept in DLQ indefinitely | Missing quarantine lifecycle | Queue retention/review/cleanup |
| `C-22` | User sets hold/retention forever | Governance fields on client | Authority-controlled hold policy |
| `C-23` | Data written twice with different creation timestamps | Broken retry/time semantics | Source event IDs, idempotency, provenance |
| `C-24` | Metrics labels contain customer ID | Overcollection and cardinality | Metrics dimensions allowlist |

### 24.1. Threat models must cover both permissions and usability

A record may be properly encrypted at rest, yet the app has IAM `Decrypt` for all tenants and the endpoint response returns the full entity. Then **key separation may fail to prevent exposure due to flawed object permissions**. Each control should have evidence of **enforcement at the boundary**.

### 24.2. Do not treat a threat matrix as real findings

The scenarios above are **hypothetical cases**, not proof that a system has vulnerabilities. Only update to `VERIFIED` after inspecting configuration, source code, runtime, and actual permissions under an approved assignment.

## 25. Monitoring, quality, and control evidence

### 25.1. Metrics that can be tracked

| Metric | What it measures | Limits/precautions |
|---|---|---|
| `create_success_by_asset` | Successful creations by asset/workflow | Do not use customer ID/phone as metric label |
| `rejected_unknown_fields` | Client sending out-of-contract fields | Do not log raw values |
| `create_denied_by_policy` | Authorization denials | Do not treat every denial as an attacker |
| `idempotency_replays` | Retried requests handled safely | Do not treat replays as duplicate data |
| `duplicate_create_findings` | Actual duplicate records created | Based on authorized business key/scope |
| `unclassified_new_assets` | New assets missing authoritative label | Do not auto-put into PUBLIC |
| `purpose_mapping_gaps` | Created data unmapped to purpose | Have review and owner |
| `retention_policy_gaps` | New records lacking lifecycle | Do not auto-set forever |
| `unexpected_raw_field_copies` | Events/logs/caches storing off-contract fields | Privacy test with synthetic markers |
| `event_outbox_backlog` | Unpublished outbox entries | Do not conclude publish is exactly-once |
| `cross_tenant_denied` | Attempts to create in wrong tenant | Needs context, do not infer motive |
| `correction_deletion_lag` | Delayed downstream reflection of edits/deletes | Define semantics/target scope |
| `backup_restore_policy_mismatch` | Snapshots out of sync with current policy | Do not auto-open access on restore |
| `derived_data_review_backlog` | Unreviewed new inferences/exports | Restrict use/sharing while pending |

### 25.2. More records is not success by default

Increasing collected data can enrich metrics but **violates data minimization**. A better KPI might be **reducing raw fields/exports, creating no redundant data, purpose accuracy, data correctness, and retention coverage**.

### 25.3. Versioned control evidence

Each assessment should state:

- Asset, purpose, data categories.
- Contract/schema/policy versions.
- Environment and test time.
- Actor/role, tenant, recipient test scope.
- Verified vs pending controls.
- Negative tests and outcomes.
- Residual risk/owner and review triggers.

Do not claim all issues are resolved just because DTO unit tests PASS.

### 25.4. Avoid metrics becoming a data copy

A metric with an `email`, `order_ref`, or `file_path` label creates high granularity and easily leaks info in dashboards. Choose safe aggregated dimensions, review small-group inference risks, and restrict drill-down permissions.

## 26. Case study: creating a delivery order with minimal data

### 26.1. Hypothetical context

An e-commerce platform has:

- **Checkout UI**: customer creates order, enters address/recipient.
- **Order API**: authenticates account and creates order.
- **Shipping Service**: creates waybill, assigns carrier.
- **Payment Service**: manages transaction state.
- **Support Tool**: handles authorized cases.
- **Analytics Platform**: computes on-time delivery rate.
- **Message Broker**: delivers `OrderCreated`, `ShipmentCreated`.
- **Object Storage**: exports files for carriers or reports.
- **Log Collector/APM, Backup/DR, Staging/Test**.

Purpose: fulfill delivery with genuinely necessary data, without collecting extra fields just to use for marketing or BI.

### 26.2. Problematic initial design

1. Checkout form asks for birth date, shopping interests, and free-text notes, even though shipping does not need them.
2. Controller binds request JSON directly into `OrderEntity`, letting clients send `tenant_id` and `status`.
3. API constructs order ID from email + timestamp, making identity linkage easy.
4. After saving, the app writes the full DTO to logs.
5. `OrderCreated` event contains full profile, payment metadata, and order history.
6. Analytics consumes the full event to count total orders.
7. Carrier import job stores full webhooks including unnecessary driver info.
8. Retries on network error can create two orders.
9. CSV exports lack recipient-specific field projection.
10. Retention is configured only on the primary DB, ignoring caches, DLQs, backups, search, or vendors.
11. Staging runs tests using a production data dump.
12. Dashboard metrics use `customer_email` as a label.

This is a **simulated scenario**, not a description of any real user or company system.

### 26.3. Step 1: confirm necessity

| Data | Keep when creating shipment? | Handling approach |
|---|---|---|
| Opaque shipment ID | Yes | Server-generated, does not encode email |
| Contact name | Only if carrier needs it | Restrict field + lifecycle |
| Contact number | Only if workflow needs it | Exclude from BI events |
| Address | When delivery needed | Encrypt/field authorization |
| Note | Based on real need | Guide against surplus info |
| Date of birth | No for normal shipping purpose | Do not collect in this flow |
| Payment card data | No | Belongs to separate payment zone |
| Marketing interests | No | Do not emit to shipping |
| Carrier assignment | Yes | Generated from trusted workflow |
| Created timestamp | Yes | Server clock, separate retention trigger |

### 26.4. Step 2: define permissions and contract

- Authenticated user creates an order for a verified identity/tenant.
- Client only sends allowlisted fields per contract V2.
- Service validates fields and permissions.
- Carrier assignment/policy/retention/label come from trusted sources.
- Duplicate requests are handled via idempotency.
- Data store enforces encryption, IAM, and object-level authorization.
- Response returns ID and status, without echoing raw address.
- Event contains only metadata/refs or minimal projection.
- New consumers must undergo purpose review.

### 26.5. Step 3: improved data flow

```mermaid
flowchart TD
    U[Checkout Form - minimal fields] --> A[Validated CreateOrder API]
    A --> P[Auth + Tenant + Purpose Policy]
    P --> C[Classification and Contract Version]
    C --> T[Transactional Persist + Outbox]
    T --> O[(Orders DB - protected)]
    T --> E[(Minimal Outbox Event)]
    E --> Q[Broker with IAM + retention]
    Q --> S[Shipping Service]
    Q --> B[Aggregate BI Consumer]
    S --> R[Assigned Carrier Projection]
    R --> V[Approved Carrier]
    O --> D[Lifecycle + Deletion]
    Q --> D
    B --> D
    S --> D
    R --> D
    A --> L[Metadata Audit]
    L --> D
    O --> X[(Encrypted Backup / DR)]
    X --> D
```

### 26.6. Step 4: audit and transparency

A creation event stores **actor ref, asset ref, purpose, contract version, decision, outcome, and request ref**, without raw contacts. When a carrier is granted permission to view data, the service audits **access** separately, rather than inferring from the creation event who read it.

### 26.7. Step 5: lifecycle

- Shipping contacts have retention per policy-defined trigger.
- Payment metadata resides in its own purpose zone.
- BI receives only aggregates, with its own processing schedule.
- Kafka topics/outbox/DLQs, logs, caches, search, export objects, and backups have owners/lifecycles.
- Partners are governed on copies and offboarding.
- On valid correction/deletion requests, downstream targets receive updates as feasible, with verification and exceptions.
- When restoring old snapshots, run reconciliation so deleted data or expired permissions are not resurrected.

### 26.8. Verifiable outcomes

**Controls to achieve:**

- No birth date or marketing fields in shipping DTOs/events.
- Clients cannot create records in another tenant or modify server-owned fields.
- Retries do not create duplicate orders.
- Contacts do not enter raw metrics/APM/logs.
- BI does not need permission to decrypt contacts.
- Carriers only receive assigned shipments.
- New data carries label, purpose, and policy/lifecycle version.
- Evidence of copy governance and deletion/restore exists.

**Points to acknowledge:** A single test does not prove a vendor deleted every copy, legal requirements are met in all cases, or endpoint agents block every leak.

## 27. Create data test matrix

### 27.1. Testing at API and database

| Test | Scenario | Expected outcome |
|---|---|---|
| **CT-01** | Submit valid allowlisted fields | Creates correct record with policy metadata |
| **CT-02** | Send out-of-contract `customer_birth_date` | Field not stored, response per contract |
| **CT-03** | Send `tenant_id` differing from principal's tenant | No cross-tenant record created |
| **CT-04** | Send `is_admin=true` | No permission mass assignment |
| **CT-05** | Send `retention_policy_ref=forever` | Server ignores untrusted field |
| **CT-06** | Send `classification_ref=PUBLIC` | Effective label still taken from trusted policy |
| **CT-07** | Disallowed purpose | Create rejected, no data stored |
| **CT-08** | User lacks authority to create for another subject | Record not created on another's behalf |
| **CT-09** | Send null/blank/invalid range | Validate and report error safely |
| **CT-10** | Send valid Unicode/encoding | No loss of meaning, no raw logging |
| **CT-11** | Send oversized free text | Surplus content not stored |
| **CT-12** | Duplicate idempotency key + same request | No new copy created |
| **CT-13** | Same idempotency key + changed request | Clear conflict/decision, no silent overwrite |
| **CT-14** | Two concurrent requests with same business key | Unique/transaction controls duplicates |
| **CT-15** | Database commit rollback | No erroneous `CREATE_SUCCESS` recorded |
| **CT-16** | Response timeout after commit | Retry does not create duplicate |
| **CT-17** | Guessable key/reference | Does not leak cross-tenant record |
| **CT-18** | Create record with server-owned status | Client prevented from creating unauthorized final state |
| **CT-19** | Stale policy version on one instance | Does not silently apply invalid policy |
| **CT-20** | Missing retention registry | Does not auto-assign forever for sensitive data |

### 27.2. Testing copies and lifecycle

| Test | Scenario | Expected outcome |
|---|---|---|
| **CT-21** | Create emits `OrderCreated` | No full customer/entity |
| **CT-22** | Outbox publish fails | Reconcile and retry, no silent event loss |
| **CT-23** | Outbox duplicate delivery | Consumer idempotent |
| **CT-24** | Consumer only needs aggregate | Does not persist raw contact |
| **CT-25** | Event replay after deletion | Does not resurrect record outside policy |
| **CT-26** | Cache populated on read | Scoped, invalidated on correction/deletion |
| **CT-27** | Search index creates copy | Field minimization, tenant filtering |
| **CT-28** | Carrier A export | Only assigned fields/rows |
| **CT-29** | Carrier B out-of-scope export | Not granted A's records |
| **CT-30** | DLP/browser log export | No raw URL/body/phone |
| **CT-31** | DLQ contains failed event | No raw PII, has lifecycle |
| **CT-32** | Backup snapshot restore | Reconcile policy, retention/deletion |
| **CT-33** | Create from spoofed partner webhook | Rejected if unauthenticated |
| **CT-34** | Duplicate or late partner event | Dedup/version logic correct |
| **CT-35** | Staging data seed | Synthetic, no prod contacts |
| **CT-36** | Audit store query | Case/role-scoped, no raw payload |
| **CT-37** | Record past retention | Deletion workflow targets correct targets/exceptions |
| **CT-38** | Approved hold | Kept strictly in scope, does not broaden access |
| **CT-39** | Client-submitted hold | Not accepted |
| **CT-40** | Correction at source | Downstream processes change per policy |

### 27.3. Testing derived data and privacy

| Test | Scenario | Expected outcome |
|---|---|---|
| **CT-41** | ML generates score from out-of-purpose data | Not used unless approved |
| **CT-42** | AI summary contains phone from ticket | Output undergoes classification/field review |
| **CT-43** | Prompt logging enabled by default | Raw ticket not stored unless approved |
| **CT-44** | Cross-tenant vector search | Does not return unauthorized vectors/documents |
| **CT-45** | Small-cell aggregate | Not made public while re-identification risk remains |
| **CT-46** | EDM/fingerprint created from raw customer | Scope/access/reference minimization |
| **CT-47** | Credential sent in form/log | Plaintext not logged, handled per dedicated policy |
| **CT-48** | Metrics labels contain customer ID | Test catches overcollection |
| **CT-49** | Validation error contains email | Response/logs do not leak value |
| **CT-50** | UI autosave draft | Has retention, deleted when purpose ends |
| **CT-51** | Attachment upload fails MIME/content check | Safe validation/quarantine |
| **CT-52** | Temporary object left behind after error | Cleanup and owner/copy inventory |
| **CT-53** | API response echoes full entity | Minimal response projection |
| **CT-54** | Trusted category/label changes version | Data map and downstream updated/reviewed |
| **CT-55** | Subject identifier is linkable | Proper classification/privacy review |
| **CT-56** | Fake test fixture with sensitive marker | Does not appear in prod logs/queues outside contract |
| **CT-57** | Source data correction after AI output | Mechanism to review/recompute when needed |
| **CT-58** | Data lineage missing source | Finding recorded, usage restricted until resolved per risk |
| **CT-59** | New vendor consumer subscribes to topic | No access to raw events outside purpose |
| **CT-60** | New asset missing owner/retention | Not marked ready-to-share |

### 27.4. Do not test only the happy path

Include:

- **Positive tests:** valid data, valid actor/purpose/tenant, created successfully.
- **Negative tests:** wrong permissions, surplus fields, wrong recipient, rule bypass.
- **Failure tests:** timeouts, DB rollbacks, queue unavailable, policy registry errors.
- **Duplicate/concurrency tests:** retries, races, out-of-order events.
- **Privacy tests:** synthetic markers do not leak to logs/traces/metrics/tickets.
- **Lifecycle tests:** retention, correction, deletion, backups, partner copies.
- **Derived-data tests:** outputs have labels/permissions and do not arbitrarily open new purposes.

A `201 Created` test is insufficient to prove surplus data was not collected or copies were handled.

## 28. Practice exercise: designing Create data for a delivery platform

**Context:** A Spring Boot application receives shipment creation requests from Checkout, status events from Carriers, generates operational metrics, and supports customers. Currently, request bodies are serialized whole into a JSON table and Kafka; error logs contain full DTOs; retries can create two orders; analytics needs weekly metrics; some exports sit in object storage, and staging uses production backups.

### 28.1. Tasks

1. Define **purpose statements** for shipment creation, status processing, analytics metrics, and support cases.
2. Distinguish data categories/labels for contacts, transaction refs, device metadata, free text, and metrics.
3. Build a **field necessity matrix**: retain, optional, reject, or derive; explain each field.
4. Design a **CreateShipmentRequest DTO** excluding server-owned fields; define validation semantics.
5. Determine authenticated actor, tenant, initiating service, and effective purpose from trusted sources.
6. Define policies for missing/unknown classification, retention, and permissions.
7. Choose ID strategy, idempotency key scope, and unique constraints; analyze retries/races.
8. Draw a DFD from API -> DB/outbox/broker -> Shipping/BI/Carrier, marking trust boundaries.
9. Write a minimal **event metadata schema**, avoiding publishing the raw CustomerEntity.
10. Design source/field-level encryption, IAM, key IDs, and decrypt boundaries.
11. Distinguish creation `occurred_at`, `created_at`, and retention triggers.
12. List **caches, queues/DLQs, logs, exports, backups, search, and staging** with owner/TTL/correction/deletion.
13. Propose BI aggregates instead of raw contact events.
14. Propose handling Carrier webhooks with surplus fields and late-arriving events.
15. Write at least **20 tests** covering wrong tenant, mass assignment, retries, outbox failure, rollback, missing label, and raw log leaks.
16. Design synthetic fixtures and test log markers without using production data.
17. Provide triage when a user discovers an address was created incorrectly and already shared with the carrier.
18. Design a deletion/hold workflow across copies; describe verification and vendor limitations.
19. Write a risk register, review triggers, and distinguish verified vs pending controls.
20. Summarize changes that **reduce data** rather than merely encrypting what was collected.

### 28.2. Suggested design decisions

**In UI:** ask only for delivery-related info; do not require birth date or interests unless needed. Free text has limits and guidance to avoid surplus PII.

**In API:** allowlisted request DTO; actor/tenant/status/retention from policy server; check permissions and idempotency; response returns ref/status only.

**In DB:** store ciphertext or fields protected per threat model, classification/contract/retention policy refs, and semantically accurate timestamps.

**In outbox:** events have only refs, event type/version, tenant scope, and purpose; if downstream needs contacts, it needs separate permissions and projection.

**In analytics:** process weekly aggregates, without raw contacts or mappings requiring decryption.

**In carrier:** send only fields/rows for assigned shipments; create transfer audits and partner lifecycle.

**In logging:** event codes/request refs/error codes, no full bodies/DTOs/SQL params.

**In retention:** schedule by authorized business trigger, covering outbox, DLQ, cache, exports, backups, and test.

### 28.3. Draft solution diagram

```mermaid
flowchart LR
    A[Minimal Checkout Data] --> B[Auth + Validation + Policy]
    B --> C[(Protected Shipment Store)]
    B --> D[(Minimal Transactional Outbox)]
    D --> E[Broker]
    E --> F[Carrier-specific Projection]
    E --> G[Metrics Aggregation]
    F --> H[Approved Carrier]
    C --> I[Lifecycle/Retention Registry]
    E --> I
    G --> I
    H --> I
    B --> J[Metadata-only Audit]
    J --> I
```

### 28.4. Sample verification report

```text
Scope:
  CreateShipment API + webhook ingest + event consumers

Verified (synthetic environment):
  Request DTO field allowlist
  Wrong-tenant/mass-assignment rejection
  Idempotent create under repeated request
  Minimal outbox event
  No raw contact in tested application logs/metrics

Pending:
  Partner copy deletion acknowledgement
  Backup restore reconciliation
  Browser/analytics auto-capture review
  Encryption/key rotation drill

Policy and purpose:
  P-SHIPMENT-FULFILLMENT / create-shipment-v2
  Approved classification and retention registry refs

Residual risk:
  Historic raw exports may remain outside source store
  Some downstream backups may have delayed cleanup

Owners:
  App Security, Logistics Data Owner, Platform,
  Data Governance, Vendor Owner

Conclusion:
  No claim of complete legal compliance, universal
  data minimization or deletion of all downstream copies
```

This is a **learning report template**, not a claim that any real system was verified.

## 29. Common mistakes in the Create data stage

| Mistake | Why it is insufficient or dangerous | Fix |
|---|---|---|
| "Create data is just `POST`/`INSERT`." | Derived/import/event/export also create assets | Inventory all data birth points |
| "Collect first, classify later." | Data may be shared/logged before permissions attach | Contract/label/purpose before create |
| "Store it because it might be useful later." | Lacks necessity/retention bound | Purpose-first and field reduction |
| "A DTO with a few fields is enough." | SDKs/logs/queues can capture full bodies | Data flow/telemetry review |
| "Trust client-sent tenant/label/retention." | Can bypass access or downgrade classification | Trusted server policy |
| "An authenticated user can create any object." | Missing object/tenant business authorization | Enforce scope |
| "ORM binds all JSON directly to Entity." | Mass assignment | Explicit allowlist mapping |
| "An ID containing email makes tracing easy." | Linkability and PII exposure | Opaque IDs |
| "Collect every optional field to be complete." | Overcollection in free text/metadata | Separate necessity per field |
| "Metadata is non-sensitive data." | IDs/URLs/times can link individuals | Classification and IAM |
| "Hashing a phone makes it anonymous." | Small domain is easily guessable | Reviewed pseudonymization |
| "AI outputs do not contain PII by default." | Can repeat/infer source data | Output classification and minimization |
| "Aggregates are always public." | Small-cell/re-identification | Review outputs |
| "Events should send full entities for ease." | Creates raw copies for many consumers | Minimal events and authorized projection |
| "Queue TTL equals source retention." | Message copies have their own lifecycle | Topic/DLQ lifecycle |
| "Outbox guarantees exactly-once everywhere." | Publishers/consumers still retry/duplicate | Idempotency + reconciliation |
| "Retrying POST creating another record is fine." | Duplicate data/retention | Unique/idempotency strategy |
| "Created-at is the deletion trigger for all data." | Purpose trigger may differ | Retention policy registry |
| "Encryption at rest suffices to protect data." | Plaintext in APIs/caches/logs/exports | Object auth + minimization |
| "Encrypted backups mean safe restores." | Keys/grants/policies may be stale | Restore reconciliation |
| "Deleting a DB row deletes everything." | Caches, logs, exports, vendors, backups remain | Copy map + verification |
| "Using prod backups in staging is normal." | Real data copies and broad permissions | Synthetic/default isolation |
| "Logging full DTOs speeds up debugging." | Creates an unnecessary secondary data store | Structured safe metadata |
| "Metrics with customer IDs help drill-down." | High cardinality and privacy leakage | Aggregate dimensions |
| "Signed webhook means data is always valid." | Valid senders still send bad/duplicate data | Validation, tenant/field/purpose |
| "Client keeps retention forever for convenience." | Lacks authority and wrong schedule | Server-owned policy |
| "KMS blocks IDOR automatically." | App can decrypt the wrong record | Object-level auth |
| "Keep all oldValues for audit." | Surplus historical data | Field metadata and evidence vault when needed |
| "Data catalog need not update for derived data." | Outputs have new purposes/labels | Derivation registry |
| "Creation succeeded = copies are compliant." | Consumers/recipients may use out of scope | Downstream governance |
| "No error events means clean data." | Missing coverage or broken collectors | Health/gap checks |
| "No QA needed because document has status." | Technical writing is not content QA | Subject-matter review stage |

## 30. Create data implementation checklist

- [ ] **Purpose and necessity** clearly documented before collecting/creating fields.
- [ ] Inventory exists for create, collect, ingest, transform, copy, replay, and synthetic data.
- [ ] Data Owner, technical owner, and service/workload identity assigned for each creation source.
- [ ] Data contract defines allowed fields, data types, versions, and server-owned attributes.
- [ ] No fields added just because "they might be needed later".
- [ ] UI/API does not request out-of-purpose data and has data-minimizing defaults.
- [ ] Optional/free-text/file-upload data restricted and reviewed.
- [ ] Clients cannot self-grant tenant, role, approval, retention, label, or legal hold.
- [ ] Create authentication/authorization enforced by actor, tenant, subject, object, purpose, and workflow.
- [ ] Validation covers syntax, semantics, authorization, policy, and safe errors.
- [ ] New data has source/provenance and quality state, not assumed accurate by default.
- [ ] Classification/labels come from trusted sources with appropriate-level data categories.
- [ ] New derived/AI outputs reviewed separately for purpose, sensitivity, and linkage risk.
- [ ] Correction/recomputation path exists when data/sources are wrong.
- [ ] Appropriate random/opaque identifiers used, not encoding phone/email.
- [ ] Idempotency/uniqueness/concurrency handling prevents duplicate records.
- [ ] Transaction semantics defined and `SUCCESS` not audited on rollback.
- [ ] Events/outbox contain only necessary metadata/projections, not full entities by default.
- [ ] Consumers do not gain raw source rights merely by receiving events.
- [ ] Queues, DLQs, retries, caches, indexes, warehouses, exports, and partners included in copy inventory.
- [ ] Sensitive data protected at rest/in transit/in use per threat model.
- [ ] KMS/key usage not logged; key scopes and rotation/recovery governed.
- [ ] API responses do not echo unnecessary raw data.
- [ ] Application logs, APM, frontend analytics, error reports, audits, and metrics do not collect surplus payloads.
- [ ] Creation audit records minimal actor/purpose/asset/outcome/policy version.
- [ ] Data lifecycle states and retention triggers match purpose, not blindly using `created_at`.
- [ ] Scoped correction/deletion/hold plans exist, including copies spawned at creation.
- [ ] Backup/restore does not resurrect deleted data or stale out-of-policy permissions.
- [ ] Recipients/vendors have approved field/row contracts, audits, and offboarding/data lifecycles.
- [ ] Staging/testing prioritizes synthetic data and isolated test keys/permissions, avoiding raw prod copies by default.
- [ ] Tests exist for wrong tenant, mass assignment, unknown fields, retries, outbox failures, and concurrency.
- [ ] Privacy leak tests use synthetic markers across logs, queues, traces, metrics, and exports.
- [ ] Tests exist for stale policy, missing labels, derived data, correction, and restore.
- [ ] Monitoring tracks purpose/label/retention gaps and incomplete copy inventories.
- [ ] Owners, versioned evidence, verified/pending controls, residual risks, and review triggers defined.
- [ ] When new schemas/purposes/recipients/fields appear, change review occurs before opening the flow.
- [ ] No claims that all data is anonymous, lawful, or purged from all copies merely because record creation succeeded.

## 31. Summary: create less, control better

Five questions to remember when designing a **Create data** action:

1. **Why:** what is the approved purpose, and is creating this data necessary?
2. **What:** which exact fields, events, inferences, and copies are actually needed?
3. **Who:** which actors/services are permitted to create, view, edit, and share by tenant/object/purpose?
4. **Where and how:** at which boundaries is data generated, classified, validated, encrypted, stored, emitted, and audited?
5. **Until when:** how are retention triggers, corrections, deletions, backups, recipients, and evidence verification governed?

**Takeaway:** **Create data is a data protection decision right at the start of the lifecycle**, not merely a record-creation statement. Proper design binds **purpose, minimization, data classification, trusted provenance, field-level contracts, server-side authorization, idempotency, encryption, audit, and lifecycle policy** before data enters databases, queues, logs, analytics, or sharing flows. Most importantly, **do not collect/create what is not needed**, do not let new copies escape control, and do not equate successful storage with full lifecycle governance.
