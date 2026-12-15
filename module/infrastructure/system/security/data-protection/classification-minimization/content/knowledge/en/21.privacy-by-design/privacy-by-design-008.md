# Minimal default fields: Designing default data under Privacy by Design

> **Chapter:** Privacy by design  
> **Lesson:** Minimal default fields  
> **Context:** Designing data classification and minimization policies from inventorying, purpose definition, collection, and labeling to access, masking, sharing, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **minimal default fields** from **privacy by design** and **privacy by default** perspectives, distinguishing UI defaults from actual collection, access, and storage policies.
2. Determine the **minimum field set for each purpose and workflow state**, rather than passing a single form or domain object carrying every attribute potentially useful later.
3. Distinguish **required, optional, conditionally required, derived, and do_not_collect**, alongside the semantics of **omitted fields, null, empty strings, false, and default values**.
4. Design forms, APIs, DTOs, ORMs, and databases so unneeded values are **never collected, auto-filled, or stored** from the outset; understand allowlists, schema validation, and server-side enforcement points.
5. Apply **minimal-disclosure defaults** across API responses, events, exports, logs, metrics, analytics, third-party recipients, AI/OCR, and unstructured data.
6. Establish **least-privilege defaults, explicit purposes, per-copy retention**, and safe behavior for missing labels, config errors, and schema evolution.
7. Write pseudo policy-as-code, JSON Schema examples, Java/Spring Boot snippets, and test suites proving default configurations create no unnecessary data.
8. Analyze trade-offs across data needed for safe operations, accessibility, user experience, and privacy without applying rigid blind reductions.

## 1. What are minimal default fields?

**Minimal default fields** is the principle of choosing **the smallest set of data needed to satisfy a defined purpose during normal system operation**, so users or services do not have to manually turn off excess fields after information has already been collected or shared.

For instance, when someone registers an account solely to receive order status updates:

- Forms do not automatically ask for **date of birth, gender, or permanent home address** if the current task does not need them.
- The backend never writes unprovided attributes as dummy strings, inferred values, or quietly pulled data from external profiles.
- APIs do not return a full `CustomerProfile` by default when a service needs only `accountRef` and `notificationStatus`.
- Events, loggers, and analytics do not blindly copy full request bodies simply because the data arrived.
- Sensitive fields are introduced only within **specific workflows that require them**, backed by dedicated permissions, purposes, and lifecycles.

The rule here is not “fewest bytes possible,” but **processing only the data genuinely necessary and sufficient to complete a valid task**.

### 1.1. Privacy by design and privacy by default

**Privacy by design** embeds data protection requirements into architecture, user experience, lifecycles, and engineering processes upfront, rather than adding controls after incidents happen.

**Privacy by default** emphasizes that when users configure nothing extra, the system already runs in a state that **does not collect, share, retain, or grant access to data beyond necessary scope**.

A form merely labeling date of birth as “(optional)” while letting the backend ingest and keep it indefinitely whenever entered **does not prove minimal defaults**. You must still explain why the field is present, for what purpose it may be used, under which conditions, and what controls users have.

### 1.2. Defaults go beyond input-box values

The word **default** can refer to:

- Which fields are **requested** when a page first loads.
- Which fields an **API accepts** without special configuration.
- Which fields a **service auto-fills, infers, or fetches additionally**.
- Which fields the **database persists**.
- Which fields **responses, events, or exports** disclose externally.
- Which access rights are granted to **new roles or services**.
- Whether **optional purposes**, analytics, profiling, or secondary uses are pre-enabled.
- How **long** data and copies are retained.

Accordingly, privacy by default must be verified **end-to-end across the system**, never at the UI layer alone.

## 2. Distinguishing three commonly conflated questions

Designs often fail by collapsing “can hold a field,” “needs a field,” and “permitted to process a field” into one question.

| Question | Example | How to interpret |
|---|---|---|
| **Can store it?** | Database has a `birth_date` column | Technical capability—does not prove collection is needed |
| **Needed for what?** | Verify user meets age eligibility | An eligibility flag may suffice instead of raw birth date |
| **Proper processing conditions?** | Collect/check/store data for verification | Must check policies, permissions, obligations, and context |

A field may be **valid to process in one workflow** yet **unneeded by default in another**. Conversely, a seemingly optional field may be **vital for specific cases** such as safety-critical contacts. Never blindly strip rarely used fields.

### 2.1. A practical litmus test

For each field, ask:

> Without asking for or transmitting this field right now, can the task still succeed accurately, safely, and under approved conditions?

If **yes**, the default should **not collect or transmit** that field. If **needed only on one branch**, design **conditional or on-demand collection**. If **genuinely required for all cases**, verify the rationale and controls rather than removing it arbitrarily.

## 3. Default data model from design to runtime

A field dropped in the frontend can still be accepted by APIs, generated by services, logged by middleware, or stored in backups. Trace the end-to-end chain:

~~~mermaid
flowchart TD
    A[Defined task and purpose] --> B[Field necessity review]
    B --> C[UI asks only needed data]
    C --> D[API allowlist + schema validation]
    D --> E[Service checks workflow branch]
    E --> F[DTO/projection with zero excess fields]
    F --> G[(Scoped storage + lifecycle)]
    F --> H[Recipient-matched event/response]
    E --> I[Logs/metrics hold needed metadata only]
    G --> J[Retention, deletion, backups, and restores]
    H --> K[Downstream recipients/copies]
    K --> L[Dedicated usage rights and lifecycle]
~~~

At every arrow, prove **outputs contain no more information than approved**. Privacy by default breaks at any layer if mappers use wide entities, middleware logs raw payloads, or consumers persist all fields indiscriminately.

### 3.1. Defaults need accountable owners

You cannot set `minimal=true` globally and declare every flow minimal. Every flow requires:

- Purpose and owner;
- stable asset/field IDs, categories, and labels;
- required/optional/conditional criteria;
- exact fields accepted, stored, and shared;
- recipients, permissions, and validity windows;
- verified retention and exceptions;
- tests and evidence tied to policy/schema versions.

## 4. Five field states under privacy by default

| State | Meaning within a task | Default behavior |
|---|---|---|
| **Required** | Needed in every valid instance of the task | Ask/accept after checking source and conditions |
| **Optional** | Task succeeds if omitted; specific convenience may use it | Never auto-fill, never coerce entry, never repurpose |
| **Conditionally required** | Needed only when the workflow enters a verified branch | Ask/accept only after the condition occurs |
| **Derived** | Computable from already-authorized data | Do not collect extra raw values if a lower-data result suffices |
| **Do not collect** | Lacks valid current purpose or carries unnecessary risk | Hide, reject/strip on intake, never store or forward |

Checkout example:

| Field | `PICKUP` branch | `DELIVERY` branch | Rationale |
|---|---|---|---|
| `orderRef` | Required | Required | Identify the exact order |
| `pickupPointRef` | Required | Do not collect | Select pickup location |
| `deliveryAddress` | Do not collect | Required | Needed only for home delivery |
| `apartmentUnit` | Do not collect | Conditional | Only when address type requires it |
| `deliveryNote` | Do not collect if irrelevant | Optional | Instructions only if genuinely needed |
| `birthDate` | Do not collect | Do not collect | Does not serve standard checkout |
| `phoneRelayRef` | Task-branch dependent | Conditional | Replaces raw number if relay solution suffices |

**Field names have no permanent static state.** One field can be required in task A, conditional in B, and `do_not_collect` in C. Decisions bind to **task, purpose, recipient, version, and time**.

## 5. Standardizing field inventories and necessity matrices

Before implementing defaults, document necessity:

| Metadata | Meaning |
|---|---|
| `asset_id` / `field_path` | Identifies exact system, object, and field |
| `data_category` | Contact, financial, health, identity, location, free text… |
| `classification` | Protection tier under approved taxonomy |
| `purpose_ref` | Which purpose genuinely requires the field |
| `collection_state` | Required, Optional, Conditional, Derived, Do not collect |
| `trigger` / `workflow_state` | When the field is prompted or transmitted |
| `precision` | Raw, masked, coarse, status, aggregate |
| `source` | User-supplied, system-derived, authorized provider |
| `actor` / `recipient` | Who receives or processes the value |
| `storage` / `copies` | DB, events, caches, logs, exports, backups, tests |
| `retention_rule_ref` | Lifecycle of the value and copies |
| `owner` / `evidence` | Approver and necessity justification |
| `review_trigger` | Schema, purpose, recipient, or system changes |

Store only **metadata and evidence references** in inventories; never attach real personal values just to prove a field exists.

### 5.1. Default per operation, not per giant table

A `CustomerProfile` object may accumulate dozens of properties serving historical use cases. Default field sets for **account creation, status lookup, delivery, support, and statistics** must differ. One organization-wide shared DTO usually signals that flows are collecting or sharing excess fields.

## 6. UI defaults: do not ask upfront for what isn’t needed yet

Privacy-by-default UI design favors **fewer questions initially**. Unneeded fields must not appear merely because screen space is available.

Practices:

1. Separate the **core goal** from optional conveniences.
2. Display fields only when the task and business branch demand them.
3. Briefly explain why a field is requested.
4. Let users genuinely skip optional fields.
5. Never auto-fill values from unclear sources or infer sensitive data.
6. Never pre-select expanded permissions, notifications, or secondary sharing.
7. Test UIs across mobile, keyboards, screen readers, and browser autofill.
8. Never retain unsent draft inputs beyond need in local storage, analytics, or crash logs.

### 6.1. “Optional” in the UI alone is insufficient

If a field lacks an asterisk yet the backend throws **field required**, it is not truly optional. If a user skips secondary phone and the service copies primary phone into it, the backend created a misleading record.

Verify consistency across **UI labels, API validation, business logic, and database constraints**.

### 6.2. Prefill and autocomplete

Prefilling saves typing yet risks exposing old data on shared devices or reusing values out of purpose. Do not prefill sensitive data just because it sits in storage; verify:

- actor is authenticated and authorized to view the value;
- the form genuinely needs that field;
- risks of shared screens, browsers, and auto-save;
- behavior when stale values are inaccurate;
- whether prefilling constitutes a new processing purpose.

Some UIs can display masked values or a “verified” status instead of raw data.

## 7. Defaults for user choices and secondary purposes

Pre-checked boxes for **marketing, third-party sharing, non-core analytics, or secondary features** cause systems to process more data than users expect.

Where an activity **truly relies on consent**, choice design must meet applicable legal conditions; pre-checked options may violate requirements for active, purpose-specific action. Yet **not all processing relies on consent**, so avoid treating “every field needs opt-in” as a universal rule.

### 7.1. Separating primary and secondary purposes

| Activity | Default behavior to evaluate |
|---|---|
| Processing delivery info for transaction | Only data needed for the defined fulfillment task |
| Order status alerts on chosen channel | Exact channel and contact reference |
| Promotional message subscription | Never infer from delivery need |
| Technical performance metrics | Minimal telemetry; avoid raw personal values |
| Advanced personalization | Assess purpose and need before enabling |
| Supplying data to a new provider | Never widen recipients merely because connectivity exists |
| Using real data for AI training | Never inherit from original service purpose |

**Privacy by default does not eliminate legitimate optional conveniences.** It ensures expanding processing is a **conditional, controlled decision**, never a silent side effect of defaults.

## 8. Progressive collection: asking at the right moment

**Progressive collection** gathers data incrementally when a branch triggers, rather than demanding an entire profile at start.

Example:

~~~mermaid
flowchart TD
    A[User starts checkout] --> B[Choose fulfillment mode]
    B --> C{Pickup or Delivery?}
    C -->|Pickup| D[Select pickupPointRef only]
    C -->|Delivery| E[Ask deliveryAddress sufficient to deliver]
    E --> F{Does address need extra details?}
    F -->|No| G[Do not ask apartmentUnit]
    F -->|Yes| H[Ask needed extra details]
    D --> I[Server validates and persists subset]
    G --> I
    H --> I
    I --> J[Emit events per recipient/purpose]
~~~

### 8.1. Conditions must be checked server-side

Hiding `deliveryAddress` in the UI on Pickup fails if the API still accepts client-submitted values. The server must check **`fulfillmentMode` and workflow state** from trusted state; if payloads carry out-of-branch fields, **reject or strip before processing/logging per approved contract**.

### 8.2. When conditional collection is inappropriate

Verification steps or safety contacts may need early capture to preserve service in emergencies. Evaluate:

- risk if a critical field is absent at a vital moment;
- impact on users needing assistance;
- fallback paths;
- offline availability;
- how to store or disclose only essential scope.

The goal is **collecting at the right time and amount**, not blindly delaying every field everywhere.

## 9. API contract defaults: allowlist first, expand deliberately

APIs should **explicitly define allowed fields** per operation instead of accepting arbitrary maps or entities.

Pickup branch request example:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "POINT-DEMO-009"
}
~~~

Delivery branch request:

~~~json
{
  "orderRef": "ORDER-DEMO-209",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "ADDRESS-DEMO"
  }
}
~~~

Never let clients send `birthDate`, `fullCustomerProfile`, `marketingOptIn`, or `paymentDetails` to an endpoint meant solely to select fulfillment mode. Any valid separate use case belongs in its own reviewed contract.

### 9.1. Unknown fields: reject or strip?

Either strategy is acceptable when enforced consistently at the boundary:

| Strategy | When suitable | Control point |
|---|---|---|
| **Reject unknown fields** | Clear API contracts needing to catch over-sending clients | Never echo raw values in error messages |
| **Strip at ingress** | Controlled backward compatibility with older clients | Strip before business logic/logging; log minimal metadata |
| **Accept arbitrary fields** | Unsuitable as a default for sensitive data | Creates shadow schemas and uninventoried copies |

Never treat “extra client-sent fields” as a new database source without purpose and ownership. **Ability to parse arbitrary JSON is a technical capability, not data approval.**

## 10. JSON Schema: enforcing branch-conditional requirements

Illustrative JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderRef", "fulfillmentMode"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 1
    },
    "fulfillmentMode": {
      "enum": ["PICKUP", "DELIVERY"]
    },
    "pickupPointRef": {
      "type": "string",
      "minLength": 1
    },
    "deliveryAddress": {
      "type": "object",
      "required": ["regionCode", "streetDetail"],
      "properties": {
        "regionCode": {"type": "string", "minLength": 1},
        "streetDetail": {"type": "string", "minLength": 1},
        "apartmentUnit": {"type": "string", "maxLength": 40}
      },
      "additionalProperties": false
    }
  },
  "allOf": [
    {
      "if": {"properties": {"fulfillmentMode": {"const": "PICKUP"}}},
      "then": {
        "required": ["pickupPointRef"],
        "not": {"required": ["deliveryAddress"]}
      }
    },
    {
      "if": {"properties": {"fulfillmentMode": {"const": "DELIVERY"}}},
      "then": {
        "required": ["deliveryAddress"],
        "not": {"required": ["pickupPointRef"]}
      }
    }
  ],
  "additionalProperties": false
}
~~~

`additionalProperties=false` applies only to the object where declared; check nested objects too. Schema validation verifies structure, yet **cannot verify actor authority over `orderRef`, `pickupPointRef`, addresses, or purpose**. Enforce those in backend logic.

### 10.1. Prevent schemas from bloating with domain entities

A `UserEntity` or `OrderEntity` schema may carry dozens of columns across use cases. Each endpoint’s input/output schemas must include **only directly relevant fields**. Adding a DB column must never auto-expose it in existing API requests or responses.

## 11. Spring Boot defaults: separating DTOs from entities

In Spring Boot, use **narrow records/DTOs** per operation rather than accepting JPA entities or generic Maps. Simplified structure:

~~~java
// Simplified example; full validation and authorization
// must be implemented in real services and configuration.
public record DeliveryAddressInput(
    String regionCode,
    String streetDetail,
    String apartmentUnit
) {}

public record FulfillmentInput(
    String orderRef,
    String fulfillmentMode,
    String pickupPointRef,
    DeliveryAddressInput deliveryAddress
) {}

public record FulfillmentResult(
    String orderRef,
    String fulfillmentMode,
    String status
) {}
~~~

Business service:

~~~java
public FulfillmentResult chooseFulfillment(
        AuthenticatedActor actor,
        FulfillmentInput input) {

    var order = orders.requireAuthorizedOrder(
        actor, input.orderRef()
    );

    if ("PICKUP".equals(input.fulfillmentMode())) {
        requireNonBlank(input.pickupPointRef());
        requireNull(input.deliveryAddress());
        var point = pickupPoints.requireAllowed(
            actor, input.pickupPointRef()
        );
        orders.choosePickup(order, point);
    } else if ("DELIVERY".equals(input.fulfillmentMode())) {
        requireNull(input.pickupPointRef());
        requireValidDeliveryAddress(input.deliveryAddress());
        orders.chooseDelivery(order, input.deliveryAddress());
    } else {
        throw new BadRequestException("Unsupported mode");
    }

    // Never return the full OrderEntity or CustomerEntity.
    return new FulfillmentResult(
        order.ref(), input.fulfillmentMode(), "ACCEPTED"
    );
}
~~~

Types and helpers like `AuthenticatedActor`, `orders`, and `requireAllowed` are illustrative, not standalone compilable code. Real implementations need authentication, authorization, order-state checks, concurrency handling, and tests.

### 11.1. Rejecting unknown properties in config

Depending on Jackson and framework defaults, unknown JSON properties may be silently ignored. An illustrative Spring Boot setting to fail deserialization on unknown properties:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Verify support in your exact framework version and test thoroughly. If the app uses custom mappers, request wrappers, or alternate binding libraries, check those paths separately. **Deserializer protection never replaces field allowlists when building responses, events, or exports.**

### 11.2. Mass assignment and over-posting

If an API binds directly to entities like `CustomerEntity`, clients can inject fields they shouldn’t alter: `role`, `clearance`, `verified`, `tenantId`, `privacySetting`, `marketingScope`. Prevent this via operation-specific DTOs, allowlisted mapping, and field-level authorization.

Never trust client-sent `purposeApproved=true` or `fieldClassification=Public`. Policy attributes must come from trusted registries and workflows.

## 12. Missing, null, empty, false, and default values

Data-layer defaults distort meaning when **absence** is confused with **explicitly submitted values**.

| State | Example | Possible meaning |
|---|---|---|
| Missing key | `marketingOptIn` absent | Never asked or no new signal |
| Explicit null | `"deliveryNote": null` | May signify clearing value in `PATCH` if contract defines it |
| Empty string | `"deliveryNote": ""` | User left blank; normalize per business rules |
| Whitespace-only | `"deliveryNote": "   "` | Likely treat as no meaningful content |
| False | `"marketingOptIn": false` | Explicit refusal—distinct from unasked |
| Zero | `"itemCount": 0` | Numeric value—never treat as missing |
| Database default | Column auto-filled by DB | Does not prove user supplied it |
| Existing stored value | Value remaining from prior version | Not auto-reusable for every purpose |

### 12.1. Avoid truthiness checks

Never use `if (value)` to check whether a user supplied input: `false` and `0` are valid values. On updates, check **key presence** and operation semantics.

### 12.2. POST, PUT, and PATCH behave differently

- **`POST` create:** omitted fields should not be persisted with fabricated values.
- **`PUT` full replace:** may represent “complete representation”; contracts must specify which fields belong.
- **`PATCH` partial update:** missing fields stay unchanged; explicit `null` may mean deletion if specified by contract.

Pseudocode:

~~~text
if patchBody does not contain "deliveryNote":
    keep_existing_note_unchanged()
else if patchBody["deliveryNote"] is null:
    remove_note_according_to_authorized_lifecycle()
else:
    validate_need_length_and_type()
    update_only_that_field()

# Never log raw values on validation failure.
# Never convert null/missing into "unknown" strings in DB.
~~~

Auto-deleting data must verify permissions and retention duties; never assume every `null` equals an immediately executable erasure request.

## 13. Database defaults: do not fabricate data or hoard columns

`NOT NULL` or `DEFAULT` constraints can pressure services into inventing fake data:

