# Collect Only Necessary Fields: Designing Data Minimization at the Point of Collection

## Learning Objectives

After this lesson, learners can:

1. Explain the principle of **collecting only necessary fields** and why collecting less data from the outset provides different value from masking or deleting after collection.
2. Distinguish **required fields on the UI**, **fields necessary for a specific purpose**, **optional fields**, and **data permitted for processing under applicable conditions**.
3. Build a **purpose–field–condition matrix** to determine which fields are collected, at what level of granularity, at what time, and for which subjects.
4. Design forms, APIs, DTOs, and server-side checks using **allowlists/conditional requirements**, avoiding mass assignment and preventing storing or forwarding out-of-contract fields.
5. Choose lower-data alternatives such as **selection-based input, verification results instead of raw source data, aggregated data, just-in-time collection, and ephemeral processing**.
6. Control data collected indirectly through SDKs, telemetry, file uploads, logs, analytics, events, third parties, and test environments.
7. Establish labeling, retention/deletion, monitoring, and testing policies demonstrating that the system **does not collect unnecessary fields** in each business flow.

> **Core Principle:** Before adding a field to a form or API, you must answer **"Which outcome does this field serve, under what condition, and without this field, which specific business step cannot be performed?"**. Without a justified answer, that field should not be collected merely because it might be useful later.

This lesson belongs to the **Collection Data Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module aims at data classification and minimization from inventory, sensitivity labeling, defining purpose and sharing scope, to applying masking, collection limitation, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

## 1. What Does "Collect Only Necessary Fields" Mean?

**Collection minimization** is designing data collection activities so that an organization **only requests or receives the fields truly needed to fulfill a defined purpose**, with proportionate accuracy, quantity, subject scope, and timing.

An ordering system may require an address when the customer selects **home delivery**, but does not necessarily need a home address when the customer selects **in-store pickup** or purchases a **digital product**. If the form requires an address in all three scenarios merely because a single shared DTO is used, the system is prioritizing technical convenience over actual data requirements.

### 1.1. Collection Is Not Just Form Input

Data can enter the system through:

- Users entering data into web/mobile forms.
- Applications reading data already present on the device.
- SDKs collecting telemetry, cookies, or device information.
- APIs receiving payloads from partners.
- File imports, webhooks, events, or synchronization feeds.
- The system inferring and storing information from existing sources.
- Attachments, images, documents, or free-text note fields.
- Middleware automatically writing requests/responses to logs.
- Analytics/AI pipelines extracting additional fields or generating derived data.

Therefore, **"not displaying a field on the UI" does not mean "not collecting the field"**. The backend may still accept hidden fields or extra values in the request; an SDK may still automatically send identifiers and location data that the screen does not show.

### 1.2. Four Questions About Necessity

| Question | Meaning | Example |
|---|---|---|
| **Why?** | For what purpose and outcome? | Delivering a physical order |
| **What?** | Which fields and level of detail are truly needed? | A delivery address sufficient for delivery, not GPS history |
| **When?** | At which step and for how long is it needed? | When choosing home delivery, not when merely browsing products |
| **Who?** | Which subject does the data belong to and which recipient needs it? | The recipient of the assigned order |

A field may be **necessary** at the time of delivery fulfillment but **unnecessary** for browsing the catalog or reporting order counts.

## 2. Distinguishing Necessity, Required, Optional, and Lawful Processing

These concepts are frequently confused when designing collection.

### 2.1. Required on the UI Does Not Prove Necessity

An engineer may set **required=true** on a date-of-birth field to avoid null values. However, avoiding nulls does not prove that **date of birth is necessary for the function**.

Similarly, a database having a **NOT NULL** column is not evidence that requiring users to enter that field is appropriate. That is an **implementation constraint**, which must be redesigned if the business logic does not need the field.

### 2.2. Optional Is Not Automatically Permitted to Collect

An **optional** field can still create unnecessary data processing if:

- There is no specific purpose.
- The form prompts users to enter unnecessary sensitive data.
- Data is automatically retained even though nobody uses it.
- The value is forwarded to logs, analytics, or partners outside scope.
- Users do not understand how the data will be used.

Before adding an optional field, you still need to define **a valid purpose, actual necessity, and lifecycle management**.

### 2.3. "Needed for Business" and "Permitted to Process" Are Two Separate Steps

A field may help improve a feature yet still require reviewing applicable legal, contractual, or privacy conditions before collection. Conversely, having a valid processing condition **does not mean all related data can be collected**.

To avoid conflation:

| Concept | Core Question |
|---|---|
| **Business necessity** | Without this data, can the purpose or business step still be achieved? |
| **Data minimization** | Can fewer fields, less granularity, or better timing be used? |
| **Legal/privacy review** | Does the processing activity satisfy applicable conditions and obligations? |
| **Form/API requirement** | What will the technical design require or accept? |
| **Security classification** | At what level must data that is necessary to collect be protected? |

This lesson does not assume a single specific legal basis or a universal legal retention period for all fields. Those decisions must be based on **applicable regulations and actual context**.

## 3. Necessity Test Before Adding a Field

A new field should have a **justifiable decision**, not just a name and data type.

### 3.1. Practical Question Chain

1. **Purpose:** What outcome does the feature need to produce?
2. **Outcome dependency:** If the field is removed, which step genuinely fails?
3. **Alternatives:** Can a flag, reference code, or aggregated result replace the cleartext value?
4. **Conditionality:** Is the field only needed for a specific option or scenario?
5. **Timing:** Can collection wait until the user actually uses the feature?
6. **Granularity:** Is full date of birth needed or only an age threshold; is exact GPS needed or only the city?
7. **Scope:** Is a single record/order needed or the entire history?
8. **Recipient:** Who must read the field to complete the job?
9. **Existing source:** Is the data already available from an authorized source so it does not need re-entry?
10. **Retention:** Once the purpose is complete, is there a reason to retain the field separately or must it be deleted/restricted?
11. **Risk:** If exposed, inferred, misused, or logged, what are the consequences?
12. **Approval:** Which owner verifies necessity and processing conditions?

**Being unable to answer one question does not necessarily mean dropping the feature**, but gaps and accountable owners must be identified before expanding collection.

### 3.2. Illustrative Decision Rule

