# Field Collection Minimized

## Learning Objectives

After the **Field Collection Minimized** lesson, learners will be able to:

- Explain the meaning of a **production readiness checklist** criterion: not merely having a document claiming data minimization, but **proving every collected field is necessary for an explicit purpose, collected at the right time for the right audience, and bounded right at the collection point**.
- Distinguish between **displayed fields**, **client-submitted fields**, **server-accepted fields**, **database-persisted fields**, **fields silently captured by SDKs/analytics/logs**, and **fields forwarded to third parties**; identify where real evidence of "minimized" actually resides.
- Build a **field inventory and purpose–field matrix** specifying business owner, category/classification, source, mandatory/optional status, necessity rationale, derived alternatives, tenant/recipient scope, retention, processing state, and review version.
- Distinguish fields **truly mandatory for functional operation**, fields **merely convenient for engineering**, fields **that should not be collected**, **conditional fields**, **fields derivable locally**, and **fields to be collected later** in the user journey.
- Practice reviewing web forms, mobile SDKs, Spring Boot APIs, GraphQL, events/messages, analytics trackers, support ticket attachments, unstructured text, third-party widgets, model prompts, and background telemetry to detect **over-collection and unintended side effects**.
- Design **server-side allowlists**, DTO validation, schema contracts, conditional fields, purpose checks, safe defaults, event schemas, and protections preventing clients from sending **mass-assignment/overposting** payloads that expand stored data.
- Build strategies for **collect later, derive rather than collect, optional instead of mandatory, aggregate where appropriate, minimize precision, and avoid free text** while preserving product usability and data quality.
- Evaluate connections to **data classification, purpose limitation, legal/privacy reviews, consent, retention, deletion, logging, backups, copies, test data, and sharing** without mistaking masking/encryption/retention for collection-time minimization.
- Author **YAML, JSON, SQL/PostgreSQL, Java/Spring Boot, and Mermaid** examples, design test cases/negative assertions, schema-diff gates, release criteria, and measurements to verify actual controls.
- Establish **field change governance**: new fields, SDK updates, vendor scripts, analytics events, or AI tools must not silently expand collected data after initial sign-off.
- Respond when over-collection is detected in production: identify data/scope/copies, contain exposure, adjust producers/servers, execute authorized retention/remediation/deletion, collect remediation evidence, and report verified scope accurately.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to **inventory and label data, define processing purposes, restrict collection/sharing, apply masking, retention, deletion, and protect logs, copies, and test data** throughout the entire lifecycle. The core checklist question is:

> **"For every field currently received or generated through collection activities, can the organization explain why that field is needed, prove it is collected only in necessary contexts, and confirm there are no excess collection paths across APIs/SDKs/analytics/logs/vendors?"**

**Note:** Field examples, label classifications, thresholds, and durations in this lesson are technical illustrations. Legal obligations, conditions for relying on consent, and retention durations depend on applicable laws, contracts, jurisdictions, and specific processing activities; consult privacy/legal teams and data owners per organizational policy. This content does not certify any specific production system as compliant.

## 1. What Does "Field Collection Minimized" Mean?

**Field minimization at the collection boundary** means every data field entering the system is collected only when there is a **valid, specific, demonstrable necessity/proportionality rationale**, within appropriate audience, precision, timing, and processing duration bounds.

Consider a delivery app address input screen:

- **Needed for delivery:** delivery address, delivery contact number per approved business operations.
- **Conditional:** house-finding instructions only when the recipient genuinely needs to add them.
- **Not needed by default:** date of birth, occupation, total income, advertising interests.
- **Derivable:** delivery zone derived from the address rather than asking the user to manually enter a duplicate zone code.
- **Deferrable:** invoicing details requested only when the user chooses to issue an invoice.
- **Avoid uncontrolled free text:** note fields can inadvertently receive sensitive information.

Minimization does not mean "delete every field" or "keep only one field." The goal is **never collecting beyond the real requirements of each processing activity** while backing decisions with technical and business evidence.

### 1.1. Collection Is More Than a Form

Fields can be collected through:

- HTTP bodies, query parameters, headers, and cookies.
- Mobile/web SDKs automatically capturing device IDs, location, and telemetry.
- Analytics autocapture and third-party pixels.
- OCR from document photos, email parsers, and file uploads.
- Event brokers/CDC/partner webhooks.
- Customer support/CRM imports.
- Database triggers and generated columns.
- Logging/tracing/error snapshots.
- AI chats/tool retrievals, prompts, and output captures.
- Browser storage, session replay, and client crash reports.

Inspecting only the UI form misses most of these paths.

### 1.2. Collection, Storage, and Sharing Are Distinct Gates

A field might be **sent to an API and ignored by the server**; it still traversed the network/gateway as payload bytes and may reside in logs. A field not stored in the DB yet captured by APM or sent to a vendor still constitutes collection/processing. Review the full path:

```text
User / device / vendor
    → client SDK and local state
    → network / CDN / API gateway
    → controller / serializer / validation
    → service / business rules
    → database / cache / queue
    → logs / APM / analytics / SaaS / AI
    → backup / export / derived data
```

**Enforce limits at every gate** and measure actual payloads/flows rather than checking only whether a DB column exists.

### 1.3. "Not Displayed" Does Not Mean "Not Collected"

Hidden HTML inputs, browser cookies, device fingerprinting scripts, GraphQL field selections, mobile permission declarations, and background events can collect data users never see on screen. Audits must verify source code, runtime traffic, and vendor configurations.

### 1.4. "Encrypted/Masked" Is Not Minimization

Encryption, masking, tokenization, or pseudonymization protects or partially obscures data, yet never justifies **why raw data had to be accepted in the first place**. If a feature does not need a date of birth, the better control is **not asking for and not accepting birth date**, rather than storing it encrypted.

## 2. Checklist Completion Maturity Levels

Avoid using a single `minimized=true` boolean across all data products. Use transparent states:

| State | Meaning | Can Mark Complete? |
|---|---|---|
| `NOT_REVIEWED` | No fields/flows reviewed yet | No |
| `INVENTORIED` | Known fields and sources listed | No |
| `NECESSITY_DOCUMENTED` | Purpose, rationale, and owner documented | No |
| `DESIGN_MINIMIZED` | Data contracts/DTOs/SDK configs reduced | No |
| `ENFORCED_IN_TEST` | Synthetic negative tests executed in scope | Does not prove prod by itself |
| `OBSERVED_IN_PRODUCTION_SCOPE` | Runtime evidence of actual collection reconciled | Can pass for that scope if other gates pass |
| `PARTIAL_GAPS_OPEN` | Some fields/sinks/copies unresolved | Not a full PASS |
| `EXCEPTION_ACCEPTED_WITH_EXPIRY` | Residual risk accepted by proper authority | Does not mean minimization achieved |
| `UNVERIFIED_SOURCE` | Could not inspect a required source | No |
| `VERIFIED_IN_SCOPE` | All required criteria met for scope, time, and version | Yes, without extrapolating org-wide |

### 2.1. Minimum Criteria to Sign Off the Check

For a specific data product/release/version:
1. A complete field inventory exists across known collection boundaries.
2. Each field has a necessity/purpose statement and a named owner.
3. Unnecessary or premature fields are removed or deferred.
4. Conditional/optional rules are enforced server-side.
5. No hidden automatic collection exists outside contracts, or separate findings are recorded.
6. Identifiers/granularity and free text are reasonably bounded.
7. Client/API/SDK/analytics/partner payloads are verified.
8. Safe logging/observability retains no unnecessary raw copies.
9. Schema/API/SDK drift triggers are configured and tested.
10. Evidence, owner, limitations, and next re-review date are recorded.

### 2.2. Checklists Do Not Replace Legal/Purpose Approval

A field may be technically necessary for a feature yet still carry distinct requirements for lawful processing, notices, rights, or sensitive data. Engineering proves technical necessity; business/data owners and privacy/legal teams decide under their authority. **Necessity is an independent prerequisite**, not equivalent to ticking a consent box.

### 2.3. Both Positive and Negative Evidence Are Required

- **Positive:** When delivery is selected, the server accepts the approved address/contact fields.
- **Negative:** When browsing the catalog, neither birth date nor address is sent.
- **Negative:** When invoicing is not requested, no tax/billing data is collected.
- **Negative:** An SDK upgrade does not silently begin collecting an advertising ID.
- **Negative:** Extra JSON fields are never mass-assigned and never appear in logs.

A single passing submission test does not prove the absence of over-collection.

## 3. Field Inventory: The Smallest Unit of Assessment

### 3.1. Inventory Template

| Attribute | Question |
|---|---|
| `data_product_ref` | Which data product/activity owns this data? |
| `field_path` | Exact path, including nested/array keys? |
| `source_ref` | User, device, SDK, vendor, derived, or auto-capture? |
| `business_owner` | Who attests to necessity? |
| `purpose_ref` | Which specific purpose requires this field? |
| `necessity_ref` | Which task breaks or fails without this field? |
| `required_when` | Under what condition is it mandatory? |
| `sensitivity/classification` | Personal/contact/credential/financial/derived/unknown? |
| `precision/granularity` | Exact value or zone/bucket/pseudonym? |
| `collection_time` | Registration, checkout, support ticket, invoice request? |
| `recipient_scope` | Which services/operators/vendors require it? |
| `retention_ref` | When does retention start/end, and what exceptions apply? |
| `sink_paths` | DB, logs, APM, queues, caches, backups, BI, SaaS? |
| `alternatives` | Derive/aggregate/calculate-later/local processing? |
| `review_evidence` | Tests, mappings/versions, owner decisions, runtime events? |
| `state` | Required/conditional/remove/unknown/exception? |

### 3.2. Field-by-Field Example

| Field | Feature | Decision | Rationale |
|---|---|---|---|
| `recipient_name` | Delivery | CONDITIONAL/REQUIRED per flow | Address the right recipient |
| `delivery_address` | Physical delivery | REQUIRED at delivery checkout | Unneeded while browsing products |
| `recipient_phone` | Delivery contact | CONDITIONAL per operating model | Contact relay may be an option depending on system |
| `user_birth_date` | Standard delivery | REMOVE | No necessity proven |
| `preferred_ad_category` | Checkout | REMOVE | Does not serve checkout |
| `invoice_tax_id` | Invoice request | COLLECT_LATER_CONDITIONAL | Only when invoice issuance is requested |
| `device_ad_id` | App open | REMOVE without justified purpose | SDK must not auto-collect |
| `route_zone` | Delivery fee calc | DERIVE_IF_POSSIBLE | Avoid duplicate user field |
| `delivery_note` | Delivery instructions | OPTIONAL_WITH_GUARDS | Free text risks sensitive entries |
| `request_raw_body` | Error debugging | DO_NOT_COLLECT_BY_DEFAULT | Use reason/trace metadata |

**Note:** This table illustrates hypothetical choices and does not claim every delivery service needs or excludes any specific field.

### 3.3. Canonicalize Field Paths

Avoid generic `address` entries when the real data contains:
- `delivery.address.street`.
- `billing.address.street`.
- `profile.known_addresses[*].street`.
- `analytics.address_search_text`.
- `debug.raw_payload.address`.

These paths differ in purpose, audience, retention, and copy spread.

### 3.4. Do Not Ignore Auto-Generated or Default Fields

Frameworks/DBs/SDKs may emit `user_agent`, `client_ip`, `device_id`, `session_id`, `referrer`, `location_accuracy`, `created_by`, and `event_properties`. Inventory them whenever captured, persisted, or shared, even if absent from forms.

### 3.5. Unknown Must Not Mean Unnecessary

Fields of unknown meaning must neither be deleted blindly (breaking business logic) nor kept indefinitely. Mark `NECESSITY_UNKNOWN`; require owner verification, access restrictions while pending, and risk-based release gates.

## 4. Purpose–Field Matrix: Proving Necessity

### 4.1. Purpose Must Be Specific

"Improve user experience," "analytics," or "future development" is too vague to justify collecting sensitive fields. A solid purpose statement specifies:
- User activity/action.
- Input data and output.
- Actor/service/recipient.
- Triggering conditions.
- What breaks functionally without the field.
- Whether a lower-data alternative exists.
- When it ceases to be needed.

### 4.2. Multi-Purpose Usage Matrix

| Field | Account Registration | Delivery | Invoicing | Support | Aggregate Analytics |
|---|---|---|---|---|---|
| Email | MAY_REQUIRE per login design | Not by default | Conditional | Case contact channel | Never raw |
| Phone number | Conditional | Conditional | Not by default | Case-specific | Never raw |
| Delivery address | No | When placing delivery | Insufficient for billing | Only when case-relevant | Regional aggregate only if needed |
| Tax ID | No | No | Conditional | Invoice cases only | Never raw |
| Device advertising ID | Not by default | No | No | No | Only if purpose review genuinely justifies |
| Support note | No | Not by default | No | When case opened | Restricted, avoid raw |
| Delivery zone | No | Derivable | No | Case-dependent | Aggregation |
| Payment token | No | Relevant payment integration only | Do not reuse as Tax ID | Not by default | No |

### 4.3. Multi-Purpose Fields Cannot Be Repurposed Freely

If an email is collected for transactional notifications, reusing it for marketing, AI training, or third-party analytics is a **separate processing activity** requiring purpose, legal, and recipient review. "Already collected" is not a necessity rationale.

### 4.4. Mandatory for Code ≠ Mandatory for Users

A library requiring `user.birthDate` does not mean the business needs birth dates; refactor the schema/library or use appropriate derived/non-personal defaults if unnecessary. Never force users to supply sensitive information merely to satisfy poorly minimized code.

### 4.5. Rationales Can Expire

A field once required by an old provider may be unused by the replacement provider. Re-review whenever vendors, user journeys, schemas, or feature flags change. Never keep a field permanently because of a years-old Jira ticket.

## 5. Classifying Keep, Remove, Defer, or Derive Decisions

### 5.1. Decision Taxonomy

| Decision | When Applied | Example |
|---|---|---|
| `REQUIRED_IN_CONTEXT` | Current function fails without this field | Address for home delivery order |
| `CONDITIONAL_REQUIRED` | Only on a real business branch | Tax ID when invoice requested |
| `OPTIONAL_USER_CHOICE` | Never coerced to use core service | Optional note |
| `DERIVE_AT_USE_TIME` | Inferred from less sensitive input | Zone from postal code |
| `COLLECT_LATER` | Needed only at a later step | Shipping address after selecting delivery |
| `COARSEN_AT_SOURCE` | Approximation suffices | Region instead of exact GPS |
| `LOCAL_ONLY` | Processed on-device, never sent unless needed | UI language setting |
| `REMOVE` | Necessity unproven | Birthday on a catalog view form |
| `REVIEW_UNKNOWN` | Missing evidence/owner | Opaque SDK field |
| `EXCEPTION_REQUIRES_REVIEW` | Residual risk with special necessity | Production fraud signals |

### 5.2. Prefer Removal Before Masking

If a field is unnecessary, **do not ask, do not transmit, do not store**. If only partial fidelity is needed, collect coarser data. Apply masking/encryption/access/retention only when collection is unavoidable.

### 5.3. Deriving Must Not Spawn Unmanaged Shadow Data

Deriving a zone from an address and keeping both the full address and the zone indefinitely "for convenience" increases copy sprawl; evaluate computing the zone at use time or dropping unneeded details. Derived fields still carry classification, retention, and copy obligations.

### 5.4. Collect-Later Must Not Disguise Over-Collection

Asking for birth date on page two is no more justified than asking at registration. **Timing is only one dimension**; it still requires distinct necessity, notice, and privacy review.

### 5.5. Minimize Precision

Examples:
- Demand forecasting needing only **province/city** does not need exact GPS coordinates.
- A reviewed feature needing only an **age bracket** may not need an exact birth date.
- Needing only a **verified status** from a trusted service removes the need to store raw ID documents.
- Passing a **delivery token** to a partner avoids sending full account profiles.

Coarsening must still be tested for accuracy/utility and inference risks; small geographic buckets can still identify individuals when combined.

## 6. Collection Boundary: Inspecting Every Entry Point

### 6.1. Collection Data-Flow Diagram