- Filling a dummy date to satisfy non-null `birth_date`.
- Copying primary phone into secondary phone by default.
- Setting `consent=true` by default before any user action.
- Keeping retired columns across migrations.
- Creating catch-all JSON columns storing every client-sent field without ownership.

### 13.1. Semantically sound defaults

**Business defaults** belong only where meaningful, truthful, and never turning “unknown” into “verified.” For instance, a new job’s technical status may initialize to `PENDING`; **consent for a purpose** must never be treated as granted via a DB default.

### 13.2. Nullable is not automatically good

Nullable columns allow omitting values, yet do not answer **whether the field belongs at all**. Conversely, valid required fields may warrant `NOT NULL` for integrity. What matters is **schemas accurately reflecting workflow necessity and provenance**.

### 13.3. Ban `SELECT *` on minimal paths

When only order ref and status are needed, explicitly select columns:

~~~sql
-- Illustrative: tenant/record permissions must be verified.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :approved_order_ref;
~~~

A service might load a full entity and return a slim DTO, yet raw data still entered memory, serializers/debuggers, and interceptors. **Projecting as early as possible shrinks the protected surface**, alongside DB and service-account controls.

## 14. Privacy-by-default in API responses and GraphQL

A frequent flaw: intake APIs minimize collection, while **responses return far more data than recipients need**.

Example status-screen response:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "status": "READY_FOR_PICKUP",
  "pickupWindow": "2026-01-15 PM"
}
~~~

Never include `recipientPhone`, `fullAddress`, `paymentMethod`, `freeTextNote`, or `identityDocumentRef` simply because `OrderEntity` has them.

### 14.1. Field-level and row-level authorization

- **Record/row:** which orders, tenants, and assignments may the actor view?
- **Field:** within an authorized record, which fields may the actor see—raw, masked, or aggregated?
- **Action:** `read_summary` differs from `read_raw`, `export`, or `share_external`.
- **Purpose:** which approved task justifies the operation?

Permission to view a record does not entitle viewing **every field** on it. Permission to read a Confidential field on one case does not grant exporting **all Confidential records**.

### 14.2. GraphQL does not automatically minimize access

GraphQL lets clients pick fields, yet **resolvers must not return fields merely because requested**. Enforce authorization inside field/record resolvers, control depth/complexity/batching, and prevent introspection or schema growth from opening unauthorized paths.

## 15. Default masking and low-data responses

When users only need to **recognize an account**, display masked email/phone, reference IDs, or statuses. Never ship raw values to browsers and mask with CSS; network traffic still carries plaintext.

| Recipient | Likely need | Illustrative default output |
|---|---|---|
| Assigned Support | Confirm right order | `orderRef`, status, masked contact number |
| Active Shipping | Contact recipient | Contact relay or bounded raw number when needed |
| Analytics | Count orders per region | Aggregates and `regionCode` |
| Notification | Know status notification needed | `notificationRef`, status |
| SRE | Diagnose failures | Correlation ID, error type |
| QA | Test contracts | Synthetic fixtures |
| Authorized document recipient | Exact scoped document | Needed document copy, redaction reviewed |

**Masking is not anonymization.** Trailing digits, reference IDs, or status flags can still link back to individuals. Govern labels and permissions based on actual derived contents.

## 16. Events, queues, and webhooks: emit only needed fields by default

Events are often designed for reuse; if producers broadcast full domain objects, subscribers receive out-of-scope details.

