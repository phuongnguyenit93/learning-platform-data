# Removing Unused Fields

## Learning Objectives

After this lesson, learners can:

- Explain **removing unused fields** as a **data minimization control at the point of collection**, rather than merely masking data after it has already been collected.
- Identify which fields **are not needed for approved processing purposes**, distinguishing them from fields **rarely read or rarely shown in the UI that are still needed for business operations, security, reconciliation, or valid retention obligations**.
- Build a **field-purpose inventory** and data flow map across forms, APIs, applications, databases, events, logs, analytics, backups, test environments, and processors.
- Design input contracts using **allowlists**, schema validation, and management of required/optional fields, refusing to accept and store extra data simply because the client sent it.
- Execute changes in a safe sequence: **stop collection → stop propagation → handle existing data → remove schema**, accounting for legacy clients, backward compatibility, and disruption risks.
- Apply classification, masking/redaction, retention, and deletion to fields still needed, while eliminating copies and derivatives that no longer have a purpose.
- Establish automated tests, tracking metrics, and approval workflows when removing fields from systems containing real data.

This lesson belongs to the **Collection Data Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on inventory, classification, defining usage purpose and sharing scope, applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. Removing unused fields is the step of **reducing data right at the source** so downstream protection layers do not have to carry unnecessary information.

## 1. What Does "Removing Unused Fields" Mean?

A **field** is a unit of data collected or stored by a system: a form attribute, a request/response JSON property, a table column, an event property, a log field, file metadata, or a piece of information extracted from a document.

**Removing unused fields** means identifying and terminating the **collection, transmission, storage, or continued use** of a field that is no longer necessary or aligned with a **defined purpose**, and then handling historical values of that field in accordance with applicable policies and obligations.

For example, an account creation form only needs an identification and authentication method appropriate to the service, yet the UI currently asks for date of birth, identity document number, and home address "for later use". If the extra fields do not serve the registration purpose or any evaluated valid condition, the right solution is usually **not asking for and not collecting those fields**.

This differs from:

- **Hiding the field on the UI:** frontend does not display it, but the API still accepts it, logs still record it, or the database still stores it.
- **Making the field nullable:** the schema still contains the field and old data persists; clients can continue sending it.
- **Masking:** obscuring on display, while the original value has already been collected and remains in the system.
- **Encryption:** protecting already-collected data at rest/in transit, without explaining why collection was needed.
- **Dropping only the database column:** may lose data still subject to retention obligations, break consumers, or miss logs/backups.
- **Disabling one report:** data may still be sent to other data stores.

> Principle: **If the purpose can be accomplished without a field, prefer not collecting that field.** If the field was collected previously, also manage the removal path for historical values and related copies.

### A Simple Scenario

Suppose a customer support portal asks for three pieces of information when submitting a question: `email` to receive a reply, `message` to describe the issue, and `identity_number` because the form was copied from an identity verification flow.

For general questions, `identity_number` is usually unnecessary. Changing the field to "optional" can still cause users to submit their ID number; the backend still accepts it, and logs or exports still contain the data. A better collection-reduction approach is **removing that field from the general support flow and blocking/filtering it at the API**, while designing **a separate verification workflow** if certain actions genuinely require deeper identity verification.

This is a design example, not a claim that every support portal must use email or that every identity field is impermissible. Permissible scope depends on the service, purpose, regulations, and organizational assessment.

## 2. Why Is Field Reduction a Security and Privacy Control?

Every collected field can add:

1. **Disclosure risk:** the more raw data and copies exist, the more information can be exposed if APIs, logs, emails, staff, or vendors are improperly accessed.
2. **Misuse risk:** readily available data is easily reused for analytics, marketing, AI, or profiling beyond the original need.
3. **Governance overhead:** having to classify, authorize, encrypt, back up, retain, process data-subject requests, and delete the field across multiple systems.
4. **Data inaccuracy:** an unnecessary attribute can become stale, mistyped, or cause the system to link the wrong person.
5. **Increased attack surface:** arbitrary text fields can end up in logs, prompts, queries, or third-party systems.
6. **Operational risk:** bloated schemas, brittle ETL maintenance, harder testing and migrations.
7. **Triggered obligations:** having to verify processing conditions and applicable obligations for collected data categories, even when features do not use them.

Minimization does not mean "as few bytes as possible". Deleting fields holding transaction keys, reconciliation states, or required evidence can break business integrity. The goal is **sufficient data for valid purposes, without excess data**.

### Distinguishing Three Criteria

| Criterion | Question | What Must Not Be Inferred |
| --- | --- | --- |
| **Unused in code** | Does any program code read the field? | Not being read does not mean obligations ended or no external system uses it |
| **Unnecessary for purpose** | If the field is removed, does the approved activity still operate properly? | Not every "might be useful" wish is a sufficiently clear purpose |
| **Can stop storing or delete** | What do obligations, retention, integrity, and historical data permit? | Stopping new collection does not automatically permit deleting all old records |

All **three** must be examined before deciding to remove a field completely.

## 3. Which Fields Can Be Considered "Unused"?

There is no mechanical rule like "zero reads in 30 days means delete". Use a decision classification model:

| Field Status | Indicators | Handling Direction |
| --- | --- | --- |
| **No defined valid purpose** | Form accepts field out of habit; no owner can explain the need | Propose **stopping collection**; review existing data |
| **Not needed for current activity** | Field is used in another step but sent on every request | Split activity, form, or API; collect only when entering the needed step |
| **Duplicate** | Two fields hold the same information but only one source is used | Choose source of truth; evaluate consumers before removal |
| **Safely derivable from less sensitive data** | Only `is_verified` is needed instead of full document images | Prefer minimal outcome if quality requirements are met |
| **No longer used by any feature** | Feature retired, old job deleted, no valid processor remains | Evaluate retirement by lineage and retention |
| **For debugging or testing only** | Collecting raw bodies or device metadata just for troubleshooting convenience | Replace with minimal telemetry and synthetic tests |
| **Still needed for obligations/reconciliation** | Field does not appear on UI but is needed to verify historical transactions | Do not delete arbitrarily; restrict processing and retain per policy |
| **Unproven** | Unclear owner, consumers, legal basis, or rebuild capability | `REVIEW_REQUIRED`; do not delete or open sharing |