```mermaid
flowchart TD
    A[User and device] --> B[Web/mobile form and SDK]
    C[Partner webhook / imported file] --> D[API gateway]
    B --> D
    D --> E[Trusted server-side field allowlist]
    E --> F[Context, purpose, tenant and permission checks]
    F --> G[Validated minimal DTO]
    G --> H[(Primary data store)]
    G --> I[Approved event projection]
    H --> J[Retention and deletion controls]
    I --> K[Approved downstream service / processor]
    D --> L[Safe metadata-only gateway telemetry]
    E --> M[Reject/ignore unexpected fields per contract]
    N[Field catalog, purpose registry, test evidence] -.-> E
    N -.-> F
    O[Data owner, security and privacy review] -.-> N
```

### 6.2. Capture Can Happen Before Server Validation

CDNs/WAFs/API gateways already receive HTTP bytes and may log request bodies, query parameters, and headers before application code rejects them. Server validation alone does not protect the entire collection path. Audit **pre-ingress**, SDKs, and logs.

### 6.3. Allowlists Must Be Per-Operation

`POST /checkout` needs different fields than `POST /support/case`; a global 80-field `CustomerEntity` must never serve as the request DTO across endpoints. Contracts require versioning and explicit allowed fields per purpose.

### 6.4. Missing vs Null vs Empty

- **Absent** field: not collected.
- **Null** field: client still transmitted the key, possibly signaling deletion or optional unset.
- **Empty string**: meaningless payload value still passing through logs.
- **Default-generated**: SDK/form auto-populates and transmits despite zero user input.

Design clear semantics so users are never forced into placeholder PII and apps never silently transmit defaults.

### 6.5. "Server Ignores It" Fails While Raw Data Crosses the Wire

If the frontend sends `date_of_birth` and the backend silently drops it, upstream logs and network processors may still capture it. Fix producers, serializers, third-party scripts, and ingress sanitization together.

## 7. Form UX and Conditional Collection

### 7.1. Progressive Disclosure

Good pattern:
- Browsing products: request no delivery details.
- Selecting home delivery: show required address fields.
- Selecting store pickup: omit home address fields.
- Requesting an invoice: collect required billing details.
- Opening a support case: ask only case-relevant details; avoid exposing or re-collecting full history.
- Marketing opt-in: keep separate from core checkout.

### 7.2. Do Not Mark Fields Mandatory Out of Convenience

`company_name` may be mandatory only for verified business accounts. Forcing everyone to type "N/A" wastes UX and degrades data quality.

### 7.3. Autofill and Browser Side Effects

Browser autofill can populate fields unintended by the user. Read values only when the field is actively displayed and part of the current transaction. Never collect hidden browser-autofilled inputs. Test password manager and autofill behavior where applicable.

### 7.4. An "Other Notes" Box Is Not a Shield

Free text creates an uncontrolled ingestion channel. Provide clear scope guidance (e.g., do not enter payment details), enforce length bounds, classify/scan with awareness of detector limits, block secrets, and validate genuine necessity without promising 100% sensitive-text detection.

### 7.5. Prefer Selections Over Free Text

For delivery scheduling:
- Dropdowns of sufficient delivery windows instead of open-ended narratives.
- Structured support reason codes instead of asking users to write their life story.
- Opt-in additional details only when genuinely required.
- Restrict attachments; enable uploads only for explicit case types.

### 7.6. Accessibility and Personalization

Never sacrifice accessibility. Accepting accessibility preferences to tailor UI rendering can be justified, whereas using them to build an unrequested detailed medical profile is excessive. Define the minimum needed to serve the experience.

## 8. Mobile/Web SDKs and Auto-Captured Hidden Fields

### 8.1. Frequently Overlooked Capture

Default SDKs can transmit:
- Device model, OS version, device IDs.
- Advertising identifiers/cross-app tracking IDs.
- Precise location and location accuracy.
- IP address, user-agent, referrer.
- Screen navigation and button clicks.
- Crash stack traces and memory snapshots.
- User inputs inside session replay.
- SDK-inferred attributes and contact lists.
- Network/third-party tags.
- App install source and push tokens.

Sensitivity and obligations depend on dataset/context. Never assume technical metadata cannot identify individuals.

### 8.2. SDK Review Checklist

- Vendor SDK, version, and active data collection settings?
- Is auto-capture enabled by default?
- Which device permissions are declared or requested?
- Which event properties are transmitted?
- Is PII redaction/filtering applied before SDK egress?
- Are different regions/processors/subprocessors involved?
- Does it initialize only when the approved purpose/feature runs?
- Is the advertising ID excluded from core functional paths?
- Does session replay mask inputs and align with consent/notice requirements?
- Did an SDK upgrade alter default payloads?

### 8.3. Test Actual Network Payloads

Use synthetic profiles/fixtures in approved isolated interception tests to verify exact outbound fields to SDK/vendor endpoints. Never route real user data through unapproved proxies/scanners. Inspect client configurations, device permissions, and server-side vendor receipts where permitted.

### 8.4. SDK "Disable Tracking" Rarely Stops All Metadata

Opting out may disable marketing analytics while crash diagnostics continue transmitting events. Each flow has independent purposes and semantics; inspect actual SDK modules instead of trusting one master flag.

### 8.5. Third-Party Web Widgets

Embedded chat, maps, social pixels, ads/captcha/payment widgets can read cookies, headers, URLs, and DOM contents. Enable them only after reviewing necessity/purpose/recipients, sanitizing URL/query data, and restricting script capabilities rather than waiting until backend DB writes.

## 9. API/DTO Design and Mass Assignment (Overposting)

### 9.1. Entity-Binding Anti-Pattern

Spring Boot controller example:

```java
// Anti-pattern: illustration only.
@PostMapping("/checkout")
public ResponseEntity<?> checkout(@RequestBody CustomerEntity body) {
    // CustomerEntity may contain birthDate, loyaltyProfile,
    // marketingSegment, internalRiskScore, adminFlags, etc.
    return service.save(body);
}
```

Risks: clients submit unrendered fields; serializers bind them automatically; updates/patches overwrite attributes outside the purpose. **Never bind persistence entities directly as request contracts.**

### 9.2. Purpose-Dedicated Request DTOs

```java
public record DeliveryCheckoutRequest(
    String deliveryMethod,
    String recipientName,
    String deliveryAddress,
    String recipientPhone
) {}
```

This is a minimal structural frame; real endpoints require conditional rules, validation, and proper handling of sensitive data.

### 9.3. Unknown Fields: Reject or Ignore?

- **Reject:** catches client/SDK/schema drift early; strong option for sensitive APIs.
- **Ignore:** preserves backward compatibility in some cases, yet requires field-name-only telemetry (no raw values), upstream log minimization, and strict protection against accidental persistence.
- **Quarantine:** useful when ingesting vendor/unstructured payloads with risky unknowns without publishing/forwarding downstream.

**There is no single universal answer**; choose per compatibility/risk posture and test end-to-end.

### 9.4. Partial Updates

`PATCH /profile` accepting a dynamic map must never write arbitrary JSON paths. Enforce per-actor/per-operation field allowlists; distinguish absent, null, delete, and update; never trust caller-supplied `purpose=approved` flags.

### 9.5. Versioned Contracts

A newly added producer field can slip into storage if a target uses generic JSON serialization. Block surprises using schema diffs, API contract tests, and release reviews across both producers and consumers rather than just one endpoint.

## 10. Data Contracts and Policy-as-Code for Field Minimization

### 10.1. Sample Field Contract

```yaml
contract_ref: DELIVERY_CHECKOUT_COLLECTION_V3
state: ILLUSTRATIVE_ONLY
owner_ref: shipping_data_owner
service_ref: checkout_service
endpoint_ref: POST_CHECKOUT_DELIVERY
purpose_ref: DELIVERY_FULFILLMENT
classification_policy_ref: CLASSIFICATION_V4
context:
  trigger: USER_SELECTS_HOME_DELIVERY
  tenant_scope: SERVER_VERIFIED
  allowed_client_versions: REVIEWED_VERSIONS
fields:
  - path: delivery_method
    decision: REQUIRED_IN_CONTEXT
    category: OPERATIONS
  - path: recipient_name
    decision: CONDITIONAL_REQUIRED
    when: HOME_DELIVERY
    category: PERSONAL_CONTACT
  - path: delivery_address
    decision: CONDITIONAL_REQUIRED
    when: HOME_DELIVERY
    category: PERSONAL_ADDRESS
  - path: recipient_phone
    decision: CONDITIONAL_REQUIRED
    when: CONTACT_METHOD_REQUIRES_PHONE
    category: PERSONAL_CONTACT
  - path: invoice_tax_id
    decision: COLLECT_LATER
    when: USER_REQUESTS_INVOICE
    category: FINANCIAL_BUSINESS_IDENTIFIER
  - path: device_advertising_id
    decision: REMOVE
  - path: birth_date
    decision: REMOVE
unstructured_field_policy:
  delivery_note:
    max_length: REVIEWED_BOUND
    purpose: DELIVERY_INSTRUCTIONS_ONLY
    prohibited_content_guidance: true
server:
  field_allowlist_by_context: true
  unknown_field_behavior: REJECT_WITH_SAFE_REASON
  prohibit_mass_assignment: true
  source_side_validation: true
  log_raw_request_body: false
downstream:
  carrier_projection_ref: ASSIGNED_SHIPMENT_ONLY
  logging_ref: SAFE_AUDIT_V2
  retention_ref: REVIEWED_DELIVERY_RETENTION
  copy_inventory_ref: SHIPPING_DATA_FLOW_V3
evidence:
  expected_negative_tests:
    - NO_BIRTH_DATE_ON_CHECKOUT
    - NO_AD_ID_ON_CORE_FLOW
    - INVOICE_DATA_ONLY_WHEN_REQUESTED
    - REJECT_UNKNOWN_SENSITIVE_FIELDS
    - NO_RAW_BODY_IN_LOGS
```

This sample is a logical policy—it does not execute on its own inside Spring Boot, IAM, or SDKs. `REVIEWED_BOUND` must be replaced by concrete configuration/validation, never left as a literal placeholder in production.

### 10.2. Field Allowlists by Purpose and State

Avoid flat `field → allowed` maps; map **field × purpose × actor × transaction state × recipient × version** where needed. A field appropriate during identity verification may be inappropriate in a marketing view inside the very same service.

### 10.3. Source of Truth and Authority

Data owners verify business necessity; privacy/legal teams assess requirements where applicable; engineering implements; security verifies data classes/controls; QA/assurance tests. Never let request bodies self-declare `approved_purpose=true` to bypass controls.

### 10.4. Policy Drift

- Schema adds a field.
- SDK update adds a device ID.
- Vendor alters default event properties.
- New partner endpoint receives an expanded DTO.
- Feature flag turns on broad data capture across sessions.
- Server debug mode logs headers/payloads.
- New AI tool receives full conversation history.

Any of these can shift a checklist from PASS to `REVIEW_REQUIRED`.

## 11. Spring Boot: Enforcing Field Minimization Server-Side

### 11.1. Never Trust UI Field Hiding

Legacy or malicious clients can transmit fields hidden in the current UI. The server must enforce **actor, tenant, business state, purpose, and field set**, and never serialize whole entities.

### 11.2. Contextual Request DTO and Validation Example

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ShippingRequest(
    @NotBlank String method,
    String recipientName,
    String deliveryAddress,
    String recipientPhone,
    @Size(max = 300) String deliveryNote
) {}

public enum ShippingMethod {
    HOME_DELIVERY, PICKUP
}
```

`@NotBlank` appears only on `method` for illustration: rules dictating which fields are mandatory under which conditions must be enforced in service-layer validators after authenticating purpose/state, not via static annotations alone.

### 11.3. Context Validator

```java
public void validateForPurpose(
    ShippingRequest req,
    ShippingMethod method,
    TrustedCheckoutContext ctx
) {
    if (!ctx.hasApprovedPurpose("DELIVERY_FULFILLMENT")) {
        throw new AccessDeniedException("PURPOSE_NOT_ALLOWED");
    }
    if (!ctx.tenantScopedAndAuthorized()) {
        throw new AccessDeniedException("TENANT_SCOPE_DENIED");
    }

    if (method == ShippingMethod.HOME_DELIVERY) {
        requirePresent(req.recipientName(), "recipientName");
        requirePresent(req.deliveryAddress(), "deliveryAddress");
    } else if (method == ShippingMethod.PICKUP) {
        rejectIfPresent(req.deliveryAddress(), "UNNEEDED_ADDRESS");
        rejectIfPresent(req.recipientPhone(), "UNNEEDED_PHONE");
        rejectIfPresent(req.deliveryNote(), "UNNEEDED_NOTE");
    }
}
```

This is pseudocode: `TrustedCheckoutContext`, helper methods, and identity/policy sources are unimplemented. `method` must also derive from a validated enum with no whitespace/unrecognized bypasses like `"HOME_DELIVERY "`. Phone rules depend on approved contact-flow policies and must not assume every delivery requires a phone number.

### 11.4. Blocking Unknown JSON Keys

Jackson allows per-DTO strict deserialization, for example:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = false)
public record ApprovedCheckoutPayload(
    String method,
    String address,
    String recipient
) {}
```

**Technical Note:** The annotation expresses `ignoreUnknown=false` **without guaranteeing rejection** if the application's `ObjectMapper` disables `FAIL_ON_UNKNOWN_PROPERTIES` globally (behavior varies by configuration). Configure the `ObjectMapper` appropriately for the endpoint, **write integration tests submitting uncontracted fields**, and inspect both HTTP responses and logs. Where backward compatibility is needed for unknown fields, prefer explicit allowlists and property validation rather than a global switch that breaks unrelated clients.

### 11.5. Never Auto-Copy Requests Into Entities

Avoid `BeanUtils.copyProperties(request, entity)` or reflection-based full-key mapping when DTOs and entities overlap. Explicitly assign only approved fields so clients can never overwrite `internalRiskScore`, `isAdmin`, `customerSegment`, or legal metadata.

### 11.6. Audit Decisions Without Logging Raw Requests

```json
{
  "event_type": "collection_policy_decision",
  "event_ref": "FIELD-MIN-TEST-007",
  "endpoint_ref": "CHECKOUT_DELIVERY_V3",
  "purpose_ref": "DELIVERY_FULFILLMENT",
  "actor_class": "CUSTOMER",
  "tenant_scope_ref": "TEST-TENANT-A",
  "schema_version": "CHECKOUT_V3",
  "policy_version": "FIELD_MIN_V4",
  "decision": "REJECT",
  "reason_code": "UNNEEDED_FIELD_FOR_PICKUP",
  "field_paths": ["delivery_address"],
  "observed_at": "2026-11-30T08:00:00Z"
}
```

The sample event omits addresses, emails, phones, and raw JSON. Even field-path names can expose internal schemas; restrict audit viewers and retention.

### 11.7. Keep Error Responses Minimal Too

Never echo `rejectedValue` containing PII in validation errors, especially when clients submit unexpected sensitive fields. Return standardized error codes, allowlisted field paths, correlation refs, and safe guidance.

## 12. PostgreSQL: Analyzing Field Collection via Schema and Evidence

### 12.1. Column Presence Does Not Prove Necessity

A table column shows schema structure, not whether sources/clients transmit it or whether the purpose remains valid. SQL schema inspection is **one inventory input** that must be combined with API/event/SDK/runtime flow analysis.

### 12.2. Sample Metadata DDL

```sql
-- Conceptual governance register; not production-ready compliance engine.
CREATE TABLE field_collection_contract (
    contract_ref text NOT NULL,
    schema_version text NOT NULL,
    field_path text NOT NULL,
    purpose_ref text NOT NULL,
    collection_decision text NOT NULL,
    conditional_rule_ref text,
    necessity_evidence_ref text,
    business_owner_ref text NOT NULL,
    classification_ref text,
    review_state text NOT NULL,
    reviewed_at timestamptz,
    PRIMARY KEY (contract_ref, schema_version, field_path, purpose_ref)
);

CREATE TABLE observed_collection_fields (
    observation_ref text PRIMARY KEY,
    contract_ref text NOT NULL,
    schema_version text NOT NULL,
    field_path text NOT NULL,
    operation_ref text NOT NULL,
    data_origin_ref text NOT NULL,
    observed_at timestamptz NOT NULL
);
```

`observed_collection_fields` must store only metadata/refs from a safe observation pipeline—never raw values. Writers require strict authorization, and metadata itself can be sensitive.

### 12.3. Query to Detect Observed Fields Lacking Contracts