~~~mermaid
flowchart LR
    A[(Labeled Order DB)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[DeliveryAssigned: scoped refs]
    B --> E[RegionSummary: aggregate]
    C --> F[Notification Service]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
    B --> I[Metadata-only Audit]
~~~

### 16.1. Never ship full raw payloads for consumers to strip

If an event sends full address/phone and Notification Service drops them before saving, the data already crossed brokers, retries, DLQs, and traces. **Minimization must happen before egress**, at the producer or a controlled pre-sharing boundary.

### 16.2. Defaults when adding new subscribers

New subscribers **do not automatically inherit access to every topic**, especially historical backlogs recorded under older policies. Review recipient, purpose, schema, topic retention, replays, consumer groups, and destination storage.

### 16.3. Files/attachments in events

Do not stuff images, PDFs, or OCR text into messages just to avoid API calls if consumers don’t need the content. Use **`documentRef` and time-bounded authorized retrieval paths**, evaluating offline needs when applicable.

## 17. Default logs, traces, APM, and telemetry

A system with minimal forms still leaks data if gateways or loggers **capture raw request/response bodies by default**.

Commonly missed points:

- Reverse proxies/gateways with body capture enabled.
- Exception handlers printing request DTOs or entities.
- Logging interceptors dumping JSON before validation.
- APM recording query strings, HTTP headers, or span attributes with PII.
- Retry jobs and DLQs storing raw event copies.
- Metric labels carrying emails, phone numbers, or user tokens.
- Debugging pasting production payloads into tickets.
- CI artifacts or screenshots saving real user data.

### 17.1. Minimal yet accountable audits

~~~json
{
  "event": "fulfillment.validation.rejected",
  "operation": "CHOOSE_FULFILLMENT",
  "reasonCode": "UNAPPROVED_FIELD",
  "schemaVersion": "v4",
  "policyRef": "minimal-field-default-v2",
  "correlationRef": "CORR-DEMO-031"
}
~~~

Never echo raw field values or entire requests in errors. Because `orderRef`/`correlationRef` can still link to records, audits need dedicated access controls, purposes, and retention.

### 17.2. Telemetry measures only what needs measuring

To see if users skip optional fields, use **aggregated counters** or evaluated metadata events. Never send **field values** into analytics just to measure completion rates. When measurement builds individual histories, review telemetry’s own purpose and necessity.

## 18. Default retention is not “keep until needed”

Minimal field sets also require **task-appropriate minimum lifespans**. A field needed for delivery may finish its purpose long before transaction records governed by separate retention duties.

| Copy | Purpose | Default to consider |
|---|---|---|
| Business data in DB | Complete and evidence tasks | Lifecycle per record class and approved obligations |
| Optional fields | Convenience for one workflow | End with purpose; never auto-extend with full profile |
| Sessions/caches | Request handling or temp state | Explicit TTLs and invalidation |
| Temporary uploads | OCR/verification | Cleanup on completion, cancellation, or error |
| Events/DLQs | Delivery and retries | TTLs; no excess raw retention |
| Audits/logs | Security and diagnostics | Minimal metadata, separate schedule |
| Exports/emails | Deliver copies to recipients | Recipient bounds, expiry, separate download rights |
| Backups/object versions | System recovery | Backup schedule; prevent expired data reuse |
| Test/CI | Software verification | Synthetic data, artifact cleanup |
| External providers | Approved services | Purpose, onward sharing, retention, exit rules |

Never state hypothetical day counts as universal legal mandates. Retention depends on purpose, asset type, obligations, and verified exceptions.

### 18.1. Default “do not collect more” when retention is unclear

If a new field lacks purpose, owner, and retention, never open intake just because disk space exists. `Needs review` is an actionable governance state—never turn it into `Keep indefinitely`.

## 19. Defaults in backups, restores, and non-production

### 19.1. Backups

Recovery backups may hold sensitively labeled data. Privacy by default does not eliminate backups needed for availability, yet requires:

- role-restricted backup access;
- never using backups as general analytics, test, or export sources;
- documented lifecycles, versioning, and restore procedures;
- post-restore reconciliation of permissions, labels, and deletion/restriction states;
- never re-sending old exports or expired data merely because they sat in a snapshot.

### 19.2. Dev, staging, and QA

Default to **synthetic/test fixtures** matching schema and edge cases, rather than auto-copying production into test. When valid exceptions require real data, enforce owners, purposes, data reduction, access controls, logging limits, expiry, and cleanup per dedicated policy. Labeling something `test_only` does not sanitize a production copy.

### 19.3. Deleted data may survive in copies

Removing a field from the primary DB does not automatically purge caches, exports, old events, backups, providers, or user-downloaded files. Define **deletion scope, exceptions, and per-copy status** rather than promising “instant total erasure” unverified.

## 20. Free-text fields and file uploads: defaults with different risk

An “Additional notes” text box can capture card numbers, health details, IDs, or third-party data never anticipated by schemas. An “optional” upload can contain faces, signatures, QR codes, EXIF GPS, thumbnails, and OCR text.

### 20.1. Safe defaults for free text

- Prefer **structured choices** whenever business needs allow.
- Enable free text only on tasks genuinely needing it.
- Cap length, recipients, and lifespan.
- Instruct users not to enter unrelated data.
- Classify appropriately, acknowledging scanner error rates.
- Never forward raw notes to events, logs, analytics, or AI providers automatically.
- Never use free text to train unrelated models without separate evaluation.

### 20.2. Defaults for file uploads and OCR

- Never demand ID photos “just in case.”
- When documents are needed, clarify **document type, visible region needed, recipients, and retention**.
- Check whether a verification outcome or lower-data attribute satisfies consumers.
- When cropping/redacting, verify pixels, text layers, annotations, and metadata.
- Govern source images, crops, OCR text, previews, embeddings, caches, and provider logs as distinct assets/copies.
- Never let clients mask via CSS while downloading raw images/PDFs underneath.

**Finding no sensitive text via OCR does not prove a file is Public.** Inspect image coverage, handwriting, and non-textual elements.

## 21. Field-level defaults and label-based access

A helpful privacy-by-default rule: **permission to read an asset does not grant viewing every field**.

Example:

| Role / task | Default returned data | When raw view may apply |
|---|---|---|
| Support checking status | `orderRef`, status, masked phone if needed | Only if separate task requires it with authorization |
| Active Shipping | Info needed for assigned order | Within workflow, scoped by relation and time |
| Operations analytics | Aggregated reports only | No raw customer fields by default |
| SRE | Error codes, `traceRef`, service status | Never read raw bodies merely to debug |
| Data reviewer | Metadata, labels, evidence refs | Raw samples only inside authorized viewer/permissions |
| QA | Synthetic data | No real production data by default |
| External document recipient | Exact scoped document | Per dedicated request/policy |

### 21.1. Default-deny in authorization does not mean “cannot serve”

If policies lack labels or the PDP cannot reach the PIP, never **fall back to raw access** for convenience. Yet safety-critical operations may need approved, monitored emergency paths. Build **bounded, authenticated, purpose-scoped, time-limited, audited break-glass**, never letting clients toggle an emergency flag.

### 21.2. Never merge recipient lists on conflict

If two policies disagree on recipients or purposes, never union both lists just to avoid integration errors. Review sources and scopes. If conflicting labels exist within one ordered taxonomy, apply the stricter protection temporarily **without treating it as final approval**.

## 22. Policy-as-code: minimal fields by default

The pseudo YAML below is a **principle specification**, not native syntax for any specific policy engine.

~~~yaml
policy_id: privacy_default_minimum_fields
version: 2
taxonomy_ref: company-classification-v2

defaults:
  unlisted_input_field: reject
  unreviewed_new_field: do_not_collect
  unapproved_secondary_purpose: not_enabled
  new_recipient: deny_until_approved
  raw_sensitive_value_in_operational_log: forbidden
  response_projection: explicit_allowlist
  unknown_label: needs_review

workflows:
  - id: CHECKOUT_PICKUP
    purpose: pickup_fulfillment
    input_fields:
      required: [orderRef, fulfillmentMode, pickupPointRef]
      forbidden: [deliveryAddress, birthDate, identityDocument]
    output_fields: [orderRef, status, pickupWindow]

  - id: CHECKOUT_DELIVERY
    purpose: delivery_fulfillment
    input_fields:
      required: [orderRef, fulfillmentMode, deliveryAddress]
      conditional: [apartmentUnit, deliveryNote]
      forbidden: [birthDate, identityDocument]
    output_fields: [orderRef, status, deliveryWindow]

  - id: ORDER_STATUS_NOTIFICATION
    purpose: approved_order_notification
    recipient: notification_service
    output_fields: [orderRef, status, notificationRef]
    forbid_fields: [recipientPhone, deliveryAddress, paymentMethod]

governance:
  require_field_purpose_owner: true
  require_policy_review_on_schema_change: true
  require_server_side_row_and_field_authorization: true
  prevent_unapproved_raw_export: true
  attach_retention_policy_per_copy: true
  require_runtime_reverification: true
~~~

### 22.1. Limits of pseudo policies

Real engines must specify **exact nested paths** (e.g., `deliveryAddress.apartmentUnit`). Policies must integrate with DTOs, schema validation, APIs, DB projections, event producers, loggers, and lifecycles. **Writing YAML alone does not make backends enforce anything.**

No universal rule says every feature toggles via consent. When configuring secondary purposes, reference processing conditions appropriate to that specific case.

## 23. Enforcement pseudocode at intake and sharing boundaries

~~~text
function processTaskRequest(actorToken, taskRef, requestBody):
    actor = authenticateAndAuthorize(actorToken, taskRef)
    workflow = loadTrustedWorkflowState(taskRef)
    purpose = resolveApprovedPurpose(workflow)
    policy = loadApprovedMinimumFieldPolicy(workflow, purpose)

    if policy missing or no owner:
        return SAFE_DENY_OR_REVIEW

    for incomingField in requestBody:
        if incomingField not in policy.allowedInputFields:
            rejectWithoutEchoingRawValue()

        if policy.state(incomingField) == DO_NOT_COLLECT:
            rejectWithoutEchoingRawValue()

        if policy.state(incomingField) == CONDITIONAL:
            if not policy.conditionHolds(workflow):
                rejectOrStripBeforeProcessing(incomingField)

    for requiredField in policy.requiredFor(workflow):
        if requestBody lacks requiredField:
            return SAFE_VALIDATION_ERROR

    normalizedInput = projectAndValidate(
        requestBody, policy.allowedInputFields
    )

    result = executeAuthorizedTask(actor, workflow, normalizedInput)

    outputFields = intersect(
        policy.outputFields,
        authorizedFieldsFor(actor, purpose, result.resource)
    )
    output = result.project(outputFields)

    emitOnlyApprovedEventProjections(result, purpose)
    auditMetadataOnly(actor, workflow, policy, result)
    return output

# Must handle nested fields, null/missing, concurrency,
# ingress request-body logging, and provider failures.
~~~

### 23.1. Golden rule: minimize before processing

If middleware logs full request bodies **before** projection/validation runs, excess data already entered logs. Logging configuration at ingress, reverse proxies, APM, and error handlers is therefore part of privacy by default—not something left solely to the service layer.

### 23.2. Absent input does not mean absent data

A field omitted from a request may still be **inferred, pulled from another profile, defaulted, or reused from cache** by the service. Audit code paths generating data and permissions on connected sources.

## 24. Blocking default drift during feature development

Changes can quietly expand collected data without anyone editing a form:

- Adding a field to an entity that auto-serializes into API responses.
- Enabling auto-capture of request headers/query strings in APM.
- Upgrading analytics SDKs that auto-collect extra user properties.
- Flipping a feature flag that enables prefill or new requirements.
- Sharing a new DTO across more operations than intended.
- Adding raw fields to an event schema for all subscribers.
- Subscribing a new consumer to a topic holding historical payloads.
- Changing a DB default from null to an inference-causing business value.
- Copying real data to staging to test a new field.
- Export workers running `SELECT *` after schema migrations.
- Switching upload/AI providers with differing retention policies.

Consequently, **changes to schemas, UI defaults, data contracts, telemetry, recipients, and retention** must trigger review—not only PRs tagged “security.”

### 24.1. Pull request reviews

A PR checklist should answer:

1. Which purpose and workflow does the new field serve?
2. Can it be derived, coarsened, or deferred?
3. Does the UI make it required or prefilled by default?
4. Does the API accept excess fields or serialize whole entities?
5. Which new recipients and copies are introduced?
6. How do storage, retention, and deletion change?
7. Does it affect consent, user rights, or verified exceptions?
8. Do tests prove the field **never leaks outside its contract**?

Reviews require owners and evidence, not reflexive checkbox ticking.

## 25. Testing privacy-by-default from UI to subsystems

Test suites must verify **default states when users touch nothing and when optional fields are skipped**.

| Test case | Expectation |
|---|---|
| New user opens registration form | Only fields needed for current purpose |
| User skips optional fields | Form and API complete valid task cleanly |
| Unneeded field hidden in UI | API still rejects or strips prior to processing |
| Client injects `birthDate` in checkout | Never stored/emitted; errors never echo values |
| `PICKUP` branch receives `deliveryAddress` | Out-of-branch field never processed |
| `DELIVERY` branch misses required address | Accurate validation without logging raw body |
| Optional boolean = `false` | Not treated as missing |
| Optional numeric = `0` | Handled by validation, not truthiness |
| `PATCH` omits key | Preserves existing value if contract specifies |
| `PATCH` passes explicit `null` | Executes approved semantics and checks authority |
| DB default on sensitive column | Never fabricates dummy values or consent states |
| Newly created role | Lacks raw/bulk/export rights by default |
| Notification response | Omits phone, address, payment |
| Event producer adds new field | Never auto-flows to existing recipients |
| Active analytics SDK | Captures no out-of-purpose optional values |
| Error handlers and gateways | Log zero raw requests/responses |
| Free-text notes | Enforces length, recipient, and log limits |
| UI-masked images | Browser never downloads raw files out of scope |
| Export jobs | Never pick up new columns via `SELECT *` |
| Old backup restored | Does not resurface expired or restricted data |
| Staging/CI | Uses no production snapshots by default |
| Unknown policy / label conflict | Never treats as Public or opens access |
| Secondary option off | Never executes secondary purpose merely because data exists |
| Critical/emergency feature | Approved fallback path controlled and tested |

### 25.1. Given–When–Then for default forms

~~~text
Given:
  - user selects PICKUP
  - contract allows only orderRef, fulfillmentMode, pickupPointRef
When:
  - client also sends deliveryAddress and birthDate
Then:
  - server neither persists nor forwards the two extra fields
  - policy rejects or strips per approved contract
  - loggers, events, traces, and audits hold zero raw values
  - client cannot expand schema via self-asserted fields

Given:
  - user leaves deliveryNote blank in DELIVERY branch
When:
  - checkout completes
Then:
  - no dummy note is fabricated
  - API does not force unnecessary input
  - no note appears in analytics events

Given:
  - notification service is allowed status only
  - OrderEntity adds healthNote column
When:
  - OrderStatusChanged is emitted
Then:
  - notification payload excludes healthNote
  - additions outside allowlist require contract review
~~~

### 25.2. Test error paths and middleware too

Unit-testing a DTO is insufficient. Inspect ingress logging, serializers, DB writes, event payloads, queues/DLQs, APM, temp files, exports, error responses, and backup/test fixtures. **Distinctive synthetic patterns** spot leaks in test environments without using real PII.

## 26. Testing necessity, not just technical syntax

A system can strictly follow a schema while the schema itself holds unneeded fields. Therefore, test **why each field exists**.

### 26.1. Questions challenging necessity

- Does an already-implemented feature genuinely consume this field?
- If users skip it, does the core outcome truly fail?
- Can a lower-data measurement replace raw values?
- Does a technical dependency falsely mark a field required despite no business need?
- Was data collected merely “for future AI/analytics”?
- For sensitive fields, do error/leak consequences outweigh value?
- Which recipients truly need the field, and for how long?
- Can one wide data model split into smaller contracts?
- Does it serve special accessibility or safety-critical user groups?

A **rarely used** field is not automatically unneeded; it may be vital in rare emergencies. Conversely, a **high fill rate** does not prove necessity if the UI highlights or autofills it.

### 26.2. Evidence-based review decisions

Review outcomes may be:

~~~text
KEEP_REQUIRED
KEEP_OPTIONAL_WITH_EXPLICIT_PURPOSE
MAKE_CONDITIONAL
DERIVE_LESS_PRECISE_VALUE
REMOVE_FROM_COLLECTION
REMOVE_FROM_EGRESS
NEEDS_EVIDENCE_OR_SPECIALIST_REVIEW
~~~

These are governance decisions. Link them to **asset, workflow, purpose, owner, and policy version**, avoiding context-free “optional” tags.

## 27. Metrics: measuring default effectiveness without collecting extra data

| Metric | Question answered | Caveat |
|---|---|---|
| Default field count per workflow | Are forms/APIs bloating? | Counting fields alone does not capture risk |
| Fields lacking purpose/owner | Where are governance gaps? | Complete metadata doesn’t prove runtime enforcement |
| Task completion rate skipping optionals | Are optionals truly optional? | Segment special edge cases separately |
| Raw fields replaced by status/aggregates | Is granularity shrinking? | Check derived outputs for re-identification |
| Requests blocked for unknown fields | Are clients over-sending? | Never log raw rejected values to count |
| Responses/events leaking unlisted fields | Is schema change causing drift? | Depends on monitoring coverage |
| Telemetry properties holding PII | Is analytics drifting out of purpose? | Inspect live SDK traffic |
| Overdue test/backup copies | Are lifecycles honored? | Cannot be inferred from primary DB alone |
| Default-granted raw/export privileges | Is least privilege holding? | Consider relationships and duration |
| Test pass rate with missing fields | Can the system tolerate omissions? | Does not replace business-need review |
| % of field changes reviewed | Is change governance active? | Avoid rubber-stamp reviews |
| Open exceptions | Where are bases still unclear? | Track owners and review dates |

Never optimize by **deleting the most fields** if doing so harms accuracy, accessibility, or safety. Measure **unneeded data eliminated** alongside **valid tasks succeeding**.

### 27.1. Metrics themselves are data processing

To measure how often users skip birth date, never send the actual birth date to analytics. When segmenting by cohorts, check for tiny groups or personal linkability. **Telemetry must obey the same minimization rules.**

## 28. Exceptions, legacy fields, and migrations

Many systems carry legacy excess fields. Switching defaults needs a roadmap, not just editing UI placeholders.

1. Inventory fields and all collection, read, storage, and sharing paths.
2. Identify fields lacking purpose or needed only on specific branches.
3. Record owner decisions and evaluate obligations/exceptions for existing data.
4. Remove prompts from UI or convert to progressive collection.
5. Update API contracts, deserializers, DTOs, validation, and services.
6. Block legacy clients, webhooks, and importers from writing retired fields.
7. Update events, exports, logs, analytics, dashboards, and vendor integrations.
8. Reconcile databases, caches, indexes, files, backups, and staging.
9. Handle historical data under approved lifecycles and conditions—never `DROP COLUMN` blindly.
10. Verify behavior across old and new schema versions, rollbacks, and restores.
11. Monitor remaining consumers to guide follow-up migrations.
12. Close findings only when **no invalid collection or emission persists** within tested scope.

### 28.1. Legacy clients

Older mobile apps may continue sending fields dropped from newer UIs. Policies must define **rejection or controlled stripping**, time-bounded backward compatibility if genuinely needed, and deprecation plans. Never let “backward compatibility” become an eternal license to overcollect.

### 28.2. Resilience when changing defaults

When changing defaults on critical workflows, roll out with monitoring, canaries, or fallbacks. If data must be kept for rare edge cases, **isolate the condition and owner** rather than making it universally required.

## 29. Typical mistakes

**Mistake 1: “Optional means private by default.”**  
An optional field can still be unneeded, prefilled, or forwarded elsewhere automatically.

**Mistake 2: “Hidden in UI means uncollected.”**  
APIs, middleware, SDKs, webhooks, and legacy clients can still transmit it.

**Mistake 3: “DB DEFAULT makes data valid.”**  
Defaults can fabricate false facts or baseless consent signals.

**Mistake 4: “Null, missing, false, and zero mean the same thing.”**  
Misreading them fabricates records, deletes wrongly, or triggers secondary purposes.

**Mistake 5: “Masking after transmission is safe.”**  
Plaintext already reached browsers/consumers and intermediate logs/caches.

**Mistake 6: “It’s encrypted, so collect everything for later.”**  
Encryption neither proves necessity nor authorizes new purposes.

**Mistake 7: “Internal roles can view all fields.”**  
Row, field, action, relationship, and purpose limits still apply.

**Mistake 8: “CSV export rights come with read rights.”**  
Exports create new copies, recipients, and lifecycles.

**Mistake 9: “One shared DTO keeps things consistent so it’s always better.”**  
Schema changes silently widen fields exposed to unrelated use cases.

**Mistake 10: “Removing from primary DB deletes everywhere.”**  
Caches, events, providers, exports, tests, backups, and downloads persist.

**Mistake 11: “Aggregates or tokens automatically mean Public.”**  
Linkability and inference still require assessment.

**Mistake 12: “Stripping all sensitive data protects users.”**  
Removing vital info from safety-critical workflows causes harm; design conditional solutions carefully.

## 30. End-to-end scenario: redesigning defaults for a retail app

A platform handles **registration, checkout, delivery, notifications, and reporting**. Current state:

- Registration asks `fullName`, `email`, `phone`, `birthDate`, `gender`, `homeAddress` even when unused by core features.
- `marketingUpdates` defaults to on, sharing one list with transactional emails.
- Checkout mandates `deliveryAddress` for both home delivery and store pickup.
- When users skip `secondaryPhone`, backend copies `primaryPhone`.
- `deliveryNote` has unlimited length.
- APIs bind `CustomerEntity` directly and return full objects.
- `OrderCreated` events carry raw profiles, payment refs, and free text to Notification, Shipping, and Analytics.
- APM logs raw requests on errors; staging uses production snapshots.
- A job exports full profiles to CSV for an internal dashboard.
- Notes, caches, logs, and documents share one flat retention period.
- ID photos are sent to an OCR vendor on upload even when no verification step is approved.

### 30.1. Issue-by-issue analysis

| Current state | Privacy-by-default flaw | Redesign |
|---|---|---|
| Asking extensive info at signup | Collects before need exists | Minimize fields per approved registration method |
| `marketingUpdates` pre-enabled | Enables secondary purpose by default | Separate purposes; choice mechanism fit for applicable conditions |
| `deliveryAddress` always required | Ignores workflow branch | Conditional on `DELIVERY`; uncollected on `PICKUP` |
| Copying `secondaryPhone` | Fabricates fake data | Leave absent without valid need and source |
| Unlimited free text | Captures excess sensitive info | Structured options, bounds, recipient/TTL controls |
| `CustomerEntity` as DTO | Over-posting and oversharing | Operation-specific DTOs and projections |
| Full `OrderCreated` to all consumers | Copies exceed purpose | Per-recipient event contracts |
| Raw APM logging | Shadow collection in observability | Metadata-only; configure/disable body capture |
| Full-profile CSV | Out-of-scope export | Purpose-fit aggregates/reports, field/row allowlists |
| Staging copies prod | Uncontrolled copies | Synthetic data; reviewed exceptions if needed |
| Uniform retention | Over-retains or mis-deletes | Lifecycles by field, copy, purpose, and obligations |
| OCR on every photo | Out-of-need sharing and storage | Process only in verified step with minimal inputs |

### 30.2. Minimal contract examples

**Signup** — when email contact channel is chosen:

~~~json
{
  "contactChannel": "EMAIL",
  "email": "demo@example.invalid"
}
~~~

Omits `birthDate`, `gender`, `homeAddress`, and ID documents. The email uses a synthetic example domain.

**Checkout PICKUP**:

~~~json
{
  "orderRef": "ORDER-DEMO-208",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "POINT-DEMO-009"
}
~~~

**Checkout DELIVERY**:

~~~json
{
  "orderRef": "ORDER-DEMO-209",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "ADDRESS-DEMO"
  }
}
~~~