**"Unused" must be proven within a specific purpose, processing flow, and timeframe.** If evidence is missing, assign inventory and assessment to the owner; do not turn "don't know" into a mass deletion decision.

### Challenge Questions Before Keeping a Field

- If this field were removed today, which business step would stop working correctly?
- Does that step need the **intact raw value**, or only a status, reference code, masked portion, or aggregate count?
- Does it need to be collected **at this moment**, or only at a later step after the user takes a specific action?
- Which asset is the **source of truth**? Are duplicate copies being kept?
- What are the field's data category and protection label? Can it link to or re-identify an individual?
- Which regulations, obligations, or policies require processing/retaining that field? Is there a related assessment record?
- If the field is removed from the form, where else could it still be collected via APIs, SDKs, analytics, or logs?
- Must old data be deleted, restricted, or retained under which obligation?
- Is there fraud or transaction error risk if linking keys, verification codes, or timestamps are removed?

## 4. Creating a Field-Purpose Inventory Before Deletion

A minimal map for each field should connect **subject/entity – purpose – collection point – destination – lifecycle**. There is no need to put real user data values into the governance table.

| Metadata | Meaning | Mock Example |
| --- | --- | --- |
| `field_id` | Stable field ID | `CUSTOMER.DOB` |
| `field_name` | Name/schema path | `date_of_birth` |
| `asset_id` | Owning asset/table/form | `ACCOUNT-SIGNUP` |
| `processing_activity_id` | Consuming activity | `ACT-ACCOUNT-REGISTER` |
| `purpose_statement` | Specific purpose | `create_login_account` |
| `necessity_rationale` | Why the field and that granularity are needed | `NO_JUSTIFICATION` |
| `required_at_stage` | At which step the field is needed | `not_required_at_signup` |
| `business_owner` | Person confirming business need | `identity-product-owner` |
| `data_owner` | Person confirming source, label, and lineage | `customer-data-steward` |
| `classification` | Data label/category | `CONFIDENTIAL` per example policy |
| `sources` | Form, SDK, API, batch ingest | `signup-form-v2` |
| `consumers` | API, service, report, vendor | `legacy-profile-export` |
| `transformations` | Mask, join, OCR, ETL, derived outputs | `legacy_customer_view` |
| `retention_policy_ref` | Associated retention policy | `ACCOUNT-RETENTION` |
| `decision` | Keep, Remove, Stage-specific, Review | `REVIEW_REQUIRED` |
| `evidence_ref` | Assessment/approval evidence | `FIELD-REVIEW-EXAMPLE` |

### Example Field-Purpose Matrix

A retail product has activities for **account creation**, **delivery**, **support**, **special verification**, and **metrics reporting**. This is an example, not an assertion that a field is always needed for every business.

| Field | Account Creation | Delivery | General Support | Special Verification | Aggregated Reporting |
| --- | --- | --- | --- | --- | --- |
| `email` | May be needed if chosen as login/contact channel | May be used for confirmation | May be needed for communication | Only when needed for workflow | No raw email needed |
| `shipping_address` | Not needed at basic account creation | Needed for physical delivery when provided | Usually not needed for general inquiries | Case-dependent | No raw address needed |
| `identity_document_image` | Should not be demanded in routine signup | Not needed by default | Not needed for routine tickets | May be needed after separate review | Not needed |
| `verification_status` | Not collected from user | May be referenced depending on workflow | Only when supporting related actions | Output from verification workflow | May only need aggregated rates |
| `order_id` | Not needed for signup | Needed to look up correct order | Can link ticket | Only when relevant | Can use aggregates or substitute codes |
| `debug_request_body` | Not a business field to collect | Not a business field to collect | Not needed in default logs | Not needed | Not needed |

The final decision must define **use case, processing basis/conditions, and minimum data level**. A cell marked "may be needed" must still be inspected by reviewers; it does not automatically become approval.

## 5. Identifying Excess Fields Using Multiple Evidence Sources

An "unused fields" report from an IDE, API analytics, or database statistics can help discover candidates, but is **insufficient** for safe deletion.

### 5.1. Reading Contracts and Code Paths

Check within the assigned system scope:

- Which forms display or require entering the field?
- Which request DTOs, JSON Schemas, protobufs, GraphQL, or CSV schemas accept the field?
- Does validation rely on that field or is it simply persisted directly to an entity?
- Do business logic, rules, permissions, fraud checks, or reconciliation need the field?
- Which consumers read events or API responses? Are old client versions still active?
- Do batch/ETL, BI, exports, notifications, or webhooks reference the field?
- Do backup/restore or legacy migrations depend on the field schema?

Static analysis can spot references within a repository, but **cannot see** external consumers, dynamic queries, SQL in BI tools, vendor configurations, or periodic workflows.

### 5.2. Correlating Controlled Telemetry

You can measure **how often a field appears in schemas/requests or is accessed by consumers** using metadata without recording raw values. However:

- Low read counts do not mean the field is unnecessary: period-end reports, dispute claims, or incident recovery may be rare.
- A field **being sent frequently** does not prove it is necessary: clients may automatically send it from legacy forms.
- Detailed logging of "who read what value" can create a new personal data collection point; prefer event/field IDs and counts.
- Sampling only supports estimation; unobserved does not mean non-existent.

### 5.3. Interviewing Owners and Reviewing Obligations

Business owners confirm business requirements; data owners and security confirm schemas, sources, permissions, and risks; privacy/legal assess processing conditions, retention, and data-subject requests where applicable. If a field serves a retention obligation, verify **scope and duration** rather than treating a note saying "for compliance" as sufficient justification.