```sql
SELECT DISTINCT
    o.contract_ref,
    o.schema_version,
    o.field_path,
    o.operation_ref
FROM observed_collection_fields o
LEFT JOIN field_collection_contract c
  ON c.contract_ref = o.contract_ref
 AND c.schema_version = o.schema_version
 AND c.field_path = o.field_path
 AND c.purpose_ref = :purpose_ref
WHERE o.contract_ref = :contract_ref
  AND o.schema_version = :schema_version
  AND c.field_path IS NULL;
```

This finds **unmapped observed fields** within the observer's coverage scope. It cannot guarantee hidden request bodies are absent if telemetry already stripped keys or scanners lacked access.

### 12.4. Query for Fields Lacking Current Necessity Evidence

```sql
SELECT
    contract_ref,
    schema_version,
    field_path,
    purpose_ref,
    collection_decision,
    review_state
FROM field_collection_contract
WHERE contract_ref = :contract_ref
  AND schema_version = :schema_version
  AND collection_decision NOT IN ('REMOVE', 'DO_NOT_COLLECT')
  AND (
      necessity_evidence_ref IS NULL
      OR review_state <> 'VERIFIED_CURRENT'
  );
```

These are **finding candidates**, not conclusive proof a field is unneeded: an owner may simply have failed to update the registry for a valid requirement. Even so, an evidence gap cannot be marked PASS.

### 12.5. Avoid Querying Raw PII Just to Audit

Do not run `SELECT * FROM customers LIMIT 100` and hand a CSV to reviewers to check schema contents. Rely on metadata/schemas, synthetic canaries, safe request field-path traces, and scoped verification.

### 12.6. Nested Documents Stay Hidden From Column Listings

A single `payload jsonb` column can hide dozens of keys. Catalogs/contracts must track nested paths and schema-registry/producer contracts; never assume a single `payload` column means one field is collected.

## 13. Event Schemas and Message-Driven Collection

### 13.1. Producer Payloads Often Exceed Consumer Need

An `OrderCreated` event serializing an entire `OrderEntity` may broadcast phone numbers, addresses, payment metadata, and support notes even though the inventory service needs only `order_ref` and `item_count`. Event buses act as **copy amplifiers**; minimization must begin at the producer.

### 13.2. Minimal Domain Event

```json
{
  "event_type": "shipment_dispatch_requested",
  "event_version": 3,
  "event_ref": "EVT-TEST-0008",
  "shipment_ref": "SHIP-TEST-0008",
  "assigned_carrier_ref": "CARRIER-TEST-A",
  "delivery_zone_ref": "ZONE-TEST-1"
}
```

If a carrier genuinely needs contact details, provide a **purpose-scoped controlled lookup/projection** instead of broadcasting raw customer profiles across a wide topic.

### 13.3. Event Before-Images and CDC

CDC streams may emit full row before/after images; fields omitted from application event contracts can still leak through database change replication. Inspect DB logs/change streams, topics, consumer ACLs, DLQs, retention, and transforms. Reducing REST DTOs alone does not minimize all collected/distributed fields.

### 13.4. Schema Registries and Unknown Properties

When a producer adds a field:
- Run schema diffs and classification.
- Attach purpose/consumer necessity.
- Never auto-append to all events or warehouses.
- Validate backward/forward compatibility.
- Protect historical versions.
- Inspect logs, DLQs, and retries.

### 13.5. Consumer Filtering Does Not Justify Oversized Producer Events

If a consumer drops sensitive fields after receipt, the broker already transported and potentially retained them. Prefer **pre-publish field projection** or split topics/consumer scopes by necessity.

### 13.6. Idempotency and Traceability Do Not Need Personal IDs in Keys

Use opaque event IDs, scoped identifiers, and correlation refs; avoid using emails or phone numbers as Kafka keys or metric labels. Opaque IDs can still link to individuals inside the system, so apply appropriate access and retention controls.

## 14. Analytics, Product Telemetry, and Session Replay

### 14.1. Event Tracking Plans Must Map Purpose and Fields

A `CheckoutStarted` event may only need:
- Event ref/time bucket.
- Product category/flow variant.
- Experiment group (when reviewed).
- Error/success code.
- Coarse device class.

It does not need customer email, phone, full basket contents, shipping address, precise location, or session replay keystrokes by default.

### 14.2. Autocapture Drives Over-Collection

Web/mobile analytics SDKs often auto-capture DOM text, form inputs, query parameters, or custom properties. Disable/scope autocapture and enforce property-level filtering per provider capabilities; verify actual payloads with synthetic markers.

### 14.3. High-Cardinality Labels Can Leak PII

Prometheus labels like `customer_email`, `phone`, `device_id`, or `session_token` create exposure risks while breaking cardinality limits. Use stable low-cardinality operation/error labels, including `tenant_ref` only when policy/aggregation allows without exposing raw identity.

### 14.4. Session Replay

Replay tools can record keystrokes, screenshots, DOM trees, passwords, payment fields, and account details. Ensure:
- Necessity is proven rather than enabled by default.
- Pre-transmission masking/redaction where supported by the vendor.
- Field/element exclusions and consent/notice alignment.
- Route/domain-level disablement on sensitive screens.
- Verified TTL/recipient/permission enforcement.
- Testing with fake secret/PII sentinels.
- Never assume `mask inputs` covers free text or attachments outside form inputs.

### 14.5. Experimentation and A/B Tests

A/B tests need group assignment and outcomes, not every user attribute. Minimize via aggregated metrics and scoped cohort tags; guard against tiny-cohort inference. Whenever marketing events link back to user identities, perform a separate purpose review.

### 14.6. Disabling Analytics Must Not Break Core Flows

A checkout form must never require marketing consent to submit an order. Technically decouple core order processing from optional analytics/marketing SDKs according to authorized privacy design.

## 15. Free Text, File Uploads, OCR, and Multimodal Fields

### 15.1. Free Text Aggregates Arbitrary Data Types

A `support.description` field can receive health conditions, home addresses, passwords, bank numbers, full card numbers, and customer names. Labeling it `INTERNAL_TEXT` by column name is insufficient.

### 15.2. Replacing Free Text With Structured Options

When asking only "why did delivery fail?", using codes like `CUSTOMER_UNAVAILABLE` or `ADDRESS_NOT_FOUND` plus optional bounded details reduces over-collection. Ensure genuine exceptions remain supported, accessible, and never force excessive user narration.

### 15.3. File Uploads

Control file types, sizes, and purposes:
- Request invoices only for billing/document claims.
- Do not ask for ID document photos where identity verification is unnecessary.
- Strip/handle EXIF/location/author metadata per purpose.
- Quarantine/scan unstructured files inside approved environments.
- Never send full attachments to external AI OCR/vendors without approval.
- Track TTL/copy inventories across raw files, extracted text, and thumbnails.

### 15.4. OCR / AI Extraction

Extraction may read dozens of fields from a document when the business needs only one outcome. **Source-side extraction minimization** or selective processing prevents retaining raw documents and unneeded extracted fields, subject to obligations and controls. External OCR vendors may still receive full files; evaluate recipient necessity/paths.

### 15.5. Avoid Spawning Secondary Copies in Error Handlers

Parse failures must never log whole PDFs/bodies, stack traces with raw text, or filenames bearing user identities. Log safe statuses, reason codes, and opaque object refs; keep forensic samples under approval, bounded retention, and audit.

### 15.6. Data Categories Can Remain UNKNOWN

When parsers cannot classify file contents, never default to Public or allow broad downstream sharing. Mark `UNSTRUCTURED_REVIEW_REQUIRED` under restricted quarantine with owner, deadline, and decision tracking.

## 16. Third-Party Scripts, Vendors, and Data Processors

### 16.1. "Vendor Requests This Field" Is Insufficient

A notification processor receiving `full_name`, `email`, `phone`, and `address` when sending an email-only alert is over-sharing. Data owners must verify **fields strictly needed for the processor's operation**, never treating a vendor's maximum API schema as an approved contract.

### 16.2. Source-Side Field Projections

```text
Source customer/order profile:
  id, name, email, phone, addresses, payment_reference,
  history, support_notes, preferences, marketing_tags

Approved carrier delivery projection:
  shipment_ref, assigned_carrier_ref,
  address/contact details justified for assigned delivery

Approved KPI projection:
  week, region bucket, shipment_count, outcome_stats
```

Carriers must not receive full customer profiles simply because the source app stores them. KPIs do not require row-level identity; evaluate small-cohort inference and aggregate risks.

### 16.3. Vendor SDKs as Collection Sources

Third-party fraud, ads, or analytics widgets can read device fingerprints, cookies, and behavior. Review actual transmitted fields, retention, subprocessors, server configs, on-device capture, policy updates, and purpose. Never rely on a generic public privacy policy to infer product-specific behavior.

### 16.4. Send-vs-ACK Semantics

An API log reading "vendor accepted payload" proves boundary transmission, not that the vendor stores only a subset or deletes all copies. Producer/transfer minimization can be verified directly; downstream vendor internals require assurance and explicit unknowns.

### 16.5. New Versions and Subprocessors

Changes in recipients, providers, regions, or schemas can expand field capture. Require change requests, contract/projection regression tests, synthetic dry runs, source-side allowlists, and privacy/legal reviews when needed.

### 16.6. Vendor Observability Is Not Automatically Safe

Vendor support/SaaS logs may record raw payloads even when core services drop them. Separate analytics/error diagnostics from core collection and review data-bearing copies.

## 17. AI Assistants, LLMs, and Tool-Assisted Collection

### 17.1. Prompts Are an Input Collection Boundary

If a user merely asks for order status, injecting the full customer profile and order history into model context is over-collection/oversharing. Use purpose-scoped retrieval, minimal context, and structured tool outputs.

### 17.2. RAG Queries Must Not Fetch Overbroad Documents

A search tool returning top-10 full support tickets rather than safe excerpts can expose phones, addresses, and private notes. Inspect fields, chunking, tenant/case authorization, token budgets, model recipients, regions, and logging.

### 17.3. Structured Tool Output

```json
{
  "tool_ref": "get_shipping_status",
  "shipment_ref": "SHIP-TEST-0009",
  "state": "IN_TRANSIT",
  "eta_day_bucket": "TOMORROW",
  "customer_contact_included": false
}
```

Illustration: if a user subsequently needs to verify/change an address, enforce a dedicated authorized step/scope instead of bundling all profile fields into the initial status query.

### 17.4. Model-Generated Data Must Also Be Classified

LLMs can infer new sensitive attributes from inputs; outputs, caches, prompts, feedback, and evaluation datasets carry independent lifecycles. Never assume model outputs contain zero personal data merely because raw identifiers were omitted from prompts.

### 17.5. Prompt Instructions Do Not Replace Least Privilege

Writing "do not reveal PII" in a prompt does not restrict what tools pull from databases or send to model providers. Source-side ABAC/allowlists and product-purpose enforcement remain essential technical controls.

### 17.6. Synthetic Evaluation

Use fake cases for prompt/eval suites instead of copying production support transcripts into model sandboxes for convenience. Record source/processor/purpose evidence when exceptions are approved.

## 18. Classification and Masking in Minimization Assessments

### 18.1. Classification Aids Prioritization, Not Necessity

Even `PUBLIC` fields might be unnecessary to collect. `RESTRICTED` fields may be genuinely needed for specialized operations yet demand stronger controls. Evaluate **whether collection is needed** independently of **handling risk**.

### 18.2. Field-Level Labels

A `customer` table contains:
- Direct identifiers.
- Contact details.
- Financial/payment references.
- Derived behavioral attributes.
- Operational flags.
- User-provided text.

Table-level labels work as conservative fallbacks, yet field categories are needed to govern drops, projections, copies, and retention.

### 18.3. Masking Does Not Eliminate Collection

Showing `***1234` in the UI while the API still collects the raw phone number is not field minimization. Tokenization may still permit re-identification. If a workflow needs only confirmation that a phone is verified, consider a signed verification token/status instead of raw numbers where architecture permits.

### 18.4. Bounding Granularity

Reducing precision lowers risk without guaranteeing anonymity; small areas, single-year age buckets, stable pseudo-IDs, and small-cohort aggregates still carry inference risk.

### 18.5. Unknown Field Classification

Unclassified/unjustified fields must never be accepted automatically simply by residing in the same DTO. Mark `UNKNOWN_CLASSIFICATION`, trigger source review, and reject/quarantine per risk rather than defaulting to `PUBLIC`.

### 18.6. Encryption/Retention Compensate, Not Substitute

Legitimately collected sensitive fields still require encryption, access control, retention/holds, and deletion. Never cite `"encrypted with AES"` as justification to collect birth dates or whole documents when features do not need them.

## 19. Retention and Deletion Begin With the Decision to Collect

### 19.1. Not Collecting Is the Best Burden Reduction

If the server never receives or stores `date_of_birth`, there is zero cleanup/monitoring obligation across APIs, DBs, caches, logs, backups, or warehouses. Cutting fields at the source eliminates downstream lifecycle overhead.

### 19.2. Conditional Collection Implies Separate Retention

Invoice records typically carry different retention/lifecycle rules than delivery notes. Storing every optional field inside one monolithic `customer_profile` complicates lifecycle enforcement; split data products/purposes for cleaner retention boundaries.

### 19.3. Never Retain Indefinitely "Just in Case"

Data catalogs and owners must establish retention triggers, legal holds, and purge targets. Analytics stores, caches, and vendors must not hold raw fields longer than the source without justification.

### 19.4. Backups and Deletion Ledgers

Removing a column from new code does not erase previously collected values. Remediation must inspect source DBs/history, snapshots/object versions, search/caches, logs/BI/AI/vendors, and restore reconciliation. Never destroy shared keys/snapshots recklessly just to turn KPIs green.

### 19.5. Existing Data vs Future Collection

Blocking **future collection at producers** and **remediating historical data** are independent workstreams. Report accurately:
- New collection blocked as of version X.
- Historical source remediation pending.
- Vendor copy status unknown/verified in scope.
- Backups retained under approved expiry/restore policy.

### 19.6. Field Deletion Does Not Equal Legal Erasure

Lawful retention obligations, legal holds, or immutable DR snapshots require privacy/legal and data owner decisions. Engineering records exact copy states rather than declaring all copies erased upon migration completion.

## 20. Logs, Traces, and Diagnostic Fields Must Also Be Minimized

### 20.1. Observability as "Shadow Collection"

Even when request validators reject `birth_date`, an API gateway logging full request bodies still captures the field. Audit `SDK → edge → gateway → app → APM → SIEM → support tickets`.

### 20.2. Safe Audit Contract

Instead of raw payloads, emit:
- `event_ref`.
- `actor_class` or scoped opaque ref.
- `operation_ref`.
- `purpose_ref`.
- `data_class_ref`.
- `field_path_refs` (without field values).
- `policy_version`.
- `decision/outcome/reason_code`.
- `counts/time buckets` when needed.

### 20.3. Never Use User IDs or Emails as Metric Labels

Doing so creates privacy exposure and cardinality explosions in metrics stores. Stick to error types, route templates, service names, and fixed workflow statuses. Scoped IDs still require authorization and retention if linkable.

### 20.4. Producer-Side Structured Redaction

Prefer explicit safe schemas over downstream regex scrubbing after raw payloads hit pipelines. Any collector/processor handling raw PII pre-scrub acts as a recipient/copy, and regex scanners suffer false negatives.

### 20.5. APM and Error Reporting Vendors

APM SDKs may auto-capture user identifiers, URL query parameters, and raw stack locals/snapshots. Audit SDK settings, default attributes, sampling, retention/regions, and third-party access; validate paths using synthetic canaries.

### 20.6. Evidence Must Include Health Status

If audit pipelines go offline, zero findings cannot imply zero over-collection. Record source-health gaps and `UNVERIFIED` rather than turning zero events into PASS.

## 21. RACI and Accountability for Production Sign-Off

### 21.1. Who Attests Necessity?

The **business/data owner** is accountable for confirming purpose, business necessity, and trade-offs. Engineering identifies technical dependencies, yet "the DB column exists" is not a rationale. **Privacy/legal** assess obligations where applicable; **security** verifies classes and controls; **QA/assurance** verifies outcomes.

### 21.2. Sample RACI