**Notification event**:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-209",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

**Operations aggregate**:

~~~json
{
  "reportPeriod": "WEEK-DEMO-04",
  "regionCode": "REGION-DEMO",
  "totalOrders": 120,
  "lateOrders": 9
}
~~~

Each sample is valid only for its matching workflow, recipient, and authorization. For small cohorts, aggregates still require identifiability evaluation before sharing.

### 30.3. Advanced case: couriers needing offline data

Minimizing sharing does not ban all local caching. A courier may need destinations and contact channels for **assigned orders** even offline. Design controls:

- scope orders strictly to current assignments;
- cache only fields required for the route;
- protect on-device storage per threat model;
- exclude payment methods and unrelated customer histories;
- enforce TTL/cleanup at shift end or reassignment;
- exclude raw data from crash logs, debug telemetry, and exports;
- define workflows for lost devices or revoked assignments;
- provide safe fallbacks for essential tasks without connectivity.

This is **contextual minimization**, not blind cutting.

### 30.4. Transition plan

1. **Inventory** all fields and copies; classify sensitivity and record purposes.
2. Assign Required/Optional/Conditional/Derived/Do not collect per task.
3. Review signup, pickup, delivery, notification, shipping, and analytics separately.
4. Fix UIs, microcopy, validation, defaults, and prefill.
5. Split DTOs/JSON Schemas; block mass assignment and unknown fields.
6. Build server-side projections/masking by actor, row, field, and purpose.
7. Split event schemas per recipient; never serialize raw entities.
8. Trim logging/APM and fix error paths dumping payloads.
9. Shrink exports, narrow recipients, protect files and signed URLs.
10. Switch CI/staging to synthetic fixtures.
11. Verify lifecycles across DB/cache/events/logs/backups/OCR/exports; handle historical data per policy.
12. Test end-to-end and track remaining out-of-scope fields and copies.
13. Record owners, versions, decisions, and review triggers.