### 5.4. Evaluating Substitutability

Before keeping a sensitive field, ask:

- Can a **boolean/verified status** replace an identity document number?
- Can delivery address be moved to the **checkout activity** instead of storing it in the account at registration?
- Can a **profile reference** replace copying full contact details into events?
- Can **counts/aggregates** be provided to BI instead of raw data rows?
- Can **synthetic data** reproduce errors instead of production request bodies?
- Can granularity be reduced (day → month; exact location → region) while still serving the purpose?

Substitutions must be tested for **accuracy, authorization, quality, and inference risk**. An aggregated or pseudonymized field does not automatically become anonymous.

## 6. Data Map: Removing Fields at All Collection and Egress Points

A field may start at a form and then appear in API requests, databases, events, BI, logs, backups, and processors.

```mermaid
flowchart LR
  USER["User"] --> FORM["Form / mobile SDK"]
  FORM --> API["API intake"]
  API --> DB["Source database"]
  API --> EVENT["Event / webhook"]
  API -. "Debug/trace" .-> LOG["Log / monitoring"]
  DB --> ETL["ETL / BI"]
  DB -. "Snapshot" .-> BACKUP["Backup"]
  DB --> SEARCH["Search / RAG index"]
  ETL --> REPORT["Dashboard / CSV"]
  EVENT --> VENDOR["Processor / partner"]
  DB --> TEST["Test/staging if permitted"]
  API --> GATE{"Field allowlist / purpose"}
  GATE --> POLICY["Policy + audit metadata"]
```

In a real implementation, the **field allowlist must sit on the ingress/egress data path**, not as an isolated observation branch as in the simplified diagram. The diagram highlights the places where change scope must be checked.

To remove a field, locate and decide across:

1. **Entry points:** Which UIs, APIs, SDKs, batches, imports, webhooks, or legacy integrations still send it?
2. **Storage boundaries:** Which services/entities/collections still receive and persist it?
3. **Intermediate points:** Which message queues, dead-letter queues, retry payloads, caches, indexes, and temp files still hold it?
4. **Egress points:** Which responses, events, reports, logs, exports, partners, emails, or AI providers are receiving it?
5. **Historical storage:** Which old tables, archives, backups, test snapshots, or data transferred to processors still hold copies?
6. **Lifecycle:** What are the retention and deletion paths for each remaining copy?
7. **Reconciliation:** After the change, has it been verified that the field no longer appears on any target channel?

**Removing from the form does not mean removing from the system.** Direct APIs can still accept the field; old clients can still send it; export jobs can still read historical columns even when new users no longer provide them.

## 7. Design Principle: Collect by Purpose, Not by Entity

A common anti-pattern is using a single 30-attribute `Customer` DTO across every activity: registration, delivery, support, billing, and BI. This enables any API to collect or return fields that the specific flow does not need.

A better design is **activity-specific DTOs/contracts**.

### Example of a Non-Minimized Payload

```json
{
  "email": "example-user@example.test",
  "password": "EXAMPLE-ONLY-NOT-A-REAL-SECRET",
  "fullName": "Nguoi Dung Mau",
  "dateOfBirth": "1999-01-01",
  "identityNumber": "FAKE-ID-EXAMPLE",
  "shippingAddress": "Dia chi gia",
  "marketingPreference": true,
  "deviceFingerprint": "DEMO-FINGERPRINT"
}
```

If the purpose is solely creating an access account based on email/password in the example, fields such as date of birth, document image/number, shipping address, and fingerprint **must be justified separately** rather than stored by default. Optional fields like display name must also have a defined purpose, not be collected by default "for convenience".

### Example of a Reduced Contract

```json
{
  "email": "example-user@example.test",
  "password": "EXAMPLE-ONLY-NOT-A-REAL-SECRET"
}
```

In a real system, **passwords must never be stored in plaintext or logged**; the registration flow must use appropriate credential handling, verification, and protection mechanisms. This is only a mock payload for comparing fields, not a complete account-security API pattern.

### If a Field Is Only Needed at a Later Step

```text
Account registration
  -> collect only data needed to create and maintain login
Checkout for physical delivery
  -> only now request necessary delivery details
Sensitive identity verification (if needed and approved)
  -> separate activity, notice, permissions, and retention
Analytics/dashboard
  -> use purpose-scoped aggregates; do not expand collection upstream
```

Splitting activities is not a formal trick to evade policy: each step must still evaluate processing conditions, recipients, and copy retention.

## 8. Enforcing at the API: Allowlists, Validation, and Extra-Field Behavior

Do not rely solely on the frontend not sending a field. Clients may be legacy versions, scripts, partners, or users deliberately sending out-of-schema attributes.

### Illustrative JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "email": {
      "type": "string",
      "format": "email"
    },
    "password": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["email", "password"],
  "additionalProperties": false
}
```

`additionalProperties: false` can help **reject out-of-contract fields** at layers where this validator is applied. Note: `format: email` in JSON Schema may only be an annotation if the validator does not enable format assertion; it must not be treated as proof that the email belongs to the user. Password quality rules, abuse prevention, email verification, and credential storage are separate controls.

**Reject or ignore?**

| Strategy | Advantages | Risks and Conditions |
| --- | --- | --- |
| **Reject unknown fields** | Clear contract; detects legacy clients over-sending | May break deployed clients; requires migration and notice |
| **Ignore/drop unknown fields before storage** | Does not store excess data; reduces compatibility errors during transition | Client thinks data was accepted; needs metadata telemetry and deprecation roadmap |
| **Accept all fields via map/entity** | Temporary flexibility | Prone to mass assignment; stores unneeded data; hard to classify and govern |
| **Accept then delete periodically** | Seems simple when not modifying clients | Data already went through logs, queues, vendors, or backups; fails source minimization |

During compatibility periods, **dropping before persistence and before any egress point** can be a useful transitional step; afterward, move to rejecting if the contract allows. Ensure dropping actually happens before raw payload logging or sending data to processors.

### Java/Spring Boot Example with Narrow DTO

```java
// Illustrative example of separating request contracts.
// Authn, abuse prevention, and secret storage controls must be implemented separately.
public record RegisterRequest(
    String email,
    String password
) {}