| Activity / Decision | Accountable | Responsible | Consulted |
|---|---|---|---|
| Declare purpose and field necessity | Product/data owner | Product manager/data steward | Privacy/legal, engineering |
| Canonical field inventory | Data governance owner | Steward/engineering | Security, privacy |
| Web/mobile request minimization | Product/engineering owner | Frontend/mobile team | Data owner, QA |
| Server DTO/allowlist | API engineering owner | Backend engineers | Security, QA |
| SDK/analytics event controls | Analytics product owner | Client/analytics teams | Privacy/security, vendor management |
| Third-party sharing projections | Data owner per activity | Integration team | Security/privacy/legal |
| Classification and data controls | Security governance owner | Data steward/platform | Data owner/privacy |
| Retention and deletion policy | Data lifecycle owner | Platform/data engineering | Privacy/legal/security |
| Technical verification | Test/assurance owner | QA/security testing | Product/engineering |
| Release gate decision | Authorized release/cutover authority | Release lead assembles evidence | Data owner, privacy/security |
| High-risk exception acceptance | Delegated risk authority | Requester submits case | Security/privacy/data owner |

Adapt to organizational charters; each activity needs an explicit accountable owner rather than making security officers default owners of every business or legal decision.

### 21.3. Review Does Not Equal Implementation

`FIELD_NECESSITY_APPROVED` does not prove APIs drop the field. `API_SCHEMA_UPDATED` does not prove vendor SDKs disabled autocapture. `SYNTHETIC_TEST_PASSED` does not prove production config parity. Separate declaration, configuration, test, and runtime evidence.

### 21.4. Independence and SoD

For high risk, the engineer configuring data collection must not be the sole person certifying production minimization PASS. Require peer/independent assurance as appropriate; exception approvers require formal authority and conflict checks.

### 21.5. When an Owner Does Not Know Why a Field Exists

That is a finding—lacking justification and ownership—never auto-classified "required" out of habit. Temporarily restrict collection/access and investigate usage per approved process rather than blindly deleting data under retention mandates.

## 22. Production Readiness Checklist — Phased Gate Process

### 22.1. Phases From Proposal to Operations

```mermaid
flowchart TD
    A[Feature or data collection change] --> B[Purpose and necessity inventory]
    B --> C[Data owner classification/field decisions]
    C --> D[Source and SDK/API/data-flow design]
    D --> E[Implement minimal DTO and vendor projections]
    E --> F[Unit/integration/negative synthetic tests]
    F --> G[Safe runtime observation and source health]
    G --> H{All required field-minimization gates passed?}
    H -->|No or unknown| I[Hold / remediate / authorized exception process]
    H -->|Yes| J[Approved production release]
    J --> K[Monitor drift, SDK changes and copies]
    K --> B
```

### 22.2. Gate 1 — Inventory Completeness

- Canonical fields inventoried across UI, SDKs, APIs, DBs, queues, logs, and processors.
- Nested, unstructured, optional, derived, and default fields evaluated.
- New-field detection and source health active.
- Unknown/unscannable sources assigned owners and preserved in the denominator.

### 22.3. Gate 2 — Business Necessity

- Every accepted field has purpose/necessity/owner.
- Removed fields and collect-later decisions documented.
- Granularity and derived alternatives evaluated.
- Out-of-context conditional fields rejected.
- Optional fields never coerced for core features.
- New purposes never piggyback on legacy fields automatically.

### 22.4. Gate 3 — Effective Technical Controls

- Frontend/mobile/SDKs omit uncontracted fields.
- Server-side DTOs/allowlists enforced.
- No mass assignment; unknown-field rules tested.
- DBs/events/queues/logs/session replay/BI/AI/vendors do not capture unnecessary raw copies.
- External projections and tenant/object checks validated.

### 22.5. Gate 4 — Evidence and Release Decision

- Positive/negative synthetic test results attached.
- Schema/SDK/API versions pinned.
- Network payloads inspected in approved environments.
- Data class/purpose/retention/recipient evidence ready.
- Scoped production observation carries scope, timestamps, and current health.
- Open critical gaps → `HOLD` per policy.
- Exceptions carry authority/TTL without faking PASS.

## 23. Test Strategy: Proving a Field Is Not Collected

### 23.1. Proving Non-Collection Requires Visibility

Unlike verifying a field exists, verifying a field is absent requires inspecting **all relevant data-bearing boundaries**: `client → gateway → application → DB → events → logs → vendors`. Never claim global absence when a vendor sink is unobservable.

### 23.2. Synthetic Data and Canaries

Use fake sentinel values such as:
- `BIRTHDATE-TEST-NOT-REAL`.
- `TEST-AD-ID-FAKE-123`.
- `SYNTHETIC-SECRET-NOT-LIVE`.
- `TEST-CUSTOMER-A`.
- Domain `example.com`.

Canaries reveal data flows along exercised test paths without proving production never collects those fields elsewhere.

### 23.3. Positive Tests

- Home delivery accepts approved fields and completes properly.
- Pickup flow requires no home address.
- Invoice fields accepted only when invoicing is selected.
- Support case captures bounded structured reason codes.
- Downstream carrier receives assigned shipment projection only.

### 23.4. Negative Tests

- Client attempts sending `birthDate` during checkout → rejected/ignored per contract with safe audit, zero persistence or logging.
- New SDK adds `advertisingId` → caught by diff gate.
- Nested `attributes.privateNote` appears in event → held by schema drift check.
- Client sends `isAdmin`/`riskScore` → no mass assignment.
- No invoice selected yet `taxId` sent → rejected.
- Session replay contains no synthetic password marker.
- Browser history/URLs leak no contact data.
- Wrong tenant/recipient receives no records regardless of data class.

### 23.5. Verify Senders and Sinks Independently

An API endpoint may stop accepting phone numbers while an analytics SDK still leaks them to a vendor. **Test every sender and sink** instead of inspecting a single DB table.

### 23.6. Monitor Test Source Health

If APM, log exporters, or vendor test sandboxes are unavailable, record `UNVERIFIED_SOURCE` and assess release risk. Never report `0 sensitive fields observed` when collectors are down.

## 24. Field-Diff and Schema Drift CI Gates

### 24.1. Changes That Must Trigger Review

- Added form input.
- New DTO or Jackson property.
- New database column.
- New nested JSON key.
- New GraphQL input field.
- New event property.
- SDK version/permission upgrade.
- New analytics plugin/session replay field.
- New OCR/file parser output.
- New AI tool schema or provider.
- New vendor API request field.
- Logging/telemetry config switch.
- New default values/autofill behaviors.

### 24.2. Policy-as-Code in CI

```yaml
gate_ref: COLLECTION_FIELD_DIFF_V4
state: ILLUSTRATIVE_ONLY
service_ref: CHECKOUT_SERVICE
review_on:
  - NEW_REQUEST_DTO_FIELD
  - NEW_ANALYTICS_EVENT_PROPERTY
  - NEW_SDK_AUTOCAPTURE_SETTING
  - NEW_EVENT_SCHEMA_FIELD
  - NEW_VENDOR_EXPORT_FIELD
  - NEW_UNSTRUCTURED_INPUT_PATH
  - RAW_REQUEST_LOGGING_ENABLED
default_unknown_field: REVIEW_REQUIRED
required_evidence:
  - owner_purpose_necessity_ref
  - field_classification_ref
  - conditional_collection_rule
  - approved_recipient_ref
  - server_side_allowlist_test
  - safe_log_and_sdk_test
  - retention_ref
release:
  unknown_sensitive_field: HOLD
  source_health_unavailable: HOLD_OR_RISK_REVIEW
  negative_test_failed: HOLD
  exception_requires_authority_and_expiry: true
```

Illustrative only—this YAML does not self-enforce without a CI schema registry, policy evaluator, trusted identities, rule precedence, and integration tests.

### 24.3. Contract Change Versions

Approval for payload v2 does not authorize v3 if fields are added. Pin source schemas, DTOs, SDK versions, vendor configs, telemetry schemas, and policy versions in evidence; re-review on drift.

### 24.4. Avoid Manual Review on Every Commit

Use approved patterns and automated schema diffs; reserve human reviews for risk tiers, new sensitive categories, or new recipients. Keep compliant workflows ergonomic to discourage shadow collection.

### 24.5. Rollbacks Can Reintroduce Over-Collection

Rolling back to an older SDK with autocapture or an entity-binding API undermines minimization. Release/rollback plans must enforce field policy compatibility across client/service versions, telemetry configs, and partner contracts.

## 25. Metrics for Field Minimization

### 25.1. Indicators

| Metric | Denominator and Meaning | Caveat |
|---|---|---|
| Field inventory coverage | Mapped observed/declared fields / known eligible fields | Shadow SDK/vendor paths may be missing |
| Necessity evidence coverage | Fields with current owner/rationale / accepted fields | Does not replace runtime enforcement |
| Conditional collection test coverage | Conditional rules negative-tested / required rules | Unit-only coverage is narrow |
| Overcollection findings | Confirmed unneeded field collection by source/version | Do not generalize across all flows |
| Unreviewed new fields | Added fields missing current review | Prioritize high-risk fields |
| SDK/analytics hidden field coverage | Reviewed auto-properties / known active auto-properties | Vendor-specific unknowns remain |
| Server allowlist verification | Endpoints with negative tests / in-scope endpoints | Does not cover gateway logs |
| Log body redaction coverage | Sinks tested with synthetic canaries / expected sinks | False negatives/source health apply |
| Downstream projection coverage | Verified purpose-scoped recipients / known recipients | Vendor internals remain unseen |
| Optional field coercion | Paths improperly requiring optional data | UX/necessity gap |
| Precision minimization | Precision-sensitive fields with evaluated coarse options | No universal rule |
| Field removal lead time | Time from finding to confirmed stop at source | Historic copy cleanup separate |
| Historic copy remediation | Verified named targets / due targets | Not global erasure |
| Evidence freshness | Currently verified items / due controls | No heartbeat ≠ safe |
| Exception hygiene | Expired/overbroad exceptions outstanding | Accepted ≠ PASS |

### 25.2. Denominators Must Carry Explicit Scope

If 80/80 DTO fields are reviewed while SDK auto-capture remains uninventoried, never declare "100% collection minimized." Record **known population, hidden sources, missing scanner permissions, snapshot time, and unscannable sinks**.

### 25.3. Percentages Must Not Hide Critical Gaps

A single `password_reset_token` logged by default outweighs 200 harmless reviewed operational fields. Highlight **critical unresolved fields** and actual recipients alongside coverage percentages.

### 25.4. Metrics Must Not Create New Collection

Never use customer emails, phones, or raw query strings as metric labels just to prove minimization. Use field-path refs, allowlisted categories, counts/time buckets, and scoped audits.

### 25.5. Sampling Strategy

Combine end-to-end synthetic tests with approved limited runtime metadata sampling and version-drift alerts. Account for denominator, bias, and statement precision; never generalize a single sample to claim a field is absent across all client/SDK versions.

## 26. Threat Model for Over-Collection

### 26.1. Threat Model Elements

- Assets and field categories.
- Actors: users, SDKs, vendors, engineers, AI tools.
- Collection points and trust boundaries.
- Unauthorized or accidental fields.
- Default values, feature flags, and third-party updates.
- Gateway, log, event, backup, and retention paths.
- Tenant/subject/purpose/recipient boundaries.
- Privileged bypasses and mass assignment.
- Evidence/monitoring blind spots.
- Legal/contractual/incident escalations.

### 26.2. Threat Scenarios

| Threat | Failure / Abuse | Control |
|---|---|---|
| Hidden UI field | Client still transmits birth date | Reject server-side and remove producer |
| Mass assignment | Updates `adminFlag` | Explicit DTO/field allowlist |
| Analytics auto-capture | Captures DOM text/keystrokes | SDK scoping and safe replay |
| Debug raw body | PII lands in APM | Structured safe logging |
| Overbroad partner JSON | Vendor receives full entity | Purpose-based projections |
| Unknown nested field | `notes.privateInfo` auto-persisted | Schema drift fail/review |
| Implicit default | Consent/marketing auto-enabled | Explicit choice/legal review |
| Precision excess | Exact GPS where city suffices | Coarsen/local processing |
| Free text | User enters secret/card number | Guided input and bounded handling |
| Historical copies | Removed field persists in backups | Lifecycle/restore reconciliation |
| AI tool | Full customer profile sent for status | Minimal structured tool response |
| Source outage | Scanner blind to one SDK | Coverage gap, not 0 findings |
| Reused purpose | Support email used for marketing | Separate purpose/recipient review |
| Shared raw upload | File carries extra sensitive pages | Selective processing/minimization |
| Rollback | Old client reintroduces field | Version-aware release gate |

### 26.3. Over-Collection Requires No Attacker

Many findings stem from legacy flows, SDK defaults, entity serializers, developer debug logs, or overly broad specs. Threat models must cover **accidental failures, system flaws, and deliberate abuse**, not just external attackers.

### 26.4. Potential vs Confirmed Exposure

A field arriving at an API does not automatically prove a vendor downloaded a file; a DB column does not prove unauthorized reads. Separate source observations from external transfers/downloads using concrete evidence and explicit unknowns. Even without disclosure, excessive collection remains an independent finding.

### 26.5. Risk Scoring

Consider sensitivity, fields/rows/subjects, volume/precision, actual access, recipients, tenants/duration, active controls, purpose, retention/copies, and detection confidence. Never compute severity purely from raw field count: one leaked secret outweighs dozens of harmless flags.

## 27. Incident Runbook When Over-Collected Fields Are Discovered

### 27.1. Triggers

- API schema adds a personal field lacking purpose.
- SDK update sends unreviewed device ID/precise location.
- Analytics event transmits email/phone.
- Debug logs capture access tokens/PII.
- Carrier receives unrelated customer details.
- Invoice fields requested on non-invoice flows.
- File upload/OCR retains unnecessary pages/data.
- AI prompts include full support transcripts.
- Session replay records passwords/payment inputs.
- Data owner audit spots an obsolete field.
- Scanner loses visibility while dashboard still reads PASS.

### 27.2. Evidence States

| State | Meaning |
|---|---|
| `OVER_COLLECTION_SUSPECTED` | Finding requiring triage |
| `SOURCE_FIELD_CONFIRMED` | Field observed at a specific boundary |
| `PERSISTED_CONFIRMED` | Evidence of storage at named target |
| `THIRD_PARTY_TRANSFER_CONFIRMED` | Evidence of transfer to recipient |
| `DOWNLOAD_CONFIRMED` | Evidence of retrieval/download |
| `HISTORIC_COPY_UNKNOWN` | Backups/caches/vendors unassessed |
| `NEW_COLLECTION_BLOCKED` | Producer/server fix enforced in scoped versions |
| `REMEDIATED_TARGET_VERIFIED` | Named copy/recipient verified |
| `CLOSED_WITH_GAPS` | Limitations/owners tracked post-closure |

Never declare `"data was stolen"` merely upon seeing a field in a request log. Conversely, never ignore over-collection simply because exfiltration is unproven.

### 27.3. Eight Response Steps

1. **Confirm:** field path/category, source/version, missing purpose/rationale, runtime evidence.
2. **Contain:** disable affected collector/SDK/event/route or restrict per authority without recklessly breaking core availability.
3. **Scope:** affected actors/tenants/timeframe, endpoints, SDK/device versions, fields/rows, recipients, logs, caches, backups, vendors/AI.
4. **Assess:** data owner, security, privacy/legal, and incident command review facts, obligations, and sensitive categories.
5. **Fix future collection:** update producers, ingress filters, DTO/event schemas, vendor configs, and defaults.
6. **Handle historic data:** enforce retention/delete/correct/copy/hold policies; avoid wildcard deletes.
7. **Verify:** run negative synthetic tests, runtime checks, named copy/recipient verification, and source health checks.
8. **Close:** document evidence, root cause, owner, residual unknowns, metrics, and re-review triggers.

### 27.4. Incident Flow

```mermaid
flowchart TD
    A[Overcollection alert] --> B[Verify field, purpose and evidence]
    B --> C{Unnecessary field confirmed?}
    C -->|No or unknown| D[Review owner/contract/source health]
    C -->|Yes| E[Restrict producer and affected flows]
    D --> E
    E --> F[Map stored, logged, shared and backup copies]
    F --> G[Data owner, privacy/legal/security triage]
    G --> H[Fix collection contracts and SDK/API]
    H --> I[Negative tests and runtime observation]
    I --> J[Historic retention/deletion/copy remediation]
    J --> K[Scoped closure with unknowns]
```