### 30.5. Acceptance criteria

- Default forms display only fields serving the active task.
- Users can skip optional fields and still complete core tasks.
- Server rejects or strips out-of-contract or out-of-branch fields.
- No fabricated dummy values generated for omitted personal fields.
- Secondary-purpose defaults respect processing conditions and proper choices.
- APIs/events/exports do not leak new fields when entities/schemas change.
- Recipients receive exact subsets; raw values stay out of logs and APM.
- Retention and deletion cover copies, with approved exceptions where needed.
- Raw/export/bulk permissions are never granted broadly by default.
- Special or safety-critical features remain operational under conditional design.
- Review outcomes include runtime evidence and clear unexamined-scope notes.

### 30.6. Self-check questions

1. How do privacy by design and privacy by default differ?
2. Why can a field labeled Optional still violate minimization?
3. Which layers can auto-collect extra data even when the UI hides a field?
4. When should conditionally required be used instead of required?
5. Why can prefilling sensitive info elevate risk?
6. Why are `false`, `0`, `null`, and missing not equivalent?
7. How can a DB `DEFAULT` fabricate a false consent signal?
8. Why are narrow DTOs and field projections better than returning full entities?
9. Is an event with few fields guaranteed minimal if sent for every customer?
10. Why does deleting a field from the primary DB not end its lifecycle?
11. When must a secondary-purpose option never be pre-enabled?
12. How do you prove minimal defaults across logs, events, tests, and backups?
13. Why shouldn’t a safety-critical field used rarely be removed solely for low usage?
14. What must be checked when schemas or analytics SDKs update?