~~~mermaid
flowchart TD
    A["Propose collecting a new field"] --> B["Define purpose and required outcome"]
    B --> C{"Is the field needed for the outcome?"}
    C -- "No" --> D["Do not collect the field"]
    C -- "Unclear" --> E["NEEDS_REVIEW; do not open a new collection path"]
    C -- "Yes" --> F{"Is there a lower-data alternative?"}
    F -- "Yes" --> G["Choose minimal representation"]
    F -- "No" --> H["Keep proposed field with justification"]
    G --> I["Define condition, timing, and recipient"]
    H --> I
    I --> J["Review processing conditions and impact"]
    J --> K{"Approved under policy?"}
    K -- "No/not yet" --> E
    K -- "Yes" --> L["Contract + validation + test + retention"]
    L --> M["Monitor and re-evaluate upon change"]
~~~

This diagram is a decision framework and does not replace authoritative legal or internal control processes.

## 4. Classifying Decisions per Field

A necessity taxonomy may include:

| Decision | Meaning | Implementation Action |
|---|---|---|
| **REQUIRED** | Truly needed for the purpose at the exact step under review | Require at the appropriate step |
| **CONDITIONAL** | Needed only when a business condition occurs | Validate by condition; do not require in other flows |
| **OPTIONAL_WITH_PURPOSE** | Supports an optional feature with a clear purpose | Do not collect by default; restrict usage |
| **DERIVED_ONLY** | Only the transformed result is needed, not cleartext at the destination | Compute inside an authorized boundary; do not output raw |
| **EPHEMERAL** | Needed for temporary processing, not long-term storage | TTL or in-session processing per policy |
| **NOT_NECESSARY** | Not needed for the purpose under review | Do not request, accept/store, or share |
| **NEEDS_REVIEW** | Insufficient justification | Do not expand collection until a decision is reached |

Organizations may use different names; what matters is that rules are **enforceable and verifiable**.

### 4.1. One Field Can Have Multiple Decisions

For **shipping_address**:

- **PHYSICAL_DELIVERY:** CONDITIONAL when the user selects home delivery.
- **DIGITAL_DELIVERY:** NOT_NECESSARY.
- **IN_STORE_PICKUP:** NOT_NECESSARY for home address.
- **OPERATIONS_REPORTING:** DERIVED_ONLY if only the delivery region is needed.
- **INCIDENT_DIAGNOSTICS:** NOT_NECESSARY in routine logs.

There is no single universal necessity value across all purposes.

### 4.2. Protection Level Does Not Replace the Collection Decision

An **AUTHENTICATION_SECRET** field may be classified very highly. However, if the business logic does not need to store raw tokens, the right choice is **not to store it** or prevent the token from entering that data path, rather than labeling it "HIGHLY_SENSITIVE" and keeping it indefinitely.

## 5. Purpose–Field Matrix in an Ordering Platform

Suppose the system has three order fulfillment methods:

1. **HOME_DELIVERY:** delivering physical goods to an address.
2. **STORE_PICKUP:** customer picks up at a selected pickup point.
3. **DIGITAL_DELIVERY:** providing digital goods via an account or appropriate channel.

### 5.1. Decision Table

| Field | HOME_DELIVERY | STORE_PICKUP | DIGITAL_DELIVERY | Primary Rationale |
|---|---|---|---|---|
| order_id | REQUIRED | REQUIRED | REQUIRED | Transaction identifier |
| selected_items | REQUIRED | REQUIRED | REQUIRED | Order creation and calculation |
| fulfillment_method | REQUIRED | REQUIRED | REQUIRED | Flow selection |
| shipping_address | CONDITIONAL/REQUIRED in this flow | NOT_NECESSARY | NOT_NECESSARY | Only home delivery needs an address |
| pickup_store_id | NOT_NECESSARY | REQUIRED | NOT_NECESSARY | Identifies pickup location |
| customer_email | CONDITIONAL per notifications and account design | CONDITIONAL | CONDITIONAL when serving as delivery channel | Do not collect email by default for every function |
| contact_phone | CONDITIONAL when delivery contact is needed | CONDITIONAL if pickup method requires it | NOT_NECESSARY if no use case exists | Do not require merely to fill columns |
| precise_device_gps | NOT_NECESSARY if address is already provided | NOT_NECESSARY if store is selected manually | NOT_NECESSARY | Avoid unnecessary tracking |
| date_of_birth | NOT_NECESSARY unless specific business/condition applies | Same | Same | Do not collect by default |
| payment_reference | CONDITIONAL per payment method | CONDITIONAL | CONDITIONAL | Prefer reference; avoid redundant payment details |
| support_note | OPTIONAL_WITH_PURPOSE if delivery instructions are needed | CONDITIONAL by situation | Usually NOT_NECESSARY | Restrict free text |

**REQUIRED in a column** means needed for **that hypothetical flow**, not mandatory across all systems or automatically satisfying processing conditions.

### 5.2. Selection-Based Form Design

An appropriate flow:

- When the user is only browsing items: do not ask for an address.
- When the user selects **home delivery**: reveal the necessary address fields.
- When selecting **in-store pickup**: ask for the store/pickup point; do not force home address entry.
- When selecting **digital delivery**: ask only for the information needed to grant entitlement or deliver the product.
- When switching methods: remove fields no longer needed from the request and review temporarily stored data.

Hiding fields with CSS while still sending old values in the payload **is not** reducing collection.

### 5.3. Separating "Collect Enough to Operate" from "Collect for Future Convenience"

An operations team proposes collecting every customer's phone number because **"we might need to call"**. You must ask:

- Is there a concrete scenario?
- Can an existing account/email channel be used when needed?
- Do only orders with difficult delivery situations need phone contact?
- Can the user choose an appropriate contact channel?
- Who will the data be shared with and for how long will it be kept?

A vague purpose should not turn a field into REQUIRED.

## 6. Just-in-Time Collection: Progressive Collection

**Progressive collection** splits collection into steps aligned with business progression, avoiding collecting all data upfront for every feature that might be used in the future.

### 6.1. Onboarding Example

Instead of an account creation form requesting full name, address, phone number, date of birth, identity documents, location, and payment details:

- **Account creation:** collect only the identifier and factors needed for the chosen registration/authentication method.
- **Placing a physical order:** collect the delivery address when the customer selects home delivery.
- **Choosing a notification channel:** request only the contact channel corresponding to the selection.
- **Features with specific conditions:** request additional data only after confirming genuine need and satisfying processing conditions.

This may reduce **form drop-off**, but the primary benefit in this lesson is **reducing unnecessary data collection and propagation**.

