# Optional Field Review: Reviewing Optional Fields to Minimize Data Collection

> **Chapter:** Collection Data Minimization  
> **Scope:** Determining which data fields truly need to be requested, received, stored, or forwarded in each task; governing fields labeled "optional" across forms, APIs, databases, events, logs, analytics, and test environments.

## Learning Objectives

After this lesson, learners can:

1. Explain **optional field review** and distinguish "not mandatory to enter" from "having a legitimate processing purpose and needing collection".
2. Review an optional field by **specific purpose, necessity level, minimum granularity, recipients, privacy impact, and lifecycle**.
3. Distinguish **required, optional, conditionally required, derived, and prohibited**; avoid situations where the UI says "optional" while the backend or workflow silently forces input.
4. Build a **field inventory** and a purpose–field–collection-condition–granularity–retention matrix; handle free text, file uploads, and sensitive metadata.
5. Design forms and APIs to **not accept, not store, and not propagate unnecessary fields**, including controls for out-of-schema fields.
6. Properly handle differences between **omitted field, null, empty string, false, and existing stored values** in create/update APIs.
7. Connect reviews with classification labels, masking, authorization, events, logs, caches, backups, data warehouses, test data, and data deletion.
8. Design change-approval workflows and end-to-end tests, monitoring effectiveness without turning measurement into another source of personal data collection.

## 1. What Is Optional Field Review?

**Optional field review** is the activity of examining data fields that are **not mandatory to complete a task in every scenario**, in order to decide:

- Does the field **truly need to be collected** under a defined purpose?
- If needed in some cases, what is the **trigger condition**?
- Can it be replaced by **less granular data, derived values, bounded choices, or ephemeral processing**?
- Who is permitted to view or forward the value, and until when must it be kept?
- What must the system do when the user **skips, declines to provide, or deletes** that value?

Saying "optional" only describes an attribute of the UI or input contract. It **does not prove** that the data should be collected, used for other purposes, or retained indefinitely.

Example: an account creation form has a **date of birth** field marked "optional", described as serving personalization. If current features do not use date of birth, that field may be **unnecessary collection** even though users are not forced to enter it. The preferred option may be **removing the field from the form and API**, rather than keeping it simply because the backend already has the column.

### 1.1. Minimization Starts Before the "Submit" Button

Systems often think of masking or encryption **after data has already been collected**. Yet for unneeded fields, a stronger solution is:

1. Do not display the question.
2. Do not require the client to send the field.
3. Do not let the backend freely accept extra fields.
4. Do not store the field in records, logs, or queues.
5. Do not transmit it to unneeded consumers or vendors.
6. Reconcile and handle legacy data still existing if the feature removed the field.

That is the difference between **reducing data at the source** and **protecting data mistakenly collected**.

## 2. "Optional" Does Not Mean "Necessary"

| Statement | What Is Actually Guaranteed | What Is Not Guaranteed |
| --- | --- | --- |
| "The field is optional" | Can be skipped on a properly designed screen | Having a valid collection reason and purpose |
| "Users enter it themselves" | The user took action to supply a value | Having a processing basis for every use or recipient |
| "It is encrypted" | A protection control exists for stored/transmitted data | That the data needed collection or retention |
| "Internal use only" | Processing scope may be restricted | That every employee needs to view or have access |
| "Database column exists" | Storage design previously supported that field | That current features still need the field |
| "Might be useful in the future" | A hypothesis about later use cases | Current purpose, conditions, and processing duration |
| "There is a skip button" | Can skip inputting at that moment | No indirect coercion at a later step |
| "We only keep it for analytics" | A broad purpose description exists | That field set, granularity, recipients, and controls are appropriate |

**Decision Question:** If the field is not provided, is the current purpose **impossible to fulfill** or does it merely need **a lower-data design**?

If truly unneeded, **remove it from the collection path**. If needed only in one branch, **collect conditionally** instead of showing/accepting it by default for everyone.

## 3. Placing Fields in a Five-State Classification System

To review clearly, each field for a specific purpose can hold one state:

| State | Operational Definition | Illustrative Example |
| --- | --- | --- |
| **Required** | Mandatory for all valid cases of the task | Product ID when ordering a specific product |
| **Optional** | Supports a clear convenience while the task still succeeds without it | Gift recipient note, if a gift messaging feature exists |
| **Conditionally required** | Needed only when a verified business condition occurs | Apartment unit when delivering to a building requiring it |
| **Derived / lookup** | No need to ask the user because it can be fetched from an authorized source or minimally derived | Service zone code for fee calculation from entered delivery location |
| **Do not collect** | No sufficiently clear current purpose or harm outweighs need | Date of birth in a feature that only sends order confirmations |

One field can be **Required in workflow A, Optional in workflow B, and Prohibited in workflow C**. Therefore, the review state must attach to **purpose + action + subject type + condition**, not be permanently fixed to a column name.

### 3.1. Adding a "Pending Review" State

If an owner has not yet provided evidence of necessity, mark **needs_review** in metadata and **do not deploy a new collection path** until clarified. Never turn "unclear" into "optional" just to keep a field by default.

## 4. Four Optional Layers Often Confused

A field may be optional at one layer yet mandatory or silently collected at another layer.

| Layer | Verification Question | Typical Flaw |
| --- | --- | --- |
| **UI / UX** | Can the user genuinely skip it? | Marked "optional" yet the Continue button still errors |
| **API / request contract** | Does the server accept omitting the field? | JSON validator still requires a field dropped from UI |
| **Business logic** | Does the task work when the value is missing? | Service calls another API and pulls unneeded extra data |
| **Storage / downstream** | Does omitting the field generate defaults or copies? | ORM writes empty string, request logs or ETL auto-fill it |