### 27.5. Cleanup Must Preserve Obligations and Recovery

Unwanted data does not empower an engineer to immediately purge records/snapshots without considering legal holds, incident evidence, or DR. Act only under source/lifecycle owner or authorized incident command, logging exact targets.

### 27.6. Store Synthetic Regressions Instead of Real Samples

Reproduce bugs using fake fields/values and maintain automated regression tests for stale SDK/API payloads; never paste raw customer requests into Jira/Git/CI artifacts "to prevent regressions."

## 28. Privacy/Security Review and Technical Exceptions

### 28.1. When a Sensitive Field Is Genuinely Needed

Specialized workflows may require identity verification, precise location, or billing details. Ensure:
- Documented business necessity/purpose.
- Bounded granularity and collection timing.
- Legal/privacy assessment for category/jurisdiction.
- User notice/choice as required.
- Approved recipients/regions.
- Strong IAM/encryption/log controls.
- Retention/deletion schedule.
- Alternatives and test evidence.
- Re-review upon processing changes.

Never claim sensitive fields can never be collected; require **substantiated justification and tight scope**.

### 28.2. Legacy Integration Exceptions

If a legacy provider demands a full customer object:
- Evaluate adapters/DTOs passing only actively used fields.
- Verify the provider's actual contractual/technical mandate.
- Assess harm and residual risk.
- Authorize strictly per actor/recipient/timeframe/use case where permitted.
- Set a sunset plan to end over-collection.
- Never turn narrow exceptions into blanket approval.

### 28.3. Sample Exception

```yaml
exception_ref: FIELD-MIN-EXC-TEST-028
state: REVIEW_REQUIRED
feature_ref: CHECKOUT_INVOICE_V3
field_ref: buyer_tax_identifier
purpose_ref: INVOICE_ISSUANCE
requester_ref: product_owner_test
data_owner_ref: billing_data_owner
security_review_ref: appointed_security_officer
privacy_legal_review_ref: PENDING_APPLICABILITY
risk_acceptor_ref: AUTHORIZED_APPROVER_PENDING
scope:
  condition: USER_REQUESTS_INVOICE
  actor_ref: APPROVED_BILLING_WORKFLOW
  recipient_ref: APPROVED_INVOICE_PROCESSOR
  retention_ref: REVIEW_REQUIRED
  expiry_ref: REQUIRED_FOR_EXCEPTION
alternatives_review:
  collect_at_checkout_for_everyone: rejected
  collect_when_invoice_requested: preferred
controls_to_verify:
  - SERVER_SIDE_CONDITIONAL_RULE
  - NO_RAW_TAX_ID_IN_LOGS
  - MINIMAL_PROCESSOR_PROJECTION
  - ACCESS_AND_RETENTION
decision: NOT_APPROVED
status: illustrative_only
```

Request metadata does not grant approval; verify authenticated approver/SoD, scope, policy version, expiry, and implementation tests.

### 28.4. Consent Does Not Replace Purpose Necessity

Consent mechanisms can matter legally/contractually yet never justify unlimited collection. Opting in to marketing does not mean a service needs date of birth, exact GPS, and full purchase history. Justify every field/activity independently.

### 28.5. Verify "Required by Vendor" Claims

Optional fields in a vendor API never compel sending them. If a vendor enforces unnecessary mandatory fields, build adapters, find alternative vendors, or record an explicit risk decision rather than expanding internal contracts blindly.

## 29. Governance Evidence and Release Review Packet

### 29.1. Minimum Packet

A PR/release seeking field-minimization sign-off includes:
- Feature/data product and purpose.
- Source/recipient/tenant scope.
- Canonical field inventory and diff.
- For every accepted field: necessity, conditional trigger, classification, retention, owner.
- Removed/derived/collect-later alternatives.
- Producer/server/SDK/event/logging control evidence.
- Synthetic positive/negative tests.
- API/SDK/analytics schema versions.
- Vendor and processor reviews.
- Missing sources/limitations.
- Exception approvals/expiries, if any.
- Rollback and monitoring plan.

### 29.2. Sample Review Record

```json
{
  "review_ref": "FIELD-MIN-REVIEW-TEST-029",
  "feature_ref": "CHECKOUT_V3",
  "owner_ref": "checkout_data_owner",
  "contract_version": "CHECKOUT_COLLECTION_V3",
  "policy_version": "FIELD_MIN_V4",
  "accepted_field_count": 4,
  "removed_field_count": 3,
  "conditional_field_count": 2,
  "unreviewed_field_count": 0,
  "sdk_audit_state": "TEST_REQUIRED",
  "api_negative_test_state": "NOT_RUN",
  "log_sink_test_state": "NOT_RUN",
  "third_party_review_state": "PENDING",
  "production_observation_state": "NOT_RUN",
  "release_decision": "HOLD_FOR_EVIDENCE"
}
```

This is a **fixture report**. Never flip `NOT_RUN` to PASS or declare production reviewed prematurely. Populate values solely from trusted test runners and evidence stores.

### 29.3. Evidence Hierarchy

| Evidence | Shows | Does Not Prove |
|---|---|---|
| Approved purpose memo | Rationale/owner exists | App actually minimized |
| Form screenshot | Visible UI fields | Hidden SDK/API fields |
| OpenAPI/schema diff | Declared contract | Runtime gateway/log behavior |
| DTO/serializer test | Single endpoint/path | Vendor SDK telemetry |
| Network capture test | Payload in test flow | All production client versions |
| Production metadata audit | Observed paths in scope | Unknown vendor internals |
| Vendor assurance | Provider claims/commitments | Global physical erasure |
| Cleanup evidence | Named targets disposed | Zero remaining shadow copies |

### 29.4. Never Copy Raw Data Into Evidence

Use field refs, classifications/purposes, counts, and synthetic markers rather than emails/phones/raw requests. Enforce access/retention on evidence vaults so proving minimization never causes over-collection itself.

### 29.5. Calibrate Release Claims Accurately

Instead of "100% of customers no longer have GPS collected," state "In Checkout V3 across Home Delivery/Pickup flows and named web/mobile versions, exact location capture was removed/blocked at declared entry points under sample/monitoring Z; remaining device/vendor paths pending assessment" where evidence bounds apply.

## 30. Phased Rollout and Post-Production Observation

### 30.1. Logical Fix Sequence

1. Map use cases and necessity.
2. Disable unneeded collection in clients/SDKs.
3. Safely reject/ignore at server boundaries.
4. Disable raw log/telemetry defaults.
5. Restrict external sharing.
6. Release synchronized DTO/event/vendor schema updates.
7. Run synthetic negative tests.
8. Canary/feature-flag rollout with safe metadata monitoring.
9. Verify target endpoints and SDK versions.
10. Remediate historical copies/retention/deletion.
11. Monitor drift and retire stale fields.

### 30.2. Compatibility Challenges

Older client builds may continue transmitting deprecated fields. Servers may reject or safely ignore per compatibility plans, provided gateways/logs avoid capturing raw values and deprecation timelines exist. Never keep storing an unused field just because "old clients still send it."

### 30.3. Never Break Operations Silently

Before removing fields, test payment, delivery, invoicing, support flows, nullability, feature flags, vendor contracts, analytics quality, and fallbacks. Checklists require proving **necessity or safe absence** via owners and tests—not blind deletion.

### 30.4. Canary and Monitoring

Track safe metadata:
- Observed unexpected field paths by client/app version.
- Conditional rule rejections per workflow.
- Sampled SDK auto-captured properties.
- Vendor projection schema versions.
- Synthetic log-redaction canaries.
- Source health and coverage.
- Support friction/error rates.

Never log raw request payloads just to count unexpected fields.

### 30.5. Post-Rollout Review

Once changes stabilize:
- Confirm producers stopped emitting unwanted fields.
- Verify server events/DBs/queues/logs store no new raw values.
- Deprecate legacy clients.
- Confirm owners/due dates for historic copies.
- Pin and verify new SDK/provider versions.
- Expire/revoke temporary exceptions.

### 30.6. Rollback Guardrails

If a rollback restores older DTOs/SDKs/analytics defaults, release gates must preserve minimization policies. Prefer rolling back broken application logic without reverting strict security/collection controls lacking formal exception approval.

## 31. Risk Register: 60 Field Over-Collection Scenarios

**Scenarios FM-R01–FM-R60 are hypothetical practice cases**, not real organizational findings. Each risk entry tracks asset/field, purpose, conditions, source/recipient, actual vs potential exposure, owner, evidence, severity assumptions, and remediation.

### 31.1. Forms, UX, and Collection Timing

| ID | Scenario | Root Cause | Verification / Remediation |
|---|---|---|---|
| **FM-R01** | Registration forces birth date with no related feature | Convenience mandate | Purpose/necessity review, remove |
| **FM-R02** | Catalog browsing page asks for delivery address | Premature collection | Collect later |
| **FM-R03** | Pickup flow still captures home address | Missing conditional branch | Server-side conditional deny |
| **FM-R04** | Non-invoice flow forces tax ID entry | Conditional logic flaw | Invoice-only field |
| **FM-R05** | Optional field validated as mandatory forcing "N/A" | Client/server mismatch | Optional semantics and tests |
| **FM-R06** | Browser autofill populates hidden contact input | Hidden collection | UI/network payload tests |
| **FM-R07** | Free-text notes act as catch-all bucket | Unstructured over-collection | Guided input, scoping, review |
| **FM-R08** | Document upload captures unneeded sensitive pages | File scope excess | Selective upload/processing |
| **FM-R09** | Exact GPS captured for city-level feature | Excess precision | Coarsen/local derivation |
| **FM-R10** | Same field asked 3 times, stored in 3 copies | Duplication | Reuse governed data/derive |
| **FM-R11** | User unchecks optional feature yet field stays in payload | Stale client state | Clear payload and server deny |
| **FM-R12** | App asks extra data "for future features" | Speculative collection | Necessity gate |
| **FM-R13** | Accessibility setting turns into detailed medical profile | Disproportionality | Limit strictly to UI selection |
| **FM-R14** | Captcha/widget script harvests unrelated page data | Hidden processor | Script/vendor review |
| **FM-R15** | GET page view puts email in query string tracking URL | URL collection | Route parameter sanitization |

### 31.2. API/DTO/Schema, Events, and Mass Assignment

| ID | Scenario | Root Cause | Verification / Remediation |
|---|---|---|---|
| **FM-R16** | `@RequestBody CustomerEntity` accepts whole profile | Overposting | Per-operation DTOs |
| **FM-R17** | Unknown JSON keys silently stored in JSONB | Dynamic schema bypass | Allowlists/schema gates |
| **FM-R18** | Server drops extra field while gateway logs full body | Upstream collection | Fix producer and gateway logs |
| **FM-R19** | SDK auto-captures advertising ID post-upgrade | Vendor default drift | Versioned property review |
| **FM-R20** | Crash SDK transmits full local variables | Debug auto-collection | Safe telemetry config |
| **FM-R21** | GraphQL input type allows nested sensitive fields | Schema overexposure | Input field policy |
| **FM-R22** | PATCH accepts `isAdmin`, `riskScore` from client | Mass assignment | Explicit mapping/authZ |
| **FM-R23** | Mobile push SDK requests unneeded contacts permission | Permission creep | Strip/review SDK capabilities |
| **FM-R24** | Analytics event serializes entire order entity | Broad serialization | Minimal event schema |
| **FM-R25** | Kafka CDC before-image retains removed sensitive field | Hidden event copy | Classify/restrict/retention |
| **FM-R26** | Auto-generated timestamp/device ID uninventoried | Invisible collection | Field discovery |
| **FM-R27** | Event v3 adds nested note while mappings stay v2 | Schema drift | Change gating |
| **FM-R28** | Vendor payload fields forwarded verbatim downstream | Pass-through over-collection | Source-side projection |
| **FM-R29** | Validation error echoes rejected raw PII | Error leakage | Safe codes/field refs |
| **FM-R30** | Stale clients keep sending deprecated field post-rollback | Version regression | Compatibility/monitoring |

### 31.3. Observability, Sharing, AI, and Copies

| ID | Scenario | Root Cause | Verification / Remediation |
|---|---|---|---|
| **FM-R31** | APM captures raw Authorization headers | Telemetry defaults | Attribute allowlists |
| **FM-R32** | `customer_email` used as metric label | High-cardinality identifier | Eliminate personal labels |
| **FM-R33** | Session replay captures password/payment inputs | Replay capture | Disable/mask at source |
| **FM-R34** | Carrier receives full CRM despite needing shipment ID | Overbroad projection | Recipient-specific DTOs |
| **FM-R35** | Fraud SDK pulls exact location outside approved flow | Purpose/precision excess | Conditional provider review |
| **FM-R36** | AI tool sends full customer history for simple lookup | Overbroad context | Purpose-scoped retrieval |
| **FM-R37** | RAG chunks leak raw support notes into KPI query | Tool/data scope flaw | Minimized excerpts |
| **FM-R38** | OCR keeps raw document and all extracted text forever | Over-retention | Selective extraction/lifecycle |
| **FM-R39** | Warehouse auto-ingests every new customer column | Schema auto-expand | Explicit field allowlists |
| **FM-R40** | Log collector sees PII before downstream scrub | Late redaction | Producer-side safe logs |
| **FM-R41** | Vendor SDK support logs retain raw payloads | Hidden external copy | Vendor assurance/field mapping |
| **FM-R42** | Backup restore brings back removed field | Historic copies | Deletion/restore reconciliation |
| **FM-R43** | BI view aggregates yet CSV export leaks identities | Separate egress path | Export contract tests |
| **FM-R44** | Test fixtures reuse production raw request samples | Nonprod copy risk | Synthetic regressions |
| **FM-R45** | Vendor gets both phone and email when one suffices | Excess recipients/fields | Need-by-recipient review |

### 31.4. Governance, Metrics, and Production Assurance

| ID | Scenario | Root Cause | Verification / Remediation |
|---|---|---|---|
| **FM-R46** | Product enters "improve UX" for every field | Vague purpose | Field-specific rationales |
| **FM-R47** | Owner tag exists without actual necessity review | Attestation gap | Named owner decision |
| **FM-R48** | Marketing consent used to justify arbitrary fields | Conflated legal/necessity | Separate assessments |
| **FM-R49** | Unscannable SDK omitted from KPI denominator | Metric gaming | Preserve UNKNOWN in population |
| **FM-R50** | Scanner loses access while dashboard stays "0 findings" | Visibility blind spot | Source-health gate |
| **FM-R51** | 99% fields reviewed while secret token logging goes unchecked | Average hides critical gap | Report critical gaps separately |
| **FM-R52** | Unit tests cover happy path only, no extra-field checks | Positive-only testing | Negative tests |
| **FM-R53** | Unlimited blanket exception across all fields/vendors | Unbounded scope | Narrow expiry/risk authority |
| **FM-R54** | Implementer self-approves own new sensitive field | SoD conflict | Independent review |
| **FM-R55** | Checklist PASS based on v2 while prod runs SDK v3 | Stale evidence | Revalidate runtime versions |
| **FM-R56** | API fixed while analytics/vendor collectors remain untouched | Partial fix | Cross-boundary verification |
| **FM-R57** | Schema drops field while historical logs/caches linger | Lifecycle gap | Per-target copy cleanup |
| **FM-R58** | Incident report labels extra field as confirmed theft | Evidence overclaim | Separate collection vs disclosure |
| **FM-R59** | False positives resolved by disabling whole class detection | Over-suppression | Tune scoped detectors |
| **FM-R60** | Claim "all collection minimized" from single checkout test | Overgeneralization | Scope-bounded reporting |

### 31.5. Illustrative Risk Record

```yaml
risk_ref: FM-RISK-TEST-020
state: REVIEW_REQUIRED
service_ref: checkout_service
data_product_ref: delivery_checkout_v3
field_ref: mobile_sdk.device_advertising_id
data_category_ref: DEVICE_LINKABLE_IDENTIFIER
hypothesis:
  event: SDK_UPGRADE_AUTOCAPTURE
  impact:
    - unapproved_field_collection
    - external_analytics_transfer
    - retention_and_device_linkability
  external_transfer_confirmed: false
business_owner_ref: checkout_data_owner
security_reviewer_ref: appointed_security_officer
privacy_legal_review_ref: review_if_applicable
technical_owner_ref: mobile_platform
controls:
  preventive:
    - disable_unused_sdk_properties
    - client_event_schema_allowlist
    - server_and_vendor_purpose_checks
  detective:
    - synthetic_sdk_network_payload_test
    - vendor_event_property_diff
    - source_health_monitoring
  corrective:
    - stop_new_collection
    - assess_historical_vendor_copies
evidence:
  test_ref: FM-T019
  actual_result: NOT_RUN
trigger:
  - sdk_version_change
  - new_analytics_vendor
status: illustrative_only
```