### 6.2. Just-in-Time Collection Differs from Short-Term Retention

If a feature needs location once to find the nearest pickup point, it can be processed within the request or short session. However:

- One-time collection still requires a defined purpose and appropriate conditions.
- A short TTL does not legitimize collecting overly granular data.
- You must check whether logs and analytics inadvertently create a location history.
- Users who deny location permissions should have a manual option when the feature permits.

### 6.3. Do Not Unconditionally Reuse Pre-Stored Information

Data collected for one feature **is not automatically** authorized for another feature. For example, a stored delivery address does not automatically become a valid input for behavioral analytics or personalized advertising campaigns.

Before reuse, evaluate the new purpose, necessity, recipients, classification, processing conditions, and retention.

## 7. Choosing Minimum Granularity

Minimization does not only reduce **the number of columns**, it also reduces **the amount of information inside each value**.

### 7.1. Use Results Instead of Raw Source Data

| Needed Result | Raw Data Easily Over-Collected | Lower-Data Alternative |
|---|---|---|
| Verify an age threshold is met | Full day/month/year of birth | Threshold flag or appropriate verification result |
| Find pickup points in an area | Continuous GPS history | Per-session location or entered area |
| Report order counts by district | Individual addresses in the warehouse | Region code and aggregated counts after review |
| Verify email has been checked | Copies of full email across multiple systems | Verification result or reference where appropriate |
| Authorize access to an order | Customer's entire personal profile | Order ID, assignment, and record-level permissions |
| Diagnose API errors | Verbatim request/response body | Error code, normalized route, trace ID |
| Test boundary conditions | Production snapshot | Synthetic dataset with the needed characteristics |

Not every simple result can replace raw source data in every architecture. Reviewers must verify **business correctness, re-identification/inference risk, and system boundaries**.

### 7.2. Location: Exact or Approximate?

A weather API needing a city forecast may only need the city name, not exact lat/long. A home delivery order may need a specific street address, but does not need the customer's device GPS every minute.

Reducing location precision does not automatically guarantee anonymity: small area codes or sequences of approximate locations over time can still link back to an individual.

### 7.3. Time and History

If only daily statistics are needed, it is not necessary to retain every timestamp at millisecond resolution in reporting datasets. If only the current state is needed, consider whether every prior state must be stored.

**Note:** Some purposes require history for valid reconciliation or investigation. Do not delete blindly; decide based on purpose and applicable obligations.

## 8. Designing APIs Not to Accept Extra Fields

The frontend is only one part. **The backend must enforce** field minimization, because clients may be outdated, buggy, modified, or intentionally sending out-of-contract fields.

### 8.1. Anti-Pattern: Using an Entity as the Request

Example of an inappropriate JSON request when creating an in-store pickup order:

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_01",
  "shipping_address": "DEMO_ADDRESS",
  "device_gps_history": ["DEMO_POINT_1", "DEMO_POINT_2"],
  "customer_profile": {
    "birth_date": "2000-01-01",
    "marketing_notes": "DEMO_NOTES"
  }
}
~~~

If the backend deserializes the request into a **large entity** and automatically persists present fields, excess data has entered the system even though the UI did not need it.

### 8.2. Minimal Contract for In-Store Pickup

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_01",
  "items": [
    {
      "sku": "DEMO_SKU_01",
      "quantity": 1
    }
  ]
}
~~~

This illustrative contract does not request home address, GPS history, or date of birth.

### 8.3. Contract for Home Delivery

~~~json
{
  "fulfillment_method": "HOME_DELIVERY",
  "delivery_destination": {
    "address_text": "DEMO_DELIVERY_ADDRESS"
  },
  "items": [
    {
      "sku": "DEMO_SKU_01",
      "quantity": 1
    }
  ]
}
~~~

This is a synthetic example. If the business flow needs additional contact details or delivery instructions, **define clear conditions** instead of adding the entire customer profile to the request.

### 8.4. Do Not Trust Self-Declared Client Purpose

A request might send **purpose=REPORTING**, but the client must not self-authorize that collecting email or location is valid. The backend must verify:

- The workflow and feature being executed.
- Identity, role, and permissions.
- The approved purpose in the registry/policy.
- The corresponding business conditions.
- Allowlisted fields and record scope.

Do not use a purpose string in JSON as sufficient proof to accept or store data.

## 9. DTOs, Validation, and Splitting Flows in Spring Boot

Below is an example of organizing this idea in Java/Spring Boot. The goal is not to provide a standalone runnable project, but to illustrate **task-specific contracts instead of a multi-purpose request entity**.

### 9.1. Splitting DTOs by Task

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import java.util.List;

// Illustrative DTO example, containing no real user data.
record OrderItemInput(
    @NotBlank String sku,
    @Positive int quantity
) {}

record PickupOrderRequest(
    @NotBlank String pickupStoreId,
    @NotEmpty List<OrderItemInput> items
) {}

record HomeDeliveryOrderRequest(
    @NotBlank String addressText,
    @NotEmpty List<OrderItemInput> items
) {}
~~~

Neither DTO contains **deviceGpsHistory**, **birthDate**, or **customerProfile** because those fields are not needed for the described tasks.

### 9.2. Splitting Endpoints or Conditional Validation

You can design:

~~~text
POST /orders/pickup
    -> PickupOrderRequest
    -> require pickupStoreId
    -> do not accept shippingAddress

POST /orders/home-delivery
    -> HomeDeliveryOrderRequest
    -> require delivery destination
    -> do not accept deviceGpsHistory
~~~

If using **a single endpoint** with multiple fulfillment methods, there must be equivalent conditional validation:

~~~text
if fulfillmentMethod == HOME_DELIVERY:
    require valid deliveryDestination
    reject pickupStoreId if not applicable

if fulfillmentMethod == STORE_PICKUP:
    require approved pickupStoreId
    reject homeAddress and GPS history if not applicable

if fulfillmentMethod == DIGITAL_DELIVERY:
    require only delivery channel or account entitlement needed
    reject physical shipping fields
~~~

**Not accepting/storing out-of-contract fields** is more important than merely checking for missing required fields.

### 9.3. Jackson Configuration and Unknown Properties

In some Spring Boot/Jackson systems, object deserialization may ignore fields not present in the DTO depending on configuration. There are two distinct concerns:

- **Ignore unknown:** extra fields do not populate the object, but the client may remain unaware the request is non-compliant.
- **Reject unknown:** the server returns an error if the payload contains out-of-schema fields, helping detect over-sending earlier.

An organization may choose **reject unknown fields** for sensitive APIs, while verifying serializer behavior and compatibility across clients. Whichever option is chosen, it must be proven that **unpermitted fields are not stored, logged, or forwarded**.

Using serializer configuration to increase strictness may be appropriate, but do not rely **solely** on one flag if middleware already logs the request body before validation or an entity binder still allows mass assignment.

### 9.4. Avoiding Mass Assignment

Mass assignment occurs when client-sent data is bulk-mapped onto an object with properties **that are not permitted to be modified**.

For example, a profile update API allows a user to also send:

~~~json
{
  "display_name": "Test Name",
  "role": "ADMIN",
  "account_status": "VERIFIED",
  "internal_risk_score": 0
}
~~~

Even though the role field is not sensitive personal data, accepting and writing it arbitrarily is a control flaw. The design should **separate request DTOs from internal entities, map only approved fields**, and enforce authorization.

### 9.5. Validation Does Not Replace Purpose Review

An email value may pass format validation, yet the system still should not collect email if the task does not need it. Validation only proves a value **satisfies technical constraints**, not that **there is a reason to collect it**.

## 10. Avoid Silent Collection via Logs, Middleware, and Telemetry

An API with minimal DTOs can still over-collect if auxiliary components record unnecessary information.

### 10.1. Unintended Collection Points

| Collection Point | Example | Risk |
|---|---|---|
| **Access log** | URL containing email, token, or address | Creates copies absent from the business database |
| **Request logging filter** | Writing full request body | Stores PII/secrets before validation |
| **Exception handler** | Printing failing input | Leaks data into logs and tracing |
| **APM/Tracing** | Auto-capturing headers, queries, and payloads | Expands recipients and retention duration |
| **Analytics SDK** | Sending device ID or location | Collects data outside form purpose |
| **Crash reporting** | Attaching state, screenshots, or files | May contain personal data |
| **Session replay** | Recording interactions and typed content | May capture unnecessary sensitive information |
| **CI/test logs** | Printing environment variables or real test data | Creates copies in development systems |
| **Third-party error monitoring** | Receiving detailed payloads | Opens flows to new recipients |

A single **log(request)** statement can break the entire minimization design, because it turns transient request data into long-term stored data.

### 10.2. Allowlist-Based Logging

Instead of logging the full payload, log only metadata needed for diagnostics:

~~~json
{
  "event_type": "ORDER_VALIDATION_FAILED",
  "route_template": "/orders/home-delivery",
  "error_code": "INVALID_DESTINATION",
  "trace_id": "DEMO_TRACE_ID",
  "duration_ms": 24
}
~~~

Do not include verbatim addresses, emails, phone numbers, tokens, or request bodies in default logs. **Trace ID** also requires appropriate access and retention policies; do not automatically treat all metadata as public.

### 10.3. Rejected Data May Still Have Been Collected

If a client sends an extra **deviceGpsHistory** field and the server returns 400, the request body may still have passed through proxies, WAFs, middleware, or loggers. Therefore:

1. Design clients not to emit unnecessary data.
2. Restrict capture at the edge/logging layer.
3. Validate and reject at the backend.
4. Do not write raw payloads into error responses or logs.
5. Monitor signs of legacy clients repeatedly sending extra fields.

**Rejecting a field** does not mean zero bytes of the field were ever received. The goal is **not intentionally collecting, retaining, further processing, or propagating excess content** across controllable layers.

## 11. File Uploads and Free Text: Inputs with Unpredictable Data Volume

### 11.1. A Note Field Can Collect More Than Expected

A **delivery_comment** field may be intended for "Leave at back door", yet users might type ID numbers, temporary passwords, or private personal circumstances.

Design practices:

- Placeholder/guidance clearly stating **only enter information needed for delivery**.
- Limit length and content type where appropriate.
- Do not make note fields mandatory if the task does not need them.
- Do not display or send raw notes to consumers without a need-to-know.
- Have redaction/unusual-content inspection mechanisms where appropriate.
- Do not use notes for analytics or AI simply because they already exist.

Do not assume that a scanner reporting no PII means free text is always safe.

### 11.2. File Uploads Scoped to Required Document Types

A verification service may require documents in specific situations, but should not by default accept **every document or an entire photo library** when only a verification result is needed.

Specify clearly:

- Which file types are accepted for which purpose.
- Whether **extracted fields or a result** can be accepted instead of the full file.
- Which data needs masking or must not be stored.
- Whether files contain hidden metadata, background details, or unnecessary extra content.
- Who can view, store, download, and share the file.
- When the file or temporary copy must expire/be deleted.

Files uploaded for the wrong purpose should have a rejection or safe-handling workflow, avoiding accidental long-term retention simply because "the user sent it".

### 11.3. Limiting Collection from Automated Sources

An integration receiving large payloads from a partner should have a **data contract and field allowlist**. Do not store a verbatim copy of the full payload before extracting needed fields unless there is a separate purpose, condition, and safeguard.

## 12. No Over-Collection via Third Parties and SDKs

A third party can become **a new data collection point**, even when the organization's application only uses part of its output.

### 12.1. Before Integrating an SDK

Ask:

1. Which attributes does the SDK send by default?
2. Does it send device identifiers, IP addresses, location, URLs, or detailed behavior?
3. Can auto-collection of unnecessary fields be disabled?
4. To which recipients is the information sent and for what purposes?
5. How does the SDK retain, reuse, and grant access to data?
6. Does the feature work if only a minimal set of attributes is sent?
7. Are actual network payloads inspected after upgrading the SDK?
8. Do logs/crash reporting send typed inputs or secrets?

Do not claim a specific SDK does or does not collect a field without verifying the exact **version, configuration, and contract**.

### 12.2. Designing Analytics Events

Anti-pattern:

~~~json
{
  "event": "PAGE_VIEW",
  "customer": {
    "email": "demo@example.invalid",
    "phone": "DEMO_PHONE",
    "home_address": "DEMO_ADDRESS",
    "order_history": ["DEMO_ORDER_1"]
  },
  "page": "product-detail"
}
~~~

If the purpose is only to count page views by product group, analytics may only need:

~~~json
{
  "event": "PRODUCT_PAGE_VIEW",
  "product_group": "DEMO_GROUP",
  "event_day": "2026-01-01"
}
~~~