Example: the UI allows leaving **secondary phone number** blank, yet the backend assigns it equal to the primary phone number and emits both fields into events. The system has **fabricated and duplicated a field as if provided**, even though the user did not enter it.

Reviews must trace **end-to-end behavior**, not just the "Optional" label on a form.

## 5. Building a Field Inventory Before Evaluation

Fields to collect may appear in forms, request DTOs, database schemas, file uploads, paper forms, webhooks, SDKs, or vendor systems. The inventory should be compiled from **actual flows**.

| Inventory Attribute | Meaning |
| --- | --- |
| Field ID + path | Stable identifier, e.g., profile.optional_birthday |
| Entry point | Form, API, mobile SDK, webhook, OCR, import |
| Data category | Contact, financial, identity, health, location, free text |
| Classification | Sensitivity label per approved taxonomy |
| Processing purpose | Specific purpose receiving the field |
| Field state | Required, optional, conditional, derived, do_not_collect |
| Trigger | Appearance condition, verified from which source |
| Necessity rationale | Why a less granular field cannot be used |
| Data precision | Exact day, month, region, status flag, or other detail |
| Source/actor | Who supplies it; is it available from another permitted source |
| Recipient | Which services, roles, or partners truly need it |
| Storage/copies | Database, cache, events, logs, analytics, backups, test |
| Retention rule | Start/end triggers and approved exceptions |
| Review owner | Who confirmed the decision and when to re-review |
| Evidence | Tests, aggregated metrics, or concrete necessity records |

There is no need to attach real user values to the inventory. **Field metadata and descriptive evidence** are typically sufficient to explain the design.

### 5.1. Data Paths to Map

~~~mermaid
flowchart TD
    U[Form or client] --> A[API ingress: purpose and allowlist]
    A --> B{Field needed for current task?}
    B -->|No| C[Do not accept or strip from processing]
    B -->|Conditional| D[Check trusted condition]
    B -->|Yes| E[Validate and reduce granularity]
    D -->|Condition met| E
    D -->|No| C
    E --> F[Business service]
    F --> G[(Scoped storage with lifecycle)]
    F --> H[Consumers receive permitted subset]
    F --> I[Logs/metrics operational metadata only]
    G --> J[Retention, deletion, and copy checks]
~~~

This flow is a design model, not a product that automatically guarantees policy. Specifically, the step **Do not accept or strip from processing** needs an explicit decision for excess requests: reject or filter under control, avoiding silent saving at the logging layer.

## 6. Field–Purpose–Necessity Matrix

Suppose an ordering platform has functions for account creation, delivery, gifting, and operational reporting:

| Field | Specific Purpose | Proposed Status | Rationale and Limits |
| --- | --- | --- | --- |
| Account ID | Identify account in the system | Required or system-generated | No need to ask users for auto-generated IDs |
| Contact email | Send notifications via chosen email channel | Conditional | Do not force everyone to enter email when another valid channel exists |
| Shipping address | Deliver to selected location | Conditional | Only for home delivery, not for pickup-point collection |
| Apartment unit | Identify drop-off point inside building | Conditional/Optional per workflow | Do not ask on all addresses; consider one short supplemental field |
| Delivery note | Special instructions for delivery trip | Scoped Optional | Avoid entering card details, health data, and secrets |
| Exact birth date | Send order status | Do not collect | No need for this task |
| Region code | Report orders by area | Derived/aggregated | No need to retain raw address in warehouse |
| Gift message | Print gift card | Optional when gift option selected | Separate retention duration and recipients |
| Alternate contact number | Delivery coordination in special cases | Conditional needing review | Do not ask all users "just in case" |

This table is a design example, not a policy for every product. A service with specific identification obligations or safety requirements may need additional fields, but requires **clear demand source, conditions, and permissions**.

### 6.1. Matrix Does Not Just List Names

For each field, record the **review output**: Keep, Make conditional, Derive, Reduce precision, Split purpose, Remove, or Needs evidence. One field can be **kept for one workflow** and **removed from another**. Never let a "Keep" conclusion become permission to use it everywhere.

## 7. How to Evaluate Field Necessity

A structured question set:

1. **Purpose:** Which existing feature does the field serve? Can the objective be clearly stated and verified?
2. **Necessity:** If the field is dropped, does the operation still complete properly? Is the field mandatory in all cases or only one branch?
3. **Lower-data alternatives:** Can a status flag, age group, region code, reference ID, count, or already-verified data be used?
4. **Source:** Must the user be asked, or can it come from an already-permitted and appropriate source? Fetching from another source is also processing requiring assessment.
5. **Granularity:** Is full day/month/year really needed or only a range? Exact location or region code?
6. **Risk:** Is the field personal, health, identity, financial, location, or free-text data? What is the impact of exposure/error?
7. **Recipients:** Who needs raw data; who only needs derived results?
8. **Lifecycle:** Are there approved completion events, duration limits, and deletion mechanisms?
9. **Experience:** Can users genuinely skip it without being nudged through misleading UX?
10. **Evidence:** Is the data actually used in current features or just a hypothesis that "it might be used later"?

If **purpose, necessity, and recipients** cannot be answered, consider **not collecting** until review completes. For safety features or specific retention obligations, evaluate with accountable owners rather than deleting blindly.

### 7.1. Do Not Use Completion Rate as the Sole Metric

High user entry rates can result from prominent UI placement, ambiguous wording, autofill, or misunderstanding it as mandatory. This **does not prove the field is necessary**. Low fill rates are also insufficient to delete a field needed only by a specific user group.

Combine **aggregated quantitative data** with business requirements and impact assessments.

## 8. Minimization Decisions: Remove, Reduce, Ask Just in Time