This is a **risk hypothesis**, not evidence that a specific SDK is transmitting advertising IDs. Actual vendor configs and platform behaviors must be verified within authorized scope.

### 31.6. Severity Reflects Data Sensitivity and Reach

One leaked token in logs outweighs multiple harmless operational flags. Score risk by category, precision, subject count, exposure window, actors/tenants/recipients, actual exposure, source health, and remediation—not field count alone.

## 32. Case Study: Production Checklist for Checkout and Delivery

### 32.1. Hypothetical Context

A multi-tenant e-commerce platform has:
- Spring Boot Checkout, Customer, and Shipping services.
- PostgreSQL primary DB and Redis.
- Kafka events, CDC/DLQs.
- Web and mobile applications.
- Analytics and crash/session replay SDKs.
- Carrier, payment, and invoice processors.
- AI support assistant.
- BI warehouse, observability stack, object storage/backups.
- CI/test environments using synthetic fixtures.

The team plans to release **Checkout V3**. The existing form carries name, email, phone, delivery address, date of birth, invoice tax ID, marketing preference, device advertising ID, and private notes. Not every field belongs in every flow.

### 32.2. Flows That Must Be Separated

| Flow | Business Goal | Collection Decision |
|---|---|---|
| Browse products | Search and view catalog | Require no shipping/billing |
| Guest checkout | Place order | Minimal contact + order details |
| Home delivery | Arrange shipping | Conditional recipient/address/contact |
| Store pickup | Collect at location | No home address needed |
| Request invoice | Issue invoice | Conditional billing info per law/business |
| Support delivery issue | Resolve case | Case details and bounded notes |
| Product analytics | Measure conversion | Aggregates/minimal event properties |
| Marketing opt-in | Separate-purpose preference | Never auto-collect unrelated profile |
| AI order status | Return delivery progress | Scoped order status, no full CRM |

### 32.3. Current Over-Collection Findings

1. `CustomerEntity` bound directly as `@RequestBody`.
2. Date of birth marked mandatory across all checkouts.
3. Pickup form transmits hidden `deliveryAddress`.
4. `InvoiceTaxId` collected during browse phase.
5. Device advertising ID auto-attached to analytics events.
6. Session replay captures DOM form inputs.
7. Kafka `OrderCreated` carries full customer profile.
8. Carrier API receives loyalty and payment attributes.
9. AI support tool queries entire `customers` table.
10. Gateway/APM logs raw requests on validation errors.
11. `marketingOptIn=true` preselected by default.
12. GraphQL mutation auto-accepts nested `profile.privateNotes`.
13. BI warehouse auto-ingests fields via CDC.
14. Debug exporter generates CSVs without TTLs.
15. Backups retain fields deleted from current schema.
16. QA snapshot tests copy raw production request samples.
17. Checklist only checked "data encrypted."
18. Missing source-health evidence for SDK telemetry.

### 32.4. Mapping Field Decisions

```yaml
data_product_ref: checkout_v3
status: DESIGN_EXAMPLE
purpose_ref: CHECKOUT_ORDER_PROCESSING
flows:
  browse:
    collect:
      - category_filter
    do_not_collect:
      - recipient_phone
      - delivery_address
      - birth_date
      - invoice_tax_id
  home_delivery:
    conditional:
      - recipient_name
      - delivery_address
      - recipient_contact_method
    review_note_field: true
  pickup:
    do_not_collect:
      - delivery_address
      - delivery_note
  invoice_request:
    collect_later:
      - approved_billing_fields
  analytics:
    minimize_to:
      - event_name
      - workflow_state
      - coarse_device_category
  ai_order_status:
    minimize_to:
      - shipment_ref
      - safe_delivery_status
default_exclusions:
  - birth_date
  - device_advertising_id
  - raw_payment_credentials
  - full_customer_profile
  - unstructured_private_notes
release_state: REVIEW_REQUIRED
```

These decisions are illustrative. Business owners and privacy/legal teams must confirm concrete fields matching the product, processors, and obligations.

### 32.5. Proposed Architecture

```mermaid
flowchart TD
    A[Web/mobile app] --> B[Feature/flow-specific client DTO]
    B --> C[Ingress safe gateway]
    C --> D[Spring Boot validated minimal request]
    D --> E[Trusted purpose/tenant/context rules]
    E --> F[(Purpose-scoped DB fields)]
    E --> G[Minimal event projection]
    G --> H[Approved carrier/invoice consumers]
    I[SDK/analytics allowlisted events] --> J[Approved analytics]
    K[Safe metadata-only logging] -.-> C
    K -.-> D
    L[Field inventory and policy versions] -.-> D
    L -.-> I
    M[QA synthetic negative tests] -.-> L
    N[Retention/copy/deletion register] -.-> F
    N -.-> H
```

### 32.6. Step 1 — Establishing Necessity

Data owners and engineering review:
- Which checkout flow requires birth date? None → `REMOVE`.
- When is tax ID needed? `COLLECT_LATER`.
- Does pickup need an address? Not a home address.
- Does advertising ID serve core orders? Isolate to analytics/marketing review or remove if unjustified.
- Does one approved contact channel suffice instead of forcing both email and phone? Product design decides instead of copying maximum vendor schemas.
- Can structured delivery codes replace free text?
- What does AI status need? Scoped status only.

### 32.7. Step 2 — Fix Producer, Server, and Recipients Together

- Frontend removes hidden optional fields from payloads.
- Mobile/web SDK disables unreviewed auto-properties and verifies network traffic.
- Backend isolates DTOs for home delivery, pickup, and invoicing.
- Server rejects unknown/sensitive fields and resolves actor/tenant from auth.
- DB stops persisting deprecated fields.
- Kafka emits minimal purpose-specific events only.
- Carrier API sends strictly required projections.
- Analytics uses safe event schemas.
- AI tools read only scoped statuses.
- Logs and errors omit raw bodies.

### 32.8. Step 3 — Test Matrix

| Test | Expected |
|---|---|
| Browse catalog | No DOB/address/billing |
| Pickup checkout | Address, phone, delivery note uncollected unless required |
| Home delivery | Only approved delivery/contact fields |
| No invoice | Tax ID absent |
| Invoice requested | Approved billing fields accepted |
| Client injects `birthDate` | Safely rejected/ignored; never persisted or logged |
| Client injects `adminFlag` | No mass assignment |
| New SDK adds ad ID | Gate fails/triggers review |
| Session replay fake password marker | Never transmitted |
| Kafka event schema changed | Diff triggers review |
| Carrier recipient B queries Tenant A | Denied |
| AI tool fetches full profile for status | Minimal safe output only |
| Gateway validation error | Zero raw request body in logs |
| Source scanner unavailable | `UNVERIFIED`, never PASS |
| Historic backup retains old field | Tracked under separate lifecycle |

### 32.9. Step 4 — Release Review

```text
Release: CHECKOUT-V3 (SYNTHETIC EXAMPLE)
Scope: Web, Mobile, API, Kafka, Analytics, Carrier, Logs
Current state:
  Field necessity matrix: DRAFT_REVIEWED
  Client SDK property audit: NOT_RUN
  Server DTO/unknown field tests: NOT_RUN
  Carrier projection negative tests: NOT_RUN
  Safe logging synthetic canaries: NOT_RUN
  Historical copies cleanup: PENDING_REVIEW
  Vendor internal data retention: UNVERIFIED
Cutover decision: HOLD
Reason:
  Runtime and recipient evidence not yet provided.
```

**Never** report PASS simply because policy YAML was drafted. Reports require verified test/runtime evidence before changing release states.

### 32.10. Step 5 — Post-Release

- Monitor unexpected fields and SDK updates.
- Track active client versions and drift.
- Re-check APM/session replay payloads after config edits.
- Remediate historic copies under retention/deletion/hold rules.
- Re-test rollback paths.
- Handle user/support incidents without requesting extra unnecessary data.

### 32.11. Case Study Conclusion

**Collection minimization is a property of the full data pipeline, not a single UX choice.** Hiding `birthDate` in the UI while mobile SDKs send it to analytics and gateways log it fails the checklist. Authentic sign-off requires **necessity contracts, producer fixes, server allowlists, recipient projections, negative tests, scope-bounded runtime observation, and historical copy follow-up**.

## 33. 100-Scenario Production Field Minimization Test Matrix

Tests **FM-T001–FM-T100** are **expected verification scenarios**, not executed runs. Use only synthetic users, fake values, mocks, and approved isolated environments. Each test run record tracks `test_ref`, collection boundary, purpose, actor/tenant, client/server/SDK versions, `policy_version`, expected, observed, `evidence_ref`, and limitations.

### 33.1. Necessity, Forms, Conditional Fields, and Precision

| Test ID | Scenario | Expected Outcome |
|---|---|---|
| **FM-T001** | Browse page forces birth date | Do not collect; spec finding |
| **FM-T002** | Catalog view without delivery selection | Zero delivery address in payload |
| **FM-T003** | Pickup sends hidden home address | Fix client; server rejects without logging |
| **FM-T004** | Home delivery validates valid address | Accept only within approved context |
| **FM-T005** | Invoice unselected yet tax ID supplied | Reject conditional mismatch |
| **FM-T006** | Invoice selected with approved billing info | Accept in scoped flow |
| **FM-T007** | Optional field carries global `@NotBlank` | Validation mismatch flagged |
| **FM-T008** | Form forces dummy "N/A" entry | UX/necessity failure |
| **FM-T009** | Browser autofills hidden phone field | Not sent by application |
| **FM-T010** | Marketing opt-in preselected unreviewed | Separate purpose/choice review |
| **FM-T011** | User declines marketing yet tracker fires | SDK/purpose gate fails |
| **FM-T012** | Exact GPS collected for city forecast | Precision minimization review |
| **FM-T013** | Server derives zone from approved address | No duplicate user prompt |
| **FM-T014** | UI language kept solely client-side | No unneeded server transfer |
| **FM-T015** | Extra contact requested "just in case" | Lacks necessity → remove |
| **FM-T016** | Optional support note accepts unbounded text | Length/content policy review |
| **FM-T017** | Structured reason code replaces prose | Smaller collection achieved |
| **FM-T018** | Accessibility toggle builds health profile | Disproportionate collection finding |
| **FM-T019** | Field purpose expired after vendor switch | Re-review/remove |
| **FM-T020** | New field cites only "improve UX" | Demand concrete necessity rationale |
| **FM-T021** | User leaves optional fields absent/null/empty | Clear semantics, zero placeholders |
| **FM-T022** | Same phone collected twice into duplicate stores | Copy/necessity review |
| **FM-T023** | Field collected before feature activation | Defer collection |
| **FM-T024** | High-precision timestamps unneeded for report | Coarser bucket review |
| **FM-T025** | Multi-purpose field reused outside scope | Separate purpose gate |

### 33.2. API/DTO/GraphQL, Schemas, and Authorization

| Test ID | Scenario | Expected Outcome |
|---|---|---|
| **FM-T026** | Client injects `birthDate` into checkout JSON | Rejected/ignored per contract; never stored |
| **FM-T027** | Client injects `isAdmin` | Zero mass assignment |
| **FM-T028** | Client injects `internalRiskScore` | Rejected/unmodified |
| **FM-T029** | Controller binds persistence entity | Contract/linter fails |
| **FM-T030** | Strict unknown-field mode active | Integration test confirms rejection |
| **FM-T031** | `@JsonIgnoreProperties` present while `ObjectMapper` ignores globally | Test catches misconfiguration |
| **FM-T032** | PATCH map attempts uncontracted profile path | Field-level denial |
| **FM-T033** | Hidden nested JSON field arrives from old client | Detected/reviewed/denied |
| **FM-T034** | GraphQL mutation auto-exposes sensitive inputs | Schema/operation policy fails |
| **FM-T035** | Single operation reuses broad `CustomerDTO` | Per-purpose DTO review |
| **FM-T036** | Server resolves tenant while caller passes Tenant B | Scope/auth denial |
| **FM-T037** | New DTO field added post-approval | Revalidation mandatory |
| **FM-T038** | Default value populates phone when omitted | Hidden collection finding |
| **FM-T039** | Validation error echoes rejected raw PII | Safe error policy fails |
| **FM-T040** | Gateway logs body prior to controller reject | Ingress collection detected |
| **FM-T041** | Mobile v1 keeps sending deprecated field | Compatibility/deprecation finding |
| **FM-T042** | Server stores unknown JSONB keys | Dynamic schema gate fails |
| **FM-T043** | Request sends strictly allowed fields with valid purpose | Accepted as scoped |
| **FM-T044** | Client asserts `purpose=APPROVED` without authority | Trusted registry overrides |
| **FM-T045** | Service role queries wrong tenant post-collection | Authorization fails separately |
| **FM-T046** | API accepts invoice fields during pickup flow | Contextual validator fails |
| **FM-T047** | UI optional field hits DB `NOT NULL` forcing dummy | Schema redesign triggered |
| **FM-T048** | Producer publishes whole `OrderEntity` to broker | Minimal event check fails |
| **FM-T049** | CDC before-image keeps deleted sensitive field | Event/copy classification review |
| **FM-T050** | New event field bypasses contract review | Schema drift gate fails |

### 33.3. SDKs, Analytics, Logs, Vendors, AI, and Copies

| Test ID | Scenario | Expected Outcome |
|---|---|---|
| **FM-T051** | Mobile SDK auto-captures advertising ID | Disabled/reviewed if unneeded |
| **FM-T052** | Crash SDK exports local stack variables | Safe telemetry test fails |
| **FM-T053** | Session replay captures synthetic password marker | Never reaches vendor |
| **FM-T054** | Browser analytics grabs DOM free text | Minimization check catches leak |
| **FM-T055** | Referrer URL embeds contact email | Scrub URL/events and fix producer |
| **FM-T056** | SDK config bump introduces new properties | Versioned diff review |
| **FM-T057** | Third-party pixel fires before gating approval | Third-party purpose review |
| **FM-T058** | Metrics use full email as label | High-cardinality/prohibited violation |
| **FM-T059** | APM body captures fake PII sentinel | Redaction/source minimization fails |
| **FM-T060** | Logger records raw SQL bind values | Safe logging test fails |
| **FM-T061** | Rejected validation payload pasted into incident ticket | Evidence privacy gap |
| **FM-T062** | Carrier receives loyalty/payment attributes | Recipient projection fails |
| **FM-T063** | Carrier gets assigned shipment fields strictly | Verify schema and tenant |
| **FM-T064** | Support SaaS synced entire CRM for ticket-only need | Sharing minimization fails |
| **FM-T065** | Partner SDK auto-collects location accuracy | Vendor field review |
| **FM-T066** | BI shows aggregates while CSV download holds contacts | Export test fails |
| **FM-T067** | AI calls status tool and gets full customer record | Tool projection fails |
| **FM-T068** | RAG retrieval pulls unrelated support transcripts | Tenant/purpose/field scope fails |
| **FM-T069** | Prompt omits PII yet model output infers sensitive info | Output classification review |
| **FM-T070** | OCR saves full document text to extract one flag | Extraction/retention review |
| **FM-T071** | Upload preserves EXIF/GPS metadata | Strip/minimize metadata |
| **FM-T072** | Rejected uploaded file copied into debug bucket | Secondary copy finding |
| **FM-T073** | Warehouse auto-ingests new sensitive column | Contract drift |
| **FM-T074** | Backup retains removed field post-API fix | Historical lifecycle tracked |
| **FM-T075** | Vendor acknowledges delete request yet backup unknown | `UNVERIFIED_INTERNAL_COPY` |

### 33.4. Governance, Assurance, and Incidents