Illustrative example. A real system may need certain identifiers for valid measurement, but each field must have **proven necessity and processing conditions**; do not send the entire customer object by default.

### 12.3. Do Not Use Consent as a License for Unlimited Collection

In some situations, user permission/consent must be requested under applicable conditions. However, **"the user consented" does not automatically answer which fields are necessary**, nor does it mean the organization may keep every attribute "just in case".

Separate **permission/processing basis**, **purpose**, **necessity**, and **actual collection scope**.

## 13. Combining Field Labels and Collection Minimization

Field labels are useful when linked with a **purpose–necessity policy**; sensitivity labels alone are not enough.

### 13.1. Metadata Dimensions to Include

| Attribute | Meaning |
|---|---|
| **field_id** | Logical identifier of the field |
| **data_category** | Data category: PERSONAL_CONTACT, LOCATION_DATA... |
| **sensitivity** | Protection level based on impact |
| **purpose_id** | Evaluated purpose |
| **necessity_decision** | REQUIRED, CONDITIONAL, NOT_NECESSARY... |
| **condition** | Condition triggering collection |
| **collection_point** | Where the form/API/SDK/import receives data |
| **timing** | When collection is permitted |
| **precision/granularity** | Minimum level of detail |
| **recipient_scope** | Systems/parties permitted to receive |
| **retention_policy_id** | Handling once purpose ends |
| **owner / review_state** | Approver and review state |
| **lineage** | Source and derived data |

### 13.2. Illustrative Metadata YAML

~~~yaml
field_id: commerce.order.shipping_address
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
data_owner: order_data_owner
collection_point: CHECKOUT
source: USER_ENTERED
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    condition: "fulfillment_method == HOME_DELIVERY"
    collection_timing: AFTER_FULFILLMENT_SELECTION
    precision_required: DELIVERABLE_ADDRESS
    permitted_recipients:
      - order_service
      - assigned_delivery_partner
  - purpose_id: STORE_PICKUP
    necessity: NOT_NECESSARY
    collection_allowed: false
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_ONLY
    collection_allowed: false
    permitted_representation: APPROVED_REGION_AGGREGATE
handling_policy_id: DELIVERY_ADDRESS_HANDLING_V1
retention_policy_id: RET_DELIVERY_ADDRESS_V1
review:
  state: NEEDS_REVIEW
  triggers:
    - NEW_FULFILLMENT_METHOD
    - NEW_RECIPIENT
    - NEW_PURPOSE
    - SCHEMA_CHANGE
~~~

This is a **sample schema**, not official metadata or an approved legal determination. The **NEEDS_REVIEW** state requires the owner to resolve it before using it to grant access or collection rights.

### 13.3. When Labels Are Missing

Never assume **unclassified = safe to collect**. A new field may contain sensitive data that scanners do not yet understand. Use a temporarily restricted and review-pending state, especially when fields enter events, analytics, exports, or external systems.

## 14. Architecture: Limiting Data Right at Entry Points

A minimal-collection architecture needs enforcement across **forms, APIs, and internal flows**.

~~~mermaid
flowchart LR
    U["User"] -->|"Only fields for selected feature"| FORM["Purpose-scoped form"]
    FORM --> API["API + validation + field allowlist"]
    API --> S["Task-specific service"]
    S --> DB[("Purpose-scoped data store")]
    S -->|"Minimal event"| EVENT["Approved consumer"]
    S -->|"Order-scoped data"| PARTNER["Assigned partner"]
    S -->|"Safe metadata only"| LOG[("Log/Trace")]
    DB -->|"Fields needed for transformation"| AGG["Aggregation boundary"]
    AGG -->|"Reviewed metrics"| BI[("Analytics")]
    DB -->|"Policy-governed backup"| BK[("Backup")]
    SYN["Synthetic generator"] --> TEST[("Test environment")]
~~~

### 14.1. Critical Boundaries

- **UI → API:** frontend does not emit excess fields; server re-validates.
- **API → service:** do not use a large request object for arbitrary persistence or event emission.
- **Service → event:** construct consumer-specific payloads.
- **Service → partner:** transfer only data needed for the assigned task.
- **Service → log:** do not automatically record raw requests/responses.
- **DB → BI:** use reviewed aggregates or derived data.
- **DB → backup:** protect consistently with source data, with clear retention/restore rules.
- **Production → test:** prefer synthetic data; do not copy by default.

**Minimizing at collection is better than multiplying excess data and later trying to delete it across many places.**

### 14.2. Does the System Need to Store Raw Requests?

Some tasks have audit or reconciliation reasons to retain original payloads, but they must have a **clear purpose and conditions**, appropriate classification, access/retention limits, and handling for unexpected data.

Do not retain every raw request as "debugging insurance" when excess data is uncontrolled.

## 15. Data Reuse, Derived Data, and Purpose Creep

### 15.1. "Already Available" Does Not Mean "Necessary"

An analytics team may notice the system already stores customer phone numbers and addresses and want to use them to build marketing profiles. The **new purpose** must be evaluated; data originally needed for delivery is not automatically needed for marketing.

A guiding rule:

~~~text
Existing data
    != automatically necessary for new purpose
    != automatically authorized for new recipient
    != automatically appropriate for new retention
~~~

### 15.2. Derived Data Can Create New Attributes

Combining order history, addresses, and timestamps can infer commuting habits, daily routines, or personal circumstances.

Even without collecting an extra field from the user, an organization can **newly create derived personal data**. Purpose, necessity, impact, and lifecycle still require review.

### 15.3. Can Features Be Built Without Expanding Collection?

Before opening a new collection request, check whether you can:

- Compute statistics from appropriately processed data inside an authorized boundary.
- Use synthetic data to study UX/routing.
- Provide only verification outcomes to the consuming party rather than source data.
- Limit trials to selected cases with corresponding review.
- Disable or remove additional fields lacking demonstrated need.

**Do not choose "we already have the data, so send it along"** simply because it is technically cheaper.

## 16. Data Minimization in Events and Background Jobs

### 16.1. Avoid Serializing the Entire Entity

An **OrderCreated** event may only need the order ID, status, and approved routing information. If the entire OrderEntity is serialized, every new field added to the entity can automatically leak to dozens of consumers.

Example of a minimal event:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER_01",
  "state": "CREATED"
}
~~~