@PostMapping("/accounts")
public ResponseEntity<?> register(@RequestBody RegisterRequest request) {
    // Do not log request or password.
    // Pass only valid fields to the registration workflow.
    registrationService.register(request.email(), request.password());
    return ResponseEntity.accepted().build();
}
```

**Note:** Using a DTO does not automatically guarantee rejection of unknown JSON properties. In some Jackson/Spring Boot configurations, unknown properties may be ignored. Check and configure deserialization/validation policy at the boundary per project requirements, especially when clear error responses are needed. Do not bind requests directly to entities containing numerous internal fields and use uncontrolled fields.

If validation annotations are used, actually enable them and integration-test with the framework. Examples must not include real passwords or write raw requests or credentials into telemetry.

## 9. Enforcing at Output: Do Not Remove Only Inputs

A system can still return excess fields to clients even after stopping new collection. For example, a profile API returns the full entity containing `identity_number` and `date_of_birth` from historical data.

Distinguish:

- **Input minimization:** accept only fields needed for the activity.
- **Storage minimization:** store only permitted fields; handle previously collected excess data.
- **Output minimization:** send only fields needed for the recipient and action.
- **Event minimization:** put only necessary data to subscribers/processors.
- **Observability minimization:** do not write raw requests/responses, tokens, and excess PII into logs.
- **Derived-data minimization:** BI, search, RAG, and summaries carry only needed information and corresponding permissions.

### Response Mapping Instead of Returning the Intact Entity

```json
{
  "accountId": "ACC-EXAMPLE-001",
  "status": "ACTIVE"
}
```

This illustrative response contains only the data the status screen requires. Because `accountId` can link to an individual, it must still be protected by authorization, tenant, and purpose; a payload with few fields is not automatically public.

### Field Allowlist for Events

```yaml
event_contract:
  name: order-status-updated
  version: 2
  purpose: notify_order_status
  allowed_fields:
    - order_id
    - status
    - occurred_at
  removed_fields:
    - identity_document_image
    - full_customer_profile
    - raw_payment_details
  destinations:
    - approved_notification_consumer
```

This is mock metadata. Verify **actual schemas on brokers/webhooks**, including retry messages, dead-letter queues, outboxes, and legacy subscribers; a YAML contract does not automatically block out-of-schema fields.

## 10. Managing Backward Compatibility When Removing Fields

Removing a field from an API or event can be a breaking change. Dropping a database column immediately can break the system due to a rarely used consumer, a period-end report, or an un-upgraded client.

One approach is **expand – migrate – contract** adapted for data minimization:

1. **Inventory and decision:** identify owner, purpose, recipients, historical data, and evidence.
2. **Expand to reduce dependency:** allow consumers to adopt the new contract; add replacement logic if needed **without increasing sensitive collection**.
3. **Stop requesting the field:** remove from UX/forms, documentation, and SDKs; stop requiring input.
4. **Stop accepting/using:** server drops or rejects before storage and egress; maintain a clear compatibility plan.
5. **Stop emitting the field:** responses, events, webhooks, and exports follow versioned/exact contracts.
6. **Migrate consumers:** update ETL, BI, mobile apps, batches, downstream systems, and tests.
7. **Handle historical data:** delete/restrict/retain per policy and obligations; update derivatives, logs, caches, and processors.
8. **Contract:** drop columns/schemas, indexes, and legacy code only after reconciling dependencies and having a safe rollback plan.
9. **Observe:** measure whether the field is still sent/read/written via metadata; verify no new copies arise.
10. **Close control:** record the decision, test results, and when the field was eliminated at each layer.

### Roadmap Diagram

```mermaid
flowchart TD
  A["Candidate field: suspected no longer needed"] --> B["Owner + purpose + obligations + lineage"]
  B --> C{"Sufficient basis to remove field?"}
  C -- "No" --> R["REVIEW_REQUIRED / keep current controls"]
  C -- "Yes" --> D["Design new contract + compatibility"]
  D --> E["Remove from forms, SDKs, and docs"]
  E --> F["Drop/reject at ingress before persist, log, egress"]
  F --> G["Stop returning/pushing field in API, events, exports"]
  G --> H["Migrate consumers and schemas"]
  H --> I["Handle historical values and copies per policy"]
  I --> J["Test, reconcile, deploy schema removal"]
  J --> K["Audit outcome and monitor for reappearance"]
```

**Stopping new collection** should be prioritized early once justified, avoiding continued data intake simply because database removal and migrations are incomplete. For fields with ongoing retention obligations, **stopping new collection** can be separated from **controlled historical storage**; do not force deletion against obligations.

## 11. Hidden Dependencies: What Can Break When Removing a Field?

| Dependency Area | Example | Control |
| --- | --- | --- |
| **Business logic** | Routing or reconciliation rules using the field | Test workflows, consult owner, replace logic with justification |
| **Database constraint** | Unique index or foreign key reference | Check constraints and replacement data approach |
| **Authentication/authorization** | Field used as user or tenant linking key | Do not delete before designing replacement authorization |
| **Fraud/risk checks** | A rarely read signal used by periodic jobs | Assess necessity and collection-reduction options |
| **Billing/audit** | Field needed for transaction reconciliation or accountability | Define purpose, retention, and granularity to keep |
| **BI/ETL** | Dynamic SQL, data warehouse, quarterly reports | Owner sign-off, period-end testing, data lineage |
| **Export/API client** | Legacy clients parsing the field or webhooks expecting schema | Versioning/deprecation, contract and partner testing |
| **Search/AI** | Embeddings, OCR, indexes built from the field | Reindex, permission sources, invalidation, and re-evaluation |
| **Data retention** | Deletion triggers based on status or timestamp | Retain attributes needed for valid lifecycle |
| **Disaster recovery** | Restore scripts or old migrations expecting the column | Test restore and compatibility before contracting |

**Do not equate "no recorded readers" with "no remaining dependencies".** Combine code review, schema inventory, controlled runtime evidence, owner interviews, and high-risk tests.

## 12. Field-Purpose Policy and Decision Evidence

An asset can have many fields; each field needs **an individual decision or purpose-grouped decision**. The following YAML sample uses mock data to represent governance state.

```yaml
review_id: FIELD-MINIMIZATION-EXAMPLE-014
asset_id: ACCOUNT-SIGNUP-REQUEST
activity_id: ACT-ACCOUNT-REGISTER
owner_role: account-product-owner
privacy_review_role: data-governance