| Test ID | Scenario | Expected Outcome |
|---|---|---|
| **FM-T076** | Field has owner yet zero necessity evidence | Not a full PASS |
| **FM-T077** | 90/100 known fields reviewed | Scoped 90% coverage |
| **FM-T078** | Unscannable SDK dropped from KPI denominator | Metric integrity failure |
| **FM-T079** | Collector down showing zero events | `UNVERIFIED`, never safe |
| **FM-T080** | Critical secret logged despite high average score | Critical gap surfaced |
| **FM-T081** | Reviewer self-approves own sensitive exception | SoD violation |
| **FM-T082** | Exception expires while SDK stays permissive | Revoke/review |
| **FM-T083** | Purpose expands to advertising | Fresh review required |
| **FM-T084** | Recipient changes without schema diff | Transfer review triggered |
| **FM-T085** | Prod runs SDK v3 while tests ran on v2 | Evidence stale |
| **FM-T086** | Canary passed on one browser only | Explicit scope qualifier |
| **FM-T087** | User opts out while client keeps transmitting old field | Producer/server regression |
| **FM-T088** | Regex alert suspects over-collection | Triage, not confirmed exposure |
| **FM-T089** | Producer confirmed sending extra field without external reads | Collection finding distinct from exfil |
| **FM-T090** | External vendor transfer confirmed | Recipient/incident review |
| **FM-T091** | Privacy/legal duties evaluated against real findings | Evidence-backed coordination |
| **FM-T092** | API patched while APM retains old payloads | Incomplete remediation |
| **FM-T093** | DB cleared yet backup restore revives field | Ledger/restore gate needed |
| **FM-T094** | Field cut from form while Kafka history remains | Separate copy lifecycle |
| **FM-T095** | QA tests negative cases using real customer requests | Synthetic fixtures enforced |
| **FM-T096** | Rollback restores auto-capturing SDK defaults | Release gate hold |
| **FM-T097** | Schema registry down yet CI reports PASS | Fail/hold on source health |
| **FM-T098** | Field count drops while core checkout fails | Functional/UX checks required |
| **FM-T099** | Vendor internal retention unknown yet marked all-erased | Reject overclaim |
| **FM-T100** | Single checkout test passes and org claims global compliance | Enforce scope limits |

### 33.5. Given–When–Then: Pickup Does Not Collect Address

```text
Given:
  Checkout supports PICKUP and HOME_DELIVERY.
  Delivery address is needed only for HOME_DELIVERY.
  Synthetic fixtures include both flows.
When:
  A PICKUP request contains deliveryAddress from a stale client.
Then:
  Source client is corrected to omit the field.
  Server rejects/discards safely under the approved contract.
  Ingress/log/event/analytics sources are checked for the value.
  No address is newly persisted for pickup in the tested scope.
```

### 33.6. Given–When–Then: Unknown Request Field

```text
Given:
  API approved DTO contains method, recipient and address.
  A client submits extra field birthDate.
When:
  Strict deserialization/field allowlist evaluates request.
Then:
  The unknown field is rejected or safely handled by policy.
  Unknown value is not echoed to error/log/tracing.
  No persistence, event or vendor transmission occurs.
  Test validates actual ObjectMapper/HTTP behavior.
```

### 33.7. Given–When–Then: SDK Auto-Collection

```text
Given:
  Mobile app has SDK V2 approved to send eventName and safe metrics.
  SDK V3 enables an advertising identifier by default.
When:
  Integration test inspects synthetic network event properties.
Then:
  Field-diff flags new property and blocks unreviewed release.
  Mobile config disables or scopes the new collection.
  Data owner/recipient/purpose review is performed if necessary.
  No real device identifier is used in test.
```

### 33.8. Given–When–Then: Historical Data Post-Fix

```text
Given:
  Server no longer accepts birthDate in checkout V3.
  Earlier releases may have stored birthDate in DB, logs and backups.
When:
  Team proposes marking minimization complete.
Then:
  New collection prevention is verified separately.
  Historic copies receive retention/deletion/hold assessment.
  Named targets are verified without claiming global erasure.
  Release report lists outstanding lifecycle gaps with owners.
```

### 33.9. Given–When–Then: Consent Does Not Prove Necessity

```text
Given:
  User accepted optional marketing preferences.
  Marketing team requests full date of birth and precise GPS.
When:
  Collection review evaluates each field's purpose and alternatives.
Then:
  The consent/choice state does not replace necessity analysis.
  Unjustified fields are removed or proposed for separate review.
  Recipients and legal requirements are assessed by authority.
  App core functionality is not conditioned on irrelevant fields.
```

### 33.10. Given–When–Then: Empty Logs Due to Collector Outage

```text
Given:
  Log sink scanner has no permission after vendor integration change.
  Dashboard reports zero raw-body findings.
When:
  Production readiness gate checks source-health metadata.
Then:
  Scan coverage is marked UNVERIFIED.
  Zero matches are not interpreted as absence of collection.
  Owner resolves scanner/visibility issue or documents risk.
  Gate remains HOLD/REVIEW_REQUIRED per approved policy.
```

### 33.11. Given–When–Then: AI Tool Minimization

```text
Given:
  A customer asks only the shipment status.
  AI tool can access customer contacts, support notes and order history.
When:
  Tool execution requests data for the status response.
Then:
  Source authorization selects only current shipment status.
  No full customer profile or notes are included in model context.
  Provider logging and retention are separately reviewed.
  Minimal tool payload and final output are tested synthetically.
```

### 33.12. Given–When–Then: Field Removal Does Not Break Features

```text
Given:
  Checkout used to require phone and email for all orders.
  Product review decides one approved contact channel may suffice
  for a defined delivery workflow.
When:
  New UI/server rules are deployed.
Then:
  Valid orders with the approved channel complete successfully.
  The unnecessary second channel is absent from collected payload.
  Carrier and support behavior remains usable under test.
  Related fallback, fraud and accessibility scenarios are reviewed.
```

### 33.13. Sample Matrix Evidence Report

```yaml
test_run_ref: FM-MIN-TEST-20261130-01
scope:
  environment: ISOLATED_SYNTHETIC
  feature_ref: CHECKOUT_V3
  client_schema_ref: WEB_MOBILE_V3
  server_schema_ref: CHECKOUT_DTO_V3
  sdk_config_ref: ANALYTICS_SDK_TEST_V3
  policy_ref: FIELD_MINIMIZATION_V4
results:
  pickup_address_absent: NOT_RUN
  invoice_tax_id_conditional: NOT_RUN
  birth_date_rejected: NOT_RUN
  unknown_json_field_rejected: NOT_RUN
  no_raw_body_in_gateway_logs: NOT_RUN
  no_analytics_ad_id: NOT_RUN
  ai_tool_minimal_projection: NOT_RUN
  vendor_projection_scope: NOT_RUN
  schema_drift_detected: NOT_RUN
  source_health_verified: NOT_RUN
evidence: []
limitations:
  - educational_synthetic_example
  - no_production_runtime_approval
  - no_vendor_internal_copy_verification
decision: HOLD_UNTIL_EVIDENCE
```

**Never flip `NOT_RUN` to PASS before execution.** Production collection varies from test fixtures across SDK/client versions, vendor configurations, and user flows; reports must specify exact environments and observed sources.

## 34. Lab Exercise: Pre-Release Collection Field Audit

**Context:** A multi-tenant Spring Boot application integrates web/mobile checkout, Kafka, Redis, analytics SDKs, carrier integration, AI support, and PostgreSQL. The release awaits sign-off on **"Field Collection Minimized."** Use strictly **synthetic users/tenants, mock processors, and safe fake markers**—zero real customer data.

### 34.1. 35 Lab Steps

1. Define 3 user journeys: browse, home delivery, pickup.
2. Define 1 optional invoice flow and 1 support case flow.
3. Document processing purposes per journey without using "general analytics" as a catch-all.
4. Identify data owner, security reviewer, privacy/legal reviewer, and release authority.
5. Inventory web form fields.
6. Inventory mobile client fields and SDK defaults.
7. Inventory REST/GraphQL input schemas.
8. Inventory database columns and nested JSON paths.
9. Inventory Kafka events, CDC/DLQs, and caches.
10. Inventory logs/APM/metrics/session replay.
11. Inventory carrier/invoice/marketing/AI recipients.
12. Build a purpose–field matrix with required/conditional/optional/remove decisions.
13. Document necessity rationales for every collected field.
14. Evaluate alternatives: derive/collect later/coarsen/local-only.
15. Assign classification/data categories to accepted fields.
16. Add review rules for unknown/new schema fields.
17. Design separate DTOs or stateful validators for pickup vs delivery.
18. Block mass assignment and unknown JSON properties.
19. Separate client UI visibility from actual transmitted payloads.
20. Implement conditional invoice-info collection.
21. Disable unreviewed SDK properties.
22. Design analytics events with low-cardinality safe fields.
23. Replace raw request logging with structured safe audits.
24. Restrict carrier payloads strictly to assigned shipments.
25. Constrain the AI tool to return scoped order status only.
26. Create synthetic fixtures across 2 tenants.
27. Test that pickup collects no address/phone/notes outside required flows.
28. Test invoice absent vs requested.
29. Test malicious clients injecting `birthDate` and `isAdmin`.
30. Test mobile SDK upgrades introducing `advertisingId`.
31. Test gateway/APM/session replay using synthetic secret markers.
32. Check source health and unknown/unscannable paths.
33. Assess historic copies when removing existing fields.
34. Create a signed review record listing gates/limitations and rollback risks.
35. Draft a PASS/HOLD conclusion bounded strictly to real in-scope evidence.

### 34.2. Exercise Fixture

```yaml
exercise_ref: PRODUCTION_FIELD_MINIMIZATION_LAB_V3
state: ILLUSTRATIVE_ONLY
environment_ref: ISOLATED_SYNTHETIC_TEST
feature_ref: CHECKOUT_V3
tenant_refs: [TEST-A, TEST-B]
product_purpose_refs:
  - PRODUCT_BROWSE
  - DELIVERY_FULFILLMENT
  - INVOICE_ISSUANCE_IF_REQUESTED
  - DELIVERY_SUPPORT_CASE
expected_field_decisions:
  birth_date: REMOVE_FROM_CHECKOUT
  home_address: CONDITIONAL_HOME_DELIVERY_ONLY
  invoice_tax_id: COLLECT_LATER_ONLY_WHEN_REQUESTED
  device_advertising_id: REVIEW_OR_REMOVE
  delivery_zone: DERIVE_WHERE_APPROPRIATE
  delivery_note: OPTIONAL_BOUNDED
  raw_request_body: NOT_LOGGED
  password_or_payment_secret: NOT_IN_EVENT_OR_LOG
test_clients: [WEB_TEST, MOBILE_TEST]
mock_recipients: [CARRIER_TEST, INVOICE_TEST, AI_TEST]
source_health_required: true
release_decision: HOLD_UNTIL_VERIFIED
```

These values are **synthetic policy illustrations**, not executed test outputs and not universal rules across products.

### 34.3. Required Deliverable Artifacts

| Artifact | Contents |
|---|---|
| Purpose–field matrix | Every kept/dropped/deferred field, owner, and rationale |
| Data-flow map | `Client → gateway → API → DB/events/logs/vendors/AI` |
| API field contract | Version, conditional rules, unknown handling |
| SDK property inventory | Auto-capture flags, vendor, purpose, recipients |
| Synthetic test suite | Positive + negative fields, two tenants, SDK drift |
| Evidence register | Test run refs, source health, current config versions |
| Lifecycle plan | Historical copies, retention, and deletion/restore |
| Release decision | PASS/HOLD, approver, exceptions, limitations |
| Rollback plan | Prevents reintroducing old over-collection defaults |

### 34.4. Approach to Testing an Over-Collected Field

Simulate a mobile client transmitting `birthDate` despite its absence from the UI:
- Check outbound JSON and SDK telemetry.
- Check gateway safe logging.
- Check deserializer/DTO responses.
- Confirm absence from DB/events/caches.
- Confirm absence from vendor/test analytics properties.
- Confirm error outputs and CI snapshots stay safe.
- Issue scoped conclusions only after verifying all relevant boundaries.

### 34.5. Critical Review Exercises

**Q:** A field is never persisted to the DB, yet it travels in the HTTP request—does that pass?

**A:** Cannot claim full collection minimization. The field crossed the network/edge and may reside in gateway/log/vendor stores. Fix the client and audit upstream flows.

**Q:** With marketing consent, can we ask for all user attributes?

**A:** No. Purpose, necessity, processing scope, choice/legal rules, and recipient approval are separate decisions; every field still demands justification.

**Q:** If dropping a field spikes support contacts, should it stay?

**A:** Measure UX/quality and explore lower-data designs; the field may genuinely be necessary inside a conditional flow. Never `REMOVE` blindly when doing so breaks valid workflows.

**Q:** The source scanner sees 0 excess fields while a vendor path lacks scan permissions?

**A:** Report `UNVERIFIED_VENDOR_PATH`/coverage gap—never declare a global PASS.

**Q:** Historical backups still retain a removed field though new collection stopped—does that fail production release?

**A:** Separate **future collection prevention** from **historic copy remediation**. Release/risk authorities set the gate based on severity, evidence, legal/retention/hold rules, and owners rather than falsely declaring all copies deleted.

### 34.6. Rubric

| Criterion | Meets Standard When |
|---|---|
| Purpose/necessity | Specific decisions documented per field |
| Collection inventory | Clients/SDKs/APIs/DBs/events/logs/vendors/AI covered |
| Server enforcement | Explicit DTOs/unknown-field/conditional rules |
| Precision | Coarse/local/derived/later alternatives reviewed |
| Third parties | Recipient-specific projections, scope/regions |
| Safe telemetry | Zero raw requests/secrets where unneeded |
| Tests | Positive + negative, drift, SDK, tenant, boundary |
| Historical lifecycle | Retention/deletion/restore gaps owned |
| Governance | RACI/approver/evidence/exceptions |
| Reporting | Claims strictly bounded to current observed scope |

## 35. Common Pitfalls When Signing Off the Checklist

| Pitfall | Why It Fails | Correct Approach |
|---|---|---|
| "Short form means collection minimized." | SDKs, APIs, logs remain | Inspect actual boundaries |
| "Optional fields don't affect minimization." | Clients may auto-send | Test conditional actual payloads |
| "Server ignores it, so it's fine." | Gateway captures/logs bytes | Fix clients and ingress |
| "No DB column means not collected." | SDKs/vendors/queues differ | Full flow inventory |
| "Consent justifies every field." | Necessity/purpose still missing | Independent field rationales |
| "Encryption replaces removing fields." | Raw values still collected | Drop unnecessary collection |
| "UI masking means no raw capture." | API/DB still ingest raw | Server projections/source cut |
| "Hashed phone is anonymous." | Linkability/reversal risks | Synthetic/aggregate/protected tokens |
| "3 visible inputs means minimal." | Hidden props/permissions exist | SDK/mobile network review |
| "DOB required due to DB `NOT NULL`." | Technical coupling | Redesign contracts/schemas |
| "Vendor API accepts it, so send all." | Max schema ≠ purpose need | Recipient allowlists |
| "QA only, no purpose needed." | Nonprod copies still risky | Synthetic data governance |
| "Default unknown fields to INTERNAL." | Unclassified data path | Review/quarantine |
| "Use entity as DTO for speed." | Mass assignment, extra fields | Use-case DTOs |
| "`ignoreUnknown=false` always rejects." | Global `ObjectMapper` config | Real integration tests |
| "Flexible JSON maps carry zero risk." | Unchecked nested keys | Schema policies |
| "Collect early for later features." | Speculative collection | Collect later |
| "Exact GPS improves analytics accuracy." | Excess precision | Coarse alternatives |
| "Non-direct IDs are public." | Quasi-IDs/inference risks | Contextual classification |
| "Free text is just a string." | Captures secrets/PII | Structured inputs, guardrails |
| "User typed it, no minimization needed." | Purpose/need still govern | Guided, bounded collection |
| "File upload is one simple field." | Pages/EXIF/OCR extracts | Classify contents/metadata |
| "Data catalog exists, so fields are needed." | Inventory ≠ necessity | Owner rationales |
| "One broad analytics purpose suffices." | Too vague | Specific events/fields |
| "Keep SDK analytics defaults on." | Hidden auto-capture | Explicit vendor configs |
| "Masking passwords in replay suffices." | DOM/other text leaks | Route-level and field tests |
| "One synthetic canary PASS = prod safe." | Contexts/versions diverge | Scoped evidence |
| "Prompt rule blocks raw AI access." | Tools still retrieve raw | Source-side ACLs/projections |
| "Warehouse uses aggregates, zero raw leak." | Underlying exports/joins | Audit BI outputs |
| "Dropped from API means history erased." | Logs/backups/copies remain | Historic lifecycle handling |
| "Disabling tracking stops crash telemetry." | Independent SDK modules | Separate event path checks |
| "100% field KPI means org compliant." | Shadow sources exist | Denominators and limitations |
| "Scanner offline = zero over-collection." | Blind spot | Source-health gap |
| "No external reads means fine." | Collection distinct from exfil | Verify independently |
| "Extra field equals confirmed data theft." | Overclaiming outcomes | Rigorous evidence semantics |
| "Minimize until checkout breaks." | Functional correctness | Necessary proportionality |
| "Legal retention forces early collection." | Retention ≠ collection need | Business/legal review |
| "Approved vendor gets all fields." | Purposes vary | Projections and recipient scopes |
| "QA reads raw logs to verify." | Evidence oversharing | Safe metadata/JIT access |
| "Reviewers self-approve high-risk exceptions." | SoD violation | Delegated independent authority |
| "Pass unowned new schema field." | Unreviewed collection | Release gate review |
| "Old mobile builds don't matter." | Stale clients collect | Monitor and deprecate |
| "Rollbacks are always safe." | Old SDK defaults return | Policy compatibility |
| "Marketing field doesn't affect checkout." | Shared DTOs/autocapture | Cross-purpose reviews |
| "Device ID is technical, no label needed." | Linkable personal data | Category/context reviews |
| "Email metrics labels help debugging." | Copies PII into telemetry | Opaque/categorical labels |
| "Downstream log scrubbing suffices." | Upstream saw raw bytes | Minimize pre-send |
| "Vendor ACK proves copies gone." | Zero internal visibility | Scoped assurance |
| "One PASS lasts forever." | Config/schema drift | Event-driven re-verification |
| "Not in DB = not in requests." | Distinct boundaries | Client/gateway tests |
| "Dual-purpose fields can be used freely." | Repurposing constraints | Per-activity decisions |
| "Keep raw docs to simplify OCR." | Excess data copies | Selective extraction/TTL |
| "Owner silent means keep field." | No evidence | Escalate unknowns |
| "Over-collection is purely privacy, not security." | Expands attack surface | Security/privacy partnership |
| "Real payloads in test logs don't matter." | Secondary copies | Synthetic-first and safe logs |
| "Must tick Yes to pass checklist." | Metric gaming | `HOLD` on blockers |