Options are not limited to "required" or "optional":

| Decision | When Applicable | Key Check |
| --- | --- | --- |
| **Remove field** | No sufficiently clear purpose remains | Remove from UI, DTO, collectors, and downstream; handle historical data |
| **Collect on demand** | Needed only at a specific step | Do not collect before workflow triggers |
| **Conditionally required** | One branch needs it to complete work | Server-verifiable condition; avoid forcing the rest |
| **Reduce precision** | Only coarse/grouped information needed | Check remaining precision suffices and linkage risk |
| **Derive** | Computable from already-permitted info | Do not auto-pull extra third-party data just to "reduce inputs" |
| **Use temporary data** | Needed only during session/task | TTL, memory/cache, cleanup including error paths |
| **Use one-time verification result** | Recipient only needs to know condition met | Do not pass or keep raw source evidence unnecessarily |
| **Split contract** | Multiple purposes need different field sets | Use-case APIs/events/DTOs; do not serialize whole entities |
| **Review exception** | Special need or specific obligation | Owner, scope, rationale, duration, and re-review |

A typical reduction approach is **progressive collection**: asking for data only when the user enters the relevant branch, rather than demanding a complete profile at signup.

## 9. Conditionally Required Fields: Designing the Right Conditions

For example, an order page has two methods: pickup at a collection point or home delivery.

- Pickup at collection point: **pickupPointRef** is needed; **deliveryAddress** must not be requested.
- Home delivery: **deliveryAddress** may be needed, with granularity depending on delivery route.
- **apartmentUnit** is only needed for certain address types or situations; do not assume it is mandatory for everyone.
- **deliveryNote** is a free-text field that can genuinely be skipped.

An illustrative contract:

~~~json
{
  "orderRef": "ORDER-DEMO-024",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "PICKUP-DEMO-03"
}
~~~

For the home delivery branch, the payload differs:

~~~json
{
  "orderRef": "ORDER-DEMO-025",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "DEMO-ADDRESS"
  }
}
~~~

All values are mock. One branch must not carry another branch's fields merely due to a shared DTO; the backend must validate conditions and data contracts.

### 9.1. Avoid Client-Only Conditions

If the UI hides deliveryAddress when the user picks PICKUP but the API still accepts this field, a script can submit excess data. The server must verify **fulfillmentMode and order state** from trusted workflow state.

If policy dictates a field is collected only after an approved step, the backend needs corresponding state and checks, not trusting an arbitrary client-sent flag like **extraDataNeeded=true**.

## 10. Controlling Schemas and Unknown Fields at the API

**Not accepting out-of-contract fields** is a major data-reduction control. Many frameworks deserialize JSON containing undeclared fields and ignore them, or map a broad request object so data flows deep into the application.

### 10.1. Illustrative JSON Schema for Two Branches

Example in JSON Schema Draft 2020-12 describing a request to set order fulfillment method:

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
        "regionCode": {"type": "string"},
        "streetDetail": {"type": "string"},
        "apartmentUnit": {"type": "string", "maxLength": 40}
      },
      "additionalProperties": false
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 240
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

This is a contract example and does not cover all business validation rules. The server must still verify authorization for **orderRef, pickupPointRef**, eligibility to select the method, and permitted addresses.

**Technical Note:** The schema may allow deliveryNote in both branches; whether the field should appear in each specific workflow must still be evaluated. If valid in only one branch, add a condition. Length limits curb excessive input, yet **do not guarantee the text contains no sensitive data**.

### 10.2. Reject or Strip Unknown Fields?

Both have applications, but never silently allow out-of-schema data to propagate into logs and queues.

- **Reject (recommended when contract is stable):** return a generic error without echoing raw fields/values; detects contract violations early.
- **Controlled strip:** used at compatibility boundaries when evaluated, removing fields before business logic/logging and recording minimal metadata on deviations.
- **Avoid:** accepting arbitrary objects, saving as JSONB, sending to events, and only filtering at dashboards.

Consider version compatibility and rollout progress, yet the goal must be **creating no unapproved copies**.

## 11. Optional Differs from Null, Empty, False, and Missing

These states can carry different meanings:

| State | JSON Example | Possible Interpretation |
| --- | --- | --- |
| **Omitted / missing** | No deliveryNote key | User did not send the field |
| **Explicit null** | "deliveryNote": null | May request deleting value or "unknown", per contract |
| **Empty string** | "deliveryNote": "" | May be intentional clearing or mapping flaw |
| **Whitespace-only** | "deliveryNote": "   " | Usually normalize and check before storing |
| **False** | "wantsUpdates": false | Valid boolean value, different from never asked |
| **Zero** | "quantity": 0 | Valid or invalid depending on logic, not equivalent to missing |
| **Existing stored value** | Database already holds deliveryNote | Update rules must decide keep/delete |

Do not use **if value** logic to detect "has data" because **false** and **0** are real values. Distinguish **field presence** from **value**, especially with PATCH, nullable DTOs, and ORMs.

### 11.1. Create and Update Differ

With POST creation, omitting an optional field may mean **do not collect**. With PATCH update, omitting a field usually means **no change**; sending null may mean **delete** if the contract defines it so. With full-replacement PUT, rules may differ.

**Pseudocode example for PATCH:**

~~~text
function patchDeliveryNote(actor, orderRef, jsonPatchBody):
    authorize(actor, "update_delivery_note", orderRef)

    if not hasOwnField(jsonPatchBody, "deliveryNote"):
        return NO_CHANGE

    value = jsonPatchBody["deliveryNote"]

    if value is null:
        deleteExistingNoteForOrder(orderRef)
        return NOTE_REMOVED

    if not isString(value):
        return INVALID_INPUT

    normalized = normalizeLimitedText(value)
    if normalized is empty:
        deleteExistingNoteForOrder(orderRef)
        return NOTE_REMOVED

    enforceFieldPurposeAndLength(normalized, orderRef)
    storeOnlyApprovedNote(normalized)
    return NOTE_UPDATED