fields:
  - field: email
    necessity_status: REQUIRED_FOR_APPROVED_WORKFLOW
    collection_stage: registration
    permitted_purpose_ref: ACCOUNT-LOGIN-CONTACT
    action: KEEP_WITH_CONTROLS

  - field: identity_document_image
    necessity_status: NO_REGISTER_PURPOSE_JUSTIFICATION
    current_ingress: registration-form-and-api
    classification: RESTRICTED
    proposed_action: STOP_COLLECTING_AND_REMOVE
    old_copies_review_required: true

  - field: shipping_address
    necessity_status: NOT_NEEDED_AT_REGISTRATION
    proposed_action: MOVE_TO_DELIVERY_WORKFLOW
    retention_review_required: true

  - field: device_fingerprint
    necessity_status: UNASSESSED
    proposed_action: REVIEW_REQUIRED
    evidence_ref: null

controls:
  strict_request_contract_ref: ACCOUNT-REGISTRATION-SCHEMA-V3
  ingress_unknown_field_policy: REJECT_AFTER_COMPATIBILITY_PHASE
  raw_request_logging: forbidden
  response_field_allowlist_ref: ACCOUNT-RESPONSE-V3
  downstream_inventory_required: true

lifecycle:
  historical_data_action: PER_FIELD_AND_PER_PURPOSE_REVIEW
  retention_policy_refs:
    - ACCOUNT-RETENTION-APPROVED
  processor_copy_review_required: true

decision:
  status: UNDER_REVIEW
  approver_role: privacy-authority
  evidence_ref: null
```

This is a **learning sample**, not deployment commands for a DLP/IAM product or approved evidence. Values `UNASSESSED`, `REVIEW_REQUIRED`, and `UNDER_REVIEW` mean it is not yet permitted to infer that removing the field will be safe or that obligations are met. For a field with newly discovered risk, collection/sharing may be restricted under policy while under review, but historical deletion decisions require sufficient basis.

## 13. Data Minimization with Unstructured Data

Not every field is an explicit column. Forms may allow free uploads, tickets may contain paragraphs with ID numbers, PDFs may carry metadata, images may contain personal details, or audio may contain contact numbers.

### Example: Collecting Files for Technical Support

A user sends a screenshot to describe a bug. The image may contain:

- Emails, phone numbers, and other people's names in the corner of the screen.
- Tokens or API keys on a control panel.
- Transaction details, addresses, or chat contents.
- Image metadata or filenames associated with users.

**Do not collect full files if the request can be resolved using error codes, timestamps, and concise descriptions.** When images are truly necessary, guide users to mask unrelated details, apply inspection/redaction before transferring to broad-access teams or vendors, and control retention.

A parser/OCR can extract new fields from documents. Those derived fields also need **purpose, source, labels, recipients, and deletion paths**. Do not interpret "we only store OCR text" as having eliminated identifying data.

### Free-Text Fields Require Caution

A form with an unconstrained `notes` or `description` field can receive any sensitive data. Removing excess schema fields can be paired with **designing input prompts, limiting submitted data, and controlling free-text content**; these are supplementary measures and do not guarantee every user enters data properly.

## 14. Removing Fields from Logs, Traces, and Analytics

A field removed from a form API may still have entered secondary collection channels:

- Debug middleware automatically logging **request/response bodies**.
- Access logs containing query strings with identifiers.
- Exceptions/stack traces interpolating field values.
- Session replay or analytics SDKs auto-capturing DOM text.
- Events sending full user/order objects.
- APM traces storing arbitrary attributes like email or token.
- Dead-letter queues retaining failed payloads for days.
- BI warehouses receiving full copies "just in case".

### Priority Controls

1. **Use telemetry allowlists:** correlation ID, error code, outcome, event type, timestamp, and needed counts.
2. **Strip raw fields at the source** before collectors/processors; masking in a log dashboard does not delete copies already transmitted.
3. **Stop sending excess fields via SDKs** or client analytics; avoid uncontrolled DOM text capture.
4. **Evaluate historical logs** for high-risk fields already collected; handle per retention, purpose, and obligations.
5. **Test error paths:** timeouts, retries, debug mode, exceptions, trace sampling, and failed transactions.
6. **Control log export permissions** and processors/subprocessors with access.

### Example of Minimal Telemetry Event

```json
{
  "event": "signup_validation_failed",
  "requestId": "REQ-EXAMPLE-104",
  "errorCode": "EMAIL_FORMAT_INVALID",
  "field": "email"
}
```

The event does not need to copy the failing **email value** or password. However, `requestId` or sequences linking events may still relate to a user in context; access, purpose, and retention must still be restricted.

## 15. Removing Fields from Databases: Not Just DROP COLUMN

After stopping collection and usage of a field, old data in storage may need reduction. Yet a column-drop statement does not automatically handle:

- Values in **backups/snapshots**.
- History/audit tables or change data capture.
- Caches, search indexes, OCR outputs, RAG chunks/embeddings.
- Data lakes, staging, BI warehouses, CSV exports.
- Replicas, temporary files, logs, dead-letter queues.
- Copies already sent to vendors or processors.
- Fields carrying the same information under another name or in derived datasets.

### Illustrative Migration Plan

| Phase | Action Items | Evidence |
| --- | --- | --- |
| **Identify** | Confirm purpose, owner, dependencies, retention, and labels | Asset/consumer list, decision |
| **Stop ingress** | Stop accepting/storing new field; remove from UI and SDKs | Contract/integration tests, egress test |
| **Stop use/propagation** | Stop queries, events, exports, ETL, and indexes | Data lineage and consumer sign-off |
| **Evaluate old values** | Distinguish deletable data from data with valid obligations | Retention decision per asset |
| **Purge/restrict** | Delete or restrict values in applicable stores | Job results, re-read verification, exceptions |
| **Schema contract** | Remove columns/indexes/properties once dependencies are gone | Migration and rollback/restore tests |
| **Reconcile** | Reconcile logs, backups, processors, downstream systems | Scope completion and pending report |
| **Monitor** | Detect reintroduction or legacy clients | Metrics and alerts |

An illustrative SQL migration (reference only, **do not run on real data**):

```sql
-- Execute only after dependency analysis,
-- approvals, retention decision, and recovery plan are in place.
ALTER TABLE account_profile DROP COLUMN obsolete_field;
```

This statement **does not delete exported files, logs, or backups**; it can also break consumers. In real products, migration syntax and behavior depend on the database. Do not use illustrative code as a production runbook.

### For Fields with Ongoing Retention Obligations

You can stop collecting new field values and move historical values into a policy-restricted scope, preventing routine APIs from viewing/exporting them. When the retention basis expires, process deletion via the corresponding workflow. Implementation must avoid creating unnecessary additional copies and provide evidence of who is authorized to access during the retention period.

## 16. Retention, Deletion, and Copies of Legacy Fields

**Stopping collection** and **deleting collected data** are two related but distinct decisions. Historical data may need to be handled across several scenarios:

| Scenario | Governance Direction |
| --- | --- |
| Field collected with no valid remaining purpose and no valid retention obligation | Evaluate/execute deletion or data reduction per applicable policy |
| Field needed for an open transaction | May continue storing/restricting while the purpose remains valid |
| Field with a defined retention obligation | Retain within exact approved scope, permissions, and duration; do not reuse arbitrarily |
| Field with derived/aggregated copies | Evaluate identifiability, independent purpose, permissions, and output retention |
| Field present in backups or archives | Apply retention schedule and policy-governed restore/deletion; do not promise instant deletion if unverified |
| Field shared with a processor | Request restriction/deletion/return per agreements and applicable responsibilities; record evidence |

### Data Removal Graph via Lineage

```mermaid
flowchart TD
  A["Field decided for collection stop"] --> B["Stop form/API/SDK ingest"]
  B --> C["Locate sources and copies via field lineage"]
  C --> D["Database / archive / replica"]
  C --> E["Event / log / DLQ"]
  C --> F["BI / CSV / search / RAG"]
  C --> G["Backup / test / processor"]
  D --> H["Apply retention, deletion, or valid restriction"]
  E --> H
  F --> H
  G --> H
  H --> I["Verify each destination and exception"]
  I --> J["Record outcome / evidence / remaining obligations"]