A delivery consumer needing address data will receive it through a separate contract, scoped by order and purpose, rather than every consumer seeing the address.

### 16.2. Batch Jobs Can Over-Collect in Different Ways

An ETL job:

~~~sql
-- Illustrative anti-pattern: selecting all columns when only statistics are needed.
SELECT *
FROM orders;
~~~

If the task only counts orders by product group:

~~~sql
SELECT
    product_group,
    COUNT(*) AS order_count
FROM orders
GROUP BY product_group;
~~~

The second SQL pattern reduces fields in the output, yet still requires checking **source read permissions, processing purpose, small-group risks, and derived-data risks**. Do not assume an aggregate operation automatically makes a dataset safe to publish.

### 16.3. New Fields Trigger Re-Review

When adding a **delivery_comment** field to OrderEntity, ensure events, logs, and ETL **do not automatically absorb** that field. Contract tests should fail if an unreviewed field appears in a payload.

## 17. Retention, Deletion, and Copy Reduction: Supporting, Not Replacing, Collection Minimization

**Collection minimization** reduces the data needing protection from the start. However, once necessary fields are collected, the system must still manage their lifecycle.

### 17.1. Using Purpose to Determine Duration

| Data | Purpose | Lifecycle Handling |
|---|---|---|
| One-time location point to find stores | Find nearest location | Process in session/request if sufficient |
| Delivery address for an order | Delivery and defined retention purposes | Retain within needed scope; review separate obligations |
| One-time verification code | Verify at a single step | Invalidate and clean up per approved lifecycle |
| Email used for notification channel | Send defined notifications | Review necessity after notification/channel ends |
| Weekly aggregated report | Statistical operations | Separate policy after derived-data review |
| Debug trace | Technical diagnostics | No raw PII/secrets logged; TTL per policy |

Do not arbitrarily set a universal day count without information on purpose and applicable obligations.

### 17.2. Places Creating Unintended Copies

- API caches.
- Queues, retries, dead-letter queues.
- Search indexes, data warehouses, dashboards.
- Logs, tracing, APM, and crash reports.
- CSV exports, attachments, and emails.
- Backups, snapshots, and restore environments.
- Staging, notebooks, and synthetic/test fixtures accidentally taken from production.
- Partner and vendor services.
- Prompts, embeddings, or AI datasets if applicable.

If an unnecessary field is collected and copied to many places, **deletion cost and complexity increase significantly**. This is a key reason to limit collection at ingress.

### 17.3. Deletion Must Have Evidence

Track:

1. Has the purpose ended or is there still a basis to retain?
2. Where does the data reside?
3. Did deletion/invalidation jobs run, and were there errors/retries?
4. Do copies require separate handling or restriction?
5. After restoring from backup, how are deletion/restriction decisions re-applied?
6. Is there verifiable evidence?

Do not promise that DELETE on the primary database instantly erases every snapshot or every partner copy unless the infrastructure supports and verifies it.

## 18. Testing Necessity at Collection Points

Tests should cover **fields that must not be requested**, not only verifying that required fields are present.

### 18.1. Form Testing by Fulfillment Method

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN user opens checkout
THEN shipping_address is not required
AND precise_device_location is not requested
AND pickup_store_id is collected for the chosen task

GIVEN fulfillment_method = HOME_DELIVERY
WHEN user confirms checkout
THEN only necessary destination fields are required
AND GPS history is not collected
~~~

### 18.2. Backend Testing for Rejecting Excess Payloads

~~~text
GIVEN endpoint = POST /orders/pickup
WHEN request contains shipping_address or device_gps_history
THEN server rejects or safely excludes disallowed fields by policy
AND none of the disallowed fields is persisted or forwarded
AND raw values are not leaked to logs or error responses
~~~

Whether to **reject** or **ignore with audit** depends on the contract and compatibility requirements, but the system must not store or share out-of-purpose excess data.

### 18.3. Testing Rejection of Out-of-Scope/Privilege Fields

~~~text
GIVEN client updates a display_name
WHEN request includes internal_role or risk_score
THEN protected fields cannot be changed
AND server maps only explicitly approved fields
~~~

This is a joint control combining **input minimization** and **authorization/mass assignment prevention**.

### 18.4. Testing SDKs and Logs

~~~text
GIVEN analytics purpose only requires product_group and day
WHEN the page_view event is emitted
THEN network payload contains only approved fields
AND no email, phone, shipping_address or GPS history is attached

GIVEN test request contains controlled fake PII/secret markers
WHEN success and failure paths execute
THEN fake markers do not appear in approved logs and traces
~~~

Use synthetic data in controlled environments; do not use real production data or secrets for leak testing.

### 18.5. Testing Events and Derived Datasets

~~~text
GIVEN OrderCreated event schema is versioned
WHEN a new entity field is added
THEN the field is not automatically included in existing event contracts
AND any new collection or sharing purpose must be reviewed

GIVEN reporting purpose is weekly order count
WHEN analytics dataset is generated
THEN output excludes raw customer contact and full delivery address
AND output fields have reviewed labels and lineage
~~~

### 18.6. Testing Retention for Validly Collected Fields

~~~text
GIVEN a temporary location was collected for one search
WHEN the search purpose ends
THEN temporary processing follows the approved cleanup policy
AND no unapproved persistent location history exists
~~~

These snippets are **test specifications**, not evidence that a real system has already passed testing.

## 19. Deep-Dive Scenario: Nearest Pickup Point Finder

A product team needs a feature displaying the **10 nearest pickup points to the user's chosen area**.

Initial proposal:

- Collect precise GPS immediately when the user opens the home page.
- Store location every 10 seconds while the app is open.
- Tie each point to the account ID.
- Retain history for "feature analytics".
- Send raw data to maps, analytics, and log services.
- Use that data to recommend ads in the future.

### 19.1. Defining the Actual Outcome

**Output:** a list of pickup points matching one location/area for a single search.

Nothing in this output justifies **continuous background tracking or storing account-linked location history**.

### 19.2. Lower-Data Design

1. Allow manual entry of district/area name.
2. If the user selects "Near my location", access location only upon that action.
3. Determine sufficient precision for finding pickup points; do not demand maximum accuracy if unnecessary.
4. Send the minimum location/area needed to serve the request.
5. Return the pickup point list; avoid storing the user's movement trajectory.
6. Do not record raw GPS in default diagnostic logs.
7. Check which fields the maps SDK receives and uses under actual configuration.
8. If analytics are desired, evaluate that purpose separately and prefer search counts by area/period.