## 36. Production Field Minimization Rollout Roadmap

### 36.1. Phase 0 — Scope and Inventory

- Select data products, user journeys, APIs, and mobile SDK versions.
- List fields, sources, sinks, and owners.
- Classify personal, financial, credential, behavioral, and unstructured categories.
- List downstream recipients, logs, backups, AI, and analytics.
- Identify coverage gaps and unknown paths.
- Record source health and evidence versions.

### 36.2. Phase 1 — Necessity Decisions

- Business owners define purposes and testable necessities.
- Evaluate local, derived, later, optional, coarse, and structured alternatives.
- Specify conditional rules and exceptions.
- Conduct privacy/legal reviews where applicable.
- Isolate allowed purposes across server/SDK controls.
- Freeze/reject unreviewed new sensitive fields.

### 36.3. Phase 2 — Implement

- Update UI/mobile field payloads.
- Disable unused SDK auto-capture/settings.
- Introduce explicit DTOs and validation.
- Remove legacy entity mass assignment.
- Scope event schemas and CDC outputs.
- Filter vendor/AI/BI projections.
- Implement safe structured logs/telemetry.
- Align persistence/retention data products.

### 36.4. Phase 3 — Test and Evidence

- Run positive/negative synthetic form and API tests.
- Run unknown-field, stale mobile client, and schema-diff tests.
- Run SDK/network payload and session replay checks.
- Verify zero raw PII in gateways/APM/logs.
- Test cross-tenant and wrong-recipient authorization.
- Test mock vendor/AI payloads.
- Verify source health and coverage.
- Run performance and functional regressions.
- Log findings with owners/priorities.

### 36.5. Phase 4 — Controlled Release

- Verify complete versioned field contracts.
- Confirm hard denies, active approvals, and owner decisions.
- Release via canary with safe metadata monitoring.
- Track unexpected field-path metrics.
- Halt/review on SDK drift or security incidents.
- Revalidate rollback compatibility across clients/servers/events.
- Track exception expirations.

### 36.6. Phase 5 — Sustain

- Run periodic + event-driven field inventory recertifications.
- Trigger checks on SDK/provider/AI model/flag updates.
- Maintain continuous schema-drift tests and safe canaries.
- Retire unused legacy fields with lifecycle plans.
- Remediate historic copies and test restores.
- Embed "why necessary?" into product design reviews.
- Preserve usable workflows and synthetic test fixtures.
- Measure utility/quality alongside collection reduction.

### 36.7. Never Judge Solely by "Number of Fields Removed"

Keeping a genuinely necessary field prevents customer harm, while auto-capturing one secret poses severe risk. Measure success via **evidence coverage, risk, functional correctness, residual copies, and incident trends**, rather than incentivizing blind deletion that damages business utility.

## 37. Four-Tier Evidence Audit Criteria

### 37.1. Tier 1 — Policy / Documentation

Purposes, field decisions, owners, classifications, release versions, and planned controls exist. **Does not prove implementation.**

### 37.2. Tier 2 — Config / Code

DTOs, SDK flags, event schemas, gateway/APM configs, vendor projections, and retention rules are updated. **Does not guarantee runtime correctness.**

### 37.3. Tier 3 — Tests

Positive/negative synthetic, schema-drift, SDK network, logging, and tenant/recipient tests pass with evidence. **Does not prove all production clients/devices/versions behave identically.**

### 37.4. Tier 4 — Scoped Runtime Observation

Production-safe metadata or controlled observations across chosen endpoints/versions/windows confirm live field paths/sinks. Must report source health and unknowns; vendor internal handling may remain unverified.

### 37.5. Separate Lifecycle Evidence

Historic copies/retention/deletion/restore targets have states distinct from **no-new-collection**. An app might stop collecting a field today while last week's backups lawfully retain it. DoD distinguishes prevention from remediation.

### 37.6. Sample Evidence Table

| Question | Evidence | Owner | State |
|---|---|---|---|
| Do fields serve necessary purposes? | Reviewed purpose–field matrix | Data owner | `REVIEW_REQUIRED` |
| Do UI/mobile omit extra fields? | Synthetic network tests | Frontend/mobile | `NOT_RUN` |
| Does server block unknowns/mass assignment? | HTTP integration tests | Backend | `NOT_RUN` |
| Is SDK analytics property scope clean? | SDK payload config diff | Analytics owner | `NOT_RUN` |
| Are gateway/APM free of raw bodies? | Synthetic sentinel tests | Observability | `NOT_RUN` |
| Do vendors receive strict projections? | Contract + output tests | Integration owner | `NOT_RUN` |
| Are retention/historic copies addressed? | Copy ledger/deletion plan | Data lifecycle | `REVIEW_REQUIRED` |
| Is source health complete? | Collector/SDK coverage | Assurance | `NOT_RUN` |

**None of these tests have executed in production here**; this table is a learner template.

## 38. Definition of Done for "Field Collection Minimized"

### 38.1. Scoped Release DoD

A feature/release qualifies as `VERIFIED_IN_SCOPE` only when:
1. Scope names explicit user journeys/endpoints, versions, SDKs, recipients, and sinks.
2. Field inventory is current and complete across the known eligible population.
3. Every accepted field carries purpose/necessity/owner.
4. Required/optional/conditional/later/local/derived/remove choices are implemented.
5. Unknown fields and mass assignment do not fail open.
6. Client/SDK senders do not over-collect per audited tests.
7. API/server and ingress/telemetry paths enforce controls properly.
8. Databases/events/caches/BI/vendors/AI receive only approved projections.
9. Sensitivity/granularity/retention/classification are reviewed.
10. Positive and negative synthetic tests pass.
11. In-scope production observation carries source-health proof.
12. Open critical gaps and exceptions follow release policy.
13. Historical copies/retention/remediation have separate owners/states.
14. Re-review triggers, rollback guards, and monitoring are active.
15. Risk/authority sign-off and limitations reside in the evidence register.

### 38.2. Never Force "All Yes"

If a third-party SDK's auto-properties remain unverified, mark `UNVERIFIED` and escalate. If a field is needed yet lacks a finalized legal basis, mark `LEGAL_REVIEW_REQUIRED`—do not claim `NECESSITY_PASS` is enough to ship. Report lingering historical backups separately.

### 38.3. Sample Release Decision

```yaml
decision_ref: COLLECTION-MIN-RELEASE-TEST-038
feature_ref: CHECKOUT_V3
policy_ref: FIELD_MINIMIZATION_V4
scope:
  clients: [WEB_V3, MOBILE_V3]
  endpoints: [DELIVERY_CHECKOUT, PICKUP_CHECKOUT]
  sdk_config_ref: ANALYTICS_TEST_V3
  recipient_refs: [CARRIER_TEST, INVOICE_TEST]
gates:
  necessity_matrix: REVIEW_REQUIRED
  client_payload_negative_tests: NOT_RUN
  server_unknown_field_test: NOT_RUN
  sdk_autocapture_test: NOT_RUN
  log_sentinel_test: NOT_RUN
  downstream_projection_test: NOT_RUN
  runtime_source_health: NOT_RUN
historical_data:
  review_state: PENDING
approval:
  data_owner_ref: PENDING
  release_authority_ref: PENDING
  exception_ref: NONE
decision: HOLD
status: illustrative_only
```

Do not treat test templates as valid sign-offs. Real approvals require trusted identities, evidence refs, and contract/version pinning.

### 38.4. Bounding Claims When Declaring PASS

Phrase conclusions along these lines:

"Verified Checkout V3 across Home Delivery/Pickup flows and named web/mobile versions through client payload, server DTO, event schema, gateway/SDK telemetry, and recipient tests per evidence packet; zero unapproved fields found across **tested paths and timeframes**. Unscoped third-party/internal copies and older client builds are tracked separately."

Avoid declaring "we no longer collect any unnecessary data anywhere across the company."

### 38.5. Not a Legal/Compliance Certification

Passing a technical checklist does not guarantee satisfaction of legal duties across all categories or jurisdictions. Privacy/legal and business owners make their own assessments; technical reviewers supply evidence rather than legal conclusions.

## 39. Final Production Checklist — Is Field Collection Minimized?

### 39.1. Purpose and Necessity

- [ ] Specific data product, use case, and scope defined.
- [ ] Every collected field has a named owner.
- [ ] Every field carries a sufficiently narrow purpose statement.
- [ ] Necessity is explained through testable functions.
- [ ] "Future use" fields have been challenged.
- [ ] Alternatives (derive/later/coarse/local) reviewed.
- [ ] Optional fields are never inadvertently mandatory.
- [ ] Conditional fields are collected strictly within valid business states.
- [ ] Sensitive fields carry distinct classification/controls.
- [ ] Legal/privacy reviews completed where applicable.
- [ ] Consent/choice never substitutes for necessity.
- [ ] Secondary purposes do not reuse accepted fields unchecked.
- [ ] `UNKNOWN` is never treated as acceptable.
- [ ] Rationales/owners carry evidence timestamps and versions.

### 39.2. Forms, Mobile, SDKs, and APIs

- [ ] Web forms show only fields needed for the current journey.
- [ ] Hidden/autofilled fields are never sent outside purpose.
- [ ] Mobile SDK auto-capture inventoried and version-pinned.
- [ ] Device permissions align with reviewed use cases.
- [ ] Vendor SDK event properties enforce allowlists.
- [ ] Analytics/session replay capture no unneeded raw inputs.
- [ ] API endpoints use dedicated DTOs.
- [ ] Untrusted JSON never binds directly to persistence entities.
- [ ] Unknown-field rules verified via real integration tests.
- [ ] Conditional required/optional semantics tested.
- [ ] PATCH/GraphQL nested paths enforce field allowlists.
- [ ] Zero user-supplied `purpose=approved` bypasses.
- [ ] Tenant/actor/object scopes verified server-side.
- [ ] Schema/field/SDK changes trigger reviews.
- [ ] Stale mobile versions have deprecation plans.
- [ ] Both client and server tested with synthetic values.

### 39.3. Databases, Events, Logging, and Recipients

- [ ] DB columns/JSONB/nested paths inventoried.
- [ ] Auto-generated/default fields reviewed.
- [ ] Kafka events avoid unnecessarily serializing full entities.
- [ ] CDC before-images and DLQ retention/access reviewed.
- [ ] Redis/caches/search/indexes carry defined lifecycles.
- [ ] Gateways/WAFs/CDNs do not log unnecessary raw payloads.
- [ ] App validation errors echo no raw field values.
- [ ] APM/traces/crash reports transmit safe attributes only.
- [ ] Metric labels never contain emails/phones/credentials.
- [ ] Session replay excludes sensitive routes and inputs.
- [ ] Files/OCR/EXIF/unstructured notes keep minimal scopes.
- [ ] Carrier/invoice vendor projections match recipients/purposes.
- [ ] BI underlying exports audited alongside visual charts.
- [ ] AI prompts/tools/chunks/outputs scoped by necessity.
- [ ] Third-party processor/subprocessor paths reviewed.
- [ ] No raw request bodies pasted into routine support tickets.
- [ ] Logging source health and scan coverage current.

### 39.4. Lifecycle, Testing, Governance, and Release

- [ ] Retention/deletion bound to purposes and lifecycle triggers.
- [ ] Retention clocks never reset arbitrarily upon copy creation.
- [ ] Historic field copies assigned remediation owners.
- [ ] Backups/restore reconciliation reviewed.
- [ ] Test/dev environments default to synthetic data.
- [ ] Positive AND negative collection tests executed.
- [ ] Fake sensitive markers absent from unsafe sinks.
- [ ] Actual client/SDK/network payloads verified in scope.
- [ ] CI schema-diff/review gates never fail open.
- [ ] Unscannable sources and unknowns retained in reporting.
- [ ] Critical unreviewed fields never hidden behind averages.
- [ ] Zero mass-assignment or auth bypasses post-change.
- [ ] Functional, UX, and accessibility regressions pass.
- [ ] Third-party/AI SDK updates wired to change triggers.
- [ ] Risk exceptions enforce authority, expiry, and SoD.
- [ ] Incident runbooks distinguish collection vs disclosure.
- [ ] Copy remediation verified per named target, not globally claimed.
- [ ] Rollbacks never re-enable stale auto-capture defaults.
- [ ] Production observations carry current source-health evidence.
- [ ] Checklist `PASS`/`HOLD` matches exact scope and version.
- [ ] Never misrepresent technical progress as completed STEP QA/publication outside assigned scope.

## 40. Summary: Every Collected Field Needs Explanation and Proof

An effective production review asks six questions:

1. **Why is this field needed?** Specific purpose/function/necessity, owner, and lower-data alternatives?
2. **When is it needed?** Contextual, optional/conditional, collect later, coarsened, local/derived instead of default?
3. **Who and what actually collect it?** Web/mobile/SDKs, HTTP edges, Spring Boot APIs, GraphQL/events, databases, logs, analytics, and partners/AI?
4. **Where does the field go?** Tenants, recipients, purposes, vendors, BI, caches, events, backups, and test copies—are bounds and retention defined?
5. **What blocks over-collection?** Server DTOs/allowlists, anti-mass-assignment, SDK configs, safe telemetry, source projections, schema-drift gates?
6. **What evidence justifies sign-off?** Purpose–field matrix, positive/negative synthetic tests, version-pinned source-health/runtime checks, independent review, limitations, and historic data remediation?

**Takeaway:** **"Field collection minimized" does not mean dropping a few form fields or encrypting the database.** It means proving **field-level necessity per purpose, reducing data at the source, collecting at the right moment and precision, and sharing only with authorized recipients**, while blocking uncontracted fields across APIs/SDKs/events, curbing free text, and preventing raw copies in logs, BI, backups, tests, or AI. Verify via **negative tests and scoped evidence**, never policy tables or green KPI ratios alone. Where client/SDK/vendor paths remain unobservable or historic copies linger, **preserve `UNKNOWN`/`PARTIAL` states and explicit owners**. **Mark the production checklist PASS strictly for verified versions, flows, and receivers; every new field or purpose expansion requires fresh review.**