# Do not log raw values on validation error.
# Do not assume null and missing share meaning across all APIs.
~~~

Value-deletion rules must update related copies within managed scope according to retention policies and approved exceptions. Do not delete data with retention obligations without verifying conditions.

## 12. UX of Optional Fields: Genuine, Clear, Non-Coercive

"Optional" on screen is meaningful only when users can genuinely finish the action without providing that field.

Criteria:

1. **Clear labels:** describe what the field is for and why it is asked in the current branch.
2. **Actually skippable:** no hidden validation locking the Continue button.
3. **No unreasonable core degradation:** users skipping it still complete the primary function.
4. **Appropriate defaults:** do not auto-fill fake data into optional inputs to satisfy validators.
5. **Do not equate with consent:** providing an optional field does not mean permission for unrelated purposes.
6. **No coercive dark patterns:** avoid fear-inducing copy or falsely claiming every field is needed for security.
7. **Accessibility:** users of screen readers and assistive tech still know which fields are required vs optional.
8. **When skipped:** error messages and confirmation emails do not demand filling it in if the task does not need it.

Appropriate microcopy example for gift branch: **"Gift card message (optional). Used only to print with the gift in this order."** Avoid vague lines like "Fill in more for a better experience" when no concrete feature exists.

### 12.1. Optional Does Not Mean Consent

An optional field may be provided for a clear transactional purpose, yet **never automatically becomes consent** for marketing, extra sharing, or model training. Where processing relies on a specific legal condition or consent mechanism, it must be designed and evaluated separately under applicable frameworks.

Do not infer obligations or legal exceptions solely from the label **optional**.

## 13. Free Text: "Optional" Yet High Risk

Fields like **deliveryNote, supportMessage, giftMessage, otherDetails** let users enter any text, including ID numbers, health details, card info, passwords, or third-party data.

Risks include:

- Exceeding the form's purpose;
- Creating sensitive data the system cannot anticipate from schema;
- Copying raw text into logs, tickets, emails, events, or analytics;
- Unbounded length and usage scope;
- Hard to classify and delete because text spreads across many copies.

### 13.1. Risk-Reducing Design

- Convert into **structured choices** where possible: "call on arrival", "leave at reception", "contact recipient".
- Allow free text only when structured options cannot cover valid needs.
- Bound length and clearly instruct not to enter financial, health, or password info if unneeded.
- Route text only to consumers that truly need it; support staff may only need the request category.
- Apply classification policies fitting content and context; scanners can have false negatives.
- Do not write raw text to logs on validation failure.
- Set task-based duration; do not keep delivery notes indefinitely in customer profiles.
- Never use free text as training data or behavioral analytics outside evaluated purposes.

### 13.2. Do Not Treat Regex Filtering as Sufficient Guarantee

Regex may catch some phone number formats yet miss sensitive data, especially with abbreviations, typos, or multiple languages. Most importantly, **limit the need for free text and control ingress/egress paths**, rather than declaring "text is safe" after one scan.

## 14. File Uploads, Images, and OCR Through the Optional Field Lens

An "optional" document upload field can collect **more data than all text fields combined**: pixels, faces, signatures, ID documents, EXIF metadata, QR codes, thumbnails, and searchable OCR text.

Before adding uploads:

1. Which purpose genuinely requires the **original file**, rather than a reference ID or verification result?
2. Can the file be requested **only in a conditional step**?
3. Which fields need extraction; must the entire image be OCR'd?
4. Is keeping the original image needed, or does the verification outcome suffice?
5. Which external file-processing services, object storage, and temp files exist?
6. Are there controls for PDF/text layers, previews, and metadata?
7. Is there a cleanup plan after success, error, retry, review, and restore?

An optional upload field **should not be pushed into default events and analytics warehouses**. The field may be needed for an approved verification branch, while low-detail verification results suffice for other steps.

## 15. Sensitive Data, Vulnerable Groups, and Necessity

Optional fields may involve health, biometrics, identity, location, children, family circumstances, or individuals needing protection. Sensitivity does not depend on whether the UI shows an asterisk.

| Field Example | Review Question | Data Reduction Direction |
| --- | --- | --- |
| Date of birth | Need exact date or only age condition? | Age eligibility result or age range where suitable |
| Exact address | Does the feature need coordinates/address or just area? | Region code or meeting point when sufficient |
| Health information | Does it directly affect a valid task? | Only necessary alerts/flags, dedicated recipients |
| Emergency contact | Is there a clear need/condition or collected "just in case"? | Request only in evaluated workflows |
| Document image | Is there a valid verification requirement? | Conditional processing, minimal field extraction |
| Family relationship | Needed to determine authority in a specific workflow? | Store verified role/relationship code instead of excess details |
| Occupation details | Directly relevant to the task? | Remove if reserved only for future analytics |

In a safety feature, "optional" data may be **critical for a specific user group or moment**. Do not auto-delete merely because few people fill it in. Design **conditional collection branches, need-based access, and fallback options** verified by domain-expert owners.

## 16. Reducing Granularity Instead of Dropping the Field

Sometimes an **attribute** is needed, without needing the full original value:

| Need | Raw Data Potentially Excessive | Lower-Granularity Form Potentially Sufficient |
| --- | --- | --- |
| Age eligibility check | Day, month, year of birth | eligible = true/false via appropriate workflow |
| Order area statistics | Full delivery address | Region code, order counts by period |
| Display contact method | Raw email/phone number | Partially masked value, selected channel |
| Confirm approved document | Original document file | Status code/verificationRef |
| Service usage statistics | Identified transaction rows | Aggregated counts with small-group checks |
| Task-time preference grouping | Long-term detailed behavior list | Bounded selection with specific duration |

**Do not auto-downgrade labels** solely because data was hashed, tokenized, or aggregated: derivatives can still link or re-identify. Reducing granularity is a design measure requiring **risk assessment and data lineage**.

## 17. APIs, Databases, and Schema Migrations When Removing Fields

Suppose an optional **birthDate** field exists in profiles even though no purpose remains. Deleting the frontend input is **insufficient** if the API still accepts it and the database keeps legacy data.

Implementation steps should include:

1. Confirm owner approved **Remove** or **Make conditional** for the exact purpose.
2. Update forms and user-facing explanations.
3. Update request contracts, DTOs, and server-side validators; stop accepting out-of-use-case fields.
4. Remove unneeded field reads/writes from business logic.
5. Update event mappings, GraphQL fields, exports, batch jobs, and search indexes.
6. Reconcile database tables, backups, snapshots, caches, analytics, and recipient partners.
7. Decide how to handle historical values per approved retention/exceptions.
8. Deploy version compatibility and monitor clients sending old fields without logging values.
9. Verify no hidden collection sources remain from mobile SDKs, webhooks, imports, or legacy forms.

### 17.1. Do Not Run DROP COLUMN Blindly

A column may be used by a workflow or obligation requiring separate retention, or cannot be physically dropped immediately due to migration constraints. Removing the field from the **collection path** can happen first, while handling existing data follows schedules, dependencies, and verified authority.

Illustrative SQL example for order data projection:

~~~sql
-- Select only fields serving order status.
-- Tenant and actor must be server-authenticated and properly scoped.
SELECT order_ref, status, delivery_window
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND order_ref = :order_ref;
~~~

This query **does not select** every field in the customer profile and filter on the frontend. Field-level projection reduces excess data entering memory, serializers, and logs, though record-level authorization is still required.

## 18. Events, Logs, Analytics, and Telemetry Can "Re-Collect" Removed Fields

A field gone from the form can still show up in:

- **Application logs:** request bodies, error details, full entity serialization.
- **APM/tracing:** span attributes, baggage, HTTP capture.
- **Analytics SDKs:** event properties or user profile traits.
- **Event brokers:** topics, retries, DLQs, and historical replays.
- **Data warehouses:** ETL from legacy tables, exports, and feature stores.
- **Caches/sessions:** copies of user objects.
- **Backups/archives:** older version snapshots.
- **Dev/test:** fixtures previously copied from production.

### 18.1. Telemetry Should Not Need Optional Field Values

To learn if a field is useful in UX, aggregated metrics like **form_step_completed** or **optional_field_skipped** collect far less data than sending **field values** to analytics.

Example behavioral event with mock data:

~~~json
{
  "eventType": "checkout.optional_field_skipped",
  "formStep": "DELIVERY_DETAILS",
  "fieldId": "deliveryNote",
  "schemaVersion": "v3"
}
~~~

Even this event must consider measurement purpose, frequency, linking IDs, and retention. **Do not attach the field's value** to the event. If only aggregated rates are needed, retaining individual histories is unnecessary.

### 18.2. Minimal Logs for Validators

~~~json
{
  "event": "request.validation.failed",
  "operation": "CHECKOUT",
  "errorCategory": "UNKNOWN_FIELD",
  "schemaVersion": "v3",
  "correlationId": "CORR-DEMO-040"
}
~~~

Do not echo the raw body or user-created sensitive field names into public logs. Correlation IDs can link to a profile, so audit/telemetry still require separate permissions and retention.

## 19. Retention: Optional Data Must Not Persist Indefinitely

An optional field may lose its purpose earlier than mandatory record fields. For example, **deliveryNote** is useful during the delivery trip; after work completes, keeping the original note may no longer have a purpose, whereas mandatory transaction records may require a separate duration.

| Asset | Storage Purpose | How to Decide Lifecycle |
| --- | --- | --- |
| Optional value in record | Active feature operation | Define end event and applicable rules |
| Cache/session | Serving requests or short workflows | TTL and invalidation |
| Temp upload files | Extraction or verification | Cleanup across errors, retries, cancellations |
| Events/DLQ | State propagation, error handling | Carry no excess fields; TTL and permissions |
| Analytics aggregates | Purpose-scoped usage measurement | Reduce granularity, small-group check, and retention limit |
| Exports/downloads | Copies for recipients | Recipients, expiry, file policy |
| Backup/restore | System recovery | Backup lifecycle and preventing expired data reuse |
| Test snapshots | Justified testing | Prefer synthetic; dispose after tests finish |

**Do not set one fixed duration for all optional fields.** Duration must stem from purpose, record type, applicable obligations, and valid exceptions.

### 19.1. When Users Delete an Optional Value

If users are permitted to delete **deliveryNote**, the backend must determine:

- Where is the active stored value handled or deleted?
- Are there cache, file export, event, or warehouse copies?
- Is there an obligation to retain a separate record or proof?
- When restoring an old backup, is the deleted value prevented from reappearing?
- Can logging the deletion record **action metadata** without copying note contents?

Never claim "all copies deleted everywhere" if immutable backups or partner systems cannot process immediately.

## 20. Policy-as-Code Mechanisms for Optional Field Review

An organization can express review outcomes as metadata to lint schemas and verify runtime behavior. The following example is **pseudo policy**, not a mandatory format for any specific engine.