### 19.3. Comparison Matrix

| Criterion | Over-Collecting Proposal | Minimized Design |
|---|---|---|
| Timing | Auto-collected on app launch | Collected upon search action |
| Frequency | Every 10 seconds | Once or when user actively refreshes |
| Accuracy | Maximum GPS precision | Sufficient area or approximate point |
| Account linkage | Every location tied to account | Unlinked if unnecessary |
| Retention | Long-term history with no clear purpose | Session/task-scoped or approved policy |
| Analytics | Receives raw coordinates | Reviewed metrics/aggregates |
| Logging | Raw request | Safe metadata |
| Third parties | Multiple recipients | Only necessary recipients and fields per review |

### 19.4. Impact and Trade-Offs

Reducing precision too far may make the pickup point list less accurate near boundaries. The problem is choosing the **lowest precision that still meets required quality**, measured by search results and privacy impact, not forcing precision to zero in all cases.

If the project genuinely needs location over time for another feature, that is a **different purpose**, requiring separate collection, permission, data, and retention design.

## 20. Deep-Dive Scenario: Age-Threshold Verification

A hypothetical service needs to know whether a user **has reached an age threshold** to access a feature.

### 20.1. Over-Collecting Approach

Requesting:

- Full name.
- Full day/month/year of birth.
- Front and back photos of identity documents.
- Home address.
- Retaining all images and extracted data indefinitely.

If the purpose is solely an **eligibility threshold outcome**, many of the above fields may exceed necessity, depending on the verification mechanism and applicable requirements.

### 20.2. Outcome-Based Design

Evaluate using:

- An **eligible=true/false** flag from an appropriate verification workflow.
- A verification reference with necessary scope and duration.
- Checking performed by a dedicated component without exporting source data to every service.
- Collecting additional fields only when specific business/legal conditions require them.

Do not assume every service can omit documents or birth dates. Examine **verification assurance level, spoofing risks, and applicable obligations**, then pick the lowest-data option meeting those requirements.

### 20.3. Retention Boundaries

The service consuming the verification result may only need the eligibility status. The verification component may have its own data and lifecycle requirements. Do not copy identity document images to analytics, logs, or every service merely because they reside in the same application.

## 21. Metrics for Monitoring Collection Minimization Effectiveness

Metrics must reflect **actual data reduction**, not just catalog label counts.

| Metric | Usage |
|---|---|
| **Field necessity coverage** | Percentage of fields with purpose, owner, and necessity decision |
| **Unexpected input field rate** | Percentage of requests sending out-of-contract fields |
| **Overcollection findings** | Number of flows collecting data without justified need |
| **Conditional validation coverage** | Percentage of methods/tasks with tests for conditional required fields |
| **SDK payload inventory coverage** | Percentage of SDKs/versions with verified transmitted attributes |
| **Raw sensitive values in logs** | Number of findings in logs/traces containing out-of-scope data |
| **Fields sent to recipients** | Actual fields received per recipient compared against allowlist |
| **Data source/lineage coverage** | Are sources and paths of newly collected fields known? |
| **Retention mapping coverage** | Percentage of collected fields with appropriate lifecycle policies |
| **Unexpected persistent copies** | Number of copies created in test/BI/backups without clear purpose |
| **Review latency for new fields** | Are new fields reviewed for necessity in time before release? |
| **Re-review after purpose change** | When purposes change, is the policy re-evaluated? |

### 21.1. Do Not Optimize Solely for Lowest Field Count

A form with few fields that **omits data needed for safe operation** is also not proper minimization. Combine:

- Business completion rate.
- Output quality and accuracy.
- Number of unnecessary fields/values eliminated.
- Privacy/security impact and recipients.
- Actual retention obligations and controls.

**The goal is not the least data at any cost, but processing only the appropriate and necessary amount of data for a defined purpose.**

### 21.2. When Is Collection Re-Review Required?

- Adding a new field to a form or DTO.
- Adding a new order fulfillment method.
- Enabling a new SDK, telemetry, or session replay.
- Adding a partner or consumer.
- Sending data to AI/analytics.
- Changing verification methods or business conditions.
- Increasing location collection precision or frequency.
- Detecting sensitive data in free text or logs.
- Extending retention or changing policies.
- Adding new import file sources or formats.

## 22. Common Mistakes

| Mistake | Why It Is Wrong | Remediation |
|---|---|---|
| "If a DB field is NOT NULL, force users to enter it" | Technical constraint does not prove necessity | Redesign schema/DTOs by purpose |
| "Optional means collect freely" | Optional fields can still lack a purpose | Document purpose and conditions for every field |
| "With consent, collect as much as possible" | Consent does not replace the necessity question | Separate processing conditions from minimal data |
| "Collect upfront to use later" | Opens path to purpose creep and retaining unneeded data | Progressive/just-in-time collection |
| "Hiding a field in UI reduces collection" | Payloads or SDKs may still send it | Inspect network traffic and backend allowlists |
| "Backend accepting extra fields and ignoring them is fine" | Proxies/logs may retain raw requests | Reduce at client, restrict capture, and validate |
| "Format validation passes, so collection is valid" | Syntactic validity does not mean business need | Review purpose and field contract |
| "Needing an address requires continuous GPS" | Two different data types with different needs | Choose address or action-triggered location |
| "All order types share one form so they share required fields" | Forces unnecessary inputs in pickup/digital flows | Conditional validation and separate DTOs |
| "Reports need detailed source data" | Often only aggregated results are needed | Derive inside an authorized boundary |
| "Encrypting data allows collecting anything" | Encryption does not fix overcollection | Omit or reduce granularity from the start |
| "Masking after collection is sufficient" | Cleartext still exists at source and copies | Prefer omitting/deriving at collection point |
| "Not saving to DB means not collecting" | Logs, queues, telemetry still hold data | Data-map all entry paths |
| "Real test data is necessary" | Can replicate production data to many places | Synthetic fixtures for edge cases |
| "Labeling sensitive fields is enough" | Labels do not automatically restrict collection | Contracts, authorization, and tests |
| "SDKs default to metadata only" | No proof of actual payload | Review configuration, permissions, and network traffic |
| "Deleting from DB deletes all copies" | Caches, BI, logs, backups may still retain data | Lineage and lifecycle controls |
| "New purposes can immediately reuse existing data" | Necessity and processing conditions may change | Purpose-change review |
| "Collect maximum accuracy to be safe" | Overly granular collection increases privacy impact | Choose precision sufficient for outcome |
| "Rejecting a request means no data entered the system" | Data may have passed middleware/logs | Control from client to edge and server |