## 31. Minimal default fields design checklist

Before approving a new flow or default change, verify:

- **Purpose:** task has a specific purpose, owner, and fitting processing conditions.
- **Necessity:** every field has justification; status/reference/aggregate/coarsened options tried first.
- **Workflow:** Required, Conditional, Optional, Derived, and Do not collect separated.
- **UI defaults:** no premature prompts, excess prefill, or coerced optionals.
- **Secondary purposes:** never auto-enabled beyond primary purpose; choice mechanisms assessed.
- **API ingress:** allowlists enforced; unknown and nested fields controlled.
- **Value semantics:** missing/null/false/zero/defaults distinguished on create and update.
- **DTOs:** no broad entities used for requests or responses.
- **Database:** no fabricated dummy values or retired columns kept needlessly.
- **Labels:** categories/classifications, provenance, and conflicts evaluated.
- **Access:** server-side role, tenant, case, action, and field/row authorization.
- **Responses:** never return info beyond recipient need.
- **Events:** producers minimize before egress; new subscribers reviewed.
- **Files:** PDF/image OCR/redaction accurate; CSV/XLSX free of hidden excess data.
- **Logs:** gateways, middleware, APM, and errors never auto-dump raw payloads.
- **Analytics:** minimal metrics; no personal values in labels.
- **Non-production:** synthetic fixtures; no default production copies.
- **Retention:** per-field and per-copy lifecycles, plus exceptions where warranted.
- **Deletion:** workflows cover caches, exports, providers, backups, and post-restore states.
- **Changes:** new schemas, flags, SDKs, recipients, and purposes trigger reviews.
- **Testing:** default untouched states, missing fields, extra fields, errors, and replays tested.
- **Evidence:** policy versions, owner decisions, and runtime proof recorded.

## 32. Summary

**Minimal default fields** turns Privacy by Design into an implementable, testable bar: under normal defaults, the system **prompts, accepts, generates, stores, returns, and shares only attributes essential to the defined task and purpose**. Branch-specific fields activate conditionally; what can be represented by statuses, reference IDs, or aggregates avoids copying raw values by default.

The practical chain runs: **define purpose → review field necessity → pick minimal UI defaults and API behavior → enforce allowlisted DTOs/schemas/projections → enforce field/record/recipient permissions → minimize events/logs/exports → govern retention, deletion, backups, and tests → verify and re-review on change**.

The target outcome is not just a tidy form, but a system delivering **privacy-protective defaults across every data tier**, supporting legitimate tasks smoothly without silently accumulating or spreading excess data—backed by concrete enforcement evidence and clear lifecycles.