```

**Do not delete linking keys needed for reconciliation without designing a replacement.** For example, `transaction_id` may rarely be displayed yet be critical to prevent duplicate writes, trace business state, and correct errors. Dropping a field solely for high sensitivity without assessing integrity can cause new harm. The goal is reducing excess data, not breaking data **sufficient** for valid operations.

### Restoring from Backup

Old backups may contain fields already removed from the current schema. After restore, verify **schema migrations, re-collection prohibitions, deletion/restriction states, and downstream policies** before reopening APIs. Do not allow recovery to inadvertently re-expose a field previously deleted under an active decision.

## 17. Excess Fields in AI, OCR, and RAG

AI systems can amplify risks from processing unnecessary data:

- **Prompt construction:** passing an entire customer object into a prompt even when the query only needs status.
- **OCR:** extracting every field on an identity document when the business logic only needs to verify one attribute.
- **Chunking/indexing:** indexing documents containing retired fields.
- **Embedding:** generating derivatives from sensitive sources; do not automatically assume vectors are anonymous.
- **Model output:** summaries reproducing unnecessary fields or inferring additional information.
- **Training/evaluation:** reusing collected data for another purpose without separate assessment.
- **Monitoring:** writing raw prompts/responses to external logs without controls.

### Use Case: Record Status Assistant

If an authorized user asks "Has this ticket been verified?", the system can fetch `verification_status` from an authoritative source. There is no need to send document files, OCR text, and full record history to the model.

Suggested flow:

1. Authenticate and verify the requester's relationship to the ticket, tenant, and purpose.
2. Query the **minimal status field** from the right source.
3. Send only necessary data to approved tools/processors, or return directly without invoking a model.
4. Do not log raw inputs/outputs outside policy.
5. Attach source, version, ACL, and retention to derivatives/caches if any.
6. When the source is modified or deleted, update derived data and caches along lineage.

A shared answer cache keyed only by question while ignoring user/tenant can leak data even after the source API removed the field. Inspect **RAG egress points and caches** independently.

## 18. Roles and Approvals for Field Removal

| Role | Responsibility |
| --- | --- |
| **Business/process owner** | Define purpose, justify whether a field is needed or not, approve business changes |
| **Data owner/steward** | Maintain inventory, source of truth, classification, lineage, and historical data |
| **Engineering/API owner** | Update forms/DTOs/validation, migrations, API/event contracts, and tests |
| **Security** | Review permissions, egress, logs, secrets, bypass or mass-assignment tests |
| **Privacy/Legal where relevant** | Assess purpose, processing conditions, retention, and obligations regarding personal data |
| **SRE/operations** | Control backup/restore, rollout, monitoring, and legacy data status |
| **Processor/vendor owner** | Verify shared data, contracts, subprocessors, stopping transmission, and handling old copies |
| **Authorized approver** | Confirm decisions and conditions under organizational authority |

Developers can point out fields no longer referenced in code, but should not **unilaterally bulk-delete data with retention obligations or break reconciliation**. Conversely, do not retain a sensitive field indefinitely just because "some report might need it" without stating owner, purpose, and duration.

### What a Review Decision Should Record

- `field_id`, `asset_id`, source, version, and scope of affected data.
- Old/new purpose or reason no longer needed.
- Owner, consulted parties, and approver per policy.
- Data label, data subjects, and risk analysis of removal.
- Consumers/downstream systems, ingress and egress points checked.
- Collection-stop plan, rollout, migration, and rollback.
- Retention and handling of historical/backup/processor copies.
- Tests, verification evidence, and open exceptions.

## 19. Automated Tests to Prevent Fields from Returning

### Test Matrix

| Scenario | Expected Result |
| --- | --- |
| New signup form omits `identity_number` | Not required, not displayed, and not prompted for signup |
| New client sends valid contract | Activity succeeds with minimal fields |
| Client attempts to send removed field | API rejects or drops **before storage/log/egress** per policy phase |
| Frontend removed field, but API still accepts raw field via direct call | Integration test detects any remaining persistence path |
| Invalid validation request causes exception | Logs do not contain password, ID number, or excess request body |
| Response returns entire entity | Contract test detects excess fields outside output allowlist |
| Event/webhook still contains `identity_document_image` | Producer schema test rejects payload or strips field |
| Legacy client expects deprecated field | Compatibility test reflects published behavior without silent unintended data loss |
| BI dashboard only needs counts | ETL provides aggregates only, no raw identity fields |
| OCR job sends entire file when only one approved region is needed | Field/page minimization test and egress review |
| RAG prompt contains raw profile when query only asks status | Prompt inspection using synthetic data detects and blocks |
| Search index/cache still holds old field | Reindex/invalidate and test search no longer returns field |
| Staging copies production containing removed field | Disallowed by policy; prefer synthetic dataset |
| Backup restores old column into new schema | Migration/reconciliation runbook blocks field re-exposure |
| Processor continues receiving field via old webhook | Destination contract test and vendor review detect |
| Field under valid retention obligation is proposed for immediate deletion | Review blocks improper deletion; restricts processing instead of keeping broad access |
| Field gets downgraded in label because it is unused | Do not auto-downgrade; label/lifecycle assessed separately |
| Dev team adds similar field under a new name | Schema diff + field-purpose review detects reintroduction |

### Mock JavaScript Test for Allowlist

```javascript
// Illustrative code testing DTO/payload, using no real data.
const allowed = new Set(["email", "password"]);