## 23. Practical Exercise: Designing Minimal-Field Checkout

A commerce system supports:

- Home delivery.
- In-store pickup.
- Digital product purchase.
- Sending order status notifications via one customer-chosen channel.
- Weekly order count reporting by region.

The initial technical proposal has only one request DTO containing:

~~~text
order_id
items
fulfillment_method
shipping_address
pickup_store_id
customer_email
customer_phone
device_gps_history
birth_date
payment_reference
delivery_comment
marketing_preference
client_diagnostics_dump
~~~

All are marked **required** to avoid nulls. Middleware logs the entire request body. An analytics SDK also sends email and address for "easy reconciliation".

### 23.1. Requirements

1. Write a purpose statement for each function, stating the required outcome.
2. Build a **purpose–field–condition–necessity** matrix for at least ten fields.
3. Classify which fields are **REQUIRED, CONDITIONAL, DERIVED_ONLY, OPTIONAL_WITH_PURPOSE, NOT_NECESSARY** per flow.
4. Design separate API requests for **HOME_DELIVERY** and **STORE_PICKUP**.
5. Describe handling **DIGITAL_DELIVERY** without requiring a physical address.
6. Identify information where **results can replace raw source data**.
7. Identify at least four hidden collection sources: backend, logs, SDKs, tests, events, or partners.
8. Write three tests to detect overcollection and mass assignment.
9. Propose field labels, retention mapping, and handling when purposes change.
10. Describe the evidence needed to report that the system actually reduced collection.

### 23.2. Suggested Necessity Solution

| Field | Illustrative Decision | Explanation |
|---|---|---|
| order_id | REQUIRED for order management; can be server-generated | Do not require client generation by default |
| items | REQUIRED | Identifies products and quantities |
| fulfillment_method | REQUIRED | Selects business branch |
| shipping_address | CONDITIONAL for HOME_DELIVERY | Not needed for pickup/digital |
| pickup_store_id | CONDITIONAL for STORE_PICKUP | Not needed for home/digital |
| customer_email | CONDITIONAL per channel or account design | Not mandatory for all tasks |
| customer_phone | CONDITIONAL if specific contact requirement exists | Do not collect as a general fallback |
| device_gps_history | NOT_NECESSARY for the stated purposes | No outcome needs history |
| birth_date | NOT_NECESSARY given exercise facts | No age-verification business requirement |
| payment_reference | CONDITIONAL per payment flow; server can receive from provider | Do not require raw payment data |
| delivery_comment | OPTIONAL_WITH_PURPOSE for delivery instructions | Limit free text and sharing scope |
| marketing_preference | Collected separately per corresponding feature if present | Do not bundle with checkout by default if undefined |
| client_diagnostics_dump | NOT_NECESSARY for order creation | Logs/debug follow minimal technical schema |

### 23.3. Suggested Minimization Design

- Create **separate DTOs per method** or equivalent conditional validation.
- Server generates/verifies **order_id** rather than trusting arbitrary client-entered values.
- Do not send addresses, emails, or phone numbers to BI when only region/week are needed.
- Transfer necessary address and contact details only to the **assigned partner**.
- Do not log raw request bodies; use appropriate routes, error codes, and trace IDs.
- Verify whether SDK auto-collection fields are enabled.
- Use synthetic data for testing; do not copy production snapshots by default.
- Apply purpose-based retention/deletion and check copies.

### 23.4. Sample Tests

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN client submits home_shipping_address
THEN server must not persist or forward the extra field
AND logging must not expose the raw value

GIVEN fulfillment_method = DIGITAL_DELIVERY
WHEN checkout form is opened
THEN physical_shipping_address is not required
AND no device GPS collection is triggered

GIVEN purpose = OPERATIONS_REPORTING
WHEN analytics event or dataset is produced
THEN customer_email, customer_phone, raw address and free-text
     are excluded unless separately justified and approved
~~~

Decisions in this solution are **guidance based on hypothetical facts**. In real systems, necessity and processing conditions must be verified by owners and authoritative roles.

## 24. Implementation Checklist for "Collect Only Necessary Fields"

- [ ] Every function has a clear **purpose statement** and outcome.
- [ ] There is an inventory of fields from forms, APIs, SDKs, imports, and hidden collection points.
- [ ] Each field has a necessity decision by purpose and business condition.
- [ ] UI required / DB NOT NULL is not used as a substitute for proving necessity.
- [ ] Optional fields still have an evaluated purpose and handling rules.
- [ ] Lower-data options were considered: flags, reference codes, aggregates, approximate regions.
- [ ] Collect only when the feature needs it, not upfront by default.
- [ ] Use conditional validation and task-specific DTOs.
- [ ] Backend enforces field allowlists, prevents mass assignment, and never stores out-of-contract fields.
- [ ] Clients do not send hidden fields or stale data no longer needed.
- [ ] Logs, traces, crash reporting, and telemetry do not capture raw out-of-purpose data.
- [ ] SDKs and partners are reviewed based on actual configurations and network payloads.
- [ ] File uploads/free text have content and access limits where appropriate.
- [ ] Classification/labeling covers category, sensitivity, purpose, and owner.
- [ ] APIs, events, ETL, BI, and recipients receive only the fields needed for the task.
- [ ] Derived datasets are evaluated for linkability and new purposes.
- [ ] Retention/deletion exists for data actually collected, including caches, queues, logs, backups, and tests.
- [ ] Test data prefers synthetic data with verified provenance.
- [ ] Tests cover **fields that must not be collected**, not just required fields present.
- [ ] Any change to forms/schemas/purposes/SDKs/recipients triggers an appropriate review.
- [ ] Evidence exists measuring actual data reduction and naming accountable approvers for exceptions.

**Key Takeaway:** **Collecting only necessary fields** is a design decision **before data enters the system**. Start from purpose and outcome, justify each field's necessity, apply appropriate conditions and timing, reduce granularity, prefer derived outcomes, block excess fields at client and server, and inspect hidden collection channels. Then use classification, labels, access control, masking, retention, deletion, copy control, and testing to protect **the portion of data truly needed to be collected**.