~~~yaml
policy_id: optional_field_review
policy_version: 1
asset_scope: commerce.checkout
purpose_registry_ref: approved_checkout_purposes
fields:
  - path: fulfillmentMode
    category: transaction.setting
    collection_state: required
    allowed_purpose: order_fulfillment
  - path: pickupPointRef
    category: transaction.location_reference
    collection_state: conditional
    required_when: fulfillment_mode_pickup
    allowed_purpose: pickup_fulfillment
  - path: deliveryAddress
    category: personal.location.contact
    collection_state: conditional
    required_when: fulfillment_mode_delivery
    allowed_purpose: delivery_fulfillment
    recipients: [assigned_delivery_service]
    forbid_operational_log: true
  - path: deliveryNote
    category: free_text
    collection_state: optional
    allowed_purpose: active_delivery_instructions
    max_length: 240
    recipients: [assigned_delivery_service]
    retention_rule_ref: reviewed_delivery_note_lifecycle
    forbid_operational_log: true
  - path: birthDate
    category: personal.identity
    collection_state: do_not_collect
    reason: no_current_checkout_purpose
defaults:
  unknown_fields: reject
  unapproved_new_purpose: block_new_collection
  missing_policy_metadata: needs_review
governance:
  require_owner_approval_on_field_addition: true
  review_derived_and_secondary_copies: true
  require_runtime_test_on_change: true
~~~

**allowed_purpose** and **recipients** must be tied to trusted purposes, actors, and workflows. **Do not treat client-declared purpose as sufficient basis**.

### 20.1. Rules for Conditional Fields

~~~text
function evaluateCollection(actor, workflow, submittedFields):
    authorize(actor, workflow.action, workflow.resource)
    purpose = resolveApprovedPurposeFromServerWorkflow(workflow)
    rules = loadReviewedFieldPolicy(purpose, workflow.version)

    for (fieldName, value) in submittedFields:
        if fieldName not in rules.allowlistedFields:
            rejectRequestWithoutLoggingRawValue()

        rule = rules[fieldName]

        if rule.state == DO_NOT_COLLECT:
            rejectRequestWithoutLoggingRawValue()

        if rule.state == CONDITIONAL and not rule.conditionHolds(workflow):
            rejectOrRemoveFieldBeforeFurtherProcessing()

        validateTypeLengthAndValue(rule, value)

    for rule in rules.requiredFor(workflow):
        if not submittedFields.contains(rule.path):
            rejectWithSafeError()

    data = projectOnlyApprovedFields(submittedFields, rules)
    storeForApprovedPurposeAndRetention(data)
    publishOnlyConsumerSpecificPayloads(data)
    emitOperationalMetadataOnly()

# Illustrative steps only; must also handle nested objects,
# null vs missing, upload limits, errors, race conditions, retries.
~~~

**Important:** if raw requests are already logged by the gateway or middleware before filtering, pseudo-policy cannot protect that log record. Configure **ingress logging** under minimal contracts from the start.

## 21. Governance Workflow When Adding or Modifying Optional Fields

A small form change can create large data consequences. Review before pushing new fields to production.

~~~mermaid
flowchart TD
    A[Propose adding or changing field] --> B[Record purpose, actor, conditions]
    B --> C[Check necessity and lower-data alternatives]
    C --> D{Verified need exists?}
    D -->|No| E[Reject proposal or require evidence]
    D -->|Yes| F[Classify label and risk]
    F --> G[Assess UI, API, storage, recipients, retention]
    G --> H[Owner and specialist approvals if needed]
    H --> I[Update contract/policy/implementation]
    I --> J[Test normal, error, and copy paths]
    J --> K{Pass?}
    K -->|No| I
    K -->|Yes| L[Release and monitor]
    L --> M[Re-review by trigger/schedule]
    M --> C
~~~

### 21.1. Changes That Must Trigger Re-Review

- A new form shares a request DTO with old fields.
- An optional field becomes required, or vice versa.
- A new condition exposes a field to more users.
- Adding recipients, CRMs, shipping partners, or AI systems.
- Starting to record optional values in analytics/logs.
- Changing data type or granularity, such as short text to image upload.
- Business workflow ends while the field continues being stored.
- A field remains unused for a long time or generates unexpected sensitive data.
- Changing retention, user rights, or deletion workflows.

No arbitrary fixed schedule is required; organizations should rely on system changes, impact, and approved review schedules.

## 22. Evaluating Evidence and Measuring Effectiveness

Evidence should help answer **whether the field is truly needed**, avoiding creating a new database filled with optional values.

| Metric or Evidence | Review Value | Limitation |
| --- | --- | --- |
| Field skip rate | Signal on user behavior and UI clarity | Insufficient to conclude field is useless |
| Task completion rate when field is absent | Checks genuine optionality | May reflect only current user segments |
| Percentage of fields used in downstream steps | Detects "collected but unused" fields | Must verify pipelines do not under-report usage |
| Cases forcing users to enter supplemental info | Detects hidden conditional requirements | Separate by valid workflows |
| Endpoints receiving unknown fields | Evaluates contract drift | Do not log excess values to measure |
| Fields in events/logs outside allowlist | Detects unneeded duplication | Depends on monitoring coverage |
| Fields missing purpose/owner/retention | Assesses governance gaps | Complete metadata does not prove runtime compliance |
| Overdue optional copies | Assesses lifecycle | Requires inventory of secondary stores |
| Pass rate of tests with missing field | Assesses tolerance for omission | Does not prove field necessity in all situations |
| Percentage of reviews deciding Remove/Reduce | Measures minimization progress | Never optimize removed field count at any cost |

### 22.1. Testing Design Hypotheses

Suppose the product team believes asking for a **secondary address** will reduce delivery errors. Instead of enabling the field for all users:

1. Identify target address groups and scenarios to test.
2. Design an option that does not ask or asks only conditionally.
3. Compare task completion and delivery errors using **low-data metrics**, avoiding storing raw addresses in analytics.
4. Assess disadvantages for users with special needs.
5. Weigh results alongside privacy cost, not conversion rate alone.
6. If useful in one branch, keep it scoped to **that branch** without expanding globally.

An A/B test is also a processing activity needing appropriate purpose, scope, and conditions; never turn experimental fields into a data feed for other products.

## 23. Test Cases for Optional Fields and Minimization

| Test Case | Expectation |
| --- | --- |
| Submit request omitting optional field | Valid task still succeeds |
| Submit a do_not_collect field | Server rejects or strips before processing per contract; no raw logging |
| Client sends deliveryAddress on PICKUP branch | Do not collect/store/forward if condition is invalid |
| DELIVERY branch missing required address | Return safe error without echoing sensitive data |
| Optional field = false | Not treated as missing due to truthy checks |
| Optional field = 0 | Handled per business rule; not treated as empty |
| PATCH omits key | Does not auto-delete existing value if contract specifies no change |
| PATCH null | Executes clearly defined null behavior with authorization check |
| Whitespace-only string | Normalized or rejected per contract |
| Free text containing mock sensitive info | Not propagated through off-purpose logs/events |
| API needs only verification status | Does not return raw images/evidence |
| New consumer subscribes to event | Does not emit extra optional fields without assessment |
| Test data taken from production | Not copied by default; use synthetic |
| Field removed from UI | Legacy APIs/SDKs do not keep storing field against policy |
| Deleting optional value | Caches/exports/backups handled per policy |
| Restoring old data | Does not resurrect expired fields into active workflows |
| Schema/version change | Egress points and consumers are re-verified |

### 23.1. Given–When–Then

~~~text
Given:
  - order belongs to PICKUP branch
  - policy permits only pickupPointRef in this branch
When:
  - client also submits deliveryAddress
Then:
  - server does not store/forward deliveryAddress
  - error response (if rejected) does not echo original address
  - logs, traces, and events do not contain deliveryAddress
  - request is processed per published contract policy

Given:
  - user leaves giftMessage blank
When:
  - gift order is created
Then:
  - order proceeds normally
  - backend does not fabricate a string or copy old notes
  - event contains only metadata needed for delivery

Given:
  - owner decides to remove birthDate from account registration
When:
  - new app versions and legacy clients send requests
Then:
  - request contract no longer collects birthDate
  - system handles legacy values per approved retention
  - APIs, logs, analytics, and tests are reconciled
~~~

Testing must traverse **frontend, API gateway, backend, database, events, logs, and copies**. Unit testing one validator does not prove data is not collected in middleware or analytics SDKs.

## 24. Common Mistakes

**Mistake 1: "Optional means voluntary collection so no review is needed."**  
Still requires purpose, necessary scope, permissions, and retention.

**Mistake 2: "An optional label on the UI is enough."**  
The backend can still require, auto-fill, log, or store the value.

**Mistake 3: "Keep it for later use."**  
Hypothetical future needs are not confirmed processing purposes.

**Mistake 4: "Hiding a field in the frontend removes collection."**  
Legacy clients, webhooks, DTOs, and imports can still submit it.

**Mistake 5: "Null, missing, false, and empty are all the same."**  
Misinterpretation can cause unintended creation, deletion, or updates.

**Mistake 6: "Short free-text fields are safe."**  
Even a single line can hold sensitive data or third-party details.

**Mistake 7: "All optional fields share the record's retention period."**  
A delivery-trip note may lose its purpose before the transaction record.

**Mistake 8: "Masking/Encryption allows collecting any field."**  
Protecting existing data does not substitute for deciding not to collect.

**Mistake 9: "High fill rates prove usefulness."**  
UI and autofill influence behavior; concrete evidence of necessity is needed.

**Mistake 10: "Removing a field cannot affect safety."**  
Conditional information may be needed for specific groups/tasks; evaluate before removing.

**Mistake 11: "Data is just for QA so copying is fine."**  
Staging and CI artifacts are copies needing permissions, purpose, and lifecycle; prefer synthetic.

**Mistake 12: "Deleting from the primary DB finishes the job."**  
Caches, events, exports, logs, indexes, backups, and partners may retain copies.

## 25. Practical Exercise: Account Signup and Checkout Forms

A commerce platform has two functions: **account registration** and **checkout**. The product team proposes fields:

- **fullName** and **email** on signup, even though the system supports login and notifications via another channel.
- **birthDate** for "future personalization".
- **gender** for "customer segment analytics".
- **secondaryPhone** marked Optional on UI, yet backend auto-copies from primary phone if missing.
- **deliveryAddress** requested for both pickup-point collection and home delivery.
- **apartmentUnit** marked Required for everyone because schema does not distinguish address types.
- **deliveryNote** as free text with no length limit.
- **giftMessage** Optional yet synced to CRM and data warehouse.
- **documentImage** optional for "faster" verification; OCR provider keeps both image and text.
- Logger records raw request/response on error; QA copies production to staging; backups and events keep all fields.

**Task:** Classify each field, define specific purposes, propose minimal contracts, and plan handling for already-collected data.

### 25.1. Sample Analysis