function filterRegistrationPayload(input) {
  const output = {};
  for (const key of Object.keys(input)) {
    if (allowed.has(key)) output[key] = input[key];
  }
  return output;
}

const sample = {
  email: "example-user@example.test",
  password: "FAKE-ONLY",
  identityNumber: "FAKE-ID-NOT-REAL",
  debugPayload: "FAKE-DATA"
};

const filtered = filterRegistrationPayload(sample);
console.assert(Object.keys(filtered).length === 2);
console.assert(!("identityNumber" in filtered));
console.assert(!("debugPayload" in filtered));

// Production must also validate types, provenance, and authn/authz,
// avoid logging passwords, and prevent mass assignment in the ORM.
```

The function only demonstrates **selecting fields via an allowlist before storage**. It does not itself validate data formats, user permissions, subject consent, password strength, or where secrets are handled. When nested fields exist, design allowlists for **both nested objects and arrays**; filtering only the outer layer does not stop excess data inside an allowed object.

### Contract Test for Nested Payloads

```json
{
  "contact": {
    "email": "example@example.test",
    "identityNumber": "FAKE-ID-EXAMPLE"
  },
  "purpose": "account_registration"
}
```

If only `contact.email` is permitted while code accepts the whole `contact` object, `identityNumber` can still slip through. The backend needs explicit mapping or appropriate schema validation for nested properties. A client-declared `purpose` field must not be trusted automatically; the server must bind the request to an **approved workflow**.

## 20. Measuring Data Minimization Effectiveness

Metrics should reflect **genuine data reduction** and **no functional harm**:

| Metric | Meaning | Note |
| --- | --- | --- |
| Number of fields without purpose/owner still in forms/APIs | Governance debt | Distinguish unassessed fields from truly excess fields |
| Percentage of requests using minimal contracts | New client adoption | Count metadata; do not store raw payloads |
| Number of fields removed from ingestion and egress | Data limitation effectiveness | Do not count only UI-hidden fields |
| Percentage of APIs/events with field allowlists and contract tests | Control coverage | Check nested fields, versions, and error paths |
| Number of copies containing deprecated fields | Lifecycle coverage | Include BI, logs, backups, tests, processors |
| Percentage of fields with retention decisions | Historical data readiness | Do not default to deleting everything |
| Recurrence count of retired fields | Schema/policy drift | Monitor SDKs, webhooks, analytics, and BI |
| Business error count post-migration | Safety of removal | Evaluate both false removals and backward compatibility |
| Excess data leaks into logs/AI/processors | Remaining egress risk | Requires response, not just recording statistics |
| Time to close field-removal reviews | Governance execution | Fast reviews lacking evidence are not success |

Do not measure only database storage saved. A change dropping a 1 MB column while still sending identity photos to a processor may not solve the problem. Conversely, removing a small field that enables cross-source identity linkage can significantly reduce risk.

## 21. Common Mistakes

1. **Keeping all fields "for future analytics":** lacks a specific purpose and increases reuse risk.
2. **Equating "unread by code" with "deletable":** overlooks obligations, external consumers, infrequent jobs, or source data needed for reconciliation.
3. **Thinking removing from frontend is enough:** APIs, old SDKs, CLIs, or imports still accept/store it.
4. **Turning required into optional and calling it minimization:** data can still be collected and copied.
5. **Saving raw requests then filtering before the database:** logs, queues, and monitoring already received excess data.
6. **Returning intact entities:** outputs contain out-of-purpose fields even when hidden in UI.
7. **Sharing one DTO across all activities:** prone to mass assignment or field leakage among signup, support, and billing.
8. **Dropping columns immediately:** consumers, period-end reports, constraints, or restores may fail.
9. **Deleting only from the primary database:** overlooks data warehouses, caches, search indexes, OCR, RAG, backups, tests, and processors.
10. **Deleting an integrity-critical field too early:** loses linking keys or valid reconciliation evidence.
11. **Not managing contract versions and legacy clients:** breaking changes occur without a plan.
12. **Not classifying deprecated fields:** historical data still carries labels/risks; deprecated does not mean public.
13. **Treating encryption as a substitute for collection reduction:** recipients who can decrypt still obtain unneeded information.
14. **Treating tokens/embeddings/summaries as anonymous:** derived data can still reveal or link individuals.
15. **Not monitoring data reappearance:** new SDK versions or BI pipelines recreate retired fields.
16. **Using real data in field-removal test suites:** creates extra environments and logs containing identifiers/secrets.
17. **Not recording evidence:** unclear who approved field removal, scope, and historical retention.
18. **Leaving debug logs unchanged** after removing fields: egress points still carry source data.
19. **Not checking processors/subprocessors:** data continues flowing to vendors under old contracts.
20. **Trusting client-sent `purpose` or `classification`:** callers can self-declare to bypass policy.

## 22. Comprehensive Practice Exercise

A company operates a support portal and commerce service. The `create-account` form currently requests `email`, `password`, `full_name`, `date_of_birth`, `identity_document`, `shipping_address`, and `marketing_source`. The application uses the same `CustomerDTO` for the form, profile API, support tickets, delivery webhooks, and BI. When a request fails, middleware logs the entire JSON body. The database holds three years of history; a data lake, test environment, and OCR processor hold several copies.

The product team asks to **reduce data right at registration** while preserving checkout, support, and workflows that genuinely require verification.

### Tasks

1. Build a **field-purpose matrix** for signup, checkout, general support, special verification, and BI reporting. For each field, propose `KEEP`, `REMOVE_FROM_SIGNUP`, `COLLECT_LATER`, or `REVIEW_REQUIRED`.
2. Propose a minimal signup JSON contract and a strategy for handling unknown fields while legacy clients remain active.
3. Identify at least eight places outside the UI where old fields must be checked.
4. Design a **stop ingress → stop propagation → historical lifecycle → contract** roadmap; specify controls while consumers/backups remain dependent.
5. Write two positive tests, five negative tests, and one restore/migration test.
6. Draft a review record containing owner, purpose, classification, evidence, decision, retention, and verification results.
7. Explain when historical values may be deleted, when retention must be restricted under obligations, and why decisions cannot rely solely on a field being "unused".

### Suggested Answer

| Field | Suggested Decision at Signup | Rationale |
| --- | --- | --- |
| `email` | `KEEP` if chosen as necessary login/contact channel | Specific purpose; still requires protection |
| `password` | `KEEP_WITH_SECRET_CONTROLS` if service uses passwords | Credential protection; never log or store cleartext |
| `full_name` | `REVIEW_REQUIRED` or optional with clear purpose | Not automatically needed for a basic account |
| `date_of_birth` | `REMOVE_FROM_SIGNUP` if no defined need/condition exists | Excess data, identity risk |
| `identity_document` | `COLLECT_LATER` if needed only in approved special verification | Separate activity, permissions, processor, and retention |
| `shipping_address` | `COLLECT_LATER` at physical delivery checkout | Not needed during general account creation |
| `marketing_source` | `REVIEW_REQUIRED` | Must justify measurement purpose and reduce granularity; do not auto-collect raw attribution |

**Contract:** create a separate `RegisterRequest` with only needed fields; stop logging raw requests; run a drop-before-persist or reject phase per compatibility plan and test the API directly. Do not trust the large `CustomerDTO` as the request contract.

**Eight places to check:** API requests/responses, legacy SDKs/mobile clients, databases/history, events/webhooks, BI/data lake, logs/APM, backups/restores, test/staging, OCR processors, and search/RAG. Record that each field may exist across multiple sources/destinations.

**Positive tests:** signup with minimal payload succeeds; checkout collects address if and only if delivery is required. **Negative tests:** direct API sends `identity_document` to signup; API response leaks removed field; logs contain raw password; webhook sends identity image; BI receives raw profiles; RAG uses raw identity document for a status question. **Restore test:** restoring an old snapshot must apply migrations and deletion/restriction policies before opening the system.

**Historical data:** each field requires its own retention and obligation assessment, copy scope, and handling policy. Data that must still be kept cannot be arbitrarily deleted, yet must not continue being used for expired purposes. Where a field can be deleted, handle related destinations and record evidence; do not claim all copies vanished unless verified.

### Self-Check Questions

- Does a field disappearing from the UI prove the backend no longer stores it?
- After removing a field from the request contract, do we still need to care about responses, events, and copies?
- Does using `additionalProperties: false` automatically remove a field from all APIs and historical data?
- Can a low-entropy, rarely used field still be identity data?
- Does stopping collection of a field mean all backups can immediately be deleted?

All five answers are **no**. Verify at boundaries, purposes, lineage, dependencies, and lifecycles according to actual policy.

## Key Takeaways

**Removing unused fields is a data-reduction decision at collection time, not merely deleting an input box or a database column.** Prove the field is unnecessary for the approved activity, reconcile obligations and consumers, and then **stop accepting/sending/storing new values at the source**. Next, handle historical data through retention, deletion, or properly scoped restriction; inspect logs, caches, BI, backups, test data, processors, and AI/RAG. A strong solution combines **field-purpose inventory, activity-scoped contracts, server-side allowlists, versioned migrations, lineage, testing, and review evidence**, keeping data both minimal and sufficient for valid business operations.