| Field | Reference Review Decision | Rationale and Fixes Needed |
| --- | --- | --- |
| fullName | Per specific operation need | Do not conflate signup with delivery; ask only when truly needed |
| email | Conditional per selected contact channel | Do not force email when workflow supports other valid options |
| birthDate | Remove from signup if no current purpose | Do not store solely for future features |
| gender | Remove or review separate purpose | Do not collect personal categories for unverified statistics |
| secondaryPhone | Scoped Optional, or Remove | Never auto-copy primary phone into a synthetic secondary field |
| deliveryAddress | Conditional for DELIVERY | Do not ask on PICKUP |
| apartmentUnit | Conditional/Optional per address type | Avoid requiring for houses without unit numbers |
| deliveryNote | Scoped Optional | Shift as much as possible to structured options; limit text and recipients |
| giftMessage | Optional for gifting service | Do not push raw text into CRM/analytics unnecessarily |
| documentImage | Review or do not collect by default | Define when documents are needed and OCR/provider/retention scope |
| log, event, backup, test | Not UI fields yet still copies | Must minimize data and maintain separate policies |

There is no single mandatory decision across all businesses. Owners must verify business requirements, processing conditions, obligations, and real data sources.

### 25.2. Redesigning a Minimal Checkout

For pickup-point collection:

~~~json
{
  "orderRef": "ORDER-DEMO-101",
  "fulfillmentMode": "PICKUP",
  "pickupPointRef": "PICKUP-DEMO-03"
}
~~~

For home delivery:

~~~json
{
  "orderRef": "ORDER-DEMO-102",
  "fulfillmentMode": "DELIVERY",
  "deliveryAddress": {
    "regionCode": "REGION-DEMO",
    "streetDetail": "DEMO-ADDRESS",
    "apartmentUnit": "UNIT-DEMO"
  }
}
~~~

In the second example, **apartmentUnit** appears only because the specific scenario requires it; if unneeded, omit the key altogether. **deliveryNote** or **giftMessage** appears only when the user actually uses the corresponding feature.

### 25.3. Handling Already-Collected Data

1. Inventory where birthDate, gender, secondaryPhone, and copies were received.
2. Verify valid remaining purposes, obligations, or separate retention exceptions before action.
3. Stop new intake via UI, APIs, imports, SDKs, and legacy contracts.
4. Remove unneeded fields from DTOs, events, CRM, analytics, support, and logs.
5. Define action for historical data: delete, reduce granularity, restrict, or partially retain per approved policy.
6. Reconcile caches, file exports, search indexes, DLQs, backups, and test data.
7. For images/OCR, verify providers and derived artifacts; do not delete only original images.
8. Verify using synthetic data and audit metadata; do not copy real profiles into tickets.

### 25.4. Acceptance Criteria

- Users can register/checkout without providing fields outside the corresponding purpose.
- Fields in `do_not_collect` state are no longer stored or forwarded by APIs.
- Conditional fields are requested only in verifiable business branches.
- Unknown fields are handled before entering deep logic, without generating raw logs.
- Free text and file uploads have clear limits, permissions, recipients, and retention.
- Consumers receive only appropriate field subsets; never serialize whole profiles.
- Historical data and copies are handled according to approved lifecycle decisions.
- Schema and runtime tests confirm valid requests, excess requests, and error paths.
- Effectiveness metrics use metadata/aggregates, not extracting raw optional values.

### 25.5. Self-Check Questions

1. Why is "not mandatory" insufficient to prove a field should be collected?
2. Distinguish Required, Optional, Conditionally required, Derived, and Do not collect with examples.
3. Why must a form hiding deliveryAddress on the PICKUP branch still enforce backend controls?
4. When does null differ from missing in PATCH? Are false and zero missing data?
5. Why is a field's high completion rate not proof of its necessity?
6. Why do free text and file uploads merit thorough review even when merely optional?
7. Removing a field from the UI should trigger checks across which systems?
8. If only an age check is needed, must exact date of birth always be stored?
9. Why should analytics SDKs avoid sending optional field values in events?
10. When obliged to keep a record, may all copies of optional fields automatically follow the same schedule?

## 26. Review Checklist Applicable in Projects

Before approving a field on a form or API, verify these points:

- **Purpose:** Specific task description, owner, and approval source exist.
- **Necessity:** Evidence exists that the field is needed in the exact branch, not just "might be useful".
- **Status:** Classified as Required / Optional / Conditional / Derived / Do not collect.
- **Precision:** Lower-data options, lookups, or outcome flags were evaluated.
- **Source:** Mechanisms exist to accept only from authorized actors/sources.
- **UI:** Users can genuinely skip it; labels and microcopy are transparent.
- **API:** Validates type/length, unknown fields, null/missing/false, and conditional logic.
- **Classification:** Examines data type, sensitivity, linkability, and safety impact.
- **Authorization:** Verifies actor/tenant/record/purpose for every action.
- **Recipients:** Restricted across events, CRM, analytics, logs, and third parties.
- **Storage:** Stores only needed values; creates no fake defaults or extra auxiliary columns.
- **Lifecycle:** Per-copy retention, deletion, and historical data handling exist.
- **Nonproduction:** Synthetic data and snapshot/CI restrictions exist.
- **Tests:** Cover missing fields, excess fields, nulls, errors, legacy clients, events, and backups.
- **Evidence:** Records Keep/Remove/Conditional/Reduce decision, reviewers, and re-review triggers.

## 27. Summary

**Optional field review** is not merely adding the word "optional" to a form. It is the step of **proving necessity and limiting data right at collection time**, centered on the core question: **does the current purpose need this field, in which branch, at what granularity, and where will the data go?**

The practical workflow is **field inventory → purpose mapping → necessity and lower-data evaluation → decision (required/optional/conditional/derived/remove) → conditional UI/API design → authorization, payload and copy reduction → retention/deletion → end-to-end testing and review on change**.

A truly minimized field is one **not asked when unneeded**, **not stored or forwarded outside purpose**, and **not retained past its valid lifecycle** — even when once labeled "optional" on the UI.
